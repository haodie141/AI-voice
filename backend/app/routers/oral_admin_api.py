"""
口语陪练课程管理 - 完整的 REST API
支持多用户的课程、章节、单词管理
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import func, desc
from typing import List, Optional
from pydantic import BaseModel
from datetime import datetime

from app.database import SessionLocal
from app.model.oral_course import (
    Course, Chapter, Word, UserProgress, 
    PracticeRecord, WordMistake
)


def get_sync_db():
    """获取同步数据库会话"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


router = APIRouter(prefix="/api/oral", tags=["oral_admin_api"])


# ============ Pydantic 模型 ============

class CourseCreate(BaseModel):
    name: str
    description: Optional[str] = None
    level: Optional[str] = "beginner"
    is_active: bool = True


class CourseUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    level: Optional[str] = None
    is_active: Optional[bool] = None


class ChapterCreate(BaseModel):
    course_id: int
    chapter_number: int
    name: str
    description: Optional[str] = None
    is_active: bool = True


class ChapterUpdate(BaseModel):
    course_id: Optional[int] = None
    chapter_number: Optional[int] = None
    name: Optional[str] = None
    description: Optional[str] = None
    is_active: Optional[bool] = None


class WordCreate(BaseModel):
    chapter_id: int
    word_number: int
    content: str
    phonetic: Optional[str] = None
    translation: Optional[str] = None
    example_sentence: Optional[str] = None
    difficulty: int = 1


class WordUpdate(BaseModel):
    chapter_id: Optional[int] = None
    word_number: Optional[int] = None
    content: Optional[str] = None
    phonetic: Optional[str] = None
    translation: Optional[str] = None
    example_sentence: Optional[str] = None
    difficulty: Optional[int] = None


# ============ 课程管理 API ============

@router.get("/courses")
async def get_courses(db: Session = Depends(get_sync_db)):
    """获取所有课程"""
    courses = db.query(Course).all()
    return [
        {
            "id": c.id,
            "name": c.name,
            "description": c.description,
            "level": c.level,
            "is_active": c.is_active,
            "created_at": c.created_at.isoformat() if c.created_at else None,
            "chapters": [
                {
                    "id": ch.id,
                    "name": ch.name,
                    "chapter_number": ch.chapter_number,
                    "words": [
                        {
                            "id": w.id,
                            "word": w.content,
                            "pronunciation": w.phonetic,
                            "translation": w.translation,
                            "example_sentence": w.example_sentence,
                            "word_order": w.word_number
                        } for w in ch.words
                    ]
                } for ch in c.chapters
            ]
        }
        for c in courses
    ]


@router.get("/courses/{course_id}")
async def get_course(course_id: int, db: Session = Depends(get_sync_db)):
    """获取单个课程详情"""
    course = db.query(Course).filter(Course.id == course_id).first()
    if not course:
        raise HTTPException(status_code=404, detail="课程不存在")
    
    return {
        "id": course.id,
        "name": course.name,
        "description": course.description,
        "level": course.level,
        "is_active": course.is_active,
        "created_at": course.created_at.isoformat() if course.created_at else None,
        "chapters": [
            {
                "id": ch.id,
                "name": ch.name,
                "chapter_number": ch.chapter_number,
                "is_active": ch.is_active
            } for ch in course.chapters
        ]
    }


async def _get_course_stats_impl(course_id: int, user_id: str, db: Session):
    """获取用户在特定课程中的学习统计数据（内部实现）"""
    from sqlalchemy import func
    import json
    
    # 获取课程信息
    course = db.query(Course).filter(Course.id == course_id).first()
    if not course:
        raise HTTPException(status_code=404, detail="课程不存在")
    
    # 统计总单词数
    total_words = db.query(func.count(Word.id)).join(Chapter).filter(
        Chapter.course_id == course_id
    ).scalar() or 0
    
    # 统计该用户的所有练习记录
    practice_records = db.query(PracticeRecord).filter(
        PracticeRecord.user_id == user_id,
        PracticeRecord.course_id == course_id
    ).all()
    
    # 从练习记录中提取该用户实际练习过的单词（去重）
    practiced_words_set = set()
    for record in practice_records:
        if record.words_practiced:
            # words_practiced 是 JSON 数组，格式：["Hello", "Hi", ...] 或 [{"content": "Hello"}, ...]
            try:
                words_list = record.words_practiced if isinstance(record.words_practiced, list) else json.loads(record.words_practiced)
                for word_item in words_list:
                    # 兼容两种格式：字符串数组 ["Hello", "Hi"] 或对象数组 [{"content": "Hello"}, ...]
                    if isinstance(word_item, str):
                        practiced_words_set.add(word_item)
                    elif isinstance(word_item, dict) and "content" in word_item:
                        practiced_words_set.add(word_item["content"])
            except:
                pass
    
    # 已学习的单词数 = 该用户练习过的单词数（去重）
    learned_words = len(practiced_words_set)
    
    # 计算学习进度
    progress_percentage = (learned_words / total_words * 100) if total_words > 0 else 0
    
    # 计算总正确数和平均分
    total_correct = sum(r.correct_count or 0 for r in practice_records)
    total_practiced = sum(r.total_words or 0 for r in practice_records)
    
    # 计算平均分（所有练习记录的平均分的平均值）
    valid_scores = [r.average_score for r in practice_records if r.average_score is not None and r.average_score > 0]
    average_score = sum(valid_scores) / len(valid_scores) if valid_scores else 0.0
    
    # 统计章节数
    total_chapters = db.query(func.count(Chapter.id)).filter(
        Chapter.course_id == course_id
    ).scalar() or 0
    
    # 统计每个章节的已学单词数
    chapters = db.query(Chapter).filter(Chapter.course_id == course_id).order_by(Chapter.chapter_number).all()
    chapter_stats = []
    for ch in chapters:
        ch_word_contents = {w.content for w in ch.words}
        ch_learned = len(ch_word_contents & practiced_words_set)
        chapter_stats.append({
            "chapter_id": ch.id,
            "chapter_number": ch.chapter_number,
            "learned_words": ch_learned,
            "total_words": len(ch_word_contents)
        })
    
    return {
        "course_id": course_id,
        "course_name": course.name,
        "user_id": user_id,
        "total_chapters": total_chapters,
        "total_words": total_words,
        "learned_words": learned_words,
        "progress_percentage": round(progress_percentage, 1),
        "total_correct": total_correct,
        "total_practiced": total_practiced,
        "average_score": round(average_score, 1),
        "chapter_stats": chapter_stats
    }


@router.get("/courses/{course_id}/stats/{user_id}")
async def get_course_stats(course_id: int, user_id: str, db: Session = Depends(get_sync_db)):
    """获取用户在特定课程中的学习统计数据"""
    return await _get_course_stats_impl(course_id, user_id, db)


@router.get("/admin/courses/{course_id}/stats/{user_id}")
async def get_course_stats_admin(course_id: int, user_id: str, db: Session = Depends(get_sync_db)):
    """获取用户在特定课程中的学习统计数据（兼容旧路径）"""
    return await _get_course_stats_impl(course_id, user_id, db)


@router.post("/courses")
async def create_course(course: CourseCreate, db: Session = Depends(get_sync_db)):
    """创建新课程"""
    new_course = Course(
        name=course.name,
        description=course.description,
        level=course.level,
        is_active=course.is_active
    )
    db.add(new_course)
    db.commit()
    db.refresh(new_course)
    
    return {
        "id": new_course.id,
        "name": new_course.name,
        "description": new_course.description,
        "level": new_course.level,
        "is_active": new_course.is_active
    }


@router.put("/courses/{course_id}")
async def update_course(
    course_id: int, 
    course: CourseUpdate, 
    db: Session = Depends(get_sync_db)
):
    """更新课程"""
    db_course = db.query(Course).filter(Course.id == course_id).first()
    if not db_course:
        raise HTTPException(status_code=404, detail="课程不存在")
    
    if course.name is not None:
        db_course.name = course.name
    if course.description is not None:
        db_course.description = course.description
    if course.level is not None:
        db_course.level = course.level
    if course.is_active is not None:
        db_course.is_active = course.is_active
    
    db.commit()
    db.refresh(db_course)
    
    return {
        "id": db_course.id,
        "name": db_course.name,
        "description": db_course.description,
        "level": db_course.level,
        "is_active": db_course.is_active
    }


@router.delete("/courses/{course_id}")
async def delete_course(course_id: int, db: Session = Depends(get_sync_db)):
    """删除课程（级联删除章节和单词）"""
    course = db.query(Course).filter(Course.id == course_id).first()
    if not course:
        raise HTTPException(status_code=404, detail="课程不存在")
    
    db.delete(course)
    db.commit()
    
    return {"message": "课程删除成功"}


# ============ 章节管理 API ============

@router.get("/courses/{course_id}/chapters")
async def get_chapters(course_id: int, db: Session = Depends(get_sync_db)):
    """获取课程的所有章节"""
    chapters = db.query(Chapter).filter(
        Chapter.course_id == course_id
    ).order_by(Chapter.chapter_number).all()
    
    return [
        {
            "id": ch.id,
            "course_id": ch.course_id,
            "chapter_number": ch.chapter_number,
            "name": ch.name,
            "description": ch.description,
            "is_active": ch.is_active,
            "created_at": ch.created_at.isoformat() if ch.created_at else None,
            "words": [
                {
                    "id": w.id,
                    "word_number": w.word_number,
                    "content": w.content,
                    "phonetic": w.phonetic or '',
                    "translation": w.translation or ''
                } for w in ch.words
            ]
        }
        for ch in chapters
    ]


@router.get("/chapters/{chapter_id}")
async def get_chapter(chapter_id: int, db: Session = Depends(get_sync_db)):
    """获取单个章节详情"""
    chapter = db.query(Chapter).filter(Chapter.id == chapter_id).first()
    if not chapter:
        raise HTTPException(status_code=404, detail="章节不存在")
    
    return {
        "id": chapter.id,
        "course_id": chapter.course_id,
        "chapter_number": chapter.chapter_number,
        "name": chapter.name,
        "description": chapter.description,
        "is_active": chapter.is_active,
        "created_at": chapter.created_at.isoformat() if chapter.created_at else None,
        "words": [
            {
                "id": w.id,
                "word_number": w.word_number,
                "content": w.content,
                "pronunciation": getattr(w, 'pronunciation', '') or '',
                "translation": getattr(w, 'translation', '') or ''
            } for w in chapter.words
        ]
    }


@router.post("/chapters")
async def create_chapter(chapter: ChapterCreate, db: Session = Depends(get_sync_db)):
    """创建新章节"""
    # 检查课程是否存在
    course = db.query(Course).filter(Course.id == chapter.course_id).first()
    if not course:
        raise HTTPException(status_code=404, detail="课程不存在")
    
    new_chapter = Chapter(
        course_id=chapter.course_id,
        chapter_number=chapter.chapter_number,
        name=chapter.name,
        description=chapter.description,
        is_active=chapter.is_active
    )
    db.add(new_chapter)
    db.commit()
    db.refresh(new_chapter)
    
    return {
        "id": new_chapter.id,
        "course_id": new_chapter.course_id,
        "chapter_number": new_chapter.chapter_number,
        "name": new_chapter.name,
        "description": new_chapter.description,
        "is_active": new_chapter.is_active
    }


@router.put("/chapters/{chapter_id}")
async def update_chapter(
    chapter_id: int, 
    chapter: ChapterUpdate, 
    db: Session = Depends(get_sync_db)
):
    """更新章节"""
    db_chapter = db.query(Chapter).filter(Chapter.id == chapter_id).first()
    if not db_chapter:
        raise HTTPException(status_code=404, detail="章节不存在")
    
    if chapter.course_id is not None:
        db_chapter.course_id = chapter.course_id
    if chapter.chapter_number is not None:
        db_chapter.chapter_number = chapter.chapter_number
    if chapter.name is not None:
        db_chapter.name = chapter.name
    if chapter.description is not None:
        db_chapter.description = chapter.description
    if chapter.is_active is not None:
        db_chapter.is_active = chapter.is_active
    
    db.commit()
    db.refresh(db_chapter)
    
    return {
        "id": db_chapter.id,
        "course_id": db_chapter.course_id,
        "chapter_number": db_chapter.chapter_number,
        "name": db_chapter.name,
        "description": db_chapter.description,
        "is_active": db_chapter.is_active
    }


@router.delete("/chapters/{chapter_id}")
async def delete_chapter(chapter_id: int, db: Session = Depends(get_sync_db)):
    """删除章节（级联删除单词）"""
    chapter = db.query(Chapter).filter(Chapter.id == chapter_id).first()
    if not chapter:
        raise HTTPException(status_code=404, detail="章节不存在")
    
    db.delete(chapter)
    db.commit()
    
    return {"message": "章节删除成功"}


# ============ 单词管理 API ============

@router.get("/chapters/{chapter_id}/words")
async def get_words(chapter_id: int, db: Session = Depends(get_sync_db)):
    """获取章节的所有单词"""
    words = db.query(Word).filter(
        Word.chapter_id == chapter_id
    ).order_by(Word.word_number).all()
    
    return [
        {
            "id": w.id,
            "chapter_id": w.chapter_id,
            "word_number": w.word_number,
            "content": w.content,
            "phonetic": w.phonetic,
            "translation": w.translation,
            "example_sentence": w.example_sentence,
            "difficulty": w.difficulty,
            "created_at": w.created_at.isoformat() if w.created_at else None
        }
        for w in words
    ]


@router.get("/words/{word_id}")
async def get_word(word_id: int, db: Session = Depends(get_sync_db)):
    """获取单个单词详情"""
    word = db.query(Word).filter(Word.id == word_id).first()
    if not word:
        raise HTTPException(status_code=404, detail="单词不存在")
    
    return {
        "id": word.id,
        "chapter_id": word.chapter_id,
        "word_number": word.word_number,
        "content": word.content,
        "phonetic": word.phonetic,
        "translation": word.translation,
        "example_sentence": word.example_sentence,
        "difficulty": word.difficulty,
        "last_practice_score": word.last_practice_score,
        "last_practice_time": word.last_practice_time.isoformat() if word.last_practice_time else None
    }


@router.post("/words")
async def create_word(word: WordCreate, db: Session = Depends(get_sync_db)):
    """创建新单词"""
    # 检查章节是否存在
    chapter = db.query(Chapter).filter(Chapter.id == word.chapter_id).first()
    if not chapter:
        raise HTTPException(status_code=404, detail="章节不存在")
    
    new_word = Word(
        chapter_id=word.chapter_id,
        word_number=word.word_number,
        content=word.content,
        phonetic=word.phonetic,
        translation=word.translation,
        example_sentence=word.example_sentence,
        difficulty=word.difficulty
    )
    db.add(new_word)
    db.commit()
    db.refresh(new_word)
    
    return {
        "id": new_word.id,
        "chapter_id": new_word.chapter_id,
        "word_number": new_word.word_number,
        "content": new_word.content,
        "phonetic": new_word.phonetic,
        "translation": new_word.translation,
        "example_sentence": new_word.example_sentence,
        "difficulty": new_word.difficulty
    }


@router.put("/words/{word_id}")
async def update_word(
    word_id: int, 
    word: WordUpdate, 
    db: Session = Depends(get_sync_db)
):
    """更新单词"""
    db_word = db.query(Word).filter(Word.id == word_id).first()
    if not db_word:
        raise HTTPException(status_code=404, detail="单词不存在")
    
    if word.chapter_id is not None:
        db_word.chapter_id = word.chapter_id
    if word.word_number is not None:
        db_word.word_number = word.word_number
    if word.content is not None:
        db_word.content = word.content
    if word.phonetic is not None:
        db_word.phonetic = word.phonetic
    if word.translation is not None:
        db_word.translation = word.translation
    if word.example_sentence is not None:
        db_word.example_sentence = word.example_sentence
    if word.difficulty is not None:
        db_word.difficulty = word.difficulty
    
    db.commit()
    db.refresh(db_word)
    
    return {
        "id": db_word.id,
        "chapter_id": db_word.chapter_id,
        "word_number": db_word.word_number,
        "content": db_word.content,
        "phonetic": db_word.phonetic,
        "translation": db_word.translation,
        "example_sentence": db_word.example_sentence,
        "difficulty": db_word.difficulty
    }


@router.delete("/words/{word_id}")
async def delete_word(word_id: int, db: Session = Depends(get_sync_db)):
    """删除单词"""
    word = db.query(Word).filter(Word.id == word_id).first()
    if not word:
        raise HTTPException(status_code=404, detail="单词不存在")
    
    db.delete(word)
    db.commit()
    
    return {"message": "单词删除成功"}


# ============ 统计数据 API ============

@router.get("/stats")
async def get_stats(db: Session = Depends(get_sync_db)):
    """获取统计数据"""
    total_courses = db.query(Course).count()
    total_chapters = db.query(Chapter).count()
    total_words = db.query(Word).count()
    
    # 统计不同用户数（去重）
    total_users = db.query(func.count(func.distinct(UserProgress.user_id))).scalar() or 0
    
    # 最近的练习记录
    recent_practices = db.query(PracticeRecord).order_by(
        desc(PracticeRecord.created_at)
    ).limit(10).all()
    
    practices_data = []
    for p in recent_practices:
        chapter = db.query(Chapter).filter(Chapter.id == p.chapter_id).first()
        course = db.query(Course).filter(Course.id == p.course_id).first()
        
        practices_data.append({
            "task_id": p.task_id,
            "user_id": p.user_id,
            "course_name": course.name if course else None,
            "chapter_name": chapter.name if chapter else None,
            "total_words": p.total_words,
            "correct_count": p.correct_count,
            "average_score": p.average_score,
            "duration": p.duration,
            "created_at": p.created_at.isoformat() if p.created_at else None
        })
    
    return {
        "total_courses": total_courses,
        "total_chapters": total_chapters,
        "total_words": total_words,
        "total_users": total_users,
        "recent_practices": practices_data
    }


# ============ 用户进度 API ============

@router.get("/users")
async def get_users(db: Session = Depends(get_sync_db)):
    """获取所有用户的学习进度"""
    users = db.query(UserProgress).all()
    
    result = []
    for user in users:
        chapter = db.query(Chapter).filter(Chapter.id == user.current_chapter_id).first()
        total_chapter_words = db.query(Word).filter(Word.chapter_id == user.current_chapter_id).count() if user.current_chapter_id else 0
        
        result.append({
            "user_id": user.user_id,
            "course_id": user.course_id,
            "chapter_name": chapter.name if chapter else "未知",
            "current_word_index": user.current_word_index,
            "total_chapter_words": total_chapter_words,
            "total_words_learned": user.total_words_learned,
            "total_practice_time": user.total_practice_time,
            "last_practice_at": user.last_practice_at.strftime("%Y-%m-%d %H:%M") if user.last_practice_at else None
        })
    
    return result


# ============ 练习记录 API ============

@router.get("/records")
async def get_records(limit: int = 20, db: Session = Depends(get_sync_db)):
    """获取练习记录"""
    records = db.query(PracticeRecord).order_by(desc(PracticeRecord.start_time)).limit(limit).all()
    
    result = []
    for record in records:
        chapter = db.query(Chapter).filter(Chapter.id == record.chapter_id).first()
        course = db.query(Course).filter(Course.id == record.course_id).first()
        
        result.append({
            "task_id": record.task_id,
            "user_id": record.user_id,
            "course_name": course.name if course else "未知",
            "chapter_name": chapter.name if chapter else "未知",
            "start_time": record.start_time.isoformat(),
            "duration": record.duration or 0,
            "total_words": record.total_words,
            "correct_count": record.correct_count,
            "wrong_count": record.wrong_count,
            "average_score": record.average_score,
            "summary": record.summary,
            "words_practiced": record.words_practiced,
            "words_correct": record.words_correct,
            "words_wrong": record.words_wrong
        })
    
    return result


@router.get("/records/{task_id}")
async def get_record_detail(task_id: str, db: Session = Depends(get_sync_db)):
    """获取练习记录详情"""
    record = db.query(PracticeRecord).filter(PracticeRecord.task_id == task_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="练习记录不存在")
    
    chapter = db.query(Chapter).filter(Chapter.id == record.chapter_id).first()
    course = db.query(Course).filter(Course.id == record.course_id).first()
    
    return {
        "task_id": record.task_id,
        "user_id": record.user_id,
        "course_name": course.name if course else "未知",
        "chapter_name": chapter.name if chapter else "未知",
        "start_time": record.start_time.isoformat(),
        "end_time": record.end_time.isoformat() if record.end_time else None,
        "duration": record.duration or 0,
        "total_words": record.total_words,
        "correct_count": record.correct_count,
        "wrong_count": record.wrong_count,
        "average_score": record.average_score,
        "summary": record.summary,
        "words_practiced": record.words_practiced,
        "words_correct": record.words_correct,
        "words_wrong": record.words_wrong,
        "conversation_log": record.conversation_log
    }


# ============ 错误统计 API ============

@router.get("/mistakes")
async def get_mistakes(limit: int = 30, db: Session = Depends(get_sync_db)):
    """获取高频错误单词"""
    # 统计每个单词的错误次数和用户数
    mistakes = db.query(
        Word.id,
        Word.content,
        Word.translation,
        Word.phonetic,
        func.sum(WordMistake.mistake_count).label('mistake_count'),
        func.count(func.distinct(WordMistake.user_id)).label('user_count')
    ).join(
        WordMistake, Word.id == WordMistake.word_id
    ).group_by(
        Word.id
    ).order_by(
        desc('mistake_count')
    ).limit(limit).all()
    
    result = []
    for mistake in mistakes:
        result.append({
            "word_id": mistake.id,
            "content": mistake.content,
            "translation": mistake.translation,
            "phonetic": mistake.phonetic,
            "mistake_count": mistake.mistake_count,
            "user_count": mistake.user_count
        })
    
    return result


# ============ 用户端 API（替代记忆库功能）============

@router.get("/user/practice-records")
async def get_user_practice_records(
    user_id: str = Query(..., description="用户ID"),
    limit: int = Query(20, ge=1, le=100, description="返回记录数量"),
    db: Session = Depends(get_sync_db)
):
    """
    获取用户的口语陪练记录列表（用于替代记忆库功能）
    返回格式兼容原记忆库 API
    """
    records = db.query(PracticeRecord).filter(
        PracticeRecord.user_id == user_id
    ).order_by(
        desc(PracticeRecord.created_at)
    ).limit(limit).all()
    
    result = []
    for record in records:
        chapter = db.query(Chapter).filter(Chapter.id == record.chapter_id).first()
        course = db.query(Course).filter(Course.id == record.course_id).first()
        
        # 构建标题和内容
        title = f"{course.name if course else '未知课程'} - {chapter.name if chapter else '未知章节'}"
        
        # 构建内容摘要
        content_parts = []
        if record.summary:
            content_parts.append(record.summary)
        
        if record.total_words > 0:
            accuracy = (record.correct_count / record.total_words * 100) if record.total_words > 0 else 0
            content_parts.append(f"练习了 {record.total_words} 个单词，正确率 {accuracy:.0f}%")
        
        if record.average_score > 0:
            content_parts.append(f"平均分 {record.average_score:.1f} 分")
        
        content = " | ".join(content_parts) if content_parts else "暂无详情"
        
        result.append({
            "id": record.task_id,
            "title": title,
            "content": content,
            "created_at": record.created_at.isoformat() if record.created_at else None,
            "updated_at": record.created_at.isoformat() if record.created_at else None,
            "metadata": {
                "task_id": record.task_id,
                "course_name": course.name if course else None,
                "chapter_name": chapter.name if chapter else None,
                "total_words": record.total_words,
                "correct_count": record.correct_count,
                "wrong_count": record.wrong_count,
                "average_score": record.average_score,
                "duration": record.duration
            }
        })
    
    return {
        "items": result,
        "total": len(result)
    }
