import sys
import os
import asyncio
import logging
import json
import requests
from typing import Dict, Any, List, Optional
import time

# 将 AIvoice-line1/src 加入路径
WORKFLOW_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "AIvoice-line1"))
sys.path.append(os.path.join(WORKFLOW_ROOT, "src"))

logger = logging.getLogger(__name__)

class WorkflowBridge:
    _instance = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(WorkflowBridge, cls).__new__(cls)
            cls._instance.initialized = False
        return cls._instance

    def initialize(self):
        if self.initialized:
            return
        
        try:
            # 导入工作流实例
            from graphs.graph import main_graph
            self.graph = main_graph
            self.initialized = True
            logger.info("✅ WorkflowBridge initialized successfully")
        except Exception as e:
            logger.error(f"❌ Failed to initialize WorkflowBridge: {e}")
            self.initialized = False

    async def generate_reply(
        self, 
        user_id: str, 
        text: str, 
        history: List[Dict[str, str]] = None,
        child_name: str = "小明",
        child_age: int = 10
    ) -> str:
        if not self.initialized:
            self.initialize()
            if not self.initialized:
                return "抱歉，我现在的思维模块（工作流）还在启动中，请稍后再试。"

        try:
            # 注入当前时间与位置上下文，支持日常询问
            from datetime import datetime
            now = datetime.now()
            weekdays = ["星期一", "星期二", "星期三", "星期四", "星期五", "星期六", "星期日"]
            current_time_info = (
                f"当前时间：{now.strftime('%Y-%m-%d %H:%M:%S')}\n"
                f"今天是：{weekdays[now.weekday()]}\n"
                f"当前位置：浙江省杭州市（预设）"
            )

            # 构造输入
            # 根据 AIvoice-line1/src/graphs/state.py 的 GraphInput 定义
            payload = {
                "child_id": user_id,
                "child_name": child_name,
                "child_age": child_age,
                "scenario_type": "general",
                "child_interests": ["编程", "阅读"],
                "trigger_type": "conversation",
                "user_input_text": f"系统上下文：\n{current_time_info}\n\n用户说：{text}",
                "homework_list": []
            }

            # 优先使用 Coze /run API Token
            coze_run_url = os.getenv("COZE_RUN_BASE_URL", "").strip()
            coze_run_token = os.getenv("COZE_RUN_API_TOKEN", "").strip()
            if coze_run_url and coze_run_token and coze_run_token != "your_coze_api_token":
                headers = {
                    "Authorization": f"Bearer {coze_run_token}",
                    "Content-Type": "application/json",
                }
                response = requests.post(coze_run_url, headers=headers, json=payload, timeout=30)
                if not response.ok:
                    logger.error(
                        "❌ Coze /run failed: status=%s, body=%s",
                        response.status_code,
                        response.text,
                    )
                    response.raise_for_status()

                result = response.json()
                print(f"✅ Coze /run success: status={response.status_code}")
                try:
                    if isinstance(result, dict):
                        print(f"✅ Coze /run result keys={list(result.keys())}")
                        print(f"✅ Coze /run result={json.dumps(result, ensure_ascii=False)[:1000]}")
                    else:
                        print(f"✅ Coze /run result type={type(result)}")
                except Exception:
                    pass

                def _extract_text(value):
                    if isinstance(value, str):
                        return value.strip()
                    if isinstance(value, dict):
                        for key in ("quick_response", "followup_question", "ai_response"):
                            if key in value and isinstance(value.get(key), str):
                                return value.get(key, "").strip()
                        for key in (
                            "ai_response",
                            "output_text",
                            "output",
                            "result",
                            "text",
                            "message",
                            "content",
                        ):
                            if key in value:
                                nested = _extract_text(value.get(key))
                                if nested:
                                    return nested
                        for key in ("data", "output_data", "result_data"):
                            if key in value:
                                nested = _extract_text(value.get(key))
                                if nested:
                                    return nested
                        if isinstance(value.get("outputs"), list):
                            for item in value.get("outputs"):
                                nested = _extract_text(item)
                                if nested:
                                    return nested
                    if isinstance(value, list):
                        for item in value:
                            nested = _extract_text(item)
                            if nested:
                                return nested
                    return ""

                def _extract_combo(value):
                    if not isinstance(value, dict):
                        return ""
                    crisis = bool(value.get("crisis_detected"))
                    quick = (value.get("quick_response") or "").strip()
                    followup = (value.get("followup_question") or "").strip()
                    ai_response = (value.get("ai_response") or "").strip()
                    if crisis:
                        return quick or ai_response
                    if quick and followup:
                        return f"{quick} {followup}".strip()
                    if quick:
                        return quick
                    if ai_response:
                        return ai_response
                    return ""

                reply = ""
                if isinstance(result, dict):
                    data = result.get("data") if isinstance(result.get("data"), dict) else None
                    reply = _extract_combo(data or result)
                if not reply:
                    reply = _extract_text(result)
                if not reply:
                    print(f"DEBUG: Coze /run empty reply, result={str(result)[:1000]}")
                print(f"✅ Coze /run reply len={len(reply)}")
                return reply

            # 未配置 API Token 时回退到本地 LangGraph
            from langchain_core.runnables import RunnableConfig
            from coze_coding_utils.runtime_ctx.context import new_context

            ctx = new_context("rtc_workflow_call")
            config = RunnableConfig(configurable={"thread_id": f"rtc_{user_id}"})

            result = await self.graph.ainvoke(payload, config=config, context=ctx)

            # 根据 GraphOutput 定义，输出在 ai_response
            reply = result.get("ai_response", "")
            return reply
            
        except Exception as e:
            logger.error(f"❌ Workflow execution error: {e}")
            import traceback
            logger.error(traceback.format_exc())
            return "抱歉，我的思维工作流出了一点小问题，我们可以换个话题吗？"

workflow_bridge = WorkflowBridge()
