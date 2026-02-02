"""
双 Agent 会话状态数据结构

核心设计：
- SessionState 是整个系统的"大脑"
- AgentA 只读，AgentB 可写
- 所有状态变更都带 turn_id，避免并发冲突
"""

from dataclasses import dataclass, field, asdict
from typing import Dict, List, Optional, Any
from datetime import datetime
import json


@dataclass
class EmotionState:
    """情绪状态"""
    label: str = "neutral"  # neutral, anxious, sad, angry, happy
    score: float = 0.0  # 0.0 ~ 1.0
    updated_at: float = 0.0


@dataclass
class SafetyState:
    """安全风险状态"""
    risk: str = "low"  # low, medium, high
    reason: str = ""
    last_check_turn: int = 0


@dataclass
class UserProfile:
    """用户画像"""
    name: str = "用户"
    level: str = "A2"  # 口语水平
    goals: List[str] = field(default_factory=list)
    preferences: Dict[str, Any] = field(default_factory=dict)


@dataclass
class SpeakingCoach:
    """口语陪练状态"""
    topic: str = ""
    roleplay_role: str = ""
    common_errors: List[str] = field(default_factory=list)
    last_feedback: str = ""
    score: Dict[str, int] = field(default_factory=dict)  # fluency, grammar, pronunciation


@dataclass
class AgentBAdvice:
    """AgentB 给 AgentA 的建议"""
    next_question: str = ""
    style: str = "gentle"  # gentle, encouraging, professional
    should_slow_down: bool = False
    must_do: List[str] = field(default_factory=list)  # reflect, normalize_emotion, etc.
    updated_turn: int = 0


@dataclass
class SkillProposal:
    """技能提案"""
    skill: str
    args: Dict[str, Any]
    confidence: float
    need_confirmation: bool
    dedupe_key: str
    status: str = "queued"  # queued, confirmed, executed, rejected


@dataclass
class SessionState:
    """会话状态（核心数据结构）"""
    
    # 基础信息
    session_id: str
    user_id: str
    mode: str = "psych"  # psych（心理陪伴）, speaking（口语陪练）
    
    # 当前轮次
    turn_id: int = 0
    
    # 情绪与安全
    emotion: EmotionState = field(default_factory=EmotionState)
    safety: SafetyState = field(default_factory=SafetyState)
    
    # 用户画像
    user_profile: UserProfile = field(default_factory=UserProfile)
    
    # 口语陪练
    speaking_coach: SpeakingCoach = field(default_factory=SpeakingCoach)
    
    # 记忆总结
    memory_summary: str = ""
    
    # AgentB 的建议
    agentB_advice: AgentBAdvice = field(default_factory=AgentBAdvice)
    
    # 待执行的技能
    pending_actions: List[SkillProposal] = field(default_factory=list)
    
    # 最近的对话历史（用于 AgentB 分析）
    recent_turns: List[Dict[str, Any]] = field(default_factory=list)
    
    # 时间戳
    created_at: float = 0.0
    updated_at: float = 0.0
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典（用于 Redis 存储）"""
        return {
            "session_id": self.session_id,
            "user_id": self.user_id,
            "mode": self.mode,
            "turn_id": self.turn_id,
            "emotion": asdict(self.emotion),
            "safety": asdict(self.safety),
            "user_profile": asdict(self.user_profile),
            "speaking_coach": asdict(self.speaking_coach),
            "memory_summary": self.memory_summary,
            "agentB_advice": asdict(self.agentB_advice),
            "pending_actions": [asdict(p) for p in self.pending_actions],
            "recent_turns": self.recent_turns,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "SessionState":
        """从字典创建（用于 Redis 读取）"""
        return cls(
            session_id=data["session_id"],
            user_id=data["user_id"],
            mode=data.get("mode", "psych"),
            turn_id=data.get("turn_id", 0),
            emotion=EmotionState(**data.get("emotion", {})),
            safety=SafetyState(**data.get("safety", {})),
            user_profile=UserProfile(**data.get("user_profile", {})),
            speaking_coach=SpeakingCoach(**data.get("speaking_coach", {})),
            memory_summary=data.get("memory_summary", ""),
            agentB_advice=AgentBAdvice(**data.get("agentB_advice", {})),
            pending_actions=[
                SkillProposal(**p) for p in data.get("pending_actions", [])
            ],
            recent_turns=data.get("recent_turns", []),
            created_at=data.get("created_at", 0.0),
            updated_at=data.get("updated_at", 0.0),
        )
    
    def add_turn(self, user_text: str, agent_text: str = ""):
        """添加对话轮次"""
        self.turn_id += 1
        self.recent_turns.append({
            "turn_id": self.turn_id,
            "user": user_text,
            "agent": agent_text,
            "timestamp": datetime.now().timestamp()
        })
        # 只保留最近 20 轮
        if len(self.recent_turns) > 20:
            self.recent_turns = self.recent_turns[-20:]
        self.updated_at = datetime.now().timestamp()
    
    def add_pending_action(self, proposal: SkillProposal):
        """添加待执行技能"""
        # 去重
        existing = [p for p in self.pending_actions if p.dedupe_key == proposal.dedupe_key]
        if existing:
            return
        
        # 最多保留 3 个待执行
        if len(self.pending_actions) >= 3:
            self.pending_actions = self.pending_actions[-2:]
        
        self.pending_actions.append(proposal)
        self.updated_at = datetime.now().timestamp()
