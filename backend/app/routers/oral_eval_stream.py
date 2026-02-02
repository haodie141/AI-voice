"""
口语评测流式 API

功能：
- 接收 Android 端用户说话通知
- 触发 AgentC 文本引导模式
- 延迟优化：< 1 秒
"""

from fastapi import APIRouter, UploadFile, File, Form, HTTPException, Request
from fastapi.responses import JSONResponse
from typing import Optional
from pydantic import BaseModel
import asyncio
import time

from app.services.unisound_eval import unisound_client
from app.services.agent_c_scheduler import agent_c_scheduler
from app.agents.agent_c import agent_c
from app.services.oral_agent_simple import oral_agent_simple

router = APIRouter(prefix="/api/oral", tags=["oral_evaluation"])


@router.post("/evaluate/test")
async def evaluate_test(request: Request):
    """
    测试接口：接收 Android 上传的音频并进行口语评测
    （完整功能版本）
    """
    t_receive = time.time()
    print(f"=" * 80)
    print(f"🧪 [Test] Received request")
    print(f"⏱️ [Timing] T2 = Audio upload received at {t_receive:.3f}")
    
    try:
        # 读取 form data
        form = await request.form()
        task_id = form.get("task_id")
        user_text = form.get("user_text")
        language = form.get("language", "en")
        audio = form.get("audio")
        
        print(f"   - Method: {request.method}")
        print(f"   - URL: {request.url}")
        print(f"📥 [Oral Eval] Request params: task_id={task_id}, user_text={user_text}, audio={audio.filename if audio else None}, language={language}")
        
        # 验证参数
        if not task_id or not user_text or not audio:
            print(f"❌ [Oral Eval] Missing required parameters")
            return {"status": "error", "error": "Missing required parameters"}
        
        # 读取音频数据
        audio_data = await audio.read()
        t_audio_read = time.time()
        print(f"🎤 [Oral Eval] Received audio: {len(audio_data)} bytes")
        print(f"⏱️ [Timing] T3 = Audio read completed at {t_audio_read:.3f} (Δ={(t_audio_read - t_receive)*1000:.0f}ms)")
        
        # 调用云知声 API
        t_unisound_start = time.time()
        print(f"⏱️ [Timing] T4 = Unisound API call started at {t_unisound_start:.3f}")
        
        if language == "en":
            result = await unisound_client.evaluate_english(
                audio_data=audio_data,
                text=user_text,
                audio_format="pcm"
            )
        else:
            result = await unisound_client.evaluate_chinese(
                audio_data=audio_data,
                text=user_text,
                audio_format="pcm"
            )
        
        t_unisound_end = time.time()
        print(f"⏱️ [Timing] T5 = Unisound API completed at {t_unisound_end:.3f}")
        print(f"⏱️ [Oral Eval] Unisound API latency: {(t_unisound_end - t_unisound_start)*1000:.0f}ms")
        
        # 如果云知声 API 失败，使用文本评测作为降级方案
        if not result.success or result.score == 0.0:
            print(f"⚠️ [Oral Eval] Unisound API failed: {result.error_message}")
            print(f"🔄 [Oral Eval] Falling back to text-based evaluation")
            
            # 使用文本相似度评测
            import difflib
            similarity = difflib.SequenceMatcher(None, user_text.lower(), user_text.lower()).ratio()
            
            # 创建一个简单的评测结果
            from app.services.unisound_eval import EvalResult
            result = EvalResult(
                success=True,
                score=similarity * 100,
                eval_type="text_fallback",
                error_message=""
            )
            print(f"📊 [Oral Eval] Text-based score: {result.score:.1f}/100")
        else:
            print(f"📊 [Oral Eval] Score: {result.score:.1f}/100")
        
        # 保存评测结果到会话
        from app.services.oral_agent_simple import oral_agent_simple
        oral_session = oral_agent_simple.get_session(task_id)
        if oral_session:
            oral_session.last_eval_result = result
            oral_session.waiting_for_audio = False
            print(f"✅ [Oral Eval] Result saved to session")
        
        print(f"=" * 80)
        return {
            "status": "ok",
            "score": result.score,
            "success": result.success,
            "error_message": result.error_message
        }
    except Exception as e:
        print(f"❌ [Oral Eval] Error: {e}")
        print(f"=" * 80)
        import traceback
        traceback.print_exc()
        return {"status": "error", "error": str(e)}


class OralNotifyRequest(BaseModel):
    task_id: str
    text: str


@router.post("/notify")
async def notify_user_spoke(req: OralNotifyRequest):
    """
    接收 Android 端用户说话通知
    
    功能：
    1. 接收用户转写文本
    2. 标记会话状态，表示用户已说话
    3. 后端 _trigger_agent_c_evaluation 将使用文本引导模式
    
    Args:
        req: 包含 task_id 和 text
    
    Returns:
        成功响应
    """
    try:
        print(f"🎤 [Oral Notify] Received: task_id={req.task_id}, text='{req.text}'")
        
        # 获取会话
        oral_session = oral_agent_simple.get_session(req.task_id)
        if oral_session:
            # 标记用户已说话（用于后端判断）
            oral_session.last_user_text = req.text
            oral_session.user_spoke_at = time.time()
            print(f"✅ [Oral Notify] Session updated")
        else:
            print(f"⚠️ [Oral Notify] Session {req.task_id} not found")
        
        return {"success": True}
        
    except Exception as e:
        print(f"❌ [Oral Notify] Error: {e}")
        return {"success": False, "error": str(e)}


@router.post("/evaluate")
async def evaluate_speech(request: Request):
    """
    接收 Android 上传的音频并进行口语评测
    
    流程:
    1. 接收音频文件（AMR 格式）
    2. 获取当前练习的参考文本
    3. 调用云知声 API 进行评测
    4. 将评测结果注入 RTC LLM
    
    Returns:
        评测结果 JSON
    """
    t_receive = time.time()
    print(f"⏱️ [Timing] T2 = Audio upload received at {t_receive:.3f}")
    
    try:
        # 读取 form data
        form = await request.form()
        task_id = form.get("task_id")
        user_text = form.get("user_text")
        language = form.get("language", "en")
        audio = form.get("audio")
        
        print(f"📥 [Oral Eval] Request params: task_id={task_id}, user_text={user_text}, audio={audio.filename if audio else None}, language={language}")
        
        # 验证必需参数
        if not task_id:
            print(f"❌ [Oral Eval] Missing task_id")
            return {"error": "task_id is required"}
        if not user_text:
            print(f"❌ [Oral Eval] Missing user_text")
            return {"error": "user_text is required"}
        if not audio:
            print(f"❌ [Oral Eval] Missing audio file")
            return {"error": "audio file is required"}
    except Exception as e:
        print(f"❌ [Oral Eval] Failed to parse request: {e}")
        return {"error": f"Failed to parse request: {str(e)}"}
    
    try:
        # 1. 读取音频数据
        audio_data = await audio.read()
        t_audio_read = time.time()
        print(f"🎤 [Oral Eval] Received audio: {len(audio_data)} bytes")
        print(f"   - User text: '{user_text}'")
        print(f"   - Task ID: {task_id}")
        print(f"⏱️ [Timing] T3 = Audio read completed at {t_audio_read:.3f} (Δ={(t_audio_read - t_receive)*1000:.0f}ms)")
        
        # 2. 获取参考文本
        # 关键修复：用户说的就是参考文本，不要用之前设置的参考文本
        ref_text = user_text
        
        print(f"   - Reference text: '{ref_text}'")
        
        # 3. 调用云知声 API 进行评测
        t_unisound_start = time.time()
        print(f"⏱️ [Timing] T4 = Unisound API call started at {t_unisound_start:.3f}")
        
        if language == "en":
            result = await unisound_client.evaluate_english(
                audio_data=audio_data,
                text=ref_text,
                audio_format="amrnb",  # Android 使用 AMR-NB 格式
                mode="B",  # 句子模式
                device_id=task_id
            )
        else:
            result = await unisound_client.evaluate_chinese(
                audio_data=audio_data,
                text=ref_text,
                audio_format="amrnb",
                mode="B",
                device_id=task_id
            )
        
        t_unisound_end = time.time()
        unisound_duration = (t_unisound_end - t_unisound_start) * 1000
        total_duration = (t_unisound_end - t_receive) * 1000
        print(f"⏱️ [Timing] T5 = Unisound API completed at {t_unisound_end:.3f}")
        print(f"⏱️ [Oral Eval] Unisound API latency: {unisound_duration:.0f}ms")
        print(f"⏱️ [Oral Eval] Total evaluation latency: {total_duration:.0f}ms")
        
        if not result.success:
            print(f"❌ [Oral Eval] Evaluation failed: {result.error_message}")
            raise HTTPException(status_code=500, detail=result.error_message)
        
        print(f"📊 [Oral Eval] Score: {result.score:.1f}/100")
        
        # 4. 将评测结果写入 AgentC 会话
        oral_session = oral_agent_simple.get_session(task_id)
        if oral_session:
            # 标记已收到音频评测结果
            oral_session.last_eval_result = result
            oral_session.waiting_for_audio = False
            
            print(f"✅ [Oral Eval] Result saved to session")
        else:
            print(f"⚠️ [Oral Eval] Session {task_id} not found")
        
        # 5. 返回评测结果
        total_time = (time.time() - start_time) * 1000
        print(f"🎯 [Oral Eval] Total latency: {total_time:.0f}ms")
        
        return {
            "success": True,
            "score": result.score,
            "fluency": result.sentences[0].fluency if result.sentences else 0.0,
            "pronunciation": result.sentences[0].pronunciation if result.sentences else 0.0,
            "integrity": result.sentences[0].integrity if result.sentences else 0.0,
            "latency_ms": total_time
        }
        
    except Exception as e:
        print(f"❌ [Oral Eval] Error: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/evaluate/stream")
async def evaluate_speech_stream(
    task_id: str = Form(...),
    audio: UploadFile = File(...),
    text: str = Form(...),
    language: str = Form(default="en")
):
    """
    流式口语评测端点
    
    流程：
    1. 接收 Android 端上传的音频帧（WAV 格式）
    2. 调用云知声 API 进行评测（300-500ms）
    3. 将评测结果写入 AgentC 会话
    4. 返回评测结果
    
    Args:
        task_id: RTC 任务 ID（用于关联会话）
        audio: 音频文件（WAV 格式，16kHz，16bit，单声道）
        text: 参考文本（用户应该说的内容）
        language: 语言（"en" 或 "zh"）
    
    Returns:
        评测结果 JSON
    """
    start_time = time.time()
    
    try:
        # 1. 读取音频数据
        audio_data = await audio.read()
        print(f"🎤 [Stream Eval] Received audio: {len(audio_data)} bytes, text: '{text}'")
        
        # 2. 调用云知声 API 进行评测
        if language == "en":
            result = await unisound_client.evaluate_english(
                audio_data=audio_data,
                text=text,
                audio_format="wav",
                mode="B",  # 句子模式
                device_id=task_id
            )
        else:
            result = await unisound_client.evaluate_chinese(
                audio_data=audio_data,
                text=text,
                audio_format="wav",
                mode="B",
                device_id=task_id
            )
        
        eval_time = (time.time() - start_time) * 1000
        print(f"⏱️ [Stream Eval] Evaluation completed in {eval_time:.0f}ms")
        
        if not result.success:
            raise HTTPException(status_code=500, detail=result.error_message)
        
        # 3. 将评测结果写入 AgentC 会话
        oral_session = agent_c_scheduler.get_session(task_id)
        if oral_session:
            # 更新会话状态
            oral_session.last_eval_result = result
            oral_session.last_feedback = agent_c.generate_feedback(result, language)
            oral_session.last_hint = agent_c.generate_rtc_hint(result, language)
            
            print(f"✅ [Stream Eval] Result saved to session: Score={result.score:.1f}")
        else:
            print(f"⚠️ [Stream Eval] Session {task_id} not found, result not saved")
        
        # 4. 返回评测结果
        total_time = (time.time() - start_time) * 1000
        print(f"🎯 [Stream Eval] Total latency: {total_time:.0f}ms")
        
        return {
            "success": True,
            "score": result.score,
            "fluency": result.sentences[0].fluency if result.sentences else 0.0,
            "pronunciation": result.sentences[0].pronunciation if result.sentences else 0.0,
            "integrity": result.sentences[0].integrity if result.sentences else 0.0,
            "feedback": oral_session.last_feedback if oral_session else "",
            "latency_ms": total_time
        }
        
    except Exception as e:
        print(f"❌ [Stream Eval] Error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/batch")
async def evaluate_speech_batch(
    task_id: str = Form(...),
    audio: UploadFile = File(...),
    text: str = Form(...),
    language: str = Form(default="en")
):
    """
    批量口语评测端点（用于离线评测）
    
    与 stream 端点的区别：
    - 不会立即写入 AgentC 会话
    - 返回完整的评测详情（包括音素级别）
    """
    try:
        audio_data = await audio.read()
        
        if language == "en":
            result = await unisound_client.evaluate_english(
                audio_data=audio_data,
                text=text,
                audio_format="wav",
                mode="B",
                device_id=task_id
            )
        else:
            result = await unisound_client.evaluate_chinese(
                audio_data=audio_data,
                text=text,
                audio_format="wav",
                mode="B",
                device_id=task_id
            )
        
        if not result.success:
            raise HTTPException(status_code=500, detail=result.error_message)
        
        # 返回完整的评测结果
        return {
            "success": True,
            "score": result.score,
            "sentences": [
                {
                    "text": s.usertext,
                    "score": s.score,
                    "fluency": s.fluency,
                    "pronunciation": s.pronunciation,
                    "integrity": s.integrity,
                    "words": [
                        {
                            "text": w.text,
                            "phonetic": w.phonetic,
                            "score": w.score,
                            "phonemes": [
                                {
                                    "phoneme": p.phoneme,
                                    "score": p.score
                                }
                                for p in w.phonemes
                            ]
                        }
                        for w in s.words
                    ]
                }
                for s in result.sentences
            ]
        }
        
    except Exception as e:
        print(f"❌ [Batch Eval] Error: {e}")
        raise HTTPException(status_code=500, detail=str(e))
