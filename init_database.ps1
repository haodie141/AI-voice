# 初始化数据库 - PowerShell 版本

$SERVER_USER = "root"
$SERVER_IP = "115.190.148.121"
$BACKEND_DIR = "/root/backend"

Write-Host ""
Write-Host "==========================================" -ForegroundColor Cyan
Write-Host "初始化数据库" -ForegroundColor Green
Write-Host "==========================================" -ForegroundColor Cyan
Write-Host "服务器: ${SERVER_USER}@${SERVER_IP}"
Write-Host "==========================================" -ForegroundColor Cyan
Write-Host ""

$remoteScript = @'
cd /root/backend

echo "1. 创建数据库表..."
python3 << 'EOF'
from app.database import engine, Base
from app.models.oral_course import Course, Chapter, Word, UserProgress, PracticeRecord, WordMistake

Base.metadata.create_all(bind=engine)
print("✅ 数据库表创建成功")
EOF

echo ""
echo "2. 初始化演示数据..."
python3 -m app.db.init_oral_course

echo ""
echo "3. 重启后端服务..."
pm2 restart backend

echo ""
echo "4. 等待服务启动..."
sleep 3

echo ""
echo "5. 检查服务状态..."
pm2 status

echo ""
echo "=========================================="
echo "✅ 数据库初始化完成！"
echo "=========================================="
echo ""
echo "访问管理后台: http://115.190.148.121:8080/api/oral/admin/"
echo ""
'@

ssh "${SERVER_USER}@${SERVER_IP}" $remoteScript

Write-Host ""
Write-Host "🎉 完成！" -ForegroundColor Green
