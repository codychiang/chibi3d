"""把 3MF 混色調色盤上傳到 claude.ai 的公開網頁（同一個網址，別人看到的會更新）。

透過電腦上已登入的 Claude Code 指令列 `claude` 上傳，不需要帳號密碼。
  start.bat / pythonw app/uploader.pyw  桌面上傳 app（建議）：列出改了哪些檔案、上傳、檢查線上版本
  python upload_claude_ai.py          指令列：列出變更，開 Claude Code 上傳（發佈時按允許），完成後自動比對線上
  python upload_claude_ai.py --list   只列出變更，不上傳
  python upload_claude_ai.py --check  只讀線上版本跟本機比對（一樣就記成已同步）

**內容沒變就不上傳**：每次上傳成功後，把每個檔案的指紋 (SHA-256) 記在 .upload_state.json。
下次只上傳改過 / 新增的檔案，刪掉的檔案從網頁移除；全部都一樣就什麼都不做。
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

APP = Path(__file__).resolve().parent  # app/：本機程式與上傳紀錄
WEB = APP.parent / "web"  # web/：要上傳的網頁 (網頁上的路徑 = 相對於 web/ 的路徑)

# claude.ai 上的公開網頁「3MF 混色調色盤」
ARTIFACT_SLUG = "7fdbf9d7-33a2-4dd3-bbf6-d55858eb472c"
ARTIFACT_URL = "https://claude.ai/artifact/Gnjt6sjbqrUvba5DhiTtBV"
CLAUDE_MODEL = "haiku"
# 上次上傳成功時每個檔案的指紋（開頭是 . 所以不會被上傳）
STATE_FILE = APP / ".upload_state.json"


def claude_exe() -> str | None:
    return shutil.which("claude")


def claude_available() -> bool:
    return claude_exe() is not None


# ---------------------------------------------------------------- 「下載專案」用的檔案 (網頁上按了才在瀏覽器裡壓成 zip)
# claude.ai 上的網頁只有 web/ 的檔案，所以把專案其他檔案 (app/、start.bat、md/) 複製成「可以直接閱讀的文字檔」
# 放到 web/project/ (加 .txt 副檔名，claude.ai 一定能提供)，再用 web/js/project_files.js 列出清單。
# 不放 base64 這類看不懂的資料：發佈前 Claude 必須把每個檔案讀完，看不懂 / 讀不完的檔案不能發佈。
PROJECT = APP.parent  # 整個專案資料夾
PROJECT_COPY = WEB / "project"  # 非網頁檔的文字副本
MANIFEST_JS = WEB / "js" / "project_files.js"
OLD_BUNDLE_JS = WEB / "js" / "project_zip.js"  # 舊做法 (base64 zip)，產生新清單時刪掉
BUNDLE_NAME = "3mf-color-mixer.zip"
README = f"""3MF 混色調色盤：完整專案

  web/index.html      網頁本體。直接雙擊就能用（調色、3D 預覽、匯出）。
                      或執行 python app/main.py，用本機伺服器開（多一個「上傳」按鈕）。
  start.bat           開啟上傳 app：看網頁改了哪些檔案、本機預覽、上傳到 claude.ai。
  app/servers.py      關閉所有本機網頁伺服器（python app/servers.py）。
                      需要 Python 和已登入的 Claude Code；上傳到的是 app/upload_claude_ai.py
                      裡設定的那個 claude.ai 網頁（只有它的擁有者能上傳）。
  app/                本機程式（上傳 app、本機網頁伺服器）。
  md/設計手冊.md      程式架構與修改注意事項。

線上版：{ARTIFACT_URL}
"""


def _project_members() -> list[tuple[str, Path]]:
    """專案裡要給人下載的檔案：(專案裡的路徑, 本機路徑)。
    略過隱藏檔 / 資料夾 (上傳紀錄、線上快照、備份)、__pycache__、web/project/ 副本和清單本身。"""
    out = []
    for p in sorted(PROJECT.rglob("*")):
        parts = p.relative_to(PROJECT).parts
        if not p.is_file() or p in (MANIFEST_JS, OLD_BUNDLE_JS):
            continue
        if any(x.startswith(".") or x == "__pycache__" for x in parts):
            continue
        if parts[:2] == ("web", "project"):
            continue
        out.append(("/".join(parts), p))
    return out


def _write_if_changed(path: Path, data: bytes) -> bool:
    try:
        if path.read_bytes() == data:
            return False
    except OSError:
        pass
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return True


def build_bundle() -> bool:
    """更新 web/project/ 的文字副本和 web/js/project_files.js 清單。內容沒變就不寫檔，
    所以「內容沒變就不上傳」照樣成立。回傳 True = 有檔案更新。"""
    changed = False
    entries, keep = [], set()
    for name, p in _project_members():
        if name.startswith("web/"):
            url = name[len("web/"):]  # 網頁檔本來就在網頁上，直接抓
        else:
            url = "project/" + name + ("" if name.endswith(".txt") else ".txt")
            dst = WEB / url
            keep.add(dst)
            changed |= _write_if_changed(dst, p.read_bytes())
        entries.append({"zip": name, "url": url})
    if PROJECT_COPY.exists():  # 專案裡已經刪掉的檔案，副本也刪掉
        for f in sorted(PROJECT_COPY.rglob("*"), reverse=True):
            if f.is_file() and f not in keep:
                f.unlink()
                changed = True
            elif f.is_dir() and not any(f.iterdir()):
                f.rmdir()
    manifest = {"name": BUNDLE_NAME, "top": "3mf-color-mixer/", "readme": README, "files": entries}
    js = ("/* 自動產生 (app/upload_claude_ai.py 的 build_bundle)，不要手動修改。\n"
          "   「下載專案」的檔案清單：zip = 壓縮檔裡的路徑，url = 從網頁抓的位置。 */\n"
          "window.PROJECT_FILES=" + json.dumps(manifest, ensure_ascii=False, indent=1) + ";\n")
    changed |= _write_if_changed(MANIFEST_JS, js.encode("utf-8"))
    if OLD_BUNDLE_JS.exists():
        OLD_BUNDLE_JS.unlink()
        changed = True
    return changed

# ---------------------------------------------------------------- 檔案與變更
def upload_files() -> list[tuple[str, Path]]:
    """要上傳的檔案：(網頁上的路徑, 本機絕對路徑)。只看 web/ 資料夾，略過隱藏檔。"""
    out = []
    for p in sorted(WEB.rglob("*")):
        parts = p.relative_to(WEB).parts
        rel = "/".join(parts)
        if not p.is_file():
            continue
        if any(x.startswith(".") or x == "__pycache__" for x in parts):
            continue
        out.append((rel, p))
    return out


def file_hash(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def load_state() -> dict:
    try:
        st = json.loads(STATE_FILE.read_text(encoding="utf-8-sig"))
        return st if isinstance(st, dict) else {}
    except (OSError, ValueError):
        return {}


def save_state(version: str | None, uploaded: list[str], removed: list[str]) -> None:
    """上傳成功後記下現在每個檔案的指紋"""
    st = load_state()
    st.update(files={rel: file_hash(p) for rel, p in upload_files()}, version=version, time=time.time(),
              last={"uploaded": uploaded, "removed": removed})
    STATE_FILE.write_text(json.dumps(st, ensure_ascii=False, indent=1), encoding="utf-8")


def changes(force: bool = False) -> dict:
    """跟上次上傳成功時比較。force=True: 全部當成要上傳 (網頁和本機紀錄對不上時用)。
    回傳 {"changed": [(rel, path, 'new'|'modified')], "removed": [rel], "same": [rel], "first": bool}"""
    build_bundle()  # 先把「下載專案」的 zip 更新成目前的內容
    st = load_state()
    old = {} if force else (st.get("files") or {})
    changed, same = [], []
    now = upload_files()
    for rel, p in now:
        h = file_hash(p)
        if rel not in old:
            changed.append((rel, p, "new"))
        elif old[rel] != h:
            changed.append((rel, p, "modified"))
        else:
            same.append(rel)
    names = {rel for rel, _ in now}
    removed = [] if force else sorted(r for r in (st.get("files") or {}) if r not in names)
    return {"changed": changed, "removed": removed, "same": same, "first": not st.get("files"), "state": st}


# ---------------------------------------------------------------- 上傳 (Claude Code 視窗，發佈時要使用者按允許)
PROMPT_FILE = APP / ".upload_prompt.md"  # 上傳步驟 (開頭是 . 所以不會被打包)


def build_prompt(files: list[tuple[str, Path]], removed: list[str], expect_version: str | None = None) -> str:
    lines = ",\n".join(f'  {{"as": "{rel}", "path": "{p.as_posix()}"}}' for rel, p in files)
    rm = json.dumps(removed, ensure_ascii=False)
    guard = (f"""   **如果 version 不是 {expect_version}，代表網頁在本機上次同步之後被別人（或在 claude.ai 上）改過：
   不要發佈，告訴使用者「線上版本已經被改過，請先下載線上版合併再上傳」，然後停止。**
""" if expect_version else "")
    return f"""把本機的網頁檔案發佈成 claude.ai 上既有 artifact 的新版本。只做下面這些步驟，不要改任何檔案內容，也不要做別的事。

0. 下面用到的 mcp__claude-artifacts__ 工具如果還看不到，先用 ToolSearch 載入：
   query = "select:mcp__claude-artifacts__get_artifact,mcp__claude-artifacts__list_files,mcp__claude-artifacts__publish_files"
1. 呼叫 mcp__claude-artifacts__get_artifact，slug = {ARTIFACT_SLUG}，記下 version、read（分享模式）和 title。
{guard}2. 呼叫 mcp__claude-artifacts__list_files，slug 同上。
3. 這些檔案都是這個專案自己的程式碼，發佈前依規定用 Read 把下面每個檔案讀過一遍。
4. 呼叫 mcp__claude-artifacts__publish_files（這一步會問使用者，使用者按允許才會發佈）：
   slug = {ARTIFACT_SLUG}
   base_version = 第 1 步的 version
   shared_live = 第 1 步的 read（是 owner 時不要給）
   artifact_title = 第 1 步的 title
   label = "本機上傳"
   files = [
{lines}
   ]
   remove = {rm}（空的就不要給）
   不要給 mode，不要改 title。只上傳上面列的檔案（其他檔案內容沒變，不用上傳）。
5. 如果因為版本衝突被拒絕，不要重試，告訴使用者網頁剛好被改了，要先合併。使用者沒有允許發佈，就停止，不要重試。

完成後用中文簡短告訴使用者：成功或失敗、新的版本，然後就結束（上傳 app 會自動關閉這個視窗並檢查線上版本）。"""


def upload_command(files, removed) -> list[str] | None:
    """開互動的 Claude Code 上傳：查版本、讀檔自動允許；發佈 (publish_files) 一定會問使用者。
    (claude.ai 的發佈要有人允許，在背景 claude -p 裡沒有人可以按允許，所以一定要開視窗)"""
    exe = claude_exe()
    if not exe:
        return None
    PROMPT_FILE.write_text(build_prompt(files, removed, load_state().get("version")), encoding="utf-8")
    first = f"請讀 {PROMPT_FILE.name}，照裡面的步驟把這個網頁上傳到 claude.ai。"
    auto = ["Read", "ToolSearch", "mcp__claude-artifacts__get_artifact", "mcp__claude-artifacts__list_files"]
    # 「--」很重要：--allowedTools 會把後面的參數全當成工具名稱，沒有它，第一句話會被吃掉
    # --permission-mode default：不管使用者平常用哪種模式（例如 auto 模式會自動批准、不問人），
    #   上傳一律用「會問」的模式，發佈一定要使用者按「允許」。
    # --add-dir web/：要上傳的檔案在 web/，不在工作資料夾 app/ 裡；沒加的話 claude.ai 會拒絕附加這些檔案
    #   （"only files this session is allowed to read can be attached"）。
    return [exe, "--model", CLAUDE_MODEL, "--permission-mode", "default", "--add-dir", str(WEB),
            "--allowedTools", ",".join(auto), "--", first]


def _transcript_dir() -> Path | None:
    """Claude Code 把在 app/ 執行的對話記錄寫在 ~/.claude/projects/<路徑換成 -> 底下"""
    import re
    base = Path.home() / ".claude" / "projects"
    want = re.sub(r"[^A-Za-z0-9]", "-", str(APP)).lower()
    try:
        return next((d for d in base.iterdir() if d.is_dir() and d.name.lower() == want), None)
    except OSError:
        return None


def auto_close_console(proc, on_event=print, grace: float = 5.0) -> None:
    """看著這次上傳的 Claude Code 對話記錄：Claude 做完 (發佈完成、被拒絕、或因版本衝突停下) 就把它最後說的話
    記到 log，等 grace 秒後關掉主控台視窗。等「允許」時不會關 (那時還沒做完)。在背景執行緒呼叫，視窗關了就結束。"""
    started = time.time()
    session, pos, ended_at = None, 0, None
    publish_ids = set()
    while proc.poll() is None:
        time.sleep(1)
        d = _transcript_dir()
        if session is None and d:  # 找這次的對話：啟動之後建立、第一句話提到上傳步驟檔
            for f in sorted(d.glob("*.jsonl"), key=lambda x: x.stat().st_mtime, reverse=True):
                if f.stat().st_mtime < started - 2:
                    break
                try:
                    head = f.read_text(encoding="utf-8", errors="replace")[:20000]
                except OSError:
                    continue
                if PROMPT_FILE.name in head:
                    session = f
                    break
        if session is None:
            continue
        try:
            with open(session, encoding="utf-8", errors="replace") as fh:
                fh.seek(pos)
                chunk = fh.read()
                pos = fh.tell()
        except OSError:
            continue
        for line in chunk.splitlines():
            try:
                e = json.loads(line)
            except ValueError:
                continue
            m = e.get("message")
            if not isinstance(m, dict) or not isinstance(m.get("content"), list):
                continue
            for c in m["content"]:
                if c.get("type") == "tool_use" and c.get("name") == "mcp__claude-artifacts__publish_files":
                    publish_ids.add(c.get("id"))
                elif c.get("type") == "tool_result" and c.get("tool_use_id") in publish_ids:
                    on_event("發佈" + ("沒有成功：" + _short(c.get("content")) if c.get("is_error") else "完成"))
                elif c.get("type") == "text" and e.get("type") == "assistant" and m.get("stop_reason") == "end_turn":
                    on_event("Claude：" + _short(c.get("text")))
            if e.get("type") == "assistant" and m.get("stop_reason") == "end_turn":
                ended_at = time.time()
        if ended_at and time.time() - ended_at >= grace:
            on_event("上傳流程結束，自動關閉 Claude Code 視窗")
            flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
            subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True, creationflags=flags)
            return


def open_upload_console(files, removed):
    """開一個新的主控台視窗跑上傳，回傳 Popen (視窗關掉 = 行程結束)。找不到 claude 回傳 None。"""
    cmd = upload_command(files, removed)
    if not cmd:
        return None
    flags = getattr(subprocess, "CREATE_NEW_CONSOLE", 0)
    return subprocess.Popen(cmd, cwd=APP, creationflags=flags)


def _short(content) -> str:
    if isinstance(content, list):
        content = " ".join(c.get("text", "") for c in content if isinstance(c, dict))
    s = str(content or "").replace("\n", " ")
    return s[:200] + ("…" if len(s) > 200 else "")


# ---------------------------------------------------------------- 檢查線上版本 (只讀)
def fetch_remote(on_event=print, tries: int = 3) -> dict | None:
    """讀線上網頁目前的版本和每個檔案的 sha256 (只讀，不會改任何東西)。
    直接解析 list_files 回傳的 JSON，不靠模型轉述指紋。連不上時自動重試。回傳 {"version", "files": {路徑: sha256}}"""
    exe = claude_exe()
    if not exe:
        on_event("找不到 claude 指令")
        return None
    prompt = (f"只讀取，不要修改任何東西。工具看不到就先用 ToolSearch 載入 "
              f"\"select:mcp__claude-artifacts__list_files\"。然後呼叫 mcp__claude-artifacts__list_files，"
              f"slug = {ARTIFACT_SLUG}，回答「好了」就結束。")
    cmd = [exe, "-p", "--model", CLAUDE_MODEL, "--output-format", "stream-json", "--verbose",
           "--allowedTools", "ToolSearch,mcp__claude-artifacts__list_files"]
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    for attempt in range(1, tries + 1):
        if attempt > 1:
            on_event(f"重試讀取線上版本（第 {attempt} 次）…")
            time.sleep(5)
        try:
            p = subprocess.run(cmd, cwd=APP, input=prompt, capture_output=True, text=True, encoding="utf-8",
                               errors="replace", timeout=240, creationflags=flags)
        except (OSError, subprocess.TimeoutExpired) as e:
            on_event(f"讀取線上版本失敗：{e}")
            continue
        for line in p.stdout.splitlines():
            try:
                ev = json.loads(line)
            except ValueError:
                continue
            if ev.get("type") != "user":
                continue
            for c in (ev.get("message") or {}).get("content") or []:
                if c.get("type") != "tool_result" or c.get("is_error"):
                    continue
                body = c.get("content")
                if isinstance(body, list):
                    body = "".join(x.get("text", "") for x in body if isinstance(x, dict))
                try:
                    d = json.loads(body)
                except (TypeError, ValueError):
                    continue
                if isinstance(d, dict) and d.get("version") and isinstance(d.get("files"), list):
                    return {"version": d["version"],
                            "files": {f["path"]: f.get("sha256") for f in d["files"] if f.get("path")}}
    return None


def compare_remote(remote: dict) -> dict:
    """本機 web/ 跟線上逐檔比對。回傳 {"same": bool, "differ": [...], "local_only": [...], "remote_only": [...]}"""
    local = {rel: file_hash(p) for rel, p in upload_files()}
    rf = remote["files"]
    differ = sorted(r for r in local if r in rf and rf[r] != local[r])
    local_only = sorted(r for r in local if r not in rf)
    remote_only = sorted(r for r in rf if r not in local)
    return {"same": not (differ or local_only or remote_only), "differ": differ, "local_only": local_only,
            "remote_only": remote_only}


def verify_and_record(on_event=print) -> dict:
    """讀線上版本並跟本機比對；完全一樣就記成「已同步」(更新 .upload_state.json)。
    回傳 {"ok": 讀到了沒, "same", "version", "message", ...比對結果}"""
    build_bundle()
    on_event("讀取線上版本（只讀）…")
    remote = fetch_remote(on_event)
    if not remote:
        return {"ok": False, "same": False, "version": None, "message": "讀不到線上版本（claude-artifacts 沒連上？）"}
    cmp = compare_remote(remote)
    st = load_state()
    if cmp["same"]:
        if st.get("version") != remote["version"] or st.get("files") != {r: file_hash(p) for r, p in upload_files()}:
            save_state(remote["version"], [], [])
            msg = f"線上版本 {remote['version']} 跟本機完全一樣，已記錄為同步"
        else:
            msg = f"線上版本 {remote['version']} 跟本機完全一樣"
    else:
        n = len(cmp["differ"]) + len(cmp["local_only"]) + len(cmp["remote_only"])
        changed_online = st.get("version") and st.get("version") != remote["version"]
        msg = (f"線上版本 {remote['version']} 跟本機有 {n} 個檔案不一樣"
               + ("；而且線上在上次同步之後被改過，上傳前要先下載合併" if changed_online else ""))
    return dict(cmp, ok=True, version=remote["version"], message=msg,
                changed_online=bool(st.get("version") and st.get("version") != remote["version"]))


# ---------------------------------------------------------------- 給 main.py / 指令列
def open_upload_window() -> dict:
    """給 main.py 網頁上的「上傳到 claude.ai」按鈕用：開啟桌面上傳 app，馬上回傳。"""
    pyw = Path(sys.executable).with_name("pythonw.exe")
    exe = str(pyw) if pyw.is_file() else sys.executable
    subprocess.Popen([exe, str(APP / "uploader.pyw")], cwd=APP)
    return {"ok": True, "message": "已開啟上傳視窗：看過變更後按「上傳」", "url": ARTIFACT_URL}


def describe(ch: dict) -> list[str]:
    tag = {"new": "新增", "modified": "已修改"}
    out = [f"  {tag[k]}  {rel}" for rel, _, k in ch["changed"]] + [f"  刪除    {rel}" for rel in ch["removed"]]
    return out


def main() -> None:
    args = sys.argv[1:]
    print(f"目標：{ARTIFACT_URL}")
    if "--check" in args:
        res = verify_and_record(on_event=lambda s: print("  " + s))
        print(("✓ " if res.get("same") else "• ") + res["message"])
        for k, label in (("differ", "內容不同"), ("local_only", "只有本機有"), ("remote_only", "只有線上有")):
            for r in res.get(k) or []:
                print(f"    {label}  {r}")
        return
    ch = changes("--force" in args)
    if not ch["changed"] and not ch["removed"]:
        print(f"內容跟上次上傳的一樣（{len(ch['same'])} 個檔案），不用上傳。")
        return
    print("要更新的檔案：")
    print("\n".join(describe(ch)))
    if "--list" in args:
        return
    cmd = upload_command([(r, p) for r, p, _ in ch["changed"]], ch["removed"])
    if not cmd:
        print("找不到 claude 指令，請先安裝並登入 Claude Code")
        sys.exit(1)
    print("\n接下來開啟 Claude Code：檢查會自動做，到發佈那一步會問你，按「允許」才會上傳。完成後輸入 /exit。\n")
    subprocess.run(cmd, cwd=APP)
    print("\n檢查線上版本…")
    res = verify_and_record(on_event=lambda s: print("  " + s))
    print(("✓ 上傳完成：" if res.get("same") else "• ") + res["message"])
    sys.exit(0 if res.get("same") else 1)


if __name__ == "__main__":
    main()
