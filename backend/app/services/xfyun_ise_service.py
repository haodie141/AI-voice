"""
讯飞语音评测（流式版）WebSocket 服务

基于讯飞开放平台 ISE API，通过 WebSocket 流式传输 PCM 音频进行发音评测。
支持英文单词（read_word）和句子（read_sentence）评测。

文档：https://www.xfyun.cn/doc/Ise/IseAPI.html
"""

import os
import json
import time
import base64
import hashlib
import hmac
import asyncio
import logging
from datetime import datetime
from urllib.parse import urlencode, quote
from typing import Optional, Dict, Any
from dataclasses import dataclass, field

import websockets

logger = logging.getLogger(__name__)


@dataclass
class IseResult:
    """语音评测结果"""
    total_score: float = 0.0          # 总分 (0-100)
    accuracy_score: float = 0.0       # 准确度
    fluency_score: float = 0.0        # 流利度
    integrity_score: float = 0.0      # 完整度
    word_scores: Dict[str, float] = field(default_factory=dict)  # 每个单词的得分
    raw_xml: str = ""                 # 原始 XML 结果
    error: str = ""                   # 错误信息
    duration_ms: float = 0.0          # 评测耗时（毫秒）


class XfyunIseService:
    """讯飞语音评测服务"""

    def __init__(self):
        self.app_id = os.getenv("XFYUN_ISE_APPID", "")
        self.api_key = os.getenv("XFYUN_ISE_API_KEY", "")
        self.api_secret = os.getenv("XFYUN_ISE_API_SECRET", "")
        self.base_url = os.getenv("XFYUN_ISE_URL", "wss://ise-api.xfyun.cn/v2/open-ise")

        if not all([self.app_id, self.api_key, self.api_secret]):
            logger.warning("讯飞 ISE 配置不完整，语音评测功能不可用")

    def _build_auth_url(self) -> str:
        """构建鉴权 URL"""
        # 生成 RFC1123 格式的时间戳
        now = datetime.utcnow()
        date = now.strftime("%a, %d %b %Y %H:%M:%S GMT")

        # 解析 host
        from urllib.parse import urlparse
        parsed = urlparse(self.base_url)
        host = parsed.hostname

        # 构建签名原文
        signature_origin = f"host: {host}\ndate: {date}\nGET {parsed.path} HTTP/1.1"

        # HMAC-SHA256 签名
        signature_sha = hmac.new(
            self.api_secret.encode("utf-8"),
            signature_origin.encode("utf-8"),
            digestmod=hashlib.sha256
        ).digest()
        signature = base64.b64encode(signature_sha).decode("utf-8")

        # 构建 authorization
        authorization_origin = (
            f'api_key="{self.api_key}", '
            f'algorithm="hmac-sha256", '
            f'headers="host date request-line", '
            f'signature="{signature}"'
        )
        authorization = base64.b64encode(authorization_origin.encode("utf-8")).decode("utf-8")

        # 构建最终 URL
        params = {
            "authorization": authorization,
            "date": date,
            "host": host,
        }
        url = f"{self.base_url}?{urlencode(params)}"
        return url

    def _build_text_param(self, text: str, category: str) -> str:
        """
        构建评测试题文本

        讯飞官方文档格式（[word]/[content] 后必须跟空格）：
        - read_word:     "[word] apple banana"
        - read_sentence: "[content] This is an example."

        Args:
            text: 要评测的文本
            category: 评测类型 (read_word / read_sentence)
        """
        if category == "read_word":
            result = f"[word] {text}"
        elif category == "read_sentence":
            result = f"[content] {text}"
        else:
            result = f"[content] {text}"
        print(f"[讯飞ISE] text_param='{result}'")
        return result

    async def evaluate(
        self,
        audio_data: bytes,
        text: str,
        category: str = "read_word",
        language: str = "en",
        audio_format: str = "raw",
        sample_rate: int = 16000,
    ) -> IseResult:
        """
        执行语音评测

        Args:
            audio_data: PCM 音频数据（16kHz, 16bit, mono）
            text: 参考文本（要评测的单词或句子）
            category: 评测类型
                - read_word: 单词朗读
                - read_sentence: 句子朗读
            language: 语言
                - en: 英文
                - zh: 中文
            audio_format: 音频格式
                - raw: PCM
                - lame: MP3
            sample_rate: 采样率

        Returns:
            IseResult: 评测结果
        """
        print(f"[讯飞ISE v3] evaluate called: text='{text}', category={category}, language={language}, audio_len={len(audio_data)}")
        if not all([self.app_id, self.api_key, self.api_secret]):
            return IseResult(error="讯飞 ISE 配置不完整")

        t_start = time.perf_counter()
        result = IseResult()

        try:
            url = self._build_auth_url()
            text_param = self._build_text_param(text, category)

            # 语言和评测引擎
            ent = "en_vip" if language == "en" else "cn_vip"

            async with websockets.connect(url) as ws:
                # 1. 发送参数（第一帧，status=0）— 与官方示例完全一致
                first_frame = {
                    "common": {"app_id": self.app_id},
                    "business": {
                        "aue": audio_format,
                        "auf": "audio/L16;rate=16000",
                        "category": category,
                        "cmd": "ssb",
                        "ent": ent,
                        "sub": "ise",
                        "text": text_param,
                        "ttp_skip": True,
                    },
                    "data": {"status": 0},
                }
                frame_json = json.dumps(first_frame, ensure_ascii=False)
                print(f"[讯飞ISE] 发送参数帧: {frame_json[:500]}")
                await ws.send(frame_json)

                # 2. 分帧发送音频数据（已录制文件，无需模拟实时间隔）
                frame_size = 1280  # 每帧 1280 字节（40ms @ 16kHz 16bit mono）
                offset = 0
                total_len = len(audio_data)
                frame_count = 0

                while offset < total_len:
                    end = min(offset + frame_size, total_len)
                    chunk = audio_data[offset:end]
                    is_last = (end >= total_len)

                    audio_frame = {
                        "business": {
                            "cmd": "auw",
                            "aus": 4 if is_last else 1,
                        },
                        "data": {
                            "status": 2 if is_last else 1,
                            "data": base64.b64encode(chunk).decode("utf-8"),
                        },
                    }
                    await ws.send(json.dumps(audio_frame))
                    offset = end
                    frame_count += 1

                    # 适当让出事件循环，但不做长时间等待
                    if frame_count % 10 == 0 and not is_last:
                        await asyncio.sleep(0.01)

                logger.info(f"[讯飞ISE] 音频发送完毕: {total_len} bytes, {total_len / (sample_rate * 2):.2f}s, {frame_count} frames")

                # 3. 接收评测结果
                while True:
                    try:
                        response = await asyncio.wait_for(ws.recv(), timeout=10.0)
                        resp_data = json.loads(response)

                        code = resp_data.get("code", -1)
                        if code != 0:
                            msg = resp_data.get("message", "未知错误")
                            result.error = f"讯飞ISE错误: code={code}, message={msg}"
                            logger.error(f"[讯飞ISE] {result.error}")
                            break

                        data = resp_data.get("data", {})
                        status = data.get("status", -1)

                        # 解析评测结果
                        if data.get("data"):
                            xml_data = base64.b64decode(data["data"]).decode("utf-8")
                            result.raw_xml = xml_data
                            print(f"[讯飞ISE] 原始XML(前500): {xml_data[:500]}")
                            self._parse_xml_result(result, xml_data)
                            print(f"[讯飞ISE] 解析结果: total={result.total_score:.1f}, acc={result.accuracy_score:.1f}, flu={result.fluency_score:.1f}, int={result.integrity_score:.1f}")

                        if status == 2:
                            # 评测完成
                            break

                    except asyncio.TimeoutError:
                        result.error = "评测超时（10秒）"
                        logger.error(f"[讯飞ISE] {result.error}")
                        break

        except Exception as e:
            result.error = f"评测异常: {str(e)}"
            logger.error(f"[讯飞ISE] {result.error}", exc_info=True)

        t_end = time.perf_counter()
        result.duration_ms = (t_end - t_start) * 1000
        logger.info(f"[讯飞ISE] 评测耗时: {result.duration_ms:.0f}ms")

        return result

    def _parse_xml_result(self, result: IseResult, xml_data: str):
        """解析讯飞返回的 XML 评测结果"""
        try:
            import xml.etree.ElementTree as ET
            root = ET.fromstring(xml_data)

            # 解析总分 — rec_paper 下的节点才有分数属性
            score_node = (
                root.find(".//rec_paper/read_word") or
                root.find(".//rec_paper/read_sentence") or
                root.find(".//rec_paper/read_chapter")
            )
            # fallback: 遍历所有同名节点，找有 total_score 属性的
            if score_node is None or not score_node.get("total_score"):
                for tag in ["read_word", "read_sentence", "read_chapter"]:
                    for elem in root.iter(tag):
                        if elem.get("total_score") and float(elem.get("total_score", "0")) > 0:
                            score_node = elem
                            break
                    if score_node is not None and score_node.get("total_score"):
                        break
            if score_node is not None:
                result.total_score = float(score_node.get("total_score", "0"))
                result.accuracy_score = float(score_node.get("accuracy_score", "0"))
                result.fluency_score = float(score_node.get("fluency_score", "0"))
                result.integrity_score = float(score_node.get("integrity_score", "0"))

                # read_word 模式返回 5 分制，归一化为百分制
                # 判断依据：total_score <= 5 且不为 0（read_sentence/read_chapter 返回百分制）
                if result.total_score > 0 and result.total_score <= 5.0:
                    scale = 20.0
                    result.total_score = min(result.total_score * scale, 100.0)
                    result.accuracy_score = min(result.accuracy_score * scale, 100.0)
                    result.fluency_score = min(result.fluency_score * scale, 100.0)
                    result.integrity_score = min(result.integrity_score * scale, 100.0)

            # 解析单词级别得分
            is_five_scale = (result.total_score > 0 and result.total_score <= 100.0)
            for word_elem in root.iter("word"):
                word_text = word_elem.get("content", "")
                word_score = float(word_elem.get("total_score", "0"))
                if word_text:
                    # 单词级别也可能是 5 分制
                    if word_score > 0 and word_score <= 5.0 and score_node is not None and float(score_node.get("total_score", "0")) <= 5.0:
                        word_score = min(word_score * 20.0, 100.0)
                    result.word_scores[word_text] = word_score

        except Exception as e:
            logger.warning(f"[讯飞ISE] XML 解析失败: {e}")
            # 尝试简单的正则提取
            import re
            total_match = re.search(r'total_score="([\d.]+)"', xml_data)
            if total_match:
                result.total_score = float(total_match.group(1))
            accuracy_match = re.search(r'accuracy_score="([\d.]+)"', xml_data)
            if accuracy_match:
                result.accuracy_score = float(accuracy_match.group(1))
            fluency_match = re.search(r'fluency_score="([\d.]+)"', xml_data)
            if fluency_match:
                result.fluency_score = float(fluency_match.group(1))
            integrity_match = re.search(r'integrity_score="([\d.]+)"', xml_data)
            if integrity_match:
                result.integrity_score = float(integrity_match.group(1))
            # 正则 fallback 也做 5 分制归一化
            if result.total_score > 0 and result.total_score <= 5.0:
                result.total_score = min(result.total_score * 20.0, 100.0)
                result.accuracy_score = min(result.accuracy_score * 20.0, 100.0)
                result.fluency_score = min(result.fluency_score * 20.0, 100.0)
                result.integrity_score = min(result.integrity_score * 20.0, 100.0)


# 单例
xfyun_ise_service = XfyunIseService()
