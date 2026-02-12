"""
口语评测接口 - 接收 APP 上传的音频，调用讯飞语音评测（流式版）API

流程：
1. APP 端 OralAudioRecorder 在 Stage=1(listening) 开始录音，Stage=2(thinking) 停止并上传 M4A
2. 本接口接收 M4A 音频 + 用户转写文本 + task_id
3. 使用 ffmpeg 将 M4A 转码为 16kHz 16bit mono PCM
4. 调用讯飞 ISE WebSocket API 进行发音评测
5. 返回评测结果（总分、准确度、流利度、完整度、单词级评分）
"""
import os
import time
import shutil
import logging
import tempfile
import subprocess
from typing import Optional

from fastapi import APIRouter, File, UploadFile, Form

logger = logging.getLogger(__name__)

router = APIRouter()


def _convert_to_pcm(input_path: str, output_path: str) -> bool:
    """
    使用 ffmpeg 将音频文件转码为 16kHz 16bit mono PCM

    Args:
        input_path: 输入音频文件路径（M4A/AAC/WAV 等）
        output_path: 输出 PCM 文件路径

    Returns:
        bool: 转码是否成功
    """
    try:
        cmd = [
            "ffmpeg", "-y",
            "-i", input_path,
            "-ar", "16000",      # 16kHz 采样率
            "-ac", "1",          # 单声道
            "-f", "s16le",       # 16bit PCM
            "-acodec", "pcm_s16le",
            output_path
        ]
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=10
        )
        if result.returncode != 0:
            logger.error(f"[ffmpeg] 转码失败: {result.stderr[:200]}")
            return False
        return True
    except FileNotFoundError:
        logger.error("[ffmpeg] 未安装 ffmpeg，无法转码音频")
        return False
    except subprocess.TimeoutExpired:
        logger.error("[ffmpeg] 转码超时")
        return False
    except Exception as e:
        logger.error(f"[ffmpeg] 转码异常: {e}")
        return False


def _text_match_score(asr_text: str, ref_text: str) -> dict:
    """
    基于 ASR 转写文本 vs 参考文本的文本匹配评分（降级方案）
    当音频质量差导致讯飞 ISE 无法评测时使用。
    
    评分逻辑：
    - 将 ASR 文本和参考文本都转为小写，去除标点
    - 用 SequenceMatcher 计算相似度
    - 相似度 > 0.6 视为正确发音，映射到 60-100 分
    """
    import re
    from difflib import SequenceMatcher

    def normalize(text):
        text = text.lower().strip()
        text = re.sub(r'[^\w\s]', '', text)  # 去除标点
        text = re.sub(r'\s+', ' ', text).strip()
        return text

    asr_norm = normalize(asr_text)
    ref_norm = normalize(ref_text)

    if not asr_norm or not ref_norm:
        return {"total_score": 0, "accuracy_score": 0, "fluency_score": 0,
                "integrity_score": 0, "word_scores": {}}

    # 计算整体相似度
    ratio = SequenceMatcher(None, asr_norm, ref_norm).ratio()

    # 映射到评分：ratio >= 0.8 → 80-100分, 0.5-0.8 → 50-80分, < 0.5 → 0-50分
    if ratio >= 0.8:
        total = 80 + (ratio - 0.8) * 100  # 0.8→80, 1.0→100
    elif ratio >= 0.5:
        total = 50 + (ratio - 0.5) * 100  # 0.5→50, 0.8→80
    else:
        total = ratio * 100  # 0→0, 0.5→50

    total = min(100.0, max(0.0, total))

    # 单词级评分
    word_scores = {}
    ref_words = ref_norm.split()
    asr_words = asr_norm.split()
    for rw in ref_words:
        best = 0
        for aw in asr_words:
            s = SequenceMatcher(None, aw, rw).ratio()
            best = max(best, s)
        word_scores[rw] = round(min(100.0, best * 100), 1)

    return {
        "total_score": round(total, 1),
        "accuracy_score": round(total, 1),
        "fluency_score": round(min(100.0, total + 10), 1),  # 流利度略高（能说出来就算流利）
        "integrity_score": round(total, 1),
        "word_scores": word_scores,
    }


def _find_best_match(asr_text: str, sess) -> str:
    """
    从会话的 teaching_words 中找与 ASR 文本最匹配的单词。
    解决 evaluating_word 错位问题：直接用 ASR 文本匹配教学单词列表。
    
    优先级：
    1. ASR 文本精确包含 teaching_words 中的某个单词 → 返回该单词
    2. evaluating_word 与 ASR 文本匹配 → 返回 evaluating_word
    3. last_taught_word 与 ASR 文本匹配 → 返回 last_taught_word
    4. 模糊匹配 teaching_words → 返回最佳匹配
    5. 都不匹配 → 返回 ASR 文本本身
    """
    import re
    from difflib import SequenceMatcher

    asr_lower = re.sub(r'[^\w\s]', '', asr_text.lower()).strip()
    if not asr_lower:
        return ""

    # 1. 精确匹配 teaching_words
    if sess.teaching_words:
        for w in sess.teaching_words:
            word_content = w.get('content', '').strip()
            word_lower = word_content.lower()
            if word_lower and (word_lower == asr_lower or word_lower in asr_lower or asr_lower in word_lower):
                return word_content

    # 2. evaluating_word 匹配
    if sess.evaluating_word:
        ew_lower = sess.evaluating_word.lower().strip()
        if ew_lower and (ew_lower == asr_lower or ew_lower in asr_lower or asr_lower in ew_lower):
            return sess.evaluating_word

    # 3. last_taught_word 匹配
    if sess.last_taught_word:
        lt_lower = sess.last_taught_word.lower().strip()
        if lt_lower and (lt_lower == asr_lower or lt_lower in asr_lower or asr_lower in lt_lower):
            return sess.last_taught_word

    # 4. 模糊匹配 teaching_words（找相似度最高的）
    best_ratio = 0
    best_word = ""
    if sess.teaching_words:
        for w in sess.teaching_words:
            word_content = w.get('content', '').strip()
            if not word_content:
                continue
            ratio = SequenceMatcher(None, asr_lower, word_content.lower()).ratio()
            if ratio > best_ratio:
                best_ratio = ratio
                best_word = word_content
        if best_ratio >= 0.5:
            return best_word

    # 5. 回退到 evaluating_word 或 last_taught_word
    if sess.evaluating_word:
        return sess.evaluating_word
    if sess.last_taught_word:
        return sess.last_taught_word
    return ""


@router.post("/api/oral/evaluate/test")
async def evaluate_oral_audio(
    task_id: str = Form(""),
    user_text: str = Form(""),
    language: str = Form("en"),
    audio: Optional[UploadFile] = File(None),
):
    """
    口语评测接口

    接收 APP 上传的音频文件，调用讯飞语音评测 API 进行发音评测。

    Args:
        task_id: 通话任务 ID
        user_text: ASR 转写的用户文本（作为评测参考文本）
        language: 语言（en/zh）
        audio: 音频文件（M4A/AAC 格式）
    """
    t_start = time.perf_counter()

    if not audio:
        return {"success": False, "error": "未收到音频文件"}

    if not user_text.strip():
        return {"success": False, "error": "未收到用户文本"}

    # 过滤非英文文本：如果中文字符占比高于英文字母，判定为中文指令，跳过评测
    # 例如 "开始，我要学习第3章" 中文9个 vs 英文0个 → 跳过
    # 例如 "Circle." 中文0个 vs 英文6个 → 通过
    import re
    chinese_chars = len(re.findall(r'[\u4e00-\u9fff]', user_text))
    english_chars = len(re.findall(r'[a-zA-Z]', user_text))
    if english_chars == 0 or chinese_chars > english_chars:
        print(f"[口语评测] 跳过非英文文本: '{user_text.strip()}' (中文={chinese_chars}, 英文={english_chars})")
        return {"success": False, "error": "跳过非英文文本", "skipped": True}

    logger.info(f"[口语评测] 收到请求: task_id={task_id}, text='{user_text}', lang={language}, "
                f"audio={audio.filename}, size={audio.size}")

    # 1. 保存上传的音频到临时文件
    tmp_dir = tempfile.mkdtemp(prefix="oral_eval_")
    input_path = os.path.join(tmp_dir, f"input_{audio.filename or 'audio.m4a'}")
    pcm_path = os.path.join(tmp_dir, "output.pcm")

    try:
        # 写入临时文件
        content = await audio.read()
        with open(input_path, "wb") as f:
            f.write(content)
        logger.info(f"[口语评测] 音频已保存: {len(content)} bytes -> {input_path}")

        # 2. 转码为 PCM（WAV 格式检查采样率，16kHz 直接提取，否则用 ffmpeg）
        import struct
        if content[:4] == b'RIFF' and content[8:12] == b'WAVE' and len(content) > 44:
            # 解析 WAV 头获取采样率
            wav_sample_rate = struct.unpack_from('<I', content, 24)[0]
            wav_channels = struct.unpack_from('<H', content, 22)[0]
            wav_bits = struct.unpack_from('<H', content, 34)[0]
            print(f"[口语评测] WAV 头: sr={wav_sample_rate}, ch={wav_channels}, bits={wav_bits}")
            if wav_sample_rate == 16000 and wav_channels == 1 and wav_bits == 16:
                # 完全匹配讯飞要求，直接提取 PCM
                pcm_data = content[44:]
                print(f"[口语评测] WAV 直接提取 PCM: {len(pcm_data)} bytes (跳过 ffmpeg)")
            else:
                # 采样率/声道/位深不匹配，用 ffmpeg 重采样到 16kHz/mono/16bit
                print(f"[口语评测] WAV 需要重采样: {wav_sample_rate}Hz → 16000Hz")
                if not _convert_to_pcm(input_path, pcm_path):
                    return {"success": False, "error": "音频重采样失败"}
                with open(pcm_path, "rb") as f:
                    pcm_data = f.read()
        else:
            if not _convert_to_pcm(input_path, pcm_path):
                return {
                    "success": False,
                    "error": "音频转码失败，请确保服务器已安装 ffmpeg"
                }
            with open(pcm_path, "rb") as f:
                pcm_data = f.read()

        if len(pcm_data) < 320:  # 至少 10ms 的音频
            return {"success": False, "error": f"PCM 数据太短: {len(pcm_data)} bytes"}

        pcm_duration = len(pcm_data) / (16000 * 2)  # 16kHz 16bit mono
        # 诊断音频质量
        num_samples = len(pcm_data) // 2
        peak = 0
        rms = 0.0
        if num_samples > 0:
            samples = struct.unpack(f'<{num_samples}h', pcm_data[:num_samples*2])
            peak = max(abs(s) for s in samples)
            rms = (sum(s*s for s in samples) / num_samples) ** 0.5
            print(f"[口语评测] PCM诊断: {len(pcm_data)} bytes, {pcm_duration:.2f}s, peak={peak}, rms={rms:.0f}, samples[0:10]={samples[:10]}")
        else:
            print(f"[口语评测] PCM转码完成但无采样: {len(pcm_data)} bytes")

        # 保存原始 PCM（AGC 前），云知声用原始数据（AGC 会破坏信噪比）
        pcm_data_raw = pcm_data
        peak_raw = peak
        # 自动增益（仅用于讯飞 ISE 等需要高 peak 的引擎，云知声不用）
        if num_samples > 0 and peak > 0 and peak < 3000 and rms > 10:
            target_peak = 10000
            gain = min(target_peak / peak, 30.0)
            try:
                import numpy as np
                arr = np.frombuffer(pcm_data, dtype=np.int16).copy()
                arr = np.clip(arr * gain, -32768, 32767).astype(np.int16)
                pcm_data = arr.tobytes()
                new_peak = int(np.max(np.abs(arr)))
            except ImportError:
                samples_list = list(samples)
                for i in range(len(samples_list)):
                    samples_list[i] = max(-32768, min(32767, int(samples_list[i] * gain)))
                pcm_data = struct.pack(f'<{num_samples}h', *samples_list)
                new_peak = max(abs(s) for s in samples_list)
            print(f"[口语评测] 自动增益: gain={gain:.1f}x, peak: {peak}→{new_peak}, rms: {rms:.0f}→{rms*gain:.0f}")
            peak = new_peak  # 方案A下原始音频有效，用增益后 peak 判断是否送讯飞

        # 3. 调用讯飞评测
        from app.services.xfyun_ise_service import xfyun_ise_service

        # 从 session 获取评测参考文本
        # 策略：从 teaching_words 中找与 ASR 文本最匹配的单词
        ref_text = user_text.strip()
        if task_id:
            try:
                from app.routers.volc_rtc_ai import _active_sessions
                if task_id in _active_sessions:
                    sess = _active_sessions[task_id]
                    # 从教学单词列表中找与 ASR 文本最匹配的单词
                    best_ref = _find_best_match(user_text.strip(), sess)
                    if best_ref:
                        ref_text = best_ref
                    print(f"[口语评测] 参考文本: '{ref_text}' (ASR: '{user_text.strip()}', eval_word='{sess.evaluating_word}', last_taught='{sess.last_taught_word}', idx={sess.current_word_index})")
            except Exception as e:
                print(f"[口语评测] 获取教学单词失败: {e}")

        # 根据文本长度判断评测类型
        word_count = len(ref_text.split())
        category = "read_word" if word_count <= 2 else "read_sentence"

        # 云知声口语评测（替换讯飞ISE，对AEC后音频容忍度更高）
        # 讯飞ISE在RTC AEC后音频上始终reject（dp_message=16），已验证不可用
        use_text_fallback = False
        unisound_result = None
        try:
            from app.services.unisound_eval import unisound_client
            # 云知声评测模式：A=单词, B=句子
            uni_mode = "A" if word_count <= 2 else "B"
            print(f"[口语评测] 尝试云知声评测: text='{ref_text}', mode={uni_mode}, pcm_raw={len(pcm_data_raw)}bytes, peak_raw={peak_raw}")
            # 调试：保存音频到文件，方便在服务器上用 curl 测试
            try:
                import struct as _st
                _ds = len(pcm_data_raw)
                _br = 16000 * 1 * 16 // 8
                _ba = 1 * 16 // 8
                _wh = _st.pack('<4sI4s4sIHHIIHH4sI', b'RIFF', 36+_ds, b'WAVE', b'fmt ', 16, 1, 1, 16000, _br, _ba, 16, b'data', _ds)
                with open("/tmp/debug_oral_raw.wav", "wb") as _f:
                    _f.write(_wh + pcm_data_raw)
                with open("/tmp/debug_oral.pcm", "wb") as _f:
                    _f.write(pcm_data_raw)
                print(f"[口语评测] 调试音频已保存: /tmp/debug_oral_raw.wav ({len(_wh)+_ds}B, 原始), /tmp/debug_oral.pcm ({_ds}B)")
                print(f"[口语评测] 测试命令: curl -X POST -H 'appkey:ivmvbpwfwhc2kjo26rf6w2xnbogvonc2yk4otmqv@2534659ab4944507651500a9ebcb866e' -H 'session-id:test123' -H 'device-id:debug' --form text='{ref_text}' --form mode='{uni_mode}' --form voice=@/tmp/debug_oral.wav 'https://edu.hivoice.cn/eval/pcm'")
            except Exception as _e:
                print(f"[口语评测] 保存调试音频失败: {_e}")
            # 对云知声音频做温和 AGC：peak=861 太低，云知声 VAD 检测不到语音
            # 目标 peak=5000（温和），增益上限 15x，避免过度失真
            pcm_for_unisound = pcm_data_raw
            if peak_raw > 0 and peak_raw < 2000:
                uni_target = 5000
                uni_gain = min(uni_target / peak_raw, 15.0)
                try:
                    import numpy as np
                    arr = np.frombuffer(pcm_data_raw, dtype=np.int16).copy()
                    arr = np.clip(arr * uni_gain, -32768, 32767).astype(np.int16)
                    pcm_for_unisound = arr.tobytes()
                    print(f"[口语评测] 云知声温和AGC: gain={uni_gain:.1f}x, peak: {peak_raw}→{int(np.max(np.abs(arr)))}")
                except ImportError:
                    _slist = list(struct.unpack(f'<{len(pcm_data_raw)//2}h', pcm_data_raw))
                    for _i in range(len(_slist)):
                        _slist[_i] = max(-32768, min(32767, int(_slist[_i] * uni_gain)))
                    pcm_for_unisound = struct.pack(f'<{len(_slist)}h', *_slist)
                    print(f"[口语评测] 云知声温和AGC(pure): gain={uni_gain:.1f}x, peak: {peak_raw}→{max(abs(s) for s in _slist)}")
            # 保存增益后的音频供 curl 测试
            try:
                import struct as _st2
                _ds2 = len(pcm_for_unisound)
                _br2 = 16000 * 1 * 16 // 8
                _ba2 = 1 * 16 // 8
                _wh2 = _st2.pack('<4sI4s4sIHHIIHH4sI', b'RIFF', 36+_ds2, b'WAVE', b'fmt ', 16, 1, 1, 16000, _br2, _ba2, 16, b'data', _ds2)
                with open("/tmp/debug_oral.wav", "wb") as _f2:
                    _f2.write(_wh2 + pcm_for_unisound)
                print(f"[口语评测] 增益后音频已保存: /tmp/debug_oral.wav ({len(_wh2)+_ds2}B)")
            except Exception as _e2:
                print(f"[口语评测] 保存增益后音频失败: {_e2}")
            unisound_result = await unisound_client.evaluate_english_pcm(
                pcm_data=pcm_for_unisound,
                text=ref_text,
                sample_rate=16000,
                mode=uni_mode,
            )
            if unisound_result.success and unisound_result.score > 0:
                print(f"[口语评测] 云知声评测成功: score={unisound_result.score}")
            else:
                err = unisound_result.error_message if not unisound_result.success else "score=0"
                print(f"[口语评测] 云知声评测失败/0分: {err}，降级文本匹配")
                use_text_fallback = True
        except Exception as e:
            print(f"[口语评测] 云知声评测异常: {e}，降级文本匹配")
            use_text_fallback = True

        t_total = (time.perf_counter() - t_start) * 1000

        # 文本匹配降级评分
        if use_text_fallback:
            fallback = _text_match_score(user_text.strip(), ref_text)
            print(f"[口语评测] 文本匹配评分: ASR='{user_text.strip()}' vs REF='{ref_text}' → {fallback['total_score']:.1f}分")
            return {
                "success": True,
                "data": {
                    **fallback,
                    "category": category,
                    "text": user_text,
                    "audio_duration_s": round(pcm_duration, 2),
                    "eval_duration_ms": 0,
                    "total_duration_ms": round(t_total, 0),
                    "fallback": "text_match",
                },
            }

        # 云知声评测成功，转换结果格式
        uni_total = unisound_result.score
        uni_word_scores = {}
        uni_accuracy = uni_total
        uni_fluency = uni_total
        uni_integrity = uni_total
        for sent in unisound_result.sentences:
            uni_accuracy = sent.pronunciation if sent.pronunciation > 0 else uni_total
            uni_fluency = sent.fluency if sent.fluency > 0 else uni_total
            uni_integrity = sent.integrity if sent.integrity > 0 else uni_total
            for w in sent.words:
                uni_word_scores[w.text] = round(w.score * 10, 1)  # 云知声 0-10 转 0-100

        # 云知声分数是 0-10 制，转换为 0-100
        logger.info(
            f"[口语评测] 云知声评测完成: total={uni_total:.1f}, "
            f"accuracy={uni_accuracy:.1f}, fluency={uni_fluency:.1f}, "
            f"integrity={uni_integrity:.1f}, "
            f"words={uni_word_scores}, "
            f"耗时={t_total:.0f}ms"
        )

        return {
            "success": True,
            "data": {
                "total_score": round(uni_total * 10, 1),
                "accuracy_score": round(uni_accuracy * 10, 1),
                "fluency_score": round(uni_fluency * 10, 1),
                "integrity_score": round(uni_integrity * 10, 1),
                "word_scores": uni_word_scores,
                "category": category,
                "text": user_text,
                "audio_duration_s": round(pcm_duration, 2),
                "eval_duration_ms": round(t_total, 0),
                "total_duration_ms": round(t_total, 0),
                "engine": "unisound",
            },
        }

    finally:
        # 清理临时文件
        try:
            shutil.rmtree(tmp_dir, ignore_errors=True)
        except Exception:
            pass


# ============================================================
# 分块音频上传接口（方案D：RTC onRecordAudioFrame 实时流式上传）
# ============================================================
import base64
import threading
from pydantic import BaseModel

# 音频会话存储：session_id -> { pcm_path, sample_rate, lock, ... }
_audio_sessions: dict = {}
_audio_sessions_lock = threading.Lock()
_AUDIO_DIR = "/tmp/oral_audio"


class AudioChunkRequest(BaseModel):
    session_id: str
    utterance_id: Optional[int] = None
    pcm16_base64: str
    chunk_seq: Optional[int] = None
    chunk_ts_ms: Optional[int] = None
    sample_rate: int = 48000
    channels: int = 1
    reset: bool = False


class AudioFinalizeRequest(BaseModel):
    session_id: str
    utterance_id: Optional[int] = None
    user_text: Optional[str] = None
    task_id: Optional[str] = None
    language: str = "en"


def _get_audio_lock(session_id: str) -> threading.Lock:
    with _audio_sessions_lock:
        if session_id not in _audio_sessions:
            _audio_sessions[session_id] = {"lock": threading.Lock()}
        sess = _audio_sessions[session_id]
        if "lock" not in sess:
            sess["lock"] = threading.Lock()
        return sess["lock"]


def _save_eval_score_to_session(task_id: str, ref_text: str, score: float):
    """把评测分数写入 session.eval_scores，供总结时计算实际平均分（同一单词取最高分）"""
    if not task_id or not ref_text or score <= 0:
        return
    try:
        from app.routers.volc_rtc_ai import _active_sessions
        if task_id in _active_sessions:
            sess = _active_sessions[task_id]
            old_score = sess.eval_scores.get(ref_text, 0.0)
            if score > old_score:
                sess.eval_scores[ref_text] = score
                print(f"[流式音频] 评测分数已记录: '{ref_text}' = {score:.1f} (旧={old_score:.1f}, 取最高分, 共{len(sess.eval_scores)}个)")
            else:
                print(f"[流式音频] 评测分数未更新: '{ref_text}' = {score:.1f} < 已有最高分 {old_score:.1f}")
    except Exception as e:
        print(f"[流式音频] 记录评测分数失败: {e}")


@router.post("/api/oral/audio/chunk")
async def audio_chunk(req: AudioChunkRequest):
    """接收分块 PCM 音频数据，按 utterance 拼接保存"""
    try:
        raw = base64.b64decode(req.pcm16_base64, validate=True)
    except Exception as e:
        return {"ok": False, "error": f"base64_decode_failed: {e}"}

    if not raw:
        return {"ok": False, "error": "empty_audio"}

    audio_dir = os.path.join(_AUDIO_DIR, req.session_id)
    os.makedirs(audio_dir, exist_ok=True)

    if req.utterance_id is not None:
        pcm_filename = f"audio_{req.utterance_id}.pcm"
    else:
        pcm_filename = "audio.pcm"
    pcm_path = os.path.join(audio_dir, pcm_filename)

    lock = _get_audio_lock(req.session_id)
    with lock:
        do_reset = req.reset or (req.chunk_seq == 0)
        if do_reset:
            with open(pcm_path, "wb") as f:
                f.write(b"")

        with open(pcm_path, "ab") as f:
            f.write(raw)

        # 更新会话元数据
        with _audio_sessions_lock:
            sess = _audio_sessions.setdefault(req.session_id, {})
            sess["sample_rate"] = req.sample_rate
            sess["channels"] = req.channels
            sess["audio_dir"] = audio_dir
            if req.utterance_id is not None:
                utts = sess.setdefault("utterances", {})
                utts[str(req.utterance_id)] = {
                    "pcm_path": pcm_path,
                    "sample_rate": req.sample_rate,
                }

        try:
            total_bytes = os.path.getsize(pcm_path)
        except Exception:
            total_bytes = None

    return {
        "ok": True,
        "session_id": req.session_id,
        "bytes_written": len(raw),
        "total_bytes": total_bytes,
        "chunk_seq": req.chunk_seq,
        "utterance_id": req.utterance_id,
        "reset": do_reset,
    }


@router.post("/api/oral/audio/finalize")
async def audio_finalize(req: AudioFinalizeRequest):
    """
    结束一个 utterance 的音频上传，触发口语评测。
    将拼接好的 PCM 转为 WAV，调用云知声评测。
    """
    import struct as _st

    session_id = req.session_id
    utt_id = req.utterance_id

    # 找到 PCM 文件
    audio_dir = os.path.join(_AUDIO_DIR, session_id)
    if utt_id is not None:
        pcm_path = os.path.join(audio_dir, f"audio_{utt_id}.pcm")
    else:
        pcm_path = os.path.join(audio_dir, "audio.pcm")

    if not os.path.exists(pcm_path):
        return {"ok": False, "error": "pcm_file_not_found", "path": pcm_path}

    lock = _get_audio_lock(session_id)
    with lock:
        with open(pcm_path, "rb") as f:
            pcm_data = f.read()

    if len(pcm_data) < 320:
        return {"ok": False, "error": f"pcm_too_short: {len(pcm_data)} bytes"}

    # 获取采样率
    sample_rate = 48000
    with _audio_sessions_lock:
        sess = _audio_sessions.get(session_id, {})
        sample_rate = sess.get("sample_rate", 48000)

    # 诊断
    num_samples = len(pcm_data) // 2
    samples = _st.unpack(f'<{num_samples}h', pcm_data[:num_samples*2])
    peak = max(abs(s) for s in samples)
    rms = (sum(s*s for s in samples) / num_samples) ** 0.5
    duration = len(pcm_data) / (sample_rate * 2)
    print(f"[流式音频] finalize: {len(pcm_data)}B, {duration:.2f}s, sr={sample_rate}, peak={peak}, rms={rms:.0f}")

    # 如果是 48kHz，用 ffmpeg 重采样到 16kHz
    if sample_rate != 16000:
        print(f"[流式音频] 需要重采样: {sample_rate}Hz → 16000Hz")
        # 先写成 WAV
        tmp_wav = pcm_path + ".tmp.wav"
        tmp_pcm16k = pcm_path + ".16k.pcm"
        _br = sample_rate * 1 * 16 // 8
        _ba = 1 * 16 // 8
        _ds = len(pcm_data)
        _wh = _st.pack('<4sI4s4sIHHIIHH4sI', b'RIFF', 36+_ds, b'WAVE', b'fmt ', 16, 1, 1, sample_rate, _br, _ba, 16, b'data', _ds)
        with open(tmp_wav, "wb") as f:
            f.write(_wh + pcm_data)
        if _convert_to_pcm(tmp_wav, tmp_pcm16k):
            with open(tmp_pcm16k, "rb") as f:
                pcm_data = f.read()
            num_samples = len(pcm_data) // 2
            if num_samples > 0:
                samples = _st.unpack(f'<{num_samples}h', pcm_data[:num_samples*2])
                peak = max(abs(s) for s in samples)
                rms = (sum(s*s for s in samples) / num_samples) ** 0.5
            print(f"[流式音频] 重采样后: {len(pcm_data)}B, peak={peak}, rms={rms:.0f}")
        else:
            print(f"[流式音频] 重采样失败!")
            return {"ok": False, "error": "resample_failed"}
        # 清理临时文件
        for p in [tmp_wav, tmp_pcm16k]:
            try:
                os.remove(p)
            except Exception:
                pass

    # 保存调试音频
    try:
        _ds = len(pcm_data)
        _br = 16000 * 1 * 16 // 8
        _ba = 1 * 16 // 8
        _wh = _st.pack('<4sI4s4sIHHIIHH4sI', b'RIFF', 36+_ds, b'WAVE', b'fmt ', 16, 1, 1, 16000, _br, _ba, 16, b'data', _ds)
        with open("/tmp/debug_stream.wav", "wb") as f:
            f.write(_wh + pcm_data)
        print(f"[流式音频] 调试音频已保存: /tmp/debug_stream.wav ({44+_ds}B)")
    except Exception as e:
        print(f"[流式音频] 保存调试音频失败: {e}")

    # 云知声评测
    ref_text = (req.user_text or "").strip()
    if not ref_text:
        return {"ok": True, "score": None, "message": "no_text_to_evaluate", "peak": peak, "duration": round(duration, 2)}

    # 检查是否为中文
    chinese_chars = sum(1 for c in ref_text if '\u4e00' <= c <= '\u9fff')
    english_chars = sum(1 for c in ref_text if c.isascii() and c.isalpha())
    if chinese_chars > english_chars:
        print(f"[流式音频] 跳过非英文文本: '{ref_text}' (中文={chinese_chars}, 英文={english_chars})")
        return {"ok": True, "skipped": True, "message": "chinese_text_skipped"}

    # 从 session 获取评测参考文本（优先用教学单词列表中最匹配的）
    if req.task_id:
        try:
            from app.routers.volc_rtc_ai import _active_sessions
            if req.task_id in _active_sessions:
                sess = _active_sessions[req.task_id]
                best_ref = _find_best_match(ref_text, sess)
                if best_ref:
                    print(f"[流式音频] 参考文本匹配: '{ref_text}' → '{best_ref}'")
                    ref_text = best_ref
        except Exception as e:
            print(f"[流式音频] 获取教学单词失败: {e}")

    # 根据文本长度判断评测类型
    word_count = len(ref_text.split())
    category = "read_word" if word_count <= 2 else "read_sentence"

    # === 主引擎：讯飞 ISE ===
    try:
        from app.services.xfyun_ise_service import xfyun_ise_service
        print(f"[流式音频] 讯飞ISE评测: text='{ref_text}', category={category}, pcm={len(pcm_data)}B, peak={peak}")
        ise_result = await xfyun_ise_service.evaluate(
            audio_data=pcm_data,
            text=ref_text,
            category=category,
            language="en",
            audio_format="raw",
            sample_rate=16000,
        )
        if not ise_result.error and ise_result.total_score > 0:
            print(f"[流式音频] 讯飞ISE成功: total={ise_result.total_score:.1f}, acc={ise_result.accuracy_score:.1f}, flu={ise_result.fluency_score:.1f}, int={ise_result.integrity_score:.1f}")
            # 把评测分数写入 session，供总结时使用
            _save_eval_score_to_session(req.task_id, ref_text, ise_result.total_score)
            return {
                "ok": True,
                "score": round(ise_result.total_score, 1),
                "accuracy_score": round(ise_result.accuracy_score, 1),
                "fluency_score": round(ise_result.fluency_score, 1),
                "integrity_score": round(ise_result.integrity_score, 1),
                "word_scores": ise_result.word_scores,
                "engine": "xfyun_ise",
                "peak": peak,
                "duration": round(duration, 2),
            }
        else:
            print(f"[流式音频] 讯飞ISE失败: {ise_result.error}, 降级到云知声")
    except Exception as e:
        print(f"[流式音频] 讯飞ISE异常: {e}, 降级到云知声")

    # === 降级引擎：云知声 ===
    # 温和 AGC（云知声对低音量更敏感）
    pcm_for_uni = pcm_data
    if peak > 0 and peak < 2000:
        uni_target = 5000
        uni_gain = min(uni_target / peak, 15.0)
        try:
            import numpy as np
            arr = np.frombuffer(pcm_data, dtype=np.int16).copy()
            arr = np.clip(arr * uni_gain, -32768, 32767).astype(np.int16)
            pcm_for_uni = arr.tobytes()
            print(f"[流式音频] 云知声AGC: gain={uni_gain:.1f}x, peak: {peak}→{int(np.max(np.abs(arr)))}")
        except ImportError:
            pass

    try:
        from app.services.unisound_eval import unisound_client
        uni_mode = "A" if word_count <= 2 else "B"
        result = await unisound_client.evaluate_english_pcm(
            pcm_data=pcm_for_uni,
            text=ref_text,
            sample_rate=16000,
            mode=uni_mode,
        )
        if result.success and result.score > 0:
            print(f"[流式音频] 云知声评测成功: score={result.score}")
            _save_eval_score_to_session(req.task_id, ref_text, result.score)
            return {
                "ok": True,
                "score": result.score,
                "engine": "unisound",
                "peak": peak,
                "duration": round(duration, 2),
            }
        else:
            print(f"[流式音频] 云知声也失败，降级文本匹配")
    except Exception as e:
        print(f"[流式音频] 云知声异常: {e}")

    # === 最终降级：文本匹配 ===
    fallback = _text_match_score(ref_text, ref_text)
    return {
        "ok": True,
        "score": fallback.get("total_score", 0),
        "engine": "text_match",
        "peak": peak,
        "duration": round(duration, 2),
    }
