import os
import sys
import subprocess
from pathlib import Path

def _read_env_kv(env_path: Path) -> dict:
    kv = {}
    if not env_path.exists():
        return kv
    for raw in env_path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if "=" not in line:
            continue
        k, v = line.split("=", 1)
        kv[k.strip()] = v.strip().strip('"').strip("'")
    return kv


def main() -> int:
    repo_root = Path(__file__).resolve().parent
    backend_dir = repo_root / "backend"
    if not backend_dir.exists():
        print(f"[ERR] 未找到 backend 目录: {backend_dir}")
        return 2

    env_path = backend_dir / ".env"
    env_kv = _read_env_kv(env_path)

    missing = []
    for key in (
        "TRTC_SDK_APP_ID",
        "TRTC_SDK_SECRET_KEY",
        "TENCENTCLOUD_SECRET_ID",
        "TENCENTCLOUD_SECRET_KEY",
    ):
        if not env_kv.get(key) and not os.environ.get(key):
            missing.append(key)

    optional_missing = []
    for key in ("ZHIPU_API_KEY",):
        if not env_kv.get(key) and not os.environ.get(key):
            optional_missing.append(key)

    volc_missing = []
    for key in ("VOLC_ACCESS_KEY_ID", "VOLC_SECRET_KEY"):
        if not env_kv.get(key) and not os.environ.get(key):
            volc_missing.append(key)

    if missing:
        print("[WARN] backend/.env 或系统环境变量中缺少 TRTC 关键配置:")
        for k in missing:
            print(f"  - {k}")
        print("[WARN] TRTC AI 实时对话相关接口（/api/trtc/*）将无法正常工作。")

    if optional_missing:
        print("[WARN] backend/.env 或系统环境变量中缺少可选配置:")
        for k in optional_missing:
            print(f"  - {k}")
        print("[WARN] 旧的语音链路/回退方案可能无法正常工作。")

    if volc_missing:
        print("[WARN] backend/.env 或系统环境变量中缺少火山 OpenAPI 关键配置:")
        for k in volc_missing:
            print(f"  - {k}")
        print("[WARN] 火山 RTC 对话式 AI 接口（/api/volc/ai/*）将无法正常工作。")

    host = os.environ.get("BACKEND_HOST", "0.0.0.0")
    port = "8080"

    cmd = [
        sys.executable,
        "-m",
        "uvicorn",
        "app.main:app",
        "--reload",
        "--host",
        host,
        "--port",
        str(port),
    ]

    print("[INFO] 启动后端:")
    print(f"  cwd: {backend_dir}")
    print("  cmd: " + " ".join(cmd))
    print("[INFO] 访问地址示例:")
    print(f"  - 本机:   http://127.0.0.1:{port}")
    print(f"  - 健康检查: http://127.0.0.1:{port}/health")
    print("[INFO] 若需要手机/模拟器访问:")
    print("  1) 确保手机与电脑同一局域网")
    print("  2) 后端 host 需绑定 0.0.0.0（已默认）")
    print("  3) 在手机端将 baseUrl 改为电脑 IPv4，如 http://192.168.1.10:8080")

    try:
        return subprocess.call(cmd, cwd=str(backend_dir))
    except FileNotFoundError:
        print("[ERR] 未找到 uvicorn。请先安装依赖：")
        print("  pip install -r backend/requirements.txt")
        return 3
    except OSError as e:
        print(f"[ERR] 启动失败: {type(e).__name__}: {e}")
        print("[HINT] 若出现 WinError 10013，常见原因：")
        print("  1) 端口被系统保留/安全软件拦截")
        print("  2) 绑定 0.0.0.0 触发防火墙策略")
        print("[HINT] 你可以尝试：")
        print("  - 继续使用默认 127.0.0.1（仅本机访问）")
        print("  - 或设置 BACKEND_HOST=0.0.0.0 再试（需要防火墙放行）")
        return 4


if __name__ == "__main__":
    raise SystemExit(main())
