"""
Chibi3D Studio — 用文字描述或隨機產生 Q 版角色, 再轉成 3D 列印模型。

架構 (和 imgTo3d/web_app 相同):
  - 本程式: 本機小型服務 (只用 Python 標準函式庫, 系統 Python 直接執行), 負責 venv 檢查/安裝、工作佇列、
    呼叫轉換程式。網頁直接呼叫本檔案下半部 @app.expose 標記的函式 (core/webrpc.py 處理連線),
    轉換程式用 core/worker.py 的 run_worker 執行 (處理子程序的進度回報)。
  - 介面: web/ (HTML + CSS + JS, 3D 預覽用 Three.js), 用 Edge 的 App 模式開成獨立視窗。
  - 轉換程式 (在 venv 裡執行, stdout 逐行回報):
      ../core/chibi_gen.py              文字 -> Q 版概念圖 (含適合度評分)
      ../../imgTo3d/core/img2print.py   概念圖 -> STL / 3MF (直接用 imgTo3d 的核心)
"""
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import uuid
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
WEB = os.path.join(HERE, "web")
CORE_DIR = os.path.normpath(os.path.join(HERE, "..", "core"))
sys.path.insert(0, CORE_DIR)
import chibi_common as cc  # noqa: E402
import licensing  # noqa: E402
import printest  # noqa: E402
import prompts  # noqa: E402
import progress_state  # noqa: E402  imgTo3d/core (chibi_common 已把路徑加進 sys.path)
import webrpc  # noqa: E402  網頁 <-> Python 的連線 (網頁呼叫下面 @app.expose 的函式)
import worker  # noqa: E402  Python <-> AI 子程序的連線 (run_worker)
from webrpc import RpcError  # noqa: E402

NO_WINDOW = cc.NO_WINDOW
WORK_KEYS = ("id", "name", "dir", "desc", "subject", "style", "created", "images", "chosen", "gen", "preset3d", "base", "fav",
             "src3d")
WORK_DIR_RE = re.compile(r"^\d{8}-\d{6}_[a-z0-9_]+$")  # 本程式建立的作品資料夾 (刪除檔案前檢查)
LOG_DIR = os.path.join(cc.LOCAL_DIR, "logs")  # 每天一個日誌檔, 留 14 天
REPORT_DIR = os.path.join(cc.LOCAL_DIR, "reports")


def redact(text):
    """問題回報不帶個人資料: 使用者目錄換成 %USERPROFILE%, Hugging Face token 遮掉"""
    home = os.path.expanduser("~")
    for h in {home, home.replace("\\", "/"), home.lower()}:
        text = text.replace(h, "%USERPROFILE%")
    return re.sub(r"hf_[A-Za-z0-9]{8,}", "hf_***", text)


def hf_token_path(venv):
    """Hugging Face token 檔: worker 的 HF_HOME (<venv>/models/huggingface) 下的 token。
    gradio_client / huggingface_hub 會自動讀, 兩個分頁 (AI 生圖、圖片 → 3D) 共用; 不放命令列、不寫日誌"""
    return os.path.join(os.path.abspath(venv), "models", "huggingface", "token") if venv else ""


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
            "theme": p.get("theme", "all"), "loop": p.get("loop", False), "head": p.get("head", "auto"),
            "printable": p.get("printable", True), "clean3d": p.get("clean3d", True),
            "animal": p.get("animal", "natural"), "trellis_ok": p.get("trellis_ok", False),
            "commercial": p.get("commercial", False), "region": p.get("region", "TW"),
            "out": self.cfg.get("out", "") or cc.DEFAULT_OUT,
        }

    def set_settings(self, s):
        with self.lock:
            p = self.cfg.setdefault("params", {})
            for k in ("model", "size", "count", "style", "device", "preset3d", "height", "colors",
                      "auto_pick", "batch", "commercial", "region", "infill", "material", "price", "strength",
                      "base_shape", "base_height", "theme", "loop", "head", "printable", "clean3d", "animal",
                  "trellis_ok"):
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

    def image_3d(self, w):
        """真正拿去轉 3D 的圖: 選中那張整理過 (prep3d) 就是 *_clean.png, 不然就是原圖"""
        img = self.chosen_image(w)
        s3 = w.get("src3d") or {}
        if img and s3.get("from") == img and s3.get("path") and os.path.isfile(s3["path"]):
            return s3["path"]
        return img

    def _refresh_result(self, w):
        """選中那張圖的 3D 結果 (img2print 存在預覽資料夾的 *_result.json)"""
        p = self.image_3d(w)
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
            srcs = [im["path"] for im in w.get("images") or []]
            srcs += [os.path.splitext(p)[0] + "_clean.png" for p in srcs]  # 轉 3D 前整理過的圖也有自己的預覽快取
            for src in srcs:
                for f in glob.glob(os.path.join(progress_state.preview_dir(), progress_state.name_key(src) + "_*")):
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

    def _run_job(self, w, phase, cmd, quiet=False):
        """跑一個 AI 子程序 (core/worker.run_worker), 進度寫進作品狀態。成功回傳它的結果, 失敗或停止回傳 None。
        quiet: 只是前置步驟 (例如轉 3D 前的整理), 成功時不通知「工作完成」"""
        self.current = w["id"]
        w.update(status="running", phase=phase, progress=1, msg="啟動中…", detail="啟動程式、載入套件…",
                 t0=time.time(), step_t0=time.time(), upd_t=time.time(), act=None, act_t=0, dl=False, reuse=False,
                 fix="")

        def on_step(i, total, msg):
            w.update(progress=max(2, int(i / total * 100) - 8), msg=msg, detail="", step_t0=time.time(), upd_t=time.time())
            if "重用" in msg:
                w["reuse"] = True
            self.log(f"[{phase} {i}/{total}] {msg}")

        def on_detail(msg):
            w.update(upd_t=time.time(), detail=msg)
            if "【下載】" in msg:
                w["dl"] = True
            if "重用" in msg:
                w["reuse"] = True
            if not re.match(r"【(AI 運算|計算)】第", msg):  # 每一步、每一張的進度不寫進日誌
                self.log("  · " + msg)

        def on_activity(act):
            w.update(act=act, act_t=time.time())

        def on_image(im):  # 一張概念圖完成: 馬上顯示
            with self.lock:
                w["images"].append(im)
                if w.get("chosen") is None:
                    w["chosen"] = len(w["images"]) - 1
            if "score" in im:
                self.log(f"  · 第 {im['index']} 張適合度 {im['score']}" + (f"（{'、'.join(im['notes'])}）" if im.get("notes") else ""))
            self.save()

        def on_start(proc):
            self.proc = proc

        self.log("> " + " ".join(f'"{c}"' if " " in c else c for c in cmd))
        try:
            result = worker.run_worker(cmd, env=cc.worker_env(self.cfg["venv"]), on_step=on_step, on_detail=on_detail,
                                       on_activity=on_activity, on_image=on_image, on_output=self.log,
                                       on_start=on_start, stopped=lambda: bool(w.get("cancel")))
            w.update(status="done", progress=100)
        except worker.WorkerError as e:
            result = None
            if e.stopped:
                w.update(status="idle", progress=0, msg="已停止")
            else:
                w.update(status="error", msg=f"失敗：{e.why}" if e.why else f"失敗（exit {e.code}）：{e.last or '看執行日誌'}",
                         fix=e.fix or "按右下角「執行日誌」看詳細訊息；問題持續的話用「回報問題」打包日誌")
                self.log(f"!! 失敗：{e}" + (f"\n!! 建議：{e.fix}" if e.fix else ""))
        finally:
            self.proc = None
        if quiet and w["status"] != "idle":  # 前置步驟: 成功或失敗 (失敗會改用原圖繼續) 都不通知; 按停止才通知
            return result
        self.last_end = {"name": w.get("desc") or w["name"], "status": w["status"], "t": time.time()}
        self.emit("job_done", {"id": w["id"], "phase": phase, "status": w["status"], "name": w.get("desc") or w["name"]})
        return result

    def emit(self, event, data):
        """推送事件給網頁 (main() 啟動時換成 webrpc 的 app.emit)"""

    def run_gen(self, w, then3d, init=None):
        s = self.settings()
        why = self.check_licenses(gen=True, make3d=then3d)
        if why:
            w.update(status="error", msg=why)
            return
        start = len(w["images"])
        self.log(f"\n===== 產生概念圖：{w['desc'] or w['subject']} =====")
        cmd = [cc.venv_python(self.cfg["venv"]), "-u", cc.GEN_WORKER, "--out", w["dir"], "--name", w["name"],
               "--model", s["model"], "--steps", str(self.steps_for(s["model"])), "--size", str(s["size"]),
               "--count", str(s["count"]), "--style", w.get("style") or s["style"], "--head", s["head"], "--animal", s["animal"],
               "--device", s["device"]] + ([] if s["printable"] else ["--no-printable"]) + [
               "--start-index", str(start + 1)]
        cmd += ["--prompt", w["subject"]] if w.get("subject") else ["--desc", w["desc"]]
        if init and os.path.isfile(init):  # 以這張為基礎變化
            cmd += ["--init-image", init, "--strength", str(s["strength"])]
        r = self._run_job(w, "概念圖", cmd)
        if r:
            w["subject"] = r.get("subject") or w.get("subject")
            w["gen"] = {k: r.get(k) for k in ("prompt", "negative", "model", "steps", "size", "seed", "device", "sec",
                                              "translated", "head", "printable", "tokens", "token_limit", "dropped")}
            w["msg"] = f"已產生 {len(w['images'])} 張概念圖" + ("" if then3d else "，選一張轉成 3D")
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
        if r and then3d and not w.get("cancel"):
            self.run_3d(w)

    def run_3d(self, w, restart=False):
        s = self.settings()
        why = self.check_licenses(gen=False, make3d=True)
        if why:
            w.update(status="error", msg=why)
            return
        img = self.chosen_image(w)
        if not img:
            w.update(status="error", msg="還沒有選概念圖")
            return
        w["result"] = None
        self.log(f"\n===== 轉成 3D：{os.path.basename(img)} =====")
        src = img
        if s["clean3d"]:  # 先整理概念圖: 拿掉旁邊多的角色和雜物、主角置中 (幾秒)
            pr = self._run_job(w, "整理", [cc.venv_python(self.cfg["venv"]), "-u", cc.PREP_WORKER, img], quiet=True)
            if pr and os.path.isfile(pr.get("path", "")):
                src = pr["path"]
            elif w.get("status") == "idle":  # 按了停止
                self.save()
                return
            else:
                self.log("  · 整理概念圖失敗，改用原圖轉 3D")
        w["src3d"] = {"from": img, "path": src} if src != img else None
        cmd = [cc.venv_python(self.cfg["venv"]), "-u", cc.WORKER_3D, src, "--out", w["dir"], "--height",
               str(s["height"]), "--colors", str(s["colors"]), "--thumb", "300"] + cc.PRESETS_3D[s["preset3d"]][2]
        if s["device"] == "cpu":
            cmd.append("--cpu")
        if restart:
            cmd.append("--restart")
        r = self._run_job(w, "3D", cmd)
        if r:
            w.update(result=r, msg="3D 模型完成", preset3d=s["preset3d"], base=None)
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
        """3D 後處理: 加底座 / 掛環 (core/addbase.py, 讀 img2print 的快取, 幾十秒)"""
        s = self.settings()
        img = self.image_3d(w)  # img2print 的快取是用「真正轉 3D 的那張圖」命名的
        if not img or not w.get("result"):
            w.update(status="error", msg="要先轉成 3D 才能加底座")
            return
        if s["base_shape"] == "none" and not s["loop"]:
            w.update(status="error", msg="沒有選任何加工", fix="右邊「底座形狀」選圓形或方形，或勾選「鑰匙圈掛環」")
            return
        self.log(f"\n===== 加底座 / 掛環：{os.path.basename(img)} =====")
        cmd = [cc.venv_python(self.cfg["venv"]), "-u", cc.BASE_WORKER, img, "--shape", s["base_shape"],
               "--height", str(s["base_height"])] + (["--loop"] if s["loop"] else [])
        r = self._run_job(w, "底座", cmd)
        if r:
            w.update(base=r, msg="加工完成（另存成 _底座 / _掛環 檔案，原本的不變）")
        self.save()

    # ---------- 給介面的狀態
    _sel = None  # 介面目前選中的作品 (只替它算列印估算)

    def state(self, since=0, sel=None):
        # 沒指定選中的作品 = 最新的那個 (和介面的預設一樣), 第一次畫面就有列印估算
        self._sel = sel or (self.works[-1]["id"] if self.works else None)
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
                "hf_token_set": bool(venv) and os.path.isfile(hf_token_path(venv)),
                "works": works, "settings": s, "steps": self.steps_for(s["model"]),
                "models": [dict({"key": k, "name": m["name"], "desc": m["desc"], "gb": m["gb"], "steps": m["steps"],
                                 "sizes": m["sizes"], "license": m["license"],
                                 "cached": bool(venv) and cc.cached(venv, m["repo"], m["check"])}, lic=lic(k))
                           for k, m in cc.T2I.items()],
                "translate_cached": bool(venv) and cc.cached(venv, cc.TRANSLATE["repo"], cc.TRANSLATE["check"]),
                "styles": [{"key": k, "name": v[0]} for k, v in prompts.STYLES.items()],
                "heads": [{"key": k, "name": v[0]} for k, v in prompts.HEADS.items()],
                "animals": [{"key": k, "name": v[0]} for k, v in prompts.ANIMAL_STYLES.items()],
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


# ---------------------------------------------------------------- 給網頁呼叫的函式
# 每個函式在 web/api.js 都有一個同樣意思的 JS 函式 (例如 make_model <-> makeModel)。
# 出錯就 raise RpcError("給使用者看的話"), 網頁端會變成例外。
app = webrpc.WebApp(WEB, log=S.log)
# 「網頁還活著」: 只算主視窗的請求。迷你進度視窗每秒也會來問進度, 算進去的話
# 主視窗關掉後只要迷你視窗還在, 本程式就永遠不會結束 (背景一直跑, 卻看不到視窗)
MINI_CALLS = ("/rpc/get_mini_state", "/rpc/dismiss_mini")
app.on_request = lambda path="": None if path in MINI_CALLS else setattr(S, "last_ping", time.time())
app.file_route("/file", allowed_file)
S.emit = app.emit  # Studio 做完工作時通知網頁 (job_done 事件)


def _work(work_id):
    w = S.work(work_id)
    if not w:
        raise RpcError("找不到這個作品（可能已經被移除）")
    return w


def _ready(gen=True, make3d=False):
    """環境就緒、模型授權符合, 才能開始 AI 工作"""
    if not S.env["ok"]:
        raise RpcError("環境還沒準備好（右下角「環境設定」）")
    why = S.check_licenses(gen=gen, make3d=make3d)
    if why:
        raise RpcError(why)


def _enqueue(kind, w, **kw):
    if not S.enqueue(kind, w, **kw):
        raise RpcError("這個作品已經在佇列裡")


# ---------- 狀態
@app.expose
def get_state(since: int = 0, selected: str = None) -> dict:
    """全部狀態 (網頁每秒呼叫一次): 作品、進度、設定、模型、預估、新的日誌行"""
    return S.state(int(since or 0), selected)


@app.expose
def get_mini_state() -> dict:
    """右下角小進度條要顯示的內容"""
    return S.mini_state()


@app.expose
def save_settings(changes: dict) -> None:
    """儲存設定 (只改有給的欄位)"""
    S.set_settings(changes)


# ---------- 產生
@app.expose
def random_character() -> dict:
    """依目前的主題隨機一個角色: {"zh": 中文描述, "en": 英文描述}"""
    return prompts.random_character(theme=S.settings()["theme"], animal=S.settings()["animal"])


@app.expose
def face_hint(desc: str = "", subject: str = "") -> str:
    """描述裡認得出的動物 (會用牠的臉型), 介面提示用; 沒有就回傳空字串"""
    return prompts.face_hint(desc, subject)


@app.expose
def generate(desc: str = "", subject: str = "", style: str = None, then3d: bool = False) -> str:
    """新作品: 描述 (中英文) 或英文提示詞 -> 概念圖 (then3d: 接著自動轉 3D)。都空白 = 隨機。回傳作品 id"""
    _ready(gen=True, make3d=then3d)
    desc, subject = (desc or "").strip(), (subject or "").strip()
    if desc:
        S.add_history(desc)
    if not desc and not subject:
        r = prompts.random_character(theme=S.settings()["theme"], animal=S.settings()["animal"])
        desc, subject = r["zh"], r["en"]
    w = S.new_work(desc, subject, style or S.settings()["style"])
    _enqueue("gen", w, then3d=bool(then3d))
    return w["id"]


@app.expose
def generate_batch(count: int = 3, then3d: bool = True) -> list:
    """一次排入 count 個不重複的隨機角色。回傳作品 id 清單"""
    _ready(gen=True, make3d=then3d)
    count = max(1, min(20, int(count)))
    seen, ids = set(), []
    while len(ids) < count:
        r = prompts.random_character(theme=S.settings()["theme"], animal=S.settings()["animal"])
        if r["en"] in seen:
            continue
        seen.add(r["en"])
        w = S.new_work(r["zh"], r["en"], S.settings()["style"])
        _enqueue("gen", w, then3d=bool(then3d))
        ids.append(w["id"])
    return ids


@app.expose
def generate_more(work_id: str) -> None:
    """同一個作品、同一個提示詞, 再產生幾張"""
    _ready()
    _enqueue("gen", _work(work_id), then3d=False)


@app.expose
def generate_variant(work_id: str, index: int) -> None:
    """以第 index 張概念圖為基礎變化 (img2img), 加到同一個作品"""
    _ready()
    w = _work(work_id)
    if not 0 <= int(index) < len(w["images"]):
        raise RpcError("找不到這張概念圖")
    _enqueue("gen", w, then3d=False, init=w["images"][int(index)]["path"])


@app.expose
def choose_image(work_id: str, index: int) -> None:
    """選擇要轉 3D 的那張概念圖"""
    w = _work(work_id)
    if w.get("status") == "running":
        raise RpcError("這個作品正在處理中，等一下再換")
    if w.get("chosen") != int(index):
        w["base"] = None  # 換了圖, 舊的底座不再對應
    w["chosen"] = int(index)
    S._refresh_result(w)
    S.save()


# ---------- 3D
@app.expose
def make_model(work_id: str, restart: bool = False) -> None:
    """把選中的概念圖轉成 3D 列印模型 (restart: 不重用上次的去背 / 形狀 / 貼圖)"""
    _ready(gen=False, make3d=True)
    _enqueue("3d", _work(work_id), restart=bool(restart))


@app.expose
def add_base(work_id: str) -> None:
    """依設定加底座 / 鑰匙圈掛環 (另存新檔)"""
    _ready(gen=False)
    w = _work(work_id)
    if not w.get("result"):
        raise RpcError("要先轉成 3D 才能加底座")
    _enqueue("base", w)


@app.expose
def stop_all() -> None:
    """停止目前的工作, 並取消排隊中的"""
    S.stop()


# ---------- 作品管理
@app.expose
def toggle_favorite(work_id: str) -> bool:
    """收藏 / 取消收藏, 回傳新的狀態"""
    w = _work(work_id)
    w["fav"] = not w.get("fav")
    S.save()
    return w["fav"]


@app.expose
def remove_work(work_id: str, delete_files: bool = False) -> None:
    """從清單移除 (delete_files: 連資料夾和 3D 預覽一起刪)"""
    ok, why = S.remove(work_id, bool(delete_files))
    if not ok:
        raise RpcError(why)


@app.expose
def export_work(work_id: str) -> str:
    """匯出作品包 zip, 在檔案總管選取它; 回傳 zip 路徑"""
    dst = S.export(work_id)
    if not dst:
        raise RpcError("這個作品還沒有 3D 模型")
    subprocess.Popen(["explorer", "/select,", dst], creationflags=NO_WINDOW)
    return dst


@app.expose
def open_folder(path: str) -> None:
    """在檔案總管開啟檔案所在的資料夾"""
    if path and os.path.exists(path):
        os.startfile(path if os.path.isdir(path) else os.path.dirname(path))


@app.expose
def open_url(url: str) -> None:
    """用瀏覽器開網址 (只允許 http / https)"""
    if str(url).lower().startswith(("https://", "http://")):
        os.startfile(url)


# ---------- 環境與設定
TRELLIS_SPACE_URL = "https://huggingface.co/spaces/trellis-community/TRELLIS"


def downloads_dir():
    """Windows 的「下載」資料夾 (使用者可能搬到別的磁碟: 查已知資料夾, 查不到用 ~/Downloads)"""
    try:
        import ctypes
        guid = ctypes.c_byte * 16
        g = guid(*uuid.UUID("{374DE290-123F-4565-9164-39C4925E467B}").bytes_le)  # FOLDERID_Downloads
        p = ctypes.c_wchar_p()
        if ctypes.windll.shell32.SHGetKnownFolderPath(ctypes.byref(g), 0, None, ctypes.byref(p)) == 0:
            d = p.value
            ctypes.windll.ole32.CoTaskMemFree(p)
            if d and os.path.isdir(d):
                return d
    except Exception:
        pass
    return os.path.join(os.path.expanduser("~"), "Downloads")


@app.expose
def newest_download_model(hours: float = 6) -> dict:
    """「下載」資料夾裡最近 hours 小時內最新的 3D 模型檔 (雲端服務做好下載的 GLB / OBJ…)。
    => {"path": 路徑或 None, "name": 檔名, "age_min": 幾分鐘前}"""
    exts = (".glb", ".gltf", ".obj", ".ply", ".stl", ".off", ".3mf")
    d = downloads_dir()
    best = None
    try:
        for f in os.listdir(d):
            p = os.path.join(d, f)
            if f.lower().endswith(exts) and os.path.isfile(p):
                m = os.path.getmtime(p)
                if time.time() - m <= hours * 3600 and (best is None or m > best[1]):
                    best = (p, m)
    except OSError:
        pass
    if not best:
        return {"path": None, "name": "", "age_min": 0, "dir": d}
    return {"path": best[0], "name": os.path.basename(best[0]), "age_min": int((time.time() - best[1]) / 60), "dir": d}


@app.expose
def save_hf_token(token: str = "") -> bool:
    """存 Hugging Face token (TRELLIS 雲端用自己帳號的額度)。空字串 = 刪掉。回傳現在有沒有設定"""
    venv = S.cfg.get("venv")
    if not venv or not os.path.isdir(venv):
        raise RpcError("先在上面選好 Python 環境（venv）資料夾")
    p = hf_token_path(venv)
    token = (token or "").strip()
    if not token:
        if os.path.isfile(p):
            os.remove(p)
        S.log("已移除 Hugging Face token")
        return False
    if not re.fullmatch(r"hf_[A-Za-z0-9]{20,}", token):
        raise RpcError("token 格式不對：應該是 hf_ 開頭的一串英數字（到 huggingface.co/settings/tokens 建立，權限選 Read 即可）")
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="ascii") as f:
        f.write(token)
    S.log("已儲存 Hugging Face token")  # 不寫 token 本身
    return True


@app.expose
def choose_output_folder() -> str:
    """跳出選資料夾視窗, 設成輸出資料夾; 回傳目前的輸出資料夾"""
    d = choose_dir(S.settings()["out"])
    if d:
        S.set_settings({"out": os.path.normpath(d)})
    return S.settings()["out"]


@app.expose
def choose_venv_folder() -> str:
    """跳出選資料夾視窗, 設成 Python 環境 (venv) 並重新檢查; 回傳 venv 路徑"""
    d = choose_dir(r"D:\pyvenv" if os.path.isdir(r"D:\pyvenv") else "")
    if d:
        S.cfg["venv"] = os.path.normpath(d)
        cc.save_cfg(S.cfg)
        threading.Thread(target=S.ensure_env, args=(False,), daemon=True).start()
    return S.cfg.get("venv", "")


@app.expose
def repair_environment() -> None:
    """建立 venv / 安裝缺少的套件 (背景執行, 進度看狀態)"""
    threading.Thread(target=S.ensure_env, args=(True,), daemon=True).start()


@app.expose
def finish_setup(apply_recommended: bool = True, commercial: bool = False, region: str = "TW") -> None:
    """首次啟動精靈完成: 套用建議設定、商用模式、使用地區"""
    S.finish_setup({"apply": apply_recommended, "commercial": commercial, "region": region})


@app.expose
def check_for_update(url: str = None) -> dict:
    """檢查新版本 (url 有給就先存成版本資訊網址)"""
    if url is not None:
        S.cfg["update_url"] = str(url).strip()
        cc.save_cfg(S.cfg)
    return S.check_update()


@app.expose
def create_report() -> str:
    """打包問題回報 zip (日誌 + 環境資訊, 去除個人路徑), 在檔案總管選取它"""
    dst = S.report()
    subprocess.Popen(["explorer", "/select,", dst], creationflags=NO_WINDOW)
    return dst


# ---------- 視窗
@app.expose
def set_window_visible(visible: bool) -> None:
    """主視窗縮小 (False) -> 右下角顯示小進度條; 還原 (True) -> 關掉"""
    S.set_visible(bool(visible))


@app.expose
def dismiss_mini() -> None:
    """小進度條按了 ×: 這次縮小期間不再顯示"""
    S.mini_dismissed = True


@app.expose
def quit_app() -> None:
    """結束程式"""
    threading.Thread(target=lambda: (time.sleep(0.3), os._exit(0)), daemon=True).start()


# ---------------------------------------------------------------- 另外兩個分頁: 直接捏塑 / 圖片 → 3D
class SideTab:
    """在背景啟動另一個程式的服務 (不開視窗), 介面用 iframe 把它當成一個分頁:
      direct/   直接捏塑 (不經過 2D 圖, 用程式捏出可拆件公仔)
      imgto3d/  圖片 → 3D (用自己的圖片轉 3D、浮雕、手動塗色)
    它們用 --parent-pid 盯著本程式, 本程式結束它們也會結束。"""

    def __init__(self, label, main_py):
        self.label, self.main_py = label, main_py
        self.url, self.why, self.proc = None, "", None

    def start(self):
        if not os.path.isfile(self.main_py):
            self.why = f"找不到{self.label}的程式（{os.path.relpath(self.main_py, cc.APP_DIR)}）"
            return
        self.why = "啟動中…"
        try:
            self.proc = subprocess.Popen([sys.executable, "-u", self.main_py, "--no-window", "--print-url",
                                          "--parent-pid", str(os.getpid())], cwd=os.path.dirname(self.main_py),
                                         stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, creationflags=NO_WINDOW,
                                         text=True, encoding="utf-8", errors="replace")
        except OSError as e:
            self.why = f"無法啟動{self.label}：{e}"
            return
        threading.Thread(target=self._read, daemon=True).start()

    def _read(self):
        for line in self.proc.stdout:
            line = line.strip()
            if line.startswith("http://127.0.0.1:"):
                self.url, self.why = line, ""
                S.log(f"{self.label}分頁：{line}")
        if not self.url:
            self.why = f"{self.label}的服務沒有啟動成功"

    def info(self):
        return {"url": self.url, "why": self.why}

    def stop(self):
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()


TABS = {"direct": SideTab("直接捏塑", cc.DIRECT_MAIN), "image": SideTab("圖片 → 3D", cc.IMAGE_MAIN)}


@app.expose
def get_side_tab(tab: str) -> dict:
    """另外兩個分頁 (direct = 直接捏塑, image = 圖片 → 3D) 的網址: {"url": 網址或 None, "why": 還不能用的原因}"""
    t = TABS.get(tab)
    if not t:
        raise RpcError(f"沒有這個分頁：{tab}")
    return t.info()


@app.expose
def get_direct_tab() -> dict:
    """(舊名稱, 同 get_side_tab("direct"))"""
    return TABS["direct"].info()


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
    url = app.start() + "/"  # 只聽 127.0.0.1、隨機 port
    S.base_url = url.rstrip("/")
    clean_old_logs()
    S.log(f"{cc.APP_NAME} {cc.VERSION} 啟動")
    threading.Thread(target=S.check_update, daemon=True).start()
    for tab in TABS.values():
        tab.start()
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
            proc = subprocess.Popen([edge, f"--app={url}shell.html", f"--user-data-dir={prof}", "--inprivate", *size,
                                     "--start-maximized", "--no-first-run", "--no-default-browser-check",
                                     "--disable-background-timer-throttling", "--disable-renderer-backgrounding",
                                     "--disable-backgrounding-occluded-windows",
                                     "--disable-sync", "--disable-features=Translate,msImplicitSignin"])
        else:
            import webbrowser
            webbrowser.open(url + "shell.html")
    # 視窗關掉就結束: Edge 行程結束, 或網頁超過 20 秒沒有回報 (每秒輪詢一次)
    time.sleep(8)
    while True:
        time.sleep(2)
        if proc is not None and proc.poll() is not None and time.time() - S.last_ping > 6:
            break
        if time.time() - S.last_ping > 20 and not no_window:
            break
    S.stop()
    for tab in TABS.values():
        tab.stop()
    os._exit(0)


if __name__ == "__main__":
    main()
