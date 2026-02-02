#!/bin/bash
# ==========================================
# 口语陪练课程系统 - 快速上传脚本
# 只上传代码，不执行部署操作
# ==========================================

set -euo pipefail

########################
# 配置变量
########################
SERVER_USER="root"
SERVER_IP="115.190.148.121"
BACKEND_DIR="/root/backend"
LOCAL_BACKEND="e:/hqyj/AI-医疗助手/backend"

echo ""
echo "=========================================="
echo "上传口语陪练课程系统代码"
echo "=========================================="
echo "本地目录: ${LOCAL_BACKEND}"
echo "服务器: ${SERVER_USER}@${SERVER_IP}:${BACKEND_DIR}"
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
    --exclude "*.db"
    --exclude "*.tar.gz"
    --exclude "temp_audio/"
)

# 1. 上传模型文件
echo "上传模型文件..."
if command -v rsync &> /dev/null; then
    rsync -avz --progress "${COMMON_EXCLUDES[@]}" \
        "${LOCAL_BACKEND}/app/models/oral_course.py" \
        "${SERVER_USER}@${SERVER_IP}:${BACKEND_DIR}/app/models/"
else
    scp "${LOCAL_BACKEND}/app/models/oral_course.py" \
        "${SERVER_USER}@${SERVER_IP}:${BACKEND_DIR}/app/models/"
fi
echo "模型文件上传完成"
echo ""

# 2. 上传服务文件
echo "上传服务文件..."
if command -v rsync &> /dev/null; then
    rsync -avz --progress "${COMMON_EXCLUDES[@]}" \
        "${LOCAL_BACKEND}/app/services/oral_course_service.py" \
        "${SERVER_USER}@${SERVER_IP}:${BACKEND_DIR}/app/services/"
else
    scp "${LOCAL_BACKEND}/app/services/oral_course_service.py" \
        "${SERVER_USER}@${SERVER_IP}:${BACKEND_DIR}/app/services/"
fi
echo "服务文件上传完成"
echo ""

# 3. 上传 Agent 文件
echo "上传 Agent 文件..."
if command -v rsync &> /dev/null; then
    rsync -avz --progress "${COMMON_EXCLUDES[@]}" \
        "${LOCAL_BACKEND}/app/agents/agent_c_oral_course.py" \
        "${SERVER_USER}@${SERVER_IP}:${BACKEND_DIR}/app/agents/"
else
    scp "${LOCAL_BACKEND}/app/agents/agent_c_oral_course.py" \
        "${SERVER_USER}@${SERVER_IP}:${BACKEND_DIR}/app/agents/"
fi
echo "Agent 文件上传完成"
echo ""

# 4. 上传路由文件
echo "上传路由文件..."
if command -v rsync &> /dev/null; then
    rsync -avz --progress "${COMMON_EXCLUDES[@]}" \
        "${LOCAL_BACKEND}/app/routers/oral_course.py" \
        "${LOCAL_BACKEND}/app/routers/oral_admin.py" \
        "${SERVER_USER}@${SERVER_IP}:${BACKEND_DIR}/app/routers/"
else
    scp "${LOCAL_BACKEND}/app/routers/oral_course.py" \
        "${SERVER_USER}@${SERVER_IP}:${BACKEND_DIR}/app/routers/"
    scp "${LOCAL_BACKEND}/app/routers/oral_admin.py" \
        "${SERVER_USER}@${SERVER_IP}:${BACKEND_DIR}/app/routers/"
fi
echo "路由文件上传完成"
echo ""

# 5. 上传数据库初始化脚本
echo "上传数据库初始化脚本..."
ssh "${SERVER_USER}@${SERVER_IP}" "mkdir -p ${BACKEND_DIR}/app/db"
if command -v rsync &> /dev/null; then
    rsync -avz --progress "${COMMON_EXCLUDES[@]}" \
        "${LOCAL_BACKEND}/app/db/init_oral_course.py" \
        "${SERVER_USER}@${SERVER_IP}:${BACKEND_DIR}/app/db/"
else
    scp "${LOCAL_BACKEND}/app/db/init_oral_course.py" \
        "${SERVER_USER}@${SERVER_IP}:${BACKEND_DIR}/app/db/"
fi
echo "数据库初始化脚本上传完成"
echo ""

# 6. 上传主应用文件
echo "上传主应用文件..."
if command -v rsync &> /dev/null; then
    rsync -avz --progress "${COMMON_EXCLUDES[@]}" \
        "${LOCAL_BACKEND}/app/main.py" \
        "${SERVER_USER}@${SERVER_IP}:${BACKEND_DIR}/app/"
else
    scp "${LOCAL_BACKEND}/app/main.py" \
        "${SERVER_USER}@${SERVER_IP}:${BACKEND_DIR}/app/"
fi
echo "主应用文件上传完成"
echo ""

echo "=========================================="
echo "所有文件上传完成！"
echo "=========================================="
echo ""
echo "上传的文件列表："
echo "  - app/models/oral_course.py"
echo "  - app/services/oral_course_service.py"
echo "  - app/agents/agent_c_oral_course.py"
echo "  - app/routers/oral_course.py"
echo "  - app/routers/oral_admin.py"
echo "  - app/db/init_oral_course.py"
echo "  - app/main.py"
echo ""
echo "下一步操作："
echo "  1. SSH 登录服务器: ssh ${SERVER_USER}@${SERVER_IP}"
echo "  2. 创建数据库表: cd ${BACKEND_DIR} && python3 -c 'from app.database import engine, Base; from app.models.oral_course import *; Base.metadata.create_all(bind=engine)'"
echo "  3. 初始化数据: python3 -m app.db.init_oral_course"
echo "  4. 重启服务: pm2 restart backend"
echo "  5. 访问管理后台: http://${SERVER_IP}:8080/api/oral/admin/"
echo ""
