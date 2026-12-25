"""
Chibi3D Direct — 不經過 2D 圖, 用程式直接捏出 Q 版 3D 公仔 (可以用中文描述, 也可以隨機產生)。

架構 (和 imgTo3d/web_app、chibi3d/web_app 相同):
  - 本程式: 本機小型服務 (只用 Python 標準函式庫, 系統 Python 直接執行), 提供網頁介面與 API,
    負責 venv 檢查/安裝、解析描述 / 隨機角色 (core/spec.py, 瞬間完成)、呼叫捏塑程式。
  - 介面: web/ (HTML + CSS + JS, 3D 預覽用 Three.js), 用 Edge 的 App 模式開成獨立視窗。
  - 捏塑程式 ../core/sculpt.py 在 venv 裡執行 (stdout 逐行回報進度), 只用 CPU, 幾秒到十幾秒。
"""
import base64
import glob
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
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

HERE = os.path.dirname(os.path.abspath(__file__))
WEB = os.path.join(HERE, "web")
CORE_DIR = os.path.normpath(os.path.join(HERE, "..", "core"))
sys.path.insert(0, CORE_DIR)
import direct_common as dc  # noqa: E402
import spec as SP  # noqa: E402
CHIBI_CORE = os.path.normpath(os.path.join(HERE, "..", "..", "core"))  # Chibi3D Studio 主程式的 core (Blender、健檢共用)
sys.path.insert(0, CHIBI_CORE)
import chibi_common as cc  # noqa: E402  只用 detect_blender (和主程式共用 blender.exe 設定)

NO_WINDOW = dc.NO_WINDOW
WORK_KEYS = ("id", "name", "dir", "desc", "spec", "created", "result", "fav", "title", "blender_files", "check")
TO_BLEND = os.path.join(CHIBI_CORE, "to_blend.py")
APPLY_SCULPT = os.path.join(HERE, "..", "core", "apply_sculpt.py")
PRINTCHECK = os.path.join(CHIBI_CORE, "printcheck.py")
BLENDER_TASKS = {"blend": ("轉成 Blender 專案", "--out"), "render": ("拍 3D 模型照", "--render"),
                 "video": ("拍 3D 模型 360° 影片", "--video"), "share": ("做 3D 分享網頁", "--share"),
                 "export": ("匯出模型", "--export")}
EXPORT_FMTS = ("usdz", "glb", "fbx", "obj")
SAMPLES = ["一個愛睡覺的小女巫，抱著她的黑貓", "穿雨衣撐傘的柴犬", "戴皇冠的小公主，穿粉紅色圓點洋裝",
           "拿著魚的胖橘貓", "太空人小男孩，比耶", "坐著的熊貓，戴紅色圍巾", "藍色的小恐龍，背著書包",
           "穿和服的狐狸妹妹", "戴廚師帽拿湯匙的小熊", "粉紅色的獨角獸小馬"]


def make_variant(base, i):
    """同一個角色的變化版: 換衣服配色、表情、姿勢 (角色、身形、帽子、道具不變), 每個都不一樣"""
    import random
    rnd = random.Random((int(base.get("seed") or 1) * 7919 + i * 104729 + 13) % 999983)
    sp = json.loads(json.dumps(base))
    sp["seed"] = rnd.randint(1, 999999)
    cols = [h for _, h in SP.COLORS]
    o = sp.setdefault("outfit", {})
    if o.get("type") not in (None, "none"):
        o["color"] = rnd.choice([c for c in cols if c.lower() != str(o.get("color", "")).lower()] or cols)
        o["accent"] = rnd.choice([c for c in cols if c != o["color"]] or cols)
    if (sp.get("hat") or {}).get("type") not in (None, "none"):
        sp["hat"]["color"] = rnd.choice(cols)
    f = sp.setdefault("face", {})
    eyes = [k for k, _ in SP.OPTIONS.get("face.eyes", []) if k not in ("cry", "angry")]
    mouths = [k for k, _ in SP.OPTIONS.get("face.mouth", [])]
    f["eyes"] = rnd.choice([e for e in eyes if e != f.get("eyes")] or eyes)
    f["mouth"] = rnd.choice([m for m in mouths if m != f.get("mouth")] or mouths)
    if sp.get("form", "biped") == "biped" and (sp.get("hold") or {}).get("type") in (None, "none"):
        poses = [k for k, _ in SP.OPTIONS.get("pose", []) if k != "hug"]
        sp["pose"] = rnd.choice([q for q in poses if q != sp.get("pose")] or poses)
    return SP.normalize(sp)


def blender_path():
    try:
        return cc.detect_blender(cc.load_cfg())
    except Exception:
        return None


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
        self.queue = []  # 排隊中的 (作品 id, 細緻度)
        self._trash = {}  # 剛從清單移除的作品: id -> (位置, 作品, 時間), 10 分鐘內可以復原
        self._blending = {}  # 正在用 Blender 處理的作品: id -> {label, msg, t0}
        self.events = []  # 給介面的通知 (Blender 做完 / 失敗、捏塑做完): {t, kind, msg}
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
        """開始捏; 正在忙就排進佇列 (做完自動接著做)"""
        with self.lock:
            if not self.env["ok"]:
                return False
            if self.job:
                if not any(q[0] == w["id"] for q in self.queue) and self.current != w["id"]:
                    self.queue.append((w["id"], quality))
                    w.update(status="queued", progress=0, msg=f"排隊中（第 {len(self.queue)} 個）", detail="")
                return True
            self.job = "run"
            self.stopped = False
        threading.Thread(target=self._guard, args=(w, quality), daemon=True).start()
        return True

    def _next(self):
        with self.lock:
            while self.queue:
                wid, q = self.queue.pop(0)
                w = self.work(wid)
                for i, (qid, _) in enumerate(self.queue):
                    qw = self.work(qid)
                    if qw:
                        qw["msg"] = f"排隊中（第 {i + 1} 個）"
                if w:
                    self.job = "run"
                    self.stopped = False
                    threading.Thread(target=self._guard, args=(w, q), daemon=True).start()
                    return

    def cancel_queue(self):
        with self.lock:
            for wid, _ in self.queue:
                w = self.work(wid)
                if w:
                    w.update(status="done" if w.get("result") else "idle", msg="已取消排隊")
            n = len(self.queue)
            self.queue.clear()
        return n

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
            if not self.stopped:
                self._next()

    def run(self, w, quality):
        s = self.settings()
        venv = self.cfg["venv"]
        q = dc.QUALITY.get(quality) or dc.QUALITY["standard"]
        self.current = w["id"]
        w.update(status="running", progress=1, msg="啟動中…", detail="", t0=time.time(), result=None)
        w["desc"] = SP.describe(w["spec"])
        self.log(f"\n===== 捏塑：{w['desc']}（{q[0]}）=====")
        os.makedirs(w["dir"], exist_ok=True)
        for f in glob.glob(os.path.join(w["dir"], "*.orig")) + glob.glob(os.path.join(w["dir"], ".preview", "*.orig")):
            try:  # 照規格重新捏: 自由捏塑的舊備份不再對應
                os.remove(f)
            except OSError:
                pass
        fd, spec_path = tempfile.mkstemp(suffix=".json", prefix="chibi_spec_")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(w["spec"], f, ensure_ascii=False)
        cmd = [dc.venv_python(venv), "-u", dc.WORKER, "--spec", spec_path, "--out", w["dir"], "--name", w["name"],
               "--height", str(s["height"]), "--colors", str(s["colors"]), "--res", str(q[1]), "--faces", str(q[2]),
               "--split", ",".join(s["split"])]

        tail = []

        def on_line(line):
            if not line.startswith(("PROGRESS ", "DETAIL ", "RESULT ")):
                tail.append(line)
                del tail[:-20]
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
            self.events.append({"t": time.time(), "kind": "sculpt", "msg": f"✓「{self.title(w)}」捏好了"})
        elif self.stopped:
            w.update(status="idle", progress=0, msg="已停止")
        else:
            last = next((t.strip() for t in reversed(tail) if t.strip() and not t.startswith(" ")), "")
            why = ("記憶體不足：改用「快速預覽」細緻度，或關掉其他程式再試" if "MemoryError" in "".join(tail)
                   else f"{last[:120]}" if last else f"exit {code}")
            w.update(status="error", msg=f"捏塑失敗：{why}（詳細看執行日誌）")

    def sculpt_apply(self, w, verts=None, vlabels=None, painted=None, revert=False):
        """自由捏塑存檔 / 還原 (core/apply_sculpt.py, venv, 幾秒); 和捏塑共用「一次一個工作」"""
        with self.lock:
            if self.job or not self.env["ok"]:
                return False, "正在忙，等目前的工作做完" if self.job else "環境還沒準備好"
            self.job = "run"
            self.current = w["id"]
        tmp = []
        try:
            w.update(status="running", progress=5, msg="還原中…" if revert else "存捏塑結果…", detail="", t0=time.time())
            cmd = [dc.venv_python(self.cfg["venv"]), "-u", os.path.normpath(APPLY_SCULPT), "--dir", w["dir"], "--name", w["name"]]
            if revert:
                cmd.append("--revert")
            else:  # 系統 Python 沒有 numpy: 照 .npy 的標準格式自己寫檔頭

                for key, raw, dtype, shape in (("--verts", verts, "<f4", 3), ("--vlabels", vlabels, "|u1", 1), ("--painted", painted, "|u1", 1)):
                    fd, path = tempfile.mkstemp(suffix=".npy", prefix="chibi_sculpt_")
                    n = len(raw) // (4 * shape if dtype == "<f4" else 1)
                    hdr = "{'descr': '%s', 'fortran_order': False, 'shape': (%d,%s), }" % (dtype, n, " 3" if shape == 3 else "")
                    hdr = hdr.ljust(117) + "\n"
                    with os.fdopen(fd, "wb") as f:
                        f.write(b"\x93NUMPY\x01\x00" + len(hdr).to_bytes(2, "little") + hdr.encode("latin1") + raw)
                    tmp.append(path)
                    cmd += [key, path]
            res = {}

            def on_line(line):
                if line.startswith("RESULT "):
                    res.update(json.loads(line[7:]))
                    return True
                if line.startswith("PROGRESS "):
                    _, i, tot, msg = line.split(" ", 3)
                    w.update(progress=int(int(i) / int(tot) * 90), msg=msg)
                    return True
                return False
            code = self._run_stream(cmd, env=dc.worker_env(self.cfg["venv"]), on_line=on_line)
            if code != 0 or not res:
                w.update(status="done" if w.get("result") else "error", msg="存檔失敗，看執行日誌")
                return False, "存檔失敗（看執行日誌）"
            w["result"] = res
            w.update(status="done", progress=100, msg="已還原成捏塑前" if revert else "已存自由捏塑的結果")
            self.events.append({"t": time.time(), "kind": "done", "msg": f"✓「{self.title(w)}」" + ("已還原" if revert else "捏好的造型已存檔")})
            return True, ""
        finally:
            for p in tmp:
                try:
                    os.remove(p)
                except OSError:
                    pass
            self.job = None
            self.current = None
            self.save()

    def stop(self):
        self.stopped = True
        p = self.proc
        if p and p.poll() is None:
            p.terminate()
            self.log("已要求停止…")

    def remove(self, wid, files=False):
        """從清單移除 (可復原 10 分鐘); files: 連作品資料夾一起刪 (只刪本程式建立的「日期-時間_名稱」資料夾)"""
        import re
        import shutil
        w = self.work(wid)
        if not w:
            return False, "找不到這個作品"
        if w.get("status") == "running" or wid in self._blending:
            return False, "這個作品正在處理，等它做完再移除"
        with self.lock:
            self.queue = [q for q in self.queue if q[0] != wid]
            idx = self.works.index(w)
            self.works.remove(w)
            if not files:
                self._trash[wid] = (idx, w, time.time())
        if files:
            d = w.get("dir") or ""
            if os.path.isdir(d) and re.match(r"^\d{8}-\d{6}_", os.path.basename(d)):
                shutil.rmtree(d, ignore_errors=True)
                self.log(f"已刪除 {d}")
        self.save()
        return True, ""

    def undo_remove(self, wid):
        with self.lock:
            got = self._trash.pop(wid, None)
            if not got or time.time() - got[2] > 600:
                return False
            idx, w, _ = got
            w.update(status="done" if w.get("result") else "idle", progress=0, msg="", detail="")
            self.works.insert(min(idx, len(self.works)), w)
        self.save()
        return True

    # ---------- 作品包、Blender、健檢
    def export_zip(self, w):
        r = w.get("result") or {}
        if not r:
            raise ValueError("這個作品還沒捏好")
        files = [r.get("stl"), r.get("3mf"), r.get("3mf_raw"), r.get("preview_big") or r.get("preview")]
        files += glob.glob(os.path.join(w["dir"], "*_spec.json")) + glob.glob(os.path.join(w["dir"], "parts", "*.stl"))
        files += [v for v in (w.get("blender_files") or {}).values()]
        dst = os.path.join(w["dir"], f"{w['name']}_package.zip")
        with zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as z:
            for f in files:
                if f and os.path.isfile(f) and f != dst:
                    rel = os.path.relpath(f, w["dir"])
                    z.write(f, rel if not rel.startswith("..") and not rel.startswith(".preview") else os.path.basename(f))
            z.writestr("說明.txt", f"{self.title(w)}\n{w.get('desc', '')}\n\n用 Chibi3D 直接捏塑做的 Q 版公仔。\n"
                                  f"STL：單色列印；_分色後.3mf：多色列印（Bambu Studio、OrcaSlicer 直接打開）；"
                                  f"parts\\：可拆件，各自列印再用卡榫組裝。\n")
        self.log(f"已匯出作品包：{dst}")
        return dst

    def npz(self, w):
        r = w.get("result") or {}
        p = os.path.join(w["dir"], ".preview", f"{w['name']}_mesh.npz")
        return p if os.path.isfile(p) else None

    def title(self, w):
        return w.get("title") or w.get("desc") or w["name"]

    def blender_run(self, w, task, fmt=""):
        import worker as _wk  # chibi3d/core/worker.py (stdout 協定)
        blender = blender_path()
        if not blender:
            raise ValueError("找不到 Blender：請先安裝 Blender（blender.org，免費）")
        npz = self.npz(w)
        if not npz:
            raise ValueError("找不到這個作品的網格檔，請按「更新目前作品」重新捏一次")
        label = f"匯出 {fmt.upper()}" if task == "export" else BLENDER_TASKS[task][0]
        with self.lock:
            if w["id"] in self._blending:
                raise ValueError(f"這個作品的「{self._blending[w['id']]['label']}」還在跑")
            self._blending[w["id"]] = {"label": label, "msg": "啟動 Blender…", "t0": time.time()}
        try:
            name = w["name"]
            out = os.path.join(w["dir"], {"blend": f"{name}.blend", "render": f"{name}_3D模型照.png",
                                          "video": f"{name}_3D模型360.mp4", "share": f"{name}_3D分享.html"}.get(task)
                               or f"{name}.{fmt}")
            if task == "blend":  # 不覆蓋改過的 .blend
                n = 2
                while os.path.exists(out):
                    out, n = os.path.join(w["dir"], f"{name}_{n}.blend"), n + 1
            r = w.get("result") or {}
            cmd = [blender, "--background", "--factory-startup", "--python-exit-code", "1", "--python", TO_BLEND, "--",
                   "--npz", npz, BLENDER_TASKS[task][1], out, "--name", self.title(w)]
            if task == "blend" and r.get("glb_full") and os.path.isfile(r["glb_full"]):
                cmd += ["--full", r["glb_full"]]
            if task == "share":
                size = r.get("size_mm") or []
                cmd += ["--meta", " · ".join(x for x in [f"高 {size[2]:.0f} mm" if len(size) == 3 else "",
                                                          f"{len(r.get('palette') or [])} 色" if r.get("palette") else ""] if x)]
            self.log(f"\n===== {label}：{self.title(w)} =====")

            def on_step(i, total, msg):
                self._blending[w["id"]]["msg"] = f"{msg}（{i}/{total}）"
                self.log(f"[Blender {i}/{total}] {msg}")
            try:
                res = _wk.run_worker(cmd, env=dict(os.environ, PYTHONIOENCODING="utf-8"), on_step=on_step,
                                     on_detail=lambda m: self.log("  · " + m), on_output=self.log)
            except _wk.WorkerError as e:
                raise ValueError(f"{label}失敗：{e.why or e.last or e}")
            if not (res and os.path.isfile(out)):
                raise ValueError(f"Blender 沒有產生檔案（{label}）")
            w.setdefault("blender_files", {})
            w["blender_files"] = dict(w.get("blender_files") or {}, **{fmt or task: out})
            self.save()
            return out, blender
        finally:
            with self.lock:
                self._blending.pop(w["id"], None)

    def print_check(self, w):
        npz = self.npz(w)
        if not npz:
            raise ValueError("找不到這個作品的網格檔，請重新捏一次")
        venv = self.cfg.get("venv", "")
        out = subprocess.run([dc.venv_python(venv), "-u", PRINTCHECK, "--npz", npz, "--bed", "256"], capture_output=True,
                             text=True, encoding="utf-8", errors="replace", env=dc.worker_env(venv),
                             creationflags=NO_WINDOW, timeout=300)
        for line in out.stdout.splitlines():
            if line.startswith("RESULT "):
                r = json.loads(line[7:])
                w["check"] = r
                self.save()
                return r
        raise ValueError("健檢失敗：" + ((out.stderr or out.stdout).strip().splitlines() or ["沒有結果"])[-1][:200])

    # ---------- 給介面的狀態
    def state(self, since=0):
        now = time.time()
        self.events = [e for e in self.events if e["t"] > now - 60]
        with self.lock:
            works = []
            for w in reversed(self.works):
                run = w.get("status") == "running"
                r = w.get("result") or {}
                b = self._blending.get(w["id"])
                works.append({
                    "id": w["id"], "name": w["name"], "dir": w["dir"], "desc": w.get("desc", ""), "spec": w.get("spec"),
                    "title": w.get("title") or "", "fav": bool(w.get("fav")), "check": w.get("check"),
                    "blending": {"label": b["label"], "msg": b["msg"], "sec": int(now - b["t0"])} if b else None,
                    "blender_files": {k: v for k, v in (w.get("blender_files") or {}).items() if os.path.isfile(v)},
                    "created": w.get("created"), "status": w.get("status", "idle"), "progress": w.get("progress", 0),
                    "msg": w.get("msg", ""), "detail": w.get("detail", "") if run else "",
                    "elapsed": int(now - w["t0"]) if run and w.get("t0") else 0,
                    "result": {k: r.get(k) for k in ("stl", "3mf", "3mf_raw", "size_mm", "faces", "watertight", "palette",
                                                     "share", "glb_full", "glb_ams", "preview", "sec", "pieces", "split",
                                                     "glb_exploded", "glb_exploded_ams", "preview_big", "xform", "sculpted")} if r else None,
                })
            return {"env": dict(self.env), "job": self.job, "current": self.current, "works": works,
                    "queue": len(self.queue), "blender": bool(blender_path_cached()),
                    "events": [e for e in self.events if e["t"] > now - 30],  # 舊的在下面清掉
                    "history": self.cfg.get("history") or [], "presets": self.cfg.get("presets") or [],
                    "settings": self.settings(),
                    "quality": [{"key": k, "name": v[0]} for k, v in dc.QUALITY.items()],
                    "llm": LLM.info(),
                    "log": self.log_lines[since:], "log_total": len(self.log_lines)}


S = Studio()
LLM = LLMProc(S)
_bl_cache = [0, None]


def blender_path_cached():
    if time.time() - _bl_cache[0] > 30:
        _bl_cache[:] = [time.time(), blender_path()]
    return _bl_cache[1]


def static_info():
    """不會變的資料: 規格的選項、顏色"""
    return {"options": SP.OPTIONS, "colors": SP.COLORS, "splits": dc.SPLITS, "samples": SAMPLES, "formats": list(EXPORT_FMTS)}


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


def _open_path(path):
    """在檔案總管打開 (給檔案就選取它) 並切過去"""
    if path and os.path.exists(path):
        dc.img_common.open_folder_focused(path)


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
            if text:  # 最近輸入過的描述 (20 個)
                with S.lock:
                    S.cfg["history"] = ([text] + [h for h in S.cfg.get("history") or [] if h != text])[:20]
                    dc.save_cfg(S.cfg)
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
            if not S.env["ok"]:
                return self._json({"ok": False, "error": "環境還沒準備好（看左下角）"})
            spec = SP.normalize(b.get("spec") or SP.random_spec())
            w = S.work(b.get("id")) if b.get("id") else None
            if w:
                if w.get("status") in ("running", "queued"):
                    return self._json({"ok": False, "error": "這個作品正在捏或排隊中"})
                w["spec"] = spec
            else:
                w = S.new_work(spec)
            ok = S.start(w, b.get("quality") or S.settings()["quality"])
            return self._json({"ok": ok, "id": w["id"]})
        if p == "/api/stop":
            S.stop()
            return self._json({"ok": True})
        if p == "/api/remove":
            ok, why = S.remove(b.get("id"), bool(b.get("files")))
            return self._json({"ok": ok, "error": why})
        if p == "/api/undo_remove":
            ok = S.undo_remove(b.get("id"))
            why = "" if ok else ("這個作品已經在清單裡了" if S.work(b.get("id")) else "超過 10 分鐘，已經不能復原（檔案還在資料夾裡）")
            return self._json({"ok": ok, "error": why})
        if p == "/api/batch":  # 一次排很多個: random = 隨機 N 個; variants = 這個規格換 N 組細節
            if not S.env["ok"]:
                return self._json({"ok": False, "error": "環境還沒準備好（看左下角）"})
            n = max(1, min(20, int(b.get("n") or 4)))
            base = b.get("spec") or {}
            ids = []
            for i in range(n):
                if b.get("mode") == "variants" and base:
                    sp = make_variant(base, i)
                else:
                    sp = SP.random_spec()
                w = S.new_work(sp)
                S.start(w, S.settings()["quality"])
                ids.append(w["id"])
            return self._json({"ok": True, "ids": ids})
        if p == "/api/sculpt_save":  # 自由捏塑: {id, verts (base64 float32 xyz), vlabels (base64 uint8), painted (base64 uint8)}
            w = S.work(b.get("id"))
            if not w or not w.get("result"):
                return self._json({"ok": False, "error": "找不到作品"})
            try:
                verts = base64.b64decode(b.get("verts") or "")
                vl = base64.b64decode(b.get("vlabels") or "")
                pt = base64.b64decode(b.get("painted") or "")
            except ValueError:
                return self._json({"ok": False, "error": "資料格式不對"})
            if not verts or len(verts) % 12 or len(vl) * 12 != len(verts) or len(pt) != len(vl):
                return self._json({"ok": False, "error": "資料長度對不上"})
            threading.Thread(target=S.sculpt_apply, args=(w, verts, vl, pt), daemon=True).start()
            return self._json({"ok": True})
        if p == "/api/sculpt_revert":
            w = S.work(b.get("id"))
            if not w:
                return self._json({"ok": False, "error": "找不到作品"})
            threading.Thread(target=S.sculpt_apply, args=(w,), kwargs={"revert": True}, daemon=True).start()
            return self._json({"ok": True})
        if p == "/api/cancel_queue":
            return self._json({"ok": True, "n": S.cancel_queue()})
        if p == "/api/rename":
            w = S.work(b.get("id"))
            t = (b.get("title") or "").strip()[:200]
            if not w or not t:
                return self._json({"ok": False, "error": "名稱不能是空的"})
            w["title"] = t
            S.save()
            return self._json({"ok": True})
        if p == "/api/fav":
            w = S.work(b.get("id"))
            if w:
                w["fav"] = not w.get("fav")
                S.save()
            return self._json({"ok": bool(w), "fav": bool(w and w["fav"])})
        if p == "/api/export":
            w = S.work(b.get("id"))
            try:
                dst = S.export_zip(w) if w else None
            except ValueError as e:
                return self._json({"ok": False, "error": str(e)})
            if dst:
                _open_path(dst)
            return self._json({"ok": bool(dst), "path": dst})
        if p == "/api/check":
            w = S.work(b.get("id"))
            if not w or not S.env["ok"]:
                return self._json({"ok": False, "error": "環境還沒準備好"})
            try:
                return self._json({"ok": True, "result": S.print_check(w)})
            except Exception as e:
                return self._json({"ok": False, "error": str(e)})
        if p == "/api/blender":  # 背景: blend / render / video / share / export(fmt)
            w = S.work(b.get("id"))
            task, fmt = b.get("task"), b.get("fmt") or ""
            if not w or task not in BLENDER_TASKS or (task == "export" and fmt not in EXPORT_FMTS):
                return self._json({"ok": False, "error": "不認得的工作"})
            if not w.get("result"):
                return self._json({"ok": False, "error": "這個作品還沒捏好"})
            if not blender_path_cached():
                return self._json({"ok": False, "error": "找不到 Blender：請先安裝 Blender（blender.org，免費）"})
            if w["id"] in S._blending:
                return self._json({"ok": False, "error": "這個作品已經有 Blender 工作在跑"})

            def job():
                try:
                    out, blender = S.blender_run(w, task, fmt)
                    if task == "blend":
                        subprocess.Popen([blender, out], cwd=os.path.dirname(out))
                    elif task == "export":
                        _open_path(out)
                    else:
                        os.startfile(out)
                    S.events.append({"t": time.time(), "kind": "done", "msg": f"✓「{S.title(w)}」{BLENDER_TASKS[task][0] if task != 'export' else '匯出 ' + fmt.upper()}完成"})
                except Exception as e:
                    S.log(f"!! {e}")
                    S.events.append({"t": time.time(), "kind": "error", "msg": str(e)})
            threading.Thread(target=job, daemon=True).start()
            return self._json({"ok": True})
        if p == "/api/preset_save":
            name = (b.get("name") or "").strip()[:30]
            if not name or not b.get("spec"):
                return self._json({"ok": False, "error": "範本要有名稱"})
            with S.lock:
                pr = [x for x in S.cfg.get("presets") or [] if x.get("name") != name]
                S.cfg["presets"] = ([{"name": name, "spec": SP.normalize(b["spec"])}] + pr)[:30]
                dc.save_cfg(S.cfg)
            return self._json({"ok": True})
        if p == "/api/preset_delete":
            with S.lock:
                S.cfg["presets"] = [x for x in S.cfg.get("presets") or [] if x.get("name") != b.get("name")]
                dc.save_cfg(S.cfg)
            return self._json({"ok": True})
        if p == "/api/screenshot":
            w = S.work(b.get("id"))
            raw = base64.b64decode((b.get("data") or "").split(",")[-1] or b"")
            if not w or not raw.startswith(b"\x89PNG"):
                return self._json({"ok": False, "error": "截圖格式不對"})
            os.makedirs(w["dir"], exist_ok=True)
            dst = os.path.join(w["dir"], f"{w['name']}_截圖_{time.strftime('%Y%m%d-%H%M%S')}.png")
            with open(dst, "wb") as f:
                f.write(raw)
            return self._json({"ok": True, "path": dst})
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
            _open_path(b.get("path", ""))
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
