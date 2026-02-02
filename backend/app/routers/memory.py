import json
import logging
from functools import lru_cache
from datetime import datetime
from typing import Any, Dict, List, Optional

import anyio
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import get_db
from app.models import UserMemory
from app.schemas import MemoryCreateRequest, MemoryItemResponse, MemoryListResponse, MemoryUpdateRequest

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/memory", tags=["memory"])

_MEMLIB_MARKER = "__memlib__"


def _normalize_item_id(*, event_id: Optional[str] = None, profile_id: Optional[str] = None, local_id: Optional[str] = None) -> str:
    if local_id:
        return f"l_{local_id}"
    if event_id:
        return f"e_{event_id}"
    if profile_id:
        return f"p_{profile_id}"
    return ""


def _parse_item_id(item_id: str) -> tuple[str, str]:
    if not item_id:
        return "", ""
    if item_id.startswith("l_"):
        return "local", item_id[2:]
    if item_id.startswith("e_"):
        return "event", item_id[2:]
    if item_id.startswith("p_"):
        return "profile", item_id[2:]
    return "profile", item_id


def _strip_marker(content: str) -> str:
    if isinstance(content, str) and content.startswith(_MEMLIB_MARKER):
        return content[len(_MEMLIB_MARKER):].lstrip("\n").lstrip()
    return content


def _to_items_from_search_memory(raw: Dict[str, Any]) -> List[MemoryItemResponse]:
    root: Any = raw
    if isinstance(root, dict) and isinstance(root.get("Result"), dict):
        root = root.get("Result")

    data: Any = root.get("data") if isinstance(root, dict) else None
    if not isinstance(data, dict) and isinstance(root, dict):
        data = root.get("Data")
    if not isinstance(data, dict):
        data = root if isinstance(root, dict) else {}

    result_list = data.get("result_list") or data.get("ResultList") or data.get("results")
    if not isinstance(result_list, list):
        result_list = []

    items: List[MemoryItemResponse] = []
    for r in result_list:
        if not isinstance(r, dict):
            continue

        memory_type = r.get("memory_type") or r.get("MemoryType")
        score = r.get("score")

        ts = r.get("time") or r.get("Time")

        raw_id = r.get("id") or r.get("Id")
        profile_id = r.get("profile_id") or r.get("ProfileId")
        event_id = r.get("event_id") or r.get("EventId")
        if not profile_id and not event_id and raw_id:
            mt = str(memory_type or "").lower()
            if "profile" in mt:
                profile_id = raw_id
            else:
                event_id = raw_id
        mid = _normalize_item_id(
            event_id=str(event_id) if event_id else None,
            profile_id=str(profile_id) if profile_id else None,
        )

        mi = r.get("memory_info") or r.get("MemoryInfo")
        title = ""
        content = ""
        if isinstance(mi, dict):
            title = str(mi.get("title") or "")
            content = str(mi.get("content") or mi.get("text") or mi.get("summary") or "")
            if not content:
                content = json.dumps(mi, ensure_ascii=False)
        elif isinstance(mi, str):
            content = mi
        else:
            content = json.dumps(r, ensure_ascii=False)

        content = _strip_marker(content)
        if not title:
            title = str(memory_type or "")

        meta = {"memory_type": memory_type, "score": score, "time": ts}
        items.append(MemoryItemResponse(id=mid, title=title, content=content, meta=meta))

    return items


def _to_items_from_local(rows: List[UserMemory]) -> List[MemoryItemResponse]:
    items: List[MemoryItemResponse] = []
    for r in rows:
        items.append(
            MemoryItemResponse(
                id=_normalize_item_id(local_id=r.id),
                title=r.title or "",
                content=_strip_marker(r.content or ""),
                meta={"assistant_id": r.assistant_id, "viking_event_id": r.viking_event_id, "viking_event_type": r.viking_event_type},
            )
        )
    return items


@lru_cache(maxsize=8)
def _get_viking_collection_by_apikey(*, host: str, region: str, scheme: str, api_key: str, collection_name: str, project_name: str):
    from vikingdb import APIKey
    from vikingdb.memory import VikingMem

    client = VikingMem(host=host, region=region, auth=APIKey(api_key=api_key), scheme=scheme)
    return client.get_collection(collection_name=collection_name, project_name=project_name)


def _get_viking_collection():
    if not settings.VOLC_VIKING_ENABLE:
        raise HTTPException(status_code=400, detail="Viking memory is disabled: set VOLC_VIKING_ENABLE=true")
    if not settings.VOLC_VIKING_DOMAIN:
        raise HTTPException(status_code=500, detail="Viking domain missing: VOLC_VIKING_DOMAIN")
    
    # 增加初始化日志输出
    print(f"DEBUG: Initializing Viking with Host={settings.VOLC_VIKING_DOMAIN}, Scheme={settings.VOLC_VIKING_SCHEME}, Collection={settings.VOLC_VIKING_COLLECTION_NAME}")

    try:
        return _get_viking_collection_by_apikey(
            host=settings.VOLC_VIKING_DOMAIN,
            region=settings.VOLC_VIKING_REGION,
            scheme=settings.VOLC_VIKING_SCHEME,
            api_key=settings.VOLC_VIKING_API_KEY,
            collection_name=settings.VOLC_VIKING_COLLECTION_NAME,
            project_name=settings.VOLC_VIKING_PROJECT_NAME,
        )
    except Exception as e:
        logger.exception("Get Viking collection failed: %s", str(e))
        raise HTTPException(status_code=502, detail=f"Get Viking collection failed: {type(e).__name__}: {str(e)}")


def _to_memory_items(raw_resp: Dict[str, Any]) -> List[MemoryItemResponse]:
    root: Any = raw_resp
    if isinstance(root, dict) and isinstance(root.get("Result"), dict):
        root = root.get("Result")

    candidates = None
    if isinstance(root, dict):
        for k in ("data", "Data", "profiles", "Profiles", "items", "Items", "result", "Result"):
            v = root.get(k)
            if isinstance(v, list):
                candidates = v
                break
            if isinstance(v, dict):
                for kk in ("data", "Data", "profiles", "Profiles", "items", "Items"):
                    vv = v.get(kk)
                    if isinstance(vv, list):
                        candidates = vv
                        break
                if candidates is not None:
                    break

    if not isinstance(candidates, list):
        return []

    items: List[MemoryItemResponse] = []
    for obj in candidates:
        if not isinstance(obj, dict):
            continue

        mid = obj.get("profile_id") or obj.get("ProfileId") or obj.get("id") or obj.get("Id") or ""
        mi = obj.get("memory_info") or obj.get("MemoryInfo") or obj.get("memory") or obj.get("content")

        title = ""
        content = ""
        if isinstance(mi, dict):
            title = str(mi.get("title") or "")
            content = str(mi.get("content") or mi.get("text") or "")
            if not content:
                content = json.dumps(mi, ensure_ascii=False)
        elif isinstance(mi, str):
            content = mi
        else:
            content = json.dumps(obj, ensure_ascii=False)

        if isinstance(content, str) and content.startswith(_MEMLIB_MARKER):
            content = content[len(_MEMLIB_MARKER):].lstrip("\n").lstrip()

        meta = {
            "profile_type": obj.get("profile_type") or obj.get("ProfileType"),
            "user_id": obj.get("user_id") or obj.get("UserId"),
            "assistant_id": obj.get("assistant_id") or obj.get("AssistantId"),
        }

        items.append(MemoryItemResponse(id=str(mid), title=title, content=content, meta=meta))

    return items


def _json_safe(obj: Any) -> Any:
    try:
        return json.loads(json.dumps(obj, ensure_ascii=False, default=str))
    except Exception:
        return str(obj)


@router.get("/items", response_model=MemoryListResponse)
async def list_memories(
    user_id: str,
    query: Optional[str] = None,
    limit: int = 20,
    assistant_id: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
) -> MemoryListResponse:
    safe_limit = min(max(int(limit), 1), 50)
    q = query.strip() if isinstance(query, str) and query.strip() else None

    stmt = select(UserMemory).where(UserMemory.user_id == user_id, UserMemory.is_deleted.is_(False))
    if assistant_id:
        stmt = stmt.where(UserMemory.assistant_id == assistant_id)
    if q:
        stmt = stmt.where((UserMemory.title.contains(q)) | (UserMemory.content.contains(q)))
    stmt = stmt.order_by(UserMemory.updated_at.desc()).limit(safe_limit)
    local_rows = (await db.execute(stmt)).scalars().all()
    local_items = _to_items_from_local(list(local_rows))

    local_viking_event_ids: set[str] = set()
    for r in local_rows:
        if getattr(r, "viking_event_id", None):
            local_viking_event_ids.add(str(r.viking_event_id))

    remote_items: List[MemoryItemResponse] = []
    remote_raw: Dict[str, Any] = {}
    collection = None
    try:
        collection = _get_viking_collection()
    except Exception as e:
        logger.info("Get Viking collection failed: %s", str(e))
        remote_raw = {"error": str(e)}

    if collection is not None:
        raw_event: Dict[str, Any] = {"skipped": True}
        raw_profile: Dict[str, Any] = {"skipped": True}

        event_types: List[str] = []
        if isinstance(settings.VOLC_VIKING_MEMORY_TYPE, str) and settings.VOLC_VIKING_MEMORY_TYPE.strip():
            event_types.append(settings.VOLC_VIKING_MEMORY_TYPE.strip())
        for t in ("event_v1", "sys_event_v1"):
            if t not in event_types:
                event_types.append(t)

        profile_types: List[str] = []
        for t in ("sys_profile_v1", "profile_v1"):
            if t not in profile_types:
                profile_types.append(t)

        flt_event: Dict[str, Any] = {"user_id": [user_id], "memory_type": event_types}
        flt_profile: Dict[str, Any] = {"user_id": [user_id], "memory_type": profile_types}
        if assistant_id:
            flt_event["assistant_id"] = [assistant_id]
            flt_profile["assistant_id"] = [assistant_id]

        def _search_sync(query_arg: Optional[str], filter_arg: Dict[str, Any]):
            # 统一使用官方示例中的 search_memory
            return collection.search_memory(query=query_arg, filter=filter_arg, limit=safe_limit)

        try:
            # 完全对齐官方示例：user_id 使用字符串，方法使用 search_memory
            _raw_resp = await anyio.to_thread.run_sync(lambda: _search_sync(q, {
                "user_id": user_id,
                "memory_type": ["event_v1", "sys_event_v1", "profile_v1", "sys_profile_v1"],
                **({"assistant_id": assistant_id} if assistant_id else {})
            }))
            remote_items.extend(_to_items_from_search_memory(_raw_resp))
            remote_raw = {"search_result": _raw_resp}
        except Exception as e:
            logger.warning("Viking search_memory failed: %s", str(e))
            remote_raw = {"error": f"{type(e).__name__}: {str(e)}"}

    merged: List[MemoryItemResponse] = []
    seen_ids: set[str] = set()
    for it in local_items:
        if not it.id or it.id in seen_ids:
            continue
        merged.append(it)
        seen_ids.add(it.id)

    for it in remote_items:
        if not it.id or it.id in seen_ids:
            continue
        kind, rid = _parse_item_id(it.id)
        if kind == "event" and rid in local_viking_event_ids:
            continue
        merged.append(it)
        seen_ids.add(it.id)

    return MemoryListResponse(items=merged, raw={"local": {"count": len(local_items)}, "remote": remote_raw})


@router.post("/items", response_model=MemoryItemResponse)
async def create_memory(req: MemoryCreateRequest, db: AsyncSession = Depends(get_db)) -> MemoryItemResponse:
    now = datetime.utcnow()
    content = req.content or ""
    if not content.startswith(_MEMLIB_MARKER):
        content = f"{_MEMLIB_MARKER}\n{content}"

    row = UserMemory(
        user_id=req.user_id,
        assistant_id=req.assistant_id,
        title=req.title or "",
        content=content,
        created_at=now,
        updated_at=now,
        is_deleted=False,
    )
    db.add(row)
    await db.commit()
    await db.refresh(row)

    sync_raw: Dict[str, Any] = {"skipped": True}
    try:
        collection = _get_viking_collection()
        event_type = settings.VOLC_VIKING_MEMORY_TYPE.strip() if settings.VOLC_VIKING_MEMORY_TYPE else "sys_event_v1"

        clean_content = _strip_marker(content)
        if event_type in ("sys_event_v1", "event_v1"):
            memory_info = {"summary": clean_content}
        else:
            memory_info = {"content": clean_content}

        def _add_event_sync():
            return collection.add_event(
                event_type=event_type,
                memory_info=memory_info,
                user_id=req.user_id,
                assistant_id=req.assistant_id,
            )

        vresp = await anyio.to_thread.run_sync(_add_event_sync)
        sync_raw = {"ok": True, "response": _json_safe(vresp)}
        if isinstance(vresp, dict):
            eid = vresp.get("event_id") or vresp.get("EventId") or vresp.get("id")
            if not eid:
                data = vresp.get("data") or vresp.get("Data")
                if isinstance(data, dict):
                    eid = data.get("event_id") or data.get("EventId") or data.get("id")
            if eid:
                row.viking_event_id = str(eid)
                row.viking_event_type = event_type
                row.updated_at = datetime.utcnow()
                await db.commit()
                await db.refresh(row)
    except Exception as e:
        sync_raw = {"ok": False, "error": f"{type(e).__name__}: {str(e)}"}

    return MemoryItemResponse(
        id=_normalize_item_id(local_id=row.id),
        title=row.title or "",
        content=_strip_marker(row.content or ""),
        meta={"sync": sync_raw, "viking_event_id": row.viking_event_id, "viking_event_type": row.viking_event_type},
    )


@router.put("/items/{memory_id}", response_model=MemoryItemResponse)
async def update_memory(memory_id: str, req: MemoryUpdateRequest, db: AsyncSession = Depends(get_db)) -> MemoryItemResponse:
    kind, rid = _parse_item_id(memory_id)
    if kind != "local":
        raise HTTPException(status_code=400, detail="Only local memories can be updated")

    row = await db.get(UserMemory, rid)
    if not row or row.is_deleted:
        raise HTTPException(status_code=404, detail="Memory not found")

    content = req.content or ""
    if not content.startswith(_MEMLIB_MARKER):
        content = f"{_MEMLIB_MARKER}\n{content}"

    if req.title is not None:
        row.title = req.title
    row.content = content
    row.updated_at = datetime.utcnow()
    await db.commit()

    sync_raw: Dict[str, Any] = {"skipped": True}
    if row.viking_event_id and row.viking_event_type:
        try:
            collection = _get_viking_collection()

            clean_content = _strip_marker(row.content)
            if row.viking_event_type in ("sys_event_v1", "event_v1"):
                memory_info = {"summary": clean_content}
            else:
                memory_info = {"content": clean_content}

            def _update_event_sync():
                return collection.update_event(event_id=row.viking_event_id, memory_info=memory_info)

            vresp = await anyio.to_thread.run_sync(_update_event_sync)
            sync_raw = {"ok": True, "response": _json_safe(vresp)}
        except Exception as e:
            sync_raw = {"ok": False, "error": f"{type(e).__name__}: {str(e)}"}

    return MemoryItemResponse(
        id=_normalize_item_id(local_id=row.id),
        title=row.title or "",
        content=_strip_marker(row.content or ""),
        meta={"sync": sync_raw, "viking_event_id": row.viking_event_id, "viking_event_type": row.viking_event_type},
    )


@router.delete("/items/{memory_id}")
async def delete_memory(memory_id: str, db: AsyncSession = Depends(get_db)) -> Dict[str, Any]:
    kind, rid = _parse_item_id(memory_id)

    if kind != "local":
        raise HTTPException(status_code=400, detail="Only local memories can be deleted")

    row = await db.get(UserMemory, rid)
    if not row or row.is_deleted:
        return {"ok": True, "raw": {"skipped": True}}

    row.is_deleted = True
    row.updated_at = datetime.utcnow()
    await db.commit()

    sync_raw: Dict[str, Any] = {"skipped": True}
    if row.viking_event_id:
        try:
            collection = _get_viking_collection()

            def _delete_event_sync():
                return collection.delete_event(event_id=row.viking_event_id)

            vresp = await anyio.to_thread.run_sync(_delete_event_sync)
            sync_raw = {"ok": True, "response": _json_safe(vresp)}
        except Exception as e:
            sync_raw = {"ok": False, "error": f"{type(e).__name__}: {str(e)}"}

    return {"ok": True, "raw": {"local_deleted": True, "sync": sync_raw}}
