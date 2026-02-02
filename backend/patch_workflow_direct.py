
import os

file_path = r"e:\hqyj\AI-医疗助手\backend\app\routers\volc_rtc_ai.py"

with open(file_path, 'r', encoding='utf-8') as f:
    content = f.read()

# 优化 workflow_maybe_reply 中的 direct 策略
# 原逻辑：
# if strategy == "direct":
#     t_llm_start = time.perf_counter()
#     reply = await chat_service.generate_fast_voice_reply(...)
#     ...

# 优化后逻辑：
# if strategy == "direct":
#     rule_reply = _rule_based_quick_reply(user_text)
#     if rule_reply and "我在听" not in rule_reply: # 如果是具体的规则命中了（比如你好/你是谁）
#         await _send_and_record(rule_reply, interrupt_mode=1)
#         return
#     # 没命中规则再走 LLM
#     t_llm_start = time.perf_counter()
#     ...

old_direct_logic = """            if strategy == "direct":
                t_llm_start = time.perf_counter()
                reply = await chat_service.generate_fast_voice_reply(
                    user_id=session.target_user_id,
                    user_message=user_text,
                    history=history,
                )
                t_llm_cost = (time.perf_counter() - t_llm_start) * 1000
                print(f"⏱️ [Latency Trace] Direct LLM Cost: {t_llm_cost:.2f}ms")
                if reply:
                    await _send_and_record(reply, interrupt_mode=1, history=history)
                return"""

new_direct_logic = """            if strategy == "direct":
                # 1. 优先尝试本地规则库（实现 0ms 响应）
                rule_reply = _rule_based_quick_reply(user_text)
                if rule_reply and "我在听" not in rule_reply:
                    print(f"🎯 [Latency Trace] Direct Rule Hit: '{rule_reply}'")
                    await _send_and_record(rule_reply, interrupt_mode=1)
                    return

                t_llm_start = time.perf_counter()
                reply = await chat_service.generate_fast_voice_reply(
                    user_id=session.target_user_id,
                    user_message=user_text,
                    history=history,
                )
                t_llm_cost = (time.perf_counter() - t_llm_start) * 1000
                print(f"⏱️ [Latency Trace] Direct LLM Cost: {t_llm_cost:.2f}ms")
                if reply:
                    await _send_and_record(reply, interrupt_mode=1, history=history)
                return"""

if old_direct_logic in content:
    content = content.replace(old_direct_logic, new_direct_logic)
    print("✅ Optimized direct strategy to prioritize rules.")
else:
    # 尝试稍微宽松的匹配（处理可能的缩进差异）
    print("⚠️ Could not find exact direct logic, attempting fallback match...")
    import re
    pattern = r'if strategy == "direct":.*?return'
    if re.search(pattern, content, re.DOTALL):
        content = re.sub(pattern, new_direct_logic, content, flags=re.DOTALL)
        print("✅ Optimized direct strategy using regex.")
    else:
        print("❌ Failed to optimize direct strategy.")

with open(file_path, 'w', encoding='utf-8') as f:
    f.write(content)

print("🚀 Patch applied successfully.")
