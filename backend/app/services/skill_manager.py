import httpx
import logging
import os
import json
import time
import re
from typing import Dict, Any, List, Optional, AsyncGenerator
from app.config import settings

logger = logging.getLogger(__name__)

class SkillManager:
    """Skill 调度器 - 负责本地工作流逻辑的分发与执行"""
    
    def __init__(self):
        # 本地工作流暴露在 8081 端口
        self.base_url = os.getenv("LOCAL_WORKFLOW_URL", "http://127.0.0.1:8081").rstrip("/")
        if self.base_url.endswith("/run"):
            self.base_url = self.base_url[:-4]
        self.run_url = f"{self.base_url}/run"
        self.stream_url = f"{self.base_url}/stream_run"
        self.timeout = 30.0

    async def run_local_workflow(
        self, 
        user_id: str, 
        text: str, 
        history: List[Dict[str, str]] = None,
        context: Dict[str, Any] = None
    ) -> str:
        """同步调用本地 8081 端口的工作流服务（原有逻辑保持兼容）"""
        payload = {
            "child_id": user_id,
            "child_name": "用户",
            "child_age": 10,
            "trigger_type": "voice",
            "user_input_text": text,
            "conversation_history": history or [],
            "history": history or [],
            "scenario_type": "general",
            "context": context or {}
        }
        
        t0 = time.perf_counter()
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.post(self.run_url, json=payload)
                response.raise_for_status()
                result = response.json()
                
                elapsed = (time.perf_counter() - t0) * 1000
                logger.info(f"✅ Local workflow success: {elapsed:.0f}ms")
                return self._extract_reply(result)
        except Exception as e:
            logger.error(f"❌ Local workflow failed (8081): {e}")
            return ""

    async def run_local_workflow_stream(
        self,
        user_id: str,
        text: str,
        history: List[Dict[str, str]] = None,
        context: Dict[str, Any] = None,
        app_mode: Optional[str] = None  # 新增 app_mode 参数
    ) -> AsyncGenerator[str, None]:
        """流式调用本地 8081 端口的工作流服务，按句产出文本"""
        payload = {
            "child_id": user_id,
            "child_name": "用户",
            "child_age": 10,
            "trigger_type": "voice",
            "user_input_text": text,
            "conversation_history": history or [],
            "history": history or [],
            "scenario_type": "general",
            "context": context or {},
            "app_mode": app_mode  # 传递 app_mode
        }

        sentence_delimiters = re.compile(r'([。！？…\n]+|[，,]\s*)') # 增加逗号作为切分点，但需谨慎
        current_sentence = ""
        last_yield_at = time.perf_counter()
        # 优化流式缓冲策略
        chunk_soft_limit = 25  # 增加缓冲区大小
        chunk_soft_max_wait_s = 1.0 # 增加等待时间，避免切碎短语
        min_emit_length = 5    # 最小输出长度，避免输出 "下午" 这种极短词
        
        try:
            async with httpx.AsyncClient(timeout=60.0) as client:
                async with client.stream("POST", self.stream_url, json=payload) as response:
                    if not response.is_success:
                        logger.error(f"❌ Stream request failed: {response.status_code}")
                        return

                    async for line in response.aiter_lines():
                        # ... (省略原有代码) ...
                        if not line: continue
                        if line.startswith("event:"): continue
                        if not line.startswith("data:"): continue
                        
                        try:
                            data_str = line[5:].strip()
                            if data_str == "[DONE]" or not data_str: continue
                            
                            data = json.loads(data_str)
                            if data.get("status") == "completed": break
                            
                            chunk = data.get("content") or data.get("text") or ""
                            if not chunk and data.get("ai_response"):
                                chunk = data.get("ai_response")
                            if isinstance(chunk, dict):
                                chunk = chunk.get("content") or chunk.get("text") or ""
                            
                            if chunk:
                                current_sentence += chunk
                                # 实时切割句子
                                # 只有当缓冲区足够长，或者包含明确标点时才切分
                                parts = sentence_delimiters.split(current_sentence)
                                
                                # 如果找到了标点符号
                                if len(parts) > 1:
                                    # 必须确保前面有内容，不能只是标点
                                    for i in range(0, len(parts) - 1, 2):
                                        segment = parts[i]
                                        delimiter = parts[i+1]
                                        full_s = segment + delimiter
                                        if full_s.strip():
                                            yield full_s.strip()
                                    current_sentence = parts[-1]
                                    last_yield_at = time.perf_counter()

                                # 若一直没有结束符，则按时间/长度兜底输出
                                now_t = time.perf_counter()
                                if current_sentence.strip():
                                    # 只有当累积长度超过 min_emit_length 时，才考虑软超时输出
                                    # 这样可以防止 "下午" (2字) 被强制吐出
                                    is_long_enough = len(current_sentence) >= chunk_soft_limit
                                    is_timeout = (now_t - last_yield_at) >= chunk_soft_max_wait_s
                                    is_valid_fragment = len(current_sentence) >= min_emit_length
                                    
                                    if is_long_enough or (is_timeout and is_valid_fragment):
                                        yield current_sentence.strip()
                                        current_sentence = ""
                                        last_yield_at = now_t
                                    
                        except json.JSONDecodeError:
                            continue
                        except Exception as e:
                            logger.warning(f"Error parsing stream chunk: {e}")
                            continue
            
            # 处理末尾未闭合的句子
            if current_sentence.strip():
                yield current_sentence.strip()
                
        except Exception as e:
            logger.error(f"❌ Local stream workflow failed: {e}")

    def _extract_reply(self, result: Any) -> str:
        if isinstance(result, str):
            return result
        if isinstance(result, dict):
            for key in ("ai_response", "reply", "output", "text", "message"):
                if key in result and result[key]:
                    return str(result[key]).strip()
            if "data" in result and isinstance(result["data"], dict):
                return self._extract_reply(result["data"])
        return ""

skill_manager = SkillManager()
