#!/bin/bash
# ==========================================
# 一键上传整个后端代码
# 同步整个 backend 目录到服务器
# ==========================================

set -euo pipefail

########################
# 配置变量
########################
SERVER_USER="root"
SERVER_IP="115.190.148.121"
SERVER_DIR="/root/AIvoice"

# 自动检测并转换路径
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LOCAL_BACKEND="${SCRIPT_DIR}/backend"

echo ""
echo "=========================================="
echo "一键上传后端代码"
echo "=========================================="
echo "本地目录: ${LOCAL_BACKEND}"
echo "服务器: ${SERVER_USER}@${SERVER_IP}:${SERVER_DIR}"
echo "=========================================="
echo ""

# 公共排除选项
COMMON_EXCLUDES=(
    --exclude ".git/"
    --exclude "__pycache__/"
    --exclude "*.pyc"
    --exclude "*.log"
    --exclude ".DS_Store"
    --exclude "node_modules/"
    --exclude "data/"
    --exclude "uploads/"
    --exclude "logs/"
    --exclude "static/generated/"
    --exclude "backups/"
    --exclude "*.db"
    --exclude "*.json.lock"
    --exclude "*.tar.gz"
    --exclude "temp_audio/"
    --exclude ".env"
    --exclude "venv/"
    --exclude ".venv/"
)

# 同步整个 backend 目录
echo "上传整个 backend 目录..."
if command -v rsync &> /dev/null; then
    rsync -avz --delete --progress "${COMMON_EXCLUDES[@]}" \
        "${LOCAL_BACKEND}/" "${SERVER_USER}@${SERVER_IP}:${SERVER_DIR}/"
else
    echo "警告: 未安装 rsync，使用 scp 上传（速度较慢）"
    scp -r "${LOCAL_BACKEND}/"* "${SERVER_USER}@${SERVER_IP}:${SERVER_DIR}/"
fi

echo ""
echo "=========================================="
echo "上传完成！"
echo "=========================================="
echo ""
echo "下一步操作："
echo "  1. SSH 登录: ssh ${SERVER_USER}@${SERVER_IP}"
echo "  2. 进入目录: cd ${SERVER_DIR}"
echo "  3. 创建数据库表（如果是首次部署）:"
echo "     python3 -c 'from app.database import engine, Base; from app.models.oral_course import *; Base.metadata.create_all(bind=engine)'"
echo "  4. 初始化数据（如果是首次部署）:"
echo "     python3 -m app.db.init_oral_course"
echo "  5. 重启服务: pm2 restart backend"
echo "  6. 查看日志: pm2 logs backend --lines 50"
echo "  7. 访问管理后台: http://${SERVER_IP}:8080/api/oral/admin/"
echo ""
