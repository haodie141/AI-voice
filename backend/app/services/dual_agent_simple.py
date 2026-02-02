"""
双 Agent 简化版协调器

核心设计：
- AgentA = RTC 官方 LLM（不需要我们实现，直接用火山 RTC）
- AgentB = 后台调度器（事件触发 + 定时兜底）

工作流程：
1. 用户输入 → RTC LLM 自动回复（0.3秒）
2. ASR Final → 触发 AgentB 分析（异步，不阻塞）
3. AgentB 更新 State → RTC LLM 下次回复时使用
"""

from typing import Dict, Any, Optional
from app.dual_agent.session_state import SessionState
from app.services.state_store import state_store
from app.services.agent_b_scheduler import agent_b_scheduler


class DualAgentSimple:
    """双 Agent 简化版协调器"""
    
    def create_session(
        self,
        session_id: str,
        user_id: str,
        mode: str = "psych"
    ) -> SessionState:
        """
        创建新会话
        
        Args:
            session_id: 会话 ID
            user_id: 用户 ID
            mode: 模式（psych/speaking）
        """
        # 创建状态
        state = state_store.create(session_id, user_id, mode)
        
        # 启动 AgentB 定时任务
        agent_b_scheduler.start_timer(session_id, mode)
        
        print(f"✅ [DualAgent] Session created: {session_id} (mode: {mode})")
        return state
    
    async def delete_session(self, session_id: str):
        """删除会话并生成总结报告"""
        print(f"🗑️ [DualAgent] Deleting session: {session_id}")
        
        # 停止定时任务
        print(f"⏰ [DualAgent] Stopping timer for session: {session_id}")
        agent_b_scheduler.stop_timer(session_id)
        
        # 生成总结报告
        state = state_store.get(session_id)
        if state and len(state.recent_turns) > 0:
            try:
                summary = await agent_b.summarize_session(state)
                print(f"📊 [Dual Agent] Session Summary:")
                print(f"   - Total turns: {state.turn_id}")
                print(f"   - Final emotion: {state.emotion.label}")
                print(f"   - Safety level: {state.safety.risk}")
                print(f"   - Summary: {summary[:100]}...")
            except Exception as e:
                print(f"⚠️ [Dual Agent] Failed to generate summary: {e}")
        
        # 删除状态
        print(f"🗑️ [DualAgent] Deleting state from store: {session_id}")
        state_store.delete(session_id)
        
        print(f"✅ [DualAgent] Session deleted: {session_id}")
    
    async def on_user_input(
        self,
        session_id: str,
        user_text: str,
        is_final: bool = True,
        speech_duration: float = 0.0
    ):
        """
        用户输入事件
        
        Args:
            session_id: 会话 ID
            user_text: 用户输入文本
            is_final: 是否是 ASR Final
            speech_duration: 语音时长（秒）
        """
        # 获取状态
        state = state_store.get(session_id)
        if not state:
            print(f"⚠️ [DualAgent] Session not found: {session_id}")
            return
        
        # 更新轮次
        state.add_turn(user_text)
        state_store.set(session_id, state)
        
        # 如果是 ASR Final，触发 AgentB
        if is_final:
            await agent_b_scheduler.on_asr_final(
                session_id,
                user_text,
                speech_duration
            )
    
    def get_state(self, session_id: str) -> Optional[SessionState]:
        """获取会话状态"""
        return state_store.get(session_id)
    
    def get_system_prompt_hint(self, session_id: str) -> str:
        """
        获取给 RTC LLM 的 System Prompt 提示
        
        这个方法返回 AgentB 的建议，可以注入到 RTC 的 System Prompt 中
        """
        state = state_store.get(session_id)
        if not state:
            return ""
        
        hints = []
        
        # 添加情绪信息
        if state.emotion.label != "neutral":
            hints.append(f"用户当前情绪：{state.emotion.label}")
        
        # 添加安全风险信息
        if state.safety.risk == "high":
            hints.append("⚠️ 高风险用户，请使用专业话术引导求助")
        elif state.safety.risk == "medium":
            hints.append("注意：用户可能需要额外关注")
        
        # 添加 AgentB 的建议
        if state.agentB_advice.next_question:
            hints.append(f"建议引导：{state.agentB_advice.next_question}")
        
        if state.agentB_advice.must_do:
            hints.append(f"必须做：{', '.join(state.agentB_advice.must_do)}")
        
        # 添加记忆总结
        if state.memory_summary:
            hints.append(f"背景：{state.memory_summary}")
        
        return "\n".join(hints) if hints else ""
    
    def build_rtc_system_prompt(self, session_id: str, base_prompt: str = "") -> str:
        """
        构建 RTC System Prompt
        
        Args:
            session_id: 会话 ID
            base_prompt: 基础 System Prompt
            
        Returns:
            完整的 System Prompt（包含 AgentB 的建议）
        """
        state = state_store.get(session_id)
        if not state:
            return base_prompt
        
        # 基础 Prompt
        if not base_prompt:
            if state.mode == "psych":
                base_prompt = """你是心理陪伴助手，温暖、专业、善于倾听。

核心原则：
- 共情优先，不评判
- 引导用户具体化问题
- 提供可行动的小步建议
- 每次回复 1~2 句话，多问问题

重要：
- 直接说话，不要加括号注释
- 不要说"（先共情，再引导...）"这类心理学术语
- 不要解释你的回复策略
- 像朋友一样自然对话
"""
            else:
                base_prompt = """你是口语陪练助手，耐心、鼓励、善于纠错。

核心原则：
- 轻量纠错，不阻塞对话
- 给替代表达，不讲大道理
- 鼓励练习，保持轻松氛围
- 每次回复 1~2 句话
"""
        
        # 添加 AgentB 的提示
        hint = self.get_system_prompt_hint(session_id)
        if hint:
            base_prompt += f"\n\n当前状态：\n{hint}"
        
        return base_prompt


# 全局实例
dual_agent_simple = DualAgentSimple()
