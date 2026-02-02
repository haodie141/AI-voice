# 云知声 API 配置指南

## 问题现状

从日志看到云知声 API 返回 500 错误：
```
🔍 [Unisound] Headers: {'appkey': '', 'session-id': '...', 'device-id': 'user'}
🔍 [Unisound] Response status: 500
🔍 [Unisound] Response body: 65295
```

**原因**：AppKey 为空，说明服务器上的 `.env` 文件没有配置或没有被加载。

---

## 解决方案

### 1. 检查服务器上的 .env 文件

```bash
ssh root@115.190.148.121
cat /root/AIvoice/.env | grep UNISOUND
```

**预期输出**：
```
UNISOUND_APPKEY=ivmvbpwfwhc2kjo26rf6w2xnbogvonc2yk4otmqv
UNISOUND_APPSECRET=2534659ab4944507651500a9ebcb866e
UNISOUND_EN_EVAL_URL=https://edu.hivoice.cn/eval
UNISOUND_CN_EVAL_URL=https://cn-edu.hivoice.cn/eval
```

**如果没有输出**：说明 `.env` 文件中没有这些配置。

### 2. 添加云知声配置到 .env 文件

```bash
ssh root@115.190.148.121
cd /root/AIvoice

# 备份原 .env 文件
cp .env .env.backup

# 添加云知声配置
cat >> .env << 'EOF'

# 云知声口语评测 API 配置
UNISOUND_APPKEY=ivmvbpwfwhc2kjo26rf6w2xnbogvonc2yk4otmqv
UNISOUND_APPSECRET=2534659ab4944507651500a9ebcb866e
UNISOUND_EN_EVAL_URL=https://edu.hivoice.cn/eval
UNISOUND_CN_EVAL_URL=https://cn-edu.hivoice.cn/eval
EOF
```

### 3. 验证配置

```bash
cat /root/AIvoice/.env | grep UNISOUND
```

**应该看到**：
```
UNISOUND_APPKEY=ivmvbpwfwhc2kjo26rf6w2xnbogvonc2yk4otmqv
UNISOUND_APPSECRET=2534659ab4944507651500a9ebcb866e
UNISOUND_EN_EVAL_URL=https://edu.hivoice.cn/eval
UNISOUND_CN_EVAL_URL=https://cn-edu.hivoice.cn/eval
```

### 4. 重启服务

```bash
supervisorctl restart aivoice
```

### 5. 查看日志确认配置加载

```bash
tail -f /root/AIvoice/logs/app.log | grep -E "Unisound|appkey"
```

**应该看到**：
```
🔍 [Unisound] Headers: {'appkey': 'ivmvbpwfwhc2kjo26rf6w2xnbogvonc2yk4otmqv', ...}
```

**不应该再看到**：
```
🔍 [Unisound] Headers: {'appkey': '', ...}
```

---

## 测试

配置完成后，测试 APP：

1. 打开 APP，选择"口语陪练"模式
2. 说"开始"
3. 说英文"Hello"
4. 查看后端日志

**预期日志**：
```
⏱️ [Timing] T4 = Unisound API call started
🔍 [Unisound] Calling API: https://edu.hivoice.cn/eval/amrnb
🔍 [Unisound] Headers: {'appkey': 'ivmvbpwfwhc2kjo26rf6w2xnbogvonc2yk4otmqv', ...}
🔍 [Unisound] Response status: 200  ← 成功！
⏱️ [Timing] T5 = Unisound API completed
📊 [Oral Eval] Score: 95.0/100  ← 真实评测分数
✅ [Oral Eval] Result saved to session
📊 [Oral Practice] Audio evaluation received:
   - Score: 95.0/100
```

---

## 常见问题

### Q1: 配置后还是显示 appkey 为空

**原因**：服务没有重启，或者 `.env` 文件路径不对

**解决**：
```bash
# 确认 .env 文件位置
find /root -name ".env" -type f

# 应该在 /root/AIvoice/.env
# 如果不在，需要修改路径

# 重启服务
supervisorctl restart aivoice
```

### Q2: 云知声 API 还是返回 500 错误

**原因**：AppKey 或 AppSecret 不正确

**解决**：
1. 检查云知声控制台，确认 AppKey 和 AppSecret
2. 更新 `.env` 文件中的配置
3. 重启服务

### Q3: 云知声 API 返回其他错误码

**常见错误码**：
- `65295`: AppKey 为空或无效
- `65296`: AppSecret 无效
- `65297`: 音频格式不支持
- `65298`: 参考文本为空

**解决**：根据错误码检查对应的参数

---

## 降级方案

如果云知声 API 配置有问题，系统会自动使用文本评测作为降级方案：

```
⚠️ [Oral Eval] Unisound API failed: HTTP 500: 65295
🔄 [Oral Eval] Falling back to text-based evaluation
📊 [Oral Eval] Text-based score: 100.0/100
```

这样即使云知声 API 不可用，口语陪练功能仍然可以正常工作，只是评测结果不够精确。

---

## 总结

1. **检查** `.env` 文件是否包含云知声配置
2. **添加** 配置（如果没有）
3. **重启** 服务
4. **测试** APP
5. **查看** 日志确认配置生效

配置完成后，应该可以看到真实的发音评测分数，而不是降级方案的 100 分。
