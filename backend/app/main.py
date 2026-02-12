"""FastAPI主应用"""
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.database import init_db
from app.routers import chat, voice, trtc
from app.routers import memory
from app.routers import volc_rtc_ai
from app.routers import function_calling
from app.routers import volc_function_calling
# from app.routers import oral_eval  # 已禁用 - 不再使用语音评测
# from app.routers import oral_eval_stream  # 已禁用 - 不再使用语音评测
from app.routers import oral_eval_stub  # 存根路由，避免前端 404
from app.routers import oral_course
from app.routers import oral_admin_api
from app.config import settings

from app.database import async_session
from app.models import User, Session

import os

# 创建临时音频文件目录
AUDIO_TEMP_DIR = os.path.join(os.path.dirname(__file__), "routers", "temp_audio")
os.makedirs(AUDIO_TEMP_DIR, exist_ok=True)
print(f"[信息] 音频临时目录: {AUDIO_TEMP_DIR}")

async def _warmup_fast_llm():
    """预热 FastLLM Endpoint，减少首次调用冷启动延迟"""
    try:
        from app.services.chat_service import chat_service
        import time
        t_start = time.perf_counter()
        
        # 发送一个简单的预热请求
        _ = await chat_service.fast_client.chat.completions.create(
            model=chat_service.fast_model,
            messages=[{"role": "user", "content": "你好"}],
            max_tokens=5,
            timeout=10.0
        )
        t_cost = (time.perf_counter() - t_start) * 1000
        print(f"🔥 FastLLM Endpoint 预热完成，耗时: {t_cost:.0f}ms")
    except Exception as e:
        print(f"⚠️ FastLLM 预热失败（不影响正常使用）: {e}")

@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    # 启动时初始化数据库
    await init_db()
    print("✅ 数据库初始化完成")

    async with async_session() as db:
        user = await db.get(User, "guest")
        if not user:
            user = User(id="guest", nickname="游客")
            db.add(user)
            await db.commit()

        session = await db.get(Session, "default")
        if not session:
            session = Session(id="default", user_id="guest", title="默认会话")
            db.add(session)
            await db.commit()

    # 预热 FastLLM Endpoint（后台执行，不阻塞启动）
    import asyncio
    asyncio.create_task(_warmup_fast_llm())

    yield
    # 关闭时清理资源
    print("👋 应用关闭")

app = FastAPI(
    title="心灯 - AI心理健康对话助手",
    description="一个温暖、渐进式的心理健康对话应用",
    version="1.0.0",
    lifespan=lifespan
)

# CORS配置
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 生产环境应该限制
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册路由
app.include_router(chat.router)
app.include_router(voice.router)
app.include_router(trtc.router)
app.include_router(memory.router)
app.include_router(volc_rtc_ai.router)
app.include_router(function_calling.router)
app.include_router(volc_function_calling.router)
# app.include_router(oral_eval.router)  # 已禁用 - 不再使用语音评测
# app.include_router(oral_eval_stream.router)  # 已禁用 - 不再使用语音评测
app.include_router(oral_eval_stub.router)  # 存根路由，避免前端 404
app.include_router(oral_course.router)
app.include_router(oral_admin_api.router)

# 挂载静态文件目录（音频文件）
app.mount("/api/voice/audio", StaticFiles(directory=AUDIO_TEMP_DIR), name="audio")

# 挂载静态文件目录（管理后台）
STATIC_DIR = os.path.join(os.path.dirname(__file__), "static")
os.makedirs(STATIC_DIR, exist_ok=True)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

@app.get("/")
async def root():
    return {
        "name": "心灯 AI",
        "version": "1.0.0",
        "status": "running",
        "message": "欢迎使用心灯AI心理健康对话助手"
    }

@app.get("/health")
async def health_check():
    return {"status": "healthy"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8080,
        reload=settings.DEBUG
    )
