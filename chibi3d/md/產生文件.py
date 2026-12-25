"""
產生文件 — 重新產生 md/檔案清單.md、md/變更紀錄.md、md/requirements-venv.txt (改完程式、commit 之後跑一次)

    python md\\產生文件.py [chibi3d 資料夾] [venv 資料夾]
"""
import os, re, subprocess, ast, sys, datetime
root = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
venv = sys.argv[2] if len(sys.argv) > 2 else r"D:\pyvenv\3d"
os.chdir(root)
files = subprocess.run(["git", "-c", "core.quotepath=false", "ls-files"], capture_output=True, text=True, encoding="utf-8").stdout.split("\n")
files = [f for f in files if f and os.path.isfile(f)]

def desc(f):
    ext = os.path.splitext(f)[1].lower()
    try:
        txt = open(f, encoding="utf-8", errors="replace").read(20000)
    except Exception:
        return ""
    line = ""
    if ext == ".py":
        try:
            d = ast.get_docstring(ast.parse(open(f, encoding="utf-8", errors="replace").read()))
        except Exception:
            d = None
        if d:
            line = d.strip().splitlines()[0]
        else:
            m = re.search(r"^\s*#\s*(.+)$", txt, re.M)
            line = m.group(1) if m else ""
    elif ext in (".js", ".mjs"):
        m = re.search(r"^\s*(?://|/\*\*?)\s*(.+?)\s*(?:\*/)?$", txt, re.M)
        line = m.group(1) if m else ""
        if line.startswith("@license") or "Copyright" in line:
            line = "第三方程式庫（見第三方元件.md）"
    elif ext == ".html":
        m = re.search(r"<title>(.*?)</title>", txt, re.S)
        c = re.search(r"<!--\s*(.+?)\s*-->", txt, re.S)
        line = (m.group(1).strip() if m else "") or (c.group(1).splitlines()[0] if c else "")
    elif ext == ".bat":
        m = re.search(r"^rem\s+(.+)$", txt, re.M | re.I)
        line = m.group(1) if m else ""
    elif ext == ".md":
        m = re.search(r"^#\s*(.+)$", txt, re.M)
        line = m.group(1) if m else ""
    elif ext == ".css":
        m = re.search(r"/\*\s*(.+?)\s*\*/", txt)
        line = m.group(1) if m else "樣式"
    elif ext == ".json":
        line = "資料 / 設定"
    elif ext in (".txt", ".markdown") and "LICENSE" in f.upper():
        line = "授權條款"
    return line.replace("|", "／")[:120]

def nlines(f):
    try:
        return sum(1 for _ in open(f, encoding="utf-8", errors="replace"))
    except Exception:
        return 0

groups = {}
for f in files:
    groups.setdefault(os.path.dirname(f) or ".", []).append(f)
out = ["# 檔案清單（自動產生）", "",
       f"> 由 `md/產生文件.py` 從 git 追蹤的檔案自動產生（{datetime.date.today()}），共 {len(files)} 個檔案。",
       "> 說明欄取自每個檔案開頭的說明（Python docstring、JS／CSS 第一行註解、HTML `<title>`、bat 的 `rem`）。",
       "> 還原程式時：照 README 的順序，對照這張表確認每個檔案都在、用途對得上。", ""]
total = 0
for g in sorted(groups):
    out += [f"## `{g}/`", "", "| 檔案 | 行數 | 用途 |", "|---|---:|---|"]
    for f in sorted(groups[g]):
        n = nlines(f); total += n
        out.append(f"| `{os.path.basename(f)}` | {n:,} | {desc(f)} |")
    out.append("")
out.insert(3, f"> 總行數約 {total:,} 行（含第三方程式庫）。")
open("md/檔案清單.md", "w", encoding="utf-8", newline="\n").write("\n".join(out) + "\n")

# 變更紀錄 (git log)
log = subprocess.run(["git", "log", "--reverse", "--date=short", "--pretty=format:%ad|%h|%s"], capture_output=True, text=True, encoding="utf-8").stdout.splitlines()
o = ["# 變更紀錄（自動產生）", "", f"> 由 `md/產生文件.py` 從 git 歷史產生（{datetime.date.today()}，{len(log)} 個 commit，由舊到新）。功能細節見設計手冊與路線圖。", ""]
cur = None
for l in log:
    d, h, s = l.split("|", 2)
    if d != cur:
        o += ["", f"## {d}", ""]; cur = d
    o.append(f"- `{h}` {s}")
open("md/變更紀錄.md", "w", encoding="utf-8", newline="\n").write("\n".join(o) + "\n")
print("files", len(files), "lines", total, "commits", len(log))

# venv 的精確套件版本 (還原環境用)
py = os.path.join(venv, "Scripts", "python.exe")
if os.path.isfile(py):
    fr = subprocess.run([py, "-m", "pip", "freeze", "--all"], capture_output=True, text=True, encoding="utf-8").stdout
    ver = subprocess.run([py, "--version"], capture_output=True, text=True).stdout.strip()
    open("md/requirements-venv.txt", "w", encoding="utf-8", newline="\n").write(
        f"# AI venv 的精確套件版本（{ver}，{datetime.date.today()}，由 md/產生文件.py 產生）\n"
        "# torch 是 CUDA 12.6 版：pip install -r 前先裝 torch（見 環境與安裝.md）\n" + fr)
    print("requirements", len(fr.splitlines()))

