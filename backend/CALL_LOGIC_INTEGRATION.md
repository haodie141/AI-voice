# 通话模式集成指南

## 📋 5 种通话模式

| call_logic | 模式名称 | 说明 | 文件位置 |
|-----------|---------|------|---------|
| 0 | 端到端 (Realtime) | RTC 原生 S2S，0.3秒极速回复 | `volc_rtc_ai.py` |
| 1 | 三端合一 (ASR+LLM+TTS) | 传统三端分离架构 | `volc_rtc_ai.py` |
| 2 | 工作流和引导式FC | LangGraph + 引导任务 | `volc_rtc_ai.py` + `task_guidance.py` |
| 3 | 工作流和检索式FC | LangGraph + 快速检索 | `volc_rtc_ai.py` + `volc_retrieval_fc.py` |
| 4 | 双Agent | RTC Agent + 后台监控 | `volc_rtc_ai.py` + `volc_dual_agent.py` |

---

## 🔧 后端集成步骤

### 1. 在 `volc_rtc_ai.py` 中添加模式判断

在 `_workflow_maybe_reply()` 函数开头添加：

```python
async def _workflow_maybe_reply():
    """处理用户输入，根据 call_logic 路由到不同处理逻辑"""
    
    # 获取当前会话的 call_logic
    call_logic = session.call_logic  # 从前端传入
    
    # === 模式 4: 双 Agent ===
    if call_logic == "dual_agent":
        # 如果有活跃的引导任务，继续引导
        if session.guided_task_id:
            await _continue_guided_task(session, user_text)
            return
        
        # 否则，启动后台监控（不阻塞 RTC 回复）
        from app.routers.volc_dual_agent import dual_agent_manager
        asyncio.create_task(
            dual_agent_manager.monitor_user_input(
                task_id=session.task_id,
                user_text=user_text,
                send_message_callback=lambda msg, mode: _send_and_record(msg, interrupt_mode=mode, history=_build_history()),
                start_guidance_callback=_start_psychology_guidance
            )
        )
        return  # RTC Agent 会自动回复
    
    # === 模式 3: 检索式 FC ===
    elif call_logic == "retrieval_fc":
        # 禁用引导式 FC，只使用检索式 FC
        # 在 StartVoiceChat 时加载 retrieval_fc_tools.json
        pass  # RTC 会自动处理 Function Calling
    
    # === 模式 2: 引导式 FC ===
    elif call_logic == "workflow":
        # 当前的引导任务逻辑
        if session.guided_task_id:
            await _continue_guided_task(session, user_text)
            return
        # 否则走正常流程
    
    # === 模式 0/1: 端到端 / 三端合一 ===
    else:
        # 原有逻辑
        pass
```

### 2. 修改 `StartVoiceChat` 配置

根据 `call_logic` 加载不同的 Function Calling 工具：

```python
async def start_voicechat(request: StartVoiceChatRequest):
    call_logic = request.call_logic
    
    # 加载 Function Calling 工具
    if call_logic == "retrieval_fc":
        from app.routers.volc_retrieval_fc import load_retrieval_fc_tools
        tools = load_retrieval_fc_tools()
    elif call_logic == "workflow":
        from app.routers.function_calling import get_function_calling_tools
        tools = get_function_calling_tools()
    elif call_logic == "dual_agent":
        tools = []  # 双 Agent 不使用 RTC Function Calling
    else:
        tools = []
    
    # 构建 LLMConfig
    llm_config = {
        "Tools": tools,
        # ... 其他配置
    }
```

### 3. 修改回调处理

在 `voicechat_callback()` 中根据模式处理：

```python
@router.post("/callback/voicechat")
async def voicechat_callback(request: Request):
    # ... 解析回调数据
    
    session = _active_sessions.get(task_id)
    if not session:
        return {"code": 0}
    
    # === 模式 4: 双 Agent ===
    if session.call_logic == "dual_agent":
        # 用户输入时，启动后台监控
        if event_type == "Transcript" and data.get("userId") != "ai_bot":
            from app.routers.volc_dual_agent import dual_agent_manager
            asyncio.create_task(
                dual_agent_manager.monitor_user_input(...)
            )
    
    # === 模式 3: 检索式 FC ===
    elif session.call_logic == "retrieval_fc":
        # 处理 Function Calling 回调
        if event_type == "tool_calls":
            from app.routers.volc_retrieval_fc import execute_retrieval_function
            # 执行函数并回传结果
    
    # === 模式 2: 引导式 FC ===
    elif session.call_logic == "workflow":
        # 当前的引导任务处理逻辑
        pass
    
    return {"code": 0}
```

---

## 🧪 测试步骤

### 1. 测试双 Agent 模式

```bash
# 前端选择 "双Agent"
# 说："我压力很大"
# 预期：
# - RTC Agent 快速回复（0.3秒）
# - 后台检测到情绪
# - 播放过渡语（< 100ms）
# - 启动引导任务（2秒）
```

### 2. 测试检索式 FC 模式

```bash
# 前端选择 "工作流和检索式FC"
# 说："我最近很焦虑"
# 预期：
# - RTC 判断需要调用 search_psychology_cases
# - 播放安抚语（0.3秒）
# - 检索案例（1秒）
# - 播放案例（1秒）
# - 总延迟：2.3秒
```

### 3. 测试引导式 FC 模式

```bash
# 前端选择 "工作流和引导式FC"
# 说："我压力很大"
# 预期：
# - 触发 start_psychology_guidance
# - 播放过渡语（< 100ms）
# - 生成第一个引导问题（2秒）
# - 进入多轮引导流程
```

---

## 📝 关键代码位置

### 双 Agent
- 模块：`app/routers/volc_dual_agent.py`
- 管理器：`dual_agent_manager`
- 方法：`monitor_user_input()`

### 检索式 FC
- 模块：`app/routers/volc_retrieval_fc.py`
- 配置：`app/config/retrieval_fc_tools.json`
- 方法：`execute_retrieval_function()`

### 引导式 FC
- 模块：`app/services/task_guidance.py`
- 配置：`app/routers/function_calling.py`
- 方法：`start_psychology_guidance()`, `continue_guided_task()`

---

## ⚠️ 注意事项

1. **双 Agent 模式**：
   - 不要在 RTC 配置中添加 Function Calling 工具
   - 后台监控是异步的，不阻塞 RTC 回复
   - 情绪检测使用关键词匹配，速度 < 10ms

2. **检索式 FC 模式**：
   - 只做单次检索，不进入多轮引导
   - 适合简单查询场景
   - 响应速度快（< 2秒）

3. **引导式 FC 模式**：
   - 会进入多轮引导流程
   - 需要维护 `guided_task_id` 状态
   - 适合深度对话场景

---

## 🚀 部署清单

- [x] 更新 `.env`：TTS 模型切换为 vivi 2.0
- [x] 前端：新增 5 种模式选项
- [x] 后端：创建 `volc_dual_agent.py`
- [x] 后端：创建 `volc_retrieval_fc.py`
- [x] 后端：创建 `retrieval_fc_tools.json`
- [ ] 后端：修改 `volc_rtc_ai.py` 添加路由逻辑
- [ ] 测试所有 5 种模式
- [ ] 部署到服务器

---

**下一步**：修改 `volc_rtc_ai.py`，添加模式路由分发逻辑。
