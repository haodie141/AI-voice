#!/usr/bin/env python3
"""
Viking 记忆库 AddSession 接口实现
基于官方文档优化记忆写入方式
"""

import json
import time
import uuid
from typing import Dict, List, Any, Optional
from fastapi import HTTPException
import httpx
from app.config import settings
from app.routers.volc_rtc_ai import _v4_sign_headers, VolcCredentials


async def add_session_to_viking(
    messages: List[Dict[str, str]],
    user_id: str,
    assistant_id: str = "ai_bot",
    session_id: Optional[str] = None,
    group_id: Optional[str] = None
) -> Dict[str, Any]:
    """
    使用官方 AddSession 接口写入记忆
    
    Args:
        messages: 对话消息列表 [{"role": "user/assistant", "content": "..."}]
        user_id: 用户ID
        assistant_id: 助手ID
        session_id: 会话ID，不传则自动生成
        group_id: 群组ID，用于记忆隔离
    
    Returns:
        Viking API 响应结果
    """
    if not settings.VOLC_VIKING_ENABLE:
        raise HTTPException(status_code=400, detail="Viking memory is disabled")
    
    if not messages:
        raise HTTPException(status_code=400, detail="Messages cannot be empty")
    
    # 生成唯一的 session_id
    if not session_id:
        session_id = f"session_{int(time.time())}_{str(uuid.uuid4())[:8]}"
    
    # 构造 AddSession 请求体
    now_ts = int(time.time() * 1000)
    
    # 转换消息格式
    formatted_messages = []
    for msg in messages:
        formatted_messages.append({
            "role": msg["role"],
            "content": msg["content"],
            "time": now_ts  # 可以为每条消息设置具体时间
        })
    
    request_body = {
        "collection_name": settings.VOLC_VIKING_COLLECTION_NAME,
        "project_name": settings.VOLC_VIKING_PROJECT_NAME,
        "session_id": session_id,
        "messages": formatted_messages,
        "metadata": {
            "default_user_id": user_id,
            "default_user_name": f"User_{user_id}",
            "default_assistant_id": assistant_id,
            "default_assistant_name": "AI心理咨询助手",
            "time": now_ts
        },
        "store_file": False,  # 不存储原始文件
        "extract_memory_type": [settings.VOLC_VIKING_MEMORY_TYPE]  # 指定抽取的记忆类型
    }
    
    # 如果有群组ID，添加到metadata
    if group_id:
        request_body["metadata"]["group_id"] = group_id
    
    # 调用 Viking AddSession API
    return await _call_viking_add_session_api(request_body)


async def _call_viking_add_session_api(body: Dict[str, Any]) -> Dict[str, Any]:
    """调用 Viking AddSession API"""
    if not settings.VOLC_ACCESS_KEY_ID or not settings.VOLC_SECRET_KEY:
        raise HTTPException(status_code=500, detail="Volc credential missing")
    if not settings.VOLC_VIKING_DOMAIN:
        raise HTTPException(status_code=500, detail="Viking domain missing")

    region = settings.VOLC_VIKING_REGION or "cn-beijing"
    service = settings.VOLC_VIKING_SERVICE or "air"
    host = settings.VOLC_VIKING_DOMAIN
    path = "/api/memory/session/add"

    body_bytes = json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode("utf-8")

    signed = _v4_sign_headers(
        credentials=VolcCredentials(settings.VOLC_ACCESS_KEY_ID, settings.VOLC_SECRET_KEY),
        region=region,
        service=service,
        method="POST",
        host=host,
        path=path,
        query={},
        body=body_bytes,
    )

    url = f"https://{host}{path}"
    
    # 使用 Bearer Token 认证方式
    headers = signed.copy()
    headers["Authorization"] = f"Bearer {settings.VOLC_VIKING_API_KEY}"
    headers["Content-Type"] = "application/json"

    async with httpx.AsyncClient(timeout=30.0, trust_env=False) as client:
        resp = await client.post(url, headers=headers, content=body_bytes)

    try:
        data = resp.json()
    except Exception:
        raise HTTPException(
            status_code=502, 
            detail=f"Viking AddSession invalid response: {resp.status_code}: {resp.text}"
        )

    if resp.status_code >= 400:
        raise HTTPException(status_code=502, detail=data)

    return data


async def search_memory_from_viking(
    query: Optional[str] = None,
    user_id: Optional[str] = None,
    assistant_id: Optional[str] = None,
    memory_types: Optional[List[str]] = None,
    limit: int = 10,
    start_time: Optional[int] = None,
    end_time: Optional[int] = None,
    group_id: Optional[str] = None,
    session_id: Optional[str] = None
) -> Dict[str, Any]:
    """
    使用官方 SearchMemory 接口检索记忆
    
    Args:
        query: 检索查询语句
        user_id: 用户ID
        assistant_id: 助手ID
        memory_types: 记忆类型列表
        limit: 返回结果数量
        start_time: 起始时间戳(毫秒)
        end_time: 结束时间戳(毫秒)
        group_id: 群组ID
        session_id: 会话ID
    
    Returns:
        Viking API 响应结果
    """
    if not settings.VOLC_VIKING_ENABLE:
        raise HTTPException(status_code=400, detail="Viking memory is disabled")
    
    # 构造过滤条件
    filter_obj: Dict[str, Any] = {}
    
    if user_id:
        filter_obj["user_id"] = user_id
    if assistant_id:
        filter_obj["assistant_id"] = assistant_id
    if group_id:
        filter_obj["group_id"] = group_id
    if session_id:
        filter_obj["session_id"] = session_id
    if start_time:
        filter_obj["start_time"] = start_time
    if end_time:
        filter_obj["end_time"] = end_time
    
    # 设置记忆类型
    if not memory_types:
        memory_types = [settings.VOLC_VIKING_MEMORY_TYPE]
    filter_obj["memory_type"] = memory_types
    
    request_body = {
        "collection_name": settings.VOLC_VIKING_COLLECTION_NAME,
        "project_name": settings.VOLC_VIKING_PROJECT_NAME,
        "filter": filter_obj,
        "limit": min(max(limit, 1), 5000)  # 限制在 [1, 5000] 范围内
    }
    
    # 如果有查询语句，添加到请求体
    if query:
        request_body["query"] = query[:4000]  # 限制最大长度
    
    # 调用 Viking SearchMemory API
    return await _call_viking_search_memory_api(request_body)


async def _call_viking_search_memory_api(body: Dict[str, Any]) -> Dict[str, Any]:
    """调用 Viking SearchMemory API"""
    if not settings.VOLC_ACCESS_KEY_ID or not settings.VOLC_SECRET_KEY:
        raise HTTPException(status_code=500, detail="Volc credential missing")
    if not settings.VOLC_VIKING_DOMAIN:
        raise HTTPException(status_code=500, detail="Viking domain missing")

    region = settings.VOLC_VIKING_REGION or "cn-beijing"
    service = settings.VOLC_VIKING_SERVICE or "air"
    host = settings.VOLC_VIKING_DOMAIN
    path = "/api/memory/search"

    body_bytes = json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode("utf-8")

    signed = _v4_sign_headers(
        credentials=VolcCredentials(settings.VOLC_ACCESS_KEY_ID, settings.VOLC_SECRET_KEY),
        region=region,
        service=service,
        method="POST",
        host=host,
        path=path,
        query={},
        body=body_bytes,
    )

    url = f"https://{host}{path}"
    
    # 使用 Bearer Token 认证方式
    headers = signed.copy()
    headers["Authorization"] = f"Bearer {settings.VOLC_VIKING_API_KEY}"
    headers["Content-Type"] = "application/json"

    async with httpx.AsyncClient(timeout=30.0, trust_env=False) as client:
        resp = await client.post(url, headers=headers, content=body_bytes)

    try:
        data = resp.json()
    except Exception:
        raise HTTPException(
            status_code=502, 
            detail=f"Viking SearchMemory invalid response: {resp.status_code}: {resp.text}"
        )

    if resp.status_code >= 400:
        raise HTTPException(status_code=502, detail=data)

    return data
