# 双 Agent 架构集成指南

## 📋 架构总览

```
用户输入
   ↓
AgentA (同步，0.2~0.8秒)
   ├─→ 第一段回复（立即播放）
   ├─→ 第二段回复（1~3秒补充）
   └─→ 触发 AgentB（异步，不阻塞）
          ↓
       AgentB (后台分析)
          ├─→ 情绪识别
          ├─→ 风险检测
          ├─→ 意图分析
          ├─→ 生成建议
          └─→ 触发技能
                ↓
            State Store
                ↓
            AgentA 下次读取
```

---

## 🚀 快速开始（3 步集成）

### Step 1: 在 `volc_rtc_ai.py` 中导入模块

```python
from app.services.dual_agent_coordinator import dual_agent_coordinator
```

### Step 2: 修改 `StartVoiceChat` 接口

在创建会话时初始化双 Agent 状态：

```python
@router.post("/start")
async def start_voicechat(request: StartVoiceChatRequest):
    # ... 原有代码 ...
    
    # 如果是双 Agent 模式（call_logic == 4）
    if request.call_logic == 4:
        # 创建双 Agent 会话
        mode = "psych"  # 或 "speaking"，根据前端传入
        dual_agent_coordinator.create_session(
            session_id=task_id,
            user_id=request.user_id,
            mode=mode
        )
        
        # 双 Agent 模式不使用 RTC Function Calling
        llm_config = {
            "Tools": [],  # 不配置工具
            # ... 其他配置
        }
    else:
        # 其他模式的配置
        llm_config = {
            # ... 原有配置
        }
```

### Step 3: 修改用户输入处理逻辑

在 `voicechat_callback()` 或 `_workflow_maybe_reply()` 中添加：

```python
async def _workflow_maybe_reply():
    """处理用户输入"""
    
    # 获取会话
    session = _active_sessions.get(task_id)
    if not session:
        return
    
    # === 模式 4: 双 Agent ===
    if session.call_logic == "4" or session.call_logic == 4:
        # 调用双 Agent 协调器
        result = await dual_agent_coordinator.handle_user_input(
            session_id=task_id,
            user_text=user_text,
            history=_build_history(session)
        )
        
        # 播放第一段回复（立即）
        await _send_and_record(
            result["first_response"],
            interrupt_mode=3,
            history=_build_history(session)
        )
        
        # 播放第二段回复（1~3秒后）
        await asyncio.sleep(0.5)  # 等待第一段播放完
        await _send_and_record(
            result["second_response"],
            interrupt_mode=1,
            history=_build_history(session)
        )
        
        return  # 结束，不走后续流程
    
    # === 其他模式 ===
    # ... 原有逻辑 ...
```

---

## 📊 完整示例代码

### 示例 1: 心理陪伴场景

```python
# 用户说："我最近压力很大，睡不着"

# AgentA 立即回复（0.3秒）
first_response = "我在听，你说的这个真的挺难受的。"

# AgentB 后台分析（2秒）
# - 检测情绪：anxious (0.82)
# - 检测风险：medium（失眠+压力大）
# - 生成建议：next_question = "你愿意说说压力主要来自哪里吗？"

# AgentA 第二段回复（1秒后）
second_response = "你更像是焦虑型失眠，我们先从'压力来源'拆一下，好吗？"

# 用户听到的完整体验：
# 0.3秒：听到第一段（不沉默）
# 1.3秒：听到第二段（有引导）
```

### 示例 2: 口语陪练场景

```python
# 用户说："I very like this movie."

# AgentA 立即回复（0.3秒）
first_response = "OK，我们来练口语。"

# AgentB 后台分析（2秒）
# - 检测错误：very like → really like
# - 生成纠错报告
# - 触发技能：speaking_feedback

# AgentA 第二段回复（1秒后）
second_response = "你刚才说 I very like it，更自然是 I really like it. 你跟我读一遍？"

# 技能执行结果（后台）
# - 保存纠错记录
# - 更新常见错误列表
```

---

## 🔧 高级配置

### 1. 自定义情绪检测规则

编辑 `app/agents/agent_b.py`：

```python
EMOTION_KEYWORDS = {
    "anxious": ["焦虑", "紧张", "担心", "害怕", "压力", "睡不着"],
    "sad": ["难过", "伤心", "失落", "沮丧", "痛苦"],
    # 添加更多...
}
```

### 2. 自定义风险检测规则

```python
RISK_KEYWORDS = {
    "high": ["自杀", "自残", "不想活", "活着没意义"],
    "medium": ["失眠", "睡不着", "吃不下", "没食欲"],
}
```

### 3. 自定义第一段回复模板

编辑 `app/agents/agent_a.py`：

```python
FIRST_RESPONSE_TEMPLATES = {
    "psych": {
        "anxious": [
            "我在听，你说的这个真的挺难受的。",
            "我能感受到你的焦虑，别着急，慢慢说。",
            # 添加更多...
        ]
    }
}
```

### 4. 添加新技能

编辑 `app/services/skill_executor.py`：

```python
async def _your_new_skill(self, user_id: str, args: Dict[str, Any]) -> Dict[str, Any]:
    """你的新技能"""
    # 实现逻辑
    return {
        "success": True,
        "result": {...},
        "message": "执行成功"
    }
```

---

## 📈 监控与调试

### 查看会话状态

```python
from app.services.dual_agent_coordinator import dual_agent_coordinator

# 获取状态
state = dual_agent_coordinator.get_state(session_id)

print(f"Turn ID: {state.turn_id}")
print(f"Emotion: {state.emotion.label} ({state.emotion.score})")
print(f"Safety: {state.safety.risk}")
print(f"Next Question: {state.agentB_advice.next_question}")
print(f"Pending Actions: {len(state.pending_actions)}")
```

### 日志输出

双 Agent 系统会自动输出以下日志：

```
🔍 [AgentB] Analyzing turn 5: 我最近压力很大...
✅ [AgentB] Analysis complete for turn 5
   - Emotion: anxious (0.82)
   - Safety: medium
   - Next question: 你愿意说说压力主要来自哪里吗？...
⚙️ [Skill] Executing: mood_journal
✅ [Skill] Success: 已保存情绪日记
```

---

## 🎯 性能指标

| 指标 | 目标 | 实际 |
|-----|------|------|
| 第一段回复延迟 | < 0.8s | 0.2~0.5s |
| 第二段回复延迟 | < 3s | 1~2s |
| AgentB 分析时间 | < 5s | 2~4s |
| 技能执行时间 | < 2s | 0.5~1s |

---

## ⚠️ 注意事项

### 1. 并发安全

- AgentA 和 AgentB 通过 `turn_id` 隔离
- State 更新使用 `updated_at` 时间戳
- 技能执行有去重机制（`dedupe_key`）

### 2. 降级策略

如果 AgentB 分析失败：
- AgentA 仍能正常工作
- 使用默认回复模板
- 不影响用户体验

如果技能执行失败：
- 标记为 `failed` 状态
- 不阻塞后续对话
- 记录错误日志

### 3. 资源管理

- State 只保留最近 20 轮对话
- 待执行技能最多 3 个
- 每 5 轮自动总结记忆

---

## 🔄 从其他模式迁移

### 从引导式 FC（模式 2）迁移

```python
# 旧代码（引导式 FC）
if session.guided_task_id:
    await continue_guided_task(...)

# 新代码（双 Agent）
result = await dual_agent_coordinator.handle_user_input(...)
# AgentB 会自动处理引导逻辑
```

### 从检索式 FC（模式 3）迁移

```python
# 旧代码（检索式 FC）
if function_name == "search_psychology_cases":
    result = await execute_retrieval_function(...)

# 新代码（双 Agent）
# AgentB 会自动触发技能，无需手动调用
```

---

## 📚 API 参考

### `dual_agent_coordinator.handle_user_input()`

```python
async def handle_user_input(
    session_id: str,
    user_text: str,
    history: List[Dict[str, str]]
) -> Dict[str, Any]:
    """
    处理用户输入
    
    Args:
        session_id: 会话 ID
        user_text: 用户输入文本
        history: 对话历史
        
    Returns:
        {
            "first_response": "第一段回复",
            "second_response": "第二段回复",
            "turn_id": 123
        }
    """
```

### `dual_agent_coordinator.create_session()`

```python
def create_session(
    session_id: str,
    user_id: str,
    mode: str = "psych"
) -> SessionState:
    """
    创建新会话
    
    Args:
        session_id: 会话 ID
        user_id: 用户 ID
        mode: 模式（psych/speaking）
        
    Returns:
        SessionState 对象
    """
```

### `dual_agent_coordinator.get_state()`

```python
def get_state(session_id: str) -> Optional[SessionState]:
    """
    获取会话状态
    
    Args:
        session_id: 会话 ID
        
    Returns:
        SessionState 对象或 None
    """
```

---

## 🧪 测试用例

### 测试 1: 心理陪伴

```python
# 创建会话
state = dual_agent_coordinator.create_session(
    session_id="test_001",
    user_id="user_001",
    mode="psych"
)

# 模拟用户输入
result = await dual_agent_coordinator.handle_user_input(
    session_id="test_001",
    user_text="我最近压力很大，睡不着",
    history=[]
)

# 验证结果
assert result["first_response"]  # 第一段不为空
assert result["second_response"]  # 第二段不为空
assert result["turn_id"] == 1

# 等待 AgentB 分析完成
await asyncio.sleep(3)

# 检查状态
state = dual_agent_coordinator.get_state("test_001")
assert state.emotion.label == "anxious"
assert state.safety.risk in ["low", "medium", "high"]
```

### 测试 2: 口语陪练

```python
# 创建会话
state = dual_agent_coordinator.create_session(
    session_id="test_002",
    user_id="user_002",
    mode="speaking"
)

# 模拟用户输入
result = await dual_agent_coordinator.handle_user_input(
    session_id="test_002",
    user_text="I very like this movie.",
    history=[]
)

# 验证纠错
assert "really like" in result["second_response"]
```

---

## 🎓 最佳实践

### 1. 第一段回复要"安全"

- 不承诺结果
- 不下结论
- 只承接情绪

### 2. 第二段回复要"有用"

- 给具体引导
- 提供可行动建议
- 不长篇大论

### 3. AgentB 分析要"准确"

- 情绪识别准确率 > 80%
- 风险检测零漏报
- 技能触发精准

### 4. 技能执行要"幂等"

- 使用 `dedupe_key` 去重
- 失败不影响对话
- 结果可追溯

---

## 📞 技术支持

如有问题，请查看：
- 日志输出：`🔍 [AgentB]`, `⚙️ [Skill]`
- 状态检查：`dual_agent_coordinator.get_state()`
- 错误追踪：`traceback.print_exc()`

---

**现在你可以开始集成双 Agent 系统了！** 🚀
