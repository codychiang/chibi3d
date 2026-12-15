"""
Chibi3D Direct — 不經過 2D 圖, 用程式直接捏出 Q 版 3D 公仔 (可以用中文描述, 也可以隨機產生)。

架構 (和 imgTo3d/web_app、chibi3d/web_app 相同):
  - 本程式: 本機小型服務 (只用 Python 標準函式庫, 系統 Python 直接執行), 提供網頁介面與 API,
    負責 venv 檢查/安裝、解析描述 / 隨機角色 (core/spec.py, 瞬間完成)、呼叫捏塑程式。
  - 介面: web/ (HTML + CSS + JS, 3D 預覽用 Three.js), 用 Edge 的 App 模式開成獨立視窗。
  - 捏塑程式 ../core/sculpt.py 在 venv 裡執行 (stdout 逐行回報進度), 只用 CPU, 幾秒到十幾秒。
"""
import json
import mimetypes
import os
import socket
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

HERE = os.path.dirname(os.path.abspath(__file__))
WEB = os.path.join(HERE, "web")
CORE_DIR = os.path.normpath(os.path.join(HERE, "..", "core"))
sys.path.insert(0, CORE_DIR)
import direct_common as dc  # noqa: E402
import spec as SP  # noqa: E402

NO_WINDOW = dc.NO_WINDOW
WORK_KEYS = ("id", "name", "dir", "desc", "spec", "created", "result")


class LLMProc:
    """本地語言模型 (core/llm_spec.py) 的常駐子程序: 第一次解析描述時啟動, 閒置 10 分鐘就關掉 (釋放顯示記憶體)"""
    IDLE = 600

    def __init__(self, studio):
        self.st = studio
        self.proc = None
        self.state = "off"  # off / loading / ready / error
        self.msg = ""
        self.lock = threading.Lock()
        self.results = {}
        self.ready_ev = threading.Event()
        self.last = time.time()
        threading.Thread(target=self._idle_loop, daemon=True).start()

    def info(self):
        venv = self.st.cfg.get("venv", "")
        return {"state": self.state, "msg": self.msg, "cached": bool(venv) and dc.llm_cached(venv),
                "model": dc.LLM_MODEL, "gb": dc.LLM_GB}

    def _start(self):
        venv = self.st.cfg.get("venv", "")
        env = dc.worker_env(venv)
        if dc.llm_cached(venv):
            env["HF_HUB_OFFLINE"] = "1"
        env["TRANSFORMERS_VERBOSITY"] = "error"
        self.ready_ev.clear()
        self.state, self.msg = "loading", "啟動語言模型…"
        self.st.log("> 啟動語言模型 " + dc.LLM_MODEL)
        self.proc = subprocess.Popen([dc.venv_python(venv), "-u", dc.LLM_WORKER], stdin=subprocess.PIPE,
                                     stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=env,
                                     creationflags=NO_WINDOW, text=True, encoding="utf-8", errors="replace", bufsize=1)
        threading.Thread(target=self._reader, args=(self.proc,), daemon=True).start()

    def _reader(self, proc):
        for line in proc.stdout:
            line = line.rstrip("\r\n")
            if line.startswith("DETAIL "):
                self.msg = line[7:]
                self.st.log("  · " + line[7:])
            elif line == "READY":
                self.state, self.msg = "ready", "語言模型就緒"
                self.ready_ev.set()
            elif line.startswith("RESULT "):
                try:
                    r = json.loads(line[7:])
                except ValueError:
                    continue
                ev = self.results.get(r.get("id"))
                if ev:
                    ev[1] = r
                    ev[0].set()
        if self.proc is proc:
            self.state = "error" if self.state != "off" else "off"
            self.msg = "語言模型結束" if self.state == "off" else "語言模型啟動失敗（看執行日誌），改用關鍵字解析"
            self.proc = None
            self.ready_ev.set()

    def ask(self, text, load_timeout=180, timeout=40):
        """回傳 {路徑: 值} 或 None (失敗 / 逾時 -> 呼叫端改用關鍵字字典)"""
        if not self.st.env.get("ok"):
            return None, "Python 環境還沒準備好"
        with self.lock:
            if self.proc is None or self.proc.poll() is not None:
                self._start()
        if not self.ready_ev.wait(load_timeout) or self.state != "ready":
            return None, self.msg or "語言模型沒有回應"
        rid = uuid.uuid4().hex[:8]
        slot = [threading.Event(), None]
        self.results[rid] = slot
        try:
            with self.lock:
                self.proc.stdin.write(json.dumps({"id": rid, "text": text}, ensure_ascii=False) + "\n")
                self.proc.stdin.flush()
        except Exception as e:
            self.results.pop(rid, None)
            return None, f"語言模型錯誤：{e}"
        ok = slot[0].wait(timeout)
        self.results.pop(rid, None)
        self.last = time.time()
        r = slot[1]
        if not ok or not r or r.get("error"):
            return None, (r or {}).get("error") or "語言模型逾時"
        self.st.log(f"  · 語言模型（{r.get('sec')} 秒）：{(r.get('raw') or '').strip()[:300]}")
        return r.get("llm") or {}, ""

    def stop(self):
        p = self.proc
        self.state = "off"
        if p and p.poll() is None:
            p.terminate()

    def _idle_loop(self):
        while True:
            time.sleep(30)
            if self.proc and self.state == "ready" and time.time() - self.last > self.IDLE:
                self.st.log("語言模型閒置太久，先關掉（下次解析時會再載入）")
                self.stop()


class Studio:
    """全部狀態 (介面每秒輪詢 /api/state 取得)"""

    def __init__(self):
        self.lock = threading.RLock()
        self.cfg = dc.load_cfg()
        self.log_lines = []
        self.env = {"ok": False, "label": "尚未檢查", "busy": False, "venv": self.cfg.get("venv", "")}
        self.job = None
        self.proc = None
        self.stopped = False
        self.current = None
        self.last_ping = time.time()
        self.works = []
        for w in dc.load_works():
            if isinstance(w, dict) and w.get("id"):
                r = w.get("result")
                if r and not os.path.isfile(r.get("stl") or ""):
                    w["result"] = None
                w.update(status="done" if w.get("result") else "idle", progress=0, msg="", detail="")
                self.works.append(w)

    # ---------- 共用
    def log(self, s):
        with self.lock:
            self.log_lines.extend(str(s).splitlines() or [""])
            del self.log_lines[:-3000]

    def save(self):
        with self.lock:
            dc.save_works([{k: w.get(k) for k in WORK_KEYS} for w in self.works])

    def settings(self):
        p = self.cfg.setdefault("params", {})
        return {"height": p.get("height", 80.0), "colors": p.get("colors", 8), "quality": p.get("quality", "standard"),
                "split": p.get("split", []), "use_llm": p.get("use_llm", True),
                "out": self.cfg.get("out", "") or dc.DEFAULT_OUT}

    def set_settings(self, s):
        with self.lock:
            p = self.cfg.setdefault("params", {})
            for k in ("height", "colors", "quality", "split", "use_llm"):
                if k in s:
                    p[k] = s[k]
            if "out" in s:
                self.cfg["out"] = s["out"]
            dc.save_cfg(self.cfg)

    def work(self, wid):
        return next((w for w in self.works if w["id"] == wid), None)

    # ---------- 環境 (共用 imgTo3d 的 venv; 缺套件時安裝)
    def _run_stream(self, cmd, env=None, on_line=None):
        self.log("> " + " ".join(f'"{c}"' if " " in c else c for c in cmd))
        self.proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env,
                                     creationflags=NO_WINDOW, text=True, encoding="utf-8", errors="replace", bufsize=1)
        for line in self.proc.stdout:
            line = line.rstrip("\r\n")
            if line and not (on_line and on_line(line)):
                self.log(line)
        code = self.proc.wait()
        self.proc = None
        return code

    def _check(self, venv):
        try:
            out = subprocess.run([dc.venv_python(venv), "-c", dc.CHECK_SCRIPT % list(dc.REQUIRED)],
                                 capture_output=True, text=True, timeout=300, creationflags=NO_WINDOW,
                                 env=dc.worker_env(venv), encoding="utf-8", errors="replace")
            for line in out.stdout.splitlines():
                if line.startswith("CHECK "):
                    return json.loads(line[6:])
            self.log(out.stdout + out.stderr)
        except Exception as e:
            self.log(f"檢查失敗: {e}")
        return None

    def ensure_env(self, install=False):
        venv = self.cfg.get("venv", "")
        with self.lock:
            if self.env["busy"] or (install and self.job):
                return
            self.env["busy"] = True
            if install:
                self.job = "install"
        try:
            self.env["venv"] = venv
            if not venv:
                self.env.update(ok=False, label="請選擇 venv 資料夾（可以和 imgTo3d 共用）")
                return
            if not dc.is_venv(venv):
                if not install:
                    self.env.update(ok=False, label="找不到 venv，按「建立 / 修復」")
                    return
                self.env["label"] = "建立 venv 中…"
                os.makedirs(venv, exist_ok=True)
                if self._run_stream([dc.base_python(), "-m", "venv", venv]) != 0 or not dc.is_venv(venv):
                    self.env.update(ok=False, label="venv 建立失敗")
                    return
                self._run_stream([dc.venv_python(venv), "-m", "pip", "install", "-q", "--upgrade", "pip"] + dc.PIP_NET)
            self.env["label"] = "檢查套件中…"
            info = self._check(venv)
            if info is None:
                self.env.update(ok=False, label="無法執行 venv 的 Python")
                return
            if info["missing"]:
                if not install:
                    self.env.update(ok=False, label="缺少套件：" + "、".join(info["missing"][:4]) + "，按「建立 / 修復」")
                    return
                self.env["label"] = "安裝套件中…"
                pkgs = [dc.REQUIRED[m] for m in info["missing"]]
                self._run_stream([dc.venv_python(venv), "-m", "pip", "install"] + pkgs + dc.PIP_NET)
                info = self._check(venv) or info
                if info["missing"]:
                    self.env.update(ok=False, label="仍缺少：" + "、".join(info["missing"]))
                    return
            self.env.update(ok=True, label="就緒（只用 CPU，不需要 AI 模型）")
            self.log("環境就緒")
        finally:
            self.env["busy"] = False
            if self.job == "install":
                self.job = None

    # ---------- 捏塑
    def new_work(self, spec):
        s = self.settings()
        stem = SP.slug(spec)
        d = os.path.join(s["out"], f"{time.strftime('%Y%m%d-%H%M%S')}_{stem}")
        w = {"id": uuid.uuid4().hex[:8], "name": stem, "dir": d, "desc": SP.describe(spec), "spec": spec,
             "created": time.time(), "result": None, "status": "queued", "progress": 0, "msg": "等待中", "detail": ""}
        with self.lock:
            self.works.append(w)
        self.save()
        return w

    def start(self, w, quality):
        with self.lock:
            if self.job or not self.env["ok"]:
                return False
            self.job = "run"
            self.stopped = False
        threading.Thread(target=self._guard, args=(w, quality), daemon=True).start()
        return True

    def _guard(self, w, quality):
        try:
            self.run(w, quality)
        except Exception as e:
            self.log(f"錯誤: {e}")
            w.update(status="error", msg=str(e))
        finally:
            self.current = None
            self.job = None
            self.save()

    def run(self, w, quality):
        s = self.settings()
        venv = self.cfg["venv"]
        q = dc.QUALITY.get(quality) or dc.QUALITY["standard"]
        self.current = w["id"]
        w.update(status="running", progress=1, msg="啟動中…", detail="", t0=time.time(), result=None)
        w["desc"] = SP.describe(w["spec"])
        self.log(f"\n===== 捏塑：{w['desc']}（{q[0]}）=====")
        os.makedirs(w["dir"], exist_ok=True)
        fd, spec_path = tempfile.mkstemp(suffix=".json", prefix="chibi_spec_")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(w["spec"], f, ensure_ascii=False)
        cmd = [dc.venv_python(venv), "-u", dc.WORKER, "--spec", spec_path, "--out", w["dir"], "--name", w["name"],
               "--height", str(s["height"]), "--colors", str(s["colors"]), "--res", str(q[1]), "--faces", str(q[2]),
               "--split", ",".join(s["split"])]

        def on_line(line):
            if line.startswith("PROGRESS "):
                _, i, tot, msg = line.split(" ", 3)
                w.update(progress=max(2, int(int(i) / int(tot) * 100) - 10), msg=msg, detail="")
                self.log(f"[{i}/{tot}] {msg}")
                return True
            if line.startswith("DETAIL "):
                w["detail"] = line[7:]
                if not line.startswith("DETAIL 計算形狀"):
                    self.log("  · " + line[7:])
                return True
            if line.startswith("RESULT "):
                w["result"] = json.loads(line[7:])
                return True
            return False
        try:
            code = self._run_stream(cmd, env=dc.worker_env(venv), on_line=on_line)
        finally:
            try:
                os.remove(spec_path)
            except OSError:
                pass
        if code == 0 and w.get("result"):
            w.update(status="done", progress=100, msg=f"完成（{w['result'].get('sec')} 秒）")
        elif self.stopped:
            w.update(status="idle", progress=0, msg="已停止")
        else:
            w.update(status="error", msg=f"失敗 (exit {code})，看執行日誌")

    def stop(self):
        self.stopped = True
        p = self.proc
        if p and p.poll() is None:
            p.terminate()
            self.log("已要求停止…")

    def remove(self, wid):
        with self.lock:
            self.works = [w for w in self.works if not (w["id"] == wid and w.get("status") != "running")]
        self.save()

    # ---------- 給介面的狀態
    def state(self, since=0):
        now = time.time()
        with self.lock:
            works = []
            for w in reversed(self.works):
                run = w.get("status") == "running"
                r = w.get("result") or {}
                works.append({
                    "id": w["id"], "name": w["name"], "dir": w["dir"], "desc": w.get("desc", ""), "spec": w.get("spec"),
                    "created": w.get("created"), "status": w.get("status", "idle"), "progress": w.get("progress", 0),
                    "msg": w.get("msg", ""), "detail": w.get("detail", "") if run else "",
                    "elapsed": int(now - w["t0"]) if run and w.get("t0") else 0,
                    "result": {k: r.get(k) for k in ("stl", "3mf", "3mf_raw", "size_mm", "faces", "watertight", "palette",
                                                     "share", "glb_full", "glb_ams", "preview", "sec", "pieces", "split",
                                                     "glb_exploded", "glb_exploded_ams")} if r else None,
                })
            return {"env": dict(self.env), "job": self.job, "current": self.current, "works": works,
                    "settings": self.settings(),
                    "quality": [{"key": k, "name": v[0]} for k, v in dc.QUALITY.items()],
                    "llm": LLM.info(),
                    "log": self.log_lines[since:], "log_total": len(self.log_lines)}


S = Studio()
LLM = LLMProc(S)


def static_info():
    """不會變的資料: 規格的選項、顏色"""
    return {"options": SP.OPTIONS, "colors": SP.COLORS, "splits": dc.SPLITS}


# ---------------------------------------------------------------- 對話框 (另開行程, 不卡住服務)
def choose_dir(initial=""):
    script = ("import json, tkinter as tk\nfrom tkinter import filedialog\n"
              "r = tk.Tk(); r.withdraw(); r.attributes('-topmost', True)\n"
              f"p = filedialog.askdirectory(initialdir={initial!r} or None, title='選擇資料夾')\n"
              "print(json.dumps(p or ''))\n")
    try:
        out = subprocess.run([dc.base_python(), "-c", script], capture_output=True, text=True, encoding="utf-8",
                             creationflags=NO_WINDOW, timeout=600)
        return json.loads(out.stdout.strip() or '""')
    except Exception:
        return ""


# ---------------------------------------------------------------- HTTP
def allowed_file(path):
    """/file 只給看作品資料夾裡的檔案"""
    path = os.path.normcase(os.path.abspath(path))
    roots = [w["dir"] for w in S.works]
    return any(path.startswith(os.path.normcase(os.path.abspath(r)) + os.sep) for r in roots if r)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _json(self, obj, code=200):
        b = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(b)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(b)

    def _file(self, path):
        try:
            with open(path, "rb") as f:
                b = f.read()
        except OSError:
            return self.send_error(404)
        ctype = mimetypes.guess_type(path)[0] or "application/octet-stream"
        if path.endswith(".js"):
            ctype = "text/javascript; charset=utf-8"
        elif path.endswith(".glb"):
            ctype = "model/gltf-binary"
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(b)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(b)

    def _body(self):
        n = int(self.headers.get("Content-Length") or 0)
        return json.loads(self.rfile.read(n) or b"{}") if n else {}

    def do_GET(self):
        u = urlparse(self.path)
        q = parse_qs(u.query)
        S.last_ping = time.time()
        if u.path == "/api/state":
            return self._json(S.state(int(q.get("since", ["0"])[0])))
        if u.path == "/api/static":
            return self._json(static_info())
        if u.path == "/file":
            p = q.get("path", [""])[0]
            return self._file(p) if p and allowed_file(p) else self.send_error(403)
        rel = "index.html" if u.path in ("/", "") else u.path.lstrip("/")
        full = os.path.normpath(os.path.join(WEB, rel))
        if not full.startswith(WEB) or not os.path.isfile(full):
            return self.send_error(404)
        return self._file(full)

    def do_POST(self):
        u = urlparse(self.path)
        S.last_ping = time.time()
        b = self._body()
        p = u.path
        if p == "/api/settings":
            S.set_settings(b)
            return self._json({"ok": True})
        if p == "/api/parse":  # 中文描述 -> 規格 (沒提到的隨機補)
            seed = b.get("seed") if isinstance(b.get("seed"), int) else None
            spec, found = SP.parse(b.get("text", ""), seed)
            return self._json({"spec": spec, "found": found, "desc": SP.describe(spec)})
        if p == "/api/understand":  # 自然語言描述 -> 規格 (本地語言模型 + 關鍵字字典)
            text = (b.get("text") or "").strip()
            seed = b.get("seed") if isinstance(b.get("seed"), int) else None
            llm, why = (None, "已關閉語言模型") if not S.settings()["use_llm"] else LLM.ask(text)
            spec = SP.merge_llm(text, llm or {}, seed)
            det = SP.parse_detail(text)
            return self._json({"spec": spec, "found": det["found"], "desc": SP.describe(spec), "llm": llm is not None,
                               "llm_note": why})
        if p == "/api/random":
            spec = SP.random_spec()
            return self._json({"spec": spec, "desc": SP.describe(spec)})
        if p == "/api/normalize":  # 介面改過的規格: 檢查、補齊
            spec = SP.normalize(b.get("spec") or {})
            return self._json({"spec": spec, "desc": SP.describe(spec)})
        if p == "/api/sculpt":  # 新作品, 或更新既有作品 (id)
            if S.job or not S.env["ok"]:
                return self._json({"ok": False, "error": "環境還沒準備好" if not S.env["ok"] else "正在忙"})
            spec = SP.normalize(b.get("spec") or SP.random_spec())
            w = S.work(b.get("id")) if b.get("id") else None
            if w:
                w["spec"] = spec
            else:
                w = S.new_work(spec)
            ok = S.start(w, b.get("quality") or S.settings()["quality"])
            return self._json({"ok": ok, "id": w["id"]})
        if p == "/api/stop":
            S.stop()
            return self._json({"ok": True})
        if p == "/api/remove":
            S.remove(b.get("id"))
            return self._json({"ok": True})
        if p == "/api/choose_out":
            d = choose_dir(S.settings()["out"])
            if d:
                S.set_settings({"out": os.path.normpath(d)})
            return self._json({"out": S.settings()["out"]})
        if p == "/api/choose_venv":
            d = choose_dir(r"D:\pyvenv" if os.path.isdir(r"D:\pyvenv") else "")
            if d:
                S.cfg["venv"] = os.path.normpath(d)
                dc.save_cfg(S.cfg)
                threading.Thread(target=S.ensure_env, args=(False,), daemon=True).start()
            return self._json({"venv": S.cfg.get("venv", "")})
        if p == "/api/install":
            threading.Thread(target=S.ensure_env, args=(True,), daemon=True).start()
            return self._json({"ok": True})
        if p == "/api/open":
            path = b.get("path", "")
            if path and os.path.exists(path):
                sys.path.insert(0, os.path.normpath(os.path.join(HERE, "..", "..", "imgto3d", "core")))
                import app_common as _ac
                _ac.open_folder_focused(path)
            return self._json({"ok": True})
        if p == "/api/quit":
            LLM.stop()
            threading.Thread(target=lambda: (time.sleep(0.3), os._exit(0)), daemon=True).start()
            return self._json({"ok": True})
        return self.send_error(404)


# ---------------------------------------------------------------- 啟動
def find_edge():
    for p in (os.path.expandvars(r"%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe"),
              os.path.expandvars(r"%ProgramFiles%\Microsoft\Edge\Application\msedge.exe")):
        if os.path.isfile(p):
            return p
    return None


def parent_alive(pid):
    """Windows: 父行程還在嗎 (不能用 os.kill(pid, 0), 在 Windows 上那會直接把它結束掉)"""
    import ctypes
    k32 = ctypes.windll.kernel32
    h = k32.OpenProcess(0x00100000, False, pid)  # SYNCHRONIZE
    if not h:
        return False
    try:
        return k32.WaitForSingleObject(h, 0) == 0x102  # WAIT_TIMEOUT = 還在跑
    finally:
        k32.CloseHandle(h)


def main():
    # --parent-pid N: 被 Chibi3D Studio 當成分頁嵌入時, 它結束了這裡也跟著結束
    parent = int(sys.argv[sys.argv.index("--parent-pid") + 1]) if "--parent-pid" in sys.argv else None
    threading.Thread(target=S.ensure_env, args=(False,), daemon=True).start()
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    srv = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{port}/"
    no_window = "--no-window" in sys.argv  # 測試用: 只開服務
    if "--print-url" in sys.argv:
        print(url, flush=True)
    proc = None
    if not no_window:
        edge = find_edge()
        if edge:
            prof = os.path.join(dc.LOCAL_DIR, "edge-profile")
            g = dc.restored_geometry(0.8)
            size = [f"--window-position={g[0]},{g[1]}", f"--window-size={g[2]},{g[3]}"] if g else []
            proc = subprocess.Popen([edge, f"--app={url}", f"--user-data-dir={prof}", "--inprivate", *size,
                                     "--start-maximized", "--no-first-run", "--no-default-browser-check",
                                     "--disable-background-timer-throttling", "--disable-renderer-backgrounding",
                                     "--disable-backgrounding-occluded-windows",
                                     "--disable-sync", "--disable-features=Translate,msImplicitSignin"])
        else:
            import webbrowser
            webbrowser.open(url)
    # 視窗關掉就結束: Edge 行程結束, 或網頁超過 20 秒沒有回報 (每秒輪詢一次)
    time.sleep(8)
    while True:
        time.sleep(2)
        if parent and not parent_alive(parent):
            break
        if proc is not None and proc.poll() is not None and time.time() - S.last_ping > 6:
            break
        if time.time() - S.last_ping > 20 and not no_window:
            break
    S.stop()
    LLM.stop()
    os._exit(0)


if __name__ == "__main__":
    main()
