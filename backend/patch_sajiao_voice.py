
import os

file_path = r"e:\hqyj\AI-医疗助手\backend\app\routers\volc_rtc_ai.py"

with open(file_path, 'r', encoding='utf-8') as f:
    content = f.read()

# 1. 替换音色为用户请求的撒娇女友音色
# zh_female_sajiaonvyou_moon_bigtts 属于 bigtts 家族，配合 ResourceId 10029
old_voice = '"zh_female_meilinvyou_moon_bigtts"'
new_voice = '"zh_female_sajiaonvyou_moon_bigtts"'
content = content.replace(old_voice, new_voice)

# 2. 确保 ResourceId 正确（bigtts 系列统一使用 10029）
content = content.replace('"ResourceId": "volc.service_type.10002"', '"ResourceId": "volc.service_type.10029"')

with open(file_path, 'w', encoding='utf-8') as f:
    f.write(content)

print(f"✅ Voice changed to: {new_voice}")
print("🚀 Patch applied.")
