"""
AgentA: 实时对话 Agent

职责：
1. 0.2~0.8秒内必须出声（两段式回复）
2. 共情、安抚、追问、引导
3. 只读 State，不执行技能
4. 永远不等 AgentB 的结果

原则：先承接，再澄清，再补全
"""

import random
from typing import Optional, Dict, Any, List
from app.dual_agent.session_state import SessionState
from app.services.chat_service import chat_service


class AgentA:
    """实时对话 Agent"""
    
    # 第一段回复模板（0.2~0.8秒出声）
    FIRST_RESPONSE_TEMPLATES = {
        "psych": {
            "anxious": [
                "我在听，你说的这个真的挺难受的。",
                "我能感受到你的焦虑，别着急，慢慢说。",
                "嗯，我理解你现在的感受。"
            ],
            "sad": [
                "我听出来你真的很难过。",
                "我能感受到你的悲伤，我陪着你。",
                "嗯，这确实让人难过。"
            ],
            "angry": [
                "我理解你的感受。",
                "先深呼吸，慢慢说。",
                "我在听，别着急。"
            ],
            "neutral": [
                "我在听。",
                "嗯，继续说。",
                "我明白。"
            ]
        },
        "speaking": {
            "default": [
                "OK，我们来练口语。",
                "好的，我会慢一点带你。",
                "没问题，我们开始吧。"
            ]
        }
    }
    
    def __init__(self):
        pass
    
    async def generate_response(
        self,
        user_text: str,
        state: SessionState,
        history: List[Dict[str, str]]
    ) -> Dict[str, Any]:
        """
        生成两段式回复
        
        Returns:
            {
                "first_response": "第一段（立即播放）",
                "second_response": "第二段（1~3秒后补充）"
            }
        """
        # 第一段：立即承接（不调用 LLM，直接模板）
        first_response = self._get_first_response(state)
        
        # 第二段：根据 AgentB 的建议生成
        second_response = await self._generate_second_response(
            user_text, state, history
        )
        
        return {
            "first_response": first_response,
            "second_response": second_response
        }
    
    def _get_first_response(self, state: SessionState) -> str:
        """获取第一段回复（模板，不调用 LLM）"""
        mode = state.mode
        emotion = state.emotion.label
        
        if mode == "psych":
            templates = self.FIRST_RESPONSE_TEMPLATES["psych"].get(
                emotion,
                self.FIRST_RESPONSE_TEMPLATES["psych"]["neutral"]
            )
        else:
            templates = self.FIRST_RESPONSE_TEMPLATES["speaking"]["default"]
        
        return random.choice(templates)
    
    async def _generate_second_response(
        self,
        user_text: str,
        state: SessionState,
        history: List[Dict[str, str]]
    ) -> str:
        """生成第二段回复（可以调用 LLM，但要快）"""
        
        # 构建 System Prompt
        system_prompt = self._build_system_prompt(state)
        
        # 构建用户消息（包含 AgentB 的建议）
        user_message = self._build_user_message(user_text, state)
        
        # 调用快速 LLM
        try:
            response = await chat_service.generate_fast_voice_reply(
                user_message=user_message,
                history=history[-5:] if history else []  # 只用最近 5 轮
            )
            return response
        except Exception as e:
            print(f"❌ [AgentA] LLM error: {e}")
            # 降级：使用默认回复
            return self._get_fallback_response(state)
    
    def _build_system_prompt(self, state: SessionState) -> str:
        """构建 System Prompt"""
        mode = state.mode
        
        base_prompt = """你是实时语音陪伴/陪练助手。

核心原则：
1. 必须先回应再思考
2. 每次最多 1~2 句话
3. 多问问题引导用户说
4. 不要长篇大论
5. 不要下结论

"""
        
        if mode == "psych":
            base_prompt += """
当前模式：心理陪伴

你的任务：
- 共情、安抚、追问、引导
- 帮助用户具体化问题
- 引导用户找到可控行动
- 不做诊断，不下结论

对话策略：共情 → 具体化 → 可控行动 → 小步承诺
"""
        else:
            base_prompt += """
当前模式：口语陪练

你的任务：
- 对话练习、角色扮演、复述、跟读
- 轻量纠错（只纠一个点）
- 给替代表达
- 不讲大道理

纠错原则：即时轻纠错，不阻塞对话
"""
        
        # 添加 AgentB 的建议
        if state.agentB_advice.next_question:
            base_prompt += f"\n\n当前建议：{state.agentB_advice.next_question}"
        
        if state.agentB_advice.must_do:
            base_prompt += f"\n必须做：{', '.join(state.agentB_advice.must_do)}"
        
        return base_prompt
    
    def _build_user_message(self, user_text: str, state: SessionState) -> str:
        """构建用户消息"""
        message = f"用户说：{user_text}"
        
        # 添加上下文信息
        if state.memory_summary:
            message += f"\n\n背景：{state.memory_summary}"
        
        # 添加情绪信息
        if state.emotion.label != "neutral":
            message += f"\n当前情绪：{state.emotion.label}（{state.emotion.score:.2f}）"
        
        # 添加口语陪练信息
        if state.mode == "speaking" and state.speaking_coach.last_feedback:
            message += f"\n上次反馈：{state.speaking_coach.last_feedback}"
        
        return message
    
    def _get_fallback_response(self, state: SessionState) -> str:
        """降级回复（LLM 失败时）"""
        mode = state.mode
        
        if mode == "psych":
            return "你能再详细说说吗？"
        else:
            return "我们继续练习吧。"
    
    def should_use_agentB_advice(self, state: SessionState) -> bool:
        """判断是否应该使用 AgentB 的建议"""
        # 如果 AgentB 的建议是最新的（turn_id 匹配），则使用
        return state.agentB_advice.updated_turn >= state.turn_id - 1


# 全局实例
agent_a = AgentA()
