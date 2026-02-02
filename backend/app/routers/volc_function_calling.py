"""
Function Calling 回调处理
处理火山方舟的 Function Calling 回调消息
"""
import json
import httpx
from fastapi import APIRouter, Request, HTTPException
from typing import Dict, Any

router = APIRouter(prefix="/api/volc/fc", tags=["volc_function_calling"])



async def process_function_calling_event(message: Dict[str, Any], context: Dict[str, Any] = None):
    """
    处理 Function Calling 事件核心逻辑
    :param message: 解析后的消息体
    :param context: 上下文信息（包含 app_id, room_id, task_id 等）
    """
    try:
        context = context or {}
        message_type = message.get("Type")
        
        # 兼容 S2S 事件格式：如果直接包含 tool_calls 字段，视为 tool_calls 类型
        if not message_type and "tool_calls" in message:
            message_type = "tool_calls"

        if message_type == "information":
            # 函数调用通知
            function_name = message.get("function")
            tool_call_id = message.get("tool_call_id")
            print(f"📢 [函数调用通知] 函数: {function_name}, ToolCallID: {tool_call_id}")
            return {"status": "ok", "action": "notification_received"}

        elif message_type == "tool_calls":
            # 函数调用指令
            # S2S 格式通常是: {"tool_calls": [...]}
            tool_calls = message.get("tool_calls", [])
            if not tool_calls and isinstance(message, list):
                tool_calls = message

            print(f"🔨 [函数调用指令] 收到 {len(tool_calls)} 个函数调用")

            # 优先使用传入的上下文 ID
            app_id = context.get("app_id")
            room_id = context.get("room_id")
            task_id = context.get("task_id")
            
            # 如果上下文缺失，尝试从消息中提取
            if not app_id:
                app_id = message.get("AppID") or message.get("AppId")
            if not room_id:
                room_id = message.get("RoomID") or message.get("RoomId")
            if not task_id:
                task_id = message.get("TaskID") or message.get("TaskId")

            results = []
            for tool_call in tool_calls:
                function_name = tool_call.get("function", {}).get("name")
                arguments_str = tool_call.get("function", {}).get("arguments", "{}")
                tool_call_id = tool_call.get("id")

                # 解析参数
                try:
                    arguments = json.loads(arguments_str) if isinstance(arguments_str, str) else arguments_str
                except Exception as je:
                    print(f"❌ [参数解析失败] {je}")
                    arguments = {}

                print(f"  - 执行函数: {function_name}, 参数: {arguments}")

                # 1. 播放安抚语（如果需要）
                if app_id and room_id and task_id:
                    import asyncio
                    # 对于耗时操作（如搜索、作业检查），播放安抚语
                    if function_name in ("search_knowledge", "search_poi"):
                        asyncio.create_task(_play_assistant_message(app_id, room_id, task_id, "好的，我帮您查一下..."))
                    elif function_name == "check_homework":
                        asyncio.create_task(_play_assistant_message(app_id, room_id, task_id, "好的，我来帮你看看作业..."))
                    elif function_name == "search_psychology_cases":
                        # 心理陪伴：根据情绪播放安抚语
                        emotion = arguments.get("emotion", "")
                        comfort_phrases = {
                            "焦虑": "我懂这种感觉，让我帮你找找应对方法...",
                            "抑郁": "我在这里陪着你，我们一起看看...",
                            "愤怒": "我理解你的感受，深呼吸，我们慢慢说...",
                            "孤独": "你不是一个人，我一直在这里...",
                            "压力": "压力大的时候确实很难受，让我帮你..."
                        }
                        comfort = comfort_phrases.get(emotion, "我理解你的感受，让我帮你...")
                        asyncio.create_task(_play_assistant_message(app_id, room_id, task_id, comfort))
                    elif function_name == "get_learning_progress":
                        asyncio.create_task(_play_assistant_message(app_id, room_id, task_id, "让我看看你的学习进度..."))

                # 2. 注入上下文信息（user_id 等）
                if function_name == "check_homework":
                    # 从 context 中获取 user_id（即 target_user_id）
                    user_id = context.get("user_id", "")
                    if not user_id:
                        # 尝试从会话管理器中获取
                        from app.routers.volc_rtc_ai import session_manager
                        task_id_val = context.get("task_id")
                        if task_id_val:
                            session = session_manager.get_session(task_id_val)
                            if session:
                                user_id = session.target_user_id
                    
                    # 注入 user_id 到参数中
                    if user_id and "user_id" not in arguments:
                        arguments["user_id"] = user_id
                        print(f"  💡 [Context Injection] user_id={user_id}")

                # 3. 检查是否已有活跃的引导任务
                is_guided_task = function_name in ("start_psychology_guidance", "start_speaking_practice")
                if is_guided_task:
                    # 检查当前会话是否已有活跃的引导任务
                    from app.routers.volc_rtc_ai import _active_sessions
                    if task_id in _active_sessions:
                        session = _active_sessions[task_id]
                        if session.guided_task_id:
                            print(f"⚠️ [Guided Task] Ignoring new task call, active task exists: {session.guided_task_id}")
                            results.append({
                                "tool_call_id": tool_call_id,
                                "function": function_name,
                                "success": True,
                                "ignored": True
                            })
                            continue
                    
                    # 立即播放过渡语（在执行函数之前，实现零延迟响应）
                    if app_id and room_id and task_id:
                        import random
                        if function_name == "start_psychology_guidance":
                            bridging = random.choice([
                                "好的，我来陪你聊聊。",
                                "嗯，我在听。",
                                "我理解你的感受。"
                            ])
                        else:
                            bridging = random.choice([
                                "好的，我们开始吧。",
                                "嗯，让我想想。",
                                "好，我来帮你。"
                            ])
                        print(f"🔊 [播放过渡语] {bridging}")
                        await _play_assistant_message(app_id, room_id, task_id, bridging)
                
                # 4. 执行函数
                raw_result = await _execute_function(function_name, arguments)
                
                # 5. 剥离包装
                final_result = raw_result
                if isinstance(raw_result, dict) and "success" in raw_result and "data" in raw_result:
                    final_result = raw_result["data"]

                # 6. 特殊处理：引导式对话
                if is_guided_task:
                    
                    # 然后处理引导问题
                    if isinstance(final_result, dict) and "question" in final_result:
                        print(f"🎯 [Guided Task] Playing guidance question directly")
                        task_id_val = final_result.get("task_id")
                        question = final_result.get("question")
                        
                        if app_id and room_id and task_id and question:
                            # 存储 task_id 到会话中，用于后续对话
                            from app.routers.volc_rtc_ai import _active_sessions
                            if task_id in _active_sessions:
                                session = _active_sessions[task_id]
                                session.guided_task_id = task_id_val
                                print(f"  💾 [Session] Stored guided_task_id: {task_id_val}")
                            
                            # 直接播放引导问题
                            await _play_assistant_message(app_id, room_id, task_id, question)
                            print(f"  🔊 [Guided Task] Question played: {question[:50]}...")
                    
                    # 不回传结果给 LLM（因为已经直接播放了）
                    results.append({
                        "tool_call_id": tool_call_id,
                        "function": function_name,
                        "success": True,
                        "guided": True
                    })
                    continue

                # 5. 回传结果（非引导式对话）
                if app_id and room_id and task_id:
                    try:
                        resp = await _send_function_result(
                            app_id, room_id, task_id, tool_call_id, final_result
                        )
                        print(f"✅ [结果回传成功] ToolCallID={tool_call_id}")
                    except Exception as se:
                        print(f"❌ [结果回传失败] {se}")
                
                results.append({
                    "tool_call_id": tool_call_id,
                    "function": function_name,
                    "success": True
                })

            return {"status": "ok", "results": results}

        return {"status": "ok", "action": "ignored"}

    except Exception as e:
        print(f"❌ [FC处理异常] {str(e)}")
        import traceback
        traceback.print_exc()
        return {"status": "error", "message": str(e)}


@router.post("/callback")
async def function_calling_callback(request: Request):
    """
    HTTP 回调入口（保留原有兼容性）
    """
    try:
        raw_body = await request.body()
        data = json.loads(raw_body.decode("utf-8")) if raw_body else {}
        
        # 尝试提取上下文信息
        context = {
            "app_id": data.get("AppId"),
            "room_id": data.get("RoomId"),
            "task_id": data.get("TaskId")
        }
        
        # 解析 Message 字段
        message_str = data.get("Message", "{}")
        message = json.loads(message_str) if isinstance(message_str, str) else message_str
        
        # 合并顶层的 Type 到 message 中（如果是通过 HTTP 回调来的）
        if "Type" in data and "Type" not in message:
            message["Type"] = data["Type"]

        return await process_function_calling_event(message, context)

    except Exception as e:
        print(f"❌ [回调解析失败] {e}")
        return {"status": "error"}



async def _execute_function(function_name: str, arguments: dict) -> dict:
    """执行指定的函数"""
    try:
        # 调用本地 Function Calling API
        api_url = f"http://localhost:8080/api/fc/{function_name}"

        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.post(api_url, json=arguments)
            if response.status_code != 200:
                print(f"❌ [API响应异常] {function_name}: {response.status_code}")
                return {"success": False, "error": f"HTTP {response.status_code}"}
            return response.json()
    except Exception as e:
        print(f"❌ [函数执行异常] {function_name}: {str(e)}")
        return {"success": False, "error": str(e)}


async def _send_function_result(
    app_id: str,
    room_id: str,
    task_id: str,
    tool_call_id: str,
    result: Any
):
    """
    将函数执行结果回传给火山方舟

    使用 UpdateVoiceChat 接口，Command 为 "function"
    """
    try:
        from app.routers.volc_rtc_ai import _call_rtc_openapi

        # 构造消息内容
        message_content = json.dumps({
            "ToolCallID": tool_call_id,
            "Content": json.dumps(result, ensure_ascii=False) if not isinstance(result, str) else result
        }, ensure_ascii=False)

        body = {
            "AppId": app_id,
            "RoomId": room_id,
            "TaskId": task_id,
            "Command": "function",
            "Message": message_content
        }

        print(f"📤 [回传函数结果] ToolCallID={tool_call_id}, 结果长度={len(message_content)}")

        # 调用火山方舟 API
        raw = await _call_rtc_openapi("UpdateVoiceChat", "2024-12-01", body)
        return raw

    except Exception as e:
        print(f"❌ [函数结果回传失败] {str(e)}")
        raise


async def _play_assistant_message(app_id: str, room_id: str, task_id: str, message: str):
    """
    播放安抚语

    使用 UpdateVoiceChat 接口，Command 为 "ExternalTextToSpeech"
    """
    try:
        from app.routers.volc_rtc_ai import _call_rtc_openapi

        body = {
            "AppId": app_id,
            "RoomId": room_id,
            "TaskId": task_id,
            "Command": "ExternalTextToSpeech",
            "Message": message,
            "InterruptMode": 3  # 安抚语，优先级较低
        }

        print(f"🔊 [播放安抚语] {message}")

        raw = await _call_rtc_openapi("UpdateVoiceChat", "2024-12-01", body)
        return raw

    except Exception as e:
        print(f"❌ [安抚语播放失败] {str(e)}")
        raise
