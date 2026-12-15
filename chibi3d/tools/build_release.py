"""
打包 Chibi3D Studio。視窗版是 packager.pyw (雙擊 chibi3d\\pack.bat), 這裡是它用的核心, 也可以直接用指令列:

  python tools\\build_release.py            ZIP 和安裝程式都做
  python tools\\build_release.py zip        只做 ZIP
  python tools\\build_release.py setup      只做安裝程式

產出 (dist/):
  Chibi3D-<版本>.zip          免安裝: 解壓縮後雙擊 Chibi3D.exe
  Chibi3D-Setup-<版本>.exe    安裝程式 (Inno Setup): 桌面捷徑、開始選單、解除安裝, 只裝給目前使用者
兩者內容相同:
  Chibi3D.exe               啟動器 (launcher.py, 用 PyInstaller 編成)
  讀我.txt                  安裝與使用說明、授權摘要
  chibi3d/                  本程式 (不含 dist、tools、__pycache__), 含 imgto3d/ 和 direct/
不包含: Python 本身、venv、AI 模型 (第一次使用時由程式下載), 使用者的設定與作品。

需要的工具: PyInstaller、Inno Setup 6; 沒有的話 install_tools() 會自動安裝。
"""
import glob
import hashlib
import importlib.util
import os
import re
import shutil
import subprocess
import sys
import time
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.dirname(HERE)  # chibi3d/
DIST = os.path.join(APP, "dist")
WORK = os.path.join(DIST, "_build")  # 暫存, 可以整個刪掉
VERSION_FILE = os.path.join(APP, "core", "chibi_common.py")
VERSION_RE = re.compile(rb'^VERSION = "([^"]+)"', re.M)

SKIP_DIRS = {"__pycache__", "dist", "tools", ".git", ".backup", ".remote"}
SKIP_FILES = {"pack.bat", ".gitignore"}
SKIP_EXT = {".pyc", ".pyo", ".log", ".tmp"}
NEED = ["start.bat", "setup.bat", "chibi3d.ico", "web_app/main.py", "web_app/web/shell.html",
        "imgto3d/core/img2print.py", "imgto3d/web_app/main.py", "direct/web_app/main.py"]
NO_WINDOW = 0x08000000

README = """Chibi3D Studio {ver}
用一句描述或隨機產生 Q 版角色，轉成可以 3D 列印的模型（STL／多色 3MF）。

■ 開始使用
1. 免安裝版（ZIP）：把整個 Chibi3D 資料夾解壓縮到想要的位置（路徑不要有特殊符號）。
   安裝版：用桌面或開始選單的捷徑開啟即可。
2. 雙擊「Chibi3D.exe」。
   - 電腦沒有 Python 時會問要不要自動安裝 Python 3.12（只裝在目前的使用者，不需要系統管理員）。
   - Windows 跳出「已保護您的電腦」時，按「其他資訊」→「仍要執行」（程式沒有付費的數位簽章）。
3. 第一次開啟會出現設定精靈：選一個空資料夾當 AI 環境（venv，約 10 GB），按「建立 / 修復套件」。
   AI 模型第一次使用時才下載：生圖約 2.6 GB；轉 3D 用混元約 32 GB、用 TripoSR 約 1.7 GB。

■ 建議硬體
- NVIDIA 顯示卡 4 GB 以上（沒有也能用 CPU，但轉 3D 會很慢）
- 硬碟可用空間 50 GB 以上

■ 授權
本程式使用多個開源 AI 模型，各有授權條件（例如混元 3D 不適用於歐盟、英國、韓國）。
請在程式右下角「關於 / 授權」查看；每個作品資料夾都會附 CREDITS.txt。
商業使用前請閱讀各授權全文。

打包時間：{when}
"""


class BuildError(Exception):
    """打包不能繼續, 訊息直接給使用者看"""


# ---------------------------------------------------------------- 版本
def get_version() -> str:
    with open(VERSION_FILE, "rb") as f:
        m = VERSION_RE.search(f.read())
    if not m:
        raise BuildError(f"在 {VERSION_FILE} 找不到 VERSION")
    return m.group(1).decode()


def set_version(ver: str) -> None:
    if not re.fullmatch(r"\d+\.\d+\.\d+", ver):
        raise BuildError(f"版本號要像 0.5.1 這樣三段數字：{ver}")
    with open(VERSION_FILE, "rb") as f:
        data = f.read()
    with open(VERSION_FILE, "wb") as f:
        f.write(VERSION_RE.sub(f'VERSION = "{ver}"'.encode(), data, count=1))


# ---------------------------------------------------------------- 打包工具
def find_iscc():
    for base in (os.environ.get("LOCALAPPDATA", "") + r"\Programs", os.environ.get("ProgramFiles(x86)", ""),
                 os.environ.get("ProgramFiles", "")):
        p = os.path.join(base, "Inno Setup 6", "ISCC.exe")
        if os.path.isfile(p):
            return p
    return shutil.which("ISCC")


def has_pyinstaller() -> bool:
    importlib.invalidate_caches()
    return importlib.util.find_spec("PyInstaller") is not None


def python_exe() -> str:
    """視窗版是 pythonw 跑的, 子程式要用有輸出的 python.exe"""
    p = os.path.join(os.path.dirname(sys.executable), "python.exe")
    return p if os.path.isfile(p) else sys.executable


def run(cmd, what, log) -> None:
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
    try:
        p = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env,
                             text=True, encoding="utf-8", errors="replace", creationflags=NO_WINDOW)
    except OSError as e:
        raise BuildError(f"{what}無法執行：{e}") from None
    tail = []
    for line in p.stdout:
        line = line.rstrip()
        if line:
            tail = (tail + [line])[-15:]
    if p.wait():
        for line in tail:
            log("    " + line)
        raise BuildError(f"{what}失敗（代碼 {p.returncode}），原因看上面的訊息")


def install_tools(kinds, log) -> None:
    if not has_pyinstaller():
        log("安裝 PyInstaller…")
        run([python_exe(), "-m", "pip", "install", "--user" if sys.prefix == sys.base_prefix else "--no-input",
             "pyinstaller"], "安裝 PyInstaller", log)
        import site
        if site.getusersitepackages() not in sys.path:
            sys.path.append(site.getusersitepackages())
        if not has_pyinstaller():
            raise BuildError("PyInstaller 裝好了但找不到，請關掉打包工具再開一次")
    if "setup" in kinds and not find_iscc():
        log("安裝 Inno Setup…")
        run(["winget", "install", "-e", "--id", "JRSoftware.InnoSetup", "--scope", "user", "--silent",
             "--accept-package-agreements", "--accept-source-agreements", "--disable-interactivity"], "安裝 Inno Setup", log)
        if not find_iscc():
            raise BuildError("Inno Setup 裝好了但找不到 ISCC.exe")


# ---------------------------------------------------------------- 要打包的檔案
def app_files():
    """=> [(完整路徑, 相對 chibi3d/ 的路徑)]"""
    out = []
    for root, dirs, files in os.walk(APP):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
        for f in sorted(files):
            if os.path.splitext(f)[1].lower() in SKIP_EXT or (root == APP and f in SKIP_FILES):
                continue
            p = os.path.join(root, f)
            out.append((p, os.path.relpath(p, APP)))
    return out


def fingerprint() -> float:
    """程式最後修改時間 (自動打包用: 變大 = 程式改過)"""
    t = 0.0
    for p, _ in app_files():
        try:
            t = max(t, os.path.getmtime(p))
        except OSError:
            pass
    return t


def check(files, log) -> None:
    miss = [n for n in NEED if not os.path.isfile(os.path.join(APP, n))]
    if miss:
        raise BuildError("缺少必要的檔案：" + "、".join(miss))
    home = os.path.expanduser("~").lower()
    bad, leaks = [], []
    for p, rel in files:
        ext = os.path.splitext(p)[1].lower()
        if ext not in (".py", ".js", ".html", ".css", ".md", ".bat", ".txt", ".json"):
            continue
        with open(p, "rb") as f:
            data = f.read()
        if ext == ".py":
            try:
                compile(data, rel, "exec", dont_inherit=True)
            except (SyntaxError, ValueError) as e:
                bad.append(f"{rel}：{e}")
        text = data.decode("utf-8", "replace").lower().replace("\\\\", "\\").replace("/", "\\")
        if home in text:
            leaks.append(rel)
    if bad:
        raise BuildError("程式有語法錯誤：\n" + "\n".join(bad))
    for rel in leaks:
        log(f"  ⚠ {rel} 裡有你的使用者資料夾路徑，會一起打包出去")


# ---------------------------------------------------------------- 各步驟
def build_launcher(ver, log) -> str:
    """Chibi3D.exe; 原始碼、圖示、版本都沒變就用上次編好的"""
    src, ico = os.path.join(HERE, "launcher.py"), os.path.join(APP, "chibi3d.ico")
    h = hashlib.sha256(ver.encode())
    for p in (src, ico):
        with open(p, "rb") as f:
            h.update(f.read())
    out = os.path.join(WORK, "launcher")
    exe, stamp = os.path.join(out, "Chibi3D.exe"), os.path.join(out, "stamp.txt")
    if os.path.isfile(exe) and os.path.isfile(stamp):
        with open(stamp) as f:
            if f.read() == h.hexdigest():
                log("  Chibi3D.exe 沒有變，沿用上次的")
                return exe
    os.makedirs(out, exist_ok=True)
    vt = tuple(int(x) for x in ver.split(".")) + (0,)
    info = os.path.join(out, "version.txt")
    with open(info, "w", encoding="utf-8") as f:
        f.write(f"""VSVersionInfo(ffi=FixedFileInfo(filevers={vt}, prodvers={vt}), kids=[
  StringFileInfo([StringTable('040404b0', [StringStruct('FileDescription', 'Chibi3D Studio'),
    StringStruct('ProductName', 'Chibi3D Studio'), StringStruct('FileVersion', '{ver}'),
    StringStruct('ProductVersion', '{ver}'), StringStruct('OriginalFilename', 'Chibi3D.exe')])]),
  VarFileInfo([VarStruct('Translation', [0x0404, 1200])])])""")
    run([python_exe(), "-m", "PyInstaller", "--noconfirm", "--clean", "--onefile", "--windowed", "--name", "Chibi3D",
         "--icon", ico, "--version-file", info, "--exclude-module", "tkinter",
         "--distpath", out, "--workpath", os.path.join(WORK, "pyi"), "--specpath", out, src], "編譯 Chibi3D.exe", log)
    with open(stamp, "w") as f:
        f.write(h.hexdigest())
    return exe


def stage(files, launcher, ver) -> str:
    """把要散布的內容排好在 _build/Chibi3D"""
    root = os.path.join(WORK, "Chibi3D")
    if os.path.isdir(root):
        shutil.rmtree(root)
    for p, rel in files:
        dst = os.path.join(root, "chibi3d", rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(p, dst)
    shutil.copy2(launcher, os.path.join(root, "Chibi3D.exe"))
    with open(os.path.join(root, "讀我.txt"), "w", encoding="utf-8-sig", newline="\r\n") as f:
        f.write(README.format(ver=ver, when=time.strftime("%Y-%m-%d %H:%M")))
    return root


def make_zip(root, ver) -> str:
    dst = os.path.join(DIST, f"Chibi3D-{ver}.zip")
    tmp = os.path.join(WORK, "out.zip")
    n = 0
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
        for d, _, files in os.walk(root):
            for f in files:
                p = os.path.join(d, f)
                z.write(p, os.path.join("Chibi3D", os.path.relpath(p, root)))
                n += 1
    with zipfile.ZipFile(tmp) as z:
        if z.testzip() or len(z.namelist()) != n:
            raise BuildError("ZIP 檢查沒有通過，請再打包一次")
    replace(tmp, dst)
    return dst


def make_setup(root, ver, log) -> str:
    name = f"Chibi3D-Setup-{ver}"
    # 執行後產生的 __pycache__ 不在安裝清單裡, 要逐一列出解除安裝時才刪得掉
    pyc = os.path.join(WORK, "pycache.iss")
    with open(pyc, "w", encoding="utf-8-sig") as f:
        for d, _, files in os.walk(root):
            if any(x.endswith(".py") for x in files):
                f.write(f'Type: filesandordirs; Name: "{{app}}\\{os.path.relpath(d, root)}\\__pycache__"\n')
    run([find_iscc(), "/Qp", f"/DAppVer={ver}", f"/DSrc={root}", f"/DPycache={pyc}", f"/O{WORK}", f"/F{name}",
         os.path.join(HERE, "installer.iss")], "製作安裝程式", log)
    dst = os.path.join(DIST, name + ".exe")
    replace(os.path.join(WORK, name + ".exe"), dst)
    return dst


def replace(tmp, dst) -> None:
    try:
        os.replace(tmp, dst)
    except OSError:
        raise BuildError(f"無法寫入 {dst}，可能正在使用中，關掉它再打包一次") from None


def build(kinds=("zip", "setup"), log=print, progress=lambda pct: None) -> list:
    """全部跑完 => 產出的檔案路徑"""
    t0 = time.time()
    ver = get_version()
    if not re.fullmatch(r"\d+\.\d+\.\d+", ver):
        raise BuildError(f"版本號要像 0.5.1 這樣三段數字：{ver}")
    os.makedirs(WORK, exist_ok=True)
    log(f"開始打包 Chibi3D Studio {ver}")
    progress(3)
    install_tools(kinds, log)
    progress(10)
    files = app_files()
    log(f"① 檢查 {len(files)} 個檔案")
    check(files, log)
    progress(20)
    log("② 製作 Chibi3D.exe")
    exe = build_launcher(ver, log)
    progress(55)
    log("③ 整理檔案")
    root = stage(files, exe, ver)
    progress(65)
    out = []
    if "zip" in kinds:
        log("④ 製作 ZIP")
        out.append(make_zip(root, ver))
        progress(75)
    if "setup" in kinds:
        log("⑤ 製作安裝程式")
        out.append(make_setup(root, ver, log))
    progress(100)
    for p in out:
        log(f"✓ {os.path.basename(p)}（{os.path.getsize(p) / 1e6:.1f} MB）")
    log(f"完成，花了 {time.time() - t0:.0f} 秒")
    return out


if __name__ == "__main__":
    for s in (sys.stdout, sys.stderr):
        s.reconfigure(encoding="utf-8", errors="replace")
    want = sys.argv[1:] or ["zip", "setup"]
    if set(want) - {"zip", "setup"}:
        sys.exit(__doc__)
    try:
        build(want)
    except BuildError as e:
        sys.exit(f"✗ {e}")
