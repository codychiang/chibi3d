"""
Chibi3D Studio — 用文字描述或隨機產生 Q 版角色, 再轉成 3D 列印模型。

架構 (和 imgTo3d/web_app 相同):
  - 本程式: 本機小型服務 (只用 Python 標準函式庫, 系統 Python 直接執行), 提供網頁介面與 API,
    負責 venv 檢查/安裝、工作佇列、呼叫兩個轉換程式。
  - 介面: web/ (HTML + CSS + JS, 3D 預覽用 Three.js), 用 Edge 的 App 模式開成獨立視窗。
  - 轉換程式 (在 venv 裡執行, stdout 逐行回報):
      ../core/chibi_gen.py              文字 -> Q 版概念圖 (含適合度評分)
      ../../imgTo3d/core/img2print.py   概念圖 -> STL / 3MF (直接用 imgTo3d 的核心)
"""
import glob
import json
import mimetypes
import os
import re
import shutil
import socket
import subprocess
import sys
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
import chibi_common as cc  # noqa: E402
import errors  # noqa: E402
import licensing  # noqa: E402
import printest  # noqa: E402
import prompts  # noqa: E402
import progress_state  # noqa: E402  imgTo3d/core (chibi_common 已把路徑加進 sys.path)

NO_WINDOW = cc.NO_WINDOW
WORK_KEYS = ("id", "name", "dir", "desc", "subject", "style", "created", "images", "chosen", "gen", "preset3d", "base", "fav")
WORK_DIR_RE = re.compile(r"^\d{8}-\d{6}_[a-z0-9_]+$")  # 本程式建立的作品資料夾 (刪除檔案前檢查)
LOG_DIR = os.path.join(cc.LOCAL_DIR, "logs")  # 每天一個日誌檔, 留 14 天
REPORT_DIR = os.path.join(cc.LOCAL_DIR, "reports")


def redact(text):
    """問題回報不帶個人資料: 使用者目錄換成 %USERPROFILE%"""
    home = os.path.expanduser("~")
    for h in {home, home.replace("\\", "/"), home.lower()}:
        text = text.replace(h, "%USERPROFILE%")
    return text


def clean_old_logs(days=14):
    try:
        for f in os.listdir(LOG_DIR):
            p = os.path.join(LOG_DIR, f)
            if time.time() - os.path.getmtime(p) > days * 86400:
                os.remove(p)
    except OSError:
        pass


def ts_name():
    return time.strftime("%Y%m%d-%H%M%S")


class Studio:
    """全部狀態 (介面每秒輪詢 /api/state 取得)"""

    def __init__(self):
        self.lock = threading.RLock()
        self.cfg = cc.load_cfg()
        self.log_lines = []
        self.env = {"ok": False, "label": "尚未檢查", "busy": False, "venv": self.cfg.get("venv", ""),
                    "gpu": None, "torch": None, "cuda": False}
        self.job = None  # None / "run" (佇列在跑) / "install"
        self.proc = None
        self.current = None
        self.queue = []  # 等待中的工作: {"kind": "gen"/"3d", "wid", "then3d", "restart"}
        self.worker = None
        self.last_ping = time.time()
        self.base_url = ""
        self.hidden = False  # 主視窗縮小 -> 右下角小進度條
        self.mini_dismissed = False
        self.mini_proc = None
        self.last_end = None  # 最近一個做完的工作 (小進度條顯示「完成 / 失敗」20 秒)
        self.update = {"state": "off"}  # 檢查新版本: off / checking / latest / new / error
        self.works = []
        for w in cc.load_works():
            if isinstance(w, dict) and w.get("id"):
                w["images"] = [im for im in w.get("images") or [] if os.path.isfile(im.get("path", ""))]
                w.update(status="idle", progress=0, msg="", detail="")
                self._refresh_result(w)
                self.works.append(w)

    # ---------- 共用
    def log(self, s):
        lines = str(s).splitlines() or [""]
        with self.lock:
            self.log_lines.extend(lines)
            del self.log_lines[:-3000]
            try:
                os.makedirs(LOG_DIR, exist_ok=True)
                with open(os.path.join(LOG_DIR, time.strftime("chibi3d_%Y%m%d.log")), "a", encoding="utf-8") as f:
                    t = time.strftime("%H:%M:%S")
                    f.write("".join(f"{t} {x}\n" for x in lines))
            except OSError:
                pass

    def save(self):
        with self.lock:
            cc.save_works([{k: w.get(k) for k in WORK_KEYS} for w in self.works])

    def settings(self):
        p = self.cfg.setdefault("params", {})
        return {
            "model": p.get("model", "sd-turbo"), "steps": p.get("steps", {}), "size": p.get("size", 512),
            "count": p.get("count", 4), "style": p.get("style", "toy"), "device": p.get("device", "auto"),
            "preset3d": p.get("preset3d", "fine"), "height": p.get("height", 60.0), "colors": p.get("colors", 6),
            "auto_pick": p.get("auto_pick", True), "batch": p.get("batch", 3),
            "infill": p.get("infill", 15), "material": p.get("material", "PLA"), "price": p.get("price", 600),
            "strength": p.get("strength", 0.55),
            "base_shape": p.get("base_shape", "round"), "base_height": p.get("base_height", 3),
            "theme": p.get("theme", "all"), "loop": p.get("loop", False),
            "commercial": p.get("commercial", False), "region": p.get("region", "TW"),
            "out": self.cfg.get("out", "") or cc.DEFAULT_OUT,
        }

    def set_settings(self, s):
        with self.lock:
            p = self.cfg.setdefault("params", {})
            for k in ("model", "size", "count", "style", "device", "preset3d", "height", "colors",
                      "auto_pick", "batch", "commercial", "region", "infill", "material", "price", "strength",
                      "base_shape", "base_height", "theme", "loop"):
                if k in s:
                    p[k] = s[k]
            if "steps" in s:  # 每個模型各自記住步數
                p.setdefault("steps", {})[s.get("model", p.get("model", "sd-turbo"))] = int(s["steps"])
            if "out" in s:
                self.cfg["out"] = s["out"]
            cc.save_cfg(self.cfg)

    def device(self):
        """實際會用的裝置: 選 CPU, 或環境沒有 CUDA -> cpu"""
        s = self.settings()
        return "cpu" if s["device"] == "cpu" or (self.env["ok"] and not self.env.get("cuda")) else "gpu"

    # ---------- 授權: 地區限制一律遵守; 商用模式下不可商用的不能用
    def license_ok(self, key):
        s = self.settings()
        return licensing.allowed(key, s["region"], s["commercial"])

    def check_licenses(self, gen=True, make3d=True):
        """要用的模型都符合授權 -> None, 否則回傳原因"""
        s = self.settings()
        keys = ([s["model"]] if gen else []) + ([licensing.PRESET_COMPONENT[s["preset3d"]]] if make3d else [])
        for k in keys:
            ok, why = self.license_ok(k)
            if not ok:
                return f"{licensing.COMPONENTS[k]['name']}：{why}（右下角「關於 / 授權」）"
        return None

    # ---------- 預估時間: 公式 (chibi_common) x 這台電腦的修正比例 (最近 5 次「實際 / 公式」的中位數)
    def _tkey(self, kind, s=None, preset=None):
        s = s or self.settings()
        name = s["model"] if kind == "gen" else (preset or s["preset3d"])
        return f"{kind}|{name}|{self.device()}"

    def ratio(self, key):
        v = sorted((self.cfg.get("timing") or {}).get(key) or [])
        return v[len(v) // 2] if v else 1.0

    def record(self, key, formula, actual):
        if formula <= 0 or actual <= 0:
            return
        with self.lock:
            lst = self.cfg.setdefault("timing", {}).setdefault(key, [])
            lst.append(round(actual / formula, 3))
            del lst[:-5]
            cc.save_cfg(self.cfg)
        self.log(f"  (耗時 {cc.fmt_min(actual)}，預估公式 {cc.fmt_min(formula)}，之後的預估會依此修正)")

    def est_gen(self, s=None):
        s = s or self.settings()
        f = cc.t2i_seconds(s["model"], self.steps_for(s["model"]), s["size"], s["count"], self.device())
        return f, f * self.ratio(self._tkey("gen", s))

    def est_3d(self, preset=None):
        f = cc.model3d_seconds(preset or self.settings()["preset3d"], self.device())
        return f, f * self.ratio(self._tkey("3d", preset=preset))

    def steps_for(self, model):
        m = cc.T2I[model]
        v = self.settings()["steps"].get(model, m["steps"][2])
        return max(m["steps"][0], min(m["steps"][1], int(v)))

    # ---------- 作品
    def work(self, wid):
        return next((w for w in self.works if w["id"] == wid), None)

    def chosen_image(self, w):
        imgs = w.get("images") or []
        i = w.get("chosen")
        return imgs[i]["path"] if isinstance(i, int) and 0 <= i < len(imgs) else None

    def _refresh_result(self, w):
        """選中那張圖的 3D 結果 (img2print 存在預覽資料夾的 *_result.json)"""
        p = self.chosen_image(w)
        r = cc.sidecar_result(p) if p else None
        w["result"] = r if cc.result_usable(r) else None

    def new_work(self, desc, subject, style):
        s = self.settings()
        stem = prompts.slug(subject) if subject else "chibi"
        d = os.path.join(s["out"], f"{ts_name()}_{stem}")
        while os.path.exists(d):  # 批次時同一秒建立好幾個
            d += "_"
            stem += "_"
        w = {"id": uuid.uuid4().hex[:8], "name": stem.rstrip("_"), "dir": d, "desc": desc, "subject": subject,
             "style": style, "created": time.time(), "images": [], "chosen": None, "gen": None, "result": None,
             "preset3d": None, "status": "idle", "progress": 0, "msg": "", "detail": ""}
        with self.lock:
            self.works.append(w)
        self.save()
        return w

    def _rename(self, w, stem):
        """中文描述的作品建立時還不知道英文名 (叫 chibi); 翻譯完、第一次產生概念圖後改成有意義的名字"""
        old_dir, old = w["dir"], w["name"]
        new_dir = os.path.join(os.path.dirname(old_dir), os.path.basename(old_dir)[:15] + "_" + stem)
        if stem == old or os.path.exists(new_dir):
            return
        try:
            os.rename(old_dir, new_dir)
            for f in os.listdir(new_dir):
                if f.startswith(old + "_"):
                    os.rename(os.path.join(new_dir, f), os.path.join(new_dir, stem + f[len(old):]))
        except OSError as e:
            self.log(f"  (改名失敗，沿用原名：{e})")
            return
        with self.lock:
            for im in w["images"]:
                im["path"] = os.path.join(new_dir, stem + os.path.basename(im["path"])[len(old):])
            w.update(dir=new_dir, name=stem)

    def add_history(self, desc):
        with self.lock:
            h = [x for x in self.cfg.get("history") or [] if x != desc]
            self.cfg["history"] = ([desc] + h)[:20]
            cc.save_cfg(self.cfg)

    def print_estimate(self, w, base=False):
        """列印估算 (STL 體積 / 表面積只算一次, 快取在記憶體); base: 估含底座的版本"""
        r = w.get("result") or {}
        stl = (w.get("base") or {}).get("stl") if base else r.get("stl")
        if not stl:
            return None
        if not hasattr(self, "_stl_cache"):
            self._stl_cache = {}
        try:
            st = printest.cached_stats(stl, self._stl_cache)
        except Exception:
            return None
        if not st:
            return None
        s = self.settings()
        return printest.estimate(st[0], st[1], r.get("share"), r.get("palette"), infill=s["infill"] / 100.0,
                                 material=s["material"], price_per_kg=float(s["price"]))

    def write_credits(self, w):
        licensing.write_credits(w["dir"], w, cc.APP_NAME, cc.VERSION)

    def remove(self, wid, delete_files=False):
        """從清單移除; delete_files: 連作品資料夾 (只限本程式建立的) 和 3D 預覽、中間檔一起刪"""
        w = self.work(wid)
        if not w or w.get("status") in ("running", "queued"):
            return False, "工作中或排隊中的作品不能移除"
        if delete_files:
            d = w["dir"]
            if os.path.isdir(d) and not WORK_DIR_RE.match(os.path.basename(d)):
                return False, "這個資料夾不是本程式建立的，只從清單移除，不刪檔案"
            for im in w.get("images") or []:
                for f in glob.glob(os.path.join(progress_state.preview_dir(), progress_state.name_key(im["path"]) + "_*")):
                    try:
                        os.remove(f)
                    except OSError:
                        pass
            shutil.rmtree(d, ignore_errors=True)
            self.log(f"已刪除 {d}")
        with self.lock:
            self.works = [x for x in self.works if x["id"] != wid]
        self.save()
        return True, ""

    def export(self, wid):
        """作品包 zip: 概念圖 (選中的)、STL、兩個 3MF、提示詞、CREDITS.txt"""
        w = self.work(wid)
        if not w or not w.get("result"):
            return None
        self.write_credits(w)
        r = w["result"]
        img = self.chosen_image(w)
        files = [img, r.get("stl"), r.get("3mf"), r.get("3mf_raw"), os.path.join(w["dir"], "CREDITS.txt")]
        files += glob.glob(os.path.join(w["dir"], "*_prompt_*.json"))
        if w.get("base"):
            files += [w["base"].get("stl"), w["base"].get("3mf")]
        dst = os.path.join(w["dir"], f"{w['name']}_package.zip")
        with zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as z:
            for f in files:
                if f and os.path.isfile(f):
                    z.write(f, os.path.basename(f))
        self.log(f"已匯出作品包：{dst}")
        return dst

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
            out = subprocess.run([cc.venv_python(venv), "-c", cc.CHECK_SCRIPT % list(cc.REQUIRED)],
                                 capture_output=True, text=True, timeout=300, creationflags=NO_WINDOW,
                                 env=cc.worker_env(venv), encoding="utf-8", errors="replace")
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
            if not cc.is_venv(venv):
                if not install:
                    self.env.update(ok=False, label="找不到 venv，按「建立 / 修復」")
                    return
                self.env["label"] = "建立 venv 中…"
                os.makedirs(venv, exist_ok=True)
                if self._run_stream([cc.base_python(), "-m", "venv", venv]) != 0 or not cc.is_venv(venv):
                    self.env.update(ok=False, label="venv 建立失敗")
                    return
                self._run_stream([cc.venv_python(venv), "-m", "pip", "install", "-q", "--upgrade", "pip"] + cc.PIP_NET)
            self.env["label"] = "檢查套件中…"
            info = self._check(venv)
            if info is None:
                self.env.update(ok=False, label="無法執行 venv 的 Python")
                return
            if info["missing"]:
                if not install:
                    self.env.update(ok=False, label="缺少套件：" + "、".join(info["missing"][:4]) + "，按「建立 / 修復」")
                    return
                py = cc.venv_python(venv)
                if "torch" in info["missing"]:
                    idx = "https://download.pytorch.org/whl/cu126" if self.env.get("gpu") else "https://download.pytorch.org/whl/cpu"
                    self.env["label"] = "安裝 PyTorch 中 (約 2.6 GB)…"
                    self._run_stream([py, "-m", "pip", "install", "torch", "torchvision", "--index-url", idx] + cc.PIP_NET)
                pkgs = [p for m, p in cc.REQUIRED.items() if p and m in info["missing"]]
                if pkgs:
                    self.env["label"] = "安裝其他套件中…"
                    self._run_stream([py, "-m", "pip", "install"] + pkgs + cc.PIP_NET)
                info = self._check(venv) or info
                if info["missing"]:
                    self.env.update(ok=False, label="仍缺少：" + "、".join(info["missing"]))
                    return
            self.env.update(ok=True, torch=info.get("torch"), cuda=info.get("cuda"),
                            label=f"就緒 · torch {info.get('torch')} · {'CUDA GPU' if info.get('cuda') else '只有 CPU'}")
            self.log("環境就緒")
        finally:
            self.env["busy"] = False
            if self.job == "install":
                self.job = None

    # ---------- 工作佇列 (同一張顯示卡, 一次跑一個)
    def enqueue(self, kind, w, **kw):
        with self.lock:
            if any(q["wid"] == w["id"] for q in self.queue) or w.get("status") == "running":
                return False
            self.queue.append(dict(kind=kind, wid=w["id"], **kw))
            w.update(status="queued", progress=0, msg="排隊中", detail="", cancel=False)
            self._renumber()
            if not (self.worker and self.worker.is_alive()):
                self.worker = threading.Thread(target=self._worker_loop, daemon=True)
                self.worker.start()
        return True

    def _renumber(self):
        for i, q in enumerate(self.queue):
            w = self.work(q["wid"])
            if w:
                w["msg"] = f"排隊中（前面還有 {i + (1 if self.current else 0)} 個）"

    def _worker_loop(self):
        while True:
            with self.lock:
                if not self.queue or not self.env["ok"]:
                    self.job = None
                    return
                q = self.queue.pop(0)
                self.job = "run"
                self._renumber()
            w = self.work(q["wid"])
            if not w:
                continue
            try:
                if q["kind"] == "gen":
                    self.run_gen(w, q.get("then3d", False), q.get("init"))
                elif q["kind"] == "base":
                    self.run_base(w)
                else:
                    self.run_3d(w, q.get("restart", False))
            except Exception as e:
                w.update(status="error", msg=f"錯誤：{e}")
                self.log(f"錯誤: {e}")
            finally:
                self.current = None

    def stop(self):
        """停止目前的工作, 並取消所有排隊中的"""
        with self.lock:
            for q in self.queue:
                w = self.work(q["wid"])
                if w:
                    w.update(status="idle", msg="已取消")
            self.queue.clear()
            cur = self.work(self.current) if self.current else None
            if cur:
                cur["cancel"] = True
        p = self.proc
        if p and p.poll() is None:
            p.terminate()
            self.log("已要求停止…")

    def _on_line(self, w, phase):
        def on_line(line):
            if line.startswith(("PROGRESS ", "DETAIL ")):
                if "【下載】" in line:
                    w["dl"] = True
                if "重用" in line:
                    w["reuse"] = True
            if line.startswith("PROGRESS "):
                _, i, tot, msg = line.split(" ", 3)
                w.update(progress=max(2, int(int(i) / int(tot) * 100) - 8), msg=msg, detail="",
                         step_t0=time.time(), upd_t=time.time())
                self.log(f"[{phase} {i}/{tot}] {msg}")
                return True
            if line.startswith("ACTIVITY "):
                try:
                    w.update(act=json.loads(line[9:]), act_t=time.time())
                except ValueError:
                    pass
                return True
            if line.startswith("DETAIL "):
                w.update(upd_t=time.time(), detail=line[7:])
                if not re.match(r"DETAIL 【(AI 運算|計算)】第", line):  # 每一步、每一張的進度不寫進日誌
                    self.log("  · " + line[7:])
                return True
            if line.startswith("IMAGE "):  # 一張概念圖完成: 馬上顯示
                im = json.loads(line[6:])
                with self.lock:
                    w["images"].append(im)
                    if w.get("chosen") is None:
                        w["chosen"] = len(w["images"]) - 1
                if "score" in im:
                    self.log(f"  · 第 {im['index']} 張適合度 {im['score']}" + (f"（{'、'.join(im['notes'])}）" if im.get("notes") else ""))
                self.save()
                return True
            if line.startswith("RESULT "):
                r = json.loads(line[7:])
                if phase == "底座":
                    w["base"] = r
                elif phase == "概念圖":
                    w["subject"] = r.get("subject") or w.get("subject")
                    w["gen"] = {k: r.get(k) for k in ("prompt", "negative", "model", "steps", "size", "seed",
                                                      "device", "sec", "translated")}
                else:
                    w["result"] = r
                return True
            tail = w.setdefault("tail", [])  # 一般輸出: 失敗時從這裡找原因
            tail.append(line)
            del tail[:-60]
            return False
        return on_line

    def _begin(self, w, phase):
        self.current = w["id"]
        w.update(status="running", phase=phase, progress=1, msg="啟動中…", detail="啟動程式、載入套件…",
                 t0=time.time(), step_t0=time.time(), upd_t=time.time(), act=None, act_t=0, dl=False, reuse=False,
                 tail=[], fix="")

    def _end(self, w, code, ok_msg):
        if code == 0:
            w.update(status="done", progress=100, msg=ok_msg)
        elif w.get("cancel"):
            w.update(status="idle", progress=0, msg="已停止")
        else:
            why, fix = errors.explain(w.get("tail"))
            last = errors.last_error_line(w.get("tail"))
            w.update(status="error", msg=f"失敗：{why}" if why else f"失敗（exit {code}）：{last or '看執行日誌'}",
                     fix=fix or "按右下角「執行日誌」看詳細訊息；問題持續的話用「回報問題」打包日誌")
            self.log(f"!! 失敗：{why or last or code}" + (f"\n!! 建議：{fix}" if fix else ""))
        self.last_end = {"name": w.get("desc") or w["name"], "status": w["status"], "t": time.time()}
        return code == 0

    def run_gen(self, w, then3d, init=None):
        s = self.settings()
        why = self.check_licenses(gen=True, make3d=then3d)
        if why:
            w.update(status="error", msg=why)
            return
        venv = self.cfg["venv"]
        start = len(w["images"])
        self._begin(w, "概念圖")
        self.log(f"\n===== 產生概念圖：{w['desc'] or w['subject']} =====")
        cmd = [cc.venv_python(venv), "-u", cc.GEN_WORKER, "--out", w["dir"], "--name", w["name"],
               "--model", s["model"], "--steps", str(self.steps_for(s["model"])), "--size", str(s["size"]),
               "--count", str(s["count"]), "--style", w.get("style") or s["style"], "--device", s["device"],
               "--start-index", str(start + 1)]
        cmd += ["--prompt", w["subject"]] if w.get("subject") else ["--desc", w["desc"]]
        if init and os.path.isfile(init):  # 以這張為基礎變化
            cmd += ["--init-image", init, "--strength", str(s["strength"])]
        code = self._run_stream(cmd, env=cc.worker_env(venv), on_line=self._on_line(w, "概念圖"))
        ok = self._end(w, code, f"已產生 {len(w['images'])} 張概念圖" + ("" if then3d else "，選一張轉成 3D"))
        if ok:
            if start == 0 and w["name"] == "chibi" and w.get("subject"):
                self._rename(w, prompts.slug(w["subject"]))
            self.write_credits(w)
            if not w["dl"]:
                self.record(self._tkey("gen", s), self.est_gen(s)[0], time.time() - w["t0"])
            new = list(range(start, len(w["images"])))
            if s["auto_pick"] and new:  # 自動選這次產生的圖裡「適合度」最高的
                best = max(new, key=lambda i: w["images"][i].get("score", -1))
                if w["images"][best].get("score") is not None:
                    w["chosen"] = best
                    self._refresh_result(w)
        self.save()
        if ok and then3d and not w.get("cancel"):
            self.run_3d(w)

    def run_3d(self, w, restart=False):
        s = self.settings()
        why = self.check_licenses(gen=False, make3d=True)
        if why:
            w.update(status="error", msg=why)
            return
        venv = self.cfg["venv"]
        img = self.chosen_image(w)
        if not img:
            w.update(status="error", msg="還沒有選概念圖")
            return
        self._begin(w, "3D")
        w["result"] = None
        self.log(f"\n===== 轉成 3D：{os.path.basename(img)} =====")
        cmd = [cc.venv_python(venv), "-u", cc.WORKER_3D, img, "--out", w["dir"], "--height", str(s["height"]),
               "--colors", str(s["colors"]), "--thumb", "300"] + cc.PRESETS_3D[s["preset3d"]][2]
        if s["device"] == "cpu":
            cmd.append("--cpu")
        if restart:
            cmd.append("--restart")
        code = self._run_stream(cmd, env=cc.worker_env(venv), on_line=self._on_line(w, "3D"))
        ok = self._end(w, code if w.get("result") else (code or 1), "3D 模型完成")
        if ok:
            w["preset3d"] = s["preset3d"]
            w["base"] = None
            self.write_credits(w)
            if not w["dl"] and not w["reuse"]:
                self.record(self._tkey("3d", s), self.est_3d(s["preset3d"])[0], time.time() - w["t0"])
        else:
            self._refresh_result(w)
        self.save()

    # ---------- 檢查新版本 (只有設定了網址才連網; 只送 GET, 不帶使用者資料)
    def update_url(self):
        return (self.cfg.get("update_url") or cc.UPDATE_URL or "").strip()

    def check_update(self):
        url = self.update_url()
        if not url:
            self.update = {"state": "off"}
            return self.update
        if not url.lower().startswith(("https://", "http://")):
            self.update = {"state": "error", "msg": "網址要以 https:// 開頭"}
            return self.update
        self.update = {"state": "checking"}
        try:
            import urllib.request
            req = urllib.request.Request(url, headers={"User-Agent": f"{cc.APP_NAME}/{cc.VERSION}"})
            with urllib.request.urlopen(req, timeout=8) as r:
                info = json.loads(r.read(200_000).decode("utf-8-sig"))
            latest = str(info.get("version", ""))
            if not latest:
                raise ValueError("版本資訊裡沒有 version")
            new = cc.version_tuple(latest) > cc.version_tuple(cc.VERSION)
            dl = str(info.get("url", ""))
            self.update = {"state": "new" if new else "latest", "version": latest,
                           "url": dl if dl.lower().startswith(("https://", "http://")) else "",
                           "notes": str(info.get("notes", ""))[:2000], "checked": time.time()}
            self.log(f"檢查新版本：目前 {cc.VERSION}，最新 {latest}" + ("（有新版本）" if new else "（已是最新）"))
        except Exception as e:
            self.update = {"state": "error", "msg": f"檢查失敗：{e}"[:300]}
        return self.update

    # ---------- 首次啟動精靈
    def setup_info(self):
        """偵測硬體、硬碟空間、還要下載多少, 給出建議設定"""
        venv = self.cfg.get("venv", "")
        gpu = self.env.get("gpu") or ""
        m = re.search(r"(\d+)\s*MiB", gpu)
        vram = int(m.group(1)) / 1024 if m else 0
        cuda = bool(self.env.get("cuda")) if self.env["ok"] else bool(gpu)
        if not cuda:
            rec = {"model": "sd-turbo", "preset3d": "triposr", "device": "cpu",
                   "why": "沒有可用的 NVIDIA 顯示卡：用 CPU。生圖選最快的 SD Turbo，3D 用 TripoSR（混元在 CPU 上要一小時以上）"}
        elif vram >= 10:
            rec = {"model": "sdxl-turbo", "preset3d": "fine", "device": "auto",
                   "why": f"顯示卡 {vram:.0f} GB：可以用品質較好的 SDXL Turbo 和混元精細"}
        else:
            rec = {"model": "sd-turbo", "preset3d": "standard", "device": "auto",
                   "why": f"顯示卡 {vram:.0f} GB：生圖用 SD Turbo（快、省顯存），3D 用混元標準"}

        def present(repo):
            return bool(venv) and os.path.isdir(os.path.join(cc.hub_dir(venv), "models--" + repo.replace("/", "--"), "snapshots"))
        need = 0.0
        if not (venv and cc.cached(venv, cc.T2I[rec["model"]]["repo"], cc.T2I[rec["model"]]["check"])):
            need += cc.T2I[rec["model"]]["gb"]
        if rec["preset3d"] == "triposr":
            need += 0 if present("stabilityai/TripoSR") else 1.7
        else:
            need += 0 if present("tencent/Hunyuan3D-2mini") and present("tencent/Hunyuan3D-2") else 32
        need += 0 if present(cc.TRANSLATE["repo"]) else cc.TRANSLATE["gb"]

        def free(path):
            try:
                d = path
                while d and not os.path.exists(d):
                    d = os.path.dirname(d)
                return round(shutil.disk_usage(d or "C:\\").free / 1e9, 1)
            except OSError:
                return None
        return {"gpu": gpu or "沒有偵測到 NVIDIA 顯示卡", "vram": round(vram, 1), "cuda": cuda,
                "env_ok": self.env["ok"], "env_label": self.env["label"], "venv": venv,
                "free_venv": free(venv) if venv else None, "free_out": free(self.settings()["out"]),
                "need_gb": round(need, 1), "rec": rec,
                "rec_names": {"model": cc.T2I[rec["model"]]["name"], "preset3d": cc.PRESETS_3D[rec["preset3d"]][0]}}

    def finish_setup(self, b):
        if b.get("apply"):
            rec = self.setup_info()["rec"]
            self.set_settings({k: rec[k] for k in ("model", "preset3d", "device")})
        self.set_settings({k: b[k] for k in ("commercial", "region") if k in b})
        self.cfg["setup_done"] = cc.VERSION
        cc.save_cfg(self.cfg)

    # ---------- 縮小時的右下角小進度條 (mini.py)
    def set_visible(self, visible):
        self.hidden = not visible
        if visible:
            self.mini_dismissed = False
            return
        if self.mini_proc is None or self.mini_proc.poll() is not None:
            exe = sys.executable
            w = os.path.join(os.path.dirname(exe), "pythonw.exe")  # 不要跳出主控台視窗
            if os.path.isfile(w):
                exe = w
            self.mini_proc = subprocess.Popen([exe, os.path.join(HERE, "mini.py"), self.base_url], creationflags=NO_WINDOW)

    def mini_state(self):
        now = time.time()
        info = None
        with self.lock:
            w = self.work(self.current) if self.current else None
            if self.job == "run" and w:
                act, act_t = w.get("act"), w.get("act_t")
                warn, text = False, ""
                if not act_t or not act:
                    warn = now - w.get("t0", now) > 90
                    text = "⚠ 啟動很久還沒回報，可能卡住了" if warn else "啟動中：載入 PyTorch 等套件…"
                elif now - act_t > 20:
                    warn, text = True, f"⚠ {now - act_t:.0f} 秒沒有回應，可能卡住了"
                else:
                    busy = act.get("cores", 0) >= 0.05 or act.get("gpu", 0) >= 5
                    text = ("● 運作中" if busy else "○ 等待中") + f" · CPU {act.get('cpu', 0):.0f}%"
                    if "gpu" in act:
                        text += f" · GPU {act['gpu']:.0f}%"
                q = f"（佇列還有 {len(self.queue)} 個）" if self.queue else ""
                info = {"state": "running", "title": (w.get("desc") or w["name"])[:30], "pct": w.get("progress", 0),
                        "step": f"{w.get('phase', '')} · {w.get('msg', '')}{q}", "detail": w.get("detail", ""),
                        "act": text, "warn": warn, "elapsed": int(now - w.get("t0", now))}
            elif self.job == "install":
                info = {"state": "install", "title": "準備環境", "pct": None, "step": "安裝套件 / 下載模型",
                        "detail": self.env.get("label", ""), "act": "", "warn": False}
            elif self.last_end and now - self.last_end["t"] < 20:
                e = self.last_end
                word = {"done": "✓ 完成", "error": "✗ 失敗，回主視窗看原因"}.get(e["status"], "已停止")
                info = {"state": e["status"], "title": e["name"][:30], "pct": 100 if e["status"] == "done" else None,
                        "step": word, "detail": "點一下回到主視窗", "act": "", "warn": False}
        return dict(info or {}, show=bool(info) and self.hidden and not self.mini_dismissed)

    # ---------- 問題回報: 打包最近的日誌和環境資訊 (不含作品、使用者目錄換成 %USERPROFILE%)
    def report(self):
        os.makedirs(REPORT_DIR, exist_ok=True)
        dst = os.path.join(REPORT_DIR, time.strftime("chibi3d_report_%Y%m%d-%H%M%S.zip"))
        info = {"app": cc.APP_NAME, "version": cc.VERSION, "python": sys.version, "env": self.env,
                "settings": {k: v for k, v in self.settings().items() if k != "out"},
                "timing": self.cfg.get("timing"), "works": len(self.works),
                "errors": [{"msg": w.get("msg"), "phase": w.get("phase")} for w in self.works if w.get("status") == "error"]}
        with zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("info.json", redact(json.dumps(info, ensure_ascii=False, indent=1, default=str)))
            logs = sorted(glob.glob(os.path.join(LOG_DIR, "*.log")))[-3:]
            for f in logs:
                with open(f, encoding="utf-8", errors="replace") as fh:
                    z.writestr(os.path.basename(f), redact(fh.read()))
        self.log(f"已建立問題回報：{dst}")
        return dst

    def run_base(self, w):
        """3D 後處理: 加底座 (core/addbase.py, 讀 img2print 的快取, 幾十秒)"""
        s = self.settings()
        img = self.chosen_image(w)
        if not img or not w.get("result"):
            w.update(status="error", msg="要先轉成 3D 才能加底座")
            return
        self._begin(w, "底座")
        self.log(f"\n===== 加底座 / 掛環：{os.path.basename(img)} =====")
        cmd = [cc.venv_python(self.cfg["venv"]), "-u", cc.BASE_WORKER, img, "--shape", s["base_shape"],
               "--height", str(s["base_height"])] + (["--loop"] if s["loop"] else [])
        if s["base_shape"] == "none" and not s["loop"]:
            w.update(status="error", msg="沒有選任何加工", fix="右邊「底座形狀」選圓形或方形，或勾選「鑰匙圈掛環」")
            return
        code = self._run_stream(cmd, env=cc.worker_env(self.cfg["venv"]), on_line=self._on_line(w, "底座"))
        self._end(w, code if w.get("base") else (code or 1), "加工完成（另存成 _底座 / _掛環 檔案，原本的不變）")
        self.save()

    # ---------- 給介面的狀態
    _sel = None  # 介面目前選中的作品 (只替它算列印估算)

    def state(self, since=0, sel=None):
        self._sel = sel
        now = time.time()
        s = self.settings()
        venv = self.cfg.get("venv", "")
        with self.lock:
            works = []
            for w in reversed(self.works):
                run = w.get("status") == "running"
                r = w.get("result") or {}
                works.append({
                    "id": w["id"], "name": w["name"], "dir": w["dir"], "desc": w.get("desc", ""), "fav": bool(w.get("fav")),
                    "subject": w.get("subject", ""), "style": w.get("style"), "created": w.get("created"),
                    "images": [im["path"] for im in w.get("images") or []],
                    "scores": [im.get("score") for im in w.get("images") or []],
                    "notes": [im.get("notes") or [] for im in w.get("images") or []],
                    "chosen": w.get("chosen"), "gen": w.get("gen"), "status": w.get("status", "idle"),
                    "phase": w.get("phase", ""), "progress": w.get("progress", 0), "msg": w.get("msg", ""),
                    "fix": w.get("fix", "") if w.get("status") == "error" else "",
                    "detail": w.get("detail", "") if run else "",
                    "elapsed": int(now - w["t0"]) if run and w.get("t0") else 0,
                    "step_elapsed": int(now - w["step_t0"]) if run and w.get("step_t0") else 0,
                    "act": w.get("act") if run else None,
                    "act_age": int(now - w["act_t"]) if run and w.get("act_t") else None,
                    "upd_age": int(now - w.get("upd_t", now)) if run else 0,
                    "from": [im.get("from") for im in w.get("images") or []],
                    "estimate": self.print_estimate(w) if r and w["id"] == self._sel else None,
                    "base": w.get("base") if w.get("base") and os.path.isfile(w["base"].get("glb_ams") or "") else None,
                    "estimate_base": self.print_estimate(w, True) if w.get("base") and w["id"] == self._sel else None,
                    "result": {k: r.get(k) for k in ("stl", "3mf", "3mf_raw", "size_mm", "faces", "watertight",
                                                     "palette", "share", "glb_full", "glb_ams")} if r else None,
                })
            dev = self.device()
            tm = self.cfg.get("timing") or {}

            def lic(key):
                ok, why = self.license_ok(key)
                c = licensing.COMPONENTS[key]
                return {"ok": ok, "why": why, "label": licensing.COMMERCIAL_LABEL[c["commercial"]], "level": c["commercial"]}

            return {
                "app": {"name": cc.APP_NAME, "version": cc.VERSION},
                "env": dict(self.env), "job": self.job, "current": self.current, "queue": len(self.queue),
                "works": works, "settings": s, "steps": self.steps_for(s["model"]),
                "models": [dict({"key": k, "name": m["name"], "desc": m["desc"], "gb": m["gb"], "steps": m["steps"],
                                 "sizes": m["sizes"], "license": m["license"],
                                 "cached": bool(venv) and cc.cached(venv, m["repo"], m["check"])}, lic=lic(k))
                           for k, m in cc.T2I.items()],
                "translate_cached": bool(venv) and cc.cached(venv, cc.TRANSLATE["repo"], cc.TRANSLATE["check"]),
                "styles": [{"key": k, "name": v[0]} for k, v in prompts.STYLES.items()],
                "themes": [{"key": k, "name": v["name"]} for k, v in prompts.THEMES.items()],
                "presets3d": [{"key": k, "name": v[0], "desc": v[1], "sec": self.est_3d(k)[1],
                               "lic": lic(licensing.PRESET_COMPONENT[k])} for k, v in cc.PRESETS_3D.items()],
                "est": {"gen": self.est_gen(s)[1], "3d": self.est_3d()[1], "device": dev,
                        "tuned": any(self._tkey(k) in tm for k in ("gen", "3d"))},
                "licenses": licensing.summary(s["region"], s["commercial"]), "regions": licensing.REGIONS,
                "setup": None if self.cfg.get("setup_done") else self.setup_info(),
                "history": self.cfg.get("history") or [],
                "update": dict(self.update, current=cc.VERSION, url_set=self.update_url()),
                "log": self.log_lines[since:], "log_total": len(self.log_lines),
            }


S = Studio()


# ---------------------------------------------------------------- 對話框 (另開行程, 不卡住服務)
def choose_dir(initial=""):
    script = ("import json, tkinter as tk\nfrom tkinter import filedialog\n"
              "r = tk.Tk(); r.withdraw(); r.attributes('-topmost', True)\n"
              f"p = filedialog.askdirectory(initialdir={initial!r} or None, title='選擇資料夾')\n"
              "print(json.dumps(p or ''))\n")
    try:
        out = subprocess.run([cc.base_python(), "-c", script], capture_output=True, text=True, encoding="utf-8",
                             creationflags=NO_WINDOW, timeout=600)
        return json.loads(out.stdout.strip() or '""')
    except Exception:
        return ""


# ---------------------------------------------------------------- HTTP
def allowed_file(path):
    """/file 只給看: 作品資料夾、imgTo3d 的預覽資料夾 (不讓網頁讀任意檔案)"""
    path = os.path.normcase(os.path.abspath(path))
    roots = [cc.PREVIEW_DIR_3D] + [w["dir"] for w in S.works]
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
        if u.path == "/api/mini":
            return self._json(S.mini_state())
        if u.path == "/api/state":
            return self._json(S.state(int(q.get("since", ["0"])[0]), q.get("sel", [None])[0]))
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
        if p == "/api/update":  # 設定版本資訊網址並檢查 (url 沒給 = 用目前的設定)
            if "url" in b:
                S.cfg["update_url"] = str(b.get("url") or "").strip()
                cc.save_cfg(S.cfg)
            return self._json(S.check_update())
        if p == "/api/open_url":  # 用瀏覽器開下載頁 (只允許 http/https)
            url = str(b.get("url") or "")
            if url.lower().startswith(("https://", "http://")):
                os.startfile(url)
            return self._json({"ok": True})
        if p == "/api/setup":  # 首次啟動精靈: 套用建議設定 / 商用與地區
            S.finish_setup(b)
            return self._json({"ok": True})
        if p == "/api/visible":  # 網頁回報主視窗看得見 / 縮小了
            S.set_visible(bool(b.get("visible", True)))
            return self._json({"ok": True})
        if p == "/api/mini_dismiss":
            S.mini_dismissed = True
            return self._json({"ok": True})
        if p == "/api/report":
            dst = S.report()
            subprocess.Popen(["explorer", "/select,", dst], creationflags=NO_WINDOW)
            return self._json({"ok": True, "path": dst})
        if p == "/api/random":
            return self._json(prompts.random_character(theme=S.settings()["theme"]))
        if p in ("/api/generate", "/api/batch", "/api/more", "/api/variant", "/api/make3d"):
            if not S.env["ok"]:
                return self._json({"ok": False, "error": "環境還沒準備好"})
            why = S.check_licenses(gen=p != "/api/make3d", make3d=p == "/api/make3d" or bool(b.get("then3d")))
            if why:
                return self._json({"ok": False, "error": why})
        if p == "/api/generate":  # 新作品: 描述 (或隨機) -> 概念圖 (-> 3D); 忙的話排隊
            desc, subject = (b.get("desc") or "").strip(), (b.get("subject") or "").strip()
            if not desc and not subject:
                r = prompts.random_character(theme=S.settings()["theme"])
                desc, subject = r["zh"], r["en"]
            if (b.get("desc") or "").strip():
                S.add_history(desc)
            w = S.new_work(desc, subject, b.get("style") or S.settings()["style"])
            S.enqueue("gen", w, then3d=bool(b.get("then3d")))
            return self._json({"ok": True, "id": w["id"]})
        if p == "/api/batch":  # 一次隨機 N 個角色 (不重複), 依序排隊
            n = max(1, min(20, int(b.get("n") or 3)))
            seen, ids = set(), []
            while len(ids) < n:
                r = prompts.random_character(theme=S.settings()["theme"])
                if r["en"] in seen:
                    continue
                seen.add(r["en"])
                w = S.new_work(r["zh"], r["en"], S.settings()["style"])
                S.enqueue("gen", w, then3d=bool(b.get("then3d")))
                ids.append(w["id"])
            return self._json({"ok": True, "ids": ids})
        if p == "/api/variant":  # 以某張概念圖為基礎變化 (img2img), 加到同一個作品
            w = S.work(b.get("id"))
            i = int(b.get("index", -1))
            if not w or not (0 <= i < len(w["images"])):
                return self._json({"ok": False, "error": "找不到這張概念圖"})
            ok = S.enqueue("gen", w, then3d=False, init=w["images"][i]["path"])
            return self._json({"ok": ok, "error": "" if ok else "這個作品已經在佇列裡"})
        if p == "/api/more":  # 同一個作品再產生幾張
            w = S.work(b.get("id"))
            return self._json({"ok": bool(w) and S.enqueue("gen", w, then3d=False)})
        if p == "/api/addbase":
            w = S.work(b.get("id"))
            if not S.env["ok"]:
                return self._json({"ok": False, "error": "環境還沒準備好"})
            ok = bool(w and w.get("result")) and S.enqueue("base", w)
            return self._json({"ok": ok, "error": "" if ok else "要先轉成 3D，或這個作品已經在佇列裡"})
        if p == "/api/make3d":
            w = S.work(b.get("id"))
            return self._json({"ok": bool(w) and S.enqueue("3d", w, restart=bool(b.get("restart")))})
        if p == "/api/fav":  # 收藏 / 取消收藏
            w = S.work(b.get("id"))
            if w:
                w["fav"] = not w.get("fav")
                S.save()
            return self._json({"ok": bool(w), "fav": bool(w and w.get("fav"))})
        if p == "/api/choose":
            w = S.work(b.get("id"))
            if w and w.get("status") != "running":
                if w.get("chosen") != int(b.get("index", 0)):
                    w["base"] = None
                w["chosen"] = int(b.get("index", 0))
                S._refresh_result(w)
                S.save()
            return self._json({"ok": bool(w)})
        if p == "/api/stop":
            S.stop()
            return self._json({"ok": True})
        if p == "/api/remove":
            ok, why = S.remove(b.get("id"), bool(b.get("delete_files")))
            return self._json({"ok": ok, "error": why})
        if p == "/api/export":
            dst = S.export(b.get("id"))
            if dst:
                subprocess.Popen(["explorer", "/select,", dst], creationflags=NO_WINDOW)
            return self._json({"ok": bool(dst), "path": dst, "error": "" if dst else "這個作品還沒有 3D 模型"})
        if p == "/api/choose_out":
            d = choose_dir(S.settings()["out"])
            if d:
                S.set_settings({"out": os.path.normpath(d)})
            return self._json({"out": S.settings()["out"]})
        if p == "/api/choose_venv":
            d = choose_dir(r"D:\pyvenv" if os.path.isdir(r"D:\pyvenv") else "")
            if d:
                S.cfg["venv"] = os.path.normpath(d)
                cc.save_cfg(S.cfg)
                threading.Thread(target=S.ensure_env, args=(False,), daemon=True).start()
            return self._json({"venv": S.cfg.get("venv", "")})
        if p == "/api/install":
            threading.Thread(target=S.ensure_env, args=(True,), daemon=True).start()
            return self._json({"ok": True})
        if p == "/api/open":
            path = b.get("path", "")
            if path and os.path.exists(path):
                os.startfile(path if os.path.isdir(path) else os.path.dirname(path))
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


def main():
    S.env["gpu"] = cc.detect_nvidia()
    threading.Thread(target=S.ensure_env, args=(False,), daemon=True).start()
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    srv = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{port}/"
    S.base_url = url.rstrip("/")
    clean_old_logs()
    S.log(f"{cc.APP_NAME} {cc.VERSION} 啟動")
    threading.Thread(target=S.check_update, daemon=True).start()
    no_window = "--no-window" in sys.argv  # 測試用: 只開服務
    if "--print-url" in sys.argv:
        print(url, flush=True)
    proc = None
    if not no_window:
        edge = find_edge()
        if edge:
            prof = os.path.join(cc.LOCAL_DIR, "edge-profile")
            g = cc.restored_geometry(0.8)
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
        if proc is not None and proc.poll() is not None and time.time() - S.last_ping > 6:
            break
        if time.time() - S.last_ping > 20 and not no_window:
            break
    S.stop()
    os._exit(0)


if __name__ == "__main__":
    main()
