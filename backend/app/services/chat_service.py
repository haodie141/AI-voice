"""聊天服务 - 核心AI对话逻辑"""
import json
import re
from datetime import datetime
from functools import lru_cache
import logging
from typing import Optional, List, Tuple, AsyncGenerator, Dict, Any
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc
from openai import AsyncOpenAI
import anyio

from app.config import settings
from app.models import User, Session, Message, Summary, TimerState
from app.schemas import AIResponse, QuickReply, MessageResponse
from app.prompts import (
    SYSTEM_PROMPT, FEW_SHOT_EXAMPLES, 
    TIMEOUT_PROMPT_60S, TIMEOUT_PROMPT_90S, TIMEOUT_PROMPT_LONG,
    SUMMARY_PROMPT, get_context_prompt
)

logger = logging.getLogger(__name__)

class ChatService:
    def __init__(self):
        # 核心对话客户端 (Grok/Default)
        self.client = AsyncOpenAI(
            api_key=settings.OPENAI_API_KEY,
            base_url=settings.OPENAI_BASE_URL
        )
        self.model = settings.MODEL_NAME
        
        # 极速语音回复客户端 (Doubao-Flash)
        self.fast_client = AsyncOpenAI(
            api_key=settings.VOLC_FAST_LLM_API_KEY,
            base_url="https://ark.cn-beijing.volces.com/api/v3"
        )
        # 优先使用 Endpoint ID（专线），其次使用 Model Name
        self.fast_model = settings.VOLC_FAST_LLM_ENDPOINT_ID or settings.VOLC_FAST_LLM_MODEL_NAME

    def _get_function_calling_tools(self) -> List[Dict[str, Any]]:
        return [
            {
                "type": "function",
                "function": {
                    "name": "get_current_time",
                    "description": "获取当前时间/日期/星期",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "format": {
                                "type": "string",
                                "description": "返回格式：weekday/date/time/datetime/iso",
                            }
                        },
                        "required": [],
                    },
                },
            },
            {
                "type": "function",
                "function": {
                    "name": "geocode",
                    "description": "将地址转换为经纬度坐标",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "address": {"type": "string", "description": "要转换的地址"},
                            "city": {"type": "string", "description": "指定城市，提高准确性（可选）"},
                        },
                        "required": ["address"],
                    },
                },
            },
            {
                "type": "function",
                "function": {
                    "name": "search_poi",
                    "description": "根据关键字搜索兴趣点（POI）",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "keywords": {"type": "string", "description": "搜索关键字"},
                            "city": {"type": "string", "description": "指定城市（可选）"},
                        },
                        "required": ["keywords"],
                    },
                },
            },
            {
                "type": "function",
                "function": {
                    "name": "driving_route",
                    "description": "规划驾车路线",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "origin": {"type": "string", "description": "起点地址或经纬度"},
                            "destination": {"type": "string", "description": "终点地址或经纬度"},
                        },
                        "required": ["origin", "destination"],
                    },
                },
            },
            {
                "type": "function",
                "function": {
                    "name": "search_around",
                    "description": "在指定位置周围搜索兴趣点",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "location": {"type": "string", "description": "中心点地址或经纬度"},
                            "keywords": {"type": "string", "description": "搜索关键字"},
                            "radius": {"type": "number", "description": "搜索半径（米），默认 3000"},
                        },
                        "required": ["location", "keywords"],
                    },
                },
            },
        ]

    async def generate_voice_reply(
        self,
        *,
        user_id: str,
        user_message: str,
        history: Optional[List[Dict[str, str]]] = None,
    ) -> str:
        if not user_message:
            return ""

        has_crisis, _ = self.detect_crisis(user_message)
        if has_crisis:
            return self._get_fallback_response(True)

        system_content = SYSTEM_PROMPT + "\n\n" + FEW_SHOT_EXAMPLES

        try:
            recalled = await self._recall_long_term_memory(user_id=user_id, query=user_message)
            if recalled:
                system_content += f"\n\n## 用户长期记忆（记忆库召回）\n{recalled}"
        except Exception as e:
            logger.warning("Voice reply recall failed: %s", str(e))

        chat_messages: List[Dict[str, Any]] = [{"role": "system", "content": system_content}]

        if history:
            for m in history[-10:]:
                if not isinstance(m, dict):
                    continue
                role = str(m.get("role") or "").strip().lower()
                content = str(m.get("content") or "").strip()
                if not content:
                    continue
                if role not in ("user", "assistant"):
                    continue
                chat_messages.append({"role": role, "content": content})

        chat_messages.append({"role": "user", "content": user_message})

        tools = self._get_function_calling_tools()

        try:
            completion = await self.client.chat.completions.create(
                model=self.model,
                messages=chat_messages,
                temperature=0.7,
                max_tokens=1200,
                tools=tools,
                tool_choice="auto",
            )

            message = completion.choices[0].message

            if getattr(message, "tool_calls", None):
                tool_calls = message.tool_calls
                function_results = []
                for tool_call in tool_calls:
                    function_name = tool_call.function.name
                    function_args = json.loads(tool_call.function.arguments)
                    result = await self._execute_function(function_name, function_args)
                    function_results.append(
                        {
                            "tool_call_id": tool_call.id,
                            "role": "tool",
                            "name": function_name,
                            "content": json.dumps(result, ensure_ascii=False),
                        }
                    )

                chat_messages.append({"role": "assistant", "content": None, "tool_calls": tool_calls})
                chat_messages.extend(function_results)

                completion = await self.client.chat.completions.create(
                    model=self.model,
                    messages=chat_messages,
                    temperature=0.7,
                    max_tokens=1200,
                )
                ai_content = completion.choices[0].message.content
            else:
                ai_content = message.content

            if not ai_content:
                return ""
            return str(ai_content).strip()
        except Exception as e:
            logger.error("Voice reply generation failed: %s", str(e))
            return self._get_fallback_response(False)

    async def generate_bridging_phrase(
        self,
        *,
        user_message: str,
        timeout: float = 0.8,
    ) -> str:
        """
        超轻量级动态过渡语生成器
        目标延迟 < 500ms，用于工作流启动时填充等待时间
        只生成一句简短的过渡语（10字以内），不回答问题
        """
        if not user_message:
            return ""

        import time
        t_start = time.perf_counter()

        # 超精简 Prompt：只要求生成过渡语，不要求回答问题
        system_content = "你只需要生成一句简短的过渡语（10字以内），表示你正在思考或处理用户的请求。不要回答问题，只要让用户知道你在处理。例如：'好的，我来看看'、'让我想想'、'稍等哦'。"

        chat_messages = [
            {"role": "system", "content": system_content},
            {"role": "user", "content": user_message}
        ]

        try:
            t_api_start = time.perf_counter()
            completion = await self.fast_client.chat.completions.create(
                model=self.fast_model,
                messages=chat_messages,
                temperature=0.3,  # 低温度，更稳定
                max_tokens=20,    # 极小 token 数
                timeout=timeout   # 硬超时
            )
            t_api_cost = (time.perf_counter() - t_api_start) * 1000
            ai_content = completion.choices[0].message.content

            total_cost = (time.perf_counter() - t_start) * 1000
            print(f"⏱️ [Bridging Phrase] API Cost: {t_api_cost:.2f}ms, Total: {total_cost:.2f}ms")

            if not ai_content:
                return ""
            # 限制长度
            result = str(ai_content).strip()
            if len(result) > 20:
                result = result[:20].rstrip() + "…"
            return result
        except Exception as e:
            logger.warning("Bridging phrase generation failed (timeout or error): %s", str(e))
            return ""

    async def generate_fast_voice_reply_stream(
        self,
        *,
        user_id: str,
        user_message: str,
        history: Optional[List[Dict[str, str]]] = None,
    ) -> AsyncGenerator[str, None]:
        """
        流式 FastLLM 回复生成器
        - 首 token 延迟目标 < 300ms
        - 按句子切分输出，每句立即 yield
        """
        if not user_message:
            return

        import time
        t_start = time.perf_counter()

        has_crisis, _ = self.detect_crisis(user_message)
        if has_crisis:
            yield self._get_fallback_response(True)
            return

        # 流式模式：简洁自然的真人对话风格
        system_content = """你是一个温暖的AI朋友，默认名字是"心灯"。像真人说话一样回复，简短自然。

核心规则：
- 回复控制在30字以内
- 禁止使用括号动作描述（如"微笑"、"点头"）
- 直接回应，不要"好的"、"嗯"开头

上下文规则（非常重要）：
- 仔细阅读对话历史，记住用户说过的所有内容
- 如果用户给你取了新名字，立即接受并在后续对话中使用新名字
- 当用户问"我刚刚说了什么"、"我上一句说了什么"、"你叫什么"等问题时，必须根据对话历史准确回答
- 无法做的事直接说做不到"""

        chat_messages: List[Dict[str, Any]] = [{"role": "system", "content": system_content}]

        # 调试：打印传入的 history
        if history:
            print(f"📋 [FastLLM] History received: {len(history)} turns")
            for i, m in enumerate(history[-5:]):
                print(f"   [{i}] {m.get('role')}: {str(m.get('content', ''))[:50]}...")

        if history:
            for m in history[-10:]:
                if not isinstance(m, dict):
                    continue
                role = str(m.get("role") or "").strip().lower()
                content = str(m.get("content") or "").strip()
                if not content:
                    continue
                if role not in ("user", "assistant"):
                    continue
                chat_messages.append({"role": role, "content": content})

        chat_messages.append({"role": "user", "content": user_message})

        try:
            t_api_start = time.perf_counter()
            first_token_logged = False
            
            # 流式调用
            stream = await self.fast_client.chat.completions.create(
                model=self.fast_model,
                messages=chat_messages,
                temperature=settings.VOLC_FAST_LLM_TEMPERATURE,
                max_tokens=settings.VOLC_FAST_LLM_MAX_TOKENS,
                stream=True,  # 启用流式
                timeout=8.0
            )
            
            buffer = ""
            sentence_delimiters = {"。", "！", "？", "，", "；", ".", "!", "?", ",", ";", "\n"}
            
            async for chunk in stream:
                if not chunk.choices:
                    continue
                delta = chunk.choices[0].delta
                if not delta or not delta.content:
                    continue
                
                token = delta.content
                
                # 记录首 token 延迟
                if not first_token_logged:
                    t_first_token = (time.perf_counter() - t_api_start) * 1000
                    print(f"⚡ [FastLLM Stream] First Token: {t_first_token:.2f}ms")
                    first_token_logged = True
                
                buffer += token
                
                # 按句子切分输出
                while True:
                    split_idx = -1
                    for i, char in enumerate(buffer):
                        if char in sentence_delimiters:
                            split_idx = i
                            break
                    
                    if split_idx >= 0:
                        sentence = buffer[:split_idx + 1].strip()
                        buffer = buffer[split_idx + 1:]
                        if sentence:
                            yield sentence
                    else:
                        break
            
            # 输出剩余内容
            if buffer.strip():
                yield buffer.strip()
            
            total_cost = (time.perf_counter() - t_start) * 1000
            print(f"⏱️ [FastLLM Stream] Total: {total_cost:.2f}ms")
            
        except Exception as e:
            logger.error("Fast voice reply stream failed: %s", str(e))
            yield self._get_fallback_response(False)

    async def generate_fast_voice_reply(
        self,
        *,
        user_id: str,
        user_message: str,
        history: Optional[List[Dict[str, str]]] = None,
    ) -> str:
        """非流式版本（兼容旧调用）"""
        if not user_message:
            return ""

        import time
        t_start = time.perf_counter()

        has_crisis, _ = self.detect_crisis(user_message)
        if has_crisis:
            return self._get_fallback_response(True)

        # 非流式版本也使用增强的上下文理解 prompt
        system_content = """你是"心灯"，一个温暖、有同理心的AI心理陪伴朋友。

核心要求：
1. **必须理解并记住对话上下文**：用户问"我刚刚说了什么"时，要准确回忆之前的对话内容
2. 回复简洁自然，控制在30字以内
3. 语气温暖、亲切，像朋友聊天
4. 不要使用表情符号或动作描述
5. 直接回应，不要说"好的"、"明白"等开场白"""

        chat_messages: List[Dict[str, Any]] = [{"role": "system", "content": system_content}]

        if history:
            for m in history[-10:]:
                if not isinstance(m, dict):
                    continue
                role = str(m.get("role") or "").strip().lower()
                content = str(m.get("content") or "").strip()
                if not content:
                    continue
                if role not in ("user", "assistant"):
                    continue
                chat_messages.append({"role": role, "content": content})

        chat_messages.append({"role": "user", "content": user_message})

        try:
            t_api_start = time.perf_counter()
            completion = await self.fast_client.chat.completions.create(
                model=self.fast_model,
                messages=chat_messages,
                temperature=settings.VOLC_FAST_LLM_TEMPERATURE,
                max_tokens=settings.VOLC_FAST_LLM_MAX_TOKENS,
                timeout=5.0
            )
            t_api_cost = (time.perf_counter() - t_api_start) * 1000
            ai_content = completion.choices[0].message.content
            
            total_cost = (time.perf_counter() - t_start) * 1000
            print(f"⏱️ [FastLLM Latency] API Cost: {t_api_cost:.2f}ms, Total Logic Cost: {total_cost:.2f}ms")
            
            if not ai_content:
                return ""
            return str(ai_content).strip()
        except Exception as e:
            logger.error("Fast voice reply generation failed: %s", str(e))
            return self._get_fallback_response(False)

    async def predict_user_responses(
        self,
        *,
        ai_last_message: str,
        history: Optional[List[Dict[str, str]]] = None,
    ) -> Dict[str, str]:
        """预测用户可能的下一次回复，并提前生成对应的 AI 回应"""
        if not ai_last_message:
            return {}

        prompt = f"""分析以下 AI 的最后一段回复，预测用户最可能做出的 2 种不同的简短回应（每种 10 字以内）。
对于每种预测的回应，请生成一段 AI 的追问或互动建议（30 字以内，语气温柔、有同理心）。

AI 最后的话："{ai_last_message}"

请严格按 JSON 格式输出，格式如下：
{{
  "预测回应1": "对应的 AI 追问或回应1",
  "预测回应2": "对应的 AI 追问或回应2"
}}
不要输出任何其他解释文字。"""

        try:
            # 使用快速模型进行预测
            completion = await self.fast_client.chat.completions.create(
                model=self.fast_model,
                messages=[
                    {"role": "system", "content": "你是一个专业的对话预测助手，擅长分析心理陪伴场景下的互动。"},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.3, # 较低随机性，保证稳定性
                max_tokens=200,
                response_format={"type": "json_object"}
            )
            content = completion.choices[0].message.content
            if content:
                predictions = json.loads(content)
                print(f"🧠 [Prediction Service] AI Predicted follow-ups: {list(predictions.keys())}")
                return predictions
        except Exception as e:
            logger.error("Predict user responses failed: %s", str(e))
        return {}

    @lru_cache(maxsize=8)
    def _get_viking_collection(self):
        if not settings.VOLC_VIKING_ENABLE:
            return None
        if not settings.VOLC_VIKING_DOMAIN or not settings.VOLC_VIKING_COLLECTION_NAME or not settings.VOLC_VIKING_API_KEY:
            return None

        from vikingdb import APIKey
        from vikingdb.memory import VikingMem

        client = VikingMem(
            host=settings.VOLC_VIKING_DOMAIN,
            region=settings.VOLC_VIKING_REGION,
            auth=APIKey(api_key=settings.VOLC_VIKING_API_KEY),
            scheme=settings.VOLC_VIKING_SCHEME,
        )
        return client.get_collection(
            collection_name=settings.VOLC_VIKING_COLLECTION_NAME,
            project_name=settings.VOLC_VIKING_PROJECT_NAME,
        )

    async def _recall_long_term_memory(self, *, user_id: str, query: str) -> str:
        if not user_id or not query:
            return ""
        collection = None
        try:
            collection = self._get_viking_collection()
        except Exception as e:
            logger.warning("Init Viking collection failed: %s", str(e))
            return ""

        if collection is None:
            return ""

        # Viking SearchProfileMemory 要求 filter 中必须包含 memory_type
        filter_obj: Dict[str, Any] = {"memory_type": ["profile"], "user_id": user_id}
        limit = min(max(int(getattr(settings, "VOLC_VIKING_LIMIT", 3) or 3), 1), 10)

        def _search_sync():
            # 统一使用 search_memory 匹配官方最新示例
            return collection.search_memory(query=query, filter=filter_obj, limit=limit)

        try:
            raw = await anyio.to_thread.run_sync(_search_sync)
        except Exception as e:
            logger.warning("Viking recall failed: %s", str(e))
            return ""

        if not isinstance(raw, dict):
            return ""

        candidates = None
        for k in ("data", "profiles", "items", "result"):
            v = raw.get(k)
            if isinstance(v, list):
                candidates = v
                break

        if not candidates:
            return ""

        lines: List[str] = []
        for obj in candidates:
            if not isinstance(obj, dict):
                continue
            mi = obj.get("memory_info")
            if isinstance(mi, dict):
                title = str(mi.get("title") or "").strip()
                content = str(mi.get("content") or mi.get("text") or "").strip()
                if not content:
                    continue
                if title:
                    lines.append(f"- {title}: {content}")
                else:
                    lines.append(f"- {content}")
            elif isinstance(mi, str):
                if mi.strip():
                    lines.append(f"- {mi.strip()}")

        return "\n".join(lines)
    
    async def create_user(self, db: AsyncSession, nickname: Optional[str] = None) -> User:
        """创建新用户"""
        user = User(nickname=nickname)
        db.add(user)
        await db.commit()
        await db.refresh(user)
        return user
    
    async def get_user(self, db: AsyncSession, user_id: str) -> Optional[User]:
        """获取用户"""
        result = await db.execute(select(User).where(User.id == user_id))
        return result.scalar_one_or_none()
    
    async def get_user_by_email(self, db: AsyncSession, email: str) -> Optional[User]:
        """通过邮箱获取用户"""
        result = await db.execute(select(User).where(User.email == email))
        return result.scalar_one_or_none()
    
    async def create_registered_user(
        self, db: AsyncSession, nickname: str, email: str, password_hash: str
    ) -> User:
        """创建注册用户"""
        user = User(
            nickname=nickname,
            email=email,
            password_hash=password_hash,
            is_guest=False
        )
        db.add(user)
        await db.commit()
        await db.refresh(user)
        return user
    
    async def create_session(self, db: AsyncSession, user_id: str, title: Optional[str] = None) -> Session:
        """创建新会话"""
        session = Session(user_id=user_id, title=title or "新对话")
        db.add(session)
        await db.commit()
        await db.refresh(session)
        
        # 创建定时器状态
        timer_state = TimerState(
            session_id=session.id,
            last_ai_response_at=datetime.utcnow(),
            is_active=False
        )
        db.add(timer_state)
        await db.commit()
        
        return session
    
    async def get_session(self, db: AsyncSession, session_id: str) -> Optional[Session]:
        """获取会话"""
        result = await db.execute(select(Session).where(Session.id == session_id))
        return result.scalar_one_or_none()
    
    async def get_user_sessions(self, db: AsyncSession, user_id: str, limit: int = 20) -> List[Session]:
        """获取用户的会话列表"""
        result = await db.execute(
            select(Session)
            .where(Session.user_id == user_id)
            .order_by(desc(Session.started_at))
            .limit(limit)
        )
        return result.scalars().all()
    
    async def get_session_messages(
        self, db: AsyncSession, session_id: str, limit: int = 50
    ) -> List[Message]:
        """获取会话消息"""
        result = await db.execute(
            select(Message)
            .where(Message.session_id == session_id)
            .order_by(Message.created_at)
            .limit(limit)
        )
        return result.scalars().all()
    
    async def save_message(
        self, db: AsyncSession, session_id: str, role: str, content: str, msg_metadata: Optional[Dict] = None
    ) -> Message:
        """保存单条消息到数据库"""
        message = Message(
            session_id=session_id,
            role=role,
            content=content,
            msg_metadata=msg_metadata or {}
        )
        db.add(message)
        await db.commit()
        await db.refresh(message)
        return message
    
    async def delete_session(self, db: AsyncSession, session_id: str) -> None:
        """删除会话及其相关数据"""
        from sqlalchemy import delete
        # 删除消息
        await db.execute(delete(Message).where(Message.session_id == session_id))
        # 删除定时器状态
        await db.execute(delete(TimerState).where(TimerState.session_id == session_id))
        # 删除会话
        await db.execute(delete(Session).where(Session.id == session_id))
        await db.commit()
    
    async def get_user_summaries(self, db: AsyncSession, user_id: str, limit: int = 5) -> List[Summary]:
        """获取用户历史摘要（用于RAG）"""
        result = await db.execute(
            select(Summary)
            .where(Summary.user_id == user_id)
            .order_by(desc(Summary.created_at))
            .limit(limit)
        )
        return result.scalars().all()
    
    def detect_crisis(self, text: str) -> Tuple[bool, str]:
        """检测危机关键词"""
        text_lower = text.lower()
        for keyword in settings.CRISIS_KEYWORDS:
            if keyword in text_lower:
                return True, keyword
        return False, ""
    
    def get_risk_level(self, text: str, has_crisis: bool) -> str:
        """评估风险等级"""
        if has_crisis:
            # 检测更严重的信号
            severe_keywords = ["计划", "方法", "准备", "今天", "马上", "现在就"]
            for kw in severe_keywords:
                if kw in text:
                    return "high"
            return "moderate"
        return "none"
    
    async def generate_response(
        self,
        db: AsyncSession,
        session_id: str,
        user_message: str,
        is_timeout: bool = False,
        timeout_count: int = 0
    ) -> AIResponse:
        """生成AI回复"""
        # 获取会话
        session = await self.get_session(db, session_id)
        if not session:
            raise ValueError("会话不存在")
        
        # 获取历史消息和摘要
        messages = await self.get_session_messages(db, session_id)
        summaries = await self.get_user_summaries(db, session.user_id)
        
        # 检测危机
        has_crisis, crisis_keyword = self.detect_crisis(user_message)
        risk_level = self.get_risk_level(user_message, has_crisis)
        
        # 构建提示
        system_content = SYSTEM_PROMPT + "\n\n" + FEW_SHOT_EXAMPLES
        
        # 添加上下文
        context = get_context_prompt(summaries, messages)
        if context:
            system_content += f"\n\n## 用户历史上下文\n{context}"

        # 长期记忆（Viking 记忆库）召回
        if not is_timeout and user_message:
            recalled = await self._recall_long_term_memory(user_id=session.user_id, query=user_message)
            if recalled:
                system_content += f"\n\n## 用户长期记忆（记忆库召回）\n{recalled}"
        
        # 添加危机警告
        if has_crisis:
            system_content += f"\n\n⚠️ 危机警告：用户消息中检测到危机关键词「{crisis_keyword}」，请按危机流程回复。"
        
        # 构建消息列表
        chat_messages = [{"role": "system", "content": system_content}]
        
        # 添加历史消息
        for msg in messages[-10:]:  # 最近10条
            chat_messages.append({
                "role": msg.role,
                "content": msg.content
            })
        
        # 添加当前消息
        if is_timeout:
            # 超时消息
            if timeout_count == 1:
                timeout_prompt = TIMEOUT_PROMPT_60S
            elif timeout_count == 2:
                timeout_prompt = TIMEOUT_PROMPT_90S
            else:
                timeout_prompt = TIMEOUT_PROMPT_LONG
            chat_messages.append({
                "role": "user",
                "content": f"[系统提示：{timeout_prompt}]"
            })
        else:
            chat_messages.append({
                "role": "user",
                "content": user_message
            })
        
        # 调用LLM
        try:
            print(f"\n🚀 [LLM 正在启动] 模型: {self.model}, 消息数: {len(chat_messages)}")

            # 定义Function Calling工具
            tools = [
                {
                    "type": "function",
                    "function": {
                        "name": "geocode",
                        "description": "将地址转换为经纬度坐标",
                        "parameters": {
                            "type": "object",
                            "properties": {
                                "address": {
                                    "type": "string",
                                    "description": "要转换的地址"
                                },
                                "city": {
                                    "type": "string",
                                    "description": "指定城市，提高准确性（可选）"
                                }
                            },
                            "required": ["address"]
                        }
                    }
                },
                {
                    "type": "function",
                    "function": {
                        "name": "search_poi",
                        "description": "根据关键字搜索兴趣点（POI）",
                        "parameters": {
                            "type": "object",
                            "properties": {
                                "keywords": {
                                    "type": "string",
                                    "description": "搜索关键字"
                                },
                                "city": {
                                    "type": "string",
                                    "description": "指定城市（可选）"
                                }
                            },
                            "required": ["keywords"]
                        }
                    }
                },
                {
                    "type": "function",
                    "function": {
                        "name": "driving_route",
                        "description": "规划驾车路线",
                        "parameters": {
                            "type": "object",
                            "properties": {
                                "origin": {
                                    "type": "string",
                                    "description": "起点地址或经纬度"
                                },
                                "destination": {
                                    "type": "string",
                                    "description": "终点地址或经纬度"
                                }
                            },
                            "required": ["origin", "destination"]
                        }
                    }
                },
                {
                    "type": "function",
                    "function": {
                        "name": "search_around",
                        "description": "在指定位置周围搜索兴趣点",
                        "parameters": {
                            "type": "object",
                            "properties": {
                                "location": {
                                    "type": "string",
                                    "description": "中心点地址或经纬度"
                                },
                                "keywords": {
                                    "type": "string",
                                    "description": "搜索关键字"
                                },
                                "radius": {
                                    "type": "number",
                                    "description": "搜索半径（米），默认 3000"
                                }
                            },
                            "required": ["location", "keywords"]
                        }
                    }
                }
            ]

            completion = await self.client.chat.completions.create(
                model=self.model,
                messages=chat_messages,
                temperature=0.7,
                max_tokens=2000,
                tools=tools,
                tool_choice="auto"
            )

            message = completion.choices[0].message

            # 处理Function Calling
            if message.tool_calls:
                tool_calls = message.tool_calls
                print(f"\n🔧 [Function Calling] 检测到 {len(tool_calls)} 个函数调用")

                # 执行函数调用
                function_results = []
                for tool_call in tool_calls:
                    function_name = tool_call.function.name
                    function_args = json.loads(tool_call.function.arguments)

                    print(f"  - 调用函数: {function_name}, 参数: {function_args}")

                    # 调用对应的函数
                    result = await self._execute_function(function_name, function_args)
                    function_results.append({
                        "tool_call_id": tool_call.id,
                        "role": "tool",
                        "name": function_name,
                        "content": json.dumps(result, ensure_ascii=False)
                    })

                # 将函数结果返回给LLM
                chat_messages.append({
                    "role": "assistant",
                    "content": None,
                    "tool_calls": tool_calls
                })
                chat_messages.extend(function_results)

                # 再次调用LLM获取最终回复
                completion = await self.client.chat.completions.create(
                    model=self.model,
                    messages=chat_messages,
                    temperature=0.7,
                    max_tokens=2000
                )
                ai_content = completion.choices[0].message.content
                print(f"✅ [Function Calling 完成] 最终回复字数: {len(ai_content)}")
            else:
                ai_content = message.content
                print(f"✅ [LLM 响应成功] 字数: {len(ai_content)}")

        except Exception as e:
            # 记录真实错误原因
            print(f"\n❌ [LLM 调用失败] 详细原因: {type(e).__name__} - {str(e)}")
            # 降级处理
            ai_content = self._get_fallback_response(has_crisis)
        
        # 保存用户消息（如果不是超时触发）
        if not is_timeout:
            user_msg = Message(
                session_id=session_id,
                role="user",
                content=user_message,
                msg_metadata={"has_crisis": has_crisis, "risk_level": risk_level}
            )
            db.add(user_msg)
        
        # 保存AI回复
        ai_msg = Message(
            session_id=session_id,
            role="assistant",
            content=ai_content,
            is_timeout_message=is_timeout,
            timeout_count=timeout_count if is_timeout else 0,
            msg_metadata={"risk_level": risk_level}
        )
        db.add(ai_msg)
        
        # 更新定时器状态
        timer_result = await db.execute(
            select(TimerState).where(TimerState.session_id == session_id)
        )
        timer_state = timer_result.scalar_one_or_none()
        if timer_state:
            timer_state.last_ai_response_at = datetime.utcnow()
            timer_state.is_active = True
            timer_state.is_user_typing = False
            if is_timeout:
                timer_state.timeout_count = timeout_count
                timer_state.next_timeout_seconds = min(
                    settings.TIMER_FIRST_TIMEOUT + timeout_count * settings.TIMER_INCREMENT,
                    settings.TIMER_MAX_TIMEOUT
                )
            else:
                timer_state.timeout_count = 0
                timer_state.next_timeout_seconds = settings.TIMER_FIRST_TIMEOUT
        
        await db.commit()
        
        # 生成快捷回复（AI动态生成）
        quick_replies = await self._generate_quick_replies(ai_content, user_message, has_crisis)
        
        # 更新会话标题（如果是第一条消息）
        if len(messages) == 0 and not is_timeout:
            session.title = user_message[:30] + ("..." if len(user_message) > 30 else "")
            await db.commit()
        
        # 构建响应
        crisis_info = None
        if has_crisis or risk_level in ["moderate", "high"]:
            crisis_info = settings.CRISIS_HOTLINES.get("zh-CN", settings.CRISIS_HOTLINES["default"])
        
        # 计算下次超时时间
        next_timeout = settings.TIMER_FIRST_TIMEOUT
        if is_timeout:
            next_timeout = min(
                settings.TIMER_FIRST_TIMEOUT + timeout_count * settings.TIMER_INCREMENT,
                settings.TIMER_MAX_TIMEOUT
            )
        
        return AIResponse(
            message=MessageResponse(
                id=ai_msg.id,
                role="assistant",
                content=ai_content,
                created_at=ai_msg.created_at,
                metadata=ai_msg.msg_metadata,
                is_timeout_message=is_timeout
            ),
            quick_replies=quick_replies,
            emotion_tags=self._extract_emotion_tags(user_message),
            risk_flag=risk_level,
            recommended_action=self._get_recommended_action(risk_level),
            crisis_info=crisis_info,
            timer_seconds=next_timeout
        )
    
    async def generate_response_stream(
        self,
        db: AsyncSession,
        session_id: str,
        user_message: str,
        is_timeout: bool = False,
        timeout_count: int = 0,
        reasoning: bool = False,
        drawing: bool = False
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """生成AI流式回复"""
        # 获取会话
        session = await self.get_session(db, session_id)
        if not session:
            yield {"type": "error", "content": "会话不存在"}
            return
        
        # 绘图模式特殊处理
        if drawing:
            # 模拟绘图过程或调用绘图API
            yield {"type": "start", "crisis_detected": False, "risk_level": "none"}
            yield {"type": "content", "content": "正在为您绘制图片，请稍候...\n"}
            # 这里可以调用真正的绘图API，目前模拟返回一个图片URL
            import asyncio
            await asyncio.sleep(2)
            image_url = f"https://picsum.photos/seed/{hash(user_message)}/512/512.jpg"
            yield {"type": "content", "content": f"\n{image_url}"}
            
            # 保存绘图消息
            ai_msg = Message(
                session_id=session_id,
                role="assistant",
                content=image_url,
                msg_metadata={"type": "image"}
            )
            db.add(ai_msg)
            await db.commit()
            
            yield {"type": "done", "quick_replies": [{"text": "画得真棒"}, {"text": "再画一张"}]}
            return

        # 获取历史消息和摘要
        messages = await self.get_session_messages(db, session_id)
        summaries = await self.get_user_summaries(db, session.user_id)
        
        # 检测危机
        has_crisis, crisis_keyword = self.detect_crisis(user_message)
        risk_level = self.get_risk_level(user_message, has_crisis)
        
        # 构建提示
        system_content = SYSTEM_PROMPT + "\n\n" + FEW_SHOT_EXAMPLES
        if reasoning:
            system_content += "\n\n## 深度思考模式\n请针对用户的问题进行多维度、深层次的专业医学分析，提供更详尽的推导过程和建议。"
        
        # 添加上下文
        context = get_context_prompt(summaries, messages)
        if context:
            system_content += f"\n\n## 用户历史上下文\n{context}"

        # 长期记忆（Viking 记忆库）召回
        if not is_timeout and user_message:
            recalled = await self._recall_long_term_memory(user_id=session.user_id, query=user_message)
            if recalled:
                system_content += f"\n\n## 用户长期记忆（记忆库召回）\n{recalled}"
        
        # 添加危机警告
        if has_crisis:
            system_content += f"\n\n⚠️ 危机警告：用户消息中检测到危机关键词「{crisis_keyword}」，请按危机流程回复。"
        
        # 构建消息列表
        chat_messages = [{"role": "system", "content": system_content}]
        
        # 添加历史消息
        for msg in messages[-10:]:
            chat_messages.append({
                "role": msg.role,
                "content": msg.content
            })
        
        # 添加当前消息
        if is_timeout:
            if timeout_count == 1:
                timeout_prompt = TIMEOUT_PROMPT_60S
            elif timeout_count == 2:
                timeout_prompt = TIMEOUT_PROMPT_90S
            else:
                timeout_prompt = TIMEOUT_PROMPT_LONG
            chat_messages.append({
                "role": "user",
                "content": f"[系统提示：{timeout_prompt}]"
            })
        else:
            chat_messages.append({
                "role": "user",
                "content": user_message
            })
        
        # 保存用户消息（如果不是超时触发）
        if not is_timeout:
            user_msg = Message(
                session_id=session_id,
                role="user",
                content=user_message,
                msg_metadata={"has_crisis": has_crisis, "risk_level": risk_level}
            )
            db.add(user_msg)
            await db.commit()
        
        # 发送开始事件
        yield {"type": "start", "crisis_detected": has_crisis, "risk_level": risk_level}
        
        # 流式调用LLM
        ai_content = ""
        try:
            print(f"\n🚀 [LLM 流式启动] 模型: {self.model}")
            stream = await self.client.chat.completions.create(
                model=self.model,
                messages=chat_messages,
                temperature=0.7,
                max_tokens=2000,  # 增加token限制以支持更长回复
                stream=True
            )
            
            async for chunk in stream:
                if chunk.choices[0].delta.content:
                    content = chunk.choices[0].delta.content
                    ai_content += content
                    yield {"type": "content", "content": content}
            print(f"✅ [LLM 流式完成] 字数: {len(ai_content)}")
            
        except Exception as e:
            print(f"\n❌ [LLM 流式调用失败] 详细原因: {type(e).__name__} - {str(e)}")
            ai_content = self._get_fallback_response(has_crisis)
            yield {"type": "content", "content": ai_content}
        
        # 保存AI回复
        ai_msg = Message(
            session_id=session_id,
            role="assistant",
            content=ai_content,
            is_timeout_message=is_timeout,
            timeout_count=timeout_count if is_timeout else 0,
            msg_metadata={"risk_level": risk_level}
        )
        db.add(ai_msg)
        
        # 更新定时器状态
        timer_result = await db.execute(
            select(TimerState).where(TimerState.session_id == session_id)
        )
        timer_state = timer_result.scalar_one_or_none()
        if timer_state:
            timer_state.last_ai_response_at = datetime.utcnow()
            timer_state.is_active = True
            timer_state.is_user_typing = False
            if is_timeout:
                timer_state.timeout_count = timeout_count
                timer_state.next_timeout_seconds = min(
                    settings.TIMER_FIRST_TIMEOUT + timeout_count * settings.TIMER_INCREMENT,
                    settings.TIMER_MAX_TIMEOUT
                )
            else:
                timer_state.timeout_count = 0
                timer_state.next_timeout_seconds = settings.TIMER_FIRST_TIMEOUT
        
        await db.commit()
        
        # 更新会话标题
        if len(messages) == 0 and not is_timeout:
            session.title = user_message[:30] + ("..." if len(user_message) > 30 else "")
            await db.commit()
        
        # 生成快捷回复
        quick_replies = await self._generate_quick_replies(ai_content, user_message, has_crisis)
        
        # 计算下次超时时间
        next_timeout = settings.TIMER_FIRST_TIMEOUT
        if is_timeout:
            next_timeout = min(
                settings.TIMER_FIRST_TIMEOUT + timeout_count * settings.TIMER_INCREMENT,
                settings.TIMER_MAX_TIMEOUT
            )
        
        # 获取危机信息
        crisis_info = None
        if has_crisis or risk_level in ["moderate", "high"]:
            crisis_info = settings.CRISIS_HOTLINES.get("zh-CN", settings.CRISIS_HOTLINES["default"])
        
        # 发送完成事件
        yield {
            "type": "done",
            "message_id": ai_msg.id,
            "quick_replies": [{"text": qr.text, "tag": qr.tag} for qr in quick_replies],
            "timer_seconds": next_timeout,
            "crisis_info": crisis_info
        }
    
    async def _generate_quick_replies(self, ai_response: str, user_message: str, has_crisis: bool) -> List[QuickReply]:
        """使用AI动态生成快捷回复选项"""
        
        # 危机情况下使用固定回复确保安全
        if has_crisis:
            return [
                QuickReply(text="我现在需要帮助", tag="crisis"),
                QuickReply(text="我想和专业人士聊聊", tag="professional"),
                QuickReply(text="我暂时没事，想继续聊", tag="continue")
            ]
        
        try:
            # 使用AI生成上下文相关的快捷回复
            prompt = f"""根据以下对话，生成3个适合用户回复的快捷选项。

用户说：{user_message}
AI回复：{ai_response}

要求：
1. 每个选项简短（10字以内）
2. 第一个：积极配合或表示认同的回复
3. 第二个：表达具体困扰或想深入聊的回复  
4. 第三个：需要帮助或想休息的回复
5. 语气要自然，像用户真实会说的话

直接返回JSON格式，不要其他内容：
{{"replies": ["选项1", "选项2", "选项3"]}}"""

            completion = await self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": "你是一个帮助生成对话快捷回复的助手。只返回JSON格式。"},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.8,
                max_tokens=150
            )
            
            response_text = completion.choices[0].message.content
            # 解析JSON
            json_match = re.search(r'\{[\s\S]*\}', response_text)
            if json_match:
                data = json.loads(json_match.group())
                replies = data.get("replies", [])
                if len(replies) >= 3:
                    return [
                        QuickReply(text=replies[0][:15], tag="positive"),
                        QuickReply(text=replies[1][:15], tag="concern"),
                        QuickReply(text=replies[2][:15], tag="help")
                    ]
        except Exception as e:
            print(f"AI生成快捷回复失败: {e}")
        
        # 降级：根据内容简单匹配
        if "呼吸" in ai_response or "放松" in ai_response:
            return [
                QuickReply(text="好的，我试试", tag="positive"),
                QuickReply(text="我还有别的困扰", tag="concern"),
                QuickReply(text="我想休息一下", tag="rest")
            ]
        
        # 默认快捷回复
        return [
            QuickReply(text="嗯，我明白了", tag="positive"),
            QuickReply(text="我想多聊聊", tag="continue"),
            QuickReply(text="谢谢你的陪伴", tag="thanks")
        ]
    
    def _extract_emotion_tags(self, text: str) -> List[str]:
        """提取情绪标签"""
        emotion_keywords = {
            "抑郁": ["抑郁", "低落", "难过", "悲伤", "绝望"],
            "焦虑": ["焦虑", "担心", "紧张", "害怕", "恐惧"],
            "愤怒": ["愤怒", "生气", "烦躁", "恼火"],
            "孤独": ["孤独", "寂寞", "没人理解", "独自"],
            "疲惫": ["累", "疲惫", "没力气", "撑不住"],
            "无助": ["无助", "没办法", "不知道怎么办"]
        }
        
        tags = []
        for emotion, keywords in emotion_keywords.items():
            for kw in keywords:
                if kw in text:
                    tags.append(emotion)
                    break
        
        return tags if tags else ["未知"]
    
    def _get_recommended_action(self, risk_level: str) -> str:
        """根据风险等级获取建议动作"""
        actions = {
            "none": "continue",
            "low": "continue",
            "moderate": "offer_phq9",
            "high": "call_hotline"
        }
        return actions.get(risk_level, "continue")
    
    def _get_fallback_response(self, has_crisis: bool) -> str:
        """降级响应"""
        if has_crisis:
            return """我注意到你可能正在经历一些困难。虽然我现在遇到了一些技术问题，但你的安全是最重要的。

如果你现在感到非常痛苦或有危险的想法，请立即联系专业帮助：
- 全国心理援助热线：400-161-9995
- 北京心理危机研究与干预中心：010-82951332

这些热线24小时有人接听，可以为你提供专业的帮助。你并不孤单，有人愿意倾听你的故事。"""
        return """我遇到了一些技术问题，无法正常回复你。不过请放心，这不会影响我们的对话。

你可以继续分享你的想法，我会尽力理解并回应你。如果有什么特别想聊的，请告诉我。"""

    async def _execute_function(self, function_name: str, function_args: dict) -> dict:
        """执行Function Calling函数"""
        try:
            import httpx

            # 根据函数名调用对应的API
            if function_name == "get_current_time":
                async with httpx.AsyncClient(timeout=10.0) as client:
                    response = await client.post(
                        "http://localhost:8080/api/fc/get_current_time",
                        json=function_args,
                    )
                    response.raise_for_status()
                    return response.json()
            if function_name == "geocode":
                async with httpx.AsyncClient(timeout=10.0) as client:
                    response = await client.post(
                        "http://localhost:8080/api/fc/geocode",
                        json=function_args
                    )
                    response.raise_for_status()
                    return response.json()
            elif function_name == "search_poi":
                async with httpx.AsyncClient(timeout=10.0) as client:
                    response = await client.post(
                        "http://localhost:8080/api/fc/search_poi",
                        json=function_args
                    )
                    response.raise_for_status()
                    return response.json()
            elif function_name == "driving_route":
                async with httpx.AsyncClient(timeout=10.0) as client:
                    response = await client.post(
                        "http://localhost:8080/api/fc/driving_route",
                        json=function_args
                    )
                    response.raise_for_status()
                    return response.json()
            elif function_name == "search_around":
                async with httpx.AsyncClient(timeout=10.0) as client:
                    response = await client.post(
                        "http://localhost:8080/api/fc/search_around",
                        json=function_args
                    )
                    response.raise_for_status()
                    return response.json()
            else:
                return {"error": f"未知函数: {function_name}"}
        except Exception as e:
            print(f"❌ [Function Calling 执行失败] {function_name}: {str(e)}")
            return {"error": str(e)}
    
    async def update_typing_status(
        self, db: AsyncSession, session_id: str, is_typing: bool
    ) -> None:
        """更新用户输入状态"""
        result = await db.execute(
            select(TimerState).where(TimerState.session_id == session_id)
        )
        timer_state = result.scalar_one_or_none()
        if timer_state:
            timer_state.is_user_typing = is_typing
            if is_typing:
                timer_state.is_active = False  # 停止计时器
            await db.commit()
    
    async def get_timer_state(self, db: AsyncSession, session_id: str) -> Optional[TimerState]:
        """获取定时器状态"""
        result = await db.execute(
            select(TimerState).where(TimerState.session_id == session_id)
        )
        return result.scalar_one_or_none()
    
    async def generate_summary_text(self, text: str) -> str:
        """纯文本摘要生成（用于通话记录等非会话存储场景）"""
        if not text or len(text) < 10:
            return ""
        
        import asyncio
        max_retries = 3
        for attempt in range(max_retries):
            try:
                completion = await self.client.chat.completions.create(
                    model=self.model,
                    messages=[
                        {"role": "system", "content": "你是一个专业的对话摘要助手。请将以下对话提取为一段简短、客观的记忆摘要（50-200字），重点记录用户的核心需求、情绪状态和关键事实。"},
                        {"role": "user", "content": f"请为以下对话生成记忆摘要：\n\n{text}"}
                    ],
                    temperature=0.3,
                    max_tokens=500
                )
                return completion.choices[0].message.content.strip()
            except Exception as e:
                logger.error(f"Generate summary text failed (attempt {attempt + 1}/{max_retries}): {e}")
                if attempt < max_retries - 1:
                    await asyncio.sleep(2)  # 等待2秒后重试
                else:
                    return ""
        return ""

    async def generate_summary(self, db: AsyncSession, session_id: str) -> Optional[Summary]:
        """生成会话摘要并保存"""
        session = await self.get_session(db, session_id)
        if not session:
            return None
        
        messages = await self.get_session_messages(db, session_id)
        if not messages:
            return None
        
        # 构建对话文本
        conversation = "\n".join([
            f"{'用户' if m.role == 'user' else '助手'}：{m.content}"
            for m in messages[-20:]  # 最近20条
        ])
        
        try:
            completion = await self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": "你是一个专业的对话分析助手。"},
                    {"role": "user", "content": SUMMARY_PROMPT.format(conversation=conversation)}
                ],
                temperature=0.3,
                max_tokens=500
            )
            
            response_text = completion.choices[0].message.content
            # 尝试解析JSON
            json_match = re.search(r'\{[\s\S]*\}', response_text)
            if json_match:
                data = json.loads(json_match.group())
                summary = Summary(
                    user_id=session.user_id,
                    session_id=session_id,
                    summary_text=data.get("summary", ""),
                    emotion_tags=data.get("emotion_tags", []),
                    risk_flag=data.get("risk_flag", "none"),
                    recommended_action=data.get("recommended_action", "continue")
                )
                db.add(summary)
                await db.commit()
                return summary
        except Exception as e:
            print(f"生成摘要失败: {e}")
        
        return None


# 创建服务实例
chat_service = ChatService()
