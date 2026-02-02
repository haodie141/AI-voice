"""
口语陪练课程管理 API
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List, Dict
from pydantic import BaseModel

from app.database import get_db
from app.services.oral_course_service import OralCourseService


router = APIRouter(prefix="/api/oral/course", tags=["oral_course"])


class PracticeStartRequest(BaseModel):
    user_id: str
    course_id: int = 1


class PracticeUpdateRequest(BaseModel):
    task_id: str
    word_content: str
    is_correct: bool
    score: float
    user_input: str = None


class PracticeFinishRequest(BaseModel):
    task_id: str
    summary: str = None


@router.get("/learning-content/{user_id}")
async def get_learning_content(
    user_id: str,
    course_id: int = 1,
    db: Session = Depends(get_db)
):
    """获取用户当前学习内容"""
    service = OralCourseService(db)
    content = service.get_current_learning_content(user_id, course_id)
    
    if "error" in content:
        raise HTTPException(status_code=404, detail=content["error"])
    
    return content


@router.get("/progress/{user_id}")
async def get_user_progress(
    user_id: str,
    course_id: int = 1,
    db: Session = Depends(get_db)
):
    """获取用户学习进度"""
    service = OralCourseService(db)
    progress = service.get_user_progress(user_id, course_id)
    
    if not progress:
        raise HTTPException(status_code=404, detail="学习进度不存在")
    
    return {
        "user_id": progress.user_id,
        "course_id": progress.course_id,
        "current_chapter_id": progress.current_chapter_id,
        "current_word_index": progress.current_word_index,
        "total_words_learned": progress.total_words_learned,
        "total_practice_time": progress.total_practice_time,
        "last_practice_at": progress.last_practice_at.isoformat() if progress.last_practice_at else None
    }


@router.get("/mistakes/{user_id}")
async def get_recent_mistakes(
    user_id: str,
    limit: int = 10,
    db: Session = Depends(get_db)
):
    """获取最近的错误单词"""
    service = OralCourseService(db)
    mistakes = service.get_recent_mistakes(user_id, limit)
    return {"mistakes": mistakes}


@router.get("/history/{user_id}")
async def get_practice_history(
    user_id: str,
    limit: int = 10,
    db: Session = Depends(get_db)
):
    """获取练习历史"""
    service = OralCourseService(db)
    history = service.get_practice_history(user_id, limit)
    return {"history": history}


@router.get("/detail/{task_id}")
async def get_practice_detail(
    task_id: str,
    db: Session = Depends(get_db)
):
    """获取练习详情"""
    service = OralCourseService(db)
    detail = service.get_practice_detail(task_id)
    
    if not detail:
        raise HTTPException(status_code=404, detail="练习记录不存在")
    
    return detail


@router.post("/practice/start")
async def start_practice(
    request: PracticeStartRequest,
    db: Session = Depends(get_db)
):
    """开始练习（由通话启动时调用）"""
    # 这个接口实际上在 volc_rtc_ai.py 中的 start_voice_chat 里调用
    # 这里只是提供一个独立的接口用于测试
    pass


@router.post("/practice/update")
async def update_practice(
    request: PracticeUpdateRequest,
    db: Session = Depends(get_db)
):
    """更新练习记录"""
    service = OralCourseService(db)
    service.update_practice_record(
        task_id=request.task_id,
        word_content=request.word_content,
        is_correct=request.is_correct,
        score=request.score,
        user_input=request.user_input
    )
    return {"status": "success"}


@router.post("/practice/finish")
async def finish_practice(
    request: PracticeFinishRequest,
    db: Session = Depends(get_db)
):
    """完成练习"""
    service = OralCourseService(db)
    service.finish_practice_record(request.task_id, request.summary)
    return {"status": "success"}
