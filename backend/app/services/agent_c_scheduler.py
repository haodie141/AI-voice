"""
AgentC 调度器 - 口语陪练调度

功能：
- 管理口语陪练会话状态
- 调度评测任务
- 生成反馈并注入 RTC 上下文

与 AgentB 调度器完全分离
"""

import asyncio
from typing import Dict, Optional
from dataclasses import dataclass, field

from app.agents.agent_c import agent_c, Language, EvalMode, OralPracticeState, EvalResult


@dataclass
class OralSession:
    """口语陪练会话"""
    session_id: str
    state: OralPracticeState
    language: Language = Language.ENGLISH
    
    # 用户和课程信息
    user_id: str = ""
    course_id: int = 1  # 默认课程 ID
    
    # 当前练习的参考文本
    reference_text: str = ""
    
    # 是否等待用户朗读
    waiting_for_reading: bool = False
    
    # 评测结果缓存
    last_eval_result: Optional[EvalResult] = None
    last_feedback: str = ""
    last_hint: str = ""


class AgentCScheduler:
    """AgentC 调度器"""
    
    def __init__(self):
        # 会话存储
        self._sessions: Dict[str, OralSession] = {}
    
    def create_session(
        self,
        session_id: str,
        language: Language = Language.ENGLISH,
        user_id: str = "",
        course_id: int = 1
    ) -> OralSession:
        """
        创建口语陪练会话
        
        Args:
            session_id: 会话 ID
            language: 评测语言
            user_id: 用户 ID
            course_id: 课程 ID
            
        Returns:
            OralSession: 会话对象
        """
        state = OralPracticeState(
            session_id=session_id,
            language=language
        )
        
        session = OralSession(
            session_id=session_id,
            state=state,
            language=language,
            user_id=user_id,
            course_id=course_id
        )
        
        self._sessions[session_id] = session
        print(f"🎤 [AgentC] Created oral practice session: {session_id}, language: {language.value}, user: {user_id}, course: {course_id}")
        
        return session
    
    def get_session(self, session_id: str) -> Optional[OralSession]:
        """获取会话"""
        return self._sessions.get(session_id)
    
    def delete_session(self, session_id: str):
        """删除会话"""
        if session_id in self._sessions:
            session = self._sessions.pop(session_id)
            print(f"🗑️ [AgentC] Deleted oral practice session: {session_id}")
            print(f"   - Total evaluations: {session.state.eval_count}")
            print(f"   - Average score: {session.state.avg_score:.1f}")
    
    def set_reference_text(self, session_id: str, text: str):
        """
        设置参考文本（用户需要朗读的内容）
        
        Args:
            session_id: 会话 ID
            text: 参考文本
        """
        session = self.get_session(session_id)
        if session:
            session.reference_text = text
            session.waiting_for_reading = True
            session.state.current_text = text
            print(f"📝 [AgentC] Reference text set: {text[:50]}...")
    
    async def evaluate_audio(
        self,
        session_id: str,
        audio_data: bytes,
        text: Optional[str] = None,
        audio_format: str = "wav"
    ) -> Optional[EvalResult]:
        """
        评测用户音频
        
        Args:
            session_id: 会话 ID
            audio_data: 音频数据
            text: 参考文本（如果为空，使用之前设置的）
            audio_format: 音频格式
            
        Returns:
            EvalResult: 评测结果
        """
        session = self.get_session(session_id)
        if not session:
            print(f"⚠️ [AgentC] Session not found: {session_id}")
            return None
        
        # 确定参考文本
        reference_text = text or session.reference_text
        if not reference_text:
            print(f"⚠️ [AgentC] No reference text for session: {session_id}")
            return None
        
        print(f"🎯 [AgentC] Evaluating audio for: {reference_text[:30]}...")
        
        # 执行评测
        result = await agent_c.evaluate(
            audio_data=audio_data,
            text=reference_text,
            language=session.language,
            mode=session.state.mode,
            audio_format=audio_format,
            device_id=session_id
        )
        
        if result.success:
            # 更新会话状态
            session.state.eval_count += 1
            session.state.total_score += result.score
            session.state.avg_score = session.state.total_score / session.state.eval_count
            session.state.last_result = result
            
            # 更新弱项追踪
            weak_phonemes = agent_c.client.get_weak_phonemes(result, threshold=7.0)
            session.state.weak_phonemes = weak_phonemes[:5]  # 保留前 5 个弱项
            
            # 生成反馈
            session.last_eval_result = result
            session.last_feedback = agent_c.generate_feedback(result, session.language)
            session.last_hint = agent_c.generate_rtc_hint(result, session.language)
            
            # 重置等待状态
            session.waiting_for_reading = False
            
            print(f"✅ [AgentC] Evaluation complete:")
            print(f"   - Score: {result.score:.1f}")
            print(f"   - Fluency: {result.sentences[0].fluency:.1f}" if result.sentences else "")
            print(f"   - Weak phonemes: {len(weak_phonemes)}")
        else:
            print(f"❌ [AgentC] Evaluation failed: {result.error_message}")
        
        return result
    
    def get_feedback(self, session_id: str) -> str:
        """获取最近一次评测的反馈"""
        session = self.get_session(session_id)
        return session.last_feedback if session else ""
    
    def get_hint(self, session_id: str) -> str:
        """获取给 RTC LLM 的提示"""
        session = self.get_session(session_id)
        return session.last_hint if session else ""
    
    def get_current_reference_text(self, session_id: str) -> str:
        """
        获取当前练习的参考文本
        
        Args:
            session_id: 会话 ID
            
        Returns:
            str: 当前参考文本
        """
        session = self.get_session(session_id)
        if not session:
            return ""
        
        return session.reference_text
    
    def get_practice_sentence(
        self,
        session_id: str,
        topic: str = "daily"
    ) -> str:
        """
        获取练习句子并设置为参考文本
        
        Args:
            session_id: 会话 ID
            topic: 话题
            
        Returns:
            str: 练习句子
        """
        session = self.get_session(session_id)
        if not session:
            return ""
        
        sentence = agent_c.get_practice_sentence(session.language, topic)
        self.set_reference_text(session_id, sentence)
        
        return sentence
    
    def build_system_prompt(self, session_id: str) -> str:
        """
        构建口语陪练的 System Prompt
        
        Args:
            session_id: 会话 ID
            
        Returns:
            str: System Prompt
        """
        session = self.get_session(session_id)
        if not session:
            return ""
        
        # 从数据库读取章节信息
        chapter_info = self._get_chapter_info(session.user_id, session.course_id)
        
        return agent_c.build_system_prompt(session.state, chapter_info)
    
    def _get_chapter_info(self, user_id: str, course_id: int) -> dict:
        """
        从数据库读取用户当前学习的章节信息
        
        Args:
            user_id: 用户 ID
            course_id: 课程 ID
            
        Returns:
            dict: 章节信息，包含 chapter_name 和 words 列表
        """
        try:
            from app.database import SessionLocal
            from app.model.oral_course import UserProgress, Chapter, Word
            
            db = SessionLocal()
            try:
                # 查找用户进度
                progress = db.query(UserProgress).filter(
                    UserProgress.user_id == user_id,
                    UserProgress.course_id == course_id
                ).first()
                
                if not progress or not progress.current_chapter_id:
                    # 如果没有进度，返回第一章
                    first_chapter = db.query(Chapter).filter(
                        Chapter.course_id == course_id,
                        Chapter.is_active == True
                    ).order_by(Chapter.chapter_number).first()
                    
                    if not first_chapter:
                        return {}
                    
                    chapter_id = first_chapter.id
                else:
                    chapter_id = progress.current_chapter_id
                
                # 查询章节信息
                chapter = db.query(Chapter).filter(Chapter.id == chapter_id).first()
                if not chapter:
                    return {}
                
                # 查询章节的所有单词
                words = db.query(Word).filter(
                    Word.chapter_id == chapter_id
                ).order_by(Word.word_number).all()
                
                # 构建返回数据
                chapter_info = {
                    "chapter_id": chapter.id,
                    "chapter_name": chapter.name,
                    "chapter_number": chapter.chapter_number,
                    "words": []
                }
                
                for word in words:
                    chapter_info["words"].append({
                        "id": word.id,
                        "content": word.content,
                        "translation": word.translation,
                        "phonetic": word.phonetic,
                        "example_sentence": word.example_sentence,
                        "difficulty": word.difficulty
                    })
                
                return chapter_info
                
            finally:
                db.close()
                
        except Exception as e:
            print(f"⚠️ 读取章节信息失败: {str(e)}")
            import traceback
            traceback.print_exc()
            return {}
    
    def get_session_stats(self, session_id: str) -> Dict:
        """获取会话统计信息"""
        session = self.get_session(session_id)
        if not session:
            return {}
        
        return {
            "eval_count": session.state.eval_count,
            "avg_score": session.state.avg_score,
            "total_score": session.state.total_score,
            "weak_phonemes": session.state.weak_phonemes,
            "language": session.language.value
        }


# 全局实例
agent_c_scheduler = AgentCScheduler()
