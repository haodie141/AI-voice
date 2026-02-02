"""
会话状态存储服务

使用内存字典模拟 Redis（生产环境替换为真实 Redis）
"""

import json
from typing import Dict, Optional
from datetime import datetime
from app.dual_agent.session_state import SessionState


class StateStore:
    """状态存储（内存版，生产环境用 Redis）"""
    
    def __init__(self):
        self._store: Dict[str, SessionState] = {}
    
    def get(self, session_id: str) -> Optional[SessionState]:
        """获取会话状态"""
        return self._store.get(session_id)
    
    def set(self, session_id: str, state: SessionState):
        """设置会话状态"""
        state.updated_at = datetime.now().timestamp()
        self._store[session_id] = state
    
    def create(self, session_id: str, user_id: str, mode: str = "psych") -> SessionState:
        """创建新会话"""
        state = SessionState(
            session_id=session_id,
            user_id=user_id,
            mode=mode,
            created_at=datetime.now().timestamp(),
            updated_at=datetime.now().timestamp()
        )
        self._store[session_id] = state
        return state
    
    def delete(self, session_id: str):
        """删除会话"""
        self._store.pop(session_id, None)
    
    def exists(self, session_id: str) -> bool:
        """检查会话是否存在"""
        return session_id in self._store


# 全局实例
state_store = StateStore()
