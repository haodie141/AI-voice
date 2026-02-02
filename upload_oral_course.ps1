# ==========================================
# 口语陪练课程系统 - 快速上传脚本 (PowerShell)
# 只上传代码，不执行部署操作
# ==========================================

$SERVER_USER = "root"
$SERVER_IP = "115.190.148.121"
$BACKEND_DIR = "/root/backend"
$LOCAL_BACKEND = "e:\hqyj\AI-医疗助手\backend"

Write-Host ""
Write-Host "==========================================" -ForegroundColor Cyan
Write-Host "上传口语陪练课程系统代码" -ForegroundColor Green
Write-Host "==========================================" -ForegroundColor Cyan
Write-Host "本地目录: $LOCAL_BACKEND"
Write-Host "服务器: ${SERVER_USER}@${SERVER_IP}:${BACKEND_DIR}"
Write-Host "==========================================" -ForegroundColor Cyan
Write-Host ""

# 1. 上传模型文件
Write-Host "上传模型文件..." -ForegroundColor Yellow
scp "$LOCAL_BACKEND\app\models\oral_course.py" "${SERVER_USER}@${SERVER_IP}:${BACKEND_DIR}/app/models/"
Write-Host "模型文件上传完成" -ForegroundColor Green
Write-Host ""

# 2. 上传服务文件
Write-Host "上传服务文件..." -ForegroundColor Yellow
scp "$LOCAL_BACKEND\app\services\oral_course_service.py" "${SERVER_USER}@${SERVER_IP}:${BACKEND_DIR}/app/services/"
Write-Host "服务文件上传完成" -ForegroundColor Green
Write-Host ""

# 3. 上传 Agent 文件
Write-Host "上传 Agent 文件..." -ForegroundColor Yellow
scp "$LOCAL_BACKEND\app\agents\agent_c_oral_course.py" "${SERVER_USER}@${SERVER_IP}:${BACKEND_DIR}/app/agents/"
Write-Host "Agent 文件上传完成" -ForegroundColor Green
Write-Host ""

# 4. 上传路由文件
Write-Host "上传路由文件..." -ForegroundColor Yellow
scp "$LOCAL_BACKEND\app\routers\oral_course.py" "${SERVER_USER}@${SERVER_IP}:${BACKEND_DIR}/app/routers/"
scp "$LOCAL_BACKEND\app\routers\oral_admin.py" "${SERVER_USER}@${SERVER_IP}:${BACKEND_DIR}/app/routers/"
Write-Host "路由文件上传完成" -ForegroundColor Green
Write-Host ""

# 5. 上传数据库初始化脚本
Write-Host "上传数据库初始化脚本..." -ForegroundColor Yellow
ssh "${SERVER_USER}@${SERVER_IP}" "mkdir -p ${BACKEND_DIR}/app/db"
scp "$LOCAL_BACKEND\app\db\init_oral_course.py" "${SERVER_USER}@${SERVER_IP}:${BACKEND_DIR}/app/db/"
Write-Host "数据库初始化脚本上传完成" -ForegroundColor Green
Write-Host ""

# 6. 上传主应用文件
Write-Host "上传主应用文件..." -ForegroundColor Yellow
scp "$LOCAL_BACKEND\app\main.py" "${SERVER_USER}@${SERVER_IP}:${BACKEND_DIR}/app/"
Write-Host "主应用文件上传完成" -ForegroundColor Green
Write-Host ""

Write-Host "==========================================" -ForegroundColor Cyan
Write-Host "所有文件上传完成！" -ForegroundColor Green
Write-Host "==========================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "上传的文件列表：" -ForegroundColor White
Write-Host "  - app/models/oral_course.py"
Write-Host "  - app/services/oral_course_service.py"
Write-Host "  - app/agents/agent_c_oral_course.py"
Write-Host "  - app/routers/oral_course.py"
Write-Host "  - app/routers/oral_admin.py"
Write-Host "  - app/db/init_oral_course.py"
Write-Host "  - app/main.py"
Write-Host ""
Write-Host "下一步操作：" -ForegroundColor Yellow
Write-Host "  1. SSH 登录服务器: ssh ${SERVER_USER}@${SERVER_IP}"
Write-Host "  2. 创建数据库表: cd ${BACKEND_DIR} && python3 -c 'from app.database import engine, Base; from app.models.oral_course import *; Base.metadata.create_all(bind=engine)'"
Write-Host "  3. 初始化数据: python3 -m app.db.init_oral_course"
Write-Host "  4. 重启服务: pm2 restart backend"
Write-Host "  5. 访问管理后台: http://${SERVER_IP}:8080/api/oral/admin/"
Write-Host ""
