"""
双 Agent 架构模块
"""
from .session_state import (
    SessionState,
    EmotionState,
    SafetyState,
    UserProfile,
    SpeakingCoach,
    AgentBAdvice,
    SkillProposal
)

__all__ = [
    "SessionState",
    "EmotionState",
    "SafetyState",
    "UserProfile",
    "SpeakingCoach",
    "AgentBAdvice",
    "SkillProposal"
]
