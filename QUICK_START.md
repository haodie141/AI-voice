# 口语陪练课程系统 - 快速开始指南

## 🎯 系统特点

✅ **不依赖云知声 API** - 完全使用文本相似度评测  
✅ **课程管理** - 按章节组织的英语学习内容  
✅ **进度跟踪** - 自动记录学习进度  
✅ **错误复习** - 智能推荐需要加强的单词  
✅ **学习报告** - 自动生成摘要供家长查看  

---

## 🚀 一键部署

### Windows 用户

```powershell
# 在 PowerShell 中运行
cd e:\hqyj\AI-医疗助手
.\deploy_oral_course.ps1
```

### Linux/Mac 用户

```bash
# 在终端中运行
cd /path/to/AI-医疗助手
bash deploy_oral_course.sh
```

---

## 🧪 测试系统

部署完成后，运行测试脚本验证系统是否正常：

```bash
python test_oral_course.py
```

**预期输出**：
```
🧪 口语陪练课程管理系统 - 测试脚本
测试服务器: http://115.190.148.121:8080
测试用户ID: test_user_001

============================================================
  0. 测试服务健康状态
============================================================
✅ 服务正常运行

============================================================
  1. 获取学习内容
============================================================
✅ 成功获取学习内容

当前章节: 问候语
章节描述: 学习基本的英语问候用语
当前单词索引: 0
章节单词数: 8

前3个单词:
  - Hello (你好) [həˈləʊ]
  - Hi (嗨) [haɪ]
  - Good morning (早上好) [ɡʊd ˈmɔːnɪŋ]

...
```

---

## 📱 Android 端使用

### 1. 启动口语陪练模式

在 Android 应用中选择 **口语陪练模式**（callLogic=5）

### 2. 对话流程示例

**AI 欢迎语**：
```
你好！我是你的英语口语陪练老师 Mary。
今天我们要学习《问候语》。
准备好了吗？说'开始'我们就开始学习啦！
```

**用户**: "开始"

**AI**:
```
很好！现在我们学习新单词：Hello，中文意思是'你好'，音标是 [həˈləʊ]。
跟我念：Hello
```

**用户**: "Hello"

**AI**:
```
太棒了！发音非常标准！你得了 95 分！

很好！现在我们学习新单词：Hi，中文意思是'嗨'，音标是 [haɪ]。
跟我念：Hi
```

**用户**: "Hi"

**AI**:
```
很好！发音很不错！你得了 88 分！

现在我们学习新单词：Good morning...
```

### 3. 学习完成

当本章节所有单词学习完成后：

**AI**:
```
恭喜你！今天的学习任务完成了！你表现得非常棒！
```

通话结束后，系统会自动生成学习摘要。

---

## 📊 查看学习报告

### 方法 1: 通过 API 查询

```bash
# 查看学习历史
curl http://115.190.148.121:8080/api/oral/course/history/用户ID?limit=10

# 查看错误单词
curl http://115.190.148.121:8080/api/oral/course/mistakes/用户ID?limit=10

# 查看详细记录
curl http://115.190.148.121:8080/api/oral/course/detail/任务ID
```

### 方法 2: 查看数据库

```bash
ssh root@115.190.148.121
sqlite3 /root/backend/app.db

# 查看练习记录
SELECT * FROM oral_practice_records ORDER BY start_time DESC LIMIT 5;

# 查看用户进度
SELECT * FROM oral_user_progress WHERE user_id = '用户ID';
```

---

## 📚 课程内容

系统预置了 3 个章节共 28 个单词：

### 第一章：问候语（8个）
Hello, Hi, Good morning, Good afternoon, Good night, Goodbye, Thank you, You're welcome

### 第二章：数字 1-10（10个）
One, Two, Three, Four, Five, Six, Seven, Eight, Nine, Ten

### 第三章：颜色（10个）
Red, Blue, Yellow, Green, Orange, Purple, Pink, Black, White, Brown

---

## 🔧 添加新课程内容

### 1. 编辑初始化脚本

编辑 `backend/app/db/init_oral_course.py`，添加新的章节和单词：

```python
# 第四章：动物
chapter4 = Chapter(
    course_id=course.id,
    chapter_number=4,
    name="动物",
    description="学习常见的动物单词",
    is_active=True
)
db.add(chapter4)
db.flush()

words_chapter4 = [
    {
        "word_number": 1,
        "content": "Cat",
        "phonetic": "kæt",
        "translation": "猫",
        "example_sentence": "I have a cat.",
        "difficulty": 1
    },
    # 添加更多单词...
]

for word_data in words_chapter4:
    word = Word(chapter_id=chapter4.id, **word_data)
    db.add(word)
```

### 2. 重新初始化数据

```bash
ssh root@115.190.148.121
cd /root/backend

# 删除旧数据（可选）
python3 << 'EOF'
from app.database import SessionLocal
from app.models.oral_course import Course
db = SessionLocal()
db.query(Course).delete()
db.commit()
db.close()
EOF

# 重新初始化
python3 -m app.db.init_oral_course
```

---

## 📈 学习摘要示例

系统会在每次通话结束后自动生成摘要：

```
本次口语陪练学习摘要：

📚 学习时长：5 分钟
📝 练习单词：8 个
✅ 正确：6 个
❌ 错误：2 个
📊 平均分数：85.5 分

需要加强的单词：Good afternoon, You're welcome

👍 表现不错！继续努力！
```

---

## ❓ 常见问题

### Q1: 如何重置用户学习进度？

```bash
ssh root@115.190.148.121
sqlite3 /root/backend/app.db

DELETE FROM oral_user_progress WHERE user_id = '用户ID';
DELETE FROM oral_practice_records WHERE user_id = '用户ID';
DELETE FROM oral_word_mistakes WHERE user_id = '用户ID';
```

### Q2: 评分标准是什么？

系统使用文本相似度算法评分：
- **95分以上**: 太棒了！发音非常标准！
- **85-94分**: 很好！发音很不错！
- **70-84分**: 不错！继续加油！
- **70分以下**: 没关系，再试一次

### Q3: 如何查看完整对话记录？

```bash
# 通过 API 查询
curl http://115.190.148.121:8080/api/oral/course/detail/任务ID

# 返回的 JSON 中包含 conversation_log 字段
```

### Q4: 系统支持多少用户同时使用？

理论上支持无限用户，每个用户的学习进度独立存储。

---

## 🎯 下一步计划

1. **集成到 RTC 通话流程**
   - 修改 `volc_rtc_ai.py`
   - 在通话开始时初始化课程 Agent
   - 在通话结束时生成摘要

2. **添加家长端界面**
   - 查看学习报告
   - 设置学习计划
   - 查看对话录音

3. **优化评测算法**
   - 集成语音识别 API
   - 更精确的发音评分

4. **添加更多课程内容**
   - 水果、蔬菜、身体部位等
   - 简单句子和对话

---

## 📞 技术支持

如有问题，请查看详细文档：
- **完整文档**: `ORAL_COURSE_DEMO.md`
- **API 文档**: http://115.190.148.121:8080/docs

---

## ✅ 检查清单

部署完成后，请确认以下项目：

- [ ] 文件已成功上传到服务器
- [ ] 数据库表已创建
- [ ] 演示数据已初始化（28个单词）
- [ ] 后端服务已重启
- [ ] API 接口测试通过
- [ ] Android 端可以正常启动通话

全部完成后，系统即可投入使用！🎉
