
import os

file_path = r"e:\hqyj\AI-医疗助手\backend\app\routers\volc_rtc_ai.py"

with open(file_path, 'r', encoding='utf-8') as f:
    content = f.read()

# 1. 修复回调地址下发逻辑
old_callback_if = 'if settings.VOLC_VOICECHAT_SERVER_MESSAGE_URL and (not req.use_traditional_voice or (requested_call_logic == "workflow" and workflow_enabled)):'
new_callback_if = 'if settings.VOLC_VOICECHAT_SERVER_MESSAGE_URL:'

if old_callback_if in content:
    content = content.replace(old_callback_if, new_callback_if)
    print("✅ Fixed callback URL logic.")
else:
    print("❌ Could not find callback URL logic string.")

# 2. 修复 Transcript 中的计时逻辑
old_transcript_latency = 'if session.call_logic != "workflow" and not session.traditional_latency_recorded:'
new_transcript_latency = 'if not session.traditional_latency_recorded:'

if old_transcript_latency in content:
    content = content.replace(old_transcript_latency, new_transcript_latency)
    # 修改日志输出，使其更通用
    content = content.replace('print(f"⏱️ [Latency Trace] Traditional Mode (S2S) Response Latency: {latency:.2f}ms")', 
                             'print(f"⏱️ [Latency Trace] {session.call_logic.upper()} Mode S2S Transcript Latency: {latency:.2f}ms")')
    print("✅ Fixed Transcript latency logic.")

# 3. 修复 Stage 中的计时逻辑
old_stage_latency = 'if session.call_logic != "workflow" and not session.traditional_latency_recorded:'
# 此时 content 中可能已经把上面的替换过了，所以这里用 new_transcript_latency
if new_transcript_latency in content:
    # 针对 Stage 块的特定替换
    content = content.replace('print(f"⏱️ [Latency Trace] Traditional Mode Total Latency (UserEnd -> Playback): {total_latency:.2f}ms (LLM+TTS: {llm_only:.2f}ms)")',
                             'print(f"⏱️ [Latency Trace] Total S2S Latency ({session.call_logic.upper()}, UserEnd -> Playback): {total_latency:.2f}ms (Proc: {llm_only:.2f}ms)")')
    print("✅ Fixed Stage latency logic.")

# 4. 增加启动日志
old_session_start = '_active_sessions[task_id] = VoiceSessionState('
new_session_start = 'print(f"🚀 [Session Start] TaskID={task_id}, Mode={call_logic}")\n    _active_sessions[task_id] = VoiceSessionState('

if old_session_start in content and '🚀 [Session Start]' not in content:
    content = content.replace(old_session_start, new_session_start)
    print("✅ Added session start log.")

with open(file_path, 'w', encoding='utf-8') as f:
    f.write(content)

print("🚀 Patch applied successfully.")
