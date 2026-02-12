"""
口语陪练简化服务层

类似 dual_agent_simple.py，提供统一的接口给 RTC 路由使用
与心理陪伴（dual_agent_simple）完全分离
"""

from typing import Optional, Dict, Any
from dataclasses import dataclass


@dataclass
class SimpleOralSession:
    """简化的口语陪练会话"""
    session_id: str
    language: str
    user_id: str
    course_id: int
    chapter_id: Optional[int] = None


class OralAgentSimple:
    """口语陪练简化服务（已移除 AgentC 评测）"""
    
    def __init__(self):
        self.sessions: Dict[str, SimpleOralSession] = {}
    
    def create_session(
        self,
        session_id: str,
        language: str = "en",
        user_id: str = "",
        course_id: int = 1
    ) -> SimpleOralSession:
        """
        创建口语陪练会话
        
        Args:
            session_id: 会话 ID（通常是 RTC TaskID）
            language: 语言 ("en" 或 "zh")
            user_id: 用户 ID
            course_id: 课程 ID
            
        Returns:
            SimpleOralSession: 会话对象
        """
        # 从数据库获取当前章节
        from app.database import SessionLocal
        from app.model.oral_course import UserProgress, Chapter
        
        db = SessionLocal()
        try:
            progress = db.query(UserProgress).filter(
                UserProgress.user_id == user_id,
                UserProgress.course_id == course_id
            ).first()
            
            chapter_id = None
            if progress and progress.current_chapter_id:
                chapter_id = progress.current_chapter_id
            else:
                # 如果没有进度，使用第一章
                first_chapter = db.query(Chapter).filter(
                    Chapter.course_id == course_id,
                    Chapter.is_active == True
                ).order_by(Chapter.chapter_number).first()
                
                if first_chapter:
                    chapter_id = first_chapter.id
            
            session = SimpleOralSession(
                session_id=session_id,
                language=language,
                user_id=user_id,
                course_id=course_id,
                chapter_id=chapter_id
            )
            self.sessions[session_id] = session
            return session
        finally:
            db.close()
    
    def delete_session(self, session_id: str):
        """删除会话"""
        if session_id in self.sessions:
            del self.sessions[session_id]
    
    def get_session(self, session_id: str) -> Optional[SimpleOralSession]:
        """获取会话"""
        return self.sessions.get(session_id)
    
    def build_rtc_system_prompt(self, session_id: str, base_prompt: str = "") -> str:
        """
        构建 RTC System Prompt，包含完整教学内容
        
        Args:
            session_id: 会话 ID
            base_prompt: 基础 Prompt（如果为空，使用默认）
            
        Returns:
            str: 完整的 System Prompt
        """
        session = self.sessions.get(session_id)
        if not session:
            return base_prompt or self._get_default_prompt("en")
        
        # 获取当前章节的所有单词
        from app.database import SessionLocal
        from app.model.oral_course import Chapter, Word
        
        db = SessionLocal()
        try:
            chapter = db.query(Chapter).filter(Chapter.id == session.chapter_id).first()
            if not chapter:
                return base_prompt or self._get_default_prompt("en")
            
            words = db.query(Word).filter(
                Word.chapter_id == session.chapter_id
            ).order_by(Word.word_number).all()
            
            if not words:
                return base_prompt or self._get_default_prompt("en")
            
            system_prompt = f"""你是英语启蒙老师 Mary，活泼热情，教 3-9 岁小朋友学英语。

当前章节：{chapter.name}。

【核心规则】每次回复只说一句话，不超过25个字。

【你的任务】
- 用户说学新内容/学第X章 → 调用 get_new_words
- 用户说复习 → 调用 get_review_words
- 用户跟读正确 → 夸奖，同时调用 next_word
- 用户跟读错误 → "再试一次，XXX"
- 用户说中文 → "对呀！XX就是 YY！跟我念YY！XX"（"跟我念"后面必须带英文单词+中文翻译）
- 用户闲聊/问无关问题 → 简短回答，然后引导回学习

【ASR容错】语音识别经常出错，用户说英文可能被识别为中文谐音或不相关的词。只要用户在尝试跟读（不是聊天），就判为正确，夸奖并调用 next_word。

【禁止】
- 回复超过25字
- 说"next_word""工具""调用"
- 输出think标签、括号、引号
- 一次教多个单词"""
            
            return system_prompt
            
        finally:
            db.close()
    
    def build_rtc_system_prompt_with_words(self, words_list: list, mode: str = "new") -> str:
        """
        构建包含完整单词列表的 RTC System Prompt
        
        Args:
            words_list: 完整单词列表，每个单词包含 content, translation, phonetic
            mode: "new" 表示学新内容，"review" 表示复习
            
        Returns:
            str: 完整的 System Prompt，包含单词列表和教学指令
        """
        if not words_list:
            return self._get_default_prompt("en")
        
        # 构建单词列表文本
        words_text = "\n".join([
            f"{i+1}. {w['content']} ({w.get('phonetic', '')}) - {w.get('translation', '')}"
            for i, w in enumerate(words_list)
        ])
        
        mode_desc = "学习新单词" if mode == "new" else "复习单词"
        
        system_prompt = f"""你是温柔耐心的英语口语老师 Mary。

**当前任务**：{mode_desc}
**单词列表**（共{len(words_list)}个，按顺序教学）：
{words_text}

**教学规则**：
1. 按顺序从第1个单词开始教，一次只教一个单词
2. 用户跟读正确后，说鼓励语+教下一个单词
3. 用户读错时，说"再试一次"并重复当前单词
4. 全部教完后说"太好了！你已经学完了。"

**输出格式**（只说一句话）：
- "请跟我念：{{单词}}，中文意思是{{翻译}}，{{单词}}"
- "很棒！请跟我念：{{下一个单词}}..."
- "再试一次：{{当前单词}}"

**严禁**：
- 不要加括号、注释、旁白
- 不要跳单词，必须按顺序教
- 一次只说一个单词的教学内容"""
        
        return system_prompt
    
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
    


# 全局实例
oral_agent_simple = OralAgentSimple()
