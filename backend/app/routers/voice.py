import json
import asyncio
import base64
import io
import time
import subprocess
import sys
import shutil
import uuid
import os
import re
from typing import Optional
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from zhipuai import ZhipuAI
from app.database import get_db
from app.services.chat_service import chat_service
from app.config import settings

# Windows 下需要 ProactorEventLoop 来支持子进程
if sys.platform == 'win32':
    asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())

router = APIRouter(prefix="/api/voice", tags=["voice"])


def get_wav_duration_seconds(wav_path: str) -> float:
    try:
        with open(wav_path, "rb") as f:
            header = f.read(44)
        if len(header) < 44:
            return 0.0

        num_channels = int.from_bytes(header[22:24], "little")
        sample_rate = int.from_bytes(header[24:28], "little")
        bits_per_sample = int.from_bytes(header[34:36], "little")
        data_size = int.from_bytes(header[40:44], "little")

        if num_channels <= 0 or sample_rate <= 0 or bits_per_sample <= 0:
            return 0.0
        bytes_per_sample = (bits_per_sample // 8) * num_channels
        if bytes_per_sample <= 0:
            return 0.0
        return float(data_size) / float(sample_rate * bytes_per_sample)
    except Exception:
        return 0.0

# 初始化智谱 AI 客户端
zhipu_client = ZhipuAI(api_key=settings.ZHIPU_API_KEY)

# 查找 ffmpeg 路径
FFMPEG_PATH = shutil.which('ffmpeg') or shutil.which('ffmpeg.exe')
if not FFMPEG_PATH:
    print("[警告] 未找到 ffmpeg，音频转码功能将不可用")
else:
    print(f"[信息] 找到 ffmpeg: {FFMPEG_PATH}")

# 创建临时音频文件目录
AUDIO_TEMP_DIR = os.path.join(os.path.dirname(__file__), "temp_audio")
os.makedirs(AUDIO_TEMP_DIR, exist_ok=True)
print(f"[信息] 音频临时目录: {AUDIO_TEMP_DIR}")

from fastapi.staticfiles import StaticFiles

# 挂载静态文件目录
router.mount("/audio", StaticFiles(directory=AUDIO_TEMP_DIR), name="audio")

@router.websocket("/ws/{session_id}")
async def voice_websocket(websocket: WebSocket, session_id: str, db: AsyncSession = Depends(get_db)):
    await websocket.accept()
    print(f"🚀 [GLM-4-Voice 端到端] 连接会话: {session_id}")
    
    # 音频缓冲区
    audio_buffer = io.BytesIO()
    audio_bytes_received = 0
    # 当前处理任务
    current_task: Optional[asyncio.Task] = None
    # 当前生成轮次标识（用于丢弃旧包/确认打断）
    current_generation_id: Optional[str] = None

    async def convert_webm_to_wav(webm_content: bytes) -> bytes:
        """使用同步 subprocess 包装在 asyncio.to_thread 中转码"""
        # 已是 WAV（RIFF），直接返回，避免重复转码
        if webm_content[:4] == b'RIFF':
            return webm_content
        if not FFMPEG_PATH:
            print("[错误] ffmpeg 不可用，无法转码")
            return webm_content
        
        def _convert_sync():
            try:
                print(f"[转码] 输入 WebM 大小: {len(webm_content)} bytes")
                result = subprocess.run(
                    [FFMPEG_PATH, '-i', 'pipe:0', '-f', 'wav', '-ar', '16000', '-ac', '1', 'pipe:1'],
                    input=webm_content,
                    capture_output=True,
                    timeout=30
                )
                
                if result.returncode != 0:
                    print(f"[转码失败] 返回码: {result.returncode}")
                    print(f"[转码失败] 错误信息: {result.stderr.decode('utf-8', errors='ignore')}")
                    return webm_content
                
                print(f"[转码成功] 输出 WAV 大小: {len(result.stdout)} bytes")
                return result.stdout
            except subprocess.TimeoutExpired:
                print("[转码超时] ffmpeg 运行超过 30 秒")
                return webm_content
            except FileNotFoundError:
                print(f"[致命错误] 未找到 ffmpeg: {FFMPEG_PATH}")
                return webm_content
            except Exception as e:
                print(f"[转码异常] 类型: {type(e).__name__}")
                print(f"[转码异常] 信息: {str(e)}")
                return webm_content
        
        return await asyncio.to_thread(_convert_sync)

    def _ffmpeg_path(p: str) -> str:
        # ffmpeg concat list 更偏好使用 / 分隔符
        return p.replace('\\', '/')

    async def concat_wav_files_to_mp3(wav_filepaths: list[str], mp3_filepath: str, *, skip_seconds: float = 0.0) -> bool:
        """将多段 WAV 合并后转为单个 MP3，减少前端分段播放停顿感"""
        if not FFMPEG_PATH:
            return False
        if not wav_filepaths:
            return False
        if len(wav_filepaths) == 1:
            return await convert_wav_file_to_mp3(wav_filepaths[0], mp3_filepath, skip_seconds=skip_seconds)

        def _convert_sync() -> bool:
            list_path = os.path.join(AUDIO_TEMP_DIR, f"concat_{uuid.uuid4().hex}.txt")
            try:
                with open(list_path, 'w', encoding='utf-8') as f:
                    for p in wav_filepaths:
                        f.write("file '")
                        f.write(_ffmpeg_path(p))
                        f.write("'\n")

                cmd = [
                    FFMPEG_PATH,
                    '-y',
                    '-f',
                    'concat',
                    '-safe',
                    '0',
                    '-i',
                    list_path,
                ]

                # 首段裁剪（concat 输入下只能放在 -i 之后）
                if skip_seconds and skip_seconds > 0:
                    cmd += ['-ss', str(skip_seconds)]

                cmd += [
                    '-vn',
                    '-codec:a',
                    'libmp3lame',
                    '-ar',
                    '16000',
                    '-ac',
                    '1',
                    '-b:a',
                    '32k',
                    mp3_filepath,
                ]

                result = subprocess.run(cmd, capture_output=True, timeout=30)
                if result.returncode != 0:
                    print(f"[mp3合并转码失败] 返回码: {result.returncode}")
                    print(f"[mp3合并转码失败] 错误信息: {result.stderr.decode('utf-8', errors='ignore')}")
                    return False
                return True
            except Exception as e:
                print(f"[mp3合并转码异常] {type(e).__name__}: {e}")
                return False
            finally:
                try:
                    if os.path.exists(list_path):
                        os.remove(list_path)
                except Exception:
                    pass

        return await asyncio.to_thread(_convert_sync)

    async def convert_wav_file_to_mp3(wav_filepath: str, mp3_filepath: str, *, skip_seconds: float = 0.0) -> bool:
        """将 WAV 文件转码为低码率 MP3，用于客户端更稳定播放"""
        if not FFMPEG_PATH:
            return False

        def _convert_sync() -> bool:
            try:
                cmd = [
                    FFMPEG_PATH,
                    "-y",
                ]

                # 仅用于首段去掉前置嘟嘟声/静音，放在 -i 之前可以加速 seek
                if skip_seconds and skip_seconds > 0:
                    cmd += ["-ss", str(skip_seconds)]

                cmd += [
                    "-i",
                    wav_filepath,
                    "-vn",
                    "-codec:a",
                    "libmp3lame",
                    "-ar",
                    "16000",
                    "-ac",
                    "1",
                    "-b:a",
                    "32k",
                    mp3_filepath,
                ]
                result = subprocess.run(
                    cmd,
                    capture_output=True,
                    timeout=30,
                )
                if result.returncode != 0:
                    print(f"[mp3转码失败] 返回码: {result.returncode}")
                    print(f"[mp3转码失败] 错误信息: {result.stderr.decode('utf-8', errors='ignore')}")
                    return False
                return True
            except Exception as e:
                print(f"[mp3转码异常] {type(e).__name__}: {e}")
                return False

        return await asyncio.to_thread(_convert_sync)

    try:
        # 心跳保持任务
        async def heartbeat():
            try:
                while True:
                    await asyncio.sleep(20)
                    await websocket.send_text(json.dumps({"type": "ping"}))
            except:
                pass
        
        heartbeat_task = asyncio.create_task(heartbeat())

        while True:
            data = await websocket.receive_text()
            message = json.loads(data)
            
            if message["type"] == "pong":
                continue
            
            if message["type"] == "start":
                print(f"会话开始: {session_id}")
                await websocket.send_text(json.dumps({"type": "status", "status": "listening"}))
                
            elif message["type"] == "audio":
                # 累积音频数据
                seq = message.get("seq")
                audio_data = base64.b64decode(message["data"])
                audio_buffer.write(audio_data)
                audio_bytes_received += len(audio_data)
                if seq:
                    print(f"[ws audio] seq={seq} bytes={len(audio_data)} total={audio_bytes_received}")
                else:
                    print(f"[ws audio] bytes={len(audio_data)} total={audio_bytes_received}")
                
            elif message["type"] == "interrupt":
                print("⚠️ 收到打断信号，取消当前任务")
                interrupt_id = message.get("interrupt_id") or str(uuid.uuid4())
                canceled_generation_id = current_generation_id
                if current_task and not current_task.done():
                    current_task.cancel()
                # 立即回 ack：前端据此进入冷却/丢弃旧音频
                await websocket.send_text(json.dumps({
                    "type": "interrupt_ack",
                    "interrupt_id": interrupt_id,
                    "canceled_generation_id": canceled_generation_id
                }))
                await websocket.send_text(json.dumps({
                    "type": "status",
                    "status": "listening",
                    "generation_id": canceled_generation_id
                }))
                audio_buffer = io.BytesIO()
                current_generation_id = None

            elif message["type"] == "system_instruction":
                # 端到端语音接口目前不直接使用该指令，先安全忽略，避免客户端发此消息导致服务端异常
                instruction = message.get("instruction")
                print(f"[system_instruction] {instruction}")

            elif message["type"] == "speech_end":
                # 用户说话结束，启动端到端处理任务
                if current_task and not current_task.done():
                    current_task.cancel()
 
                # 新一轮生成的 generation_id
                current_generation_id = str(uuid.uuid4())
                this_generation_id = current_generation_id

                audio_buffer.seek(0)
                buf_size = len(audio_buffer.read())
                audio_buffer.seek(0)
                print(f"[ws speech_end] buffer_size={buf_size} total_received={audio_bytes_received} generation_id={this_generation_id}")
                
                async def process_voice_e2e():
                    nonlocal audio_buffer
                    try:
                        # 任务内使用自身 task 引用，避免 current_task 被新任务覆盖导致检查失效
                        this_task = asyncio.current_task()
                        print(f"[process_voice_e2e] start generation_id={this_generation_id}")
                        await websocket.send_text(json.dumps({"type": "status", "status": "thinking"}))
                         
                        audio_buffer.seek(0)
                        audio_content = audio_buffer.read()
                        if not audio_content:
                            print("[警告] 音频缓冲区为空")
                            await websocket.send_text(json.dumps({"type": "status", "status": "listening", "generation_id": this_generation_id}))
                            return
                        
                        print(f"[音频输入] 原始数据大小: {len(audio_content)} bytes")
                        
                        # 重置缓冲区准备下一次
                        audio_buffer = io.BytesIO()
                        
                        # 1. 音频转码 (webm -> wav)
                        wav_content = await convert_webm_to_wav(audio_content)
                        
                        if len(wav_content) == 0:
                            print("[错误] 转码后数据为空，跳过此次请求")
                            await websocket.send_text(json.dumps({"type": "status", "status": "listening", "generation_id": this_generation_id}))
                            return
                        
                        # 2. 将音频转为 Base64
                        base64_audio = base64.b64encode(wav_content).decode("utf-8")
                        print(f"[编码] Base64 长度: {len(base64_audio)}")
                        
                        print(f"正在调用 GLM-4-Voice 端到端接口...")
                        
                        # 流式模式：同时获取文本和音频
                        def call_zhipu_stream():
                            return zhipu_client.chat.completions.create(
                                model="glm-4-voice",
                                messages=[
                                    {
                                        "role": "user",
                                        "content": [
                                            {
                                                "type": "input_audio",
                                                "input_audio": {
                                                    "data": base64_audio,
                                                    "format": "wav"
                                                }
                                            }
                                        ]
                                    }
                                ],
                                stream=True
                            )

                        response_stream = await asyncio.to_thread(call_zhipu_stream)
                        
                        full_ai_content = ""
                        audio_seq = 0

                        pending_wav_files: list[str] = []
                        pending_first_wav_url: Optional[str] = None
                        pending_text_hint = ""
                        pending_audio_seconds = 0.0
                        min_flush_seconds = 1.2
                        # 仅按“句末标点”断句，避免句中出现过标点就提前切段
                        end_punct_re = re.compile(r"[。！？?!]$")

                        async def flush_pending_audio():
                            nonlocal audio_seq, pending_wav_files, pending_first_wav_url, pending_text_hint, pending_audio_seconds
                            if not pending_wav_files:
                                return

                            wav_files_to_cleanup = list(pending_wav_files)

                            audio_stem = f"audio_{uuid.uuid4().hex}"
                            mp3_filename = f"{audio_stem}.mp3"
                            mp3_filepath = os.path.join(AUDIO_TEMP_DIR, mp3_filename)

                            mp3_ok = await concat_wav_files_to_mp3(
                                pending_wav_files,
                                mp3_filepath,
                                skip_seconds=1.8 if audio_seq == 0 else 0.0,
                            )
                            if mp3_ok:
                                mp3_url = f"http://10.0.0.181:8001/api/voice/audio/{mp3_filename}"
                                print(f"💾 MP3 已保存: {mp3_filepath}, URL: {mp3_url}")
                                await websocket.send_text(json.dumps({
                                    'type': 'status',
                                    'status': 'speaking',
                                    'generation_id': this_generation_id
                                }))
                                audio_seq += 1
                                await websocket.send_text(json.dumps({
                                    'type': 'audio_response',
                                    'generation_id': this_generation_id,
                                    'seq': audio_seq,
                                    'data': None,
                                    'url': pending_first_wav_url,
                                    'url_mp3': mp3_url,
                                    'text': pending_text_hint
                                }))

                            for p in wav_files_to_cleanup:
                                try:
                                    if p and os.path.exists(p):
                                        os.remove(p)
                                except Exception:
                                    pass

                            pending_wav_files = []
                            pending_first_wav_url = None
                            pending_text_hint = ""
                            pending_audio_seconds = 0.0

                        await websocket.send_text(json.dumps({
                            "type": "generation_start",
                            "generation_id": this_generation_id
                        }))
                        await websocket.send_text(json.dumps({
                            "type": "transcript",
                            "text": "开始处理音频流...",
                            "generation_id": this_generation_id
                        }))
                        
                        first_audio_chunk = True  # 标记第一个音频分片
                        audio_seq = 0
                        
                        for chunk in response_stream:
                            # 检查任务是否被取消
                            if (this_task and this_task.cancelled()) or (this_generation_id != current_generation_id):
                                print("[打断] 任务已取消，停止发送数据")
                                break
                            
                            # 更频繁地让出控制权（从 0.001s），确保打断信号能及时响应
                            await asyncio.sleep(0.001)
                            
                            # 再次检查任务是否被取消（让出控制权后）
                            if (this_task and this_task.cancelled()) or (this_generation_id != current_generation_id):
                                print("[打断] 任务已取消（让出控制权后），停止发送数据")
                                break
                            
                            delta = chunk.choices[0].delta
                            
                            # 处理文本
                            if hasattr(delta, 'content') and delta.content:
                                full_ai_content += delta.content
                                pending_text_hint += delta.content
                                await websocket.send_text(json.dumps({
                                    "type": "text_delta",
                                    "text": delta.content,
                                    "generation_id": this_generation_id
                                }))
                            
                            # 处理音频
                            if hasattr(delta, 'audio') and delta.audio:
                                audio_chunk = delta.audio
                                if hasattr(audio_chunk, 'data') and audio_chunk.data:
                                    audio_data = audio_chunk.data
                                    
                                    # 保留完整的 WAV 格式（不去掉 WAV 头）
                                    print(f"📤 发送音频分片 (含 WAV 头): {len(audio_data)} bytes")
                                    
                                    # 保存 WAV 音频到临时文件（后续会合并成更少的 MP3 段）
                                    audio_bytes = base64.b64decode(audio_data)
                                    audio_stem = f"audio_{uuid.uuid4().hex}"
                                    audio_filename = f"{audio_stem}.wav"
                                    audio_filepath = os.path.join(AUDIO_TEMP_DIR, audio_filename)
                                    with open(audio_filepath, "wb") as f:
                                        f.write(audio_bytes)
                                    audio_url = f"http://10.0.0.181:8001/api/voice/audio/{audio_filename}"
                                    print(f"💾 音频已保存: {audio_filepath}, URL: {audio_url}")
                                    print(f"🔍 音频格式检查: 前16字节 = {audio_bytes[:16].hex()}")

                                    pending_wav_files.append(audio_filepath)
                                    pending_audio_seconds += get_wav_duration_seconds(audio_filepath)
                                    if not pending_first_wav_url:
                                        pending_first_wav_url = audio_url

                                    # 合并策略：仅当累计文本末尾是句末标点才 flush（更符合人类停顿）
                                    should_flush = False
                                    if (
                                        pending_text_hint
                                        and end_punct_re.search(pending_text_hint.strip())
                                        and pending_audio_seconds >= min_flush_seconds
                                    ):
                                        should_flush = True

                                    if should_flush:
                                        await flush_pending_audio()
                        
                        print(f"AI 最终回复文本: {full_ai_content}")

                        # flush 最后一批未发送的音频
                        await flush_pending_audio()
                        
                        # 4. 保存对话历史到数据库 (异步)
                        if full_ai_content:
                            async def save_history():
                                try:
                                    # 注意：这里需要根据实际情况构造 User 消息，因为端到端没返回 User 的转写
                                    # 暂时记为 [语音输入]
                                    await chat_service.save_message(db, session_id, "user", "[语音输入]")
                                    await chat_service.save_message(db, session_id, "assistant", full_ai_content)
                                    print(f"✅ 对话历史已同步到数据库: {session_id}")
                                except Exception as e:
                                    print(f"❌ 保存对话历史失败: {e}")
                            
                            asyncio.create_task(save_history())
                        
                        await websocket.send_text(json.dumps({"type": "status", "status": "listening", "generation_id": this_generation_id}))
                        
                    except asyncio.CancelledError:
                        print("任务已取消")
                    except Exception as e:
                        print(f"端到端处理异常: {e}")
                        await websocket.send_text(json.dumps({"type": "error", "message": str(e)}))
                        await websocket.send_text(json.dumps({"type": "status", "status": "listening", "generation_id": this_generation_id}))

                current_task = asyncio.create_task(process_voice_e2e())
                
            elif message["type"] == "end":
                if current_task and not current_task.done():
                    current_task.cancel()
                break
                
    except WebSocketDisconnect:
        print("WebSocket 断开")
    finally:
        if heartbeat_task:
            heartbeat_task.cancel()
        audio_buffer.close()
