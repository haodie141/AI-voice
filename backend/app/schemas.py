"""Pydantic模型定义"""
from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime

# ========== 用户相关 ==========
class UserCreate(BaseModel):
    nickname: Optional[str] = None
    consent_medical: bool = False

class UserRegister(BaseModel):
    nickname: str
    email: str
    password: str

class UserLogin(BaseModel):
    email: str
    password: str

class UserResponse(BaseModel):
    id: str
    nickname: Optional[str]
    email: Optional[str] = None
    is_guest: bool = True
    created_at: datetime
    
    class Config:
        from_attributes = True

# ========== 会话相关 ==========
class SessionCreate(BaseModel):
    title: Optional[str] = None

class SessionResponse(BaseModel):
    id: str
    user_id: str
    title: Optional[str]
    started_at: datetime
    is_active: bool
    
    class Config:
        from_attributes = True

class SessionListItem(BaseModel):
    id: str
    title: Optional[str]
    started_at: datetime
    last_message: Optional[str] = None
    
    class Config:
        from_attributes = True

# ========== 消息相关 ==========
class MessageCreate(BaseModel):
    content: str
    is_quick_reply: bool = False  # 是否是快捷回复
    reasoning: Optional[bool] = False # 深度思考模式
    drawing: Optional[bool] = False # 绘图模式

class MessageResponse(BaseModel):
    id: str
    role: str
    content: str
    created_at: datetime
    metadata: Optional[dict] = None
    is_timeout_message: bool = False
    
    class Config:
        from_attributes = True
    
    @classmethod
    def from_db_model(cls, msg):
        """从数据库模型创建响应"""
        return cls(
            id=msg.id,
            role=msg.role,
            content=msg.content,
            created_at=msg.created_at,
            metadata=msg.msg_metadata if isinstance(msg.msg_metadata, dict) else None,
            is_timeout_message=msg.is_timeout_message
        )

class QuickReply(BaseModel):
    text: str
    tag: Optional[str] = None  # 标签，如 "breathing", "sleep", "crisis"

class AIResponse(BaseModel):
    """AI回复的完整结构"""
    message: MessageResponse
    quick_replies: List[QuickReply]
    summary: Optional[str] = None
    emotion_tags: List[str] = []
    risk_flag: str = "none"
    recommended_action: Optional[str] = None
    crisis_info: Optional[dict] = None  # 危机信息（如热线）
    timer_seconds: int = 60  # 下次超时秒数

# ========== 定时器相关 ==========
class TimerStateResponse(BaseModel):
    is_active: bool
    next_timeout_seconds: int
    timeout_count: int
    last_ai_response_at: datetime

class UserTypingRequest(BaseModel):
    is_typing: bool

# ========== 超时触发 ==========
class TimeoutRequest(BaseModel):
    session_id: str
    timeout_count: int  # 第几次超时

# ========== 聊天历史 ==========
class ChatHistoryResponse(BaseModel):
    session: SessionResponse
    messages: List[MessageResponse]
    has_more: bool = False


# ========== 记忆库（长期记忆）==========
class MemoryCreateRequest(BaseModel):
    user_id: str
    content: str
    title: Optional[str] = None
    profile_type: str = "profile_v1"
    assistant_id: str = "ai_bot"
    created_at: datetime = Field(default_factory=datetime.utcnow)


class MemoryUpdateRequest(BaseModel):
    content: str
    title: Optional[str] = None
    updated_at: datetime = Field(default_factory=datetime.utcnow)


class MemoryItemResponse(BaseModel):
    id: str
    title: str = ""
    content: str
    meta: Optional[dict] = None


class MemoryListResponse(BaseModel):
    items: List[MemoryItemResponse]
    raw: Optional[dict] = None
