# 心灯 AI - 医疗心理对话助手

一个温暖、渐进式的心理健康对话应用，类似 Kimi/DeepSeek 的移动端界面风格。

## 🌟 核心功能

### 对话特性
- **温暖渐进式问诊**：以故事/类比 + 渐进式询问的方式帮助用户探索问题
- **快捷回复**：每次AI回复后提供3个快捷回复选项
- **超时主动跟进**：
  - 60秒无回复 → AI主动发送关怀消息
  - 90秒无回复 → 更主动的心理辅导消息
  - 每次超时后增加30秒等待时间
- **输入检测**：用户开始输入时自动停止计时器
- **危机检测**：识别自杀/自伤等危机关键词，触发紧急流程

### 长上下文记忆
- 对话摘要自动生成并存储
- 情绪标签提取
- PHQ-9 风险评估
- RAG 检索历史对话上下文

## 🛠️ 技术栈

### 后端
- **框架**: FastAPI
- **数据库**: SQLite + SQLAlchemy (异步)
- **LLM**: OpenAI API 兼容 (支持 DeepSeek 等)

### 前端
- **框架**: React 18 + Vite
- **UI**: TailwindCSS
- **状态管理**: Zustand
- **动画**: Framer Motion

## 📦 快速开始

### 1. 克隆项目
```bash
cd e:\hqyj\AI-医疗助手
```

### 2. 配置后端

```bash
# 进入后端目录
cd backend

# 创建虚拟环境
python -m venv venv
.\venv\Scripts\activate  # Windows
# source venv/bin/activate  # Linux/Mac

# 安装依赖
pip install -r requirements.txt

# 配置环境变量
copy .env.example .env
# 编辑 .env 文件，填入你的 API Key
```

编辑 `.env` 文件：
```env
# 使用 OpenAI
OPENAI_API_KEY=sk-your-api-key
OPENAI_BASE_URL=https://api.openai.com/v1
MODEL_NAME=gpt-3.5-turbo

# 或使用 DeepSeek
# OPENAI_API_KEY=your-deepseek-key
# OPENAI_BASE_URL=https://api.deepseek.com/v1
# MODEL_NAME=deepseek-chat
```

启动后端：
```bash
python -m uvicorn app.main:app --reload --port 8000
```

### 3. 配置前端

```bash
# 进入前端目录
cd frontend

# 安装依赖
npm install

# 启动开发服务器
npm run dev
```

### 4. 访问应用

打开浏览器访问: http://localhost:3000

## 📱 界面预览

### 首页
- 类似 Kimi 的深色主题
- 快速开始对话选项
- 历史会话列表
- 底部功能快捷入口

### 对话页
- 消息气泡（用户/AI区分）
- 快捷回复按钮
- 实时计时器显示
- 危机警报弹窗

## 🔧 API 接口

### 用户
- `POST /api/chat/users` - 创建用户
- `GET /api/chat/users/{user_id}` - 获取用户信息

### 会话
- `POST /api/chat/sessions` - 创建会话
- `GET /api/chat/sessions` - 获取会话列表
- `GET /api/chat/sessions/{session_id}` - 获取会话历史

### 消息
- `POST /api/chat/sessions/{session_id}/messages` - 发送消息
- `POST /api/chat/sessions/{session_id}/timeout` - 触发超时消息
- `POST /api/chat/sessions/{session_id}/typing` - 更新输入状态

## ⚠️ 免责声明

本应用仅供参考和陪伴使用，**不能替代专业医疗诊断和治疗**。

如果您或他人正在经历心理危机，请立即联系专业帮助：
- 📞 北京心理危机热线：010-82951332
- 📞 全国心理援助热线：400-161-9995

## 📄 许可证

MIT License
