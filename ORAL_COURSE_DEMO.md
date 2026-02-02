# 口语陪练课程管理系统 - 部署指南

## 📋 系统概述

这是一个简化的口语陪练课程管理系统，**不使用云知声 API**，完全基于文本相似度评测和课程管理。

### 核心功能

1. **课程管理**
   - 按章节组织的英语单词/句子
   - 支持多个课程和章节
   - 每个单词包含：内容、音标、翻译、例句

2. **学习进度跟踪**
   - 记录用户当前学习的章节和单词
   - 统计总学习时长和单词数
   - 自动推进到下一章节

3. **错误记录和复习**
   - 记录用户读错的单词
   - 下次通话优先复习错误单词
   - 统计每个单词的错误次数

4. **通话记录和摘要**
   - 记录每次通话的完整对话
   - 自动生成学习摘要
   - 家长可查看学习情况

5. **简化评测**
   - 使用文本相似度评分（不依赖云知声）
   - 70分以上算正确
   - 即时反馈和鼓励

---

## 🗄️ 数据库表结构

### 1. oral_courses - 课程表
- id: 课程ID
- name: 课程名称（如"儿童英语入门"）
- description: 课程描述
- level: 难度等级（beginner/intermediate/advanced）

### 2. oral_chapters - 章节表
- id: 章节ID
- course_id: 所属课程
- chapter_number: 章节序号
- name: 章节名称（如"问候语"、"数字1-10"）

### 3. oral_words - 单词表
- id: 单词ID
- chapter_id: 所属章节
- content: 单词内容（如"Hello"）
- phonetic: 音标
- translation: 中文翻译
- example_sentence: 例句
- difficulty: 难度等级（1-5）

### 4. oral_user_progress - 用户进度表
- user_id: 用户ID
- course_id: 当前学习课程
- current_chapter_id: 当前章节
- current_word_index: 当前单词索引
- total_words_learned: 总学习单词数
- total_practice_time: 总练习时长（秒）

### 5. oral_practice_records - 练习记录表
- task_id: 通话任务ID
- user_id: 用户ID
- duration: 通话时长
- words_practiced: 练习的单词列表（JSON）
- words_correct: 正确的单词（JSON）
- words_wrong: 错误的单词（JSON）
- average_score: 平均分数
- summary: AI生成的摘要
- conversation_log: 完整对话记录（JSON）

### 6. oral_word_mistakes - 单词错误记录表
- user_id: 用户ID
- word_id: 单词ID
- mistake_count: 错误次数
- last_mistake_at: 最后错误时间

---

## 🚀 部署步骤

### 步骤 1: 更新数据库模型

```bash
# 1. 上传新文件到服务器
scp e:\hqyj\AI-医疗助手\backend\app\models\oral_course.py root@115.190.148.121:/root/backend/app/models/
scp e:\hqyj\AI-医疗助手\backend\app\services\oral_course_service.py root@115.190.148.121:/root/backend/app/services/
scp e:\hqyj\AI-医疗助手\backend\app\agents\agent_c_oral_course.py root@115.190.148.121:/root/backend/app/agents/
scp e:\hqyj\AI-医疗助手\backend\app\routers\oral_course.py root@115.190.148.121:/root/backend/app/routers/
scp e:\hqyj\AI-医疗助手\backend\app\db\init_oral_course.py root@115.190.148.121:/root/backend/app/db/
scp e:\hqyj\AI-医疗助手\backend\app\main.py root@115.190.148.121:/root/backend/app/
```

### 步骤 2: 创建数据库表

```bash
# SSH 登录服务器
ssh root@115.190.148.121

# 进入后端目录
cd /root/backend

# 创建数据库表（使用 Python）
python3 << 'EOF'
from app.database import engine, Base
from app.models.oral_course import Course, Chapter, Word, UserProgress, PracticeRecord, WordMistake

# 创建所有表
Base.metadata.create_all(bind=engine)
print("✅ 数据库表创建成功")
EOF
```

### 步骤 3: 初始化演示数据

```bash
# 运行初始化脚本
cd /root/backend
python3 -m app.db.init_oral_course
```

**预期输出**：
```
✅ 成功初始化课程: 儿童英语入门
   - 章节数: 3
   - 总单词数: 28
```

### 步骤 4: 重启后端服务

```bash
# 重启后端
pm2 restart backend

# 查看日志
pm2 logs backend --lines 50
```

---

## 📡 API 接口说明

### 1. 获取学习内容
```http
GET /api/oral/course/learning-content/{user_id}?course_id=1
```

**响应示例**：
```json
{
  "chapter": {
    "id": 1,
    "number": 1,
    "name": "问候语",
    "description": "学习基本的英语问候用语"
  },
  "current_word_index": 0,
  "words": [
    {
      "id": 1,
      "content": "Hello",
      "phonetic": "həˈləʊ",
      "translation": "你好",
      "example_sentence": "Hello! How are you?",
      "difficulty": 1
    }
  ],
  "recent_mistakes": [],
  "progress": {
    "total_words_learned": 0,
    "total_practice_time": 0,
    "last_practice_at": null
  }
}
```

### 2. 获取学习进度
```http
GET /api/oral/course/progress/{user_id}?course_id=1
```

### 3. 获取错误单词
```http
GET /api/oral/course/mistakes/{user_id}?limit=10
```

### 4. 获取练习历史
```http
GET /api/oral/course/history/{user_id}?limit=10
```

**响应示例**：
```json
{
  "history": [
    {
      "id": 1,
      "task_id": "xxx",
      "chapter_name": "问候语",
      "start_time": "2026-02-02T10:00:00",
      "duration": 300,
      "total_words": 8,
      "correct_count": 6,
      "wrong_count": 2,
      "average_score": 85.5,
      "summary": "本次学习表现不错！"
    }
  ]
}
```

### 5. 获取练习详情
```http
GET /api/oral/course/detail/{task_id}
```

**响应示例**：
```json
{
  "task_id": "xxx",
  "chapter": {
    "id": 1,
    "name": "问候语"
  },
  "duration": 300,
  "words_practiced": [
    {"content": "Hello", "score": 95.0, "timestamp": "..."}
  ],
  "words_correct": [...],
  "words_wrong": [...],
  "total_words": 8,
  "correct_count": 6,
  "wrong_count": 2,
  "average_score": 85.5,
  "summary": "本次学习表现不错！",
  "conversation_log": [
    {"role": "user", "content": "Hello", "timestamp": "..."},
    {"role": "assistant", "content": "太棒了！", "timestamp": "..."}
  ]
}
```

---

## 🎯 使用流程

### 1. 启动通话（Android 端）

用户在 Android 端选择"口语陪练"模式（callLogic=5），启动通话。

### 2. 后端初始化

后端在 `start_voice_chat` 时：
1. 创建 `OralCourseAgent` 实例
2. 调用 `initialize(user_id, task_id)`
3. 获取当前学习内容
4. 生成欢迎语

### 3. 学习流程

**欢迎语示例**：
```
你好！我是你的英语口语陪练老师 Mary。
今天我们要学习《问候语》。
准备好了吗？说'开始'我们就开始学习啦！
```

**用户说"开始"**：
```
很好！现在我们学习新单词：Hello，中文意思是'你好'，音标是 [həˈləʊ]。
跟我念：Hello
```

**用户说"Hello"**：
```
太棒了！发音非常标准！你得了 95 分！

很好！现在我们学习新单词：Hi，中文意思是'嗨'，音标是 [haɪ]。
跟我念：Hi
```

**如果用户读错**：
```
没关系，再试一次。注意听我的发音：Thank you
```

**学习完成**：
```
恭喜你！今天的学习任务完成了！你表现得非常棒！
```

### 4. 通话结束

通话结束时：
1. 调用 `generate_summary()` 生成摘要
2. 更新用户学习进度
3. 保存练习记录

---

## 📊 演示数据

系统已预置 3 个章节共 28 个单词：

### 第一章：问候语（8个单词）
- Hello, Hi, Good morning, Good afternoon, Good night, Goodbye, Thank you, You're welcome

### 第二章：数字 1-10（10个单词）
- One, Two, Three, Four, Five, Six, Seven, Eight, Nine, Ten

### 第三章：颜色（10个单词）
- Red, Blue, Yellow, Green, Orange, Purple, Pink, Black, White, Brown

---

## 🧪 测试步骤

### 1. 测试 API 接口

```bash
# 获取学习内容
curl http://115.190.148.121:8080/api/oral/course/learning-content/test_user?course_id=1

# 获取学习进度
curl http://115.190.148.121:8080/api/oral/course/progress/test_user?course_id=1
```

### 2. 测试完整流程

1. **启动 Android 应用**，选择口语陪练模式
2. **说"开始"**，AI 开始教第一个单词
3. **跟读单词**，AI 给出评分和反馈
4. **继续学习**，直到完成所有单词
5. **结束通话**，查看学习摘要

### 3. 查看学习记录

```bash
# 查看练习历史
curl http://115.190.148.121:8080/api/oral/course/history/test_user?limit=10

# 查看错误单词
curl http://115.190.148.121:8080/api/oral/course/mistakes/test_user?limit=10
```

---

## 🔧 与现有系统集成

### 需要修改的文件

1. **`volc_rtc_ai.py`** - 在 `start_voice_chat` 中集成课程系统
2. **`oral_eval_stream.py`** - 移除云知声 API 调用，使用课程系统

### 集成方案

在 `volc_rtc_ai.py` 的 `start_voice_chat` 函数中：

```python
# 如果是口语陪练模式
if call_logic == "oral":
    from app.agents.agent_c_oral_course import OralCourseAgent
    
    # 创建课程 Agent
    oral_agent = OralCourseAgent()
    content = oral_agent.initialize(user_id, task_id)
    
    # 生成欢迎语
    welcome_message = oral_agent.get_welcome_message(content)
    
    # 存储到 session
    session.oral_agent = oral_agent
```

在 RTC 回调处理中：

```python
# 处理用户输入
if session.oral_agent:
    response = session.oral_agent.process_user_input(user_text)
    # 发送 AI 回复
    await send_tts(response)
```

在通话结束时：

```python
# 生成摘要
if session.oral_agent:
    summary = await session.oral_agent.generate_summary()
    session.oral_agent.cleanup()
```

---

## 📈 后续优化方向

1. **添加更多课程内容**
   - 动物、水果、身体部位等主题
   - 简单句子和对话

2. **改进评测算法**
   - 使用语音识别 API（如百度、讯飞）
   - 更精确的发音评分

3. **家长端界面**
   - 查看学习报告
   - 查看对话录音
   - 设置学习计划

4. **游戏化元素**
   - 学习积分和奖励
   - 成就系统
   - 排行榜

5. **个性化推荐**
   - 根据错误率调整难度
   - 智能复习计划
   - 个性化学习路径

---

## ❓ 常见问题

### Q1: 如何添加新的课程内容？

修改 `init_oral_course.py`，添加新的章节和单词，然后重新运行初始化脚本。

### Q2: 如何重置用户学习进度？

```sql
DELETE FROM oral_user_progress WHERE user_id = 'xxx';
DELETE FROM oral_practice_records WHERE user_id = 'xxx';
DELETE FROM oral_word_mistakes WHERE user_id = 'xxx';
```

### Q3: 如何查看数据库内容？

```bash
sqlite3 /root/backend/app.db

# 查看课程
SELECT * FROM oral_courses;

# 查看章节
SELECT * FROM oral_chapters;

# 查看单词
SELECT * FROM oral_words;

# 查看用户进度
SELECT * FROM oral_user_progress;
```

### Q4: 评分标准是什么？

- 95分以上：太棒了！发音非常标准！
- 85-94分：很好！发音很不错！
- 70-84分：不错！继续加油！
- 70分以下：没关系，再试一次

---

## 📝 总结

这个系统提供了一个**简单、稳定、易维护**的口语陪练解决方案：

✅ **不依赖第三方 API**（云知声）  
✅ **完整的课程管理**（章节、单词、进度）  
✅ **错误记录和复习**（智能推荐）  
✅ **通话记录和摘要**（家长可查看）  
✅ **即时反馈和鼓励**（提高学习兴趣）  

适合作为 MVP 快速上线，后续可以根据需求逐步优化。
