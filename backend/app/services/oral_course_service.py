"""
口语陪练课程管理服务
"""
from sqlalchemy.orm import Session
from sqlalchemy import and_
from typing import List, Dict, Optional, Tuple
from datetime import datetime
import json

from app.model.oral_course import (
    Course, Chapter, Word, UserProgress, 
    PracticeRecord, WordMistake
)


class OralCourseService:
    """口语课程管理服务"""
    
    def __init__(self, db: Session):
        self.db = db
    
    def get_user_progress(self, user_id: str, course_id: int = 1) -> Optional[UserProgress]:
        """获取用户学习进度"""
        progress = self.db.query(UserProgress).filter(
            and_(
                UserProgress.user_id == user_id,
                UserProgress.course_id == course_id
            )
        ).first()
        
        if not progress:
            # 创建新的学习进度
            first_chapter = self.db.query(Chapter).filter(
                and_(
                    Chapter.course_id == course_id,
                    Chapter.is_active == True
                )
            ).order_by(Chapter.chapter_number).first()
            
            if first_chapter:
                progress = UserProgress(
                    user_id=user_id,
                    course_id=course_id,
                    current_chapter_id=first_chapter.id,
                    current_word_index=0
                )
                self.db.add(progress)
                self.db.commit()
                self.db.refresh(progress)
        
        return progress
    
    def get_current_learning_content(self, user_id: str, course_id: int = 1) -> Dict:
        """获取当前学习内容"""
        progress = self.get_user_progress(user_id, course_id)
        if not progress:
            return {"error": "无法获取学习进度"}
        
        # 获取当前章节
        chapter = self.db.query(Chapter).filter(Chapter.id == progress.current_chapter_id).first()
        if not chapter:
            return {"error": "章节不存在"}
        
        # 获取章节的所有单词
        words = self.db.query(Word).filter(
            Word.chapter_id == chapter.id
        ).order_by(Word.word_number).all()
        
        # 获取上次错误的单词
        recent_mistakes = self.get_recent_mistakes(user_id, limit=5)
        
        return {
            "chapter": {
                "id": chapter.id,
                "number": chapter.chapter_number,
                "name": chapter.name,
                "description": chapter.description
            },
            "current_word_index": progress.current_word_index,
            "words": [
                {
                    "id": w.id,
                    "content": w.content,
                    "phonetic": w.phonetic,
                    "translation": w.translation,
                    "example_sentence": w.example_sentence,
                    "difficulty": w.difficulty
                }
                for w in words
            ],
            "recent_mistakes": recent_mistakes,
            "progress": {
                "total_words_learned": progress.total_words_learned,
                "total_practice_time": progress.total_practice_time,
                "last_practice_at": progress.last_practice_at.isoformat() if progress.last_practice_at else None
            }
        }
    
    def get_recent_mistakes(self, user_id: str, limit: int = 5) -> List[Dict]:
        """获取最近的错误单词"""
        mistakes = self.db.query(WordMistake).filter(
            WordMistake.user_id == user_id
        ).order_by(
            WordMistake.last_mistake_at.desc()
        ).limit(limit).all()
        
        result = []
        for mistake in mistakes:
            word = self.db.query(Word).filter(Word.id == mistake.word_id).first()
            if word:
                result.append({
                    "word_id": word.id,
                    "content": word.content,
                    "translation": word.translation,
                    "mistake_count": mistake.mistake_count,
                    "last_mistake_at": mistake.last_mistake_at.isoformat()
                })
        
        return result
    
    def create_practice_record(self, user_id: str, task_id: str, course_id: int = 1) -> PracticeRecord:
        """创建练习记录"""
        progress = self.get_user_progress(user_id, course_id)
        
        record = PracticeRecord(
            user_id=user_id,
            task_id=task_id,
            course_id=course_id,
            chapter_id=progress.current_chapter_id if progress else None,
            start_time=datetime.utcnow(),
            words_practiced=[],
            words_correct=[],
            words_wrong=[],
            conversation_log=[]
        )
        self.db.add(record)
        self.db.commit()
        self.db.refresh(record)
        
        return record
    
    def update_practice_record(
        self, 
        task_id: str, 
        word_content: str, 
        is_correct: bool, 
        score: float,
        user_input: str = None
    ):
        """更新练习记录"""
        record = self.db.query(PracticeRecord).filter(
            PracticeRecord.task_id == task_id
        ).first()
        
        if not record:
            return
        
        # 更新单词列表
        words_practiced = record.words_practiced or []
        words_correct = record.words_correct or []
        words_wrong = record.words_wrong or []
        
        word_data = {
            "content": word_content,
            "score": score,
            "timestamp": datetime.utcnow().isoformat()
        }
        
        words_practiced.append(word_data)
        
        if is_correct:
            words_correct.append(word_data)
        else:
            words_wrong.append(word_data)
            # 记录错误
            self._record_word_mistake(record.user_id, word_content, user_input, score, record.id)
        
        # 更新统计
        record.words_practiced = words_practiced
        record.words_correct = words_correct
        record.words_wrong = words_wrong
        record.total_words = len(words_practiced)
        record.correct_count = len(words_correct)
        record.wrong_count = len(words_wrong)
        record.average_score = sum(w["score"] for w in words_practiced) / len(words_practiced) if words_practiced else 0
        
        self.db.commit()
    
    def _record_word_mistake(
        self, 
        user_id: str, 
        word_content: str, 
        user_input: str, 
        score: float,
        practice_record_id: int
    ):
        """记录单词错误"""
        # 查找单词
        word = self.db.query(Word).filter(Word.content == word_content).first()
        if not word:
            return
        
        # 查找或创建错误记录
        mistake = self.db.query(WordMistake).filter(
            and_(
                WordMistake.user_id == user_id,
                WordMistake.word_id == word.id
            )
        ).first()
        
        if mistake:
            # 更新现有记录
            mistake.mistake_count += 1
            mistake.last_mistake_at = datetime.utcnow()
            mistake.user_input = user_input
            mistake.score = score
        else:
            # 创建新记录
            mistake = WordMistake(
                user_id=user_id,
                word_id=word.id,
                practice_record_id=practice_record_id,
                user_input=user_input,
                expected_text=word_content,
                score=score,
                mistake_type="pronunciation" if score < 60 else "wrong",
                mistake_count=1
            )
            self.db.add(mistake)
        
        self.db.commit()
    
    def finish_practice_record(self, task_id: str, summary: str = None):
        """完成练习记录"""
        record = self.db.query(PracticeRecord).filter(
            PracticeRecord.task_id == task_id
        ).first()
        
        if not record:
            return
        
        record.end_time = datetime.utcnow()
        record.duration = int((record.end_time - record.start_time).total_seconds())
        record.summary = summary
        
        # 更新用户进度
        progress = self.get_user_progress(record.user_id, record.course_id)
        if progress:
            progress.total_words_learned += record.total_words
            progress.total_practice_time += record.duration
            progress.last_practice_at = datetime.utcnow()
            
            # 如果本章节单词都学完了，进入下一章
            chapter_words = self.db.query(Word).filter(
                Word.chapter_id == progress.current_chapter_id
            ).count()
            
            if progress.current_word_index >= chapter_words - 1:
                # 进入下一章
                next_chapter = self.db.query(Chapter).filter(
                    and_(
                        Chapter.course_id == progress.course_id,
                        Chapter.chapter_number > self.db.query(Chapter).filter(
                            Chapter.id == progress.current_chapter_id
                        ).first().chapter_number,
                        Chapter.is_active == True
                    )
                ).order_by(Chapter.chapter_number).first()
                
                if next_chapter:
                    progress.current_chapter_id = next_chapter.id
                    progress.current_word_index = 0
            else:
                progress.current_word_index += 1
        
        self.db.commit()
    
    def add_conversation_log(self, task_id: str, role: str, content: str):
        """添加对话记录"""
        record = self.db.query(PracticeRecord).filter(
            PracticeRecord.task_id == task_id
        ).first()
        
        if not record:
            return
        
        conversation_log = record.conversation_log or []
        conversation_log.append({
            "role": role,
            "content": content,
            "timestamp": datetime.utcnow().isoformat()
        })
        
        record.conversation_log = conversation_log
        self.db.commit()
    
    def get_practice_history(self, user_id: str, limit: int = 10) -> List[Dict]:
        """获取练习历史"""
        records = self.db.query(PracticeRecord).filter(
            PracticeRecord.user_id == user_id
        ).order_by(
            PracticeRecord.start_time.desc()
        ).limit(limit).all()
        
        result = []
        for record in records:
            chapter = self.db.query(Chapter).filter(Chapter.id == record.chapter_id).first()
            
            result.append({
                "id": record.id,
                "task_id": record.task_id,
                "chapter_name": chapter.name if chapter else "未知",
                "start_time": record.start_time.isoformat(),
                "duration": record.duration,
                "total_words": record.total_words,
                "correct_count": record.correct_count,
                "wrong_count": record.wrong_count,
                "average_score": record.average_score,
                "summary": record.summary
            })
        
        return result
    
    def get_practice_detail(self, task_id: str) -> Optional[Dict]:
        """获取练习详情"""
        record = self.db.query(PracticeRecord).filter(
            PracticeRecord.task_id == task_id
        ).first()
        
        if not record:
            return None
        
        chapter = self.db.query(Chapter).filter(Chapter.id == record.chapter_id).first()
        
        return {
            "task_id": record.task_id,
            "chapter": {
                "id": chapter.id,
                "name": chapter.name,
                "description": chapter.description
            } if chapter else None,
            "start_time": record.start_time.isoformat(),
            "end_time": record.end_time.isoformat() if record.end_time else None,
            "duration": record.duration,
            "words_practiced": record.words_practiced,
            "words_correct": record.words_correct,
            "words_wrong": record.words_wrong,
            "total_words": record.total_words,
            "correct_count": record.correct_count,
            "wrong_count": record.wrong_count,
            "average_score": record.average_score,
            "summary": record.summary,
            "conversation_log": record.conversation_log
        }
