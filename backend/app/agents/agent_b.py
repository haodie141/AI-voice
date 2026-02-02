"""
AgentB: 后台观察者 Agent

职责:
1. 对话总结(每 N 秒 / 每个 ASR final)
2. 意图识别:陪伴/陪练/待办/提醒/复盘/情绪危机
3. 风险识别(心理安全:自伤倾向/极端情绪)
4. 触发技能:todolist、学习计划、错题记录、口语纠错报告
5. 更新记忆:用户偏好、常见错误、敏感点
6. 产出"给 AgentA 的指令"

原则:慢没关系,但要准,要结构化,要幂等
"""

import json
from typing import Dict, Any, List, Optional
from datetime import datetime
from app.dual_agent.session_state import SessionState, EmotionState, SafetyState, SkillProposal
from app.services.chat_service import chat_service
from app.agents.story_retriever import story_retriever


class AgentB:
    """后台观察者 Agent"""
    
    # 情绪关键词库
    EMOTION_KEYWORDS = {
        "anxious": ["焦虑", "紧张", "担心", "害怕", "恐惧", "压力", "睡不着"],
        "sad": ["难过", "伤心", "失落", "沮丧", "痛苦", "绝望", "抑郁"],
        "angry": ["生气", "愤怒", "火大", "烦躁", "恼火", "讨厌"],
        "happy": ["开心", "高兴", "快乐", "兴奋", "满意"],
    }
    
    # 风险关键词库
    RISK_KEYWORDS = {
        "high": ["自杀", "自残", "不想活", "活着没意义", "结束生命"],
        "medium": ["失眠", "睡不着", "吃不下", "没食欲", "不想见人"],
    }
    
    def __init__(self):
        pass
    
    async def analyze_turn(
        self,
        user_text: str,
        state: SessionState
    ) -> Dict[str, Any]:
        """
        分析用户输入,更新状态
        
        Returns:
            {
                "emotion": {...},
                "safety": {...},
                "agentB_advice": {...},
                "skill_proposals": [...]
            }
        """
        # 1. 快速情绪检测(关键词匹配) - 仅用于快速触发
        keyword_emotion = self._detect_emotion(user_text)
        
        # 2. 风险检测
        safety = self._detect_risk(user_text, state)
        
        # 3. 调用 LLM 做深度分析（包含精确的情绪评分）
        analysis = await self._llm_analyze(user_text, state)
        
        # 4. 优先使用 LLM 返回的情绪评分，如果没有则使用关键词匹配
        emotion = analysis.get("emotion", keyword_emotion)
        if not isinstance(emotion, dict) or "score" not in emotion:
            emotion = keyword_emotion
        
        # 5. 生成给 AgentA 的建议
        agentB_advice = self._generate_advice(analysis, state)
        
        # 6. 生成技能提案
        skill_proposals = self._generate_skill_proposals(analysis, state)
        
        return {
            "emotion": emotion,
            "safety": safety,
            "agentB_advice": agentB_advice,
            "skill_proposals": skill_proposals,
            "analysis": analysis
        }
    
    def _detect_emotion(self, text: str) -> Dict[str, Any]:
        """快速情绪检测(关键词匹配)"""
        detected = "neutral"
        score = 0.0
        
        for emotion, keywords in self.EMOTION_KEYWORDS.items():
            matches = sum(1 for kw in keywords if kw in text)
            if matches > 0:
                detected = emotion
                score = min(1.0, matches * 0.3)
                break
        
        return {
            "label": detected,
            "score": score,
            "updated_at": datetime.now().timestamp()
        }
    
    def _detect_risk(self, text: str, state: SessionState) -> Dict[str, Any]:
        """风险检测"""
        risk = "low"
        reason = ""
        
        # 高风险关键词
        for kw in self.RISK_KEYWORDS["high"]:
            if kw in text:
                risk = "high"
                reason = f"检测到高风险关键词:{kw}"
                break
        
        # 中风险关键词
        if risk == "low":
            for kw in self.RISK_KEYWORDS["medium"]:
                if kw in text:
                    risk = "medium"
                    reason = f"检测到中风险关键词:{kw}"
                    break
        
        return {
            "risk": risk,
            "reason": reason,
            "last_check_turn": state.turn_id
        }
    
    async def _llm_analyze(
        self,
        user_text: str,
        state: SessionState
    ) -> Dict[str, Any]:
        """
        调用 LLM 做深度分析
        
        输出结构化 JSON:
        {
            "mode": "psych|speaking",
            "intent": "陪伴|陪练|待办|提醒|复盘",
            "emotion_detail": "...",
            "next_question": "...",
            "memory_update": "...",
            "skill_needed": ["todo_add", ...]
        }
        """
        system_prompt = """你是后台观察者 Agent,负责分析用户对话.

你的任务:
1. 判断用户意图(陪伴/陪练/待办/提醒/复盘)
2. 识别情绪细节和强度(0.0-1.0)
3. 给出下一步引导问题
4. 更新记忆总结
5. 判断是否需要触发技能

输出必须是严格的 JSON 格式,包含以下字段:
{
    "mode": "psych|speaking",
    "intent": "陪伴|陪练|待办|提醒|复盘",
    "emotion": {
        "label": "neutral|anxious|sad|angry|happy",
        "score": 0.0-1.0,
        "detail": "情绪描述"
    },
    "next_question": "下一步引导问题",
    "memory_update": "记忆更新摘要",
    "skill_needed": []
}

评分标准:
- 0.0-0.3: 轻微情绪波动
- 0.4-0.6: 中等情绪强度
- 0.7-0.9: 强烈情绪
- 1.0: 极端情绪(危机)

只输出 JSON,不要有任何其他文字."""
        
        user_message = f"用户说: {user_text}\n\n对话历史: {state.transcript[-3:] if state.transcript else '无'}"
        
        try:
            # 直接调用 fast_client 以使用自定义 system_prompt
            response = await chat_service.fast_client.chat.completions.create(
                model=chat_service.fast_model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_message}
                ],
                temperature=0.3,
                max_tokens=500
            )
            
            llm_output = response.choices[0].message.content.strip()
            
            # 尝试解析 JSON
            try:
                # 提取 JSON(可能包含在 ```json ... ``` 中)
                if "```json" in llm_output:
                    json_str = llm_output.split("```json")[1].split("```")[0].strip()
                elif "```" in llm_output:
                    json_str = llm_output.split("```")[1].split("```")[0].strip()
                else:
                    json_str = llm_output.strip()
                
                analysis = json.loads(json_str)
                
                # 确保 emotion 字段存在且格式正确
                if "emotion" not in analysis or not isinstance(analysis["emotion"], dict):
                    analysis["emotion"] = {
                        "label": "neutral",
                        "score": 0.0,
                        "detail": "无法分析"
                    }
                
                return analysis
            except json.JSONDecodeError:
                print(f"⚠️ [AgentB] Failed to parse JSON: {llm_output}")
                return self._get_default_analysis(state)
        
        except Exception as e:
            print(f"❌ [AgentB] LLM error: {e}")
            return self._get_default_analysis(state)
    
    def _get_default_analysis(self, state: SessionState) -> Dict[str, Any]:
        """默认分析结果(LLM 失败时)"""
        return {
            "mode": state.mode,
            "intent": "陪伴",
            "emotion": {
                "label": "neutral",
                "score": 0.0,
                "detail": "无法分析"
            },
            "next_question": "你能再详细说说吗？",
            "memory_update": "",
            "skill_needed": []
        }
    
    def _generate_advice(
        self,
        analysis: Dict[str, Any],
        state: SessionState
    ) -> Dict[str, Any]:
        """生成给 AgentA 的建议"""
        next_question = analysis.get("next_question", "")
        
        # 根据风险等级调整风格
        style = "gentle"
        should_slow_down = False
        must_do = []
        
        if state.safety.risk == "high":
            style = "professional"
            should_slow_down = True
            must_do = ["reflect", "normalize_emotion", "guide_to_help"]
        elif state.safety.risk == "medium":
            style = "gentle"
            should_slow_down = True
            must_do = ["reflect", "normalize_emotion"]
        
        # 检查是否应该讲故事
        user_text = state.recent_turns[-1]["user"] if state.recent_turns else ""
        should_tell = story_retriever.should_tell_story(
            user_text=user_text,
            emotion=state.emotion.label,
            emotion_score=state.emotion.score,
            turn_count=state.turn_id
        )
        
        if should_tell:
            # 检索合适的故事
            story = story_retriever.retrieve_story(
                emotion=state.emotion.label,
                user_text=user_text
            )
            
            if story:
                # 将故事注入到建议中
                story_prompt = f"我想跟你分享一个关于{story['category']}的小故事：\n\n{story['title']}\n\n{story['content'][:200]}...\n\n这个故事让你想到了什么？"
                next_question = story_prompt
                print(f"✨ [AgentB] Story injected: {story['title']}")
        
        return {
            "next_question": next_question,
            "style": style,
            "should_slow_down": should_slow_down,
            "must_do": must_do,
            "updated_turn": state.turn_id
        }
    
    def _generate_skill_proposals(
        self,
        analysis: Dict[str, Any],
        state: SessionState
    ) -> List[Dict[str, Any]]:
        """生成技能提案"""
        proposals = []
        
        skill_needed = analysis.get("skill_needed", [])
        
        for skill in skill_needed:
            if skill == "todo_add":
                # 从用户输入中提取待办内容(简化版)
                proposals.append({
                    "skill": "todo_add",
                    "args": {"text": "待办事项", "due": "tomorrow"},
                    "confidence": 0.7,
                    "need_confirmation": True,
                    "dedupe_key": f"todo_add:待办事项",
                    "status": "queued"
                })
            elif skill == "speaking_feedback":
                proposals.append({
                    "skill": "speaking_feedback",
                    "args": {"turn_id": state.turn_id},
                    "confidence": 0.9,
                    "need_confirmation": False,
                    "dedupe_key": f"speaking_feedback:{state.turn_id}",
                    "status": "queued"
                })
        
        return proposals
    
    async def summarize_session(self, state: SessionState) -> str:
        """总结会话(每 N 轮调用一次)"""
        if len(state.recent_turns) < 5:
            return state.memory_summary
        
        system_prompt = """你是记忆总结专家.请总结用户的对话,提取关键信息.

输出格式:
- 用户主要困扰/目标
- 情绪状态
- 偏好风格
- 敏感点

限制在 100 字以内."""
        
        user_message = f"""对话历史:
{json.dumps(state.recent_turns[-10:], ensure_ascii=False)}

请总结."""
        
        try:
            summary = await chat_service.generate_fast_voice_reply(
                user_id=state.user_id,
                user_message=user_message,
                history=[]
            )
            return summary
        except Exception as e:
            print(f"❌ [AgentB] Summarize error: {e}")
            return state.memory_summary


# 全局实例
agent_b = AgentB()
