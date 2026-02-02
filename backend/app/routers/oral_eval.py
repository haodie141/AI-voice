"""
口语评测 API 路由

提供口语评测的 HTTP 接口，供前端上传音频进行评测
"""

from fastapi import APIRouter, UploadFile, File, Form, HTTPException
from typing import Optional, Dict, Any
import io

from app.services.unisound_eval import unisound_client
from app.agents.agent_c import agent_c, Language


router = APIRouter(prefix="/api/oral", tags=["oral"])


@router.post("/evaluate")
async def evaluate_oral(
    audio: UploadFile = File(..., description="音频文件"),
    text: str = Form(..., description="参考文本"),
    language: str = Form("en", description="语言: en/zh"),
    mode: str = Form("B", description="评测模式: A=单词, B=句子, C=段落"),
    device_id: str = Form("user", description="用户设备 ID")
) -> Dict[str, Any]:
    """
    口语评测接口
    
    上传音频文件和参考文本，返回评测结果
    
    Args:
        audio: 音频文件 (支持 wav/mp3/opus 等格式)
        text: 参考文本 (用户应该朗读的内容)
        language: 语言 (en=英语, zh=中文)
        mode: 评测模式 (A=单词, B=句子, C=段落)
        device_id: 用户设备 ID
        
    Returns:
        评测结果，包含得分、音素详情、反馈等
    """
    # 读取音频数据
    audio_data = await audio.read()
    
    if not audio_data:
        raise HTTPException(status_code=400, detail="音频文件为空")
    
    if not text.strip():
        raise HTTPException(status_code=400, detail="参考文本为空")
    
    # 确定音频格式
    filename = audio.filename or "audio.wav"
    if filename.endswith(".mp3"):
        audio_format = "mp3"
    elif filename.endswith(".opus"):
        audio_format = "opus"
    elif filename.endswith(".amr"):
        audio_format = "amrnb"
    elif filename.endswith(".aac"):
        audio_format = "aac"
    else:
        audio_format = "wav"  # 默认 wav/pcm
    
    print(f"🎤 [Oral Eval] Evaluating: text='{text[:30]}...', language={language}, format={audio_format}")
    
    # 调用云知声评测
    lang = Language.ENGLISH if language == "en" else Language.CHINESE
    
    if lang == Language.ENGLISH:
        result = await unisound_client.evaluate_english(
            audio_data=audio_data,
            text=text,
            audio_format=audio_format,
            mode=mode,
            device_id=device_id
        )
    else:
        result = await unisound_client.evaluate_chinese(
            audio_data=audio_data,
            text=text,
            audio_format=audio_format,
            mode=mode,
            device_id=device_id
        )
    
    if not result.success:
        print(f"❌ [Oral Eval] Failed: {result.error_message}")
        raise HTTPException(status_code=500, detail=result.error_message)
    
    # 获取弱项音素
    weak_phonemes = unisound_client.get_weak_phonemes(result, threshold=7.0)
    
    # 生成反馈
    feedback = agent_c.generate_feedback(result, lang)
    hint = agent_c.generate_rtc_hint(result, lang)
    
    print(f"✅ [Oral Eval] Score: {result.score:.1f}")
    
    # 构建响应
    response = {
        "success": True,
        "score": result.score,
        "eval_type": result.eval_type,
        "feedback": feedback,
        "hint": hint,
        "sentences": []
    }
    
    for sentence in result.sentences:
        sentence_data = {
            "sample": sentence.sample,
            "usertext": sentence.usertext,
            "score": sentence.score,
            "fluency": sentence.fluency,
            "integrity": sentence.integrity,
            "pronunciation": sentence.pronunciation,
            "begin": sentence.begin,
            "end": sentence.end,
            "words": []
        }
        
        for word in sentence.words:
            word_data = {
                "text": word.text,
                "phonetic": word.phonetic,
                "score": word.score,
                "begin": word.begin,
                "end": word.end,
                "stress": word.stress,
                "phonemes": []
            }
            
            for phoneme in word.phonemes:
                word_data["phonemes"].append({
                    "phoneme": phoneme.phoneme,
                    "score": phoneme.score,
                    "begin": phoneme.begin,
                    "end": phoneme.end
                })
            
            sentence_data["words"].append(word_data)
        
        response["sentences"].append(sentence_data)
    
    response["weak_phonemes"] = weak_phonemes
    
    return response


@router.get("/practice/sentence")
async def get_practice_sentence(
    language: str = "en",
    topic: str = "daily"
) -> Dict[str, Any]:
    """
    获取练习句子
    
    Args:
        language: 语言 (en/zh)
        topic: 话题 (greetings/daily/travel/business)
        
    Returns:
        练习句子
    """
    lang = Language.ENGLISH if language == "en" else Language.CHINESE
    sentence = agent_c.get_practice_sentence(lang, topic)
    
    return {
        "sentence": sentence,
        "language": language,
        "topic": topic
    }


@router.get("/topics")
async def get_topics(language: str = "en") -> Dict[str, Any]:
    """
    获取可用话题列表
    
    Args:
        language: 语言 (en/zh)
        
    Returns:
        话题列表
    """
    if language == "en":
        topics = list(agent_c.ENGLISH_SENTENCES.keys())
    else:
        topics = list(agent_c.CHINESE_SENTENCES.keys())
    
    return {
        "language": language,
        "topics": topics
    }


@router.post("/feedback/tts")
async def send_feedback_tts(
    task_id: str = Form(..., description="RTC 任务 ID"),
    room_id: str = Form(..., description="RTC 房间 ID"),
    score: float = Form(..., description="评测得分"),
    fluency: float = Form(0, description="流利度"),
    pronunciation: float = Form(0, description="发音准确度"),
    integrity: float = Form(0, description="完整度"),
    weak_words: str = Form("", description="弱项单词，逗号分隔"),
    language: str = Form("en", description="语言"),
    next_sentence: str = Form("", description="下一个练习句子")
) -> Dict[str, Any]:
    """
    发送评测反馈到 RTC（通过 TTS 播报）
    
    前端评测完成后调用此接口，后端会：
    1. 生成语音反馈文本
    2. 通过 ExternalTextToSpeech 播报给用户
    3. 返回下一个练习句子
    """
    from app.routers.volc_rtc_ai import _call_rtc_openapi, _active_sessions
    from app.config import settings
    
    # 生成反馈文本
    feedback = _build_voice_feedback(score, fluency, pronunciation, integrity, weak_words, language)
    
    # 获取 AppId
    app_id = settings.VOLC_RTC_APP_ID
    
    # 调用 ExternalTextToSpeech
    try:
        body = {
            "AppId": app_id,
            "RoomId": room_id,
            "TaskId": task_id,
            "Command": "ExternalTextToSpeech",
            "Message": feedback[:200],  # 限制长度
            "InterruptMode": 2,  # 打断当前播放
        }
        await _call_rtc_openapi("UpdateVoiceChat", "2024-12-01", body)
        print(f"🎤 [Oral Feedback] Sent TTS: {feedback[:50]}...")
    except Exception as e:
        print(f"❌ [Oral Feedback] TTS failed: {e}")
    
    # 获取下一个练习句子
    if not next_sentence:
        lang = Language.ENGLISH if language == "en" else Language.CHINESE
        next_sentence = agent_c.get_practice_sentence(lang, "daily")
    
    # 播报下一个句子
    try:
        prompt_text = f"Please repeat: {next_sentence}" if language == "en" else f"请跟我读：{next_sentence}"
        body2 = {
            "AppId": app_id,
            "RoomId": room_id,
            "TaskId": task_id,
            "Command": "ExternalTextToSpeech",
            "Message": prompt_text[:200],
            "InterruptMode": 1,  # 等待当前播放完成
        }
        await _call_rtc_openapi("UpdateVoiceChat", "2024-12-01", body2)
    except Exception as e:
        print(f"❌ [Oral Feedback] Next sentence TTS failed: {e}")
    
    return {
        "success": True,
        "feedback": feedback,
        "next_sentence": next_sentence
    }


def _build_voice_feedback(
    score: float,
    fluency: float,
    pronunciation: float,
    integrity: float,
    weak_words: str,
    language: str
) -> str:
    """构建语音反馈文本"""
    weak_list = [w.strip() for w in weak_words.split(",") if w.strip()]
    
    if language == "en":
        if score >= 90:
            fb = "Excellent! Your pronunciation is very good. "
        elif score >= 80:
            fb = "Great job! Your pronunciation is clear. "
        elif score >= 70:
            fb = "Good effort! "
        else:
            fb = "Keep practicing! "
        
        fb += f"Your score is {int(score)}. "
        
        if weak_list:
            fb += f"Pay attention to the word {weak_list[0]}. "
        
        fb += "Let's try the next sentence."
    else:
        if score >= 90:
            fb = "太棒了！你的发音非常标准。"
        elif score >= 80:
            fb = "很好！发音清晰。"
        elif score >= 70:
            fb = "不错！继续加油。"
        else:
            fb = "继续练习！"
        
        fb += f"你的得分是 {int(score)} 分。"
        
        if weak_list:
            fb += f"注意 {weak_list[0]} 的发音。"
        
        fb += "我们来试试下一句。"
    
    return fb
