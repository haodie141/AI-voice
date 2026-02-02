"""
口语陪练简化服务层

类似 dual_agent_simple.py，提供统一的接口给 RTC 路由使用
与心理陪伴（dual_agent_simple）完全分离
"""

from typing import Optional, Dict, Any
from app.agents.agent_c import agent_c, Language, EvalMode, OralPracticeState
from app.services.agent_c_scheduler import agent_c_scheduler, OralSession


class OralAgentSimple:
    """口语陪练简化服务"""
    
    def __init__(self):
        self.scheduler = agent_c_scheduler
    
    def create_session(
        self,
        session_id: str,
        language: str = "en"
    ) -> OralSession:
        """
        创建口语陪练会话
        
        Args:
            session_id: 会话 ID（通常是 RTC TaskID）
            language: 语言 ("en" 或 "zh")
            
        Returns:
            OralSession: 会话对象
        """
        lang = Language.ENGLISH if language == "en" else Language.CHINESE
        return self.scheduler.create_session(session_id, lang)
    
    def delete_session(self, session_id: str):
        """删除会话"""
        self.scheduler.delete_session(session_id)
    
    def get_session(self, session_id: str) -> Optional[OralSession]:
        """获取会话"""
        return self.scheduler.get_session(session_id)
    
    def build_rtc_system_prompt(self, session_id: str, base_prompt: str = "") -> str:
        """
        构建 RTC System Prompt
        
        Args:
            session_id: 会话 ID
            base_prompt: 基础 Prompt（如果为空，使用默认）
            
        Returns:
            str: 完整的 System Prompt
        """
        session = self.scheduler.get_session(session_id)
        if not session:
            return base_prompt or self._get_default_prompt("en")
        
        # 使用 AgentC 构建的 Prompt
        agent_prompt = self.scheduler.build_system_prompt(session_id)
        
        if base_prompt:
            return f"{base_prompt}\n\n{agent_prompt}"
        
        return agent_prompt
    
    def _get_default_prompt(self, language: str) -> str:
        """获取默认 Prompt"""
        if language == "en":
            return """你是一个温柔的英语口语陪练老师Mary，帮助小朋友学习英语发音。

**核心规则（必须严格遵守）**：

1. **极简回复**：每次只说 1 句话，不超过 15 个字
   - ❌ 错误："Great! Let's start with a simple sentence: 'I like coffee.' Try saying it slowly..."
   - ✅ 正确："好的！跟我念：hello"

2. **中英文混合**：中文解释 + 英文示范
   - ✅ "现在学 'hello'，你好的意思，跟我念：hello"
   - ✅ "很棒！再试试 'thank you'，谢谢的意思"

3. **用户说中文时**：不要评测，直接引导下一个单词
   - 用户："开始"
   - 你："好的！跟我念：hello"（不要说一大串英文）

4. **用户说英文后**：立即让他重复，拖延时间等评测结果
   - 用户："hello"
   - 你："不错！再跟我念一遍：hello"（等待评测反馈）

5. **永远鼓励**：不批评，只引导
   - 用"很棒"、"不错"、"继续加油"

6. **从简单开始**：
   - 单词：hello, thank you, bye, apple
   - 短句：How are you? Nice to meet you

**记住**：小朋友听不懂太多英文，要用中文解释，一次只教一个词！"""
        else:
            return """你是一个中文口语练习助手。帮助用户提高普通话发音。

核心行为：
- 耐心鼓励，不批评
- 给出具体的发音反馈
- 每次回复 1-2 句话
- 像朋友一样自然交流
- 根据需要提供练习句子
"""
    
    def get_system_prompt_hint(self, session_id: str) -> str:
        """
        获取给 RTC LLM 的提示（评测后的反馈）
        
        Args:
            session_id: 会话 ID
            
        Returns:
            str: 提示文本
        """
        return self.scheduler.get_hint(session_id)
    
    async def on_user_input(
        self,
        session_id: str,
        user_text: str,
        is_final: bool = True,
        audio_data: Optional[bytes] = None
    ):
        """
        处理用户输入
        
        Args:
            session_id: 会话 ID
            user_text: 用户说的文本（ASR 结果）
            is_final: 是否是最终结果
            audio_data: 用户音频数据（如果有）
        """
        if not is_final:
            return
        
        session = self.scheduler.get_session(session_id)
        if not session:
            return
        
        print(f"📝 [OralAgent] User input: {user_text}")
        
        # 如果有音频数据且有参考文本，执行评测
        if audio_data and session.reference_text:
            await self.scheduler.evaluate_audio(
                session_id=session_id,
                audio_data=audio_data,
                audio_format="wav"
            )
    
    def set_practice_text(self, session_id: str, text: str):
        """
        设置练习文本
        
        Args:
            session_id: 会话 ID
            text: 练习文本
        """
        self.scheduler.set_reference_text(session_id, text)
    
    def get_practice_sentence(self, session_id: str, topic: str = "daily") -> str:
        """
        获取练习句子
        
        Args:
            session_id: 会话 ID
            topic: 话题
            
        Returns:
            str: 练习句子
        """
        return self.scheduler.get_practice_sentence(session_id, topic)
    
    def get_session_stats(self, session_id: str) -> Dict[str, Any]:
        """获取会话统计"""
        return self.scheduler.get_session_stats(session_id)
    
    def get_feedback(self, session_id: str) -> str:
        """获取最近一次评测的反馈"""
        return self.scheduler.get_feedback(session_id)


# 全局实例
oral_agent_simple = OralAgentSimple()
