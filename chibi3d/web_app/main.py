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
import base64
import filecmp
import glob
import json
import os
import re
import math
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse
import urllib.request
import uuid
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
WEB = os.path.join(HERE, "web")
CORE_DIR = os.path.normpath(os.path.join(HERE, "..", "core"))
sys.path.insert(0, CORE_DIR)
import chibi_common as cc  # noqa: E402
import datadir  # noqa: E402  imgTo3d/core: 作品庫 (儲存位置) 裡的清單、預覽圖在哪
import hello_upload  # noqa: E402
import licensing  # noqa: E402
import printest  # noqa: E402
import prompts  # noqa: E402
import storage_move  # noqa: E402
import progress_state  # noqa: E402  imgTo3d/core (chibi_common 已把路徑加進 sys.path)
import webrpc  # noqa: E402  網頁 <-> Python 的連線 (網頁呼叫下面 @app.expose 的函式)
import worker  # noqa: E402  Python <-> AI 子程序的連線 (run_worker)
from webrpc import RpcError  # noqa: E402

NO_WINDOW = cc.NO_WINDOW
WORK_KEYS = ("id", "name", "dir", "desc", "subject", "style", "created", "images", "chosen", "gen", "preset3d", "base", "fav",
             "src3d", "runs", "view3d", "bases", "mixes", "edits3d", "blend", "blender_files", "checks", "note", "tags")
RUN_KIND_NAME = {"gen2d": "生圖", "prep": "整理概念圖", "3d": "轉 3D", "base": "底座 / 掛環", "import": "匯入圖片",
                 "mix": "混色調色盤", "recolor": "3D 編輯（換色 / 塗色）", "blend": "轉成 Blender 專案"}
WORK_DIR_RE = re.compile(r"^\d{8}-\d{6}_[a-z0-9_]+$")  # 本程式建立的作品資料夾 (刪除檔案前檢查)
LOG_DIR = os.path.join(cc.LOCAL_DIR, "logs")  # 每天一個日誌檔, 留 14 天
REPORT_DIR = os.path.join(cc.LOCAL_DIR, "reports")


def redact(text):
    """問題回報不帶個人資料: 使用者目錄換成 %USERPROFILE%, Hugging Face / Gemini 金鑰遮掉"""
    home = os.path.expanduser("~")
    for h in {home, home.replace("\\", "/"), home.lower()}:
        text = text.replace(h, "%USERPROFILE%")
    text = re.sub(r"hf_[A-Za-z0-9]{8,}", "hf_***", text)
    text = re.sub(r"LLM_[A-Za-z0-9_-]{8,}", "LLM_***", text)  # Meta Model API 金鑰
    return re.sub(r"AIza[A-Za-z0-9_-]{16,}", "AIza***", text)


def has_gemini_key():
    """本機設定檔或環境變數是否已有 Google Gemini API Key"""
    if os.path.isfile(cc.GEMINI_KEY_FILE):
        try:
            with open(cc.GEMINI_KEY_FILE, encoding="utf-8") as f:
                if f.read().strip():
                    return True
        except OSError:
            pass
    return bool((os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY") or "").strip())


def has_meta_key():
    """本機設定檔或環境變數是否已有 Meta Model API 金鑰 (Muse Image 2)"""
    if os.path.isfile(cc.META_KEY_FILE):
        try:
            with open(cc.META_KEY_FILE, encoding="utf-8") as f:
                if f.read().strip():
                    return True
        except OSError:
            pass
    return bool((os.environ.get("META_MODEL_API_KEY") or os.environ.get("MODEL_API_KEY") or "").strip())


def antigravity_connected():
    """目前行程是否由 Antigravity 啟動並具備官方 ConversationService 連線資訊"""
    return bool((os.environ.get("ANTIGRAVITY_LS_ADDRESS") or "").strip()
                and (os.environ.get("ANTIGRAVITY_CSRF_TOKEN") or "").strip())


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


def _dict_field(w, key):
    """作品裡的 dict 欄位 (沒有或壞掉就建一個新的放回去)。注意: 不能寫 (w.setdefault(k, {}) or {}) — 空 dict 是 False, 會寫到丟掉的那個"""
    v = w.get(key)
    if not isinstance(v, dict):
        v = w[key] = {}
    return v


class Studio:
    """全部狀態 (介面每秒輪詢 /api/state 取得)"""

    def __init__(self):
        self.lock = threading.RLock()
        self.cfg = cc.load_cfg()
        self.log_lines = []
        self.env = {"ok": False, "label": "尚未檢查", "busy": False, "venv": self.cfg.get("venv", ""),
                    "gpu": None, "torch": None, "cuda": False}
        self.job = None  # None / "run" (本機 GPU 佇列在跑) / "install"
        self.proc = None
        self.current = None
        self._blending = {}  # 正在用 Blender 處理的作品: id -> {label, msg, t0}
        self._trash = {}  # 剛從清單移除的作品 (可復原 10 分鐘): id -> (原本位置, 作品, 時間)
        self.job_portfolio = None  # 作品集網站製作中: {"done", "total"}
        self.after_queue = "none"  # 佇列做完後: none / sleep / shutdown (做一次就回到 none)
        self.after_deadline = 0  # > 0: 倒數中, 到這個時間就睡眠 / 關機
        self.awake = False  # 目前有沒有叫 Windows 不要睡
        self._disk = (0, None)  # (時間, 剩餘 bytes)
        self.mixer_side = set()  # 混色開的 OBJ 旁邊的 .mtl 和貼圖 (小寫路徑): /file 可以給看
        self.mixer_saved = set()  # 這次混色匯出的檔案 (小寫路徑): 只有這些可以叫 Bambu Studio 開
        self._blender_cache = None  # (時間, blender.exe 路徑): 介面每秒問狀態, 不要每次都掃資料夾
        self.queue = []  # 本機 GPU/3D 工作佇列: {"kind": "gen"/"3d"/"base", "wid", ...}
        self.worker = None
        # 獨立雲端精繪通道: 不佔本機顯示卡，轉 3D 時可同時在雲端畫新圖！畫完若勾了 then3d 再自動排入 3D 佇列
        self.cloud_job = None
        self.cloud_proc = None
        self.cloud_current = None
        self.cloud_queue = []
        self.cloud_worker = None
        # 這一批佇列的進度 (兩條軌合計): 全部閒著時排入第一個就從 0 重新算; 每做完一個 done + 1
        self.batch_total = 0
        self.batch_done = 0
        self.batch_log = []  # 這一批做完的: {"wid", "name", "what", "lane", "status", "sec"} (「佇列」視窗)
        self.running_q = {}  # {"local" / "cloud": 正在做的那個佇列項目}
        self.last_ping = time.time()
        self.base_url = ""
        self.hidden = False  # 主視窗縮小 -> 右下角小進度條
        self.mini_dismissed = False
        self.mini_proc = None
        self.last_end = None  # 最近一個做完的工作 (小進度條顯示「完成 / 失敗」20 秒)
        self.update = {"state": "off"}  # 檢查新版本: off / checking / latest / new / error
        datadir.set_root(self.cfg.get("storage_root"))
        self.works = []
        self.load_works()

    def load_works(self):
        """從作品庫讀作品清單 (啟動時、換儲存位置後)"""
        works = []
        for w in cc.load_works():
            if isinstance(w, dict) and w.get("id"):
                w["images"] = [im for im in w.get("images") or [] if os.path.isfile(im.get("path", ""))]
                w.update(status="idle", progress=0, msg="", detail="")
                self._refresh_result(w)
                works.append(w)
        self.works = works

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
            if self.job == "move":  # 作品庫正在搬, 寫了會在舊位置又長出一份清單
                return
            self._backup_works()
            cc.save_works([{k: w.get(k) for k in WORK_KEYS} for w in self.works])

    def settings(self):
        p = self.cfg.setdefault("params", {})
        return {
            "model": p.get("model", "sd-turbo"), "steps": p.get("steps", {}), "size": p.get("size", 512),
            "count": p.get("count", 4), "style": p.get("style", "toy"), "device": p.get("device", "auto"),
            "preset3d": p.get("preset3d", "fine"), "height": p.get("height", 60.0), "colors": p.get("colors", 16), "mix": bool(p.get("mix", True)),  # 預設 16 色 + 混色 (P3C 用少數線材混出)
            "auto_pick": p.get("auto_pick", True), "batch": p.get("batch", 3),
            "infill": p.get("infill", 15), "material": p.get("material", "PLA"), "price": p.get("price", 600),
            "strength": p.get("strength", 0.55),
            "base_shape": p.get("base_shape", "round"), "base_height": p.get("base_height", 3),
            "theme": p.get("theme", "all"), "loop": p.get("loop", False), "head": p.get("head", "auto"),
            "printable": p.get("printable", True), "clean3d": p.get("clean3d", True),
            "animal": p.get("animal", "natural"), "trellis_ok": p.get("trellis_ok", False), "direct3d_ok": p.get("direct3d_ok", False),
            "commercial": p.get("commercial", False), "region": p.get("region", "TW"),
            "out": self.cfg.get("out", "") or cc.DEFAULT_OUT,
        }

    def set_settings(self, s):
        with self.lock:
            p = self.cfg.setdefault("params", {})
            for k in ("model", "size", "count", "style", "device", "preset3d", "height", "colors",
                      "auto_pick", "batch", "commercial", "region", "infill", "material", "price", "strength",
                      "base_shape", "base_height", "theme", "loop", "head", "printable", "clean3d", "animal",
                  "trellis_ok", "direct3d_ok", "mix"):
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

    def check_licenses(self, gen=True, make3d=True, preset3d=None, engine=None):
        """要用的模型都符合授權 -> None, 否則回傳原因"""
        s = self.settings()
        p3 = preset3d if preset3d in cc.PRESETS_3D else s["preset3d"]
        keys = ([s["model"]] if gen else []) + ([engine] if engine in licensing.COMPONENTS else []) \
            + ([licensing.PRESET_COMPONENT[p3]] if make3d else [])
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

    def _image_3d_base(self, w):
        """真正拿去轉 3D 的圖: 選中那張整理過 (prep3d) 就是 *_clean.png, 不然就是原圖"""
        img = self.chosen_image(w)
        s3 = w.get("src3d") or {}
        if img and s3.get("from") == img and s3.get("path") and os.path.isfile(s3["path"]):
            return s3["path"]
        return img

    @staticmethod
    def cloud_copy(path):
        """雲端 3D 用的輸入圖副本 (xxx_cloud.png): img2print 的輸出、預覽、續跑進度都用輸入檔名命名,
        換個名字本機和雲端的 3D 結果就能同時存在, 不會互相覆蓋"""
        b, e = os.path.splitext(path)
        return f"{b}_cloud{e}"

    def image_3d(self, w, lane=None):
        """目前檢視中 (或指定 lane) 的 3D 結果是用哪張圖轉的; 底座 / 掛環也讀這張圖的快取"""
        base = self._image_3d_base(w)
        lane = lane or w.get("view3d") or "local"
        paths = w.get("res_paths") or {}
        if paths.get(lane):
            return paths[lane]
        if base and lane == "cloud":
            return self.cloud_copy(base)
        return base

    def _lane_of_image(self, w, p):
        """舊作品: 雲端 TRELLIS 直接用原圖轉, 從產生紀錄判斷這張圖的結果是本機還是雲端做的"""
        name = os.path.basename(p)
        for r in reversed(w.get("runs") or []):
            if r.get("kind") == "3d" and r.get("status") == "done" and (r.get("params") or {}).get("image") == name:
                return r.get("lane") or "local"
        return "cloud" if w.get("preset3d") == "trellis" else "local"

    def _refresh_result(self, w):
        """選中那張圖的 3D 結果 (img2print 存在預覽資料夾的 *_result.json): 本機、雲端各一份, w["result"] = 目前檢視的那份"""
        base = self._image_3d_base(w)
        paths = {}
        if base:
            if cc.result_usable(cc.sidecar_result(base)):
                paths[self._lane_of_image(w, base)] = base
            cp = self.cloud_copy(base)
            if os.path.isfile(cp) and cc.result_usable(cc.sidecar_result(cp)):
                paths["cloud"] = cp
        w["res_paths"] = paths
        view = w.get("view3d")
        if view not in paths:
            view = next((k for k in ("local", "cloud") if k in paths), None)
        w["view3d"] = view
        w["result"] = cc.sidecar_result(paths[view]) if view else None
        w["base"] = (w.get("bases") or {}).get(view) if view else None

    def lane_info(self, w):
        """每一份 3D (本機 / 雲端) 是用哪個引擎、分幾色做的: {lane: {"preset", "colors"}}
        (狀態每秒都會問: 結果或紀錄沒變就用上次算的)"""
        ck = (tuple(sorted((w.get("res_paths") or {}).items())), len(w.get("runs") or []), w.get("preset3d"))
        cache = self._lane_cache.get(w["id"]) if hasattr(self, "_lane_cache") else None
        if cache and cache[0] == ck:
            return cache[1]
        out = self._lane_info(w)
        if not hasattr(self, "_lane_cache"):
            self._lane_cache = {}
        self._lane_cache[w["id"]] = (ck, out)
        return out

    def _lane_info(self, w):
        out = {}
        for lane in (w.get("res_paths") or {}):
            run = next((r for r in reversed(w.get("runs") or []) if r.get("kind") == "3d"
                        and r.get("status") == "done" and (r.get("lane") or "local") == lane), None)
            preset = run.get("engine") if run else None
            if preset not in cc.PRESETS_3D:
                if lane == "cloud":
                    preset = "trellis"
                else:
                    p = w.get("preset3d") if w.get("preset3d") != "trellis" else self.settings()["preset3d"]
                    preset = p if p in cc.PRESETS_3D and p != "trellis" else "fine"
            n = (run.get("params") or {}).get("colors") if run else None
            if n is None:  # 舊紀錄: 看結果實際分了幾色
                r = cc.sidecar_result(w["res_paths"][lane]) or {}
                n = len(r.get("palette") or []) or None
            out[lane] = {"preset": preset, "colors": n}
        return out

    def _chain_next(self, w, q):
        """「全部重轉分色數」: 一個作品有本機和雲端兩份時，做完一份接著排下一份"""
        rest = list(q.get("chain") or [])
        if rest and not w.get("cancel") and w.get("status") != "idle":
            w["status"] = "idle"
            self.enqueue("3d", w, restart=False, preset3d=rest[0], chain=rest[1:])

    def set_view3d(self, w, lane):
        """切換要看本機還是雲端產生的 3D 模型"""
        if lane not in (w.get("res_paths") or {}):
            return False
        w["view3d"] = lane
        self._refresh_result(w)
        return True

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
        if not w:
            return False, "找不到這個作品"
        if w.get("status") == "queued":
            ok, why = self.dequeue(wid)  # 還沒開始執行的排隊工作: 先從佇列拿掉再移除
            if not ok:
                return False, why
        if w.get("status") == "running":
            return False, "工作中的作品不能移除（請先停止）"
        if delete_files:
            d = w["dir"]
            if os.path.isdir(d) and not WORK_DIR_RE.match(os.path.basename(d)):
                return False, "這個資料夾不是本程式建立的，只從清單移除，不刪檔案"
            srcs = [im["path"] for im in w.get("images") or []]
            srcs += [os.path.splitext(p)[0] + "_clean.png" for p in srcs]  # 轉 3D 前整理過的圖也有自己的預覽快取
            srcs += [self.cloud_copy(p) for p in srcs]  # 雲端 3D 用的副本
            for src in srcs:
                for f in glob.glob(os.path.join(progress_state.preview_dir(), progress_state.name_key(src) + "_*")):
                    try:
                        os.remove(f)
                    except OSError:
                        pass
            shutil.rmtree(d, ignore_errors=True)
            self.log(f"已刪除 {d}")
        with self.lock:
            idx = next((i for i, x in enumerate(self.works) if x["id"] == wid), len(self.works))
            if not delete_files:  # 只從清單移除: 留著 10 分鐘, 按「復原」可以放回原位
                self._trash[wid] = (idx, w, time.time())
            self.works = [x for x in self.works if x["id"] != wid]
        self.save()
        return True, ""

    def undo_remove(self, wid):
        with self.lock:
            for k in [k for k, v in self._trash.items() if time.time() - v[2] > 600]:
                self._trash.pop(k, None)
            got = self._trash.pop(wid, None)
            if not got:
                return False
            idx, w, _ = got
            w.update(status="idle", progress=0, msg="", detail="")
            self.works.insert(min(idx, len(self.works)), w)
        self.save()
        self.log(f"已復原作品：{w.get('desc') or w['name']}")
        return True

    def rename_work(self, wid, desc):
        """改作品顯示的名稱 (描述); 資料夾和檔名不動 (避免路徑、快取對不上)"""
        w = self.work(wid)
        desc = (desc or "").strip()
        if not w or not desc:
            return False
        w["desc"] = desc[:200]
        self.save()
        return True

    # ---------- 作品清單備份: 每天第一次存檔時留一份, 保留 7 份
    def _backup_works(self):
        src = cc.works_file()
        if not os.path.isfile(src):
            return
        dst = src + time.strftime(".bak-%Y%m%d")
        if os.path.exists(dst):
            return
        try:
            shutil.copyfile(src, dst)
            for old in sorted(glob.glob(src + ".bak-*"))[:-7]:
                os.remove(old)
        except OSError:
            pass

    def list_backups(self):
        src = cc.works_file()
        out = []
        for p in sorted(glob.glob(src + ".bak-*"), reverse=True):
            try:
                n = len(cc._load_json(p, []))
            except Exception:
                n = 0
            day = p.rsplit("-", 1)[-1]
            out.append({"name": os.path.basename(p), "date": f"{day[:4]}-{day[4:6]}-{day[6:8]}", "count": n,
                        "bytes": os.path.getsize(p)})
        return out

    def restore_backup(self, name):
        src = cc.works_file()
        p = os.path.join(os.path.dirname(src), os.path.basename(name))
        if not (os.path.isfile(p) and os.path.basename(p).startswith(os.path.basename(src) + ".bak-")):
            raise RpcError("找不到這個備份")
        if self.job or self.cloud_job or self.queue or self.cloud_queue:
            raise RpcError("有工作在跑或排隊中，等它們做完再還原")
        shutil.copyfile(src, src + time.strftime(".before-restore-%Y%m%d-%H%M%S"))  # 還原前的也留一份
        shutil.copyfile(p, src)
        self.load_works()
        self.log(f"已從備份還原作品清單：{os.path.basename(p)}（{len(self.works)} 個作品）")
        return len(self.works)

    # ---------- 列印前健檢 (core/printcheck.py, venv, 幾秒)
    def print_check(self, w):
        img = self.image_3d(w)
        if not img or not w.get("result"):
            raise RpcError("要先轉成 3D 才能做列印前健檢")
        base_stl = (w.get("base") or {}).get("stl") or ""
        cmd = [cc.venv_python(self.cfg["venv"]), "-u", cc.CHECK_WORKER, img, "--bed", str(self.cfg.get("bed_mm", 256))]
        if base_stl and os.path.isfile(base_stl):
            cmd += ["--base-stl", base_stl]
        try:
            r = worker.run_worker(cmd, env=cc.worker_env(self.cfg["venv"]), on_output=lambda s: None)
        except worker.WorkerError as e:
            raise RpcError(f"健檢失敗：{e.why or e.last or e}")
        if not r:
            raise RpcError("健檢沒有結果，按右下角「執行日誌」看詳細訊息")
        r["t"] = time.time()
        _dict_field(w, "checks")[w.get("view3d") or "local"] = r
        self.save()
        return r

    # ---------- 儲存空間
    def _known_keys(self):
        """所有分頁 (本頁、圖片 → 3D、直接捏塑) 還在用的圖片 -> 預覽快取的 name_key; 不在這裡的快取才算沒人用"""
        paths = set()
        for w in self.works:
            for im in w.get("images") or []:
                paths.add(im.get("path", ""))
        sysdir = os.path.dirname(progress_state.preview_dir())

        def walk(o):
            if isinstance(o, dict):
                for v in o.values():
                    walk(v)
            elif isinstance(o, list):
                for v in o:
                    walk(v)
            elif isinstance(o, str) and re.search(r"\.(png|jpe?g|webp|bmp|glb|obj|stl|ply)$", o, re.I):
                paths.add(o)
        for fn in glob.glob(os.path.join(sysdir, "*.json")):  # 其他分頁的清單、結果
            try:
                with open(fn, encoding="utf-8") as f:
                    walk(json.load(f))
            except Exception:
                pass
        keys = set()
        for p in [p for p in paths if p]:
            for v in (p, os.path.splitext(p)[0] + "_clean.png"):
                for v2 in (v, self.cloud_copy(v)):
                    keys.add(progress_state.name_key(v2))
        return keys

    def storage_usage(self, details=False):
        def size(paths):
            n = 0
            for p in paths:
                try:
                    n += os.path.getsize(p)
                except OSError:
                    pass
            return n

        def tree(d):
            return [os.path.join(r, f) for r, _, fs in os.walk(d) for f in fs] if d and os.path.isdir(d) else []
        prev = progress_state.preview_dir()
        keys = self._known_keys()
        old = time.time() - 86400
        orphans = []
        for f in glob.glob(os.path.join(prev, "*")):
            fn = os.path.basename(f)
            if os.path.isfile(f) and os.path.getmtime(f) < old and not any(fn.startswith(k + "_") for k in keys):
                orphans.append(f)
        logs = [f for f in glob.glob(os.path.join(LOG_DIR, "*.log")) if os.path.getmtime(f) < time.time() - 3 * 86400]
        reports = glob.glob(os.path.join(REPORT_DIR, "*.zip"))
        work_files = [f for w in self.works for f in tree(w["dir"])]
        r = {"works": {"count": len(self.works), "bytes": size(work_files)},
             "previews": {"count": len(glob.glob(os.path.join(prev, "*"))), "bytes": size(tree(prev))},
             "orphans": {"count": len(orphans), "bytes": size(orphans)},
             "logs": {"count": len(logs), "bytes": size(logs)},
             "reports": {"count": len(reports), "bytes": size(reports)}}
        if details:
            r["_files"] = orphans + logs + reports
        return r

    def clean_storage(self):
        """清掉沒人用的預覽快取 (超過 1 天)、3 天前的日誌、問題回報 zip -> 一律丟資源回收筒 (可以救回來)"""
        u = self.storage_usage(details=True)
        files = u.pop("_files")
        freed = sum(u[k]["bytes"] for k in ("orphans", "logs", "reports"))
        if files:
            _recycle(files)
        self.log(f"🧹 清理空間：{len(files)} 個檔案丟到資源回收筒（約 {freed / 1048576:.1f} MB）")
        return {"files": len(files), "bytes": freed}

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
        if w.get("blend"):
            files.append(w["blend"])
        bf = w.get("blender_files") or {}
        files += [bf.get("render"), bf.get("video")]  # Blender 拍過的 3D 模型照、3D 模型 360° 影片 (有才放)
        if w.get("base"):
            files += [w["base"].get("stl"), w["base"].get("3mf")]
        mixes = [m for m in w.get("mixes") or [] if os.path.isfile(m.get("path", ""))]
        for kind in ("converted", "edited"):  # 混色調色盤存的: 最新的「轉成混色」和「改色」各一份
            last = [m for m in mixes if m.get("kind") == kind][-1:]
            files += [m["path"] for m in last]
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

    # ---------- 雙軌硬體對稱工作佇列:
    #   [本機 GPU 軌 self.queue] : 本機生圖 (Sana 1024px / SD) + 本機轉 3D (混元 2.1 / 2.0 / 2mini / TripoSR / 底座)
    #   [雲端網路軌 self.cloud_queue]: 雲端生圖 (Antigravity Nano Banana / FLUX / Gemini) + 雲端轉 3D (TRELLIS --cpu)
    # => 「本機生圖 + 雲端轉 3D」與「雲端生圖 + 本機轉 3D」雙向都能 100% 同步並行執行、互不等待、互不搶顯存！
    def _is_cloud_work(self, kind, **kw):
        if kind == "cloud_gen":
            eng = kw.get("engine") or "antigravity"
            return cc.CLOUD_ENGINES.get(eng, {}).get("provider") != "local"
        if kind == "3d":
            preset = kw.get("preset3d")
            if preset not in cc.PRESETS_3D:
                preset = self.settings()["preset3d"]
            return preset == "trellis"
        return False

    def _batch_add(self, n=1):
        """排入工作 (呼叫端已拿著 lock): 兩條軌都閒著 = 新的一批, 從 0 算"""
        idle = (self.job != "run" and self.cloud_job != "run" and not self.queue and not self.cloud_queue
                and not self.current and not self.cloud_current)
        if idle:
            self.batch_total = self.batch_done = 0
            self.batch_log = []
        self.batch_total += n

    def _batch_drop(self, n):
        """取消排隊 / 停止: 拿掉的不算進這一批"""
        self.batch_total = max(self.batch_done, self.batch_total - n)

    def enqueue(self, kind, w, **kw):
        if self._is_cloud_work(kind, **kw):
            return self.enqueue_cloud(w, kind=kind, **kw)
        with self.lock:
            if (any(q["wid"] == w["id"] for q in self.queue)
                    or any(q["wid"] == w["id"] for q in self.cloud_queue)
                    or w.get("status") == "running"):
                return False
            self._batch_add()
            self.queue.append(dict(kind=kind, wid=w["id"], **kw))
            msg_q = ("本機生圖排隊中" if kind in ("cloud_gen", "gen")
                     else "3D 編輯排隊中" if kind in ("recolor", "revert3d") else "本機 3D 排隊中")
            w.update(status="queued", progress=0, msg=msg_q, detail="", cancel=False, queued_t=time.time())
            self._renumber()
            if not (self.worker and self.worker.is_alive()):
                self.worker = threading.Thread(target=self._worker_loop, daemon=True)
                self.worker.start()
        return True

    def enqueue_cloud(self, w, kind="cloud_gen", **kw):
        """排入獨立雲端網路軌 (雲端生圖 或 TRELLIS 雲端轉 3D): 與本機 GPU 軌完全並行，本機在生圖時雲端同時轉 3D、反之亦然!"""
        with self.lock:
            if (any(q["wid"] == w["id"] for q in self.cloud_queue)
                    or any(q["wid"] == w["id"] for q in self.queue)
                    or w.get("status") == "running"):
                return False
            self._batch_add()
            self.cloud_queue.append(dict(kind=kind, wid=w["id"], **kw))
            msg_q = "雲端 3D 排隊中" if kind == "3d" else "雲端精繪排隊中"
            w.update(status="queued", progress=0, msg=msg_q, detail="", cancel=False, queued_t=time.time())
            self._renumber_cloud()
            if not (self.cloud_worker and self.cloud_worker.is_alive()):
                self.cloud_worker = threading.Thread(target=self._cloud_worker_loop, daemon=True)
                self.cloud_worker.start()
        return True

    def dequeue(self, wid):
        """把還沒開始執行的排隊工作從本機 / 雲端佇列拿掉 (作品留在清單, 狀態回到待命)"""
        with self.lock:
            w = self.work(wid)
            if not w:
                return False, "找不到這個作品"
            n_local, n_cloud = len(self.queue), len(self.cloud_queue)
            self.queue = [q for q in self.queue if q["wid"] != wid]
            self.cloud_queue = [q for q in self.cloud_queue if q["wid"] != wid]
            self._batch_drop((n_local - len(self.queue)) + (n_cloud - len(self.cloud_queue)))
            if len(self.queue) == n_local and len(self.cloud_queue) == n_cloud:
                if w.get("status") == "queued" and wid not in (self.current, self.cloud_current):
                    # 不在佇列也不在執行 (例如上次關程式時留下的排隊狀態): 直接改回待命
                    w.update(status="idle", msg="已取消排隊", progress=0)
                    return True, ""
                return False, "這個工作已經開始執行，請改用「停止」"
            w.update(status="idle", msg="已取消排隊", progress=0, detail="")
            w.pop("queued_t", None)
            self._renumber()
            self._renumber_cloud()
        self.log(f"已取消排隊：{w.get('desc') or w.get('name')}")
        return True, ""

    def to_front(self, wid):
        """排隊中的工作移到它那條軌的最前面 (正在做的不受影響)"""
        with self.lock:
            for name in ("queue", "cloud_queue"):
                q = getattr(self, name)
                hit = [x for x in q if x["wid"] == wid]
                if hit:
                    setattr(self, name, hit + [x for x in q if x["wid"] != wid])
                    self._renumber()
                    self._renumber_cloud()
                    return True
        return False

    def _q_info(self, q, lane):
        """佇列項目 → 給網頁看的 {wid, what, engine, lane, est}; est = 預估秒數 (沿用舊結果的、雲端的不估)"""
        kind = q["kind"]
        info = {"wid": q["wid"], "lane": lane, "engine": "", "est": None, "what": {
            "gen": "生圖", "cloud_gen": "生圖", "3d": "轉 3D", "base": "底座 / 掛環", "recolor": "3D 編輯", "revert3d": "還原"}.get(kind, kind)}
        if kind == "3d":
            k = q.get("preset3d") if q.get("preset3d") in cc.PRESETS_3D else self.settings()["preset3d"]
            info["engine"] = cc.PRESETS_3D[k][0]
            if q.get("reuse"):
                info["what"] = "重新輸出"
            elif lane == "local":
                info["est"] = self.est_3d(k)[1]
        elif kind == "cloud_gen":
            info["engine"] = cc.CLOUD_ENGINES.get(q.get("engine") or "antigravity", {}).get("name", "")
        return info

    def _batch_finish(self, w, q, lane, t0):
        """一個佇列項目做完 (呼叫端沒拿 lock)"""
        st = w.get("status")
        status = "error" if st == "error" else "stopped" if w.get("cancel") else "blocked" if st == "idle" else "done"
        with self.lock:
            self.running_q.pop(lane, None)
            self.batch_done = min(self.batch_total, self.batch_done + 1)
            self.batch_log.append(dict(self._q_info(q, lane), name=w.get("desc") or w["name"], status=status,
                                       sec=round(time.time() - t0, 1)))
            del self.batch_log[:-200]

    def _renumber(self):
        for i, q in enumerate(self.queue):
            w = self.work(q["wid"])
            if w:
                tag = "本機生圖" if q["kind"] in ("cloud_gen", "gen") else "本機 3D"
                w["msg"] = f"{tag}排隊中（前面還有 {i + (1 if self.current else 0)} 個）"

    def _renumber_cloud(self):
        for i, q in enumerate(self.cloud_queue):
            w = self.work(q["wid"])
            if w:
                n = i + (1 if self.cloud_current else 0)
                tag = "雲端 3D" if q["kind"] == "3d" else "雲端生圖"
                w["msg"] = f"{tag}排隊中（前面還有 {n} 個）" if n else f"準備{tag}…"

    def _cloud_worker_loop(self):
        while True:
            with self.lock:
                if not self.cloud_queue:
                    self.cloud_job = None
                    return
                head = self.cloud_queue[0]
                if head["kind"] == "3d" and not self.env["ok"]:
                    self.cloud_job = None
                    return
                q = self.cloud_queue.pop(0)
                self.cloud_job = "run"
                self.cloud_current = q["wid"]  # 先標記: 取出後到真正開始前，不會被當成「殘留的排隊」取消掉
                self._renumber_cloud()
            w = self.work(q["wid"])
            if not w:
                self.cloud_current = None
                continue
            t_q = time.time()
            self.running_q["cloud"] = q
            try:
                if q["kind"] == "3d":
                    self.run_3d(w, q.get("restart", False), preset_override=q.get("preset3d"), lane="cloud", reuse=q.get("reuse", False))
                    self._chain_next(w, q)
                else:
                    self.run_cloud_gen(w, **q)
            except Exception as e:
                w.update(status="error", msg=f"錯誤：{e}")
                self.log(f"雲端任務錯誤: {e}")
            finally:
                self._batch_finish(w, q, "cloud", t_q)
                self.cloud_current = None

    def _worker_loop(self):
        while True:
            with self.lock:
                if not self.queue:
                    self.job = None
                    return
                if not self.env["ok"]:
                    self.job = None
                    return
                q = self.queue.pop(0)
                self.job = "run"
                self.current = q["wid"]
                self._renumber()
            w = self.work(q["wid"])
            if not w:
                self.current = None
                continue
            t_q = time.time()
            self.running_q["local"] = q
            try:
                if q["kind"] == "gen":
                    self.run_gen(w, q.get("then3d", False), q.get("init"))
                elif q["kind"] == "cloud_gen":
                    self.run_cloud_gen(w, **q)
                elif q["kind"] == "base":
                    self.run_base(w)
                elif q["kind"] == "recolor":
                    self.run_recolor(w, q.get("palette") or [], q.get("edits"))
                elif q["kind"] == "revert3d":
                    self.run_revert3d(w)
                else:
                    self.run_3d(w, q.get("restart", False), preset_override=q.get("preset3d"), reuse=q.get("reuse", False))
                    self._chain_next(w, q)
            except Exception as e:
                w.update(status="error", msg=f"錯誤：{e}")
                self.log(f"錯誤: {e}")
            finally:
                self._batch_finish(w, q, "local", t_q)
                self.current = None

    def stop(self, target="all"):
        """停止工作: target='3d' 只停 3D/本機佇列, 'cloud' 只停雲端生圖佇列, 'all' 全部停止"""
        stop_local = target in ("all", "3d", "local")
        stop_cloud = target in ("all", "cloud")
        with self.lock:
            if stop_local:
                for q in self.queue:
                    w = self.work(q["wid"])
                    if w:
                        w.update(status="idle", msg="已取消")
                self._batch_drop(len(self.queue))
                self.queue.clear()
                cur = self.work(self.current) if self.current else None
                if cur:
                    cur["cancel"] = True
            if stop_cloud:
                for q in self.cloud_queue:
                    w = self.work(q["wid"])
                    if w:
                        w.update(status="idle", msg="已取消")
                self._batch_drop(len(self.cloud_queue))
                self.cloud_queue.clear()
                ccur = self.work(self.cloud_current) if self.cloud_current else None
                if ccur:
                    ccur["cancel"] = True
        if stop_local:
            p = self.proc
            if p and p.poll() is None:
                p.terminate()
                self.log("已要求停止本機 GPU 工作佇列…")
        if stop_cloud:
            cp = self.cloud_proc
            if cp and cp.poll() is None:
                cp.terminate()
                self.log("已要求停止雲端工作佇列…")

    # ---------- 產生紀錄 (每個作品每一次生圖 / 轉 3D 的引擎、本機或雲端、參數、各步驟耗時)
    def _device_label(self, lane, kind):
        if lane == "cloud":
            if kind == "3d":
                return "雲端 Hugging Face ZeroGPU（本機只用 CPU 封口分色）"
            return "雲端"
        if self.device() == "cpu":
            return "本機 CPU"
        gpu = (self.env.get("gpu") or "").split(",")[0].strip()
        return f"本機 GPU（{gpu}）" if gpu else "本機 GPU"

    def _new_run(self, kind, engine, engine_name, lane, **params):
        return {"id": uuid.uuid4().hex[:8], "kind": kind, "engine": engine, "engine_name": engine_name,
                "lane": lane, "device": self._device_label(lane, kind), "params": params}

    def _add_run(self, w, run):
        with self.lock:
            runs = w.setdefault("runs", []) or []
            runs.append(run)
            w["runs"] = runs[-60:]

    def _img_src(self, w, im):
        """這張圖是怎麼來的: {"lane": local / cloud / upload, "engine_name": ...} (舊作品用註記推測)"""
        if im.get("src"):
            return im["src"]
        notes = " ".join(im.get("notes") or [])
        if "上傳" in notes:
            return {"lane": "upload", "engine_name": "使用者上傳的平面圖"}
        if "Antigravity" in notes:
            return {"lane": "cloud", "engine_name": "Antigravity Nano Banana"}
        g = w.get("gen") or {}
        model = str(g.get("model") or "")
        if not g:
            return {"lane": None, "engine_name": ""}
        local = str(g.get("device") or "").lower() in ("cuda", "cpu", "gpu") or any(
            x in model.lower() for x in ("sana", "sd-turbo", "sdxl", "dreamshaper", "stabilityai", "lykon"))
        return {"lane": "local" if local else "cloud", "engine_name": model, "guess": True}

    def _src3d_lane(self, w):
        if not w.get("result"):
            return None
        if w.get("view3d"):
            return w["view3d"]
        for r in reversed(w.get("runs") or []):
            if r.get("kind") == "3d" and r.get("status") == "done":
                return r.get("lane")
        return "cloud" if w.get("preset3d") == "trellis" else "local"

    def _run_job(self, w, phase, cmd, quiet=False, lane="local", run=None):
        """跑一個 AI 子程序 (core/worker.run_worker), 進度寫進作品狀態。
        lane='cloud' 使用獨立雲端通道，不覆蓋 self.current / self.proc，可與本機 3D 同時執行!"""
        if lane == "cloud":
            self.cloud_current = w["id"]
        else:
            self.current = w["id"]
        w.update(status="running", phase=phase, progress=1, msg="啟動中…", detail="啟動程式、載入套件…",
                 t0=time.time(), step_t0=time.time(), upd_t=time.time(), act=None, act_t=0, dl=False, reuse=False,
                 fix="")

        t_run0 = time.time()
        steps = []
        q_t = w.pop("queued_t", None)  # 排隊等了多久 (只算在這個作品排隊後的第一個步驟)
        if run is not None and q_t:
            run["wait_sec"] = round(max(0.0, t_run0 - q_t), 1)

        def on_step(i, total, msg):
            steps.append({"t": round(time.time() - t_run0, 1), "i": i, "n": total, "msg": msg})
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
            if run is not None:
                im["src"] = {"lane": lane, "engine": run.get("engine"), "engine_name": run.get("engine_name"),
                             "run": run["id"], "t": round(time.time() - t_run0, 1)}
            with self.lock:
                w["images"].append(im)
                if w.get("chosen") is None:
                    w["chosen"] = len(w["images"]) - 1
            if "score" in im:
                self.log(f"  · 第 {im['index']} 張適合度 {im['score']}" + (f"（{'、'.join(im['notes'])}）" if im.get("notes") else ""))
            self.save()

        def on_start(proc):
            if lane == "cloud":
                self.cloud_proc = proc
            else:
                self.proc = proc

        self.log("> " + " ".join(f'"{c}"' if " " in c else c for c in cmd))
        try:
            venv = self.cfg.get("venv", "")
            env = cc.worker_env(venv) if (venv and os.path.isdir(venv)) else dict(os.environ, PYTHONIOENCODING="utf-8")
            result = worker.run_worker(cmd, env=env, on_step=on_step, on_detail=on_detail,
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
            if lane == "cloud":
                self.cloud_proc = None
            else:
                self.proc = None
        if run is not None:
            t_end = time.time()
            ok = result is not None
            run.update(phase=phase, t_start=t_run0, t_end=t_end, sec=round(t_end - t_run0, 1),
                       status="done" if ok else ("stopped" if w.get("status") == "idle" else "error"),
                       msg="" if ok else w.get("msg", ""), steps=steps, downloaded=bool(w.get("dl")),
                       reused=bool(w.get("reuse")))
            self._add_run(w, run)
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
        run = self._new_run("gen2d", s["model"], cc.T2I[s["model"]]["name"], "local",
                            steps=self.steps_for(s["model"]), size=s["size"], count=s["count"],
                            style=w.get("style") or s["style"], variant_of=os.path.basename(init) if init else "")
        r = self._run_job(w, "概念圖", cmd, run=run)
        if r:
            run["result"] = {"images": len(w["images"]) - start, "prompt": r.get("prompt"), "seed": r.get("seed"),
                             "model": r.get("model"), "device": r.get("device"), "gen_sec": r.get("sec")}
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
            # 生圖完成 -> 把 3D 透過 enqueue 自動分派到對應軌道 (TRELLIS 進雲端軌、混元進本機 GPU 軌)!
            # 這樣「本機生完第 1 張 -> 丟去 TRELLIS 雲端轉 3D 的同時，本機 GPU 立刻開畫第 2 張」流水線全速運轉!
            w["status"] = "idle"
            self.enqueue("3d", w, restart=False)

    def run_cloud_gen(self, w, then3d=False, engine="nano-banana", style="scale", count=1, for3d=True,
                      ref_image="", restyle2d=False, preset3d=None, **_):
        """雲端超精緻 3D 渲染生圖 (Nano Banana / FLUX)，完成後可一鍵無縫接續轉 3D 模型"""
        s = self.settings()
        preset = preset3d if preset3d in cc.PRESETS_3D else s["preset3d"]
        for k in [engine] + ([licensing.PRESET_COMPONENT[preset]] if then3d else []):
            ok, why = self.license_ok(k)
            if not ok:
                w.update(status="error", msg=f"{licensing.COMPONENTS[k]['name']}：{why}（右下角「關於 / 授權」）")
                return
        is_local_eng = cc.CLOUD_ENGINES.get(engine, {}).get("provider") == "local"
        start = len(w["images"])
        tag_src = "本機" if is_local_eng else "雲端"
        self.log(f"\n===== {tag_src}超精緻 3D 生圖：{w['desc'] or w['name']}（{cc.CLOUD_ENGINES[engine]['name']}）=====")
        use_venv = self.env["ok"] and cc.is_venv(self.cfg.get("venv", ""))
        py_exe = cc.venv_python(self.cfg["venv"]) if use_venv else cc.base_python()
        cmd = [py_exe, "-u", cc.CLOUD_GEN_WORKER, "--out", w["dir"], "--name", w["name"],
               "--engine", engine, "--style", style, "--count", str(max(1, min(12, int(count)))),
               "--start-index", str(start + 1)]
        if w.get("desc"):
            cmd += ["--desc", w["desc"]]
        if not for3d:
            cmd.append("--photo-bg")
        if ref_image and os.path.isfile(ref_image):
            cmd += ["--ref-image", ref_image]
            if restyle2d:
                cmd.append("--restyle2d")
        gpu_busy = bool(self.job == "run" or self.current) and not is_local_eng
        if not use_venv or gpu_busy:
            cmd.append("--no-score")
        eng = cc.CLOUD_ENGINES.get(engine, {})
        run = self._new_run("gen2d", engine, eng.get("name", engine), "local" if is_local_eng else "cloud",
                            provider=eng.get("provider"), style=cc.CLOUD_STYLES.get(style, [style])[0],
                            count=int(count), background="純白（轉 3D）" if for3d else "商品攝影",
                            ref_image=os.path.basename(ref_image) if ref_image else "", restyle2d=bool(restyle2d))
        r = self._run_job(w, "本機精繪" if is_local_eng else "雲端精繪", cmd, lane="local" if is_local_eng else "cloud",
                          run=run)
        if r:
            run["result"] = {"images": len(w["images"]) - start, "prompt": r.get("prompt"), "seed": r.get("seed"),
                             "model": r.get("model"), "size": r.get("size"), "gen_sec": r.get("sec"),
                             "translated": r.get("translated")}
            w["gen"] = {k: r.get(k) for k in ("prompt", "negative", "model", "steps", "size", "seed", "device", "sec",
                                              "translated")}
            w["msg"] = f"已完成 {len(w['images'])} 張超精緻 3D 圖" + ("，準備轉成 3D 模型…" if then3d else "，可點選轉成 3D 模型")
            self.write_credits(w)
            new = list(range(start, len(w["images"])))
            if new:
                best = max(new, key=lambda i: w["images"][i].get("score", -1)) if s["auto_pick"] else new[0]
                w["chosen"] = best
                self._refresh_result(w)
        self.save()
        if r and then3d and not w.get("cancel"):
            # 不論剛才是本機生圖還是雲端生圖，一律透過 enqueue("3d") 智慧分流:
            #   - 本機生圖 + TRELLIS 雲端 3D -> 轉 3D 自動跳去雲端軌，本機 GPU 軌道立刻空出來繼續畫下一張圖!
            #   - 雲端生圖 + 本機混元 3D     -> 轉 3D 自動跳去本機 GPU 軌，雲端軌道立刻空出來繼續畫下一張圖!
            w["status"] = "idle"
            self.enqueue("3d", w, restart=False, preset3d=preset)

    def _ready_input(self, w, img, lane, reuse):
        """不用重新整理概念圖就能拿去轉的輸入圖, 沒有就 None。
        續跑紀錄認的是圖片的大小和修改時間: 重寫一次一樣的圖, 存好的形狀、貼圖、雲端模型就全部作廢"""
        done = (w.get("res_paths") or {}).get(lane)
        if reuse and done and os.path.isfile(done):  # 重新輸出: 就用做出那份 3D 的那張圖
            return done
        src = img
        if self.settings()["clean3d"]:
            s3 = w.get("src3d") or {}
            src = s3.get("path") if s3.get("from") == img else None
            try:
                if not src or os.path.getmtime(src) < os.path.getmtime(img):
                    return None
            except OSError:
                return None
        return src

    def run_3d(self, w, restart=False, preset_override=None, lane=None, reuse=False):
        s = self.settings()
        preset = preset_override if preset_override in cc.PRESETS_3D else s["preset3d"]
        lane = lane or ("cloud" if preset == "trellis" else "local")
        ok, why_lic = self.license_ok(licensing.PRESET_COMPONENT[preset])
        if not ok:
            w.update(status="error", msg=f"{licensing.COMPONENTS[licensing.PRESET_COMPONENT[preset]]['name']}：{why_lic}")
            return
        img = self.chosen_image(w)
        if not img:
            w.update(status="error", msg="還沒有選概念圖")
            return
        # 若選 TRELLIS 雲端: 在跑去背與啟動 PyTorch 之前先做 0.5 秒快速預檢，不可用就立刻回報不浪費時間
        # 已經有存好的雲端模型就不用連網, 額度用完也能重新輸出
        ready = None if restart else self._ready_input(w, img, lane, reuse)
        t_pre = time.time()
        has_cloud = False
        if preset == "trellis" and ready:
            kept = ready if reuse and ready == (w.get("res_paths") or {}).get(lane) else self.cloud_copy(ready)
            has_cloud = "trellis" in progress_state.usable_stages(progress_state.load(kept))
        if preset == "trellis" and not has_cloud:
            w.update(status="running", phase="雲端預檢", progress=2, msg="檢查 TRELLIS 雲端狀態…",
                     detail="驗證 Hugging Face Token 與 TRELLIS Space 運行狀態…", t0=time.time())
            st = check_trellis_status()
            if not st["ok"]:
                self.log(f"!! TRELLIS 雲端預檢未通過：{st['msg']}")
                self._cloud_blocked(w)
                return
            self.log(f"✓ TRELLIS 雲端預檢通過：{st['msg']}")
        w["result"] = None
        self.log(f"\n===== 轉成 3D：{os.path.basename(img)}（{cc.PRESETS_3D[preset][0]}）=====")
        src = ready or img
        if ready:
            self.log("  · 沿用上次整理好的概念圖")
        elif s["clean3d"]:  # 先整理概念圖: 拿掉旁邊多的角色和雜物、主角置中 (ONNX u2netp 在 CPU 跑，幾秒鐘不搶 GPU)
            pr = self._run_job(w, "整理", [cc.venv_python(self.cfg["venv"]), "-u", cc.PREP_WORKER, img],
                               quiet=True, lane=lane,
                               run=self._new_run("prep", "u2netp", "概念圖整理（u2netp 去雜物、置中，CPU）", "local",
                                                 image=os.path.basename(img)))
            if pr and os.path.isfile(pr.get("path", "")):
                src = pr["path"]
            elif w.get("status") == "idle":  # 按了停止
                self.save()
                return
            else:
                self.log("  · 整理概念圖失敗，改用原圖轉 3D")
        keep_src = reuse and src == (w.get("res_paths") or {}).get(lane)  # 重新輸出: 蓋掉原本那份, 輸入圖不變
        if not keep_src:
            w["src3d"] = {"from": img, "path": src} if src != img else None
        if lane == "cloud" and not keep_src:  # 雲端結果另存一份 (xxx_cloud.*), 不覆蓋本機做好的 3D
            cp = self.cloud_copy(src)
            try:
                if not (os.path.isfile(cp) and filecmp.cmp(src, cp, shallow=False)):  # 一樣就不重寫 (續跑紀錄才不會作廢)
                    shutil.copyfile(src, cp)
                src = cp
            except OSError as e:
                self.log(f"  · 複製雲端輸入圖失敗（{e}），改用原圖（會覆蓋同一張圖的本機結果）")
        cmd = [cc.venv_python(self.cfg["venv"]), "-u", cc.WORKER_3D, src, "--out", w["dir"], "--height",
               str(s["height"]), "--colors", str(s["colors"]), "--thumb", "300"] + cc.PRESETS_3D[preset][2]
        # 雲端 TRELLIS 的 3D 運算在 Hugging Face ZeroGPU 上跑，本機只做封口與分色: 自動加 --cpu 完全不碰本機顯卡，
        # 讓本機 GPU (Sana Sprint 1024px / SDXL) 可以 100% 滿速同時生圖!
        if s["device"] == "cpu" or lane == "cloud":
            cmd.append("--cpu")
        if restart:
            cmd.append("--restart")
        run = self._new_run("3d", preset, cc.PRESETS_3D[preset][0], lane, image=os.path.basename(src),
                            height_mm=s["height"], colors=s["colors"], restart=bool(restart),
                            flags=" ".join(cc.PRESETS_3D[preset][2]), clean3d=bool(s["clean3d"]))
        if preset == "trellis":
            run["params"]["precheck_sec"] = round(time.time() - t_pre, 1)
        r = self._run_job(w, "雲端 3D" if lane == "cloud" else "3D", cmd, lane=lane, run=run)
        if r:
            run["result"] = {k: r.get(k) for k in ("faces", "size_mm", "watertight", "palette", "stl", "3mf")}
            self._drop_backup(src)  # 重新轉過: 新結果就是原始結果
            _dict_field(w, "edits3d").pop(lane, None)
            w.update(msg="3D 模型完成", preset3d=preset, view3d=lane)
            _dict_field(w, "bases").pop(lane, None)  # 重新轉過, 這份的舊底座不再對應
            self._refresh_result(w)
            if not w.get("result"):
                w.update(result=r, base=None)
            self.write_credits(w)
            if not w["dl"] and not w["reuse"]:
                self.record(self._tkey("3d", s, preset=preset), self.est_3d(preset)[0], time.time() - w["t0"])
        else:
            self._refresh_result(w)
            if preset == "trellis" and w.get("status") == "error" and "額度" in (w.get("msg") or ""):
                self._cloud_blocked(w)  # 預檢過了才發現額度不夠 (HF 查不到剩餘秒數)
        self.save()

    def _cloud_blocked(self, w):
        """TRELLIS 現在不能用 (額度、Token): 不是作品的錯, 作品保持原狀。原因只顯示在網頁「3D 轉換引擎」的 TRELLIS 選項"""
        w.update(status="idle", msg="", detail="", fix="", progress=0)
        self.save()
        self.emit("job_done", {"id": w["id"], "phase": "雲端 3D", "status": "blocked", "name": w.get("desc") or w["name"]})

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
        with self.lock:  # 好幾個分頁會同時通知「視窗縮小了」: 不鎖的話會各開一個進度框
            if self.mini_proc is None or self.mini_proc.poll() is not None:
                exe = sys.executable
                w = os.path.join(os.path.dirname(exe), "pythonw.exe")  # 不要跳出主控台視窗
                if os.path.isfile(w):
                    exe = w
                self.mini_proc = subprocess.Popen([exe, os.path.join(HERE, "mini.py"), self.base_url], creationflags=NO_WINDOW)

    def queue_info(self, w_loc=None, w_cld=None):
        """佇列進度 (小進度條第 4 行、主畫面狀態列): 這一批做完幾個 / 共幾個、兩條軌各剩幾個、另一條軌在做什麼"""
        total, done = self.batch_total, self.batch_done
        running = int(bool(self.current)) + int(bool(self.cloud_current))
        parts = []
        if total > 1:
            parts.append(f"佇列 {done}/{total} 完成")
        if self.queue:
            parts.append(f"💻 本機還有 {len(self.queue)} 個")
        if self.cloud_queue:
            parts.append(f"☁ 雲端還有 {len(self.cloud_queue)} 個")
        if w_loc and w_cld:
            parts.append(f"⚡ 同時：{(w_cld.get('desc') or w_cld['name'])[:12]} {w_cld.get('phase', '雲端')} {w_cld.get('progress', 0)}%")
        if not parts:
            parts.append("佇列：只有這一個工作")
        # 整批進度: 做完的 + 正在跑的完成度
        cur = sum((x.get("progress", 0) or 0) / 100 for x in (w_loc, w_cld) if x)
        qpct = round(100 * min(total, done + cur) / total) if total > 1 else None
        return {"queue": " · ".join(parts), "qpct": qpct, "q_total": total, "q_done": done, "q_running": running}

    def mini_state(self):
        now = time.time()
        info = None
        with self.lock:
            w_loc = self.work(self.current) if self.current else None
            w_cld = self.work(self.cloud_current) if self.cloud_current else None
            w = w_loc or w_cld
            if (self.job == "run" or self.cloud_job == "run") and w:
                act, act_t = w.get("act"), w.get("act_t")
                warn, text = False, ""
                ph = w.get("phase", "")
                if not act_t or not act:
                    if ph in ("雲端精繪", "雲端 3D", "雲端預檢"):
                        warn = now - w.get("t0", now) > 180
                        text = "⚠ 雲端等待較久" if warn else f"☁ 雲端正在執行（{ph}）…"
                    else:
                        warn = now - w.get("t0", now) > 90
                        text = "⚠ 啟動很久還沒回報，可能卡住了" if warn else "啟動中：載入 PyTorch 等套件…"
                elif now - act_t > 20:
                    warn, text = True, f"⚠ {now - act_t:.0f} 秒沒有回應，可能卡住了"
                else:
                    busy = act.get("cores", 0) >= 0.05 or act.get("gpu", 0) >= 5 or ph in ("雲端精繪", "雲端 3D")
                    text = ("● 運作中" if busy else "○ 等待中") + f" · CPU {act.get('cpu', 0):.0f}%"
                    if "gpu" in act:
                        text += f" · GPU {act['gpu']:.0f}%"
                info = {"state": "running", "title": (w.get("desc") or w["name"])[:30], "pct": w.get("progress", 0),
                        "step": f"{ph} · {w.get('msg', '')}", "detail": w.get("detail", ""),
                        "act": text, "warn": warn, "elapsed": int(now - w.get("t0", now))}
                info.update(self.queue_info(w_loc, w_cld))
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

    # ---------- 3D 編輯: 換印材顏色 / 筆刷 / 填色 / 滴管取代 (img2print --recolor, 不重跑 AI, 幾秒到幾十秒)
    _EDIT_SUFFIXES = ("_mesh.npz", "_result.json", "_3d.png", "_3d_big.png", "_ams.glb")

    def _edit_files(self, img):
        """這張圖的 3D 結果中, 換色 / 塗色會改寫的檔案 (預覽快取 + 分色後 3MF)"""
        key = progress_state.name_key(img)
        prev = progress_state.preview_dir()
        files = [os.path.join(prev, key + suf) for suf in self._EDIT_SUFFIXES]
        r = cc.sidecar_result(img) or {}
        if r.get("3mf"):
            files.append(r["3mf"])
        return files

    def _backup_original(self, img):
        """第一次編輯前把原始結果備份成 *.orig (之後「還原成原始結果」用); 已經有備份就不動"""
        n = 0
        for f in self._edit_files(img):
            if os.path.isfile(f) and not os.path.isfile(f + ".orig"):
                shutil.copy2(f, f + ".orig")
                n += 1
        return n

    def _drop_backup(self, img):
        """重新轉 3D 之後, 新的結果才是原始結果: 舊備份丟掉"""
        for f in self._edit_files(img):
            try:
                os.remove(f + ".orig")
            except OSError:
                pass

    def has_edit_backup(self, w):
        img = self.image_3d(w) if w.get("result") else None
        return bool(img) and any(os.path.isfile(f + ".orig") for f in self._edit_files(img))

    def run_recolor(self, w, palette, edits=None):
        img = self.image_3d(w)
        if not img or not w.get("result"):
            w.update(status="error", msg="要先轉成 3D 才能編輯")
            return
        self._backup_original(img)
        s = self.settings()
        cmd = [cc.venv_python(self.cfg["venv"]), "-u", cc.WORKER_3D, img, "--recolor",
               "--palette", ",".join(palette or []), "--thumb", "300"]
        n_ops = 0
        if edits and (edits.get("ops") or edits.get("add")):
            ef = os.path.join(progress_state.preview_dir(), f"_edits_{w['id']}.json")
            with open(ef, "w", encoding="utf-8") as f:
                json.dump(edits, f)
            cmd += ["--edits", ef]
            n_ops = len(edits.get("ops") or [])
        self.log(f"\n===== 3D 編輯：{os.path.basename(img)}（{n_ops} 個塗色動作，{len(palette or [])} 個印材）=====")
        r = self._run_job(w, "3D 編輯", cmd, run=self._new_run(
            "recolor", "img2print-recolor", "換印材顏色 / 手動塗色（CPU）", "local",
            ops=n_ops, colors=len(palette or []), lane3d=w.get("view3d") or "local"))
        if r:
            w["msg"] = "3D 編輯完成（分色後 3MF 已更新）"
            _dict_field(w, "edits3d")[w.get("view3d") or "local"] = True
        self._refresh_result(w)
        self.save()

    def run_revert3d(self, w):
        img = self.image_3d(w)
        files = self._edit_files(img) if img else []
        back = [f for f in files if os.path.isfile(f + ".orig")]
        if not back:
            w.update(status="error", msg="沒有可以還原的原始結果（還沒編輯過）")
            return
        for f in back:
            shutil.copy2(f + ".orig", f)
            os.remove(f + ".orig")
        _dict_field(w, "edits3d").pop(w.get("view3d") or "local", None)
        self._refresh_result(w)
        now = time.time()
        run = self._new_run("recolor", "revert", "還原成原始結果", "local", files=len(back))
        run.update(status="done", t_start=now, t_end=now, sec=0, steps=[])
        self._add_run(w, run)
        w.update(status="done", msg="已還原成原始的 3D 結果", progress=100)
        self.log(f"已還原 {os.path.basename(img)} 的原始 3D 結果（{len(back)} 個檔案）")
        self.emit("job_done", {"id": w["id"], "phase": "還原", "status": "done", "name": w.get("desc") or w["name"]})
        self.save()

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
        r = self._run_job(w, "底座", cmd, run=self._new_run("base", "addbase", "加底座 / 掛環（CPU）", "local",
                                                               shape=s["base_shape"], height_mm=s["base_height"],
                                                               loop=bool(s["loop"])))
        if r:
            w.update(base=r, msg="加工完成（另存成 _底座 / _掛環 檔案，原本的不變）")
            _dict_field(w, "bases")[w.get("view3d") or "local"] = r
        self.save()

    def _blender_path(self):
        c = self._blender_cache
        if not c or time.time() - c[0] > 30:
            c = self._blender_cache = (time.time(), cc.detect_blender(self.cfg))
        return c[1]

    # 用 Blender 做的事: task -> (名稱, to_blend.py 的參數)
    BLENDER_TASKS = {"blend": ("轉成 Blender 專案", "--out"), "render": ("拍 3D 模型照", "--render"),
                     "video": ("拍 3D 模型 360° 影片", "--video"), "export": ("匯出模型", "--export"),
                     "listing": ("做上架素材包", "--angles"), "share": ("做 3D 分享網頁", "--share")}
    PRICING = {"mult": 4.0, "labor": 150}  # 建議售價 = 材料費 × mult + labor (NT$); config.json 的 pricing 可以改
    EXPORT_FMTS = {"usdz": "USDZ（iPhone / iPad AR）", "glb": "GLB（網頁、遊戲引擎）", "fbx": "FBX（Unity、Maya…）",
                   "obj": "OBJ（大部分 3D 軟體）"}

    def blender_label(self, task, fmt=""):
        if task == "export":
            return f"匯出 {fmt.upper()}"
        return self.BLENDER_TASKS[task][0]

    def _blender_out(self, w, task, fmt):
        name = w["name"]
        if task == "blend":  # 不覆蓋已經有的 .blend (使用者可能在 Blender 裡改過): 作品.blend、作品_2.blend …
            out, n = os.path.join(w["dir"], f"{name}.blend"), 2
            while os.path.exists(out):
                out, n = os.path.join(w["dir"], f"{name}_{n}.blend"), n + 1
            return out
        if task == "listing":  # 資料夾 (之後再壓成 zip)
            return os.path.join(w["dir"], f"{name}_上架素材")
        return os.path.join(w["dir"], {"render": f"{name}_3D模型照.png", "video": f"{name}_3D模型360.mp4",
                                       "share": f"{name}_3D分享.html"}.get(task)
                            or f"{name}.{fmt}")

    def blender_run(self, w, task="blend", fmt=""):
        """用 Blender 處理目前檢視中的 3D 結果 (core/to_blend.py): blend 存專案 / render 3D 模型照 / video 3D 模型 360° 影片 /
        export 匯出 fmt。不進 3D 佇列 (不用等前面的轉換, 也不需要 venv), 一個作品同時只跑一件。回傳輸出檔路徑"""
        if task not in self.BLENDER_TASKS or (task == "export" and fmt not in self.EXPORT_FMTS):
            raise RpcError("不認得的 Blender 工作")
        blender = cc.detect_blender(self.cfg)
        if not blender:
            raise RpcError("找不到 Blender：請先安裝 Blender，或在設定裡指定 blender.exe 的位置")
        img = self.image_3d(w)
        if not img or not w.get("result"):
            raise RpcError("要先轉成 3D 才能用 Blender 處理")
        prev, key = progress_state.preview_dir(), progress_state.name_key(img)
        npz = os.path.join(prev, f"{key}_mesh.npz")
        if not os.path.isfile(npz):
            raise RpcError("找不到這個模型的轉換快取，請先重新轉一次 3D")
        label = self.blender_label(task, fmt)
        with self.lock:
            if w["id"] in self._blending:
                raise RpcError(f"這個作品的「{self._blending[w['id']]['label']}」還在跑，等它做完再試")
            self._blending[w["id"]] = {"label": label, "msg": "啟動 Blender…", "t0": time.time()}
        try:
            out = self._blender_out(w, task, fmt)
            cmd = [blender, "--background", "--factory-startup", "--python-exit-code", "1",
                   "--python", cc.BLEND_WORKER, "--", "--npz", npz, self.BLENDER_TASKS[task][1], out,
                   "--name", w.get("desc") or w["name"]]
            if task in ("listing", "share"):
                cmd += ["--meta", self._share_meta(w)]
            if task == "listing":  # 一次 Blender: 多角度照 + 360° 影片 + 分享網頁
                if os.path.isdir(out):
                    shutil.rmtree(out, ignore_errors=True)
                cmd += ["--video", os.path.join(out, "06_360度旋轉.mp4"), "--share", os.path.join(out, "07_互動3D（瀏覽器打開）.html")]
            if task == "blend":
                full = os.path.join(prev, f"{key}_full.glb")
                base = (w.get("base") or {}).get("glb_ams") or ""
                if os.path.isfile(full):
                    cmd += ["--full", full]
                if os.path.isfile(base):
                    cmd += ["--base", base]
            self.log(f"\n===== {label}：{os.path.basename(img)} =====")
            self.log("> " + " ".join(f'"{c}"' if " " in c else c for c in cmd))
            run = self._new_run("blend", "blender", f"{label}（Blender）", "local", blender=blender, task=task, fmt=fmt)

            def on_step(i, total, msg):
                self._blending[w["id"]]["msg"] = f"{msg}（{i}/{total}）"
                self.log(f"[Blender {i}/{total}] {msg}")

            t0 = time.time()
            try:
                r = worker.run_worker(cmd, env=dict(os.environ, PYTHONIOENCODING="utf-8"), on_step=on_step,
                                      on_detail=lambda msg: self.log("  · " + msg), on_output=self.log)
            except worker.WorkerError as e:
                run.update(status="error", msg=e.last or str(e), t_start=t0, t_end=time.time(),
                           sec=round(time.time() - t0, 1), steps=[])
                self._add_run(w, run)
                self.save()
                self.log(f"!! {label}失敗：{e}")
                raise RpcError(f"{label}失敗：{e.why or e.last or e}")
            if task == "listing" and r and os.path.isdir(out):
                out = self._listing_finish(w, out)
            if not (r and os.path.isfile(out)):
                raise RpcError(f"Blender 沒有產生檔案（{label}），按右下角「執行日誌」看詳細訊息")
            run.update(status="done", msg="", t_start=t0, t_end=time.time(), sec=round(time.time() - t0, 1), steps=[])
            self._add_run(w, run)
            if task == "blend":
                w["blend"] = out
            files = _dict_field(w, "blender_files")
            files[fmt or task] = out
            self.log(f"{label}完成：{out}")
            self.save()
            return out
        finally:
            with self.lock:
                self._blending.pop(w["id"], None)

    def _blend_info(self, wid):
        b = self._blending.get(wid)
        return {"label": b["label"], "msg": b["msg"], "sec": int(time.time() - b["t0"])} if b else None

    def _share_meta(self, w):
        r = w.get("result") or {}
        size = r.get("size_mm") or []
        parts = []
        if len(size) == 3:
            parts.append(f"約 {size[0]:.0f} × {size[1]:.0f} × {size[2]:.0f} mm（寬×深×高）")
        if r.get("palette"):
            parts.append(f"{len(r['palette'])} 色多色列印")
        return " · ".join(parts)

    def pricing(self, w):
        """材料費與建議售價 (有底座就用含底座的版本, 那才是實際印的)"""
        est = self.print_estimate(w, bool(w.get("base"))) or self.print_estimate(w)
        if not est:
            return None
        pc = dict(self.PRICING, **(self.cfg.get("pricing") or {}))
        price = est["cost"] * float(pc["mult"]) + float(pc["labor"])
        price = int(math.ceil(price / 10.0) * 10)  # 取到 10 元
        return dict(est, mult=pc["mult"], labor=pc["labor"], price=price)

    def _listing_text(self, w):
        r = w.get("result") or {}
        title = w.get("desc") or w.get("subject") or w["name"]
        size = r.get("size_mm") or []
        pal = r.get("palette") or []
        pr = self.pricing(w)
        s = self.settings()
        keys = licensing.used_components(w.get("gen"), w.get("preset3d"))
        no_com = [licensing.COMPONENTS[k]["name"] for k in keys if licensing.COMPONENTS[k]["commercial"] == "no"]
        cond = [licensing.COMPONENTS[k]["name"] for k in keys if licensing.COMPONENTS[k]["commercial"] == "cond"]
        L = [f"【商品名稱】{title}（3D 列印多色 Q 版公仔）", ""]
        if len(size) == 3:
            L.append(f"【尺寸】約 寬 {size[0]:.0f} × 深 {size[1]:.0f} × 高 {size[2]:.0f} mm")
        if pal:
            L.append(f"【顏色】{len(pal)} 色多色一體列印（不是上色，不會掉漆）")
        L.append(f"【材質】{s.get('material', 'PLA')}（環保可分解塑料）")
        if pr:
            L.append(f"【重量】約 {pr['grams']:.0f} g")
        L += ["", "【商品特色】",
              "・原創 Q 版造型，AI 設計＋3D 列印，數量有限",
              "・多色一體成形，色塊分明、不用上色",
              "・適合擺在桌上、書架、車上，也很適合送禮、收藏",
              "", "【注意事項】",
              "・3D 列印成品表面會有細微層紋，屬正常現象",
              "・手工製作，顏色依實際線材可能略有差異",
              "・請勿放在高溫處（例如夏天的車內儀表板）",
              "", "【圖片與影片】",
              "01～04：四個角度的 3D 模型照（01 當主圖）",
              "05：四格拼圖（一張看完四個角度）",
              "06：360° 旋轉影片（適合社群、商品頁影片欄）",
              "07：互動 3D 網頁，客人用瀏覽器打開可以自己轉著看",
              "", "=" * 40, "以下給你自己看，不要貼到商品頁", "=" * 40]
        if pr:
            L += [f"材料費約 NT${pr['cost']:.0f}（{pr['material']} {pr['grams']:.0f} g × NT${pr['price_per_kg']:.0f}/kg，填充 {pr['infill'] * 100:.0f}%）",
                  f"建議售價 NT${pr['price']}（材料費 × {pr['mult']:g} ＋ 手工 NT${pr['labor']:g}，取到 10 元）",
                  "沒算進去：多色換料清料、支撐、電費、機台折舊、運費。多色列印的清料可能比模型本身還重，定價請留空間。",
                  "（倍率和手工費可以在 config.json 的 pricing 改：{\"mult\": 4, \"labor\": 150}）"]
        else:
            L.append("材料費：算不出來（找不到 STL）")
        L.append("")
        if no_com:
            L.append(f"⚠ 這個作品用到「不可商用」的模型：{'、'.join(no_com)}。不能拿來賣，請換成可商用的模型重新產生。")
        elif cond:
            L.append(f"⚠ 用到「有條件可商用」的模型：{'、'.join(cond)}。販售前請看 CREDITS.txt 的條件（例如年營收、地區限制）。")
        else:
            L.append("✓ 用到的模型都可以商用；細節見 CREDITS.txt。")
        return "\n".join(L) + "\n"

    def _listing_finish(self, w, folder):
        """上架素材資料夾: 加商品文案、CREDITS.txt, 壓成 <name>_上架素材.zip; 回傳 zip 路徑"""
        with open(os.path.join(folder, "00_商品文案.txt"), "w", encoding="utf-8-sig") as f:
            f.write(self._listing_text(w))
        self.write_credits(w)
        cr = os.path.join(w["dir"], "CREDITS.txt")
        if os.path.isfile(cr):
            shutil.copyfile(cr, os.path.join(folder, "CREDITS.txt"))
        dst = folder + ".zip"
        with zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as z:
            for fn in sorted(os.listdir(folder)):
                z.write(os.path.join(folder, fn), fn)
        _dict_field(w, "blender_files")["listing_dir"] = folder
        return dst

    # ---------- 工作中不讓電腦睡著、佇列做完後睡眠 / 關機 (背景執行緒每 2 秒看一次)
    def busy(self):
        return bool(self.job == "run" or self.cloud_job or self.queue or self.cloud_queue or self._blending)

    def power_loop(self):
        import ctypes
        ES_CONTINUOUS, ES_SYSTEM_REQUIRED = 0x80000000, 0x00000001
        was_busy = False
        while True:
            b = self.busy()
            try:
                if b and not self.awake:
                    ctypes.windll.kernel32.SetThreadExecutionState(ES_CONTINUOUS | ES_SYSTEM_REQUIRED)
                    self.awake = True
                elif not b and self.awake:
                    ctypes.windll.kernel32.SetThreadExecutionState(ES_CONTINUOUS)
                    self.awake = False
            except Exception:
                pass
            if was_busy and not b and self.after_queue != "none" and not self.after_deadline:
                self.after_deadline = time.time() + 60
                self.log(f"⏻ 佇列做完了：60 秒後{'關機' if self.after_queue == 'shutdown' else '睡眠'}（可以在畫面上取消）")
            if b and self.after_deadline:  # 倒數中又有新工作: 取消倒數
                self.after_deadline = 0
            if self.after_deadline and time.time() >= self.after_deadline:
                mode, self.after_queue, self.after_deadline = self.after_queue, "none", 0
                self.log(f"⏻ 執行：{'關機' if mode == 'shutdown' else '睡眠'}")
                try:
                    if mode == "shutdown":
                        subprocess.Popen(["shutdown", "/s", "/t", "5", "/c", "Chibi3D：佇列做完了，5 秒後關機"],
                                         creationflags=NO_WINDOW)
                    else:
                        ctypes.windll.powrprof.SetSuspendState(False, False, False)
                except Exception as e:
                    self.log(f"!! {e}")
            was_busy = b
            time.sleep(2)

    def disk_free(self):
        t, v = self._disk
        if time.time() - t > 30:
            try:
                v = shutil.disk_usage(self.settings()["out"] if os.path.isdir(self.settings()["out"]) else os.path.expanduser("~")).free
            except Exception:
                v = None
            self._disk = (time.time(), v)
        return v

    # ---------- 作品集網站: 首頁卡片 + 每個作品一頁互動 3D (Blender 做的分享網頁, 已經有就沿用)
    def make_portfolio(self, works, title):
        root = os.path.join(self.settings()["out"], "作品集", time.strftime("%Y%m%d-%H%M%S"))
        os.makedirs(root, exist_ok=True)
        esc = lambda t: (str(t or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;"))
        cards = []
        for i, w in enumerate(works):
            self.job_portfolio = {"done": i, "total": len(works), "name": w.get("desc") or w["name"]}
            share = (w.get("blender_files") or {}).get("share")
            if not (share and os.path.isfile(share)):
                share = self.blender_run(w, "share")
            page = f"{i + 1:02d}_{w['id']}.html"
            shutil.copyfile(share, os.path.join(root, page))
            r = w.get("result") or {}
            photo = (w.get("blender_files") or {}).get("render")  # Blender 拍的 3D 模型照 (乾淨、攝影棚打光); 沒有就補拍
            if not (photo and os.path.isfile(photo)):
                try:
                    photo = self.blender_run(w, "render")
                except RpcError as e:
                    self.log(f"  · {w.get('desc') or w['name']}：拍 3D 模型照失敗，改用轉 3D 的預覽圖（{e}）")
                    photo = None
            thumb = next((p for p in (photo, r.get("preview_big"), r.get("preview")) if p and os.path.isfile(p)), "")
            img = ""
            if thumb:
                img = f"{i + 1:02d}_{w['id']}{os.path.splitext(thumb)[1]}"
                shutil.copyfile(thumb, os.path.join(root, img))
            size = r.get("size_mm") or []
            meta = " · ".join(x for x in [
                f"高 {size[2]:.0f} mm" if len(size) == 3 else "", f"{len(r.get('palette') or [])} 色" if r.get("palette") else ""] if x)
            tags = "".join(f"<span class='tag'>#{esc(t)}</span>" for t in w.get("tags") or [])
            sw = "".join(f"<i style='background:{esc(c)}'></i>" for c in (r.get("palette") or [])[:16])
            img_tag = f"<img src='{img}' alt='' loading='lazy'>" if img else ""
            cards.append(f"<a class='card' href='{page}'><div class='th'>{img_tag}"
                         f"<span class='go'>⟳ 3D</span></div><div class='tx'><b>{esc(w.get('desc') or w['name'])}</b>"
                         f"<div class='m'>{esc(meta)}</div><div class='sw'>{sw}</div>{tags}</div></a>")
        html = f"""<!doctype html><html lang="zh-Hant"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>{esc(title)}</title>
<style>
body{{margin:0;font-family:"Segoe UI","Microsoft JhengHei","PingFang TC","Noto Sans TC",sans-serif;background:#f4f5f8;color:#1f2937}}
header{{padding:36px 24px 18px;text-align:center}} h1{{margin:0;font-size:clamp(24px,5vw,38px)}}
header p{{color:#6b7280;margin:8px 0 0}}
.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:18px;padding:12px 24px 50px;max-width:1300px;margin:0 auto}}
.card{{background:#fff;border-radius:16px;overflow:hidden;text-decoration:none;color:inherit;box-shadow:0 2px 10px rgba(0,0,0,.06);transition:.2s}}
.card:hover{{transform:translateY(-4px);box-shadow:0 10px 28px rgba(0,0,0,.12)}}
.th{{position:relative;aspect-ratio:1;background:radial-gradient(circle at 50% 40%,#fff,#e5e7eb)}}
.th img{{width:100%;height:100%;object-fit:contain}}
.go{{position:absolute;right:10px;bottom:10px;background:#1f2937;color:#fff;border-radius:999px;padding:4px 10px;font-size:12px}}
.tx{{padding:12px 14px 14px}} .tx b{{font-size:15px;line-height:1.4;display:block}} .m{{color:#6b7280;font-size:12.5px;margin-top:3px}}
.sw{{display:flex;gap:3px;flex-wrap:wrap;margin-top:7px}} .sw i{{width:12px;height:12px;border-radius:50%;border:1px solid rgba(0,0,0,.15)}}
.tag{{display:inline-block;margin:7px 5px 0 0;font-size:11.5px;color:#be185d;background:#fce7f3;border-radius:999px;padding:1px 8px}}
footer{{text-align:center;color:#9ca3af;font-size:12px;padding:0 0 30px}}
</style></head><body><header><h1>{esc(title)}</h1><p>{len(works)} 件作品 · 點作品可以 360° 轉著看</p></header>
<div class="grid">{''.join(cards)}</div><footer>Made with Chibi3D Studio · {time.strftime('%Y-%m-%d')}</footer></body></html>"""
        index = os.path.join(root, "index.html")
        with open(index, "w", encoding="utf-8") as f:
            f.write(html)
        with zipfile.ZipFile(root + ".zip", "w", zipfile.ZIP_DEFLATED) as z:
            for fn in sorted(os.listdir(root)):
                z.write(os.path.join(root, fn), os.path.join("作品集", fn))
        self.log(f"🖼 作品集網站：{index}（{len(works)} 個作品；整包 ZIP：{root}.zip，可以直接放上 GitHub Pages、Netlify 等免費網站空間）")
        return index

    # ---------- 備註與標籤
    def set_note(self, w, note, tags):
        w["note"] = (note or "").strip()[:2000]
        clean = []
        for t in tags or []:
            t = str(t).strip().lstrip("#")[:20]
            if t and t not in clean:
                clean.append(t)
        w["tags"] = clean[:12]
        self.save()

    def all_tags(self):
        out = {}
        for w in self.works:
            for t in w.get("tags") or []:
                out[t] = out.get(t, 0) + 1
        return sorted(out.items(), key=lambda x: (-x[1], x[0]))

    def make_blend(self, w):
        return self.blender_run(w, "blend")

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
                    "src2d": [self._img_src(w, im).get("lane") for im in w.get("images") or []],
                    "src3d": self._src3d_lane(w), "runs_n": len(w.get("runs") or []),
                    "lanes3d": [k for k in ("local", "cloud") if k in (w.get("res_paths") or {})],
                    "colors3d": {k: v["colors"] for k, v in self.lane_info(w).items()},
                    "mixes_n": len(w.get("mixes") or []),
                    "blend": w.get("blend") if os.path.isfile(w.get("blend") or "") else None,
                    "blending": self._blend_info(w["id"]),
                    "check": (w.get("checks") or {}).get(w.get("view3d") or "local"),
                    "note": w.get("note") or "", "tags": w.get("tags") or [],
                    "blender_files": {k: v for k, v in (w.get("blender_files") or {}).items() if os.path.isfile(v)},
                    "edited3d": bool((w.get("edits3d") or {}).get(w.get("view3d") or "local")),
                    "phase": w.get("phase", ""), "progress": w.get("progress", 0), "msg": w.get("msg", ""),
                    "fix": w.get("fix", "") if w.get("status") == "error" else "",
                    "detail": w.get("detail", "") if run else "",
                    "elapsed": int(now - w["t0"]) if run and w.get("t0") else 0,
                    "step_elapsed": int(now - w["step_t0"]) if run and w.get("step_t0") else 0,
                    "act": w.get("act") if run else None,
                    "act_age": int(now - w["act_t"]) if run and w.get("act_t") else None,
                    "upd_age": int(now - w.get("upd_t", now)) if run else 0,
                    "from": [im.get("from") for im in w.get("images") or []],
                    "estimate": self.pricing(w) if r and w["id"] == self._sel else None,  # 耗材 + 建議售價
                    "base": w.get("base") if w.get("base") and os.path.isfile(w["base"].get("glb_ams") or "") else None,
                    "estimate_base": self.print_estimate(w, True) if w.get("base") and w["id"] == self._sel else None,
                    "result": {k: r.get(k) for k in ("stl", "3mf", "3mf_raw", "size_mm", "faces", "watertight",
                                                     "palette", "share", "glb_full", "glb_ams",
                                                     "preview", "preview_big", "mid", "mid_big")} if r else None,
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
                "code_stale": code_stale(), "server_started": SERVER_T0,
                "batch": {"total": self.batch_total, "done": self.batch_done},
                "queue_view": {"running": [self._q_info(q, lane) for lane, q in list(self.running_q.items())],
                               "waiting": [self._q_info(q, "local") for q in self.queue]
                               + [self._q_info(q, "cloud") for q in self.cloud_queue],
                               "finished": self.batch_log[::-1]},
                "local_phase": (self.work(self.current) or {}).get("phase", "") if self.current else "",
                "cloud_job": self.cloud_job, "cloud_current": self.cloud_current, "cloud_queue": len(self.cloud_queue),
                "blender": self._blender_path(),
                "power": {"after": self.after_queue, "countdown": max(0, int(self.after_deadline - time.time())) if self.after_deadline else 0,
                          "awake": self.awake},
                "disk_free": self.disk_free(),
                "tags": self.all_tags(),
                "portfolio": self.job_portfolio,
                "cloud_phase": (self.work(self.cloud_current) or {}).get("phase", "") if self.cloud_current else "",
                "trellis_block": trellis_block(),
                "hf_token_set": bool(venv) and os.path.isfile(hf_token_path(venv)),
                "gemini_key_set": has_gemini_key(),
                "meta_key_set": has_meta_key(),
                "antigravity_connected": antigravity_connected(),
                "inbox_dir": os.path.join(s["out"], "antigravity_inbox"),
                "cloud_engines": [dict({"key": k, **v, "lic": lic(k),
                                        "cached": (bool(venv) and cc.cached(venv, v["model_id"], "transformer/diffusion_pytorch_model.safetensors"))
                                        if v["provider"] == "local" else True})
                                  for k, v in cc.CLOUD_ENGINES.items()],
                "cloud_styles": [{"key": k, "name": v[0], "desc": v[1]} for k, v in cc.CLOUD_STYLES.items()],
                "cloud_samples": cc.CLOUD_SAMPLES,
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
def choose_dir(initial="", title="選擇資料夾"):
    script = ("import json, tkinter as tk\nfrom tkinter import filedialog\n"
              "r = tk.Tk(); r.withdraw(); r.attributes('-topmost', True)\n"
              f"p = filedialog.askdirectory(initialdir={initial!r} or None, title={title!r})\n"
              "print(json.dumps(p or ''))\n")
    try:
        out = subprocess.run([cc.base_python(), "-c", script], capture_output=True, text=True, encoding="utf-8",
                             creationflags=NO_WINDOW, timeout=600)
        return json.loads(out.stdout.strip() or '""')
    except Exception:
        return ""


def choose_file(title, types, initial=""):
    """選一個檔案; types = [(說明, "*.a *.b"), …]; 取消回傳空字串"""
    script = ("import json, tkinter as tk\nfrom tkinter import filedialog\n"
              "r = tk.Tk(); r.withdraw(); r.attributes('-topmost', True)\n"
              f"p = filedialog.askopenfilename(initialdir={initial!r} or None, title={title!r}, filetypes={types!r})\n"
              "print(json.dumps(p or ''))\n")
    try:
        out = subprocess.run([cc.base_python(), "-c", script], capture_output=True, text=True, encoding="utf-8",
                             creationflags=NO_WINDOW, timeout=600)
        return json.loads(out.stdout.strip() or '""')
    except Exception:
        return ""


# ---------------------------------------------------------------- 混色: 不屬於任何作品的 3MF (使用者自己選的)
def mixer_recent_paths():
    """最近用混色開過的檔案 (新的在前面, 只留還在的)"""
    return [p for p in S.cfg.get("mixer_recent") or [] if os.path.isfile(p)]


def _same_path(a, b):
    return os.path.normcase(os.path.abspath(a)) == os.path.normcase(os.path.abspath(b))


# ---------------------------------------------------------------- HTTP
def allowed_file(path):
    """/file 只給看: 作品資料夾、imgTo3d 的預覽資料夾、使用者自己選來混色的檔案 (不讓網頁讀任意檔案)"""
    if any(_same_path(path, p) for p in S.cfg.get("mixer_recent") or []):
        return True
    path = os.path.normcase(os.path.abspath(path))
    if path in S.mixer_side:
        return True
    roots = [progress_state.preview_dir()] + [w["dir"] for w in S.works]
    return any(path.startswith(os.path.normcase(os.path.abspath(r)) + os.sep) for r in roots if r)


# ---------------------------------------------------------------- 給網頁呼叫的函式
# 每個函式在 web/api.js 都有一個同樣意思的 JS 函式 (例如 make_model <-> makeModel)。
# 出錯就 raise RpcError("給使用者看的話"), 網頁端會變成例外。
app = webrpc.WebApp(WEB, log=S.log)
# 「網頁還活著」: 只算主視窗的請求。迷你進度視窗或再次啟動時檢查現有服務的請求不算在內
MINI_CALLS = ("/rpc/get_mini_state", "/rpc/dismiss_mini", "/rpc/open_window", "/rpc/server_ping")
app.on_request = lambda path="": None if path in MINI_CALLS else setattr(S, "last_ping", time.time())
app.file_route("/file", allowed_file)


# 3MF 混色調色盤已移植進 web/mixer/ (原本是獨立專案 3mf-color-mixer): 一般靜態檔,
# 由「超精緻 3D」頁面中間的「🎨 混色」檢視載入 (web/mixer/mx_host.js, 放在 Shadow DOM 裡)
S.emit = app.emit  # Studio 做完工作時通知網頁 (job_done 事件)


def _work(work_id):
    w = S.work(work_id)
    if not w:
        raise RpcError("找不到這個作品（可能已經被移除）")
    return w


def _ready(gen=True, make3d=False, preset3d=None, engine=None):
    """環境就緒、模型授權符合, 才能開始 AI 工作"""
    if not S.env["ok"]:
        raise RpcError("環境還沒準備好（右下角「環境設定」）")
    why = S.check_licenses(gen=gen, make3d=make3d, preset3d=preset3d, engine=engine)
    if why:
        raise RpcError(why)


def _enqueue(kind, w, **kw):
    if S.job == "move":
        raise RpcError("正在搬移作品，等它結束再試")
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
        w["bases"] = {}
    w["chosen"] = int(index)
    S._refresh_result(w)
    S.save()


# ---------- 3D
@app.expose
def make_model(work_id: str, restart: bool = False, preset3d: str = None) -> None:
    """把選中的概念圖轉成 3D 列印模型 (restart: 不重用上次的去背 / 形狀 / 貼圖; preset3d: 可指定本次 3D 參數組)"""
    _ready(gen=False, make3d=True, preset3d=preset3d)
    _enqueue("3d", _work(work_id), restart=bool(restart), preset3d=preset3d)


@app.expose
def recolor_3d(work_id: str, palette: list, edits: dict = None) -> None:
    """3D 編輯: 換印材顏色 (palette: 每個印材的新顏色) + 手動塗色 / 取代 (edits: {"add": [...], "ops": [...]})"""
    _ready(gen=False)
    w = _work(work_id)
    if not w.get("result"):
        raise RpcError("要先轉成 3D 才能編輯")
    pal = [str(c) for c in (palette or [])]
    if not pal or not all(re.fullmatch(r"#[0-9A-Fa-f]{6}", c) for c in pal):
        raise RpcError("顏色格式不對（要 #RRGGBB）")
    _enqueue("recolor", w, palette=pal, edits=edits or None)


@app.expose
def reoutput_3d(work_id: str) -> None:
    """用目前的分色數 / 成品高度重新輸出「目前檢視的那份」3D (去背、形狀、貼圖、雲端模型都沿用, 不加 --restart)"""
    _ready(gen=False)
    w = _work(work_id)
    info = S.lane_info(w).get(w.get("view3d") or "local")
    if not w.get("result") or not info:
        raise RpcError("要先轉成 3D")
    _enqueue("3d", w, restart=False, preset3d=info["preset"], reuse=True)


@app.expose
def revert_3d(work_id: str) -> None:
    """3D 編輯: 還原成轉換時的原始結果 (丟掉所有換色 / 塗色)"""
    w = _work(work_id)
    if not S.has_edit_backup(w):
        raise RpcError("這份 3D 還沒編輯過，不用還原")
    _enqueue("revert3d", w)


@app.expose
def reconvert_colors(fav_only: bool = False, work_id: str = "") -> dict:
    """全部重轉分色數: 已經轉好的 3D (本機、雲端各算一份) 分色數跟目前設定不同的, 排入佇列重轉。
    不加 --restart: 去背、形狀、AI 貼圖、TRELLIS 雲端模型都沿用, 只重做封口、分色、輸出 STL / 3MF。→ {queued, copies, colors}"""
    _ready(gen=False)
    want = int(S.settings()["colors"])
    queued, copies = [], 0
    if work_id:  # 右鍵選單: 只重轉這一個作品
        w = _work(work_id)
        if w.get("status") in ("running", "queued"):
            raise RpcError("這個作品正在處理或排隊中，等一下再重新分色")
    for w in ([_work(work_id)] if work_id else list(reversed(S.works))):  # 跟清單一樣由上往下
        if fav_only and not work_id and not w.get("fav"):
            continue
        if w.get("status") in ("running", "queued") or not w.get("result"):
            continue
        info = S.lane_info(w)
        todo = [lane for lane, v in info.items() if v["colors"] != want]
        if not todo:
            continue
        view = w.get("view3d")
        todo.sort(key=lambda l: l == view)  # 目前檢視的那份最後做, 做完畫面停在原本那份
        presets = [info[l]["preset"] for l in todo]
        if S.enqueue("3d", w, restart=False, preset3d=presets[0], chain=presets[1:]):
            queued.append(w["id"])
            copies += len(todo)
    return {"queued": len(queued), "copies": copies, "colors": want, "ids": queued}


@app.expose
def convert_unconverted_works(preset3d: str = None, include_errors: bool = True, fav_only: bool = False) -> dict:
    """一次把作品清單裡所有『已有圖片、但還沒有這個引擎那一份 3D』的作品排入佇列依序轉換（轉換期間可即時看進度，也可關閉視窗在背景續跑，下次啟動自動重連）。
    本機、雲端兩份 3D 分開算: 選雲端 TRELLIS 時, 只有本機 3D 的作品也算「還沒轉」(轉好兩份並存), 反之亦然"""
    _ready(gen=False, make3d=True, preset3d=preset3d)
    s = S.settings()
    preset = preset3d if preset3d in cc.PRESETS_3D else s["preset3d"]
    ok, why_lic = S.license_ok(licensing.PRESET_COMPONENT[preset])
    if not ok:
        raise RpcError(f"{licensing.COMPONENTS[licensing.PRESET_COMPONENT[preset]]['name']}：{why_lic}")
    if preset == "trellis":
        st = check_trellis_status()
        if not st["ok"]:
            raise RpcError(f"TRELLIS 雲端目前無法使用：{st['msg']}" + (f"（{st['fix']}）" if st.get("fix") else ""))

    lane = "cloud" if preset == "trellis" else "local"
    queued_ids = []
    with S.lock:
        # 依清單顯示順序（最新在最前 -> 維持由上往下轉換）挑出有圖片且尚無可用 3D 模型的作品
        candidates = list(reversed(S.works))
    for w in candidates:
        if fav_only and not w.get("fav"):
            continue
        imgs = [im for im in (w.get("images") or []) if os.path.isfile(im.get("path", ""))]
        if not imgs:
            continue
        S._refresh_result(w)
        if (w.get("res_paths") or {}).get(lane) or (w.get("result") and S._src3d_lane(w) == lane
                                                    and not w.get("res_paths")):
            continue  # 已經有這一份 (本機 / 雲端) 3D
        st_now = w.get("status", "idle")
        if st_now in ("running", "queued"):
            continue
        if st_now == "error" and not include_errors:
            continue
        if w.get("chosen") is None or not (0 <= int(w["chosen"]) < len(w.get("images") or [])):
            # 若還沒選中哪張圖，自動挑分數最高或第 1 張
            best_i = max(range(len(w["images"])), key=lambda i: w["images"][i].get("score", -1)) if s["auto_pick"] else 0
            w["chosen"] = best_i
        if S.enqueue("3d", w, restart=False, preset3d=preset):
            queued_ids.append(w["id"])
    if queued_ids:
        S.save()
        S.log(f"📦 已一次排入 {len(queued_ids)} 個未轉換作品至 3D 佇列（引擎：{cc.PRESETS_3D[preset][0]}；關閉視窗也會在背景繼續完成）")
    return {"queued": len(queued_ids), "ids": queued_ids, "preset3d": preset, "lane": lane}


@app.expose
def get_work_details(work_id: str) -> dict:
    """作品「內容」: 每張圖的來源（本機 / 雲端 / 上傳）、每一次生圖 / 轉 3D 的引擎、參數、各步驟耗時"""
    w = _work(work_id)
    runs = [dict(r) for r in (w.get("runs") or [])]
    kinds = {r.get("kind") for r in runs}
    g = w.get("gen") or {}
    if "gen2d" not in kinds and g:  # 舊作品: 從概念圖資訊推回來
        src = S._img_src(w, (w.get("images") or [{}])[0])
        runs.insert(0, {"id": "legacy-gen", "kind": "gen2d", "legacy": True, "lane": src.get("lane"),
                        "engine_name": g.get("model") or src.get("engine_name"), "sec": g.get("sec"),
                        "status": "done", "t_start": w.get("created"), "device": g.get("device") or "",
                        "params": {k: g.get(k) for k in ("steps", "size", "seed") if g.get(k) is not None},
                        "result": {"prompt": g.get("prompt"), "images": len(w.get("images") or [])}, "steps": []})
    r3 = w.get("result")
    if "3d" not in kinds and r3:
        p = w.get("preset3d")
        runs.append({"id": "legacy-3d", "kind": "3d", "legacy": True, "lane": S._src3d_lane(w),
                     "engine": p, "engine_name": cc.PRESETS_3D[p][0] if p in cc.PRESETS_3D else "（未記錄）",
                     "sec": None, "status": "done", "params": {}, "steps": [],
                     "result": {k: r3.get(k) for k in ("faces", "size_mm", "watertight", "palette", "stl", "3mf")}})
    for r in runs:
        r["kind_name"] = RUN_KIND_NAME.get(r.get("kind"), r.get("kind"))
    imgs = [{"path": im["path"], "src": S._img_src(w, im), "score": im.get("score"), "seed": im.get("seed"),
             "notes": im.get("notes") or []} for im in w.get("images") or []]
    total = sum(float(r.get("sec") or 0) for r in runs)
    return {"id": w["id"], "name": w["name"], "desc": w.get("desc", ""), "dir": w["dir"], "created": w.get("created"),
            "style": w.get("style"), "chosen": w.get("chosen"), "images": imgs, "runs": runs,
            "total_sec": round(total, 1), "src3d": S._src3d_lane(w),
            "result": {k: r3.get(k) for k in ("faces", "size_mm", "watertight", "palette", "stl", "3mf")} if r3 else None}


@app.expose
def add_base(work_id: str) -> None:
    """依設定加底座 / 鑰匙圈掛環 (另存新檔)"""
    _ready(gen=False)
    w = _work(work_id)
    if not w.get("result"):
        raise RpcError("要先轉成 3D 才能加底座")
    _enqueue("base", w)


@app.expose
def stop_all(target: str = "all") -> None:
    """停止工作: target='all' 全部停止, '3d' 只停 3D 佇列, 'cloud' 只停雲端生圖佇列"""
    S.stop(target=target or "all")


# ---------- 作品管理
@app.expose
def toggle_favorite(work_id: str) -> bool:
    """收藏 / 取消收藏, 回傳新的狀態"""
    w = _work(work_id)
    w["fav"] = not w.get("fav")
    S.save()
    return w["fav"]


def _recycle(files):
    """丟到資源回收筒 (SHFileOperationW + FOF_ALLOWUNDO, 可以救回來); 失敗的直接刪"""
    import ctypes
    from ctypes import wintypes

    class SHFILEOPSTRUCTW(ctypes.Structure):
        _fields_ = [("hwnd", wintypes.HWND), ("wFunc", wintypes.UINT), ("pFrom", wintypes.LPCWSTR),
                    ("pTo", wintypes.LPCWSTR), ("fFlags", ctypes.c_ushort), ("fAnyOperationsAborted", wintypes.BOOL),
                    ("hNameMappings", ctypes.c_void_p), ("lpszProgressTitle", wintypes.LPCWSTR)]
    files = [os.path.abspath(f) for f in files if os.path.exists(f)]
    for i in range(0, len(files), 200):
        chunk = files[i:i + 200]
        op = SHFILEOPSTRUCTW(None, 3, "\0".join(chunk) + "\0\0", None, 0x40 | 0x10 | 0x400 | 0x4, False, None, None)
        if ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op)) != 0:
            for f in chunk:
                try:
                    os.remove(f)
                except OSError:
                    pass


@app.expose
def rename_work(work_id: str, desc: str) -> bool:
    """改作品名稱 (清單上顯示的描述); 資料夾和檔名不動"""
    if not S.rename_work(_work(work_id)["id"], desc):
        raise RpcError("名稱不能是空的")
    return True


@app.expose
def undo_remove(work_id: str) -> bool:
    """復原剛剛「從清單移除」的作品 (10 分鐘內, 放回原位)"""
    if not S.undo_remove(work_id):
        if S.work(work_id):
            raise RpcError("這個作品已經在清單裡了")
        raise RpcError("超過 10 分鐘，已經不能復原（作品檔案還在資料夾裡，可以從「🧹 空間與備份」用每日備份還原清單）")
    return True


@app.expose
def print_check(work_id: str) -> dict:
    """列印前健檢 → {which, level: ok/warn/bad, summary, items: [{key, level, title, detail, fix}]}"""
    if not S.env["ok"]:
        raise RpcError("環境還沒準備好（右下角「環境設定」），健檢要用到 3D 環境")
    return S.print_check(_work(work_id))


@app.expose
def list_backups() -> list:
    """作品清單的每日備份 → [{name, date, count, bytes}] (新的在前)"""
    return S.list_backups()


@app.expose
def restore_backup(name: str) -> int:
    """用某一天的備份還原作品清單 (目前的會先另存一份); 回傳作品數"""
    return S.restore_backup(name)


@app.expose
def storage_usage() -> dict:
    """各項目佔多少空間 → {works, previews, orphans, logs, reports: {count, bytes}}"""
    return S.storage_usage()


@app.expose
def clean_storage() -> dict:
    """清理: 沒人用的預覽快取、3 天前的日誌、問題回報 zip 丟資源回收筒 → {files, bytes}"""
    return S.clean_storage()


@app.expose
def save_screenshot(work_id: str, data_b64: str) -> str:
    """3D 檢視的截圖 (PNG base64) 存進作品資料夾 → 路徑"""
    w = _work(work_id)
    raw = base64.b64decode((data_b64 or "").split(",")[-1])
    if not raw.startswith(b"\x89PNG"):
        raise RpcError("截圖格式不對")
    os.makedirs(w["dir"], exist_ok=True)
    p = os.path.join(w["dir"], f"{w['name']}_截圖_{time.strftime('%Y%m%d-%H%M%S')}.png")
    with open(p, "wb") as f:
        f.write(raw)
    S.log(f"📷 已存 3D 截圖：{p}")
    return p


@app.expose
def set_after_queue(mode: str) -> str:
    """佇列做完後: none / sleep / shutdown (做一次就回到 none)"""
    if mode not in ("none", "sleep", "shutdown"):
        raise RpcError("不認得的選項")
    S.after_queue, S.after_deadline = mode, 0
    S.log(f"⏻ 佇列做完後：{ {'none': '不動作', 'sleep': '睡眠', 'shutdown': '關機'}[mode] }")
    if mode != "none" and not S.busy():
        S.log("（目前沒有工作在跑：下一批工作做完才會執行）")
    return mode


@app.expose
def cancel_after_queue() -> None:
    """取消倒數中的睡眠 / 關機"""
    S.after_queue, S.after_deadline = "none", 0
    S.log("⏻ 已取消做完後的睡眠／關機")


@app.expose
def set_note(work_id: str, note: str = "", tags: list = None) -> dict:
    """作品備註與標籤 (標籤最多 12 個、每個 20 字)"""
    w = _work(work_id)
    S.set_note(w, note, tags or [])
    return {"note": w["note"], "tags": w["tags"]}


@app.expose
def batch_works(ids: list, action: str) -> dict:
    """多選批次: fav / unfav / remove (只從清單移除) / check (列印前健檢) / export (作品包 zip) → {ok, fail, why}"""
    ok, fail, why, out = 0, 0, "", []
    for wid in ids or []:
        w = S.work(wid)
        if not w:
            continue
        try:
            if action in ("fav", "unfav"):
                w["fav"] = action == "fav"
            elif action == "remove":
                good, msg = S.remove(wid, False)
                if not good:
                    raise RpcError(msg)
            elif action == "check":
                if not w.get("result"):
                    raise RpcError("還沒有 3D")
                r = S.print_check(w)
                out.append({"id": wid, "name": w.get("desc") or w["name"], "level": r["level"], "summary": r["summary"]})
            elif action == "export":
                if not S.export(wid):
                    raise RpcError("還沒有 3D")
            else:
                raise RpcError("不認得的批次動作")
            ok += 1
        except Exception as e:
            fail += 1
            why = str(e)
    S.save()
    return {"ok": ok, "fail": fail, "why": why, "results": out}


@app.expose
def make_portfolio(ids: list = None, title: str = "") -> dict:
    """作品集網站 (背景): ids 沒給 = 所有收藏且有 3D 的作品。每個作品一頁互動 3D + 首頁卡片 (3D 模型照) → 做完送 job_done 並用瀏覽器打開"""
    works = [S.work(i) for i in ids] if ids else [w for w in S.works if w.get("fav")]
    works = [w for w in works if w and w.get("result")]
    if not works:
        raise RpcError("沒有可以放的作品：先把作品加入收藏 ★（或多選），而且要有 3D")
    if not cc.detect_blender(S.cfg):
        raise RpcError("找不到 Blender：作品集要用 Blender 產生互動 3D，請先安裝")
    if S.job_portfolio:
        raise RpcError("作品集正在做，等它做完")

    def job():
        S.job_portfolio = {"done": 0, "total": len(works)}
        try:
            out = S.make_portfolio(works, title or "我的 3D 公仔作品集")
            os.startfile(out)
            S.emit("job_done", {"id": "", "phase": "做作品集網站", "status": "done", "name": f"{len(works)} 個作品", "path": out})
        except Exception as e:
            S.log(f"!! 作品集：{e}")
            S.emit("job_done", {"id": "", "phase": "做作品集網站", "status": "error", "name": "作品集", "msg": str(e)})
        finally:
            S.job_portfolio = None

    threading.Thread(target=job, daemon=True).start()
    return {"count": len(works)}


@app.expose
def remove_work(work_id: str, delete_files: bool = False) -> None:
    """從清單移除 (delete_files: 連資料夾和 3D 預覽一起刪)"""
    ok, why = S.remove(work_id, bool(delete_files))
    if not ok:
        raise RpcError(why)


# ---------- 網頁設定 (localStorage) 存到硬碟: App 視窗是 Edge InPrivate + 每次隨機 port, 瀏覽器自己存的每次重啟都會清空
UI_STORE = os.path.join(cc.CFG_DIR, "ui_store.json")
UI_STORE_MAX = 30 * 1024 * 1024  # 全部加起來的上限 (混色會依檔名記住未匯出的塗色)
_ui_lock = threading.Lock()
_ui_cache = None


def _ui_load():
    global _ui_cache
    if _ui_cache is None:
        try:
            with open(UI_STORE, encoding="utf-8") as f:
                d = json.load(f)
            _ui_cache = d if isinstance(d, dict) else {}
        except (OSError, ValueError):
            _ui_cache = {}
    return _ui_cache


def _ui_save():
    tmp = UI_STORE + ".tmp"
    os.makedirs(os.path.dirname(UI_STORE), exist_ok=True)
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(_ui_cache, f, ensure_ascii=False)
    os.replace(tmp, UI_STORE)


@app.expose
def ui_store_get_all() -> dict:
    """網頁開啟時把存著的設定灌回 localStorage (web/uistore.js)"""
    with _ui_lock:
        return dict(_ui_load())


@app.expose
def ui_store_set(items: dict = None, remove: list = None) -> bool:
    """網頁改了 localStorage: items = {key: value}, remove = [key, ...]"""
    with _ui_lock:
        d = _ui_load()
        for k, v in (items or {}).items():
            if isinstance(k, str) and isinstance(v, str):
                d[k] = v
        for k in remove or []:
            d.pop(k, None)
        if sum(len(k) + len(v) for k, v in d.items()) > UI_STORE_MAX:
            raise RpcError("網頁設定太大，沒有存到硬碟")
        _ui_save()
    return True


def _mixer_file(path):
    return {"path": path, "name": os.path.basename(path), "dir": os.path.dirname(path),
            "size": os.path.getsize(path), "time": os.path.getmtime(path)}


@app.expose
def mixer_recent() -> list:
    """最近用混色開過的檔案 => [{path, name, dir, size, time}] (新的在前面)"""
    return [_mixer_file(p) for p in mixer_recent_paths()]


@app.expose
def open_mixer_file(path: str = "") -> dict:
    """選一個 3MF / blend / glb / obj 來混色 (path 空白 = 跳出選檔視窗; 有給 = 重開最近的檔案) => {path, name, dir, …}; 取消 = None"""
    recent = mixer_recent_paths()
    if path:
        if not any(_same_path(path, p) for p in S.cfg.get("mixer_recent") or []):
            raise RpcError("這個檔案不在最近開啟的清單裡")
        if not os.path.isfile(path):
            raise RpcError("檔案已經不在了：" + path)
    else:
        path = choose_file("選擇要混色的檔案", [("3MF / Blender / GLB / OBJ", "*.3mf *.blend *.glb *.obj")], os.path.dirname(recent[0]) if recent else "")
        if not path:
            return None
    path = os.path.abspath(path)
    if not path.lower().endswith((".3mf", ".blend", ".glb", ".obj")):
        raise RpcError("只能開 .3mf、.blend、.glb、.obj")
    S.cfg["mixer_recent"] = ([path] + [p for p in recent if not _same_path(p, path)])[:10]
    cc.save_cfg(S.cfg)
    return _mixer_file(path)


@app.expose
def mixer_side_files(path: str) -> list:
    """混色開的 OBJ 用到的 .mtl 和貼圖 => [{name, path}]。只找 OBJ 那個資料夾 (含子資料夾) 裡、檔案有寫到的"""
    path = os.path.abspath(path)
    if not path.lower().endswith(".obj") or not os.path.isfile(path) or not allowed_file(path):
        raise RpcError("這個檔案不在最近開啟的清單裡")
    root = os.path.dirname(path)
    top = os.path.normcase(os.path.realpath(root)).rstrip(os.sep) + os.sep

    def text(b):
        try:
            return b.decode("utf-8").strip().strip('"')
        except UnicodeDecodeError:
            return b.decode("mbcs" if os.name == "nt" else "latin-1", "replace").strip().strip('"')

    def find(ref, base, exts):
        ref = re.sub(r"^(-\w+(\s+(-?[\d.]+|on|off))+\s+)+", "", ref)  # 貼圖前面可能有 -s 1 1 1 這種選項
        for r in dict.fromkeys((ref, re.split(r"[\\/]", ref)[-1])):
            p = os.path.abspath(os.path.join(base, r)) if r else ""
            if p.lower().endswith(exts) and os.path.isfile(p) and os.path.normcase(os.path.realpath(p)).startswith(top):
                return p
        return ""

    out = {}
    with open(path, "rb") as f:
        libs = {text(ln.strip()[6:]) for ln in f if ln.lstrip()[:6].lower() == b"mtllib"}
    for lib in libs:
        m = find(lib, root, (".mtl",))
        if not m or os.path.getsize(m) > 20e6:
            continue
        out[m] = os.path.basename(m)
        with open(m, "rb") as f:
            for ln in f:
                if ln.lstrip()[:6].lower() == b"map_kd":
                    p = find(text(ln.strip()[6:]), os.path.dirname(m), (".png", ".jpg", ".jpeg", ".webp", ".bmp"))
                    if p:
                        out[p] = os.path.basename(p)
    S.mixer_side.update(os.path.normcase(p) for p in out)
    return [{"name": n, "path": p} for p, n in out.items()]


@app.expose
def clear_mixer_recent() -> None:
    """清除混色的最近開啟清單 (不會刪檔案)"""
    S.cfg["mixer_recent"] = []
    cc.save_cfg(S.cfg)


@app.expose
def save_mixer_file(name: str, data: str, dir: str = "", work_id: str = "", reveal: bool = True) -> str:
    """混色調色盤匯出的 3MF (base64) 存到作品資料夾 (自己選的檔案存在原檔旁邊, 其他存到「下載」), 在檔案總管選取它 (reveal); 回傳路徑"""
    name = re.sub(r'[\\/:*?"<>|]', "_", os.path.basename(name or "mixed.3mf")).strip() or "mixed.3mf"
    if not name.lower().endswith((".3mf", ".png", ".json", ".zip")):
        name += ".3mf"
    d = os.path.abspath(dir) if dir else ""
    ok_dirs = [w["dir"] for w in S.works] + [os.path.dirname(p) for p in S.cfg.get("mixer_recent") or []]
    if not (d and os.path.isdir(d) and any(_same_path(d, x) for x in ok_dirs)):
        d = downloads_dir()
    os.makedirs(d, exist_ok=True)
    base, ext = os.path.splitext(name)
    dst, i = os.path.join(d, name), 2
    while os.path.exists(dst):  # 不覆蓋: xxx(2).3mf
        dst = os.path.join(d, f"{base}({i}){ext}")
        i += 1
    with open(dst, "wb") as f:
        f.write(base64.b64decode(data))
    S.log(f"混色調色盤已存檔：{dst}")
    w = S.work(work_id) if work_id else None
    if w and dst.lower().endswith(".3mf"):  # 記進作品: 清單小圖示、右鍵「內容」、匯出作品包
        kind = "edited" if re.search(r"-(edited|Bambu專案|一般3MF)(\(\d+\))?\.3mf$", dst, re.I) else "converted"
        now = time.time()
        # 沒存過的作品從清單讀回來是 None (不是沒有這個欄位): setdefault 會拿到 None
        w["mixes"] = ((w.get("mixes") or []) + [{"path": dst, "kind": kind, "t": now, "lane": w.get("view3d")}])[-30:]
        run = S._new_run("mix", "mixer", "3MF 混色調色盤（" + ("改色後匯出" if kind == "edited" else "轉成混色專案") + "）",
                         "local", file=os.path.basename(dst))
        run.update(status="done", t_start=now, t_end=now, sec=0, result={"3mf": dst}, steps=[])
        S._add_run(w, run)
        S.save()
    S.mixer_saved.add(os.path.normcase(dst))
    if reveal:
        cc.open_folder_focused(dst, select_file=True)
    return dst


@app.expose
def open_in_bambu(path: str) -> str:
    """用 Bambu Studio 開啟混色剛匯出的 3MF; 沒裝在平常的位置就請使用者指定 bambu-studio.exe。回傳 exe 路徑, 取消 = 空字串"""
    path = os.path.abspath(path)
    if os.path.normcase(path) not in S.mixer_saved or not os.path.isfile(path):
        raise RpcError("找不到剛匯出的檔案，請再匯出一次")
    exe = cc.detect_bambu(S.cfg)
    if not exe:
        exe = choose_file("找不到 Bambu Studio，請選擇 bambu-studio.exe", [("Bambu Studio", "bambu-studio.exe")])
        if not exe:
            return ""
        exe = os.path.abspath(exe)
        if os.path.basename(exe).lower() != "bambu-studio.exe":
            raise RpcError("選到的不是 bambu-studio.exe")
        S.cfg["bambu"] = exe
        cc.save_cfg(S.cfg)
    try:
        subprocess.Popen([exe, path], cwd=os.path.dirname(exe), close_fds=True)
    except OSError as e:
        raise RpcError(f"Bambu Studio 開不起來：{e}")
    S.log(f"用 Bambu Studio 開啟：{path}")
    return exe


@app.expose
def set_view3d(work_id: str, lane: str) -> None:
    """選擇要看本機 ("local") 還是雲端 ("cloud") 產生的 3D 模型 (兩份都保留)"""
    w = _work(work_id)
    if w.get("status") == "running":
        raise RpcError("這個作品正在處理中，等一下再切換")
    if not S.set_view3d(w, lane):
        raise RpcError("這個作品沒有這一份 3D 模型")
    S.save()


@app.expose
def dismiss_error(work_id: str) -> None:
    """關掉作品的錯誤訊息 (看過了)"""
    w = _work(work_id)
    if w.get("status") == "error":
        w.update(status="idle", msg="", detail="", fix="")


@app.expose
def queue_to_front(work_id: str) -> None:
    """排隊中的工作改成下一個就做"""
    if not S.to_front(work_id):
        raise RpcError("這個工作已經開始或不在佇列裡")


@app.expose
def cancel_queued(work_id: str) -> None:
    """取消還沒開始執行的排隊工作 (作品留在清單)"""
    ok, why = S.dequeue(work_id)
    if not ok:
        raise RpcError(why)
    S.save()


@app.expose
def export_work(work_id: str) -> str:
    """匯出作品包 zip, 在檔案總管選取它並切換焦點; 回傳 zip 路徑。
    還沒轉過 Blender 專案就先轉一份放進去 (找不到 Blender 或轉失敗: 照樣打包, 只是沒有 .blend)"""
    w = _work(work_id)
    if w.get("result") and not os.path.isfile(w.get("blend") or "") and cc.detect_blender(S.cfg):
        try:
            S.make_blend(w)
        except RpcError as e:
            S.log(f"作品包不含 Blender 專案：{e}")
    dst = S.export(work_id)
    if not dst:
        raise RpcError("這個作品還沒有 3D 模型")
    cc.open_folder_focused(dst, select_file=True)
    return dst


def _open_blender(path):
    blender = cc.detect_blender(S.cfg)
    if not blender:
        raise RpcError("找不到 Blender：請先安裝 Blender，或在設定裡指定 blender.exe 的位置")
    subprocess.Popen([blender, path], cwd=os.path.dirname(path))


@app.expose
def export_blend(work_id: str) -> str:
    """把作品存成 Blender 專案 (.blend, 分色 + 全彩兩個物件), 存好直接用 Blender 開啟; 回傳 .blend 路徑"""
    w = _work(work_id)
    out = S.make_blend(w)
    _open_blender(out)
    return out


def _blender_after(task, path):
    """Blender 做完: 專案用 Blender 開、圖和影片用預設程式開、匯出的檔在檔案總管選取"""
    if task == "blend":
        _open_blender(path)
    elif task in ("render", "video", "share"):  # 圖、影片用預設程式; 分享網頁用瀏覽器
        os.startfile(path)
    else:
        cc.open_folder_focused(path, select_file=True)


@app.expose
def blender_task(work_id: str, task: str, fmt: str = "") -> dict:
    """在背景用 Blender 處理作品 (task: blend / render / video / export, export 要給 fmt: usdz / glb / fbx / obj)。
    馬上回傳 {label}; 做完送 job_done 事件 (失敗時帶 msg), 並自動開啟結果"""
    w = _work(work_id)
    if task not in S.BLENDER_TASKS or (task == "export" and fmt not in S.EXPORT_FMTS):
        raise RpcError("不認得的 Blender 工作")
    if not cc.detect_blender(S.cfg):
        raise RpcError("找不到 Blender：請先安裝 Blender，或在設定裡指定 blender.exe 的位置")
    if not w.get("result"):
        raise RpcError("要先轉成 3D 才能用 Blender 處理")
    if w["id"] in S._blending:
        raise RpcError(f"這個作品的「{S._blending[w['id']]['label']}」還在跑，等它做完再試")
    label = S.blender_label(task, fmt)
    name = w.get("desc") or w["name"]

    def job():
        try:
            out = S.blender_run(w, task, fmt)
            _blender_after(task, out)
            S.emit("job_done", {"id": w["id"], "phase": label, "status": "done", "name": name, "path": out})
        except Exception as e:  # RpcError 或開檔失敗: 告訴網頁原因
            S.log(f"!! {label}：{e}")
            S.emit("job_done", {"id": w["id"], "phase": label, "status": "error", "name": name, "msg": str(e)})

    threading.Thread(target=job, daemon=True).start()
    return {"label": label}


@app.expose
def blender_info() -> dict:
    """Blender 狀態 (說明頁、選單用): {path, formats: {fmt: 說明}}"""
    return {"path": cc.detect_blender(S.cfg) or "", "formats": S.EXPORT_FMTS}


@app.expose
def open_blend(work_id: str) -> str:
    """用 Blender 開啟作品上次轉出的 .blend"""
    w = _work(work_id)
    p = w.get("blend") or ""
    if not os.path.isfile(p):
        raise RpcError("找不到上次轉出的 Blender 專案，請重新轉一次")
    _open_blender(p)
    return p


@app.expose
def choose_blender() -> str:
    """選 blender.exe 的位置 (自動找不到時用); 取消 = 目前的設定不變, 回傳現在用的路徑"""
    cur = cc.detect_blender(S.cfg) or ""
    p = choose_file("選擇 blender.exe", [("Blender", "blender.exe")], os.path.dirname(cur))
    if p:
        if os.path.basename(p).lower() != "blender.exe":
            raise RpcError("請選 blender.exe")
        S.cfg["blender"] = os.path.abspath(p)
        cc.save_cfg(S.cfg)
        S._blender_cache = None
    return cc.detect_blender(S.cfg) or ""


@app.expose
def open_folder(path: str) -> None:
    """在檔案總管開啟檔案所在的資料夾（若傳入檔案則直接反白選取該檔案），並將焦點切到檔案總管"""
    if path and os.path.exists(path):
        cc.open_folder_focused(path)


@app.expose
def open_url(url: str) -> None:
    """用瀏覽器開網址 (只允許 http / https)，並將焦點切到瀏覽器視窗"""
    if str(url).lower().startswith(("https://", "http://")):
        cc.open_url_focused(url)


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


def _hf_token() -> str:
    venv = S.cfg.get("venv", "")
    p = hf_token_path(venv) if venv else ""
    if p and os.path.isfile(p):
        try:
            with open(p, encoding="utf-8") as f:
                return f.read().strip()
        except OSError:
            pass
    return ""


@app.expose
def check_trellis_status() -> dict:
    """快速預檢 Hugging Face TRELLIS 雲端 Space 狀態與 HF Token 有效性（約 0.5 秒，不消耗 ZeroGPU 額度）"""
    import trellis_cloud
    return trellis_cloud.check_status(token=_hf_token())


_trellis_block = [0.0, None]


def trellis_block():
    """不連網就知道 TRELLIS 現在不能用的原因 {msg, fix} 或 None (每秒輪詢都會問: 10 秒看一次檔案)"""
    if time.time() - _trellis_block[0] > 10:
        import trellis_cloud
        r = trellis_cloud.check_status(token=_hf_token(), offline=True)
        _trellis_block[:] = [time.time(), None if r["ok"] else {"msg": r["msg"], "fix": r["fix"]}]
    return _trellis_block[1]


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
def save_gemini_key(api_key: str = "") -> bool:
    """存 Google Gemini API Key (供 Nano Banana 雲端超精緻 3D 生圖使用)。空字串 = 刪掉。回傳現在有沒有設定"""
    api_key = (api_key or "").strip()
    if not api_key:
        if os.path.isfile(cc.GEMINI_KEY_FILE):
            os.remove(cc.GEMINI_KEY_FILE)
        S.log("已移除 Google Gemini API Key")
        return has_gemini_key()
    if len(api_key) < 20 or any(ch.isspace() for ch in api_key):
        raise RpcError("API Key 格式不對：請到 Google AI Studio (aistudio.google.com/apikey) 複製完整的 AIza... 金鑰")
    os.makedirs(os.path.dirname(cc.GEMINI_KEY_FILE), exist_ok=True)
    with open(cc.GEMINI_KEY_FILE, "w", encoding="utf-8") as f:
        f.write(api_key)
    S.log("已儲存 Google Gemini API Key")  # 不寫金鑰本身
    return True


@app.expose
def save_meta_key(api_key: str = "") -> bool:
    """存 Meta Model API 金鑰 (Muse Image 2 生圖)。空字串 = 刪掉。回傳現在有沒有設定"""
    api_key = (api_key or "").strip()
    if not api_key:
        if os.path.isfile(cc.META_KEY_FILE):
            os.remove(cc.META_KEY_FILE)
        S.log("已移除 Meta Model API 金鑰")
        return has_meta_key()
    if len(api_key) < 16 or any(ch.isspace() for ch in api_key):
        raise RpcError("金鑰格式不對：請到 dev.meta.ai 的 API keys 頁面複製完整的金鑰（LLM_ 開頭）")
    os.makedirs(os.path.dirname(cc.META_KEY_FILE), exist_ok=True)
    with open(cc.META_KEY_FILE, "w", encoding="utf-8") as f:
        f.write(api_key)
    S.log("已儲存 Meta Model API 金鑰")  # 不寫金鑰本身
    return True


def _save_uploaded_image(folder: str, filename: str, data_b64: str) -> str:
    if not data_b64:
        raise RpcError("沒有收到圖片內容")
    ext = os.path.splitext(filename or "")[1].lower()
    if ext not in (".png", ".jpg", ".jpeg", ".webp", ".bmp"):
        ext = ".png"
    raw = base64.b64decode(data_b64.split(",")[-1])
    os.makedirs(folder, exist_ok=True)
    dst = os.path.join(folder, f"input_ref{ext}")
    idx = 1
    while os.path.exists(dst):
        idx += 1
        dst = os.path.join(folder, f"input_ref_{idx}{ext}")
    with open(dst, "wb") as f:
        f.write(raw)
    return dst


@app.expose
def cloud_generate(desc: str = "", style: str = "scale", engine: str = "antigravity", count: int = 1,
                   for3d: bool = True, then3d: bool = True, preset3d: str = None,
                   ref_name: str = "", ref_data: str = "", ref_path: str = "", work_id: str = "") -> str:
    """雲端超精緻 3D 生圖 (+ 一鍵轉 3D 模型): 支援 Antigravity 內建 Nano Banana、Gemini API、FLUX。回傳作品 id"""
    if engine not in cc.CLOUD_ENGINES:
        raise RpcError(f"不支援的雲端引擎：{engine}")
    if style not in cc.CLOUD_STYLES:
        style = "scale"
    eng_info = cc.CLOUD_ENGINES[engine]
    if eng_info["provider"] == "local" and not S.env["ok"]:
        raise RpcError("本機 Python 環境還沒準備好（請稍候幾秒環境檢查完成，或查看底部環境狀態）")
    if eng_info["provider"] == "antigravity" and not antigravity_connected():
        raise RpcError("尚未連線到 Antigravity：請直接請 Antigravity 幫您啟動 Chibi3D Studio（即自動免金鑰連線），或點右欄「📋 複製 Prompt 給 Antigravity」")
    if eng_info["provider"] == "gemini" and not has_gemini_key():
        raise RpcError("尚未設定 Google Gemini API Key：請在右欄展開「🔑 金鑰設定」，貼上從 Google AI Studio 取得的 AIza... 金鑰")
    if eng_info["provider"] == "meta" and not has_meta_key():
        raise RpcError("尚未設定 Meta Model API 金鑰：請在右欄展開「🔑 設定雲端 API 金鑰」，貼上從 dev.meta.ai 建立的金鑰")
    if eng_info["provider"] == "hf":
        venv = S.cfg.get("venv", "")
        if not (venv and os.path.isfile(hf_token_path(venv))) and not os.environ.get("HF_TOKEN"):
            raise RpcError("尚未設定 Hugging Face Token：請在右欄「🔑 金鑰設定」貼上 hf_ 開頭的 token")
    if then3d:
        _ready(gen=False, make3d=True, preset3d=preset3d, engine=engine)
    else:
        why = S.check_licenses(gen=False, make3d=False, engine=engine)
        if why:
            raise RpcError(why)

    desc = (desc or "").strip()
    subject = ""
    if not desc and not ref_data and not ref_path and not work_id:
        r = prompts.random_character(theme=S.settings()["theme"], animal=S.settings()["animal"])
        desc, subject = r["zh"], r["en"]
    if desc:
        S.add_history(desc)

    if work_id:
        w = _work(work_id)
        if desc:
            w["desc"] = desc
    else:
        stem_hint = subject or prompts.slug(desc) or style
        w = S.new_work(desc or "雲端超精緻角色", stem_hint, style)

    saved_ref = ""
    if ref_data:
        saved_ref = _save_uploaded_image(w["dir"], ref_name or "ref.png", ref_data)
    elif ref_path and os.path.isfile(ref_path) and allowed_file(ref_path):
        saved_ref = ref_path

    _enqueue("cloud_gen", w, then3d=bool(then3d), engine=engine, style=style,
             count=max(1, min(12, int(count or 1))), for3d=bool(for3d),
             ref_image=saved_ref, restyle2d=False, preset3d=preset3d)
    return w["id"]


@app.expose
def cloud_generate_batch(prompts_list: list = None, random_count: int = 4, style: str = "scale",
                         engine: str = "antigravity", for3d: bool = True, then3d: bool = False,
                         preset3d: str = None) -> dict:
    """一次批次產生多個超精緻 3D 圖作品（支援貼入多行描述，或留空一次隨機產生 N 款不同角色；與本機轉 3D 佇列完全並行不塞車）"""
    if engine not in cc.CLOUD_ENGINES:
        raise RpcError(f"不支援的雲端引擎：{engine}")
    if style not in cc.CLOUD_STYLES:
        style = "scale"
    eng_info = cc.CLOUD_ENGINES[engine]
    if eng_info["provider"] == "local" and not S.env["ok"]:
        raise RpcError("本機 Python 環境還沒準備好（請稍候幾秒環境檢查完成，或查看底部環境狀態）")
    if eng_info["provider"] == "antigravity" and not antigravity_connected():
        raise RpcError("尚未連線到 Antigravity：請由 Antigravity 啟動 Chibi3D Studio（即自動免金鑰連線）")
    if eng_info["provider"] == "gemini" and not has_gemini_key():
        raise RpcError("尚未設定 Google Gemini API Key：請在右欄展開「🔑 金鑰設定」貼上金鑰")
    if eng_info["provider"] == "meta" and not has_meta_key():
        raise RpcError("尚未設定 Meta Model API 金鑰：請在右欄展開「🔑 設定雲端 API 金鑰」貼上金鑰")
    if eng_info["provider"] == "hf":
        venv = S.cfg.get("venv", "")
        if not (venv and os.path.isfile(hf_token_path(venv))) and not os.environ.get("HF_TOKEN"):
            raise RpcError("尚未設定 Hugging Face Token：請在右欄「🔑 金鑰設定」貼上 hf_ 開頭的 token")
    if then3d:
        _ready(gen=False, make3d=True, preset3d=preset3d, engine=engine)
    else:
        why = S.check_licenses(gen=False, make3d=False, engine=engine)
        if why:
            raise RpcError(why)

    items = []
    clean_lines = [str(x).strip() for x in (prompts_list or []) if str(x).strip()]
    if clean_lines:
        for line in clean_lines[:30]:
            S.add_history(line)
            items.append((line, ""))
    else:
        n = max(1, min(30, int(random_count or 4)))
        seen = set()
        tries = 0
        while len(items) < n and tries < n * 6:
            tries += 1
            r = prompts.random_character(theme=S.settings()["theme"], animal=S.settings()["animal"])
            if r["en"] in seen:
                continue
            seen.add(r["en"])
            items.append((r["zh"], r["en"]))

    ids = []
    for desc, subj in items:
        stem_hint = subj or prompts.slug(desc) or style
        w = S.new_work(desc or "超精緻角色", stem_hint, style)
        S.enqueue("cloud_gen", w, then3d=bool(then3d), engine=engine, style=style,
                  count=1, for3d=bool(for3d), ref_image="", restyle2d=False, preset3d=preset3d)
        ids.append(w["id"])
    S.log(f"🎨 已一次排入 {len(ids)} 款超精緻生圖任務（引擎：{eng_info['name']}）")
    return {"queued": len(ids), "ids": ids}


@app.expose
def convert_2d_image(name: str, data: str, restyle: bool = False, style: str = "nendo",
                     engine: str = "antigravity", desc: str = "", preset3d: str = None,
                     then3d: bool = True) -> str:
    """平面圖片 -> 3D 模型:
    restyle=False: 直接將上傳的平面圖片送進 img2print 轉成可列印的 STL + 多色 3MF
    restyle=True : 先用雲端 Antigravity / Nano Banana 把平面插畫/照片立體化重繪成純白背景超精緻 3D 公仔圖，再自動轉成 3D 模型"""
    if not data:
        raise RpcError("請先選擇或拖入一張平面圖片")
    if restyle:
        if engine not in cc.CLOUD_ENGINES or not cc.CLOUD_ENGINES[engine]["supports_ref"]:
            engine = ("antigravity" if antigravity_connected() else "muse-image-2" if (has_meta_key() and not has_gemini_key())
                      else "nano-banana")
        prov = cc.CLOUD_ENGINES[engine]["provider"]
        if prov == "antigravity" and not antigravity_connected():
            raise RpcError("尚未連線到 Antigravity：請由 Antigravity 啟動 Chibi3D，或改按「直接平面轉 3D」")
        if prov == "gemini" and not has_gemini_key():
            raise RpcError("「立體化重繪」需要 Antigravity 連線、Google Gemini 或 Meta 金鑰，或改按「直接平面轉 3D」")
        if prov == "meta" and not has_meta_key():
            raise RpcError("「立體化重繪」選了 Muse Image 2，但還沒設定 Meta Model API 金鑰（右欄「🔑 設定雲端 API 金鑰」）")
    if then3d or not restyle:
        _ready(gen=False, make3d=True, preset3d=preset3d)

    raw_stem = os.path.splitext(os.path.basename(name or "image"))[0]
    clean_stem = prompts.slug(raw_stem) or "img2d"
    title = (desc or "").strip() or f"平面轉3D：{raw_stem}"
    w = S.new_work(title, clean_stem, style if style in cc.CLOUD_STYLES else "nendo")
    os.makedirs(w["dir"], exist_ok=True)

    ext = os.path.splitext(name or "")[1].lower()
    if ext not in (".png", ".jpg", ".jpeg", ".webp", ".bmp"):
        ext = ".png"
    img_bytes = base64.b64decode(data.split(",")[-1])
    src_path = os.path.join(w["dir"], f"{w['name']}_1{ext}")
    with open(src_path, "wb") as f:
        f.write(img_bytes)

    with S.lock:
        w["images"].append({"path": src_path, "seed": 0, "index": 1, "notes": ["原始上傳平面圖"],
                            "src": {"lane": "upload", "engine_name": "使用者上傳的平面圖"}})
        w["chosen"] = 0
    S._add_run(w, dict(S._new_run("import", "upload", "上傳平面圖", "upload", file=os.path.basename(name or "")),
                       device="—", t_start=time.time(), t_end=time.time(), sec=0, status="done", steps=[]))
    S.save()

    if restyle:
        _enqueue("cloud_gen", w, then3d=bool(then3d), engine=engine,
                 style=style if style in cc.CLOUD_STYLES else "nendo",
                 count=1, for3d=True, ref_image=src_path, restyle2d=True, preset3d=preset3d)
    else:
        _enqueue("3d", w, restart=False, preset3d=preset3d)
    return w["id"]


@app.expose
def build_antigravity_prompt(desc: str = "", style: str = "scale", for3d: bool = True) -> dict:
    """產生可直接貼給 Antigravity 對話框的超精緻生圖指令（含自動存檔路徑至 antigravity_inbox）"""
    import cloud_gen
    desc = (desc or "").strip()
    if not desc:
        desc = prompts.random_character(theme=S.settings()["theme"], animal=S.settings()["animal"])["zh"]
    inbox = os.path.join(S.settings()["out"], "antigravity_inbox")
    os.makedirs(inbox, exist_ok=True)
    stem = prompts.slug(desc) or style
    target = os.path.join(inbox, f"{ts_name()}_{stem}.png")
    brief = cloud_gen.build_studio_prompt(desc, style if style in cc.CLOUD_STYLES else "scale",
                                          for_3d=bool(for3d), restyle_2d=False, has_ref=False)
    msg = f"請用 image-generator 幫我畫一張超精緻 3D 圖並存成 PNG 到這個路徑：{target}\n\n描述：{brief}"
    return {"prompt": msg, "inbox_dir": inbox, "target_path": target}


@app.expose
def import_inbox_image(preset3d: str = None, then3d: bool = True) -> str:
    """從 antigravity_inbox 匯入最新生好的圖片並一鍵轉成 3D 模型"""
    if then3d:
        _ready(gen=False, make3d=True, preset3d=preset3d)
    inbox = os.path.join(S.settings()["out"], "antigravity_inbox")
    if not os.path.isdir(inbox):
        raise RpcError(f"收件匣資料夾尚未建立或沒有圖片（{inbox}）")
    exts = (".png", ".jpg", ".jpeg", ".webp")
    best = None
    for f in os.listdir(inbox):
        p = os.path.join(inbox, f)
        if f.lower().endswith(exts) and os.path.isfile(p):
            m = os.path.getmtime(p)
            if best is None or m > best[1]:
                best = (p, m)
    if not best:
        raise RpcError("收件匣目前還沒有圖片：請先把複製的 Prompt 貼給 Antigravity 生圖完成後再按一次")
    src = best[0]
    raw_stem = os.path.splitext(os.path.basename(src))[0]
    w = S.new_work(f"Antigravity：{raw_stem}", prompts.slug(raw_stem) or "ag3d", "scale")
    os.makedirs(w["dir"], exist_ok=True)
    dst = os.path.join(w["dir"], f"{w['name']}_1{os.path.splitext(src)[1].lower()}")
    shutil.copyfile(src, dst)
    with S.lock:
        w["images"].append({"path": dst, "seed": 0, "index": 1, "notes": ["Antigravity 雲端精繪"],
                            "src": {"lane": "cloud", "engine_name": "Antigravity Nano Banana"}})
        w["chosen"] = 0
    S._add_run(w, dict(S._new_run("import", "antigravity-inbox", "Antigravity 收件匣匯入", "cloud",
                                  file=os.path.basename(src)),
                       t_start=time.time(), t_end=time.time(), sec=0, status="done", steps=[]))
    S.save()
    if then3d:
        _enqueue("3d", w, restart=False, preset3d=preset3d)
    return w["id"]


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
    """打包問題回報 zip (日誌 + 環境資訊, 去除個人路徑), 在檔案總管選取它並切換焦點"""
    dst = S.report()
    cc.open_folder_focused(dst, select_file=True)
    return dst


def _main_windows():
    """目前開著的主視窗 (標題開頭是 Chibi3D Studio 的 Edge 視窗) 的 handle"""
    if os.name != "nt":
        return set()
    import ctypes
    from ctypes import wintypes
    u32, found = ctypes.windll.user32, set()

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def each(h, _):
        if u32.IsWindowVisible(h):
            cls, title = ctypes.create_unicode_buffer(64), ctypes.create_unicode_buffer(200)
            u32.GetClassNameW(h, cls, 64)
            u32.GetWindowTextW(h, title, 200)
            if cls.value == "Chrome_WidgetWin_1" and title.value.startswith("Chibi3D Studio"):
                found.add(h)
        return True

    u32.EnumWindows(each, 0)
    return found


def _maximize_new_window(before, timeout=20):
    """Edge 有 --window-size 時不一定理會 --start-maximized: 等新視窗出現再直接最大化 (只做一次, 之後隨使用者調整)"""
    import ctypes
    from ctypes import wintypes
    u32, end = ctypes.windll.user32, time.time() + timeout
    while time.time() < end:
        for h in _main_windows() - before:
            if not u32.IsZoomed(wintypes.HWND(h)):
                u32.ShowWindow(wintypes.HWND(h), 3)  # SW_MAXIMIZE
            return
        time.sleep(0.1)


def launch_window(url: str):
    """開啟（或重新開啟）Chibi3D Studio 主視窗，連線到目前已啟動的本機服務 url"""
    base = url.rstrip("/") + "/"
    edge = find_edge()
    if edge:
        prof = os.path.join(cc.LOCAL_DIR, "edge-profile")
        g = cc.restored_geometry(0.8)
        size = [f"--window-position={g[0]},{g[1]}", f"--window-size={g[2]},{g[3]}"] if g else []
        before = _main_windows()
        proc = subprocess.Popen([edge, f"--app={base}shell.html", f"--user-data-dir={prof}", "--inprivate", *size,
                                "--start-maximized", "--no-first-run", "--no-default-browser-check",
                                "--disable-background-timer-throttling", "--disable-renderer-backgrounding",
                                "--disable-backgrounding-occluded-windows",
                                "--disable-sync", "--disable-features=Translate,msImplicitSignin"])
        if os.name == "nt":
            threading.Thread(target=_maximize_new_window, args=(before,), daemon=True).start()
        return proc
    import webbrowser
    webbrowser.open(base + "shell.html")
    return None


def _write_server_info(url: str):
    try:
        os.makedirs(os.path.dirname(cc.SERVER_FILE), exist_ok=True)
        tmp = cc.SERVER_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"url": url.rstrip("/"), "pid": os.getpid(), "started": time.time()}, f)
        os.replace(tmp, cc.SERVER_FILE)
    except OSError:
        pass


def _clear_server_info():
    try:
        if os.path.isfile(cc.SERVER_FILE):
            with open(cc.SERVER_FILE, encoding="utf-8") as f:
                info = json.load(f)
            if info.get("pid") == os.getpid():
                os.remove(cc.SERVER_FILE)
    except Exception:
        pass


SERVER_T0 = time.time()  # 這個服務 (這份程式碼) 什麼時候啟動的


def code_mtime() -> float:
    """後端程式碼 (main.py 與 core/*.py) 最後修改時間: 比服務啟動時間新 = 磁碟上的程式已更新, 要重啟才會生效"""
    files = [os.path.abspath(__file__)] + glob.glob(os.path.join(cc.CORE_DIR, "*.py"))
    t = 0.0
    for f in files:
        try:
            t = max(t, os.path.getmtime(f))
        except OSError:
            pass
    return t


_stale_cache = [0.0, False]


def code_stale() -> bool:
    """每 10 秒最多查一次檔案時間"""
    now = time.time()
    if now - _stale_cache[0] > 10:
        _stale_cache[:] = [now, code_mtime() > SERVER_T0 + 1]
    return _stale_cache[1]


def _try_attach_existing(no_window: bool = False, print_url: bool = False) -> bool:
    """若背景已有正在運作（例如使用者關掉視窗讓佇列在背景續轉）的 Chibi3D 服務，直接重連並幫它開回主視窗！"""
    if not os.path.isfile(cc.SERVER_FILE):
        return False
    try:
        with open(cc.SERVER_FILE, encoding="utf-8") as f:
            info = json.load(f)
        url = str(info.get("url") or "").rstrip("/")
        if not url.startswith("http://127.0.0.1:"):
            return False
        cli = webrpc.Client(url, timeout=2.5)
        st = cli.call("server_ping", env_ls=os.environ.get("ANTIGRAVITY_LS_ADDRESS", ""),
                      env_csrf=os.environ.get("ANTIGRAVITY_CSRF_TOKEN", ""))
        if not isinstance(st, dict) or not st.get("ok"):
            return False
        # 背景服務是舊版程式時不自動重啟: 主視窗開起來後會問使用者要不要重啟 (state 的 code_stale)
        if print_url:
            print(url + "/", flush=True)
        if not no_window:
            cli.call("open_window")
        return True
    except Exception:
        return False


# ---------- 視窗與背景重連
@app.expose
def server_ping(env_ls: str = "", env_csrf: str = "") -> dict:
    """供再次啟動或小進度條確認背景服務存活；若新啟動由 Antigravity 帶入最新連線憑證則順便更新"""
    if env_ls and env_csrf:
        os.environ["ANTIGRAVITY_LS_ADDRESS"] = env_ls
        os.environ["ANTIGRAVITY_CSRF_TOKEN"] = env_csrf
    return {"ok": True, "pid": os.getpid(), "job": S.job, "queue": len(S.queue), "stale": code_stale(),
            "cloud_job": S.cloud_job, "cloud_queue": len(S.cloud_queue), "url": S.base_url}


@app.expose
def open_window() -> dict:
    """把已關閉或縮小的主視窗重新打開並連回目前的背景工作進度"""
    S.last_ping = time.time()
    S.set_visible(True)
    S._win_proc = launch_window(S.base_url)
    S.log("🔄 已重新開啟主視窗並連回背景服務")
    return {"ok": True, "url": S.base_url}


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
    """徹底結束程式（含停止背景工作）"""
    def _do_quit():
        time.sleep(0.25)
        S.stop()
        for tab in TABS.values():
            tab.stop()
        _clear_server_info()
        os._exit(0)
    threading.Thread(target=_do_quit, daemon=True).start()


@app.expose
def restart_app() -> dict:
    """重新啟動 Chibi3D Studio（完整保留目前的 Antigravity 連線環境變數，約 2 秒重新開啟視窗）"""
    connected = antigravity_connected()
    S.log("收到重新啟動指令，正在關閉子服務並重新啟動 Chibi3D Studio…")

    def _do_restart():
        time.sleep(0.35)
        S.stop()
        for tab in TABS.values():
            tab.stop()
        _clear_server_info()
        time.sleep(0.25)
        flags = NO_WINDOW | getattr(subprocess, "DETACHED_PROCESS", 0)
        subprocess.Popen(
            [sys.executable, "-u", os.path.abspath(__file__)],
            cwd=HERE, env=os.environ.copy(), creationflags=flags,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        os._exit(0)

    threading.Thread(target=_do_restart, daemon=True).start()
    return {"restarting": True, "antigravity_connected": connected}


# ---------------------------------------------------------------- 「👋 Hello」分頁: 上傳網頁到 claude.ai 的練習
HELLO_DIR = os.path.join(WEB, "hello")


@app.expose
def hello_check() -> dict:
    """檢查上傳 Hello 網頁的必要條件 => {ready, items: [{ok, name, text, fix}], changed, url, version, time, job, prompt}"""
    return {k: v for k, v in hello_upload.check(HELLO_DIR).items() if not k.startswith("_")}


@app.expose
def hello_job() -> dict:
    """上傳進行到哪裡 => {running, msg, ok}"""
    return dict(hello_upload._job)


@app.expose
def hello_start_upload() -> None:
    """再檢查一次條件，通過就開 Claude Code 視窗上傳 (發佈要使用者在那個視窗按允許)"""
    err = hello_upload.upload(HELLO_DIR)
    if err:
        raise RpcError(err)


@app.expose
def hello_visibility() -> str:
    """查線上的 Hello 網頁現在誰看得到 (開最小化的 Claude Code 視窗查, 約 10~30 秒) => "owner" / "users" / "org" / "public" """
    if hello_upload._job["running"]:
        raise RpcError("正在上傳，等它結束再查")
    try:
        return hello_upload.online_read(HELLO_DIR)
    except (ValueError, OSError) as e:
        raise RpcError(str(e)) from None


@app.expose
def hello_forget() -> None:
    """忘記記住的 Hello 網頁連結 (線上的網頁不會刪), 下次上傳會建立新的"""
    if hello_upload._job["running"]:
        raise RpcError("正在上傳，等它結束再試")
    hello_upload.forget()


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
        proc = self.proc
        for line in proc.stdout:
            line = line.strip()
            if line.startswith("http://127.0.0.1:"):
                self.url, self.why = line, ""
                S.log(f"{self.label}分頁：{line}")
        if not self.url and proc is self.proc:  # 搬移作品時會重新啟動, 舊行程的不算
            self.why = f"{self.label}的服務沒有啟動成功"

    def info(self):
        return {"url": self.url, "why": self.why}

    def stop(self):
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(5)
            except subprocess.TimeoutExpired:
                pass


TABS = {"direct": SideTab("直接捏塑", cc.DIRECT_MAIN), "image": SideTab("圖片 → 3D", cc.IMAGE_MAIN)}


@app.expose
def get_side_tab(tab: str) -> dict:
    """另外兩個分頁 (direct = 直接捏塑, image = 圖片 → 3D) 的網址: {"url": 網址或 None, "why": 還不能用的原因}"""
    t = TABS.get(tab)
    if not t:
        raise RpcError(f"沒有這個分頁：{tab}")
    return t.info()


# ---------------------------------------------------------------- 儲存位置 = 一個作品庫: 三個工具的作品各一個子資料夾,
# 作品清單、預覽圖、快取在「系統資料」(imgto3d/core/datadir.py)。換資料夾 = 換作品庫
STORAGE_SUBS = (("ai", "AI生圖", "超精緻 3D、AI 生圖"), ("direct", "直接捏塑", "直接捏塑"), ("image", "圖片轉3D", "圖片 → 3D"))
WORK_DIRS = [s for _, s, _ in STORAGE_SUBS]
LIB_DIRS = WORK_DIRS + [datadir.SUB]
SIDE_DIRS = {"direct": "chibi3d_direct", "image": "img2print"}  # 另外兩個工具在 %APPDATA% 的設定資料夾
APPDATA = os.environ.get("APPDATA", os.path.expanduser("~"))

# 換位置在背景執行; 網頁每半秒問 storage_job()
_move = {"running": False, "pct": 0, "msg": "", "error": "", "done": ""}


@app.expose
def get_storage() -> dict:
    """儲存位置 => {path, set, missing, default, exists, recent, subs: [{sub, name}], items, bytes}
    set = 設定過而且資料夾還在; missing = 設定過但找不到 (外接硬碟沒接、被刪掉)"""
    root = S.cfg.get("storage_root") or ""
    path = root or S.cfg.get("out") or cc.DEFAULT_OUT  # 舊版只設過 AI 生圖的輸出資料夾: 拿來當建議值
    ok = bool(root) and os.path.isdir(root)
    return {"path": path, "set": ok, "missing": bool(root) and not ok, "default": cc.DEFAULT_OUT, "exists": os.path.isdir(path),
            "recent": S.cfg.get("storage_recent") or [],
            "subs": [{"sub": s, "name": n} for _, s, n in STORAGE_SUBS] + [{"sub": datadir.SUB, "name": "作品清單、預覽圖、快取（不要刪）"}],
            "items": storage_move.summary(root, WORK_DIRS)["items"] if ok else 0,
            "bytes": storage_move.summary(root, LIB_DIRS)["bytes"] if ok else 0}


def _prepare_storage(path) -> str:
    """檢查資料夾能寫入 => 整理過的路徑"""
    root = os.path.normpath(path.strip()) if path.strip() else ""
    if not os.path.isabs(root):
        raise RpcError("請選擇一個資料夾")
    try:
        for sub in LIB_DIRS:
            d = os.path.join(root, sub)
            os.makedirs(d, exist_ok=True)
            with tempfile.TemporaryFile(dir=d):  # 確認真的能寫入
                pass
    except OSError as e:
        raise RpcError(f"不能存到這個資料夾，請換一個：\n{root}（{e.strerror or e}）") from None
    return root


def _side_busy(key) -> bool:
    """另外兩個工具正在工作 (剛開程式時它們還在啟動: 先等一下)"""
    tab = TABS[key]
    for _ in range(50):
        if tab.url or not tab.why.endswith("…"):
            break
        time.sleep(0.2)
    if not tab.url:
        return False  # 沒有啟動成功, 不會有工作
    try:
        with urllib.request.urlopen(urllib.parse.urljoin(tab.url, "/api/state"), timeout=10) as r:
            return bool(json.load(r).get("job"))
    except (OSError, ValueError):
        return False


@app.expose
def set_storage(path: str, mode: str = "switch") -> None:
    """換儲存位置 (背景執行, 進度問 storage_job): "switch" = 開那個資料夾的作品庫, 現在的留在原處;
    "move" / "copy" = 把現在的作品庫整個搬 / 複製過去"""
    if mode not in ("switch", "move", "copy"):
        raise RpcError(f"沒有這個方式：{mode}")
    old = S.cfg.get("storage_root") or ""
    if mode != "switch" and not os.path.isdir(old):
        raise RpcError("現在的儲存位置不存在，只能切換，不能搬移")
    for key in SIDE_DIRS:
        if _side_busy(key):
            raise RpcError(f"「{TABS[key].label}」正在工作，等它結束再換")
    with S.lock:
        if S.job or S.current or S.queue or S.cloud_job or S.cloud_current or S.cloud_queue:
            raise RpcError("還有作品正在產生或轉換，等全部做完再換")
        S.job = "move"  # 擋住新工作和存檔; 視窗關掉時服務也會等做完才結束
    try:
        new = _prepare_storage(path)
        items = [] if mode == "switch" else storage_move.plan(old, new, LIB_DIRS, mode)
    except storage_move.MoveError as e:
        S.job = None
        raise RpcError(str(e)) from None
    except Exception:
        S.job = None
        raise
    _move.update(running=True, pct=0, msg="準備中…", error="", done="")
    threading.Thread(target=_run_move, args=(old, new, items, mode), daemon=True).start()


def _run_move(old, new, items, mode):
    word = {"copy": "複製", "move": "搬移", "switch": "切換"}[mode]
    S.log(f"{word}儲存位置：{old or '（還沒設定）'} → {new}" + (f"（{len(items)} 個項目）" if items else ""))
    bad, left = [], []
    try:
        total = max(1, storage_move.summary(old, LIB_DIRS)["bytes"]) if items else 1
        done = [0]

        def tick(n):
            done[0] += n
            _move.update(pct=min(90, round(done[0] / total * 90)), msg=f"{word}檔案… {done[0] / 1e6:,.0f} / {total / 1e6:,.0f} MB")

        # 另外兩個服務把清單放在記憶體: 先停掉, 換好再開
        for key in SIDE_DIRS:
            TABS[key].stop()
        try:
            if items:
                _move["msg"] = f"{word}檔案…"
                remains = storage_move.transfer(items, mode, tick)
                _move.update(pct=92, msg="更新作品清單和預覽圖的路徑…")
                link = storage_move.Relinker(old, new, LIB_DIRS, items, os.path.join(new, datadir.SUB, "previews"))
                bad = link.run(items, [os.path.join(APPDATA, d, "config.json") for d in SIDE_DIRS.values()])
                S.cfg["mixer_recent"] = link.obj(S.cfg.get("mixer_recent") or [])
            _use_storage(new)
            if not old:
                bad += _adopt_legacy()
            S.load_works()
            if items and mode == "move":
                if remains:
                    _move.update(pct=97, msg="刪除舊檔…")
                    left = storage_move.remove_sources(items)
                storage_move.remove_empty(old, LIB_DIRS)
        finally:
            _move["msg"] = "重新啟動其他分頁…"
            for key in SIDE_DIRS:
                TABS[key].url = None
                TABS[key].start()
            for _ in range(50):
                if all(TABS[k].url for k in SIDE_DIRS):
                    break
                time.sleep(0.2)
        for p, why in bad:
            S.log(f"⚠ 路徑沒有更新：{p}（{why}）")
        for p in left:
            S.log(f"⚠ 舊檔刪不掉：{p}")
        note = (f"\n⚠ 有 {len(bad)} 個紀錄檔沒有更新成功，詳情在執行日誌。" if bad else "") \
            + (f"\n⚠ 有 {len(left)} 個舊檔刪不掉（可能正在使用），要自己刪，詳情在執行日誌。" if left else "")
        _move.update(pct=100, msg="", done=f"{word}完成。"
                     + ("\n舊資料夾保留著，現在開的是新的那一份。" if mode == "copy" else "") + note)
        S.log(f"{word}儲存位置完成")
    except Exception as e:  # 一定要讓網頁知道結束了
        _move["error"] = str(e) if isinstance(e, storage_move.MoveError) else f"{word}失敗：{type(e).__name__}: {e}"
        S.log(f"✗ {_move['error']}")
    finally:
        S.job = None
        _move["running"] = False


def _use_storage(root) -> None:
    """三個工具都改用這個作品庫 (另外兩個工具的設定檔只能在它們的服務停著時改)"""
    old = S.cfg.get("storage_root")
    S.cfg["storage_recent"] = list(dict.fromkeys(p for p in [root, old, *(S.cfg.get("storage_recent") or [])] if p))[:8]
    S.cfg["storage_root"] = root
    datadir.set_root(root)
    for key, sub, _ in STORAGE_SUBS:
        out = os.path.join(root, sub)
        if key == "ai":
            S.set_settings({"out": out})
            continue
        p = os.path.join(APPDATA, SIDE_DIRS[key], "config.json")
        cfg = {}
        if os.path.isfile(p):
            with open(p, encoding="utf-8-sig") as f:
                cfg = json.load(f)
        _write_json(p, dict(cfg, out=out))


def _write_json(p, data) -> None:
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p + ".tmp", "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    os.replace(p + ".tmp", p)


def _adopt_legacy() -> list:
    """以前清單在 %APPDATA%、預覽圖在 %LOCALAPPDATA%: 收進作品庫 (已經收過就沒事)。另外兩個服務要停著"""
    root = S.cfg.get("storage_root") or ""
    if not os.path.isdir(root):
        return []
    img, local = os.path.join(APPDATA, "img2print"), os.path.join(os.environ.get("LOCALAPPDATA", ""), "img2print")
    data, cfg_file = os.path.join(root, datadir.SUB), os.path.join(img, "config.json")
    try:
        with open(cfg_file, encoding="utf-8-sig") as f:
            cfg = json.load(f)
        if "images" in cfg:  # 圖片清單以前在設定檔裡
            images, lst = cfg.pop("images"), os.path.join(data, "image_list.json")
            if not os.path.exists(lst):
                _write_json(lst, images)
            _write_json(cfg_file, cfg)
    except (OSError, ValueError):
        pass
    bad = storage_move.adopt_legacy(root, LIB_DIRS, data, [
        (os.path.join(cc.CFG_DIR, "works.json"), "works.json"),
        (os.path.join(APPDATA, "chibi3d_direct", "works.json"), "direct_works.json"),
        (os.path.join(img, "results.json"), "image_results.json"),
        (os.path.join(local, "previews"), "previews"), (os.path.join(local, "uploads"), "uploads")], [cfg_file])
    for p, why in bad:
        S.log(f"⚠ 收進作品庫時路徑沒有更新：{p}（{why}）")
    return bad


@app.expose
def storage_job() -> dict:
    """換儲存位置的進度 => {running, pct, msg, error, done}"""
    return dict(_move)


@app.expose
def pick_folder(initial: str = "") -> str:
    """跳出選資料夾視窗 => 路徑 (取消 = "")"""
    while initial and not os.path.isdir(initial) and os.path.dirname(initial) != initial:
        initial = os.path.dirname(initial)  # 還沒建立的資料夾: 從最近的上一層開始選
    d = choose_dir(initial, "選擇儲存 3MF 的資料夾")
    return os.path.normpath(d) if d else ""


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


WAKE_GAP, WAKE_GRACE = 15, 30  # 監看迴圈 (每 2 秒) 停了超過 15 秒 = 電腦剛從睡眠 / 待命醒來; 醒來後給網頁 30 秒重新連線


class WindowWatch:
    """判斷主視窗是不是真的關了。只憑「多久沒收到網頁請求」不準: 電腦待命時網頁會停住, 但視窗還在"""

    def __init__(self, no_window=False):
        self.no_window, self.last_tick, self.grace_until = no_window, 0.0, 0.0
        self.others = _main_windows()  # 開自己的視窗之前就在的 (上次留下、已經斷線的) 不算; 所以要在 launch_window 之前建立

    def gone(self) -> str:
        """視窗已關閉的原因 (寫進日誌用), 還開著 = 空字串。監看迴圈每次都要呼叫"""
        now = time.time()
        if self.last_tick and now - self.last_tick > WAKE_GAP:
            self.grace_until = now + WAKE_GRACE
            S.log(f"電腦剛從待命醒來（停了 {now - self.last_tick:.0f} 秒），等主視窗重新連線")
        self.last_tick = now
        p, quiet = getattr(S, "_win_proc", None), now - S.last_ping
        if p is not None and p.poll() is not None and quiet > 6:
            why = f"Edge 行程已結束，{quiet:.0f} 秒沒有網頁請求"
        elif quiet > 20 and not self.no_window:
            why = f"{quiet:.0f} 秒沒有網頁請求"
        else:
            return ""
        return "" if now < self.grace_until or _main_windows() - self.others else why


def main():
    no_window = "--no-window" in sys.argv  # 測試用: 只開服務
    print_url = "--print-url" in sys.argv
    if _try_attach_existing(no_window=no_window, print_url=print_url):
        return

    S.env["gpu"] = cc.detect_nvidia()
    threading.Thread(target=S.ensure_env, args=(False,), daemon=True).start()
    url = app.start() + "/"  # 只聽 127.0.0.1、隨機 port
    S.base_url = url.rstrip("/")
    _write_server_info(S.base_url)
    clean_old_logs()
    S.log(f"{cc.APP_NAME} {cc.VERSION} 啟動")
    threading.Thread(target=S.check_update, daemon=True).start()
    threading.Thread(target=S.power_loop, daemon=True).start()
    _adopt_legacy()  # 上一版已經選過儲存位置, 但清單、預覽圖還在 AppData
    S.load_works()
    for tab in TABS.values():
        tab.start()
    if print_url:
        print(url, flush=True)
    S._win_proc = None
    watch = WindowWatch(no_window)
    if not no_window:
        S._win_proc = launch_window(url)
    # 視窗關掉時:
    # - 若目前還有 AI 工作或排隊佇列正在轉換 -> 不中斷！自動轉入背景繼續轉完，並在右下角顯示迷你進度條（點一下或再次啟動 Chibi3D 即可隨時重連）
    # - 若完全閒置沒有工作 -> 視窗關掉後正常結束服務（但若剛從背景跑完所有工作，保留服務待命讓使用者隨時再啟動重連查看成果）
    time.sleep(8)
    ran_headless = False
    idle_since = None
    while True:
        time.sleep(2)
        win_gone = watch.gone()
        if not win_gone:
            if S.hidden and time.time() - S.last_ping <= 5 and ran_headless:
                S.hidden = False
            ran_headless = False
            idle_since = None
            continue

        busy = bool(S.job or S.current or S.queue or S.cloud_job or S.cloud_current or S.cloud_queue or S.env.get("busy"))
        if busy:
            if not ran_headless:
                ran_headless = True
                S.log("🌙 主視窗已關閉，佇列仍在背景繼續轉換（再次啟動 Chibi3D Studio 或點右下角小進度條即可重連畫面）")
            if not S.hidden:
                S.set_visible(True)  # 先確保狀態重置
                S.set_visible(False)  # 啟動右下角小進度條
            idle_since = None
            continue

        # 沒有任何工作在跑且視窗已關閉:
        # 若剛在背景把佇列全部轉完 (ran_headless=True)，保留背景服務 12 小時待命讓使用者回來啟動直接看到剛轉完的結果與日誌；
        # 若使用者是在閒置狀態直接關視窗離開，則立即乾淨結束服務。
        if ran_headless:
            if idle_since is None:
                idle_since = time.time()
                S.log("✓ 背景佇列已全部轉換完成，等待下次開啟視窗重連檢視成果")
            if time.time() - idle_since < 12 * 3600:
                continue
        S.log(f"主視窗已關閉（{win_gone}），沒有工作在跑，服務結束")
        break

    S.stop()
    for tab in TABS.values():
        tab.stop()
    _clear_server_info()
    os._exit(0)


if __name__ == "__main__":
    main()
