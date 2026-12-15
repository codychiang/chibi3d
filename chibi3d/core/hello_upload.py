"""「👋 Hello」分頁: 檢查上傳條件，並把 web_app/web/hello/site/index.html 發佈到 claude.ai。

發佈交給電腦上已登入的 Claude Code (claude 指令)：開一個主控台視窗，查版本、讀檔自動做，
publish_files 沒有預先允許，一定要使用者在那個視窗按「允許」才會發佈。
這裡看那次對話的記錄檔，發佈成功就把網頁連結和版本記在 LOCAL_DIR/hello_upload.json，下次更新同一個網頁。
"""
import glob
import hashlib
import json
import os
import shutil
import subprocess
import threading
import time
import uuid

import chibi_common as cc

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
STATE_FILE = os.path.join(cc.LOCAL_DIR, "hello_upload.json")
MODEL = "haiku"
PUBLISH = "mcp__claude-artifacts__publish_files"
AUTO_TOOLS = "Read,ToolSearch,mcp__claude-artifacts__get_artifact,mcp__claude-artifacts__list_files"
MAX_LINE = 2000  # 一行太長 Claude 讀不完，會拒絕發佈

_lock = threading.Lock()
_job = {"running": False, "msg": "", "ok": None}


def _env():
    """不要把「正在 Claude Code 裡」的環境變數帶給新開的 claude"""
    return {k: v for k, v in os.environ.items() if not k.upper().startswith("CLAUDE")}


def load_state():
    try:
        with open(STATE_FILE, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def save_state(d):
    os.makedirs(os.path.dirname(STATE_FILE), exist_ok=True)
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)


def _run(args):
    r = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace",
                       stdin=subprocess.DEVNULL, timeout=30, creationflags=NO_WINDOW, env=_env())
    return r.stdout.strip()


def _check_page(page):
    """(可不可以上傳, 說明, sha256)"""
    try:
        with open(page, "rb") as f:
            raw = f.read()
        text = raw.decode("utf-8")
    except OSError:
        return False, "找不到 site/index.html", None
    except UnicodeDecodeError:
        return False, "site/index.html 不是 UTF-8 編碼，請另存成 UTF-8", None
    if not text.lstrip("\ufeff \r\n\t").lower().startswith("<!doctype html"):
        return False, "site/index.html 開頭要是 <!DOCTYPE html>", None
    if max(map(len, text.splitlines())) > MAX_LINE:
        return False, f"有一行超過 {MAX_LINE} 字，Claude 讀不完會拒絕發佈，請拆短", None
    return True, f"site/index.html（{len(raw) / 1024:.1f} KB）", hashlib.sha256(raw).hexdigest()


def build_prompt(page, state):
    head = ("把本機的一個網頁檔發佈到 claude.ai。只做下面的步驟，不要改任何檔案，也不要做別的事。\n"
            "工具還看不到時，先用 ToolSearch 載入 \"select:mcp__claude-artifacts__get_artifact,"
            f"mcp__claude-artifacts__list_files,{PUBLISH}\"。\n"
            f"1. 用 Read 把 {page} 完整讀一遍。\n")
    files = json.dumps([{"as": "index.html", "path": page.replace(os.sep, "/")}], ensure_ascii=False)
    if state.get("slug"):
        body = (f"2. 呼叫 get_artifact（slug = {state['slug']}），記下 version、read、title；再呼叫 list_files（同一個 slug）。\n"
                f"   version 如果不是 {state.get('version')}，代表線上被改過：不要發佈，告訴使用者要先合併，然後停止。\n"
                f"3. 呼叫 publish_files：slug = {state['slug']}，base_version = 剛查到的 version，"
                f"shared_live = 剛查到的 read（是 owner 就不要給），artifact_title = 剛查到的 title，files = {files}。不要給 title。\n")
    else:
        body = f"2. 呼叫 publish_files 建立新網頁：title = \"Hello\"，icon = \"hand\"，files = {files}。不要給 slug。\n"
    return head + body + ("publish_files 會問使用者，按允許才會發佈。使用者不允許、被拒絕或版本衝突時就停止，不要重試。\n"
                          "最後用中文簡短說成功或失敗。")


def build_command(exe, page, state, session_id):
    prompt = build_prompt(page, state)
    if not exe.lower().endswith(".exe"):
        prompt = prompt.replace("\n", " ")  # claude.cmd: 命令列參數不能換行
    # default 模式: 就算平常用 auto 模式也會問；「--」把第一句話跟 --allowedTools 隔開
    return [exe, "--model", MODEL, "--permission-mode", "default", "--session-id", session_id,
            "--allowedTools", AUTO_TOOLS, "--", prompt]


def check(hello_dir):
    """上傳前的必要條件 => {ready, items: [{ok, name, text, fix}], changed, url, version, job, prompt}"""
    page = os.path.join(hello_dir, "site", "index.html")
    state, items = load_state(), []

    def add(ok, name, text, fix=""):
        items.append({"ok": bool(ok), "name": name, "text": text, "fix": "" if ok else fix})

    exe, projects = shutil.which("claude"), ""
    if not exe:
        add(False, "Claude Code", "找不到 claude 指令", "先安裝 Claude Code，裝好後重新啟動 Chibi3D")
        add(False, "登入 claude.ai", "要先有 Claude Code 才能檢查")
    else:
        try:
            add(True, "Claude Code", _run([exe, "--version"]) or "已安裝")
        except (OSError, subprocess.TimeoutExpired) as e:
            add(False, "Claude Code", f"claude 指令執行失敗：{e}", "在終端機執行 claude --version 看錯誤訊息")
        try:
            a = json.loads(_run([exe, "auth", "status"]) or "{}")
        except (OSError, ValueError, subprocess.TimeoutExpired):
            a = {}
        projects = a.get("projectsDirectory") or ""
        login = "在終端機執行 claude auth login，登入後按「重新檢查」"
        if not a.get("loggedIn"):
            add(False, "登入 claude.ai", "還沒登入（或查不到登入狀態）", login)
        elif a.get("authMethod") != "claude.ai":
            add(False, "登入 claude.ai", f"目前用的是 {a.get('authMethod')}，發佈網頁要用 claude.ai 帳號", login)
        else:
            add(True, "登入 claude.ai", "已登入")
    ok, text, sha = _check_page(page)
    add(ok, "網頁檔", text, "修好檔案後按「重新檢查」")
    return {"ready": all(i["ok"] for i in items), "items": items, "changed": sha != state.get("sha256"),
            "url": state.get("url") or "", "version": state.get("version") or "", "read": state.get("read") or "", "time": state.get("time"),
            "job": dict(_job), "prompt": build_prompt(page, state), "_exe": exe, "_projects": projects, "_sha": sha}


def _tool_json(text):
    """工具回傳的文字 => 開頭的 JSON (後面可能還接著說明文字); 不是 JSON = None"""
    try:
        return json.JSONDecoder().raw_decode(text.lstrip())[0]
    except ValueError:
        return None


def parse_transcript(lines, seen):
    """讀對話記錄的新內容, 更新 seen: {ids, asked, result, error, ended}"""
    for line in lines:
        try:
            e = json.loads(line)
        except ValueError:
            continue
        m = e.get("message")
        if not isinstance(m, dict):
            continue
        for c in m.get("content") if isinstance(m.get("content"), list) else []:
            if c.get("type") == "tool_use" and c.get("name") == PUBLISH:
                seen["ids"].add(c.get("id"))
                seen["asked"], seen["error"] = True, ""
            elif c.get("type") == "tool_result" and c.get("tool_use_id") in seen["ids"]:
                body = c.get("content")
                parts = [x.get("text", "") for x in body if isinstance(x, dict)] if isinstance(body, list) else [str(body or "")]
                for p in parts:
                    d = _tool_json(p)
                    if not c.get("is_error") and isinstance(d, dict) and d.get("slug") and d.get("version"):
                        seen["result"] = d
                if not seen["result"]:
                    seen["error"] = " ".join(parts).replace("\n", " ")[:200]
        if e.get("type") == "assistant":
            seen["ended"] = m.get("stop_reason") == "end_turn"


def _watch(proc, session_id, projects, sha):
    seen = {"ids": set(), "asked": False, "result": None, "error": "", "ended": False}
    path, pos, rest, done_at = "", 0, b"", 0

    def pump():
        nonlocal path, pos, rest
        if not path:
            hit = glob.glob(os.path.join(glob.escape(projects), "*", session_id + ".jsonl"))
            if not hit:
                return
            path = hit[0]
        with open(path, "rb") as f:
            f.seek(pos)
            data = f.read()
        pos += len(data)
        *full, rest = (rest + data).split(b"\n")  # 最後一行可能還沒寫完, 留到下次
        parse_transcript([x.decode("utf-8", "replace") for x in full], seen)

    def record():
        r = seen["result"]
        save_state({"slug": r["slug"], "url": r.get("url") or "https://claude.ai/artifact/" + r["slug"],
                    "version": r["version"], "sha256": sha, "read": r.get("read") or "", "time": time.time()})

    try:
        while True:
            alive = proc.poll() is None
            try:
                pump()
            except OSError:
                pass
            if seen["result"] and not done_at:
                record()
                done_at = time.time()
                _job.update(msg="上傳成功，Claude Code 視窗等一下會自動關閉", ok=True)
            elif not done_at:
                if seen["error"]:
                    _job["msg"] = "沒有發佈：" + seen["error"]
                elif seen["asked"]:
                    _job["msg"] = "等你在 Claude Code 視窗按「允許」…"
                elif seen["ended"]:
                    _job["msg"] = "Claude 停下來了，還沒發佈。看一下那個視窗說什麼，看完把它關掉"
            if not alive:
                break
            if done_at and ((seen["ended"] and time.time() - done_at > 5) or time.time() - done_at > 60):
                subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True, creationflags=NO_WINDOW)
                break
            time.sleep(1)
        if not seen["result"]:
            _job.update(ok=False, msg="沒有上傳" + (f"：{seen['error']}" if seen["error"] else "：Claude Code 視窗已關閉，沒有完成發佈"))
        else:
            _job.update(ok=True, msg="✓ 上傳成功")
    except Exception as e:  # 記錄讀不到等意外: 不能讓按鈕一直卡在「上傳中」
        _job.update(ok=False, msg=f"追蹤上傳狀態時出錯：{e}")
    finally:
        _job["running"] = False


def upload(hello_dir):
    """檢查通過才開 Claude Code 視窗上傳; 回傳錯誤訊息 (空字串 = 已開始)"""
    with _lock:
        if _job["running"]:
            return "已經在上傳了，請看 Claude Code 視窗"
        c = check(hello_dir)
        if not c["ready"]:
            return "條件還沒準備好：" + "、".join(i["name"] for i in c["items"] if not i["ok"])
        if not c["changed"]:
            return "內容跟上次上傳的一樣，不用上傳"
        sid = str(uuid.uuid4())
        page = os.path.join(hello_dir, "site", "index.html")
        try:
            proc = subprocess.Popen(build_command(c["_exe"], page, load_state(), sid), cwd=hello_dir, env=_env(),
                                    creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0))
        except OSError as e:
            return f"開不了 Claude Code：{e}"
        _job.update(running=True, ok=None, msg="已開啟 Claude Code 視窗，正在查版本、讀檔…")
        projects = c["_projects"] or os.path.join(os.path.expanduser("~"), ".claude", "projects")
        threading.Thread(target=_watch, args=(proc, sid, projects, c["_sha"]), daemon=True).start()
        return ""


def online_read(hello_dir, timeout=90):
    """查線上網頁現在誰看得到 (只讀) => "owner" 只有自己 / "users" 指定的人 / "org" 組織 / "public" 所有人
    分享設定只能由使用者在 claude.ai 上改, 發佈工具改不了, 所以這裡只查不改。
    背景的 claude -p 拿不到 claude.ai 的發佈工具 (2026-12-15 實測), 所以開一個最小化的互動視窗, 查到就關"""
    state, exe = load_state(), shutil.which("claude")
    if not state.get("slug"):
        raise ValueError("還沒上傳過")
    if not exe:
        raise ValueError("找不到 claude 指令")
    try:
        projects = json.loads(_run([exe, "auth", "status"]) or "{}").get("projectsDirectory")
    except (OSError, ValueError, subprocess.TimeoutExpired):
        projects = ""
    projects = projects or os.path.join(os.path.expanduser("~"), ".claude", "projects")
    tool, sid = "mcp__claude-artifacts__get_artifact", str(uuid.uuid4())
    prompt = (f"只讀取，不要修改任何東西。工具看不到就先用 ToolSearch 載入 select:{tool} 。"
              f"呼叫 {tool}，slug = {state['slug']}，然後回答「好了」就結束。")
    si = subprocess.STARTUPINFO()
    si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    si.wShowWindow = 7  # SW_SHOWMINNOACTIVE: 最小化, 不搶焦點
    proc = subprocess.Popen([exe, "--model", MODEL, "--permission-mode", "default", "--session-id", sid,
                             "--allowedTools", "ToolSearch," + tool, "--", prompt],
                            cwd=hello_dir, env=_env(), startupinfo=si, creationflags=subprocess.CREATE_NEW_CONSOLE)
    why, t0 = "", time.time()
    try:
        while time.time() - t0 < timeout:
            time.sleep(1)
            alive = proc.poll() is None
            for path in glob.glob(os.path.join(glob.escape(projects), "*", sid + ".jsonl")):
                with open(path, encoding="utf-8", errors="replace") as f:
                    got, why = _find_read(f, state["slug"])
                if got:
                    state["read"] = got
                    save_state(state)
                    return got
            if why or not alive:
                break
    finally:
        if proc.poll() is None:
            subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True, creationflags=NO_WINDOW)
    raise ValueError(why[:200] or "查不到線上狀態，等一下再試，或直接打開網頁看分享設定")


def _find_read(lines, slug):
    """從對話記錄找 get_artifact 的結果 => (read, 失敗原因)"""
    ids, why = set(), ""
    for line in lines:
        try:
            m = json.loads(line).get("message")
        except (ValueError, AttributeError):
            continue
        for c in m.get("content") if isinstance(m, dict) and isinstance(m.get("content"), list) else []:
            if c.get("type") == "tool_use" and c.get("name") == "mcp__claude-artifacts__get_artifact":
                ids.add(c.get("id"))
            elif c.get("type") == "tool_result" and c.get("tool_use_id") in ids:
                body = c.get("content")
                for p in [x.get("text", "") for x in body if isinstance(x, dict)] if isinstance(body, list) else [str(body or "")]:
                    d = _tool_json(p)
                    if isinstance(d, dict) and d.get("slug") == slug and d.get("read"):
                        return d["read"], ""
                    if c.get("is_error"):
                        why = p
    return "", why


def forget():
    """忘記記住的網頁 (線上的網頁不會刪): 下次上傳會建立新的"""
    if os.path.isfile(STATE_FILE):
        os.remove(STATE_FILE)
