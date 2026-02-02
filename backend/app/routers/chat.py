"""聊天API路由"""
import json
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List

from app.database import get_db
from app.schemas import (
    UserCreate, UserRegister, UserLogin, UserResponse,
    SessionCreate, SessionResponse, SessionListItem,
    MessageCreate, MessageResponse, AIResponse, ChatHistoryResponse,
    UserTypingRequest, TimeoutRequest, TimerStateResponse
)
import hashlib
from app.services.chat_service import chat_service

router = APIRouter(prefix="/api/chat", tags=["chat"])

# ========== 用户相关 ==========
@router.post("/users", response_model=UserResponse)
async def create_user(
    user_data: UserCreate,
    db: AsyncSession = Depends(get_db)
):
    """创建新用户"""
    user = await chat_service.create_user(db, user_data.nickname)
    return user

@router.get("/users/{user_id}", response_model=UserResponse)
async def get_user(
    user_id: str,
    db: AsyncSession = Depends(get_db)
):
    """获取用户信息"""
    user = await chat_service.get_user(db, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="用户不存在")
    return user

@router.post("/users/register", response_model=UserResponse)
async def register_user(
    user_data: UserRegister,
    db: AsyncSession = Depends(get_db)
):
    """用户注册"""
    # 检查邮箱是否已存在
    existing = await chat_service.get_user_by_email(db, user_data.email)
    if existing:
        raise HTTPException(status_code=400, detail="该邮箱已被注册")
    
    # 创建用户
    password_hash = hashlib.sha256(user_data.password.encode()).hexdigest()
    user = await chat_service.create_registered_user(
        db, user_data.nickname, user_data.email, password_hash
    )
    return user

@router.post("/users/login", response_model=UserResponse)
async def login_user(
    user_data: UserLogin,
    db: AsyncSession = Depends(get_db)
):
    """用户登录"""
    user = await chat_service.get_user_by_email(db, user_data.email)
    if not user:
        raise HTTPException(status_code=401, detail="邮箱或密码错误")
    
    password_hash = hashlib.sha256(user_data.password.encode()).hexdigest()
    if user.password_hash != password_hash:
        raise HTTPException(status_code=401, detail="邮箱或密码错误")
    
    return user

# ========== 会话相关 ==========
@router.post("/sessions", response_model=SessionResponse)
async def create_session(
    user_id: str,
    session_data: SessionCreate,
    db: AsyncSession = Depends(get_db)
):
    """创建新会话"""
    user = await chat_service.get_user(db, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="用户不存在")
    
    session = await chat_service.create_session(db, user_id, session_data.title)
    return session

@router.get("/sessions", response_model=List[SessionListItem])
async def get_sessions(
    user_id: str,
    db: AsyncSession = Depends(get_db)
):
    """获取用户会话列表"""
    sessions = await chat_service.get_user_sessions(db, user_id)
    result = []
    for s in sessions:
        messages = await chat_service.get_session_messages(db, s.id, limit=1)
        last_msg = messages[0].content[:50] if messages else None
        result.append(SessionListItem(
            id=s.id,
            title=s.title,
            started_at=s.started_at,
            last_message=last_msg
        ))
    return result

@router.get("/sessions/{session_id}", response_model=ChatHistoryResponse)
async def get_session_history(
    session_id: str,
    db: AsyncSession = Depends(get_db)
):
    """获取会话历史"""
    session = await chat_service.get_session(db, session_id)
    if not session:
        raise HTTPException(status_code=404, detail="会话不存在")
    
    messages = await chat_service.get_session_messages(db, session_id)
    # 转换消息格式
    message_responses = [MessageResponse.from_db_model(msg) for msg in messages]
    return ChatHistoryResponse(
        session=session,
        messages=message_responses,
        has_more=len(messages) >= 50
    )

@router.delete("/sessions/{session_id}")
async def delete_session(
    session_id: str,
    db: AsyncSession = Depends(get_db)
):
    """删除会话"""
    session = await chat_service.get_session(db, session_id)
    if not session:
        raise HTTPException(status_code=404, detail="会话不存在")
    
    await chat_service.delete_session(db, session_id)
    return {"success": True, "message": "会话已删除"}

# ========== 消息相关 ==========
@router.post("/sessions/{session_id}/messages", response_model=AIResponse)
async def send_message(
    session_id: str,
    message_data: MessageCreate,
    db: AsyncSession = Depends(get_db)
):
    """发送消息并获取AI回复"""
    session = await chat_service.get_session(db, session_id)
    if not session:
        raise HTTPException(status_code=404, detail="会话不存在")
    
    response = await chat_service.generate_response(
        db=db,
        session_id=session_id,
        user_message=message_data.content,
        is_timeout=False
    )
    return response

@router.post("/sessions/{session_id}/messages/stream")
async def send_message_stream(
    session_id: str,
    message_data: MessageCreate,
    db: AsyncSession = Depends(get_db)
):
    """发送消息并获取AI流式回复"""
    session = await chat_service.get_session(db, session_id)
    if not session:
        raise HTTPException(status_code=404, detail="会话不存在")
    
    async def event_generator():
        async for chunk in chat_service.generate_response_stream(
            db=db,
            session_id=session_id,
            user_message=message_data.content,
            is_timeout=False,
            reasoning=message_data.reasoning,
            drawing=message_data.drawing
        ):
            yield f"data: {json.dumps(chunk, ensure_ascii=False)}\n\n"
    
    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no"
        }
    )

# ========== 定时器相关 ==========
@router.post("/sessions/{session_id}/typing")
async def update_typing_status(
    session_id: str,
    typing_data: UserTypingRequest,
    db: AsyncSession = Depends(get_db)
):
    """更新用户输入状态（停止/恢复计时器）"""
    await chat_service.update_typing_status(db, session_id, typing_data.is_typing)
    return {"status": "ok", "is_typing": typing_data.is_typing}

@router.get("/sessions/{session_id}/timer", response_model=TimerStateResponse)
async def get_timer_state(
    session_id: str,
    db: AsyncSession = Depends(get_db)
):
    """获取当前定时器状态"""
    timer_state = await chat_service.get_timer_state(db, session_id)
    if not timer_state:
        raise HTTPException(status_code=404, detail="定时器状态不存在")
    return TimerStateResponse(
        is_active=timer_state.is_active,
        next_timeout_seconds=timer_state.next_timeout_seconds,
        timeout_count=timer_state.timeout_count,
        last_ai_response_at=timer_state.last_ai_response_at
    )

@router.post("/sessions/{session_id}/timeout", response_model=AIResponse)
async def trigger_timeout(
    session_id: str,
    timeout_data: TimeoutRequest,
    db: AsyncSession = Depends(get_db)
):
    """触发超时跟进消息"""
    session = await chat_service.get_session(db, session_id)
    if not session:
        raise HTTPException(status_code=404, detail="会话不存在")
    
    # 检查是否允许超时触发
    timer_state = await chat_service.get_timer_state(db, session_id)
    if timer_state and timer_state.is_user_typing:
        raise HTTPException(status_code=400, detail="用户正在输入，不触发超时")
    
    response = await chat_service.generate_response(
        db=db,
        session_id=session_id,
        user_message="",
        is_timeout=True,
        timeout_count=timeout_data.timeout_count
    )
    return response

# ========== 摘要相关 ==========
@router.post("/sessions/{session_id}/summary")
async def generate_summary(
    session_id: str,
    db: AsyncSession = Depends(get_db)
):
    """手动触发生成会话摘要"""
    summary = await chat_service.generate_summary(db, session_id)
    if not summary:
        raise HTTPException(status_code=500, detail="生成摘要失败")
    return {
        "id": summary.id,
        "summary": summary.summary_text,
        "emotion_tags": summary.emotion_tags,
        "risk_flag": summary.risk_flag
    }
