
import os
import re

file_path = r"e:\hqyj\AI-医疗助手\backend\app\routers\volc_rtc_ai.py"

with open(file_path, 'r', encoding='utf-8') as f:
    content = f.read()

# 1. 增强极速规则库 (脊髓反射)
old_rules = """def _rule_based_quick_reply(user_text: str) -> str:
    t = (user_text or "").strip()
    if not t:
        return "我在呢，你想聊什么？"
    if _IDENTITY_PATTERNS.search(t):
        return "我是心灯，一个愿意陪你聊聊的心理陪伴助手。"
    if re.search(r"(你好|hello|hi|在吗|哈喽)", t):
        return "你好呀，我在的。今天想聊点什么吗？"
    if re.search(r"(讲个故事|讲故事|说个故事)", t):
        return "可以呀。你想听关于勇气的，还是温暖的故事？"
    if re.search(r"(难过|焦虑|崩溃|压力|烦|委屈)", t):
        return "我听到你有点难受。你愿意说说，最让你难受的点是什么吗？"
    return "我在听，你说。" """

# 增加更多语气词和口语化回应
new_rules = """def _rule_based_quick_reply(user_text: str) -> str:
    t = (user_text or "").strip()
    if not t:
        return "我在呢，你说，我在听。"
    if _IDENTITY_PATTERNS.search(t):
        return "我是心灯，一个愿意陪你聊聊的心理陪伴助手。"
    if re.search(r"^(你好|hello|hi|在吗|哈喽)$", t) or len(t) <= 2 and "你" in t:
        return "你好呀，我在的。今天感觉怎么样？"
    if re.search(r"^(嗯|哦|噢|额|呵|对|是的|好|好吧|行|行吧)$", t):
        return "嗯嗯，你继续说，我在听。"
    if re.search(r"(怎么了|发生什么|为什么|啥情况)", t) and len(t) < 10:
        return "我也在想这个问题，你觉得是因为什么呢？"
    if re.search(r"(讲个故事|讲故事|说个故事)", t):
        return "可以呀。你想听关于勇气的，还是温暖的故事？"
    if re.search(r"(难过|焦虑|崩溃|压力|烦|委屈)", t):
        return "听起来你现在心情不太好，抱抱你。愿意跟我多说说吗？"
    if re.search(r"(谢谢|辛苦了|么么|真好)", t):
        return "不用客气呀，能陪着你我也很开心。"
    return "我在听，你继续。" """

if old_rules in content:
    content = content.replace(old_rules, new_rules)
    print("✅ Enhanced rule-based quick replies.")
else:
    # 尝试正则匹配以防微调差异
    pattern = r"def _rule_based_quick_reply\(user_text: str\) -> str:.*?return \"我在听，你说。\""
    if re.search(pattern, content, re.DOTALL):
        content = re.sub(pattern, new_rules, content, flags=re.DOTALL)
        print("✅ Enhanced rule-based quick replies (regex).")

# 2. 修改默认音色和语速
# 默认音色改为 zh_female_shuangshuang_moon_bigtts (更自然、更有陪伴感)
# 语速 speech_rate 改为 10 (稍微快一点，通常 0 是标准，10-20 比较轻快)

# 替换 ASR/TTS 配置中的默认值
content = content.replace('"zh_female_meilinvyou_moon_bigtts"', '"zh_female_shuangshuang_moon_bigtts"')
content = content.replace('"speech_rate": 0', '"speech_rate": 10')

# 3. 优化 TTS 耗时估算 (语速加快后，估算时间也要缩短，避免静默检测延迟)
old_estimate = "sec = 0.8 + len(s) * 0.06"
new_estimate = "sec = 0.6 + len(s) * 0.05" # 语速加快，系数调小

if old_estimate in content:
    content = content.replace(old_estimate, new_estimate)
    print("✅ Optimized TTS estimation for faster speech.")

with open(file_path, 'w', encoding='utf-8') as f:
    f.write(content)

print("🚀 Voice and Rules optimization patch applied.")
