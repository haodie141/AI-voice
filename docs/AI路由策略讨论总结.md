# AI 路由策略讨论总结

## 1. 问题背景

### 当前系统架构
- **RTC Agent**: 火山引擎 RTC，负责实时语音对话（0.3秒极速回复）
- **Workflow**: 后端工作流，负责复杂任务处理（2-4秒）
- **Fast Router**: 关键词 + Embedding 路由，决定走 RTC 还是 Workflow

### 核心问题
1. **延迟过高**: 所有作业相关请求都进 Workflow，延迟 4-6 秒
2. **RTC 抢答**: RTC LLM 回复极快（0.3秒），但可能说错
3. **前后不搭**: RTC 先说一句 → Workflow 2秒后又说一句 → 用户困惑

### 用户真实需求
- **简单查询**（"我有作业吗"）→ 0.5秒快速回复
- **复杂管理**（"添加数学作业"）→ 2-4秒准确回复
- **不要出现两个答案**

---

## 2. 讨论过的方案

### 方案 A: 双 Agent 架构（❌ 被否决）

**设计**:
- AgentA: 负责实时对话
- AgentB: 负责后台总结和技能触发

**问题**:
1. 决策冲突（A 说一套，B 改一套）
2. 成本高（每轮 2-3 次 LLM）
3. 调试难（两个 Agent 状态同步）
4. 过度设计（不适合当前阶段）

---

### 方案 B: 单 Agent + 异步 Intent Detector（⚠️ 有缺陷）

**设计**:
- RTC Agent 先快速回复（0.3秒）
- 后台 Intent Detector 判断是否需要触发 Workflow
- Workflow 结果回来后，RTC Agent 补充说明

**问题**:
1. **前后不搭**: RTC 说"好的，我帮你看看" → Workflow 说"你没有作业" → 用户困惑
2. **不能每句都触发**: Intent Detector 如果每句话都跑 LLM，成本和延迟会爆炸
3. **RTC 抢答无法控制**: 火山引擎 RTC 没有"禁止 AI 自动回复"的选项

---

### 方案 C: 轻重分离（⚠️ 仍有缺陷）

**设计**:
- Fast Router 判断是否是轻量查询
- 轻量查询（"我有作业吗"）→ 直接查 DB（0.5秒）
- 重型任务（"添加数学作业"）→ 进 Workflow（2-4秒）

**问题**:
1. **RTC 仍会抢答**: 即使后端判断是轻量查询，RTC LLM 也会先说话
2. **前后不搭**: RTC 可能说错 → 后端再纠正 → 用户困惑

---

### 方案 D: ASR 实时拦截（⚠️ 依赖 ASR 延迟）

**设计**:
- 在 ASR 实时转写时，Fast Router 就开始判断
- 如果需要 Workflow，在 RTC LLM 开始回复前立刻打断
- 如果不需要，RTC LLM 正常回复

**问题**:
1. **依赖 ASR 回调速度**: 如果 ASR 回调延迟高，RTC LLM 已经开始说话了
2. **打断时机难控制**: 可能打断不及时，用户还是会听到前半句

---

## 3. 最终方案: Function Calling（✅ 推荐）

### 核心思路
**让 RTC LLM 自己决定是否调用外部函数（Workflow）**

### 技术实现

#### 1. 在 StartVoiceChat 时声明函数

```json
{
    "LLMConfig": {
        "Tools": [
            {
                "type": "function",
                "function": {
                    "name": "manage_homework",
                    "description": "管理作业(添加、删除、修改、查询)",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "action": {
                                "type": "string",
                                "enum": ["add", "delete", "update", "query"],
                                "description": "操作类型"
                            },
                            "subject": {
                                "type": "string",
                                "description": "科目名称,如'数学'"
                            }
                        },
                        "required": ["action"]
                    }
                }
            }
        ],
        "SystemMessages": [
            {
                "role": "system",
                "content": "你是一个语音助手。\n\n工具调用规则:\n1. 仅当用户明确表达要管理作业时,才调用 manage_homework 工具\n   - 触发场景: \"添加数学作业\"、\"删除作业\"、\"我做完了\"、\"我有作业吗\"\n   - 不触发场景: \"你好\"、\"今天天气怎么样\"\n2. 如果用户意图模糊,请先提问澄清,不要猜测\n3. 其他问题直接回答,不要调用工具"
            }
        ]
    },
    "FunctionCallingConfig": {
        "ServerMessageUrl": "https://your-backend.com/api/fc_callback",
        "ServerMessageSignature": "your_signature"
    }
}
```

#### 2. 在后端处理回调

```python
@app.post("/api/fc_callback")
async def fc_callback(request: Request):
    data = await request.json()
    
    # 收到函数调用通知
    if data["Type"] == "information":
        message = json.loads(data["Message"])
        if message["event_type"] == "function_calling":
            # 立刻播放安抚语
            await update_voice_chat(
                command="ExternalTextToSpeech",
                message="好的,我帮你看看",
                interrupt_mode=3
            )
    
    # 收到函数调用指令
    elif data["Type"] == "tool_calls":
        tool_calls = json.loads(data["Message"])
        for tool_call in tool_calls:
            function_name = tool_call["function"]["name"]
            arguments = json.loads(tool_call["function"]["arguments"])
            
            # 执行函数
            if function_name == "manage_homework":
                result = await handle_homework(arguments)
                
                # 回传结果(方式1: 交给 LLM 润色)
                await update_voice_chat(
                    command="function",
                    message=json.dumps({
                        "ToolCallID": tool_call["id"],
                        "Content": result
                    })
                )
```

### 时序图

```
用户: "我有数学作业吗?"
  ↓
RTC LLM 判断: 需要调用 manage_homework
  ↓
后端收到 info 消息 → 播放安抚语 "好的,我帮你看看" (0.3秒)
  ↓
后端收到 tool 消息 → 执行函数 → 查询数据库 (1秒)
  ↓
回传结果给 LLM → LLM 润色 → TTS 播放 "你今天有数学和英语作业" (1秒)
  ↓
总延迟: 2.3秒 (比现在的 4-6秒快一倍)
```

### 优势

1. **RTC LLM 不会抢答**: 它会等你回传函数结果
2. **不会前后不搭**: 只有一个回复，不会出现两个答案
3. **延迟更低**: 2.3秒 vs 4-6秒
4. **成本更低**: 只有需要时才调用 Workflow
5. **稳定性更高**: 不需要额外的 Intent Detector 或 Skill Gate

---

## 4. 关键优化点

### 4.1 高质量的函数声明

**不推荐**:
```json
{
    "name": "tool_1",
    "description": "一个作业工具"
}
```

**推荐**:
```json
{
    "name": "manage_homework",
    "description": "管理作业(添加、删除、修改、查询)。仅当用户明确表达要管理作业时调用。",
    "parameters": {
        "type": "object",
        "properties": {
            "action": {
                "type": "string",
                "enum": ["add", "delete", "update", "query"],
                "description": "操作类型。add=添加作业, delete=删除作业, update=修改作业状态, query=查询作业"
            },
            "subject": {
                "type": "string",
                "description": "科目名称,如'数学'、'英语'。如果用户没有明确说明科目,请先提问澄清。"
            }
        },
        "required": ["action"]
    }
}
```

### 4.2 精准的 System Prompt

```
你是一个语音助手。

工具调用规则:
1. 仅当用户明确表达要管理作业时,才调用 manage_homework 工具
   - 触发场景: "添加数学作业"、"删除作业"、"我做完了"、"我有作业吗"
   - 不触发场景: "你好"、"今天天气怎么样"、"我今晚还有数学作业吗"(这是疑问句,不是添加)
2. 如果用户意图模糊,请先提问澄清,不要猜测
   - 例如: 用户说"作业",你应该问"你是想查看作业还是添加作业?"
3. 严禁调用未声明的工具或为参数捏造数值
4. 其他问题直接回答,不要调用工具
```

### 4.3 安抚语优化

**不推荐**:
- "我明白了"（没信息增量）
- "我来看看"（拖延）
- "让我想想"（虚）

**推荐**:
- "好的,我帮你看看"（承接 + 动作预告）
- "稍等,我确认一下"（明确等待时间）

### 4.4 结果回传方式选择

| 方式 | 适用场景 | 延迟 |
|------|---------|------|
| **方式 1: 交给 LLM 润色** | 需要总结、润色的场景 | +0.5秒 |
| **方式 2: 直接 TTS 播放** | 结果无需处理、或回复较长 | 更快 |

**建议**:
- 简单查询（"我有作业吗"）→ 方式 2（直接播放）
- 复杂管理（"添加数学作业"）→ 方式 1（LLM 润色）

---

## 5. 实施步骤

### Step 1: 修改 StartVoiceChat 配置
- 添加 `LLMConfig.Tools` 声明函数
- 添加 `FunctionCallingConfig` 配置回调地址
- 优化 `SystemMessages` 提示词

### Step 2: 实现 FC 回调接口
- 创建 `/api/fc_callback` 接口
- 处理 `information` 消息（播放安抚语）
- 处理 `tool_calls` 消息（执行函数）

### Step 3: 重构 Workflow 逻辑
- 将现有 Workflow 封装成函数
- 返回结构化结果（JSON）
- 支持 Function Calling 调用

### Step 4: 测试验证
- 测试简单查询（"我有作业吗"）
- 测试复杂管理（"添加数学作业"）
- 测试边界情况（"我今晚还有数学作业吗"）

---

## 6. 预期效果

| 场景 | 现在 | Function Calling 方案 |
|------|------|---------------------|
| "我有作业吗" | 4-6秒 | 2.3秒 |
| "添加数学作业" | 4-6秒 | 2.5秒 |
| "我做完了" | 4-6秒 | 2.5秒 |
| "你好" | 0.3秒 | 0.3秒 |

**总结**: 延迟降低 50%，用户体验显著提升。

---

## 7. 风险与注意事项

### 风险 1: RTC LLM 可能误触发函数
**缓解措施**:
- 精准的 System Prompt
- 高质量的函数声明
- 充分的测试验证

### 风险 2: 函数执行失败
**缓解措施**:
- 添加错误处理逻辑
- 回传友好的错误提示
- 记录日志便于排查

### 风险 3: 安抚语播放时间过长
**缓解措施**:
- 安抚语要足够短（5 个字以内）
- 使用 `interrupt_mode=3`（低优先级）

---

## 8. 后续优化方向

1. **多轮函数调用**: 支持"先查会议室，再导航"等复杂场景
2. **并行函数调用**: 支持"查天气 + 查股价"等独立任务并发执行
3. **函数结果缓存**: 避免重复查询相同数据
4. **动态函数注册**: 根据用户权限动态加载可用函数

---

## 9. 参考资料

- [火山引擎 Function Calling 官方文档](https://www.volcengine.com/docs/6561/1319780)
- [ChatGPT 关于 Skills vs Workflows 的讨论](内部讨论记录)
- [单 Agent vs 双 Agent 架构对比](内部讨论记录)

---

**文档版本**: v1.0  
**最后更新**: 2026-01-28  
**维护者**: AI 医疗助手团队
