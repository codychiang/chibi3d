"""
Img2Print Studio — 平面圖轉 3D 列印 (現代介面版)

架構:
  - 本程式: 本機小型服務 (只用 Python 標準函式庫, 系統 Python 直接執行), 提供網頁介面與 API,
    負責 venv 建立/套件安裝、任務排程、呼叫 img2print.py 轉換。
  - 介面: web/ (HTML + CSS + JS, 3D 預覽用 Three.js), 用 Edge 的 App 模式開成獨立視窗。
  - 轉換核心: ../core/img2print.py (在 venv 裡執行), 與 tk_app/ 視窗版共用。
環境偵測、安裝、預估時間等函式在 ../core/app_common.py (兩個介面共用)。
"""
import base64
import json
import mimetypes
import os
import socket
import subprocess
import sys
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

HERE = os.path.dirname(os.path.abspath(__file__))
WEB = os.path.join(HERE, "web")

CORE_DIR = os.path.normpath(os.path.join(HERE, "..", "core"))

# 共用的環境 / 設定 / 預估函式 (core/app_common.py)
sys.path.insert(0, CORE_DIR)
import app_common as core  # noqa: E402
import datadir  # noqa: E402
import progress_state  # noqa: E402  圖片旁邊的轉換進度狀態檔

NO_WINDOW = core.NO_WINDOW
UPLOAD_DIR = datadir.path("uploads", os.path.join(os.environ.get("LOCALAPPDATA", HERE), "img2print", "uploads"))
PREVIEW_DIR = progress_state.preview_dir()
IMG_EXTS = (".jpg", ".jpeg", ".png", ".bmp", ".webp", ".tif", ".tiff")


class Studio:
    """全部狀態 (介面每秒輪詢 /api/state 取得)"""

    def __init__(self):
        self.lock = threading.RLock()
        self.cfg = core.load_cfg()
        self.log_lines = []
        self.env = {"ok": False, "label": "尚未檢查", "busy": False, "venv": self.cfg.get("venv", ""),
                    "gpu": None, "python": sys.version.split()[0], "torch": None, "cuda": False}
        self.job = None  # "convert" / "install" / "recolor" / "check"
        self.proc = None
        self.stopped = False
        self.tasks = []  # dict: id, path, name, status, progress, msg, result
        self.current = None
        self.last_ping = time.time()
        self.hidden = False  # 主視窗縮小 (網頁回報看不見) -> 右下角顯示小進度條
        self.mini_dismissed = False  # 使用者按了小進度條的 ×: 直到下次縮小前不再顯示
        self.mini_proc = None
        self.last_end = None  # 最近一張轉完的結果 (小進度條顯示「完成 / 失敗」幾秒)
        for p in self.cfg.get("images") or []:
            if isinstance(p, str) and os.path.isfile(p):
                self._add_task(p, save=False)

    # ---------- 共用
    def log(self, s):
        with self.lock:
            for line in str(s).splitlines() or [""]:
                self.log_lines.append(line)
            del self.log_lines[:-3000]

    def save(self):
        with self.lock:
            self.cfg["images"] = [t["path"] for t in self.tasks]
            core.save_cfg(self.cfg)

    def settings(self):
        p = self.cfg.setdefault("params", {})
        s = {
            "preset": p.get("preset", "fine"), "height": p.get("height", 80.0),
            "colors": p.get("colors", 6), "mode": p.get("mode", "hy"), "hy_quality": p.get("hy_quality", "fast"),
            "hy_paint": p.get("hy_paint", True), "res": p.get("res", 0), "relief": p.get("relief", 0.35),
            "cpu": p.get("cpu", False), "out": self.cfg.get("out", ""), "bed": p.get("bed", 256),
        }
        if s["preset"] in core.PRESET_VALUES:  # 參數組以目前程式的定義為準 (舊設定檔可能存了舊的細緻度)
            s["mode"], s["hy_quality"], s["hy_paint"], s["res"] = core.PRESET_VALUES[s["preset"]]
        return s

    def set_settings(self, s):
        with self.lock:
            p = self.cfg.setdefault("params", {})
            for k in ("preset", "height", "colors", "mode", "hy_quality", "hy_paint", "res", "relief", "cpu", "bed"):
                if k in s:
                    p[k] = s[k]
            p["mode_v2"] = True
            if p.get("preset") in core.PRESET_VALUES:
                p["mode"], p["hy_quality"], p["hy_paint"], p["res"] = core.PRESET_VALUES[p["preset"]]
            if "out" in s:
                self.cfg["out"] = s["out"]
            core.save_cfg(self.cfg)

    def estimate(self, path):
        if core.is_model_file(path):
            return core.EST_SEC["import"]
        s = self.settings()
        if s["mode"] == "hy":
            return (core.EST_SEC["hy_base"] + core.EST_SEC["hy_shape_" + s["hy_quality"]]
                    + core.EST_SEC["hy_paint" if s["hy_paint"] else "hy_project"])
        return core.EST_SEC.get(s["mode"], 120)

    # ---------- 任務
    def _add_task(self, path, save=True):
        path = os.path.normpath(path)
        with self.lock:
            if any(t["path"] == path for t in self.tasks):
                return None
            r = core.sidecar_result(path)
            t = {"id": uuid.uuid4().hex[:8], "path": path, "name": os.path.splitext(os.path.basename(path))[0],
                 "is_model": core.is_model_file(path), "status": "done" if core.result_usable(r) else "idle",
                 "progress": 100 if core.result_usable(r) else 0, "msg": "", "result": r if core.result_usable(r) else None}
            self.tasks.append(t)
        if save:
            self.save()
        return t

    def task(self, tid):
        return next((t for t in self.tasks if t["id"] == tid), None)

    def remove(self, tid):
        with self.lock:
            self.tasks = [t for t in self.tasks if not (t["id"] == tid and t["status"] not in ("running",))]
        self.save()

    def clear(self):
        with self.lock:
            self.tasks = [t for t in self.tasks if t["status"] == "running"]
        self.save()

    # ---------- 環境 (建立 venv / 檢查 / 安裝)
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
            out = subprocess.run([core.venv_python(venv), "-c", core.CHECK_SCRIPT % list(core.REQUIRED)],
                                 capture_output=True, text=True, timeout=300, creationflags=NO_WINDOW,
                                 env=core.worker_env(venv), encoding="utf-8", errors="replace")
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
            if self.env["busy"]:
                return
            self.env["busy"] = True
        try:
            self.env["venv"] = venv
            if not venv:
                self.env.update(ok=False, label="請選擇 venv 資料夾")
                return
            if not core.is_venv(venv):
                if not install:
                    self.env.update(ok=False, label="找不到 venv，按「建立 / 修復」")
                    return
                self.env["label"] = "建立 venv 中…"
                os.makedirs(venv, exist_ok=True)
                self.job = "install"
                if self._run_stream([core.base_python(), "-m", "venv", venv]) != 0 or not core.is_venv(venv):
                    self.env.update(ok=False, label="venv 建立失敗")
                    return
                self._run_stream([core.venv_python(venv), "-m", "pip", "install", "-q", "--upgrade", "pip"]
                                 + core.PIP_NET)
            self.env["label"] = "檢查套件中…"
            info = self._check(venv)
            if info is None:
                self.env.update(ok=False, label="無法執行 venv 的 Python")
                return
            if info["missing"]:
                if not install:
                    self.env.update(ok=False, label="缺少套件：" + "、".join(info["missing"][:4]) + "…")
                    return
                self.job = "install"
                self._install(venv, info)
                info = self._check(venv) or info
                if info["missing"]:
                    self.env.update(ok=False, label="仍缺少：" + "、".join(info["missing"]))
                    return
            if install:  # 套件都好了, 順便把 AI 模型先下載好 (第一次轉換才不用等)
                self.job = "install"
                self.env["label"] = "下載 AI 模型中 (第一次約 32 GB)…"
                self._run_stream([core.venv_python(venv), core.MODELS_SCRIPT], env=core.worker_env(venv))
            self.env.update(ok=True, torch=info.get("torch"), cuda=info.get("cuda"),
                            label=f"就緒 · torch {info.get('torch')} · {'CUDA GPU' if info.get('cuda') else 'CPU'}")
            self.log("環境就緒")
        finally:
            self.env["busy"] = False
            if self.job == "install":
                self.job = None

    def _install(self, venv, info):
        py = core.venv_python(venv)
        gpu = self.env.get("gpu")
        if "torch" in info["missing"]:
            idx = "https://download.pytorch.org/whl/cu126" if gpu else "https://download.pytorch.org/whl/cpu"
            self.env["label"] = "安裝 PyTorch 中 (約 2.6 GB)…"
            self._run_stream([py, "-m", "pip", "install", "torch", "torchvision", "--index-url", idx] + core.PIP_NET)
        pkgs = [p for m, p in core.REQUIRED.items() if p and m in info["missing"]]
        if pkgs:
            self.env["label"] = "安裝其他套件中…"
            self._run_stream([py, "-m", "pip", "install"] + pkgs + core.PIP_NET)

    # ---------- 轉換
    def convert(self, ids, restart=False):
        with self.lock:
            if self.job:
                return False
            todo = [t for t in self.tasks if (not ids or t["id"] in ids)]
            for t in todo:
                t.update(status="queued", progress=0, msg="等待中")
            self.job = "convert"
            self.stopped = False
        threading.Thread(target=self._convert_all, args=(todo, restart), daemon=True).start()
        return True

    def _convert_all(self, todo, restart=False):
        try:
            venv = self.cfg["venv"]
            s = self.settings()
            for t in todo:
                if self.stopped:
                    t.update(status="idle", msg="已停止")
                    continue
                self.current = t["id"]
                t.update(status="running", progress=1, msg="啟動中…", detail="啟動轉換程式、載入套件…",
                         t0=time.time(), step_t0=time.time(), upd_t=time.time(), act=None, act_t=0)
                self.log(f"\n===== {os.path.basename(t['path'])} =====")
                out = s["out"] or os.path.dirname(t["path"])
                cmd = [core.venv_python(venv), "-u", core.WORKER, t["path"], "--out", out,
                       "--height", str(s["height"]), "--relief", str(s["relief"]), "--res", str(s["res"]),
                       "--thumb", "300", "--mode", s["mode"], "--colors", str(s["colors"]),
                       "--hy-quality", s["hy_quality"]]
                if not s["hy_paint"]:
                    cmd.append("--no-paint")
                if s["cpu"]:
                    cmd.append("--cpu")
                if restart:  # 重新開始: 不重用上次留下的去背 / 形狀 / 貼圖
                    cmd.append("--restart")

                def on_line(line, t=t):
                    if line.startswith("PROGRESS "):
                        _, i, tot, msg = line.split(" ", 3)
                        t.update(progress=max(2, int(int(i) / int(tot) * 100) - 8), msg=msg, detail="",
                                 step_t0=time.time(), upd_t=time.time())
                        self.log(f"[{i}/{tot}] {msg}")
                        return True
                    if line.startswith("ACTIVITY "):  # 轉換程式的心跳: CPU / GPU 使用率
                        try:
                            t.update(act=json.loads(line[9:]), act_t=time.time())
                        except ValueError:
                            pass
                        return True
                    if line.startswith("DETAIL "):
                        t["upd_t"] = time.time()
                        t["detail"] = line[7:]
                        self.log("  · " + line[7:])
                        return True
                    if line.startswith("RESULT "):
                        t["result"] = json.loads(line[7:])
                        return True
                    return False

                code = self._run_stream(cmd, env=core.worker_env(venv), on_line=on_line)
                if code == 0 and t.get("result"):
                    t.update(status="done", progress=100, msg="完成")
                elif self.stopped:
                    t.update(status="idle", progress=0, msg="已停止")
                else:
                    t.update(status="error", msg=f"失敗 (exit {code})，看執行日誌")
                self.last_end = {"name": t["name"], "status": t["status"], "t": time.time()}
        finally:
            self.current = None
            self.job = None

    def recolor(self, tid, palette, edits=None):
        t = self.task(tid)
        if not t or self.job or not t.get("result"):
            return False
        self.job = "recolor"

        def run():
            try:
                t["msg"] = "更新印材顏色…"
                venv = self.cfg["venv"]
                cmd = [core.venv_python(venv), "-u", core.WORKER, t["path"], "--recolor", "--palette",
                       ",".join(palette), "--thumb", "300"]
                if edits and (edits.get("ops") or edits.get("add")):  # 手動塗色 / 取代顏色
                    os.makedirs(PREVIEW_DIR, exist_ok=True)
                    ef = os.path.join(PREVIEW_DIR, f"_edits_{t['id']}.json")
                    with open(ef, "w", encoding="utf-8") as f:
                        json.dump(edits, f)
                    cmd += ["--edits", ef]
                    t["msg"] = "套用手動塗色…"

                def on_line(line):
                    if line.startswith("RESULT "):
                        t["result"] = dict(json.loads(line[7:]), rev=time.time())  # rev: 網頁據此重新載入預覽
                        return True
                    return line.startswith(("PROGRESS ", "DETAIL ", "ACTIVITY "))

                code = self._run_stream(cmd, env=core.worker_env(venv), on_line=on_line)
                t["msg"] = "已更新印材顏色" if code == 0 else "更新失敗"
            finally:
                self.job = None

        threading.Thread(target=run, daemon=True).start()
        return True

    # ---------- 縮小時的右下角小進度條 (mini.py)
    def set_visible(self, visible):
        self.hidden = not visible
        if visible:
            self.mini_dismissed = False
            return
        if EMBEDDED:  # 嵌在 Chibi3D Studio 的分頁裡: 縮小時的小進度條由 Chibi3D 自己顯示
            return
        with self.lock:  # 好幾個分頁會同時通知「視窗縮小了」: 不鎖的話會各開一個進度框
            if self.mini_proc is None or self.mini_proc.poll() is not None:
                exe = sys.executable
                w = os.path.join(os.path.dirname(exe), "pythonw.exe")  # 不要跳出主控台視窗
                if os.path.isfile(w):
                    exe = w
                self.mini_proc = subprocess.Popen([exe, os.path.join(HERE, "mini.py"), self.base_url],
                                                  creationflags=NO_WINDOW)

    def mini_state(self):
        now = time.time()
        info = None
        with self.lock:
            t = self.task(self.current) if self.current else None
            if self.job == "convert" and t:
                act, act_t = t.get("act"), t.get("act_t")
                upd_age = now - t.get("upd_t", now)
                warn, text = False, ""
                if not act_t or not act:
                    text = "啟動中：載入 PyTorch 等套件…"
                    warn = now - t.get("t0", now) > 90
                    if warn:
                        text = "⚠ 啟動很久還沒回報，可能卡住了"
                elif now - act_t > 20:
                    warn, text = True, f"⚠ 轉換程式 {now - act_t:.0f} 秒沒有回應，可能卡住了"
                else:
                    busy = act.get("cores", 0) >= 0.05 or act.get("gpu", 0) >= 5
                    if not busy and upd_age > 90:
                        warn, text = True, f"⚠ {upd_age:.0f} 秒沒有新進度，CPU/GPU 都閒置，可能卡住了"
                    else:
                        text = ("● 運作中" if busy else "○ 等待中") + f" · CPU {act.get('cpu', 0):.0f}%"
                        if "gpu" in act:
                            text += f" · GPU {act['gpu']:.0f}% · 顯存 {act['vram'] / 1024:.1f}/{act['vram_total'] / 1024:.1f} GB"
                info = {"state": "running", "title": t["name"], "pct": t["progress"], "step": t["msg"],
                        "detail": t.get("detail", ""), "act": text, "warn": warn,
                        "elapsed": int(now - t.get("t0", now))}
            elif self.job == "install":
                info = {"state": "install", "title": "準備環境", "pct": None, "step": "安裝套件 / 下載模型",
                        "detail": self.env.get("label", ""), "act": "", "warn": False}
            elif self.last_end and now - self.last_end["t"] < 20:
                e = self.last_end
                word = {"done": "✓ 轉換完成", "error": "✗ 轉換失敗，看執行日誌"}.get(e["status"], "已停止")
                info = {"state": e["status"], "title": e["name"], "pct": 100 if e["status"] == "done" else None,
                        "step": word, "detail": "點一下回到主視窗查看結果", "act": "", "warn": False}
        show = bool(info) and self.hidden and not self.mini_dismissed
        return dict(info or {}, show=show)

    def stop(self):
        self.stopped = True
        p = self.proc
        if p and p.poll() is None:
            p.terminate()
            self.log("已要求停止…")

    # ---------- 給介面的狀態
    def state(self, since=0):
        now = time.time()
        with self.lock:
            tasks = []
            for t in self.tasks:
                r = t.get("result") or {}
                tasks.append({
                    "id": t["id"], "name": t["name"], "path": t["path"], "is_model": t["is_model"],
                    "status": t["status"], "progress": t["progress"], "msg": t["msg"],
                    "detail": t.get("detail", "") if t["status"] == "running" else "",
                    "elapsed": int(now - t["t0"]) if t["status"] == "running" and t.get("t0") else 0,
                    "step_elapsed": int(now - t["step_t0"]) if t["status"] == "running" and t.get("step_t0") else 0,
                    # 運作中還是卡住: 最近一次心跳的 CPU/GPU、心跳多久前、進度多久沒更新
                    "act": t.get("act") if t["status"] == "running" else None,
                    "act_age": int(now - t["act_t"]) if t["status"] == "running" and t.get("act_t") else None,
                    "upd_age": int(now - t.get("upd_t", now)) if t["status"] == "running" else 0,
                    "est": self.estimate(t["path"]),
                    "ckpt": progress_state.summary(t["path"], running=t["status"] == "running"),
                    "result": {k: r.get(k) for k in ("stl", "3mf", "3mf_raw", "size_mm", "faces", "watertight",
                                                     "palette", "share", "mode", "nobg", "glb_full", "glb_ams", "rev")}
                    if r else None,
                })
            return {
                "env": dict(self.env), "job": self.job, "current": self.current, "tasks": tasks,
                "settings": self.settings(),
                "presets": [{"key": k, "name": n, "desc": d,
                             "sec": core.preset_seconds(k) if k in core.PRESET_VALUES else None}
                            for k, (n, d) in core.PRESETS.items()],
                "log": self.log_lines[since:], "log_total": len(self.log_lines),
            }


S = Studio()


# ---------------------------------------------------------------- 對話框 (另開行程, 不卡住服務)
def native_dialog(kind, initial=""):
    """kind: open_files / dir。用系統 Python 的 tkinter 跑在獨立行程, 回傳選到的路徑清單"""
    exts = " ".join("*" + e for e in IMG_EXTS + core.MODEL_EXTS)
    script = (
        "import sys, json, tkinter as tk\nfrom tkinter import filedialog\n"
        "r = tk.Tk(); r.withdraw(); r.attributes('-topmost', True)\n"
        f"kind, init = {kind!r}, {initial!r}\n"
        "if kind == 'dir':\n"
        "    p = filedialog.askdirectory(initialdir=init or None, title='選擇資料夾')\n"
        "    out = [p] if p else []\n"
        "else:\n"
        f"    out = list(filedialog.askopenfilenames(initialdir=init or None, title='選擇圖片或 3D 模型',"
        f" filetypes=[('圖片或 3D 模型', {exts!r}), ('所有檔案', '*.*')]))\n"
        "print(json.dumps(out))\n")
    exe = core.base_python()
    try:
        out = subprocess.run([exe, "-c", script], capture_output=True, text=True, encoding="utf-8",
                             creationflags=NO_WINDOW, timeout=600)
        return json.loads(out.stdout.strip() or "[]")
    except Exception:
        return []


# ---------------------------------------------------------------- HTTP
def allowed_file(path):
    """/file 只給看: 任務裡的檔案、預覽資料夾、上傳資料夾 (不讓網頁讀任意檔案)"""
    path = os.path.normcase(os.path.abspath(path))
    roots = [PREVIEW_DIR, UPLOAD_DIR]
    for t in S.tasks:
        roots.append(os.path.dirname(t["path"]))
        r = t.get("result") or {}
        for k in ("stl", "3mf"):
            if r.get(k):
                roots.append(os.path.dirname(r[k]))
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
            self.send_error(404)
            return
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
        if u.path == "/api/mini":
            return self._json(S.mini_state())
        if u.path == "/api/state":
            return self._json(S.state(int(q.get("since", ["0"])[0])))
        if u.path == "/file":
            p = q.get("path", [""])[0]
            if p and allowed_file(p):
                return self._file(p)
            return self.send_error(403)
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
        if p == "/api/visible":  # 網頁回報主視窗看得見 / 縮小了
            S.set_visible(bool(b.get("visible", True)))
            return self._json({"ok": True})
        if p == "/api/mini_dismiss":
            S.mini_dismissed = True
            return self._json({"ok": True})
        if p == "/api/settings":
            S.set_settings(b)
            return self._json({"ok": True})
        if p == "/api/add":
            files = native_dialog("open_files", S.cfg.get("last_img_dir", ""))
            added = [t["id"] for f in files if (t := S._add_task(f))]
            if files:
                S.cfg["last_img_dir"] = os.path.dirname(files[0])
                S.save()
            return self._json({"added": added})
        if p == "/api/add_path":  # Chibi3D 的「AI 生圖」分頁送過來的概念圖 (本機路徑)
            path = os.path.normpath(str(b.get("path") or ""))
            ext = os.path.splitext(path)[1].lower()
            if not os.path.isfile(path) or ext not in (".png", ".jpg", ".jpeg", ".webp", ".bmp") + core.MODEL_EXTS:
                return self._json({"added": [], "error": "找不到這個圖片檔"})
            t = S._add_task(path)
            tid = t["id"] if t else next((x["id"] for x in S.tasks if x["path"] == path), None)
            return self._json({"added": [tid] if tid else []})
        if p == "/api/upload":  # 拖放進來的檔案 (瀏覽器拿不到原路徑, 存到上傳資料夾)
            os.makedirs(UPLOAD_DIR, exist_ok=True)
            name = os.path.basename(b.get("name", "image.png"))
            dst = os.path.join(UPLOAD_DIR, name)
            with open(dst, "wb") as f:
                f.write(base64.b64decode(b.get("data", "")))
            t = S._add_task(dst)
            return self._json({"added": [t["id"]] if t else []})
        if p == "/api/remove":
            S.remove(b.get("id"))
            return self._json({"ok": True})
        if p == "/api/clear":
            S.clear()
            return self._json({"ok": True})
        if p == "/api/convert":
            if not S.env["ok"]:
                return self._json({"ok": False, "error": "環境還沒準備好"})
            return self._json({"ok": S.convert(b.get("ids") or [], restart=bool(b.get("restart")))})
        if p == "/api/stop":
            S.stop()
            return self._json({"ok": True})
        if p == "/api/recolor":
            return self._json({"ok": S.recolor(b.get("id"), b.get("palette") or [], b.get("edits"))})
        if p == "/api/choose_out":
            d = native_dialog("dir", S.cfg.get("out", ""))
            if d:
                S.set_settings({"out": os.path.normpath(d[0])})
            return self._json({"out": S.cfg.get("out", "")})
        if p == "/api/choose_venv":
            d = native_dialog("dir", r"D:\pyvenv" if os.path.isdir(r"D:\pyvenv") else "")
            if d:
                S.cfg["venv"] = os.path.normpath(d[0])
                core.save_cfg(S.cfg)
                threading.Thread(target=S.ensure_env, args=(True,), daemon=True).start()
            return self._json({"venv": S.cfg.get("venv", "")})
        if p == "/api/install":
            threading.Thread(target=S.ensure_env, args=(True,), daemon=True).start()
            return self._json({"ok": True})
        if p == "/api/open":
            path = b.get("path", "")
            if path and os.path.exists(path):
                core.open_folder_focused(path)
            return self._json({"ok": True})
        if p == "/api/quit":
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


# --parent-pid N: 被 Chibi3D Studio 當成「圖片 → 3D」分頁嵌入, 它結束了這裡也跟著結束
PARENT = int(sys.argv[sys.argv.index("--parent-pid") + 1]) if "--parent-pid" in sys.argv else None
EMBEDDED = PARENT is not None


def main():
    S.env["gpu"] = core.detect_nvidia()
    threading.Thread(target=S.ensure_env, args=(False,), daemon=True).start()
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    srv = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{port}/"
    S.base_url = url.rstrip("/")
    no_window = "--no-window" in sys.argv  # 測試用: 只開服務
    if "--print-url" in sys.argv:
        print(url, flush=True)
    edge = find_edge()
    proc = None
    if not no_window:
        if edge:
            # 獨立的設定檔 + InPrivate: 不會自動登入 Microsoft 帳號、不跳同步 / 歡迎提示,
            # 也不會碰到使用者平常的 Edge 資料
            prof = os.path.join(os.environ.get("LOCALAPPDATA", HERE), "img2print", "edge-profile")
            # 啟動時放到最大; 還原 (縮小) 時是螢幕工作區的 4/5、置中
            g = core.restored_geometry(0.8)
            size = [f"--window-position={g[0]},{g[1]}", f"--window-size={g[2]},{g[3]}"] if g else []
            proc = subprocess.Popen([edge, f"--app={url}", f"--user-data-dir={prof}", "--inprivate", *size,
                                     "--start-maximized", "--no-first-run", "--no-default-browser-check",
                                     # 縮小 / 被蓋住時也照常每秒更新 (不然背景網頁的計時器會被節流, 後端以為視窗關了)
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
        if PARENT and not parent_alive(PARENT):
            break
        if proc is not None and proc.poll() is not None and time.time() - S.last_ping > 6:
            break
        if time.time() - S.last_ping > 20 and not no_window:
            break
    S.stop()
    os._exit(0)


if __name__ == "__main__":
    main()
