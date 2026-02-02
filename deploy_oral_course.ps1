# 口语陪练课程管理系统 - 一键部署脚本 (PowerShell)
# 使用方法: .\deploy_oral_course.ps1

$SERVER = "root@115.190.148.121"
$BACKEND_DIR = "/root/backend"
$LOCAL_BACKEND = "e:\hqyj\AI-医疗助手\backend"

Write-Host "🚀 开始部署口语陪练课程管理系统..." -ForegroundColor Green

# 1. 上传新文件
Write-Host "`n📤 上传文件到服务器..." -ForegroundColor Cyan

scp "$LOCAL_BACKEND\app\models\oral_course.py" "${SERVER}:${BACKEND_DIR}/app/models/"
scp "$LOCAL_BACKEND\app\services\oral_course_service.py" "${SERVER}:${BACKEND_DIR}/app/services/"
scp "$LOCAL_BACKEND\app\agents\agent_c_oral_course.py" "${SERVER}:${BACKEND_DIR}/app/agents/"
scp "$LOCAL_BACKEND\app\routers\oral_course.py" "${SERVER}:${BACKEND_DIR}/app/routers/"
scp "$LOCAL_BACKEND\app\db\init_oral_course.py" "${SERVER}:${BACKEND_DIR}/app/db/"
scp "$LOCAL_BACKEND\app\main.py" "${SERVER}:${BACKEND_DIR}/app/"

Write-Host "✅ 文件上传完成" -ForegroundColor Green

# 2. 在服务器上创建数据库表和初始化数据
Write-Host "`n🗄️ 创建数据库表和初始化数据..." -ForegroundColor Cyan

$remoteScript = @'
cd /root/backend

# 创建数据库表
python3 << 'EOF'
from app.database import engine, Base
from app.models.oral_course import Course, Chapter, Word, UserProgress, PracticeRecord, WordMistake

Base.metadata.create_all(bind=engine)
print("✅ 数据库表创建成功")
EOF

# 初始化演示数据
echo "📚 初始化演示数据..."
python3 -m app.db.init_oral_course

echo "✅ 数据初始化完成"

# 重启后端服务
echo "🔄 重启后端服务..."
pm2 restart backend

echo "✅ 后端服务已重启"

# 等待服务启动
sleep 3

# 测试 API
echo "🧪 测试 API 接口..."
curl -s http://localhost:8080/api/oral/course/learning-content/test_user?course_id=1 | python3 -m json.tool | head -20
'@

ssh $SERVER $remoteScript

Write-Host "`n🎉 部署完成！" -ForegroundColor Green
Write-Host "`n📡 可用的 API 接口：" -ForegroundColor Yellow
Write-Host "  - GET  /api/oral/course/learning-content/{user_id}" -ForegroundColor White
Write-Host "  - GET  /api/oral/course/progress/{user_id}" -ForegroundColor White
Write-Host "  - GET  /api/oral/course/mistakes/{user_id}" -ForegroundColor White
Write-Host "  - GET  /api/oral/course/history/{user_id}" -ForegroundColor White
Write-Host "  - GET  /api/oral/course/detail/{task_id}" -ForegroundColor White
Write-Host "`n📖 详细文档请查看: ORAL_COURSE_DEMO.md" -ForegroundColor Cyan
