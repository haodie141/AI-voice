"""
双 Agent 协调器

核心职责：
1. 协调 AgentA 和 AgentB 的工作
2. 管理事件队列（A→B）
3. 管理状态更新（B→State）
4. 执行技能提案

架构：
- AgentA：同步调用，立即返回
- AgentB：异步后台运行，不阻塞
- State：中心化存储，AgentA 只读，AgentB 可写
"""

import asyncio
from typing import Dict, Any, List, Optional
from datetime import datetime

from app.dual_agent.session_state import SessionState, AgentBAdvice, SkillProposal, EmotionState, SafetyState
from app.services.state_store import state_store
from app.agents.agent_a import agent_a
from app.agents.agent_b import agent_b
from app.services.skill_executor import skill_executor


class DualAgentCoordinator:
    """双 Agent 协调器"""
    
    def __init__(self):
        # 事件队列（A→B）
        self._event_queue: asyncio.Queue = asyncio.Queue()
        
        # 后台任务
        self._background_tasks: Dict[str, asyncio.Task] = {}
    
    async def handle_user_input(
        self,
        session_id: str,
        user_text: str,
        history: List[Dict[str, str]]
    ) -> Dict[str, Any]:
        """
        处理用户输入（主入口）
        
        流程：
        1. AgentA 立即生成两段式回复
        2. 异步触发 AgentB 分析
        3. 返回第一段回复（0.2~0.8秒）
        
        Returns:
            {
                "first_response": "第一段（立即播放）",
                "second_response": "第二段（1~3秒后补充）",
                "turn_id": 123
            }
        """
        # 获取或创建会话状态
        state = state_store.get(session_id)
        if not state:
            state = state_store.create(session_id, user_id="default")
        
        # 更新轮次
        state.add_turn(user_text)
        
        # === AgentA：同步生成回复（快） ===
        response = await agent_a.generate_response(user_text, state, history)
        
        # 记录 AgentA 的回复
        state.recent_turns[-1]["agent"] = response["first_response"] + " " + response["second_response"]
        state_store.set(session_id, state)
        
        # === AgentB：异步后台分析（不阻塞） ===
        asyncio.create_task(
            self._background_analyze(session_id, user_text, state.turn_id)
        )
        
        return {
            "first_response": response["first_response"],
            "second_response": response["second_response"],
            "turn_id": state.turn_id
        }
    
    async def _background_analyze(
        self,
        session_id: str,
        user_text: str,
        turn_id: int
    ):
        """
        后台分析任务（AgentB）
        
        流程：
        1. 调用 AgentB 分析
        2. 更新 State
        3. 执行技能提案
        """
        try:
            # 获取最新状态
            state = state_store.get(session_id)
            if not state or state.turn_id != turn_id:
                # 状态已变化，放弃本次分析
                return
            
            print(f"🔍 [AgentB] Analyzing turn {turn_id}: {user_text[:50]}...")
            
            # === AgentB 分析 ===
            analysis_result = await agent_b.analyze_turn(user_text, state)
            
            # === 更新状态 ===
            # 更新情绪
            state.emotion = EmotionState(**analysis_result["emotion"])
            
            # 更新安全风险
            state.safety = SafetyState(**analysis_result["safety"])
            
            # 更新 AgentB 建议
            state.agentB_advice = AgentBAdvice(**analysis_result["agentB_advice"])
            
            # 更新记忆总结（每 5 轮）
            if turn_id % 5 == 0:
                state.memory_summary = await agent_b.summarize_session(state)
            
            # 添加技能提案
            for proposal_dict in analysis_result["skill_proposals"]:
                proposal = SkillProposal(**proposal_dict)
                state.add_pending_action(proposal)
            
            # 保存状态
            state_store.set(session_id, state)
            
            print(f"✅ [AgentB] Analysis complete for turn {turn_id}")
            print(f"   - Emotion: {state.emotion.label} ({state.emotion.score:.2f})")
            print(f"   - Safety: {state.safety.risk}")
            print(f"   - Next question: {state.agentB_advice.next_question[:50]}...")
            
            # === 执行技能提案 ===
            await self._execute_pending_skills(session_id, state)
            
        except Exception as e:
            print(f"❌ [AgentB] Background analyze error: {e}")
            import traceback
            traceback.print_exc()
    
    async def _execute_pending_skills(
        self,
        session_id: str,
        state: SessionState
    ):
        """执行待处理的技能提案"""
        if not state.pending_actions:
            return
        
        for proposal in state.pending_actions:
            if proposal.status != "queued":
                continue
            
            # 判断是否应该执行
            if not skill_executor.should_execute(proposal):
                print(f"⏸️ [Skill] Skipped (need confirmation): {proposal.skill}")
                continue
            
            # 执行技能
            print(f"⚙️ [Skill] Executing: {proposal.skill}")
            result = await skill_executor.execute(proposal, state.user_id)
            
            if result["success"]:
                proposal.status = "executed"
                print(f"✅ [Skill] Success: {result['message']}")
            else:
                proposal.status = "failed"
                print(f"❌ [Skill] Failed: {result.get('error')}")
        
        # 保存状态
        state_store.set(session_id, state)
    
    def get_state(self, session_id: str) -> Optional[SessionState]:
        """获取会话状态"""
        return state_store.get(session_id)
    
    def create_session(
        self,
        session_id: str,
        user_id: str,
        mode: str = "psych"
    ) -> SessionState:
        """创建新会话"""
        return state_store.create(session_id, user_id, mode)
    
    def delete_session(self, session_id: str):
        """删除会话"""
        state_store.delete(session_id)


# 全局实例
dual_agent_coordinator = DualAgentCoordinator()
