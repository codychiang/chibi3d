"""本機網頁伺服器 (main.py) 的登記與關閉。

每個 main.py 啟動時在 app/.servers/<port>.json 記下 port 和 PID，結束時刪掉。
關閉所有伺服器：
  1. 先請登記過、還活著的伺服器自己關 (POST /api/shutdown，帶 X-Mix3mf 標頭；只接受本機、同源的要求)。
  2. 再把還在跑、命令列是「這個資料夾的 main.py」的 Python 行程結束掉 (Windows，用 PowerShell 查行程)，
     連這個功能出現之前開的舊伺服器也關得掉。只比對 main.py 的完整路徑，不會動到其他程式。
"""
import json
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

APP = Path(__file__).resolve().parent
RUN_DIR = APP / ".servers"
MAIN = APP / "main.py"
HOST = "127.0.0.1"


def register(port: int) -> None:
    RUN_DIR.mkdir(exist_ok=True)
    (RUN_DIR / f"{port}.json").write_text(json.dumps({"port": port, "pid": os.getpid(), "started": time.time()}), encoding="utf-8")


def unregister(port: int) -> None:
    try:
        f = RUN_DIR / f"{port}.json"
        if f.is_file() and json.loads(f.read_text(encoding="utf-8")).get("pid") == os.getpid():
            f.unlink()
    except (OSError, ValueError):
        pass


def _call(port: int, path: str, method: str = "GET", timeout: float = 1.5):
    req = urllib.request.Request(f"http://{HOST}:{port}{path}", method=method, headers={"X-Mix3mf": "1"},
                                 data=b"" if method == "POST" else None)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8") or "{}")


def running() -> list[dict]:
    """登記過、而且真的有回應的伺服器 [{port, pid, url}]；沒回應的登記檔順便刪掉。"""
    out = []
    if not RUN_DIR.is_dir():
        return out
    for f in sorted(RUN_DIR.glob("*.json")):
        try:
            info = json.loads(f.read_text(encoding="utf-8"))
            _call(int(info["port"]), "/api/info")
            out.append({"port": int(info["port"]), "pid": info.get("pid"), "url": f"http://{HOST}:{info['port']}/"})
        except Exception:
            try:
                f.unlink()
            except OSError:
                pass
    return out


def _stray_pids(exclude: set) -> list[int]:
    """Windows：命令列裡有這個 main.py 完整路徑的 python 行程 (含沒登記的舊伺服器)"""
    if os.name != "nt":
        return []
    target = str(MAIN).lower()
    ps = ("Get-CimInstance Win32_Process -Filter \"Name like 'python%' or Name like 'py.exe'\" | "
          "ForEach-Object { \"$($_.ProcessId)`t$($_.CommandLine)\" }")
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", ps], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=20, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.TimeoutExpired):
        return []
    pids = []
    for line in r.stdout.splitlines():
        pid, _, cmd = line.partition("\t")
        if pid.strip().isdigit() and target in cmd.lower().replace("/", "\\") and int(pid) not in exclude:
            pids.append(int(pid))
    return pids


def shutdown_all(exclude_self: bool = False) -> dict:
    """關掉所有本機網頁伺服器。回傳 {"stopped": 幾個, "message": 說明}。
    exclude_self：從伺服器自己呼叫時不要殺自己 (目前只有上傳 app 和指令列會呼叫)。"""
    me = os.getpid()
    stopped = 0
    for s in running():
        if exclude_self and s["pid"] == me:
            continue
        try:
            _call(s["port"], "/api/shutdown", "POST")
            stopped += 1
        except Exception:
            pass
    time.sleep(0.6)
    exclude = {me} if exclude_self else set()
    exclude.add(me)  # 上傳 app 自己也不是伺服器，不會被比對到；保險起見永遠排除自己
    killed = 0
    for pid in _stray_pids(exclude):
        try:
            subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            killed += 1
        except OSError:
            pass
    if RUN_DIR.is_dir():
        for f in RUN_DIR.glob("*.json"):
            try:
                if not (exclude_self and json.loads(f.read_text(encoding="utf-8")).get("pid") == me):
                    f.unlink()
            except (OSError, ValueError):
                pass
    n = stopped + killed
    return {"stopped": n, "message": f"已關閉 {n} 個本機網頁伺服器" if n else "沒有在跑的本機網頁伺服器"}


if __name__ == "__main__":
    if "--list" in sys.argv[1:]:
        for s in running():
            print(s["url"], "PID", s["pid"])
    else:
        print(shutdown_all()["message"])
