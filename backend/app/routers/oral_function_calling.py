"""口语陪练 Function Calling 工具"""

from typing import List, Dict, Any
from app.database import SessionLocal
from app.model.oral_course import Chapter, Word, UserProgress
from sqlalchemy import func
from datetime import datetime


async def get_next_chapter(user_id: str, current_chapter_id: int) -> Dict[str, Any]:
    """获取下一章内容
    
    Args:
        user_id: 用户ID
        current_chapter_id: 当前章节ID
        
    Returns:
        包含下一章信息和单词列表的字典
    """
    db = SessionLocal()
    try:
        # 查找当前章节
        current_chapter = db.query(Chapter).filter(Chapter.id == current_chapter_id).first()
        if not current_chapter:
            return {"error": "当前章节不存在"}
        
        # 查找下一章
        next_chapter = db.query(Chapter).filter(
            Chapter.course_id == current_chapter.course_id,
            Chapter.chapter_number > current_chapter.chapter_number
        ).order_by(Chapter.chapter_number).first()
        
        if not next_chapter:
            return {"message": "已经是最后一章了，你已经完成了所有学习内容！", "has_next": False}
        
        # 获取下一章的单词
        words = db.query(Word).filter(
            Word.chapter_id == next_chapter.id
        ).order_by(Word.word_number).all()
        
        words_list = [
            {
                "content": w.content,
                "phonetic": w.phonetic or "",
                "translation": w.translation,
                "example": w.example_sentence or ""
            }
            for w in words
        ]
        
        # 更新用户进度
        progress = db.query(UserProgress).filter(
            UserProgress.user_id == user_id,
            UserProgress.course_id == current_chapter.course_id
        ).first()
        
        if progress:
            progress.current_chapter_id = next_chapter.id
        else:
            progress = UserProgress(
                user_id=user_id,
                course_id=current_chapter.course_id,
                current_chapter_id=next_chapter.id
            )
            db.add(progress)
        
        db.commit()
        
        # 构建单词列表文本
        words_content = "\n".join([
            f"{i+1}. {w['content']} ({w['phonetic']}) - {w['translation']}\n   例句: {w['example']}"
            for i, w in enumerate(words_list)
        ])
        
        return {
            "has_next": True,
            "chapter": {
                "id": next_chapter.id,
                "title": next_chapter.name,
                "description": next_chapter.description
            },
            "words": words_list,
            "words_content": words_content,
            "message": f"太好了！现在开始学习第{next_chapter.chapter_number}章：{next_chapter.name}"
        }
        
    finally:
        db.close()


async def get_new_words(user_id: str, course_id: int = 1, chapter_number: int = None, task_id: str = None) -> Dict[str, Any]:
    """初始化新单词教学列表
    
    Args:
        user_id: 用户ID
        course_id: 课程ID（默认为1）
        chapter_number: 指定章节号（可选，如果不指定则自动查找有未学习单词的章节）
        task_id: 会话任务ID（用于存储状态）
        
    Returns:
        包含第一个单词的字典
    """
    db = SessionLocal()
    try:
        # 1. 确定要学习的章节
        target_chapter = None
        
        if chapter_number is not None:
            # 用户指定了章节号（如"我要学习第三章"）
            target_chapter = db.query(Chapter).filter(
                Chapter.course_id == course_id,
                Chapter.chapter_number == chapter_number
            ).first()
            
            if not target_chapter:
                return {"error": f"第{chapter_number}章不存在"}
        else:
            # 自动查找有未学习单词的章节
            # 先查找用户进度
            progress = db.query(UserProgress).filter(
                UserProgress.user_id == user_id,
                UserProgress.course_id == course_id
            ).first()
            
            if not progress:
                # 没有进度记录，从第一章开始
                target_chapter = db.query(Chapter).filter(
                    Chapter.course_id == course_id
                ).order_by(Chapter.chapter_number).first()
            else:
                # 有进度记录，查找第一个有未学习单词的章节
                all_chapters = db.query(Chapter).filter(
                    Chapter.course_id == course_id
                ).order_by(Chapter.chapter_number).all()
                
                for ch in all_chapters:
                    # 检查这个章节是否有未学习的单词
                    unlearned_count = db.query(Word).filter(
                        Word.chapter_id == ch.id,
                        Word.last_practice_time == None
                    ).count()
                    
                    if unlearned_count > 0:
                        target_chapter = ch
                        break
                
                # 如果所有章节都学完了
                if not target_chapter:
                    return {"finished": True, "message": "恭喜你！所有单词都学完了！"}
        
        if not target_chapter:
            return {"error": "课程不存在"}
        
        # 2. 获取该章节的所有单词
        words = db.query(Word).filter(
            Word.chapter_id == target_chapter.id
        ).order_by(Word.word_number).all()
        
        print(f"🔍 [Debug get_new_words] chapter_number={chapter_number}")
        print(f"🔍 [Debug get_new_words] target_chapter={target_chapter.chapter_number} (ID={target_chapter.id})")
        print(f"🔍 [Debug get_new_words] total words in chapter={len(words)}")
        
        if not words:
            return {"error": f"第{target_chapter.chapter_number}章没有单词"}
        
        # 获取该用户的所有练习记录，提取已学习的单词
        from app.model.oral_course import PracticeRecord
        import json
        
        practice_records = db.query(PracticeRecord).filter(
            PracticeRecord.user_id == user_id,
            PracticeRecord.course_id == course_id
        ).all()
        
        # 提取该用户已经练习过的单词（去重）
        practiced_words_set = set()
        for record in practice_records:
            if record.words_practiced:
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
        
        # 筛选未学习的单词（不在 practiced_words_set 中）
        new_words = [w for w in words if w.content not in practiced_words_set]
        print(f"🔍 [Debug get_new_words] user practiced words: {practiced_words_set}")
        print(f"🔍 [Debug get_new_words] unlearned words count={len(new_words)}")
        
        # 打印前5个单词的状态
        for i, w in enumerate(words[:5]):
            status = "已学习" if w.content in practiced_words_set else "未学习"
            print(f"  - Word {i+1}: {w.content}, status={status}")
        
        if not new_words:
            # 当前章节学完了，自动往后查找下一个有未学习单词的章节
            print(f"🔍 [get_new_words] 第{target_chapter.chapter_number}章已学完，自动查找下一章...")
            next_chapters = db.query(Chapter).filter(
                Chapter.course_id == course_id,
                Chapter.chapter_number > target_chapter.chapter_number
            ).order_by(Chapter.chapter_number).all()
            
            found_next = False
            for next_ch in next_chapters:
                next_words = db.query(Word).filter(
                    Word.chapter_id == next_ch.id
                ).order_by(Word.word_number).all()
                
                next_new_words = [w for w in next_words if w.content not in practiced_words_set]
                if next_new_words:
                    target_chapter = next_ch
                    words = next_words
                    new_words = next_new_words
                    found_next = True
                    print(f"🔍 [get_new_words] 找到未学完章节：第{next_ch.chapter_number}章，剩余{len(next_new_words)}个单词")
                    break
            
            if not found_next:
                return {
                    "finished": True, 
                    "message": "恭喜你！所有章节的单词都学完了！",
                    "chapter_finished": True,
                    "chapter_number": target_chapter.chapter_number
                }
        
        chapter = target_chapter
        
        # 构建单词列表（存入会话状态）
        words_list = [
            {
                "content": w.content,
                "phonetic": w.phonetic or "",
                "translation": w.translation,
                "example": w.example_sentence or ""
            }
            for w in new_words
        ]
        
        # 存入会话状态（如果提供了 task_id）
        if task_id:
            from app.routers.volc_rtc_ai import _active_sessions
            session = _active_sessions.get(task_id)
            if session:
                session.teaching_words = words_list
                session.current_word_index = 0
                session.teaching_mode = "new_words"
                session.evaluating_word = words_list[0].get('content', '') if words_list else ""
                
                # 更新 PracticeRecord.chapter_id 为当前教学的章节
                try:
                    from app.model.oral_course import PracticeRecord
                    record = db.query(PracticeRecord).filter(
                        PracticeRecord.task_id == task_id
                    ).first()
                    
                    if record:
                        record.chapter_id = target_chapter.id
                        db.commit()
                        print(f"✅ [get_new_words] 已更新 PracticeRecord.chapter_id 为 {target_chapter.id} (第{target_chapter.chapter_number}章)")
                except Exception as e:
                    print(f"⚠️ [get_new_words] 更新 PracticeRecord.chapter_id 失败: {e}")
        
        # 返回第一个单词
        first_word = words_list[0]
        translation = first_word.get('translation', '')
        return {
            "finished": False,
            "word": first_word,
            "progress": f"1/{len(words_list)}",
            "total_count": len(words_list),
            "chapter_info": f"第{chapter.chapter_number}章：{chapter.name}",
            "message": f"好的！我们来学习第{chapter.chapter_number}章：{chapter.name}，一共有{len(words_list)}个新单词。第1个单词是 {first_word['content']}，意思是{translation}。请用生活化的方式引入这个单词并教小朋友跟读，说完后等用户跟读，不要调用next_word。"
        }
        
    finally:
        db.close()


async def get_review_words(user_id: str, days: int = 2, chapter_number: int = None, task_id: str = None) -> Dict[str, Any]:
    """初始化复习单词列表
    
    Args:
        user_id: 用户ID
        days: 查询最近几天（默认2天）
        chapter_number: 指定章节号（可选，如果指定则复习该章节刚学过的单词）
        task_id: 会话任务ID（用于存储状态）
        
    Returns:
        包含第一个单词的字典
    """
    db = SessionLocal()
    try:
        from datetime import timedelta
        from app.model.oral_course import PracticeRecord
        
        # 如果指定了章节号，复习该章节刚学过的单词
        if chapter_number is not None:
            # 获取该章节的所有单词（已学习的）
            from app.model.oral_course import Chapter
            chapter = db.query(Chapter).filter(
                Chapter.chapter_number == chapter_number
            ).first()
            
            if not chapter:
                return {"error": f"第{chapter_number}章不存在"}
            
            # 获取该章节已学习的单词（有 last_practice_time）
            learned_words = db.query(Word).filter(
                Word.chapter_id == chapter.id,
                Word.last_practice_time != None
            ).order_by(Word.word_number).all()
            
            if not learned_words:
                return {"finished": True, "message": f"第{chapter_number}章还没有学习过的单词"}
            
            words_list = [
                {
                    "content": w.content,
                    "phonetic": w.phonetic or "",
                    "translation": w.translation,
                    "example": w.example_sentence or "",
                    "last_score": w.last_practice_score or 0
                }
                for w in learned_words
            ]
            
            # 存入会话状态
            if task_id:
                from app.routers.volc_rtc_ai import _active_sessions
                session = _active_sessions.get(task_id)
                if session:
                    session.teaching_words = words_list
                    session.current_word_index = 0
                    session.teaching_mode = "review_words"
                    session.evaluating_word = words_list[0].get('content', '') if words_list else ""
            
            first_word = words_list[0]
            translation = first_word.get('translation', '')
            
            return {
                "finished": False,
                "word": first_word,
                "progress": f"1/{len(words_list)}",
                "total_count": len(words_list),
                "chapter_info": f"第{chapter_number}章复习",
                "message": f"好的！我们来复习第{chapter_number}章，一共有{len(words_list)}个单词。第1个是 {first_word['content']}，意思是{translation}。请用生活化有趣的方式引入这个单词并教小朋友跟读，说完后等用户跟读，不要调用next_word。"
            }
        
        # 查询最近N天的练习记录
        cutoff_time = datetime.utcnow() - timedelta(days=days)
        recent_records = db.query(PracticeRecord).filter(
            PracticeRecord.user_id == user_id,
            PracticeRecord.start_time >= cutoff_time
        ).order_by(PracticeRecord.start_time.desc()).all()
        
        if not recent_records:
            return {"finished": True, "message": f"最近{days}天没有练习记录，建议学习新内容。"}
        
        # 收集所有练习过的单词
        practiced_words = set()
        wrong_words = set()
        
        for record in recent_records:
            if record.words_practiced:
                # words_practiced 可能是字符串列表或字典列表
                if isinstance(record.words_practiced, list):
                    for item in record.words_practiced:
                        if isinstance(item, str):
                            practiced_words.add(item)
                        elif isinstance(item, dict) and 'word' in item:
                            practiced_words.add(item['word'])
            
            if record.words_wrong:
                # words_wrong 可能是字符串列表或字典列表
                if isinstance(record.words_wrong, list):
                    for item in record.words_wrong:
                        if isinstance(item, str):
                            wrong_words.add(item)
                        elif isinstance(item, dict) and 'word' in item:
                            wrong_words.add(item['word'])
        
        if not practiced_words:
            return {"finished": True, "message": f"最近{days}天没有练习记录，建议学习新内容。"}
        
        # 优先复习错误的单词
        review_word_names = list(wrong_words) if wrong_words else list(practiced_words)
        
        # 从数据库中查询这些单词的详细信息
        review_words = db.query(Word).filter(
            Word.content.in_(review_word_names)
        ).all()
        
        if not review_words:
            return {"finished": True, "message": "没有找到需要复习的单词"}
        
        words_list = [
            {
                "content": w.content,
                "phonetic": w.phonetic or "",
                "translation": w.translation,
                "example": w.example_sentence or "",
                "last_score": w.last_practice_score or 0
            }
            for w in review_words
        ]
        
        # 按分数排序，分数低的优先复习
        words_list.sort(key=lambda x: x["last_score"])
        
        # 存入会话状态（如果提供了 task_id）
        if task_id:
            from app.routers.volc_rtc_ai import _active_sessions
            session = _active_sessions.get(task_id)
            if session:
                session.teaching_words = words_list
                session.current_word_index = 0
                session.teaching_mode = "review_words"
                session.evaluating_word = words_list[0].get('content', '') if words_list else ""
        
        # 返回第一个单词
        first_word = words_list[0]
        translation = first_word.get('translation', '')
        return {
            "finished": False,
            "word": first_word,
            "progress": f"1/{len(words_list)}",
            "total_count": len(words_list),
            "message": f"好的！我们来复习一下最近学过的{len(words_list)}个单词。第1个是 {first_word['content']}，意思是{translation}。请用生活化有趣的方式引入这个单词并教小朋友跟读，说完后等用户跟读，不要调用next_word。"
        }
        
    finally:
        db.close()


async def next_word(user_id: str, task_id: str = None) -> Dict[str, Any]:
    """推进到下一个单词并返回信息（唯一的进度控制入口）
    
    Args:
        user_id: 用户ID
        task_id: 会话任务ID
        
    Returns:
        下一个单词的字典，或完成标记
    """
    if not task_id:
        return {"error": "缺少 task_id"}
    
    from app.routers.volc_rtc_ai import _active_sessions
    session = _active_sessions.get(task_id)
    
    if not session:
        return {"error": "会话不存在"}
    
    if not session.teaching_words:
        return {"finished": True, "message": "没有正在进行的教学"}
    
    next_index = session.current_word_index + 1
    
    # 检查是否已经教完当前章节的所有单词
    if next_index >= len(session.teaching_words):
        session.current_word_index = len(session.teaching_words)  # 标记全部完成
        print(f" [next_word] 本章全部学完！index={session.current_word_index}/{len(session.teaching_words)}")
        return {
            "finished": True,
            "chapter_finished": True,
            "message": "哇，太厉害了！本章的单词全部学完啦，你是英语小达人！请用开心的语气夸奖小朋友，然后问他想继续学下一章还是复习刚才学的内容。"
        }
    
    # 记录用户实际跟读过的当前单词
    # 判断标准：用户最近发言中包含英文内容（排除纯中文指令如"开始""下一个"等）
    import re as _re
    current_word = session.teaching_words[session.current_word_index]
    current_word_content = current_word.get("content", "")
    user_spoke_english = False
    if session.transcripts:
        for t in reversed(session.transcripts[-8:]):
            if t.get("role", "").lower() != "user":
                continue
            utterance = t.get("content", "").strip()
            # 检查是否包含英文字母（跟读英文单词）或数字（ASR 可能把英文识别为数字）
            has_english = bool(_re.search(r'[a-zA-Z]', utterance))
            has_digit_only = bool(_re.fullmatch(r'\d+\.?', utterance))
            if has_english or has_digit_only:
                user_spoke_english = True
                print(f" [next_word] 检测到用户英文发言: '{utterance}'")
                break
    if user_spoke_english and current_word_content and current_word_content not in session.words_confirmed:
        session.words_confirmed.append(current_word_content)
        print(f" [next_word] 确认用户跟读: {current_word_content}")
    elif not user_spoke_english:
        print(f" [next_word] 用户未跟读英文 {current_word_content}，跳过记录")

    # 记录刚教过的单词（解决竞态：next_word 推进 index 后 Transcript 才到达）
    session.last_taught_word = current_word_content
    # evaluating_word 保持为当前单词（用户刚跟读的），供讯飞评测接口使用
    # 不更新为下一个单词，因为评测请求可能还没到达
    # 推进索引 & 重置尝试计数
    session.current_word_index = next_index
    session.word_attempt_count = 0
    next_word_data = session.teaching_words[next_index]
    translation = next_word_data.get('translation', '')
    print(f" [next_word] 推进到: {next_word_data['content']} ({next_index + 1}/{len(session.teaching_words)})")
    
    return {
        "finished": False,
        "word": next_word_data,
        "progress": f"{next_index + 1}/{len(session.teaching_words)}",
        "message": f"第{next_index + 1}个单词是 {next_word_data['content']}，意思是{translation}。请用生活化有趣的方式引入这个单词并教小朋友跟读，说完后等用户跟读，不要调用next_word。"
    }


async def retry_current_word(user_id: str, task_id: str = None, feedback: str = "") -> Dict[str, Any]:
    """用户读错时，重新练习当前单词
    
    Args:
        user_id: 用户ID
        task_id: 会话任务ID
        feedback: 可选的反馈信息（如发音错误提示）
        
    Returns:
        当前单词的字典，包含纠正提示
    """
    if not task_id:
        return {"error": "缺少 task_id"}
    
    from app.routers.volc_rtc_ai import _active_sessions
    session = _active_sessions.get(task_id)
    
    if not session:
        return {"error": "会话不存在"}
    
    if not session.teaching_words:
        return {"finished": True, "message": "没有正在进行的教学"}
    
    # 保持在当前单词，不推进索引
    current_word = session.teaching_words[session.current_word_index]
    word_content = current_word['content']
    translation = current_word.get('translation', '')
    phonetic = current_word.get('phonetic', '')
    
    # 构建纠正提示
    if feedback:
        message = f"{feedback}。我们再试一次。请跟我念：{word_content.lower()}"
    else:
        # 默认纠正提示
        message = f"这个发音还需要练习哦。{word_content.lower()}，中文意思是{translation}。请跟我念：{word_content.lower()}"
    
    if phonetic:
        message = f"注意发音：/{phonetic}/。{message}"
    
    return {
        "finished": False,
        "word": current_word,
        "progress": f"{session.current_word_index + 1}/{len(session.teaching_words)}",
        "retry": True,
        "message": message
    }


async def update_word_scores(task_id: str, word_scores: List[Dict[str, Any]]) -> Dict[str, Any]:
    """更新单词练习分数
    
    Args:
        task_id: 任务ID
        word_scores: [{"word": "Hello", "score": 100}, ...]
        
    Returns:
        更新结果
    """
    db = SessionLocal()
    try:
        # 查找练习记录（不再强制要求chapter_id）
        from app.model.oral_course import PracticeRecord
        record = db.query(PracticeRecord).filter(PracticeRecord.task_id == task_id).first()
        if not record:
            return {"error": "练习记录不存在"}
        
        # 更新每个单词的分数
        updated_count = 0
        for ws in word_scores:
            word_content = ws.get("word", "").strip()
            score = ws.get("score", 0)
            
            if not word_content:
                continue
            
            # 查找单词（模糊匹配，支持包含关系和大小写不敏感）
            # 1. 先尝试完全匹配（去除标点后）
            # 2. 如果失败，尝试包含匹配（用于多词短语如"How are you"）
            clean_input = word_content.lower().rstrip('.,!?').strip()
            
            print(f"  🔍 尝试匹配单词: '{clean_input}'")
            
            word_obj = db.query(Word).filter(
                func.lower(Word.content) == clean_input
            ).first()
            
            if word_obj:
                print(f"  ✅ 完全匹配成功: '{word_obj.content}'")
            else:
                print(f"  ⚠️ 完全匹配失败，尝试包含匹配...")
                # 尝试包含匹配：数据库单词包含在输入中，或输入包含数据库单词
                all_words = db.query(Word).all()
                print(f"  📚 数据库中有 {len(all_words)} 个单词")
                for w in all_words:
                    db_word_lower = w.content.lower().strip()
                    if clean_input in db_word_lower or db_word_lower in clean_input:
                        word_obj = w
                        print(f"  ✅ 包含匹配成功: '{w.content}' (输入:'{clean_input}', 数据库:'{db_word_lower}')")
                        break
                else:
                    print(f"  ❌ 未找到匹配的单词: '{clean_input}'")
            
            if word_obj:
                word_obj.last_practice_score = score
                word_obj.last_practice_time = datetime.utcnow()
                updated_count += 1
                print(f"  ✓ 更新单词分数: {word_obj.content} = {score}分")
        
        db.commit()
        
        return {
            "success": True,
            "updated_count": updated_count,
            "message": f"成功更新 {updated_count} 个单词的分数"
        }
        
    finally:
        db.close()


# Function Calling 工具定义（符合火山引擎格式）
ORAL_TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "get_new_words",
            "description": "开始学习新单词。当学生选择学习新内容时调用。此工具会返回第一个要教的单词。",
            "parameters": {
                "type": "object",
                "properties": {
                    "user_id": {
                        "type": "string",
                        "description": "用户ID"
                    },
                    "course_id": {
                        "type": "integer",
                        "description": "课程ID",
                        "default": 1
                    },
                    "chapter_number": {
                        "type": "integer",
                        "description": "章节号（从1开始）。如果用户说'我要学第二章'，则传递2；如果用户说'学第三章'，则传递3。如果用户没有指定章节，则不传递此参数，系统会自动选择下一个未学完的章节。"
                    }
                },
                "required": ["user_id"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_review_words",
            "description": "开始复习单词。当学生选择复习时调用。此工具会返回第一个要复习的单词。",
            "parameters": {
                "type": "object",
                "properties": {
                    "user_id": {
                        "type": "string",
                        "description": "用户ID"
                    },
                    "days": {
                        "type": "integer",
                        "description": "查询最近几天的练习记录",
                        "default": 2
                    }
                },
                "required": ["user_id"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "next_word",
            "description": "【必须调用】推进到下一个单词。当学生正确跟读后，你必须调用此工具才能继续教学。不调用则无法推进。",
            "parameters": {
                "type": "object",
                "properties": {
                    "user_id": {
                        "type": "string",
                        "description": "用户ID"
                    }
                },
                "required": ["user_id"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "retry_current_word",
            "description": "当学生读错当前单词时调用此工具。此工具会返回当前单词的纠正提示，让学生重新练习，不推进到下一个单词。",
            "parameters": {
                "type": "object",
                "properties": {
                    "user_id": {
                        "type": "string",
                        "description": "用户ID"
                    },
                    "feedback": {
                        "type": "string",
                        "description": "可选的反馈信息，如发音错误的具体提示"
                    }
                },
                "required": ["user_id"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_next_chapter",
            "description": "获取下一章的学习内容。当学生完成当前章节的学习并选择继续学习时调用此工具。",
            "parameters": {
                "type": "object",
                "properties": {
                    "user_id": {
                        "type": "string",
                        "description": "用户ID"
                    },
                    "current_chapter_id": {
                        "type": "integer",
                        "description": "当前章节ID"
                    }
                },
                "required": ["user_id", "current_chapter_id"]
            }
        }
    }
]


# Function Calling 处理函数映射
ORAL_FUNCTION_MAP = {
    "get_new_words": get_new_words,
    "get_review_words": get_review_words,
    "next_word": next_word,
    "retry_current_word": retry_current_word,
    "get_next_chapter": get_next_chapter,
    "update_word_scores": update_word_scores
}
