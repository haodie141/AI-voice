import os
import sys
import time
import socket
import getpass
import urllib.request

import paramiko

# 服务器配置
SERVER_IP = "115.190.148.121"
SERVER_USER = "root"
REMOTE_PATH = "/root/AIvoice"


def _run_remote(client: paramiko.SSHClient, command: str) -> int:
    print(f"[执行远程命令]: {command}")
    stdin, stdout, stderr = client.exec_command(command)
    out = stdout.read().decode("utf-8", errors="ignore")
    err = stderr.read().decode("utf-8", errors="ignore")
    if out:
        print(out, end="" if out.endswith("\n") else "\n")
    if err:
        print(err, end="" if err.endswith("\n") else "\n")
    return stdout.channel.recv_exit_status()


def _check_local_http(url: str, timeout_seconds: float = 5.0) -> int:
    try:
        with urllib.request.urlopen(url, timeout=timeout_seconds) as resp:
            return int(getattr(resp, "status", 200))
    except Exception:
        return 0

def main():
    print("=" * 50)
    print(f"🚀 正在准备重启服务器后端: {SERVER_IP}")
    print("=" * 50)

    password = os.getenv("SERVER_PASSWORD") or getpass.getpass("请输入服务器密码: ")

    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    try:
        client.connect(SERVER_IP, username=SERVER_USER, password=password, timeout=10)

        # 1. 停止现有服务
        print("\n[步骤 1/3] 正在停止现有 uvicorn 进程...")
        _run_remote(client, "pkill -f 'uvicorn app.main:app' || true")
        time.sleep(2)

    # 2. 检查同步（可选，这里只重启）
    # print("\n[步骤 2/3] 正在同步本地代码到服务器...")
    # scp_cmd = f'scp -r backend/* {SERVER_USER}@{SERVER_IP}:{REMOTE_PATH}/'
    # subprocess.call(scp_cmd, shell=True)

        # 3. 以后台方式启动服务
        print("\n[步骤 3/3] 正在以后台方式启动后端服务...")
        start_cmd = (
            f"cd {REMOTE_PATH} && "
            f"nohup ./venv/bin/python -m uvicorn app.main:app "
            f"--host 0.0.0.0 --port 8080 > server.log 2>&1 &"
        )
        _run_remote(client, start_cmd)

        # 4. 验证启动
        print("\n[验证] 等待 3 秒检查进程状态...")
        time.sleep(3)
        _run_remote(client, "pgrep -af uvicorn || true")
        _run_remote(
            client,
            "(command -v ss >/dev/null 2>&1 && ss -ltnp || netstat -lntp) 2>/dev/null | grep ':8080' || true",
        )
        _run_remote(
            client,
            "python3 - <<'PY'\n"
            "import urllib.request\n"
            "def get(url, method='GET', data=None):\n"
            "    req = urllib.request.Request(url, method=method, data=data, headers={'Content-Type':'application/json'})\n"
            "    try:\n"
            "        with urllib.request.urlopen(req, timeout=3) as r:\n"
            "            print(url, 'status', r.status)\n"
            "            print((r.read(400) or b'').decode('utf-8','ignore'))\n"
            "    except Exception as e:\n"
            "        print(url, 'error', e)\n"
            "get('http://127.0.0.1:8080/openapi.json')\n"
            "get('http://127.0.0.1:8080/api/fc/get_current_time', method='POST', data=b'{\"format\":\"weekday\"}')\n"
            "PY",
        )
    finally:
        try:
            client.close()
        except Exception:
            pass

    # 5. 外网可达性（本机->公网 IP:8000）
    http_code = _check_local_http(f"http://{SERVER_IP}:8080/openapi.json")
    if http_code != 200:
        print(f"\n[警告] 本机访问 http://{SERVER_IP}:8080/openapi.json 失败（HTTP={http_code}）。")
        print("这通常意味着：云安全组/防火墙未放行 8080，或服务未监听 0.0.0.0:8080。")

    print("\n" + "=" * 50)
    print("✅ 服务器后端重启指令已下发！")
    print(f"🔗 后端地址: http://{SERVER_IP}:8080")
    print(f"📢 请注意: 如果手机端还是无法连接，请检查是否需要输入服务器密码。")
    print("=" * 50)

if __name__ == "__main__":
    main()
