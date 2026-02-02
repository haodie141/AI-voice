#!/bin/bash
# ==========================================
# 初始化数据库 - 远程执行脚本
# ==========================================

set -euo pipefail

SERVER_USER="root"
SERVER_IP="115.190.148.121"
BACKEND_DIR="/root/AIvoice"

echo ""
echo "=========================================="
echo "初始化数据库"
echo "=========================================="
echo "服务器: ${SERVER_USER}@${SERVER_IP}"
echo "=========================================="
echo ""

ssh "${SERVER_USER}@${SERVER_IP}" << 'ENDSSH'
cd /root/AIvoice

echo "1. 使用正确的 Python 环境..."
PYTHON_BIN="/root/AIvoice/venv/bin/python"
echo "Python 路径: $PYTHON_BIN"
$PYTHON_BIN --version

echo ""
echo "2. 创建数据库表..."
$PYTHON_BIN -c "
from app.database import sync_engine, Base
from app.model.oral_course import Course, Chapter, Word, UserProgress, PracticeRecord, WordMistake

Base.metadata.create_all(bind=sync_engine)
print('✅ 数据库表创建成功')
"

echo ""
echo "3. 初始化演示数据..."
$PYTHON_BIN -m app.db.init_oral_course

echo ""
echo "4. 查找并重启后端服务..."
# 查找后端进程
BACKEND_PID=$(ps aux | grep '[u]vicorn app.main:app' | awk '{print $2}')

if [ -n "$BACKEND_PID" ]; then
    echo "找到后端进程: PID=$BACKEND_PID"
    kill -HUP $BACKEND_PID 2>/dev/null || kill -9 $BACKEND_PID
    sleep 2
    # 重新启动
    cd /root/AIvoice
    nohup $PYTHON_BIN -m uvicorn app.main:app --host 0.0.0.0 --port 8080 > /dev/null 2>&1 &
    echo "✅ 后端服务已重启"
else
    echo "⚠️ 未找到运行中的后端服务"
    echo "正在启动后端服务..."
    cd /root/AIvoice
    nohup $PYTHON_BIN -m uvicorn app.main:app --host 0.0.0.0 --port 8080 > /dev/null 2>&1 &
    echo "✅ 后端服务已启动"
fi

echo ""
echo "6. 等待服务启动..."
sleep 3

echo ""
echo "7. 检查服务状态..."
ps aux | grep '[u]vicorn' | head -5

echo ""
echo "8. 测试 API..."
curl -s http://localhost:8080/health | head -20

echo ""
echo "=========================================="
echo "✅ 数据库初始化完成！"
echo "=========================================="
echo ""
echo "访问管理后台: http://115.190.148.121:8080/api/oral/admin/"
echo ""

ENDSSH

echo "🎉 完成！"
