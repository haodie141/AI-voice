# ==========================================
# 一键上传整个后端代码 (PowerShell)
# 同步整个 backend 目录到服务器
# ==========================================

$SERVER_USER = "root"
$SERVER_IP = "115.190.148.121"
$SERVER_DIR = "/root/backend"
$LOCAL_BACKEND = "e:\hqyj\AI-医疗助手\backend"

Write-Host ""
Write-Host "==========================================" -ForegroundColor Cyan
Write-Host "一键上传后端代码" -ForegroundColor Green
Write-Host "==========================================" -ForegroundColor Cyan
Write-Host "本地目录: $LOCAL_BACKEND"
Write-Host "服务器: ${SERVER_USER}@${SERVER_IP}:${SERVER_DIR}"
Write-Host "==========================================" -ForegroundColor Cyan
Write-Host ""

# 检查 rsync 是否可用
$useRsync = $false
try {
    $null = Get-Command rsync -ErrorAction Stop
    $useRsync = $true
    Write-Host "使用 rsync 同步（推荐）" -ForegroundColor Green
} catch {
    Write-Host "未安装 rsync，使用 scp 上传（速度较慢）" -ForegroundColor Yellow
}

# 排除选项
$excludes = @(
    ".git/",
    "__pycache__/",
    "*.pyc",
    "*.log",
    ".DS_Store",
    "node_modules/",
    "data/",
    "uploads/",
    "logs/",
    "static/generated/",
    "backups/",
    "*.db",
    "*.json.lock",
    "*.tar.gz",
    "temp_audio/",
    ".env",
    "venv/",
    ".venv/"
)

Write-Host "上传整个 backend 目录..." -ForegroundColor Yellow

if ($useRsync) {
    # 构建排除参数
    $excludeArgs = $excludes | ForEach-Object { "--exclude=$_" }
    
    # 使用 rsync 同步
    $rsyncCmd = "rsync -avz --delete --progress $($excludeArgs -join ' ') `"$LOCAL_BACKEND/`" `"${SERVER_USER}@${SERVER_IP}:${SERVER_DIR}/`""
    Invoke-Expression $rsyncCmd
} else {
    # 使用 scp 上传（需要手动排除）
    Write-Host "正在压缩文件..." -ForegroundColor Yellow
    
    # 创建临时目录
    $tempDir = Join-Path $env:TEMP "backend_upload_$(Get-Date -Format 'yyyyMMddHHmmss')"
    New-Item -ItemType Directory -Path $tempDir -Force | Out-Null
    
    # 复制文件（排除不需要的）
    $copyParams = @{
        Path = "$LOCAL_BACKEND\*"
        Destination = $tempDir
        Recurse = $true
        Force = $true
        Exclude = @("*.pyc", "*.log", "*.db", ".git", "__pycache__", "venv", ".venv", "temp_audio", "data", "uploads", "logs")
    }
    Copy-Item @copyParams
    
    # 使用 scp 上传
    Write-Host "上传文件到服务器..." -ForegroundColor Yellow
    scp -r "$tempDir\*" "${SERVER_USER}@${SERVER_IP}:${SERVER_DIR}/"
    
    # 清理临时目录
    Remove-Item -Path $tempDir -Recurse -Force
}

Write-Host ""
Write-Host "==========================================" -ForegroundColor Cyan
Write-Host "上传完成！" -ForegroundColor Green
Write-Host "==========================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "下一步操作：" -ForegroundColor Yellow
Write-Host "  1. SSH 登录: ssh ${SERVER_USER}@${SERVER_IP}"
Write-Host "  2. 进入目录: cd ${SERVER_DIR}"
Write-Host "  3. 创建数据库表（如果是首次部署）:"
Write-Host "     python3 -c 'from app.database import engine, Base; from app.models.oral_course import *; Base.metadata.create_all(bind=engine)'"
Write-Host "  4. 初始化数据（如果是首次部署）:"
Write-Host "     python3 -m app.db.init_oral_course"
Write-Host "  5. 重启服务: pm2 restart backend"
Write-Host "  6. 查看日志: pm2 logs backend --lines 50"
Write-Host "  7. 访问管理后台: http://${SERVER_IP}:8080/api/oral/admin/"
Write-Host ""
