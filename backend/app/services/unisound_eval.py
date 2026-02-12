"""
云知声口语评测 API 封装

功能：
- 英语口语评测
- 中文口语评测
- 音素级别评分和时间对齐
"""

import httpx
import hashlib
import base64
import time
import json
import os
import uuid
import io
from typing import Optional, List, Dict, Any
from dataclasses import dataclass, field
from enum import Enum
from pydub import AudioSegment


class UnisoundSettings:
    """云知声配置"""
    UNISOUND_APPKEY: str = os.getenv("UNISOUND_APPKEY", "")
    UNISOUND_APPSECRET: str = os.getenv("UNISOUND_APPSECRET", "")
    UNISOUND_EN_EVAL_URL: str = os.getenv("UNISOUND_EN_EVAL_URL", "https://edu.hivoice.cn/eval")
    UNISOUND_CN_EVAL_URL: str = os.getenv("UNISOUND_CN_EVAL_URL", "https://cn-edu.hivoice.cn/eval")


settings = UnisoundSettings()


@dataclass
class PhonemeResult:
    """音素评测结果"""
    phoneme: str           # 音素文本 (如 "s", "m", "ɑː")
    score: float           # 音素得分 (0-10)
    begin: float           # 开始时间 (秒)
    end: float             # 结束时间 (秒)
    volume: float = 0.0    # 音量


@dataclass
class WordResult:
    """单词评测结果"""
    text: str                          # 单词文本
    phonetic: str                      # 音标
    score: float                       # 单词得分
    begin: float                       # 开始时间
    end: float                         # 结束时间
    stress: int = 0                    # 重音位置
    phonemes: List[PhonemeResult] = field(default_factory=list)  # 音素列表


@dataclass
class SentenceResult:
    """句子评测结果"""
    sample: str                        # 参考文本
    usertext: str                      # 用户实际说的
    score: float                       # 句子总分
    fluency: float                     # 流利度
    integrity: float                   # 完整度
    pronunciation: float               # 发音准确度
    begin: float                       # 开始时间
    end: float                         # 结束时间
    words: List[WordResult] = field(default_factory=list)  # 单词列表


@dataclass
class EvalResult:
    """评测结果"""
    success: bool                      # 是否成功
    score: float                       # 总分 (0-100)
    eval_type: str                     # 评测类型
    sentences: List[SentenceResult] = field(default_factory=list)  # 句子列表
    error_message: str = ""            # 错误信息
    raw_response: Dict[str, Any] = field(default_factory=dict)  # 原始响应


class UnisoundEvalClient:
    """云知声口语评测客户端"""
    
    def __init__(self):
        # 云知声 FAQ：appkey 传参时需要用 appkey@secret 格式
        # 否则 API 返回 HTTP 200 但 score=0（认证不完整）
        appkey = settings.UNISOUND_APPKEY
        secret = settings.UNISOUND_APPSECRET
        if secret:
            self.appkey = f"{appkey}@{secret}"
        else:
            self.appkey = appkey
        self.en_url = settings.UNISOUND_EN_EVAL_URL
        self.cn_url = settings.UNISOUND_CN_EVAL_URL
    
    async def evaluate_english(
        self,
        audio_data: bytes,
        text: str,
        audio_format: str = "wav",
        mode: str = "A",
        device_id: str = "user"
    ) -> EvalResult:
        """
        英语口语评测
        
        Args:
            audio_data: 音频数据 (bytes)
            text: 参考文本
            audio_format: 音频格式 (wav/mp3/opus/amrnb 等)
            mode: 评测模式 (A=单词, B=句子, C=段落)
            device_id: 用户设备 ID
            
        Returns:
            EvalResult: 评测结果
        """
        return await self._evaluate(
            url=f"{self.en_url}/{audio_format}",
            audio_data=audio_data,
            text=text,
            mode=mode,
            device_id=device_id,
            engine_type=None  # 英语不需要指定
        )

    async def evaluate_english_pcm(
        self,
        pcm_data: bytes,
        text: str,
        sample_rate: int = 16000,
        mode: str = "A",
        device_id: str = "user"
    ) -> EvalResult:
        """
        英语口语评测（直接接收 PCM 数据）
        
        Args:
            pcm_data: 原始 PCM 数据 (16bit mono)
            text: 参考文本
            sample_rate: 采样率
            mode: 评测模式 (A=单词, B=句子, C=段落)
            device_id: 用户设备 ID
        """
        # 云知声文档：wav和pcm请求地址的后缀均为 pcm
        # PCM 需要加 WAV 头（包含采样率等元信息），否则云知声无法解码
        wav_data = self._pcm_to_wav(pcm_data, sample_rate)
        return await self._evaluate(
            url=f"{self.en_url}/pcm",
            audio_data=wav_data,
            text=text,
            mode=mode,
            device_id=device_id,
            engine_type=None,
            is_pcm=True,
            content_type="audio/wav"
        )

    @staticmethod
    def _pcm_to_wav(pcm_data: bytes, sample_rate: int = 16000, channels: int = 1, bits: int = 16) -> bytes:
        """给 PCM 数据加上 WAV 头"""
        import struct
        data_size = len(pcm_data)
        byte_rate = sample_rate * channels * bits // 8
        block_align = channels * bits // 8
        header = struct.pack('<4sI4s4sIHHIIHH4sI',
            b'RIFF', 36 + data_size, b'WAVE',
            b'fmt ', 16, 1, channels, sample_rate, byte_rate, block_align, bits,
            b'data', data_size)
        return header + pcm_data
    
    async def evaluate_chinese(
        self,
        audio_data: bytes,
        text: str,
        audio_format: str = "wav",
        mode: str = "B",
        device_id: str = "user"
    ) -> EvalResult:
        """
        中文口语评测
        
        Args:
            audio_data: 音频数据 (bytes)
            text: 参考文本
            audio_format: 音频格式
            mode: 评测模式
            device_id: 用户设备 ID
            
        Returns:
            EvalResult: 评测结果
        """
        return await self._evaluate(
            url=f"{self.cn_url}/{audio_format}",
            audio_data=audio_data,
            text=text,
            mode=mode,
            device_id=device_id,
            engine_type="oral.zh_CH"
        )
    
    async def _evaluate(
        self,
        url: str,
        audio_data: bytes,
        text: str,
        mode: str,
        device_id: str,
        engine_type: Optional[str] = None,
        is_pcm: bool = False,
        content_type: str = "audio/wav"
    ) -> EvalResult:
        """执行评测请求"""
        session_id = str(uuid.uuid4())
        
        if not is_pcm:
            # 音频格式转换：M4A/AAC -> WAV (16kHz 单声道)
            try:
                print(f"🔄 [Unisound] Converting audio format to WAV (16kHz mono)")
                print(f"🔄 [Unisound] Original audio size: {len(audio_data)} bytes")
                
                # 尝试自动检测格式
                fmt = None
                if audio_data[:4] == b'RIFF':
                    fmt = "wav"
                elif audio_data[:3] == b'ID3' or audio_data[:2] == b'\xff\xfb':
                    fmt = "mp3"
                else:
                    fmt = "m4a"
                
                audio = AudioSegment.from_file(io.BytesIO(audio_data), format=fmt)
                audio = audio.set_frame_rate(16000).set_channels(1).set_sample_width(2)
                
                wav_buffer = io.BytesIO()
                audio.export(wav_buffer, format="wav", parameters=["-acodec", "pcm_s16le"])
                audio_data = wav_buffer.getvalue()
                content_type = "audio/wav"
                
                print(f"✅ [Unisound] Converted to WAV: {len(audio_data)} bytes, {len(audio)}ms")
                
            except Exception as e:
                print(f"⚠️ [Unisound] Audio conversion failed: {e}")
                print(f"⚠️ [Unisound] Will try to use original audio")
                import traceback
                traceback.print_exc()
        else:
            print(f"✅ [Unisound] Using raw PCM data: {len(audio_data)} bytes, content_type={content_type}")
        
        # 根据 content_type 设置文件名和 MIME
        if content_type == "audio/pcm":
            voice_filename = "audio.pcm"
        else:
            voice_filename = "audio.wav"
        
        headers = {
            "appkey": self.appkey,
            "session-id": session_id,
            "device-id": device_id,
        }
        
        if engine_type:
            headers["X-EngineType"] = engine_type
        
        files = {
            "text": (None, text),
            "mode": (None, mode),
            "voice": (voice_filename, audio_data, content_type)
        }
        
        try:
            print(f"🔍 [Unisound] Calling API: {url}")
            print(f"🔍 [Unisound] Headers: {headers}")
            print(f"🔍 [Unisound] Text: {text}, Mode: {mode}, Audio size: {len(audio_data)} bytes")
            
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.post(
                    url,
                    headers=headers,
                    files=files
                )
                
                print(f"🔍 [Unisound] Response status: {response.status_code}")
                print(f"🔍 [Unisound] Response body: {response.text[:500]}")
                
                if response.status_code != 200:
                    return EvalResult(
                        success=False,
                        score=0.0,
                        eval_type="error",
                        error_message=f"HTTP {response.status_code}: {response.text}"
                    )
                
                data = response.json()
                return self._parse_result(data)
                
        except Exception as e:
            return EvalResult(
                success=False,
                score=0.0,
                eval_type="error",
                error_message=str(e)
            )
    
    def _parse_result(self, data: Dict[str, Any]) -> EvalResult:
        """解析评测结果"""
        try:
            sentences = []
            
            for line in data.get("lines", []):
                words = []
                
                for word_data in line.get("words", []):
                    phonemes = []
                    
                    for subword in word_data.get("subwords", []):
                        phonemes.append(PhonemeResult(
                            phoneme=subword.get("subtext", ""),
                            score=subword.get("score", 0.0),
                            begin=subword.get("begin", 0.0),
                            end=subword.get("end", 0.0),
                            volume=subword.get("volume", 0.0)
                        ))
                    
                    words.append(WordResult(
                        text=word_data.get("text", ""),
                        phonetic=word_data.get("phonetic", ""),
                        score=word_data.get("score", 0.0),
                        begin=word_data.get("begin", 0.0),
                        end=word_data.get("end", 0.0),
                        stress=word_data.get("StressOfWord", 0),
                        phonemes=phonemes
                    ))
                
                sentences.append(SentenceResult(
                    sample=line.get("sample", ""),
                    usertext=line.get("usertext", ""),
                    score=line.get("score", 0.0),
                    fluency=line.get("fluency", 0.0),
                    integrity=line.get("integrity", 0.0),
                    pronunciation=line.get("pronunciation", 0.0),
                    begin=line.get("begin", 0.0),
                    end=line.get("end", 0.0),
                    words=words
                ))
            
            return EvalResult(
                success=True,
                score=data.get("score", 0.0),
                eval_type=data.get("EvalType", "general"),
                sentences=sentences,
                raw_response=data
            )
            
        except Exception as e:
            return EvalResult(
                success=False,
                score=0.0,
                eval_type="error",
                error_message=f"Parse error: {e}",
                raw_response=data
            )
    
    def format_feedback(self, result: EvalResult) -> str:
        """
        格式化评测反馈，生成用户友好的文本
        
        Args:
            result: 评测结果
            
        Returns:
            str: 格式化的反馈文本
        """
        if not result.success:
            return f"评测失败: {result.error_message}"
        
        feedback_parts = []
        
        # 总分
        score_emoji = "🌟" if result.score >= 80 else "👍" if result.score >= 60 else "💪"
        feedback_parts.append(f"{score_emoji} 总分: {result.score:.1f}分")
        
        for sentence in result.sentences:
            # 各维度得分
            feedback_parts.append(f"📊 发音: {sentence.pronunciation:.1f} | 流利: {sentence.fluency:.1f} | 完整: {sentence.integrity:.1f}")
            
            # 找出发音问题
            weak_phonemes = []
            for word in sentence.words:
                for phoneme in word.phonemes:
                    if phoneme.score < 7.0:  # 低于 7 分的音素
                        weak_phonemes.append({
                            "word": word.text,
                            "phoneme": phoneme.phoneme,
                            "score": phoneme.score
                        })
            
            if weak_phonemes:
                feedback_parts.append("⚠️ 需要注意的发音:")
                for wp in weak_phonemes[:3]:  # 最多显示 3 个
                    feedback_parts.append(f"  - '{wp['word']}' 中的 /{wp['phoneme']}/ (得分: {wp['score']:.1f})")
        
        return "\n".join(feedback_parts)
    
    def get_weak_phonemes(self, result: EvalResult, threshold: float = 7.0) -> List[Dict[str, Any]]:
        """
        获取发音较弱的音素列表
        
        Args:
            result: 评测结果
            threshold: 分数阈值，低于此分数视为弱项
            
        Returns:
            List[Dict]: 弱项音素列表
        """
        weak_phonemes = []
        
        for sentence in result.sentences:
            for word in sentence.words:
                for phoneme in word.phonemes:
                    if phoneme.score < threshold:
                        weak_phonemes.append({
                            "word": word.text,
                            "phonetic": word.phonetic,
                            "phoneme": phoneme.phoneme,
                            "score": phoneme.score,
                            "begin": phoneme.begin,
                            "end": phoneme.end
                        })
        
        # 按分数排序，最弱的在前
        weak_phonemes.sort(key=lambda x: x["score"])
        
        return weak_phonemes


# 全局实例
unisound_client = UnisoundEvalClient()
