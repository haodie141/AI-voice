# 口语陪练功能部署指南

## 📋 需要部署的文件清单

### 后端文件（3个）

1. **volc_rtc_ai.py** - 核心评测逻辑
   - 路径：`e:\hqyj\AI-医疗助手\backend\app\routers\volc_rtc_ai.py`
   - 服务器路径：`/root/AIvoice/app/routers/volc_rtc_ai.py`

2. **oral_eval_stream.py** - 音频上传接口
   - 路径：`e:\hqyj\AI-医疗助手\backend\app\routers\oral_eval_stream.py`
   - 服务器路径：`/root/AIvoice/app/routers/oral_eval_stream.py`

3. **agent_c.py** - AI Prompt
   - 路径：`e:\hqyj\AI-医疗助手\backend\app\agents\agent_c.py`
   - 服务器路径：`/root/AIvoice/app/agents/agent_c.py`

### Android 文件（2个）

1. **OralAudioRecorder.java** - 音频录制和上传
   - 路径：`D:\Android\AIvoice\app\src\main\java\com\example\ai_voice\OralAudioRecorder.java`

2. **CallActivity.java** - 录制触发逻辑
   - 路径：`D:\Android\AIvoice\app\src\main\java\com\example\ai_voice\CallActivity.java`

---

## 🚀 部署步骤

### 1. 部署后端

```bash
# 上传文件
scp e:\hqyj\AI-医疗助手\backend\app\routers\volc_rtc_ai.py root@115.190.148.121:/root/AIvoice/app/routers/
scp e:\hqyj\AI-医疗助手\backend\app\routers\oral_eval_stream.py root@115.190.148.121:/root/AIvoice/app/routers/
scp e:\hqyj\AI-医疗助手\backend\app\agents\agent_c.py root@115.190.148.121:/root/AIvoice/app/agents/

# 重启服务
ssh root@115.190.148.121
supervisorctl restart aivoice

# 查看日志
tail -f /root/AIvoice/logs/app.log | grep -E "Timing|Oral"
```

### 2. 编译 Android APK

```bash
cd D:\Android\AIvoice
gradlew clean
gradlew assembleDebug
```

### 3. 安装 APK

```bash
# 卸载旧版本
adb uninstall com.example.ai_voice

# 安装新版本
adb install app/build/outputs/apk/debug/app-debug.apk
```

---

## 🔍 验证部署

### 后端验证

测试后，后端日志应该出现：

```
⏱️ [Timing] T0 = User finished speaking at 1769774749.702
⏱️ [Timing] T1 = Evaluation task started at 1769774749.702
⏱️ [Timing] T2 = Audio upload received at 1769774749.850  ← 关键！
📥 [Oral Eval] Request params: task_id=..., user_text=Hello., audio=oral_xxx.amr, language=en
🎤 [Oral Eval] Received audio: 12345 bytes
⏱️ [Timing] T3 = Audio read completed at 1769774749.852
⏱️ [Timing] T4 = Unisound API call started at 1769774749.853
⏱️ [Timing] T5 = Unisound API completed at 1769774750.203
```

**不应该出现**：
```
INFO: ... "POST /api/oral/evaluate HTTP/1.1" 422 Unprocessable Entity
```

### Android 验证

```bash
adb logcat -c
adb logcat | grep -E "Oral|OralAudioRecorder"
```

应该出现：
```
🎙️ [Oral] Started recording
🎤 [Oral] User finished: Hello.
📤 Uploading audio: 12345 bytes
✅ Audio uploaded successfully
```

---

## 📝 关键修改说明

### 1. oral_eval_stream.py - 修复 422 错误

**修改前**：
```python
async def evaluate_speech(
    task_id: str = Form(...),      # 必需参数，缺失会返回 422
    user_text: str = Form(...),
    audio: UploadFile = File(...),
    language: str = Form(default="en")
):
```

**修改后**：
```python
async def evaluate_speech(
    task_id: str = Form(None),     # 可选参数，不会返回 422
    user_text: str = Form(None),
    audio: UploadFile = File(None),
    language: str = Form(default="en")
):
    # 添加详细日志
    print(f"⏱️ [Timing] T2 = Audio upload received")
    print(f"📥 [Oral Eval] Request params: task_id={task_id}, user_text={user_text}, audio={audio.filename if audio else None}, language={language}")
    
    # 手动验证参数
    if not task_id:
        print(f"❌ [Oral Eval] Missing task_id")
        return {"error": "task_id is required"}
```

### 2. OralAudioRecorder.java - 添加 language 参数

**修改前**：
```java
RequestBody requestBody = new MultipartBody.Builder()
    .setType(MultipartBody.FORM)
    .addFormDataPart("task_id", taskId)
    .addFormDataPart("user_text", userText)
    .addFormDataPart("audio", audioFile.getName(), ...)
    .build();
```

**修改后**：
```java
RequestBody requestBody = new MultipartBody.Builder()
    .setType(MultipartBody.FORM)
    .addFormDataPart("task_id", taskId)
    .addFormDataPart("user_text", userText)
    .addFormDataPart("language", "en")  // ← 新增
    .addFormDataPart("audio", audioFile.getName(), ...)
    .build();
```

### 3. CallActivity.java - 修复录制触发条件

**修改前**：
```java
if (!isFinal && !definite) {  // definite 一开始就是 true，永远不会录制
    oralAudioRecorder.startRecording(audioFile);
}
```

**修改后**：
```java
if (!isFinal && !oralAudioRecorder.isRecording()) {  // 只要不是 isFinal 就录制
    oralAudioRecorder.startRecording(audioFile);
}
```

### 4. volc_rtc_ai.py - 移除拖延机制

**修改前**：
```python
# 在等待期间，让用户重复练习同一个词（拖延时间）
repeat_hint = f"不错！再跟我念一遍：{user_text}"
await _call_rtc_openapi("UpdateVoiceChat", "2024-12-01", {
    "Command": "ExternalTextToSpeech",
    "Message": repeat_hint,
})
```

**修改后**：
```python
# 等待音频上传（最多 500ms）
# 注意：不再发送拖延提示，因为会和 RTC LLM 的自动回复冲突
await asyncio.sleep(0.5)
```

### 5. agent_c.py - 优化 Prompt

**修改前**：
```python
base_prompt = """You are an English speaking practice assistant..."""
```

**修改后**：
```python
base_prompt = """你是一个温柔的英语口语陪练老师Mary，帮助小朋友学习英语发音。

**核心规则（必须严格遵守）**：

1. **极简回复**：每次只说 1 句话，不超过 15 个字
2. **中英文混合**：中文解释 + 英文示范
3. **用户说中文时**：不要评测，直接引导下一个单词
4. **用户说英文后**：简短鼓励，不要长篇大论
..."""
```

---

## ❓ 常见问题

### Q1: 后端日志没有 `📥 [Oral Eval] Request params`

**原因**：服务器上的代码没有更新

**解决**：重新上传 `oral_eval_stream.py` 并重启服务

### Q2: Android 日志没有 `🎙️ [Oral] Started recording`

**原因**：APK 没有重新编译或安装

**解决**：
1. 确认 `CallActivity.java` 修改已保存
2. 运行 `gradlew clean`
3. 运行 `gradlew assembleDebug`
4. 卸载旧版本并安装新版本

### Q3: 还是返回 422 错误

**原因**：后端代码没有生效

**解决**：
1. SSH 到服务器
2. 检查文件修改时间：`ls -lh /root/AIvoice/app/routers/oral_eval_stream.py`
3. 查看文件内容：`head -n 100 /root/AIvoice/app/routers/oral_eval_stream.py | grep "Form(None)"`
4. 如果没有 `Form(None)`，说明文件没有上传成功

---

## ✅ 部署检查清单

- [ ] 上传 `volc_rtc_ai.py` 到服务器
- [ ] 上传 `oral_eval_stream.py` 到服务器
- [ ] 上传 `agent_c.py` 到服务器
- [ ] 重启后端服务
- [ ] 编译 Android APK
- [ ] 卸载旧版本 APK
- [ ] 安装新版本 APK
- [ ] 测试录制和上传
- [ ] 查看后端日志（应该有 T2 时间戳）
- [ ] 查看 Android 日志（应该有录制和上传日志）
