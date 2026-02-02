"""
心灯 AI - 一键启动脚本
同时启动前端和后端服务
"""
import subprocess
import sys
import os
import time
import signal
import webbrowser
from pathlib import Path

# 获取项目根目录
ROOT_DIR = Path(__file__).parent
BACKEND_DIR = ROOT_DIR / "backend"
FRONTEND_DIR = ROOT_DIR / "frontend"

# 进程列表
processes = []

def print_banner():
    """打印启动横幅"""
    banner = """
    ╔═══════════════════════════════════════════════════════════╗
    ║                                                           ║
    ║       💡 心灯 AI - 医疗心理对话助手                       ║
    ║                                                           ║
    ║       温暖陪伴每一刻                                      ║
    ║                                                           ║
    ╚═══════════════════════════════════════════════════════════╝
    """
    print(banner)

def check_dependencies():
    """检查依赖是否安装"""
    print("🔍 检查依赖...")
    
    # 检查后端依赖
    try:
        import fastapi
        import uvicorn
        import openai
        print("  ✅ 后端依赖已安装")
    except ImportError as e:
        print(f"  ❌ 后端缺少依赖: {e}")
        print("  正在安装后端依赖...")
        subprocess.run([sys.executable, "-m", "pip", "install", "-r", 
                       str(BACKEND_DIR / "requirements.txt")], check=True)
    
    # 检查前端依赖
    node_modules = FRONTEND_DIR / "node_modules"
    if not node_modules.exists():
        print("  ❌ 前端依赖未安装")
        print("  正在安装前端依赖...")
        subprocess.run(["npm", "install"], cwd=str(FRONTEND_DIR), shell=True, check=True)
    else:
        print("  ✅ 前端依赖已安装")

def start_backend():
    """启动后端服务"""
    print("\n🚀 启动后端服务 (端口 8080)...")
    
    env = os.environ.copy()
    process = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--reload", "--port", "8080"],
        cwd=str(BACKEND_DIR),
        env=env,
        creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if sys.platform == "win32" else 0
    )
    processes.append(process)
    return process

def start_frontend():
    """启动前端服务"""
    print("🚀 启动前端服务 (端口 3000)...")
    
    process = subprocess.Popen(
        ["npm", "run", "dev"],
        cwd=str(FRONTEND_DIR),
        shell=True,
        creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if sys.platform == "win32" else 0
    )
    processes.append(process)
    return process

def cleanup(signum=None, frame=None):
    """清理所有子进程"""
    print("\n\n🛑 正在关闭服务...")
    for p in processes:
        try:
            if sys.platform == "win32":
                # Windows 下使用 taskkill 强制终止进程及其子进程
                subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], 
                             capture_output=True)
            else:
                os.killpg(os.getpgid(p.pid), signal.SIGTERM)
        except:
            pass
    print("👋 服务已关闭，再见！")
    sys.exit(0)

def main():
    """主函数"""
    print_banner()
    
    # 注册信号处理
    signal.signal(signal.SIGINT, cleanup)
    signal.signal(signal.SIGTERM, cleanup)
    if sys.platform == "win32":
        signal.signal(signal.SIGBREAK, cleanup)
    
    # 检查依赖
    check_dependencies()
    
    # 检查.env文件
    env_file = BACKEND_DIR / ".env"
    if not env_file.exists():
        print("\n❌ 未找到 .env 配置文件")
        print("   请复制 .env.example 为 .env 并配置 API Key")
        return
    
    # 读取.env检查API Key
    with open(env_file, 'r', encoding='utf-8') as f:
        env_content = f.read()
        if 'your_api_key_here' in env_content or 'OPENAI_API_KEY=' not in env_content:
            print("\n⚠️  警告: 请在 backend/.env 中配置有效的 API Key")
    
    # 启动服务
    print("\n" + "="*50)
    backend_process = start_backend()
    time.sleep(2)  # 等待后端启动
    
    frontend_process = start_frontend()
    time.sleep(3)  # 等待前端启动
    
    print("\n" + "="*50)
    print("✅ 所有服务已启动!")
    print("")
    print("📱 前端地址: http://localhost:3000")
    print("🔧 后端API:  http://localhost:8080")
    print("📚 API文档:  http://localhost:8080/docs")
    print("")
    print("按 Ctrl+C 停止所有服务")
    print("="*50 + "\n")
    
    # 自动打开浏览器
    time.sleep(1)
    webbrowser.open("http://localhost:3000")
    
    # 等待进程
    try:
        while True:
            # 检查进程状态
            if backend_process.poll() is not None:
                print("⚠️  后端服务已停止")
                break
            if frontend_process.poll() is not None:
                print("⚠️  前端服务已停止")
                break
            time.sleep(1)
    except KeyboardInterrupt:
        cleanup()

if __name__ == "__main__":
    main()
