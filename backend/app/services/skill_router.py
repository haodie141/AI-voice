import re
import logging
from typing import Dict, Any, List, Optional
from app.services.skill_manager import skill_manager
from app.services.chat_service import chat_service

logger = logging.getLogger(__name__)

class SkillRouter:
    """Skill 语义分发路由 - 决定用户意图该流向哪个 Skill 或工作流"""

    def __init__(self):
        # 定义极速响应意图（处理简单问答，无需工作流介入）
        self.fast_patterns = {
            "identity": re.compile(r"(你是谁|叫什么|身份|谁啊|哪位)"),
            "greeting": re.compile(r"^(你好|哈喽|在吗|早上好|下午好|晚上好)$"),
        }
        # 定义复杂意图关键词映射
        self.intent_patterns = {
            "health": re.compile(r"(舒服|疼|医生|药|病|检查|报告|过敏|症状)"),
            "timer": re.compile(r"(提醒|闹钟|点钟|叫醒|计时)"),
            "location": re.compile(r"(在哪里|地址|位置|地图|怎么走|远不远)"),
            "story": re.compile(r"(讲个故事|睡不着|童话|讲讲)"),
        }

    async def route_and_execute(
        self, 
        user_id: str, 
        text: str, 
        history: List[Dict[str, str]] = None
    ) -> str:
        """根据意图分发并执行具体的 Skill"""
        import time
        start_time = time.perf_counter()
        
        # 1. 优先检查“极速路径” (Fast Path)
        for intent, pattern in self.fast_patterns.items():
            if pattern.search(text):
                logger.info(f"⚡ [Latency] Fast Path Match: {intent}")
                reply = await chat_service.generate_fast_voice_reply(
                    user_id=user_id,
                    user_message=text,
                    history=history
                )
                elapsed = (time.perf_counter() - start_time) * 1000
                print(f"⏱️ [Latency] Fast Path Total: {elapsed:.2f}ms (Intent: {intent})")
                return reply

        intent = self._detect_intent(text)
        logger.info(f"🎯 Detected Intent: {intent} for text: {text[:20]}")

        # 2. 优先流向本地工作流
        wf_start = time.perf_counter()
        try:
            reply = await skill_manager.run_local_workflow(user_id, text, history)
        except Exception as e:
            logger.error(f"❌ Local workflow failed in SkillRouter: {e}")
            reply = None
            
        wf_elapsed = (time.perf_counter() - wf_start) * 1000
        
        if reply:
            total_elapsed = (time.perf_counter() - start_time) * 1000
            print(f"⏱️ [Latency] Workflow Path Total: {total_elapsed:.2f}ms (WF Cost: {wf_elapsed:.2f}ms)")
            return reply

        # 3. 兜底 (当工作流失败或未命中意图时)
        logger.info("⚠️ Falling back to FastLLM due to workflow failure or no-reply")
        fallback_start = time.perf_counter()
        reply = await chat_service.generate_fast_voice_reply(
            user_id=user_id,
            user_message=text,
            history=history
        )
        fallback_elapsed = (time.perf_counter() - fallback_start) * 1000
        total_elapsed = (time.perf_counter() - start_time) * 1000
        print(f"⏱️ [Latency] Fallback Path Total: {total_elapsed:.2f}ms (Flash Cost: {fallback_elapsed:.2f}ms)")
        return reply

    def _detect_intent(self, text: str) -> str:
        for intent, pattern in self.intent_patterns.items():
            if pattern.search(text):
                return intent
        return "general"

skill_router = SkillRouter()
