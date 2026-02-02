"""
任务引导服务
支持心理陪伴和口语练习的引导式对话，使用 LLM 动态生成问题
"""
import json
import time
from typing import Dict, Any, List, Optional, Tuple
from datetime import datetime
from app.services.chat_service import chat_service


class TaskSession:
    """任务会话状态"""
    def __init__(self, task_type: str, user_id: str):
        self.task_id = f"{task_type}_{user_id}_{int(time.time())}"
        self.task_type = task_type
        self.user_id = user_id
        self.created_at = datetime.now()
        self.current_step = 0
        self.conversation_history: List[Dict[str, str]] = []
        self.collected_data: Dict[str, Any] = {}
        self.completed = False
        self.last_update = datetime.now()


class TaskGuidanceService:
    """任务引导服务"""
    
    def __init__(self):
        # 内存存储任务会话（生产环境应使用 Redis）
        self._sessions: Dict[str, TaskSession] = {}
        
        # 任务配置
        self._task_configs = {
            "psychology_companion": {
                "name": "心理陪伴",
                "description": "通过引导式对话，帮助用户梳理情绪、探索问题根源、找到应对方法",
                "steps": [
                    {
                        "goal": "建立信任，了解基本情况",
                        "data_to_collect": ["emotion", "trigger_event", "intensity"]
                    },
                    {
                        "goal": "深入探索情绪背后的原因",
                        "data_to_collect": ["root_cause", "past_experience", "current_impact"]
                    },
                    {
                        "goal": "引导用户思考应对方法",
                        "data_to_collect": ["tried_methods", "support_system", "preferences"]
                    },
                    {
                        "goal": "提供建议并制定行动计划",
                        "data_to_collect": ["action_plan", "follow_up_needed"]
                    }
                ],
                "system_prompt": """你是一位温暖、专业的心理陪伴助手。你的任务是通过引导式对话，帮助用户：
1. 梳理和表达情绪
2. 探索问题的根源
3. 找到适合的应对方法

引导原则：
- 每次只问一个问题，问题要简短、自然
- 根据用户的回答动态调整问题，不要使用固定模板
- 表现出共情和理解，避免说教
- 问题要循序渐进，从浅入深
- 如果用户回答简短，用开放式问题引导更多表达
- 如果用户情绪激动，先安抚再继续
- 避免重复问过的问题

当前对话目标：{goal}
已收集信息：{collected_data}
对话历史：{conversation_history}

请生成下一个引导问题（只返回问题本身，不要加任何前缀或解释）："""
            },
            
            "speaking_practice": {
                "name": "口语练习",
                "description": "通过引导式对话，帮助用户提升英语口语能力",
                "steps": [
                    {
                        "goal": "了解用户水平和目标",
                        "data_to_collect": ["current_level", "learning_goal", "weak_points"]
                    },
                    {
                        "goal": "选择练习主题",
                        "data_to_collect": ["topic", "scenario"]
                    },
                    {
                        "goal": "开始对话练习",
                        "data_to_collect": ["practice_rounds", "mistakes", "improvements"]
                    },
                    {
                        "goal": "总结反馈和下次计划",
                        "data_to_collect": ["feedback", "next_topic"]
                    }
                ],
                "system_prompt": """你是一位专业的英语口语陪练老师。你的任务是通过引导式对话，帮助用户：
1. 评估当前口语水平
2. 选择合适的练习主题
3. 进行实战对话练习
4. 提供针对性反馈

引导原则：
- 每次只问一个问题，问题要简短、自然
- 根据用户的回答动态调整问题和难度
- 鼓励用户多说，不要打断
- 在适当的时候纠正错误，但不要过于频繁
- 问题要有趣、实用，贴近真实场景
- 避免重复问过的问题

当前对话目标：{goal}
已收集信息：{collected_data}
对话历史：{conversation_history}

请生成下一个引导问题（只返回问题本身，不要加任何前缀或解释）："""
            }
        }
    
    async def start_task(self, task_type: str, user_id: str, initial_input: str = "") -> Dict[str, Any]:
        """
        开始一个新的引导任务
        
        Args:
            task_type: 任务类型 (psychology_companion, speaking_practice)
            user_id: 用户ID
            initial_input: 用户的初始输入（可选）
        
        Returns:
            包含任务ID和第一个引导问题的字典
        """
        if task_type not in self._task_configs:
            raise ValueError(f"Unknown task type: {task_type}")
        
        # 创建新会话
        session = TaskSession(task_type, user_id)
        self._sessions[session.task_id] = session
        
        # 如果有初始输入，记录下来
        if initial_input:
            session.conversation_history.append({
                "role": "user",
                "content": initial_input
            })
        
        # 生成第一个引导问题
        first_question = await self._generate_next_question(session)
        
        session.conversation_history.append({
            "role": "assistant",
            "content": first_question
        })
        
        return {
            "task_id": session.task_id,
            "task_type": task_type,
            "question": first_question,
            "step": session.current_step + 1,
            "total_steps": len(self._task_configs[task_type]["steps"])
        }
    
    async def continue_task(self, task_id: str, user_input: str) -> Dict[str, Any]:
        """
        继续引导任务
        
        Args:
            task_id: 任务ID
            user_input: 用户的回答
        
        Returns:
            包含下一个引导问题或完成状态的字典
        """
        session = self._sessions.get(task_id)
        if not session:
            raise ValueError(f"Task not found: {task_id}")
        
        if session.completed:
            return {
                "task_id": task_id,
                "completed": True,
                "message": "任务已完成"
            }
        
        # 记录用户回答
        session.conversation_history.append({
            "role": "user",
            "content": user_input
        })
        session.last_update = datetime.now()
        
        # 【关键改进】检测用户是否偏离话题
        user_intent = await self._detect_user_intent(session, user_input)
        
        if user_intent == "off_topic":
            # 用户换话题了，温和地引导回来
            redirect_response = await self._generate_redirect_response(session, user_input)
            session.conversation_history.append({
                "role": "assistant",
                "content": redirect_response
            })
            return {
                "task_id": task_id,
                "question": redirect_response,
                "step": session.current_step + 1,
                "total_steps": len(self._task_configs[session.task_type]["steps"]),
                "completed": False,
                "off_topic": True
            }
        
        elif user_intent == "refuse":
            # 用户拒绝回答，跳过这个问题
            print(f"⚠️ [Guided Task] User refused to answer, skipping to next step")
            session.current_step += 1
        
        elif user_intent == "emotional":
            # 用户情绪激动，先安抚
            comfort_response = await self._generate_comfort_response(session, user_input)
            session.conversation_history.append({
                "role": "assistant",
                "content": comfort_response
            })
            return {
                "task_id": task_id,
                "question": comfort_response,
                "step": session.current_step + 1,
                "total_steps": len(self._task_configs[session.task_type]["steps"]),
                "completed": False,
                "emotional": True
            }
        
        else:
            # 正常回答，提取信息
            await self._extract_information(session, user_input)
            
            # 判断是否需要进入下一步
            should_advance = await self._should_advance_step(session)
            if should_advance:
                session.current_step += 1
        
        # 检查是否完成所有步骤
        config = self._task_configs[session.task_type]
        if session.current_step >= len(config["steps"]):
            session.completed = True
            summary = await self._generate_summary(session)
            return {
                "task_id": task_id,
                "completed": True,
                "summary": summary,
                "collected_data": session.collected_data
            }
        
        # 生成下一个问题
        next_question = await self._generate_next_question(session)
        
        session.conversation_history.append({
            "role": "assistant",
            "content": next_question
        })
        
        return {
            "task_id": task_id,
            "question": next_question,
            "step": session.current_step + 1,
            "total_steps": len(config["steps"]),
            "completed": False
        }
    
    async def _generate_next_question(self, session: TaskSession) -> str:
        """使用 LLM 动态生成下一个引导问题"""
        config = self._task_configs[session.task_type]
        current_step_config = config["steps"][session.current_step]
        
        # 构建完整的 prompt（包含在 user_message 中）
        full_prompt = config["system_prompt"].format(
            goal=current_step_config["goal"],
            collected_data=json.dumps(session.collected_data, ensure_ascii=False, indent=2),
            conversation_history=self._format_conversation_history(session.conversation_history[-6:])  # 只取最近3轮对话
        )
        
        # 调用 LLM 生成问题
        try:
            question = await chat_service.generate_fast_voice_reply(
                user_id=session.user_id,
                user_message=full_prompt,
                history=[]
            )
            return question.strip()
        except Exception as e:
            print(f"❌ [Task Guidance] Failed to generate question: {e}")
            # 降级到默认问题
            return self._get_fallback_question(session)
    
    async def _extract_information(self, session: TaskSession, user_input: str):
        """从用户回答中提取关键信息"""
        config = self._task_configs[session.task_type]
        current_step_config = config["steps"][session.current_step]
        
        # 使用 LLM 提取信息
        extraction_prompt = f"""从以下用户回答中提取关键信息：

用户回答：{user_input}

需要提取的信息类型：{', '.join(current_step_config['data_to_collect'])}

请以 JSON 格式返回提取的信息，格式如下：
{{
    "field_name": "extracted_value"
}}

如果某个信息未提及，不要包含该字段。只返回 JSON，不要其他内容。"""

        try:
            result = await chat_service.generate_fast_voice_reply(
                user_id=session.user_id,
                user_message=extraction_prompt,
                history=[]
            )
            
            # 解析 JSON
            extracted = json.loads(result.strip())
            session.collected_data.update(extracted)
        except Exception as e:
            print(f"⚠️ [Task Guidance] Failed to extract information: {e}")
            # 简单存储原始回答
            session.collected_data[f"step_{session.current_step}_response"] = user_input
    
    async def _should_advance_step(self, session: TaskSession) -> bool:
        """判断是否应该进入下一步"""
        config = self._task_configs[session.task_type]
        current_step_config = config["steps"][session.current_step]
        
        # 检查是否收集到足够的信息
        data_to_collect = current_step_config["data_to_collect"]
        collected_count = sum(1 for field in data_to_collect if field in session.collected_data)
        
        # 如果收集到至少 50% 的信息，或者对话轮次超过 3 轮，则进入下一步
        if collected_count >= len(data_to_collect) * 0.5:
            return True
        
        # 统计当前步骤的对话轮次
        step_conversation_count = 0
        for msg in reversed(session.conversation_history):
            if msg["role"] == "user":
                step_conversation_count += 1
            if step_conversation_count >= 3:
                return True
        
        return False
    
    async def _generate_summary(self, session: TaskSession) -> str:
        """生成任务总结"""
        summary_prompt = f"""请根据以下对话历史，生成一个简洁的总结：

任务类型：{self._task_configs[session.task_type]['name']}

对话历史：
{self._format_conversation_history(session.conversation_history)}

收集的信息：
{json.dumps(session.collected_data, ensure_ascii=False, indent=2)}

请生成一个温暖、鼓励性的总结，包括：
1. 用户的主要情况
2. 关键发现
3. 建议和下一步行动

总结要简洁、自然，像朋友聊天一样。"""

        try:
            summary = await chat_service.generate_fast_voice_reply(
                user_id=session.user_id,
                user_message=summary_prompt,
                history=[]
            )
            return summary.strip()
        except Exception as e:
            print(f"❌ [Task Guidance] Failed to generate summary: {e}")
            return "感谢你的分享！我们一起聊了很多，希望对你有帮助。"
    
    def _format_conversation_history(self, history: List[Dict[str, str]]) -> str:
        """格式化对话历史"""
        formatted = []
        for msg in history:
            role = "用户" if msg["role"] == "user" else "AI"
            formatted.append(f"{role}：{msg['content']}")
        return "\n".join(formatted)
    
    async def _detect_user_intent(self, session: TaskSession, user_input: str) -> str:
        """
        检测用户意图
        返回: "on_topic" | "off_topic" | "refuse" | "emotional"
        """
        detection_prompt = f"""分析用户的回答意图。

当前引导目标：{self._task_configs[session.task_type]['steps'][session.current_step]['goal']}

最近的对话：
{self._format_conversation_history(session.conversation_history[-4:])}

用户最新回答：{user_input}

请判断用户的意图（只返回一个词）：
- on_topic: 用户在正常回答引导问题
- off_topic: 用户突然换话题，问无关的问题
- refuse: 用户明确拒绝回答或表示不想谈这个
- emotional: 用户情绪激动、崩溃、需要立即安抚

只返回以上四个词之一，不要其他内容。"""

        try:
            result = await chat_service.generate_fast_voice_reply(
                user_id=session.user_id,
                user_message=detection_prompt,
                history=[]
            )
            intent = result.strip().lower()
            if intent in ("on_topic", "off_topic", "refuse", "emotional"):
                return intent
            return "on_topic"
        except Exception as e:
            print(f"⚠️ [Task Guidance] Intent detection failed: {e}")
            return "on_topic"
    
    async def _generate_redirect_response(self, session: TaskSession, user_input: str) -> str:
        """生成重定向回复，温和地引导用户回到话题"""
        redirect_prompt = f"""用户在引导式对话中突然换了话题。请生成一个温和的回复，既回应用户的新话题，又自然地引导回到原话题。

当前引导目标：{self._task_configs[session.task_type]['steps'][session.current_step]['goal']}

用户说：{user_input}

要求：
1. 先简短回应用户的新话题（1句话）
2. 然后温和地引导回到原话题（"不过我们刚才聊到..."）
3. 重新提出引导问题
4. 语气要自然、不生硬

只返回回复内容，不要其他说明。"""

        try:
            response = await chat_service.generate_fast_voice_reply(
                user_id=session.user_id,
                user_message=redirect_prompt,
                history=[]
            )
            return response.strip()
        except Exception as e:
            print(f"❌ [Task Guidance] Redirect generation failed: {e}")
            return f"我明白你的意思。不过我们刚才聊到的话题也很重要，能继续说说吗？"
    
    async def _generate_comfort_response(self, session: TaskSession, user_input: str) -> str:
        """生成安抚回复，处理用户情绪激动的情况"""
        comfort_prompt = f"""用户在对话中情绪激动。请生成一个温暖、共情的安抚回复。

用户说：{user_input}

要求：
1. 表达理解和共情
2. 给予情绪支持
3. 询问是否需要休息一下，或者愿意继续聊
4. 语气要温暖、真诚

只返回回复内容，不要其他说明。"""

        try:
            response = await chat_service.generate_fast_voice_reply(
                user_id=session.user_id,
                user_message=comfort_prompt,
                history=[]
            )
            return response.strip()
        except Exception as e:
            print(f"❌ [Task Guidance] Comfort generation failed: {e}")
            return "我能感受到你现在的情绪。没关系，我们可以慢慢来，或者休息一下也可以。你想继续聊吗？"
    
    def _get_fallback_question(self, session: TaskSession) -> str:
        """获取降级问题（当 LLM 生成失败时使用）"""
        config = self._task_configs[session.task_type]
        current_step_config = config["steps"][session.current_step]
        
        fallback_questions = {
            "psychology_companion": [
                "能跟我多说说你的感受吗？",
                "这种情况是从什么时候开始的呢？",
                "你觉得是什么原因导致的？",
                "你之前有试过什么方法吗？"
            ],
            "speaking_practice": [
                "你目前的英语水平大概是什么样的？",
                "你想练习哪方面的口语呢？",
                "有什么特别想提升的地方吗？",
                "我们从哪个话题开始练习？"
            ]
        }
        
        questions = fallback_questions.get(session.task_type, ["继续说说吧"])
        return questions[session.current_step % len(questions)]
    
    def get_session(self, task_id: str) -> Optional[TaskSession]:
        """获取任务会话"""
        return self._sessions.get(task_id)
    
    def cleanup_old_sessions(self, max_age_hours: int = 24):
        """清理过期会话"""
        now = datetime.now()
        to_remove = []
        for task_id, session in self._sessions.items():
            age = (now - session.last_update).total_seconds() / 3600
            if age > max_age_hours:
                to_remove.append(task_id)
        
        for task_id in to_remove:
            del self._sessions[task_id]
        
        if to_remove:
            print(f"🧹 [Task Guidance] Cleaned up {len(to_remove)} old sessions")


# 全局实例
task_guidance_service = TaskGuidanceService()
