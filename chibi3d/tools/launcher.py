"""
Chibi3D.exe 的原始碼 (打包工具用 PyInstaller 編成 exe, 放在安裝資料夾最外層)。

它只負責「開啟」: 有可用的 Python 就安靜地跑 chibi3d\\start.bat;
沒有就開 chibi3d\\setup.bat 的視窗, 由它問使用者要不要安裝 Python。
主程式本身不編進 exe: 它要用真正的 Python 建 AI 環境 (venv) 和啟動子程式。
"""
import ctypes
import glob
import os
import subprocess
import sys

NO_WINDOW = 0x08000000
NEW_CONSOLE = 0x00000010
PROBE = "import sys, tkinter; sys.exit(0 if sys.version_info >= (3, 10) else 1)"


def python_ok(env) -> bool:
    cands = [["py", "-3"], ["python"]]
    cands += [[p] for p in glob.glob(os.path.join(env.get("LOCALAPPDATA", ""), r"Programs\Python\Python3*\python.exe"))]
    for c in cands:
        try:
            if subprocess.run(c + ["-c", PROBE], env=env, creationflags=NO_WINDOW, stdin=subprocess.DEVNULL,
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30).returncode == 0:
                return True
        except (OSError, subprocess.TimeoutExpired):
            pass
    return False


def main():
    app = os.path.join(os.path.dirname(os.path.abspath(sys.executable)), "chibi3d")
    if not os.path.isfile(os.path.join(app, "start.bat")):
        ctypes.windll.user32.MessageBoxW(None, f"找不到程式資料夾：\n{app}\n\n請重新安裝 Chibi3D Studio。", "Chibi3D Studio", 0x10)
        return
    # PyInstaller 會改 DLL 搜尋路徑, 不還原的話子程式 (另一個版本的 Python) 可能載到這個 exe 的 DLL
    ctypes.windll.kernel32.SetDllDirectoryW(None)
    env = {k: v for k, v in os.environ.items() if not k.startswith("_PYI")}
    ok = python_ok(env)
    subprocess.Popen(["cmd", "/c", r".\start.bat" if ok else r".\setup.bat"], cwd=app, env=env,
                     creationflags=NO_WINDOW if ok else NEW_CONSOLE)


if __name__ == "__main__":
    main()
