"""数据库模型"""
import uuid
from datetime import datetime
from sqlalchemy import Column, String, Text, DateTime, Boolean, ForeignKey, JSON, Integer
from sqlalchemy.orm import relationship
from app.database import Base

def generate_uuid():
    return str(uuid.uuid4())

class User(Base):
    __tablename__ = "users"
    
    id = Column(String(36), primary_key=True, default=generate_uuid)
    created_at = Column(DateTime, default=datetime.utcnow)
    nickname = Column(String(100), nullable=True)
    email = Column(String(200), nullable=True, unique=True)  # 邮箱
    password_hash = Column(String(200), nullable=True)  # 密码哈希
    is_guest = Column(Boolean, default=True)  # 是否是游客
    consent_medical = Column(Boolean, default=False)  # 医疗数据存储同意
    locale = Column(String(10), default="zh-CN")
    
    sessions = relationship("Session", back_populates="user", cascade="all, delete-orphan")
    summaries = relationship("Summary", back_populates="user", cascade="all, delete-orphan")

class Session(Base):
    __tablename__ = "sessions"
    
    id = Column(String(36), primary_key=True, default=generate_uuid)
    user_id = Column(String(36), ForeignKey("users.id"), nullable=False)
    title = Column(String(200), nullable=True)  # 会话标题
    started_at = Column(DateTime, default=datetime.utcnow)
    ended_at = Column(DateTime, nullable=True)
    is_active = Column(Boolean, default=True)
    
    user = relationship("User", back_populates="sessions")
    messages = relationship("Message", back_populates="session", cascade="all, delete-orphan")

class Message(Base):
    __tablename__ = "messages"
    
    id = Column(String(36), primary_key=True, default=generate_uuid)
    session_id = Column(String(36), ForeignKey("sessions.id"), nullable=False)
    role = Column(String(20), nullable=False)  # user, assistant, system
    content = Column(Text, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    msg_metadata = Column(JSON, nullable=True)  # 存储快捷回复、情绪标签等
    
    # 超时相关
    is_timeout_message = Column(Boolean, default=False)  # 是否是超时触发的消息
    timeout_count = Column(Integer, default=0)  # 第几次超时
    
    session = relationship("Session", back_populates="messages")

class Summary(Base):
    __tablename__ = "summaries"
    
    id = Column(String(36), primary_key=True, default=generate_uuid)
    user_id = Column(String(36), ForeignKey("users.id"), nullable=False)
    session_id = Column(String(36), nullable=True)
    summary_text = Column(Text, nullable=False)
    emotion_tags = Column(JSON, nullable=True)  # ["depressed", "anxious"]
    phq9 = Column(JSON, nullable=True)  # PHQ-9评估数据
    risk_flag = Column(String(20), default="none")  # none, low, moderate, high
    recommended_action = Column(String(50), nullable=True)  # continue, schedule_clinician, call_hotline
    created_at = Column(DateTime, default=datetime.utcnow)
    
    user = relationship("User", back_populates="summaries")

class TimerState(Base):
    """定时器状态表 - 用于追踪用户的超时状态"""
    __tablename__ = "timer_states"
    
    id = Column(String(36), primary_key=True, default=generate_uuid)
    session_id = Column(String(36), ForeignKey("sessions.id"), nullable=False, unique=True)
    last_ai_response_at = Column(DateTime, nullable=False)
    timeout_count = Column(Integer, default=0)  # 已超时次数
    is_user_typing = Column(Boolean, default=False)  # 用户是否正在输入
    next_timeout_seconds = Column(Integer, default=60)  # 下次超时秒数
    is_active = Column(Boolean, default=True)  # 定时器是否激活


class UserMemory(Base):
    __tablename__ = "user_memories"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    user_id = Column(String(36), ForeignKey("users.id"), nullable=False)
    assistant_id = Column(String(64), nullable=True)
    title = Column(String(200), nullable=True)
    content = Column(Text, nullable=False)
    viking_event_type = Column(String(64), nullable=True)
    viking_event_id = Column(String(128), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow)
    is_deleted = Column(Boolean, default=False)
