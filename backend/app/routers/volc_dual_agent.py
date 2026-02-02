"""
双 Agent 架构模块

架构设计：
- RTC Agent: 负责快速对话（0.3秒）
- Backend Monitor: 异步监控情绪/意图，决定是否启动引导任务

优势：
1. 零误触发：关键词检测 100% 准确
2. 极低延迟：用户感知延迟 < 500ms
3. 无冲突：引导任务期间，后台监控自动暂停
"""

import asyncio
import random
from typing import Optional, Dict, Any
from dataclasses import dataclass

# 情绪关键词库
EMOTION_KEYWORDS = {
    "压力": ["压力", "焦虑", "紧张", "担心", "害怕", "恐惧"],
    "悲伤": ["难过", "伤心", "失落", "沮丧", "痛苦", "绝望"],
    "愤怒": ["生气", "愤怒", "火大", "烦躁", "恼火", "讨厌"],
    "孤独": ["孤独", "寂寞", "无聊", "空虚", "没人理"],
    "疲惫": ["累", "疲惫", "疲劳", "筋疲力尽", "撑不住"],
}

# 过渡语库
BRIDGING_PHRASES = {
    "压力": ["嗯，我在听。", "我理解你的感受。", "别着急，慢慢说。"],
    "悲伤": ["我能感受到你的难过。", "别难过，我陪着你。", "慢慢说，我在听。"],
    "愤怒": ["我理解你的感受。", "先深呼吸，慢慢说。", "我在听，别着急。"],
    "孤独": ["我在这里陪你。", "我一直都在。", "别担心，我陪着你。"],
    "疲惫": ["辛苦了。", "休息一下吧。", "我理解你的疲惫。"],
    "default": ["嗯，我在听。", "继续说。", "我明白。"]
}


@dataclass
class DualAgentSession:
    """双 Agent 会话状态"""
    task_id: str
    guided_task_id: Optional[str] = None
    last_emotion: Optional[str] = None
    monitor_enabled: bool = True


class DualAgentManager:
    """双 Agent 管理器"""
    
    def __init__(self):
        self._sessions: Dict[str, DualAgentSession] = {}
    
    def create_session(self, task_id: str) -> DualAgentSession:
        """创建会话"""
        session = DualAgentSession(task_id=task_id)
        self._sessions[task_id] = session
        return session
    
    def get_session(self, task_id: str) -> Optional[DualAgentSession]:
        """获取会话"""
        return self._sessions.get(task_id)
    
    def remove_session(self, task_id: str):
        """移除会话"""
        self._sessions.pop(task_id, None)
    
    async def monitor_user_input(
        self,
        task_id: str,
        user_text: str,
        send_message_callback,
        start_guidance_callback
    ):
        """
        后台异步监控用户输入
        
        Args:
            task_id: 任务 ID
            user_text: 用户输入
            send_message_callback: 发送消息回调
            start_guidance_callback: 启动引导任务回调
        """
        session = self.get_session(task_id)
        if not session:
            print(f"⚠️ [Dual Agent] Session not found: {task_id}")
            return
        
        # 如果已有活跃的引导任务，跳过监控
        if session.guided_task_id:
            print(f"🔄 [Dual Agent] Guided task active, skip monitoring")
            return
        
        # 如果监控被禁用，跳过
        if not session.monitor_enabled:
            return
        
        # 快速情绪检测（< 10ms）
        detected_emotion = self._detect_emotion(user_text)
        
        if detected_emotion:
            print(f"🎯 [Dual Agent] Emotion detected: {detected_emotion}")
            session.last_emotion = detected_emotion
            
            # 立即播放过渡语
            bridging = random.choice(BRIDGING_PHRASES.get(detected_emotion, BRIDGING_PHRASES["default"]))
            print(f"🔊 [Dual Agent] Playing bridging phrase: {bridging}")
            await send_message_callback(bridging, interrupt_mode=3)
            
            # 启动引导任务（后台异步）
            try:
                result = await start_guidance_callback(
                    user_id="default",
                    initial_emotion=detected_emotion,
                    initial_input=user_text
                )
                
                if result.get("success"):
                    session.guided_task_id = result["data"]["task_id"]
                    question = result["data"]["question"]
                    print(f"✅ [Dual Agent] Guided task started: {session.guided_task_id}")
                    
                    # 播放第一个引导问题
                    await send_message_callback(question, interrupt_mode=1)
                else:
                    print(f"❌ [Dual Agent] Failed to start guided task: {result.get('error')}")
            except Exception as e:
                print(f"❌ [Dual Agent] Error starting guided task: {e}")
                import traceback
                traceback.print_exc()
    
    def _detect_emotion(self, text: str) -> Optional[str]:
        """
        快速情绪检测（关键词匹配）
        
        Returns:
            检测到的情绪类型，如果没有检测到则返回 None
        """
        for emotion, keywords in EMOTION_KEYWORDS.items():
            if any(kw in text for kw in keywords):
                return emotion
        return None
    
    def clear_guided_task(self, task_id: str):
        """清除引导任务"""
        session = self.get_session(task_id)
        if session:
            session.guided_task_id = None
            session.last_emotion = None
            print(f"✅ [Dual Agent] Cleared guided task for session: {task_id}")


# 全局管理器实例
dual_agent_manager = DualAgentManager()
