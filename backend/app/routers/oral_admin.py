"""
口语陪练课程管理 - 管理后台 API
"""
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session
from sqlalchemy import func, desc
from typing import List, Dict
from datetime import datetime, timedelta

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


router = APIRouter(prefix="/api/oral/admin", tags=["oral_admin"])


@router.get("/", response_class=HTMLResponse)
async def admin_dashboard():
    """管理后台首页"""
    html_content = """
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>口语陪练课程管理后台</title>
    <style>
        * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }
        
        body {
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
            background: #f5f5f5;
            color: #333;
            line-height: 1.6;
        }
        
        .header {
            background: #fff;
            border-bottom: 1px solid #e0e0e0;
            padding: 20px 40px;
            box-shadow: 0 2px 4px rgba(0,0,0,0.05);
        }
        
        .header h1 {
            font-size: 24px;
            font-weight: 600;
            color: #1a1a1a;
        }
        
        .container {
            max-width: 1400px;
            margin: 0 auto;
            padding: 30px 40px;
        }
        
        .nav {
            display: flex;
            gap: 10px;
            margin-bottom: 30px;
            border-bottom: 1px solid #e0e0e0;
            padding-bottom: 10px;
        }
        
        .nav-btn {
            padding: 8px 16px;
            background: #fff;
            border: 1px solid #d0d0d0;
            border-radius: 4px;
            cursor: pointer;
            font-size: 14px;
            color: #555;
            transition: all 0.2s;
        }
        
        .nav-btn:hover {
            background: #f8f8f8;
            border-color: #999;
        }
        
        .nav-btn.active {
            background: #2c3e50;
            color: #fff;
            border-color: #2c3e50;
        }
        
        .section {
            display: none;
            background: #fff;
            border-radius: 6px;
            padding: 25px;
            box-shadow: 0 1px 3px rgba(0,0,0,0.08);
        }
        
        .section.active {
            display: block;
        }
        
        .section-title {
            font-size: 18px;
            font-weight: 600;
            margin-bottom: 20px;
            color: #2c3e50;
            border-left: 3px solid #3498db;
            padding-left: 12px;
        }
        
        .stats-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 20px;
            margin-bottom: 30px;
        }
        
        .stat-card {
            background: #fff;
            border: 1px solid #e0e0e0;
            border-radius: 6px;
            padding: 20px;
            text-align: center;
        }
        
        .stat-value {
            font-size: 32px;
            font-weight: 600;
            color: #2c3e50;
            margin-bottom: 8px;
        }
        
        .stat-label {
            font-size: 13px;
            color: #7f8c8d;
        }
        
        table {
            width: 100%;
            border-collapse: collapse;
            margin-top: 15px;
        }
        
        th {
            background: #f8f9fa;
            padding: 12px;
            text-align: left;
            font-weight: 600;
            font-size: 13px;
            color: #555;
            border-bottom: 2px solid #e0e0e0;
        }
        
        td {
            padding: 12px;
            border-bottom: 1px solid #f0f0f0;
            font-size: 14px;
        }
        
        tr:hover {
            background: #f8f9fa;
        }
        
        .badge {
            display: inline-block;
            padding: 3px 8px;
            border-radius: 3px;
            font-size: 12px;
            font-weight: 500;
        }
        
        .badge-success {
            background: #d4edda;
            color: #155724;
        }
        
        .badge-warning {
            background: #fff3cd;
            color: #856404;
        }
        
        .badge-info {
            background: #d1ecf1;
            color: #0c5460;
        }
        
        .loading {
            text-align: center;
            padding: 40px;
            color: #999;
        }
        
        .empty {
            text-align: center;
            padding: 40px;
            color: #999;
        }
        
        .btn {
            padding: 6px 12px;
            border: 1px solid #d0d0d0;
            border-radius: 4px;
            background: #fff;
            cursor: pointer;
            font-size: 13px;
            color: #555;
            text-decoration: none;
            display: inline-block;
        }
        
        .btn:hover {
            background: #f0f0f0;
        }
        
        .btn-primary {
            background: #3498db;
            color: #fff;
            border-color: #3498db;
        }
        
        .btn-primary:hover {
            background: #2980b9;
        }
    </style>
</head>
<body>
    <div class="header">
        <h1>口语陪练课程管理后台</h1>
    </div>
    
    <div class="container">
        <div class="nav">
            <button class="nav-btn active" onclick="showSection('overview')">总览</button>
            <button class="nav-btn" onclick="showSection('courses')">课程管理</button>
            <button class="nav-btn" onclick="showSection('users')">用户进度</button>
            <button class="nav-btn" onclick="showSection('records')">练习记录</button>
            <button class="nav-btn" onclick="showSection('mistakes')">错误统计</button>
        </div>
        
        <!-- 总览 -->
        <div id="overview" class="section active">
            <div class="section-title">数据总览</div>
            <div class="stats-grid" id="statsGrid">
                <div class="loading">加载中...</div>
            </div>
        </div>
        
        <!-- 课程管理 -->
        <div id="courses" class="section">
            <div class="section-title">课程列表</div>
            <div id="coursesList">
                <div class="loading">加载中...</div>
            </div>
        </div>
        
        <!-- 用户进度 -->
        <div id="users" class="section">
            <div class="section-title">用户学习进度</div>
            <div id="usersList">
                <div class="loading">加载中...</div>
            </div>
        </div>
        
        <!-- 练习记录 -->
        <div id="records" class="section">
            <div class="section-title">最近练习记录</div>
            <div id="recordsList">
                <div class="loading">加载中...</div>
            </div>
        </div>
        
        <!-- 错误统计 -->
        <div id="mistakes" class="section">
            <div class="section-title">高频错误单词</div>
            <div id="mistakesList">
                <div class="loading">加载中...</div>
            </div>
        </div>
    </div>
    
    <script>
        const API_BASE = '/api/oral/admin';
        
        function showSection(sectionId) {
            document.querySelectorAll('.section').forEach(s => s.classList.remove('active'));
            document.querySelectorAll('.nav-btn').forEach(b => b.classList.remove('active'));
            
            document.getElementById(sectionId).classList.add('active');
            event.target.classList.add('active');
            
            loadSectionData(sectionId);
        }
        
        async function loadSectionData(section) {
            switch(section) {
                case 'overview':
                    await loadOverview();
                    break;
                case 'courses':
                    await loadCourses();
                    break;
                case 'users':
                    await loadUsers();
                    break;
                case 'records':
                    await loadRecords();
                    break;
                case 'mistakes':
                    await loadMistakes();
                    break;
            }
        }
        
        async function loadOverview() {
            try {
                const response = await fetch(`${API_BASE}/stats`);
                const data = await response.json();
                
                document.getElementById('statsGrid').innerHTML = `
                    <div class="stat-card">
                        <div class="stat-value">${data.total_courses}</div>
                        <div class="stat-label">课程数</div>
                    </div>
                    <div class="stat-card">
                        <div class="stat-value">${data.total_chapters}</div>
                        <div class="stat-label">章节数</div>
                    </div>
                    <div class="stat-card">
                        <div class="stat-value">${data.total_words}</div>
                        <div class="stat-label">单词数</div>
                    </div>
                    <div class="stat-card">
                        <div class="stat-value">${data.total_users}</div>
                        <div class="stat-label">学习用户</div>
                    </div>
                    <div class="stat-card">
                        <div class="stat-value">${data.total_records}</div>
                        <div class="stat-label">练习记录</div>
                    </div>
                    <div class="stat-card">
                        <div class="stat-value">${data.total_practice_time}</div>
                        <div class="stat-label">总学习时长(分钟)</div>
                    </div>
                `;
            } catch (error) {
                document.getElementById('statsGrid').innerHTML = '<div class="empty">加载失败</div>';
            }
        }
        
        async function loadCourses() {
            try {
                const response = await fetch(`${API_BASE}/courses`);
                const data = await response.json();
                
                if (data.courses.length === 0) {
                    document.getElementById('coursesList').innerHTML = '<div class="empty">暂无课程</div>';
                    return;
                }
                
                let html = '<table><thead><tr><th>课程名称</th><th>难度</th><th>章节数</th><th>单词数</th><th>状态</th></tr></thead><tbody>';
                
                data.courses.forEach(course => {
                    html += `
                        <tr>
                            <td><strong>${course.name}</strong><br><small style="color:#999">${course.description}</small></td>
                            <td><span class="badge badge-info">${course.level}</span></td>
                            <td>${course.chapter_count}</td>
                            <td>${course.word_count}</td>
                            <td><span class="badge ${course.is_active ? 'badge-success' : 'badge-warning'}">${course.is_active ? '启用' : '禁用'}</span></td>
                        </tr>
                    `;
                });
                
                html += '</tbody></table>';
                document.getElementById('coursesList').innerHTML = html;
            } catch (error) {
                document.getElementById('coursesList').innerHTML = '<div class="empty">加载失败</div>';
            }
        }
        
        async function loadUsers() {
            try {
                const response = await fetch(`${API_BASE}/users`);
                const data = await response.json();
                
                if (data.users.length === 0) {
                    document.getElementById('usersList').innerHTML = '<div class="empty">暂无用户</div>';
                    return;
                }
                
                let html = '<table><thead><tr><th>用户ID</th><th>当前章节</th><th>学习进度</th><th>总学习单词</th><th>总时长(分钟)</th><th>最后学习</th></tr></thead><tbody>';
                
                data.users.forEach(user => {
                    html += `
                        <tr>
                            <td><code>${user.user_id}</code></td>
                            <td>${user.chapter_name}</td>
                            <td>${user.current_word_index + 1} / ${user.total_chapter_words}</td>
                            <td>${user.total_words_learned}</td>
                            <td>${Math.floor(user.total_practice_time / 60)}</td>
                            <td>${user.last_practice_at || '-'}</td>
                        </tr>
                    `;
                });
                
                html += '</tbody></table>';
                document.getElementById('usersList').innerHTML = html;
            } catch (error) {
                document.getElementById('usersList').innerHTML = '<div class="empty">加载失败</div>';
            }
        }
        
        async function loadRecords() {
            try {
                const response = await fetch(`${API_BASE}/records?limit=20`);
                const data = await response.json();
                
                if (data.records.length === 0) {
                    document.getElementById('recordsList').innerHTML = '<div class="empty">暂无记录</div>';
                    return;
                }
                
                let html = '<table><thead><tr><th>用户ID</th><th>章节</th><th>开始时间</th><th>时长</th><th>单词数</th><th>正确率</th><th>平均分</th><th>操作</th></tr></thead><tbody>';
                
                data.records.forEach(record => {
                    const accuracy = record.total_words > 0 ? (record.correct_count / record.total_words * 100).toFixed(1) : 0;
                    html += `
                        <tr>
                            <td><code>${record.user_id}</code></td>
                            <td>${record.chapter_name}</td>
                            <td>${new Date(record.start_time).toLocaleString('zh-CN')}</td>
                            <td>${Math.floor(record.duration / 60)}分${record.duration % 60}秒</td>
                            <td>${record.total_words}</td>
                            <td>${accuracy}%</td>
                            <td>${record.average_score.toFixed(1)}</td>
                            <td><a href="${API_BASE}/record/${record.task_id}" class="btn" target="_blank">详情</a></td>
                        </tr>
                    `;
                });
                
                html += '</tbody></table>';
                document.getElementById('recordsList').innerHTML = html;
            } catch (error) {
                document.getElementById('recordsList').innerHTML = '<div class="empty">加载失败</div>';
            }
        }
        
        async function loadMistakes() {
            try {
                const response = await fetch(`${API_BASE}/mistakes?limit=30`);
                const data = await response.json();
                
                if (data.mistakes.length === 0) {
                    document.getElementById('mistakesList').innerHTML = '<div class="empty">暂无错误记录</div>';
                    return;
                }
                
                let html = '<table><thead><tr><th>单词</th><th>翻译</th><th>音标</th><th>错误次数</th><th>错误用户数</th></tr></thead><tbody>';
                
                data.mistakes.forEach(mistake => {
                    html += `
                        <tr>
                            <td><strong>${mistake.content}</strong></td>
                            <td>${mistake.translation}</td>
                            <td><code>${mistake.phonetic}</code></td>
                            <td><span class="badge badge-warning">${mistake.mistake_count}</span></td>
                            <td>${mistake.user_count}</td>
                        </tr>
                    `;
                });
                
                html += '</tbody></table>';
                document.getElementById('mistakesList').innerHTML = html;
            } catch (error) {
                document.getElementById('mistakesList').innerHTML = '<div class="empty">加载失败</div>';
            }
        }
        
        // 初始加载
        loadOverview();
    </script>
</body>
</html>
    """
    return HTMLResponse(content=html_content)


@router.get("/stats")
async def get_stats(db: Session = Depends(get_sync_db)):
    """获取统计数据"""
    total_courses = db.query(Course).count()
    total_chapters = db.query(Chapter).count()
    total_words = db.query(Word).count()
    total_users = db.query(UserProgress).count()
    total_records = db.query(PracticeRecord).count()
    total_practice_time = db.query(func.sum(UserProgress.total_practice_time)).scalar() or 0
    
    return {
        "total_courses": total_courses,
        "total_chapters": total_chapters,
        "total_words": total_words,
        "total_users": total_users,
        "total_records": total_records,
        "total_practice_time": total_practice_time // 60  # 转换为分钟
    }


@router.get("/courses")
async def get_courses(db: Session = Depends(get_sync_db)):
    """获取课程列表"""
    courses = db.query(Course).all()
    
    result = []
    for course in courses:
        chapter_count = db.query(Chapter).filter(Chapter.course_id == course.id).count()
        word_count = db.query(Word).join(Chapter).filter(Chapter.course_id == course.id).count()
        
        result.append({
            "id": course.id,
            "name": course.name,
            "description": course.description,
            "level": course.level,
            "is_active": course.is_active,
            "chapter_count": chapter_count,
            "word_count": word_count
        })
    
    return {"courses": result}


@router.get("/users")
async def get_users(db: Session = Depends(get_sync_db)):
    """获取用户列表"""
    users = db.query(UserProgress).all()
    
    result = []
    for user in users:
        chapter = db.query(Chapter).filter(Chapter.id == user.current_chapter_id).first()
        total_chapter_words = db.query(Word).filter(Word.chapter_id == user.current_chapter_id).count()
        
        result.append({
            "user_id": user.user_id,
            "chapter_name": chapter.name if chapter else "未知",
            "current_word_index": user.current_word_index,
            "total_chapter_words": total_chapter_words,
            "total_words_learned": user.total_words_learned,
            "total_practice_time": user.total_practice_time,
            "last_practice_at": user.last_practice_at.strftime("%Y-%m-%d %H:%M") if user.last_practice_at else None
        })
    
    return {"users": result}


@router.get("/records")
async def get_records(limit: int = 20, db: Session = Depends(get_sync_db)):
    """获取练习记录"""
    records = db.query(PracticeRecord).order_by(desc(PracticeRecord.start_time)).limit(limit).all()
    
    result = []
    for record in records:
        chapter = db.query(Chapter).filter(Chapter.id == record.chapter_id).first()
        
        result.append({
            "task_id": record.task_id,
            "user_id": record.user_id,
            "chapter_name": chapter.name if chapter else "未知",
            "start_time": record.start_time.isoformat(),
            "duration": record.duration or 0,
            "total_words": record.total_words,
            "correct_count": record.correct_count,
            "wrong_count": record.wrong_count,
            "average_score": record.average_score
        })
    
    return {"records": result}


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
    
    return {"mistakes": result}


@router.get("/record/{task_id}", response_class=HTMLResponse)
async def get_record_detail(task_id: str, db: Session = Depends(get_sync_db)):
    """获取练习记录详情"""
    record = db.query(PracticeRecord).filter(PracticeRecord.task_id == task_id).first()
    
    if not record:
        return HTMLResponse(content="<h1>记录不存在</h1>", status_code=404)
    
    chapter = db.query(Chapter).filter(Chapter.id == record.chapter_id).first()
    
    html_content = f"""
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>练习记录详情</title>
    <style>
        body {{
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
            max-width: 900px;
            margin: 40px auto;
            padding: 20px;
            background: #f5f5f5;
        }}
        .card {{
            background: #fff;
            border-radius: 6px;
            padding: 25px;
            margin-bottom: 20px;
            box-shadow: 0 1px 3px rgba(0,0,0,0.08);
        }}
        h1 {{
            font-size: 24px;
            margin-bottom: 20px;
            color: #2c3e50;
        }}
        .info-grid {{
            display: grid;
            grid-template-columns: repeat(2, 1fr);
            gap: 15px;
            margin-bottom: 20px;
        }}
        .info-item {{
            padding: 10px;
            background: #f8f9fa;
            border-radius: 4px;
        }}
        .info-label {{
            font-size: 12px;
            color: #7f8c8d;
            margin-bottom: 5px;
        }}
        .info-value {{
            font-size: 16px;
            font-weight: 600;
            color: #2c3e50;
        }}
        .summary {{
            padding: 15px;
            background: #f8f9fa;
            border-left: 3px solid #3498db;
            margin: 20px 0;
            white-space: pre-wrap;
        }}
        .conversation {{
            margin-top: 20px;
        }}
        .message {{
            padding: 12px;
            margin: 8px 0;
            border-radius: 4px;
        }}
        .message-user {{
            background: #e3f2fd;
            margin-left: 20px;
        }}
        .message-assistant {{
            background: #f5f5f5;
            margin-right: 20px;
        }}
        .message-role {{
            font-size: 12px;
            color: #7f8c8d;
            margin-bottom: 5px;
        }}
    </style>
</head>
<body>
    <div class="card">
        <h1>练习记录详情</h1>
        
        <div class="info-grid">
            <div class="info-item">
                <div class="info-label">用户ID</div>
                <div class="info-value">{record.user_id}</div>
            </div>
            <div class="info-item">
                <div class="info-label">章节</div>
                <div class="info-value">{chapter.name if chapter else '未知'}</div>
            </div>
            <div class="info-item">
                <div class="info-label">开始时间</div>
                <div class="info-value">{record.start_time.strftime('%Y-%m-%d %H:%M:%S')}</div>
            </div>
            <div class="info-item">
                <div class="info-label">时长</div>
                <div class="info-value">{record.duration // 60}分{record.duration % 60}秒</div>
            </div>
            <div class="info-item">
                <div class="info-label">总单词数</div>
                <div class="info-value">{record.total_words}</div>
            </div>
            <div class="info-item">
                <div class="info-label">正确/错误</div>
                <div class="info-value">{record.correct_count} / {record.wrong_count}</div>
            </div>
            <div class="info-item">
                <div class="info-label">平均分</div>
                <div class="info-value">{record.average_score:.1f}</div>
            </div>
            <div class="info-item">
                <div class="info-label">正确率</div>
                <div class="info-value">{(record.correct_count / record.total_words * 100 if record.total_words > 0 else 0):.1f}%</div>
            </div>
        </div>
        
        {f'<div class="summary"><strong>学习摘要：</strong><br>{record.summary}</div>' if record.summary else ''}
        
        <div class="conversation">
            <h2 style="font-size: 18px; margin-bottom: 15px;">对话记录</h2>
            {''.join([f'<div class="message message-{msg["role"]}"><div class="message-role">{msg["role"]}</div>{msg["content"]}</div>' for msg in (record.conversation_log or [])]) if record.conversation_log else '<p style="color:#999">暂无对话记录</p>'}
        </div>
    </div>
    
    <div style="text-align: center; margin-top: 20px;">
        <a href="/api/oral/admin/" style="color: #3498db; text-decoration: none;">返回管理后台</a>
    </div>
</body>
</html>
    """
    
    return HTMLResponse(content=html_content)
