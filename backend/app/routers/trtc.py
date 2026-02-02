from __future__ import annotations

import base64
import hmac
import json
import time
import zlib
from hashlib import sha256
from typing import Any, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from tencentcloud.common.credential import Credential
from tencentcloud.common.exception.tencent_cloud_sdk_exception import TencentCloudSDKException
from tencentcloud.common.profile.client_profile import ClientProfile
from tencentcloud.common.profile.http_profile import HttpProfile
from tencentcloud.trtc.v20190722 import models, trtc_client

from app.config import settings

router = APIRouter(prefix="/api/trtc", tags=["trtc"])


def _gen_usersig(sdk_app_id: int, user_id: str, sdk_secret_key: str, expire: int) -> str:
    if not sdk_app_id or not sdk_secret_key:
        raise ValueError("missing sdk_app_id or sdk_secret_key")
    if not user_id:
        raise ValueError("missing user_id")

    curr = int(time.time())
    sig_doc = {
        "TLS.ver": "2.0",
        "TLS.identifier": user_id,
        "TLS.sdkappid": sdk_app_id,
        "TLS.expire": int(expire),
        "TLS.time": curr,
    }

    def _tls_text(d: dict[str, Any]) -> str:
        return (
            f"TLS.identifier:{d['TLS.identifier']}\n"
            f"TLS.sdkappid:{d['TLS.sdkappid']}\n"
            f"TLS.time:{d['TLS.time']}\n"
            f"TLS.expire:{d['TLS.expire']}\n"
        )

    content = _tls_text(sig_doc)
    sig = hmac.new(sdk_secret_key.encode("utf-8"), content.encode("utf-8"), sha256).digest()
    sig_doc["TLS.sig"] = base64.b64encode(sig).decode("utf-8")

    compressed = zlib.compress(json.dumps(sig_doc, separators=(",", ":")).encode("utf-8"))
    b64 = base64.b64encode(compressed).decode("utf-8")
    return b64.replace("+", "*").replace("/", "-").replace("=", "_")


def _build_default_tts_config() -> dict[str, Any]:
    # TRTC AI 对话的 TTSConfig 需包含 TTSType。
    # 默认使用 flow（无需额外密钥），参数参考官方文档。
    return {
        "TTSType": "flow",
        "VoiceId": "v-female-R2s4N9qJ",
        "Model": "flow_01_turbo",
        "Speed": 1.0,
        "Volume": 1.0,
        "Pitch": 0,
        "Language": "zh",
    }


class UserSigRequest(BaseModel):
    user_id: str
    expire: int = 3600


class UserSigResponse(BaseModel):
    sdk_app_id: int
    user_id: str
    user_sig: str
    expire: int


@router.post("/usersig", response_model=UserSigResponse)
def create_usersig(req: UserSigRequest) -> UserSigResponse:
    if settings.TRTC_SDK_APP_ID <= 0 or not settings.TRTC_SDK_SECRET_KEY:
        raise HTTPException(status_code=500, detail="TRTC config missing: TRTC_SDK_APP_ID/TRTC_SDK_SECRET_KEY")

    try:
        user_sig = _gen_usersig(settings.TRTC_SDK_APP_ID, req.user_id, settings.TRTC_SDK_SECRET_KEY, req.expire)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

    return UserSigResponse(
        sdk_app_id=settings.TRTC_SDK_APP_ID,
        user_id=req.user_id,
        user_sig=user_sig,
        expire=req.expire,
    )


class StartAIConversationRequest(BaseModel):
    room_id: str
    room_id_type: int = 1
    target_user_id: str
    session_id: str

    bot_user_id: Optional[str] = "user_bot"
    max_idle_time: int = 120

    stt_language: str = "zh"

    llm_config: Optional[dict[str, Any]] = None
    tts_config: dict[str, Any]

    turn_detection_mode: int = 3


class StartAIConversationResponse(BaseModel):
    task_id: str


def _build_default_llm_config() -> dict[str, Any]:
    if not settings.OPENAI_API_KEY:
        raise ValueError("OPENAI_API_KEY missing; provide llm_config in request")

    base = settings.OPENAI_BASE_URL.rstrip("/")
    return {
        "LLMType": "openai",
        "Model": settings.MODEL_NAME,
        "APIKey": settings.OPENAI_API_KEY,
        "APIUrl": f"{base}/chat/completions",
        "Streaming": True,
        "History": 10,
        "HistoryMode": 1,
    }


@router.post("/ai/start", response_model=StartAIConversationResponse)
def start_ai_conversation(req: StartAIConversationRequest) -> StartAIConversationResponse:
    if settings.TRTC_SDK_APP_ID <= 0 or not settings.TRTC_SDK_SECRET_KEY:
        raise HTTPException(status_code=500, detail="TRTC config missing: TRTC_SDK_APP_ID/TRTC_SDK_SECRET_KEY")
    if not settings.TENCENTCLOUD_SECRET_ID or not settings.TENCENTCLOUD_SECRET_KEY:
        raise HTTPException(status_code=500, detail="TencentCloud API credential missing: TENCENTCLOUD_SECRET_ID/TENCENTCLOUD_SECRET_KEY")

    # StartAIConversation 当前接口要求 RoomId 为 string
    if req.room_id_type != 1:
        raise HTTPException(status_code=400, detail="room_id_type must be 1 (string) for StartAIConversation")
    room_id_value: Any = str(req.room_id)

    bot_user_id = req.bot_user_id or "user_bot"
    try:
        bot_user_sig = _gen_usersig(settings.TRTC_SDK_APP_ID, bot_user_id, settings.TRTC_SDK_SECRET_KEY, 3600)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"bot usersig error: {e}")

    llm_cfg = req.llm_config or _build_default_llm_config()

    tts_cfg = dict(req.tts_config or {})
    if "TTSType" not in tts_cfg:
        tts_cfg = _build_default_tts_config()

    allowed_tts_types = {"flow", "tencent", "minimax", "azure", "cartesia", "elevenlabs"}
    if tts_cfg.get("TTSType") not in allowed_tts_types:
        raise HTTPException(status_code=400, detail="invalid TTSConfig.TTSType")

    try:
        cred = Credential(settings.TENCENTCLOUD_SECRET_ID, settings.TENCENTCLOUD_SECRET_KEY)
        http_profile = HttpProfile()
        http_profile.endpoint = "trtc.tencentcloudapi.com"
        client_profile = ClientProfile()
        client_profile.httpProfile = http_profile
        client = trtc_client.TrtcClient(cred, settings.TENCENTCLOUD_REGION, client_profile)

        r = models.StartAIConversationRequest()
        params = {
            "SdkAppId": settings.TRTC_SDK_APP_ID,
            "RoomId": room_id_value,
            "RoomIdType": 1,
            "AgentConfig": {
                "UserId": bot_user_id,
                "UserSig": bot_user_sig,
                "MaxIdleTime": req.max_idle_time,
                "TargetUserId": req.target_user_id,
                "TurnDetectionMode": req.turn_detection_mode,
            },
            "SessionId": req.session_id,
            "STTConfig": {"Language": req.stt_language},
            "LLMConfig": json.dumps(llm_cfg, ensure_ascii=False),
            "TTSConfig": json.dumps(tts_cfg, ensure_ascii=False),
        }
        r.from_json_string(json.dumps(params, ensure_ascii=False))
        resp = client.StartAIConversation(r)
        raw = json.loads(resp.to_json_string())
        task_id = None
        if isinstance(raw, dict):
            if isinstance(raw.get("Response"), dict):
                task_id = raw.get("Response", {}).get("TaskId")
            if not task_id:
                task_id = raw.get("TaskId")
        if not task_id:
            raise HTTPException(status_code=502, detail=f"StartAIConversation response missing TaskId: {raw}")
        return StartAIConversationResponse(task_id=task_id)
    except TencentCloudSDKException as e:
        raise HTTPException(status_code=502, detail=str(e))
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=502, detail=str(e))


class StopAIConversationRequest(BaseModel):
    task_id: str


class StopAIConversationResponse(BaseModel):
    ok: bool


@router.post("/ai/stop", response_model=StopAIConversationResponse)
def stop_ai_conversation(req: StopAIConversationRequest) -> StopAIConversationResponse:
    if not settings.TENCENTCLOUD_SECRET_ID or not settings.TENCENTCLOUD_SECRET_KEY:
        raise HTTPException(status_code=500, detail="TencentCloud API credential missing: TENCENTCLOUD_SECRET_ID/TENCENTCLOUD_SECRET_KEY")

    try:
        cred = Credential(settings.TENCENTCLOUD_SECRET_ID, settings.TENCENTCLOUD_SECRET_KEY)
        http_profile = HttpProfile()
        http_profile.endpoint = "trtc.tencentcloudapi.com"
        client_profile = ClientProfile()
        client_profile.httpProfile = http_profile
        client = trtc_client.TrtcClient(cred, settings.TENCENTCLOUD_REGION, client_profile)

        r = models.StopAIConversationRequest()
        r.from_json_string(json.dumps({"TaskId": req.task_id}))
        client.StopAIConversation(r)
        return StopAIConversationResponse(ok=True)
    except TencentCloudSDKException as e:
        raise HTTPException(status_code=502, detail=str(e))
