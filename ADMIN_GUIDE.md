# 口语陪练课程管理后台 - 使用指南

## 快速上传代码

### Windows 用户

```powershell
cd e:\hqyj\AI-医疗助手
.\upload_oral_course.ps1
```

### Linux/Mac 用户

```bash
cd /path/to/AI-医疗助手
bash upload_oral_course.sh
```

---

## 部署步骤

### 1. 上传代码（已完成）

运行上传脚本后，以下文件会被上传到服务器：
- `app/models/oral_course.py` - 数据库模型
- `app/services/oral_course_service.py` - 业务逻辑
- `app/agents/agent_c_oral_course.py` - 课程 Agent
- `app/routers/oral_course.py` - API 路由
- `app/routers/oral_admin.py` - 管理后台
- `app/db/init_oral_course.py` - 数据初始化
- `app/main.py` - 主应用

### 2. SSH 登录服务器

```bash
ssh root@115.190.148.121
cd /root/backend
```

### 3. 创建数据库表

```bash
python3 << 'EOF'
from app.database import engine, Base
from app.models.oral_course import Course, Chapter, Word, UserProgress, PracticeRecord, WordMistake

Base.metadata.create_all(bind=engine)
print("数据库表创建成功")
EOF
```

### 4. 初始化演示数据

```bash
python3 -m app.db.init_oral_course
```

**预期输出**：
```
成功初始化课程: 儿童英语入门
   - 章节数: 3
   - 总单词数: 28
```

### 5. 重启后端服务

```bash
pm2 restart backend
pm2 logs backend --lines 20
```

---

## 访问管理后台

### 主页面

```
http://115.190.148.121:8080/api/oral/admin/
```

### 功能模块

1. **总览** - 数据统计（课程数、用户数、练习记录等）
2. **课程管理** - 查看所有课程和章节
3. **用户进度** - 查看每个用户的学习进度
4. **练习记录** - 查看最近的练习记录
5. **错误统计** - 查看高频错误单词

---

## 界面预览

### 总览页面
显示以下统计数据：
- 课程数
- 章节数
- 单词数
- 学习用户数
- 练习记录数
- 总学习时长（分钟）

### 课程管理
表格显示：
- 课程名称和描述
- 难度等级
- 章节数
- 单词数
- 启用状态

### 用户进度
表格显示：
- 用户ID
- 当前学习章节
- 学习进度（当前单词/总单词）
- 总学习单词数
- 总练习时长
- 最后学习时间

### 练习记录
表格显示：
- 用户ID
- 学习章节
- 开始时间
- 练习时长
- 单词数
- 正确率
- 平均分
- 详情链接（可查看完整对话记录）

### 错误统计
表格显示：
- 单词内容
- 中文翻译
- 音标
- 错误次数
- 错误用户数

---

## API 接口

### 统计数据
```
GET /api/oral/admin/stats
```

### 课程列表
```
GET /api/oral/admin/courses
```

### 用户列表
```
GET /api/oral/admin/users
```

### 练习记录
```
GET /api/oral/admin/records?limit=20
```

### 错误统计
```
GET /api/oral/admin/mistakes?limit=30
```

### 记录详情
```
GET /api/oral/admin/record/{task_id}
```

---

## 数据库查询

如需直接查询数据库：

```bash
ssh root@115.190.148.121
sqlite3 /root/backend/app.db

# 查看所有表
.tables

# 查看课程
SELECT * FROM oral_courses;

# 查看章节
SELECT * FROM oral_chapters;

# 查看单词
SELECT * FROM oral_words LIMIT 10;

# 查看用户进度
SELECT * FROM oral_user_progress;

# 查看练习记录
SELECT * FROM oral_practice_records ORDER BY start_time DESC LIMIT 5;

# 查看错误统计
SELECT w.content, COUNT(*) as error_count 
FROM oral_word_mistakes m 
JOIN oral_words w ON m.word_id = w.id 
GROUP BY w.content 
ORDER BY error_count DESC 
LIMIT 10;
```

---

## 常见问题

### Q1: 管理后台无法访问？

检查后端服务是否正常运行：
```bash
pm2 status
pm2 logs backend
```

### Q2: 数据不显示？

确认数据库表已创建并初始化：
```bash
sqlite3 /root/backend/app.db "SELECT COUNT(*) FROM oral_courses;"
```

### Q3: 如何重置所有数据？

```bash
ssh root@115.190.148.121
cd /root/backend

# 删除所有数据
python3 << 'EOF'
from app.database import SessionLocal
from app.models.oral_course import *

db = SessionLocal()
db.query(WordMistake).delete()
db.query(PracticeRecord).delete()
db.query(UserProgress).delete()
db.query(Word).delete()
db.query(Chapter).delete()
db.query(Course).delete()
db.commit()
db.close()
print("所有数据已删除")
EOF

# 重新初始化
python3 -m app.db.init_oral_course
```

### Q4: 如何添加新课程？

编辑 `app/db/init_oral_course.py`，添加新的课程、章节和单词，然后重新运行初始化脚本。

---

## 界面特点

- 简洁清爽的设计
- 无渐变色和 emoji
- 响应式布局
- 表格数据展示
- 实时数据加载
- 详情页面支持

---

## 技术栈

- **后端**: FastAPI + SQLAlchemy
- **数据库**: SQLite
- **前端**: 原生 HTML + CSS + JavaScript
- **样式**: 简洁扁平化设计

---

## 下一步

1. 访问管理后台验证功能
2. 测试各个数据模块
3. 查看练习记录详情
4. 根据需要调整界面样式
