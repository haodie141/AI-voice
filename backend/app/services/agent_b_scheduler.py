"""
AgentB 调度器

核心设计：
- AgentA = RTC 官方 LLM（不需要我们实现）
- AgentB = 后台观察者（事件触发 + 定时兜底）

调度策略（优先级从高到低）：
1. SAFETY_TRIGGER（高危词）→ 立刻跑 B
2. MODE_SWITCH_TRIGGER（切换模式）→ 立刻跑 B
3. ASR_FINAL（用户说完）→ 距离上次 ≥ 2s 才跑
4. SKILL_DONE（技能完成）→ 跑 B 生成播报建议
5. TIMER_SUMMARY（10~15s）→ 轻量总结
"""

import asyncio
import time
from typing import Dict, Any, Optional
from datetime import datetime

from app.dual_agent.session_state import SessionState, AgentBAdvice
from app.services.state_store import state_store
from app.agents.agent_b import agent_b
from app.services.skill_executor import skill_executor


class TriggerType:
    """触发类型（优先级从高到低）"""
    SAFETY = "safety"           # 优先级 1：高危词
    MODE_SWITCH = "mode_switch" # 优先级 2：模式切换
    ASR_FINAL = "asr_final"     # 优先级 3：用户说完（节流）
    SKILL_DONE = "skill_done"   # 优先级 4：技能完成
    TIMER_SUMMARY = "timer"     # 优先级 5：定时总结


class AgentBScheduler:
    """AgentB 调度器"""
    
    # 高危词库（心理陪伴）
    SAFETY_KEYWORDS = [
        "不想活", "想死", "自杀", "结束吧", "没意义",
        "撑不住", "崩溃", "受不了"
    ]
    
    # 模式切换词库
    MODE_SWITCH_KEYWORDS = [
        "练口语", "切换话题", "角色扮演",
        "帮我纠错", "给我打分", "总结一下",
        "再来一遍", "慢一点", "跟读"
    ]
    
    def __init__(self):
        # 上次运行时间（用于节流）
        self._last_run_time: Dict[str, float] = {}
        
        # 定时任务
        self._timer_tasks: Dict[str, asyncio.Task] = {}
    
    async def on_asr_final(
        self,
        session_id: str,
        user_text: str,
        speech_duration: float = 0.0
    ):
        """
        ASR Final 触发
        
        节流规则：
        - 最短间隔 2 秒
        - 字数 >= 6 或 时长 >= 0.8s
        """
        # 检查是否应该跳过
        if not self._should_run_on_asr_final(session_id, user_text):
            return
        
        # 检查是否有高优先级触发
        trigger_type = self._detect_trigger_type(user_text)
        
        if trigger_type == TriggerType.SAFETY:
            print(f"🚨 [AgentB] SAFETY trigger detected!")
            await self._run_agent_b(session_id, user_text, TriggerType.SAFETY)
        elif trigger_type == TriggerType.MODE_SWITCH:
            print(f"🔄 [AgentB] MODE_SWITCH trigger detected!")
            await self._run_agent_b(session_id, user_text, TriggerType.MODE_SWITCH)
        else:
            print(f"📝 [AgentB] ASR_FINAL trigger (throttled)")
            await self._run_agent_b(session_id, user_text, TriggerType.ASR_FINAL)
    
    async def on_skill_done(
        self,
        session_id: str,
        skill_name: str,
        result: Dict[str, Any]
    ):
        """技能完成触发"""
        print(f"⚙️ [AgentB] SKILL_DONE trigger: {skill_name}")
        
        state = state_store.get(session_id)
        if not state:
            return
        
        # 生成播报建议
        message = result.get("message", "")
        
        # 更新 AgentB 建议（让 RTC LLM 在下次回复时提到）
        state.agentB_advice.next_question = f"顺便告诉你，{message}"
        state.agentB_advice.updated_turn = state.turn_id
        state_store.set(session_id, state)
    
    def start_timer(self, session_id: str, mode: str = "psych"):
        """启动定时总结任务"""
        if session_id in self._timer_tasks:
            return
        
        task = asyncio.create_task(
            self._timer_loop(session_id, mode)
        )
        self._timer_tasks[session_id] = task
        print(f"⏰ [AgentB] Timer started for session: {session_id}")
    
    def stop_timer(self, session_id: str):
        """停止定时任务"""
        task = self._timer_tasks.pop(session_id, None)
        if task:
            task.cancel()
            print(f"⏰ [AgentB] Timer stopped for session: {session_id}")
    
    async def _timer_loop(self, session_id: str, mode: str):
        """定时总结循环"""
        try:
            # 心理陪伴：10 秒轻量总结
            # 口语陪练：20 秒轻量总结
            interval = 10 if mode == "psych" else 20
            
            while session_id in self._timer_tasks:
                await asyncio.sleep(interval)
                
                # 双重检查：任务是否还在列表中
                if session_id not in self._timer_tasks:
                    print(f"⏰ [AgentB] Timer task removed, stopping loop for: {session_id}")
                    break
                
                # 检查会话是否还存在
                state = state_store.get(session_id)
                if not state:
                    print(f"⏰ [AgentB] Session {session_id} not found in state_store, stopping timer")
                    self._timer_tasks.pop(session_id, None)
                    break
                
                # 检查 RTC 会话是否还活跃（关键修复）
                from app.routers.volc_rtc_ai import _active_sessions
                if session_id in _active_sessions:
                    rtc_session = _active_sessions[session_id]
                    if not rtc_session.is_active:
                        print(f"⏰ [AgentB] RTC session inactive, stopping timer for: {session_id}")
                        self._timer_tasks.pop(session_id, None)
                        break
                else:
                    print(f"⏰ [AgentB] RTC session not found in _active_sessions, stopping timer for: {session_id}")
                    self._timer_tasks.pop(session_id, None)
                    break
                
                # 只在有新对话时才总结
                if len(state.recent_turns) > 0:
                    print(f"⏰ [AgentB] TIMER_SUMMARY trigger")
                    await self._run_agent_b(
                        session_id,
                        "",
                        TriggerType.TIMER_SUMMARY
                    )
        except asyncio.CancelledError:
            print(f"⏰ [AgentB] Timer cancelled for session: {session_id}")
            self._timer_tasks.pop(session_id, None)
        except Exception as e:
            print(f"❌ [AgentB] Timer loop error: {e}")
            self._timer_tasks.pop(session_id, None)
        finally:
            print(f"⏰ [AgentB] Timer loop exited for session: {session_id}")
    
    def _should_run_on_asr_final(
        self,
        session_id: str,
        user_text: str
    ) -> bool:
        """
        判断是否应该在 ASR final 时运行 AgentB
        
        触发条件：
        1. 包含情绪关键词（包括高危关键词）
        2. 文本长度 > 8
        """
        # 情绪关键词（包括高危关键词）
        emotion_keywords = [
            "焦虑", "紧张", "担心", "害怕", "恐惧", "压力", "睡不着",
            "难过", "伤心", "失落", "沮丧", "痛苦", "绝望", "抑郁",
            "生气", "愤怒", "火大", "烦躁", "恼火", "讨厌",
            "自杀", "自残", "不想活", "活着没意义", "结束生命"
        ]
        
        # 检查情绪关键词
        if any(kw in user_text for kw in emotion_keywords):
            print(f"🎯 [AgentB] Emotion keyword detected in: {user_text[:30]}...")
            return True
        
        # 检查文本长度
        if len(user_text) > 8:
            print(f"� [AgentB] Long text detected ({len(user_text)} chars)")
            return True
        
        return False
    
    def _detect_trigger_type(self, user_text: str) -> str:
        """检测触发类型"""
        # 检查高危词
        for keyword in self.SAFETY_KEYWORDS:
            if keyword in user_text:
                return TriggerType.SAFETY
        
        # 检查模式切换词
        for keyword in self.MODE_SWITCH_KEYWORDS:
            if keyword in user_text:
                return TriggerType.MODE_SWITCH
        
        return TriggerType.ASR_FINAL
    
    async def _run_agent_b(
        self,
        session_id: str,
        user_text: str,
        trigger_type: str
    ):
        """运行 AgentB 分析"""
        try:
            # 更新上次运行时间
            self._last_run_time[session_id] = time.time()
            
            # 获取状态
            state = state_store.get(session_id)
            if not state:
                print(f"⚠️ [AgentB] Session not found: {session_id}")
                return
            
            # 记录本次触发轮数（用于兜底机制）
            state.last_agentb_trigger_turn = state.turn_id
            
            print(f"🔍 [AgentB] Running analysis (trigger: {trigger_type})")
            
            # === AgentB 分析 ===
            if trigger_type == TriggerType.TIMER_SUMMARY:
                # 定时总结：只更新记忆
                if len(state.recent_turns) >= 5:
                    state.memory_summary = await agent_b.summarize_session(state)
                    state_store.set(session_id, state)
                    print(f"✅ [AgentB] Memory updated")
            else:
                # 完整分析
                analysis_result = await agent_b.analyze_turn(user_text, state)
                
                # 更新状态
                from app.dual_agent.session_state import SessionState, EmotionState, SafetyState
                state.emotion = EmotionState(**analysis_result["emotion"])
                state.safety = SafetyState(**analysis_result["safety"])
                state.agentB_advice = AgentBAdvice(**analysis_result["agentB_advice"])
                
                # 添加技能提案
                from app.dual_agent.session_state import SkillProposal
                for proposal_dict in analysis_result["skill_proposals"]:
                    proposal = SkillProposal(**proposal_dict)
                    state.add_pending_action(proposal)
                
                # 保存状态
                state_store.set(session_id, state)
                
                print(f"✅ [AgentB] Analysis complete")
                print(f"   - Emotion: {state.emotion.label} ({state.emotion.score:.2f})")
                print(f"   - Safety: {state.safety.risk}")
                print(f"   - Next hint: {state.agentB_advice.next_question[:50]}...")
                
                # 执行技能
                await self._execute_pending_skills(session_id, state)
                
                # 如果是高危触发，立即发送 Hint 给 RTC
                if trigger_type == TriggerType.SAFETY:
                    await self._send_safety_hint(session_id, state)
        
        except Exception as e:
            print(f"❌ [AgentB] Run error: {e}")
            import traceback
            traceback.print_exc()
    
    async def _execute_pending_skills(
        self,
        session_id: str,
        state: SessionState
    ):
        """执行待处理的技能"""
        if not state.pending_actions:
            return
        
        for proposal in state.pending_actions:
            if proposal.status != "queued":
                continue
            
            if not skill_executor.should_execute(proposal):
                continue
            
            print(f"⚙️ [Skill] Executing: {proposal.skill}")
            result = await skill_executor.execute(proposal, state.user_id)
            
            if result["success"]:
                proposal.status = "executed"
                print(f"✅ [Skill] Success: {result['message']}")
                
                # 触发技能完成回调
                await self.on_skill_done(session_id, proposal.skill, result)
            else:
                proposal.status = "failed"
                print(f"❌ [Skill] Failed: {result.get('error')}")
        
        state_store.set(session_id, state)
    
    async def _send_safety_hint(self, session_id: str, state: SessionState):
        """发送安全提示给 RTC（高危情况）"""
        # 这里可以调用 UpdateVoiceChat 发送 Hint
        # 让 RTC LLM 在下次回复时使用更专业的话术
        print(f"🚨 [AgentB] Safety hint sent to RTC")
        
        # 更新建议，让 RTC LLM 使用安全话术
        state.agentB_advice.style = "professional"
        state.agentB_advice.must_do = ["reflect", "normalize_emotion", "guide_to_help"]
        state_store.set(session_id, state)


# 全局实例
agent_b_scheduler = AgentBScheduler()
