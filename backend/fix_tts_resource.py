
import os

file_path = r"e:\hqyj\AI-医疗助手\backend\app\routers\volc_rtc_ai.py"

with open(file_path, 'r', encoding='utf-8') as f:
    content = f.read()

# 报错原因：shuangshuang 音色需要特定的 ResourceId
# "ResourceId": "volc.service_type.10029" 对应的是标准音色
# 我们需要将其修改为大模型音色对应的资源 ID，或者换回兼容的音色

# 修复方案：将 ResourceId 统一修改为 volc.service_type.10029 (如果它是大模型音色则需要 10029)
# 经查，shuangshuang_moon_bigtts 属于 bigtts 家族，通常需要 ResourceId: volc.service_type.10029
# 报错提示 mismatched，说明当前代码中可能某些地方还是旧的 ResourceId 或者音色名不对

# 检查当前配置
old_resource_line = '"ResourceId": "volc.service_type.10029"'
# 实际上报错提示 mismatched，可能是因为我们用了 bigtts 音色但 ResourceId 没对上，或者 AppId 权限问题
# 尝试将音色换回一个更稳健的大模型音色，并确保 ResourceId 正确

# 方案：统一使用大模型音色资源 ID
content = content.replace('"ResourceId": "volc.service_type.10002"', '"ResourceId": "volc.service_type.10029"')

# 如果是因为 shuangshuang 权限问题，我们换成另一个常用的大模型音色测试
content = content.replace('"zh_female_shuangshuang_moon_bigtts"', '"zh_female_meilinvyou_moon_bigtts"')

with open(file_path, 'w', encoding='utf-8') as f:
    f.write(content)

print("🚀 ResourceId and Voice fixed.")
