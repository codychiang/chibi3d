"""
img2print 兩個介面 (tk_app/ tkinter 版、web_app/ Studio 版) 共用的非介面函式:
設定檔、轉換結果紀錄、venv / 套件檢查、預估時間等。只用 Python 標準函式庫。
"""
import json
import os
import shutil
import subprocess
import sys

import datadir

CORE_DIR = os.path.dirname(os.path.abspath(__file__))
WORKER = os.path.join(CORE_DIR, "img2print.py")  # 轉換程式 (在 venv 裡執行)
MODELS_SCRIPT = os.path.join(CORE_DIR, "models.py")  # 預先下載 AI 模型 (在 venv 裡執行)

# 可直接加入的 3D 模型檔 (例如 Tripo / Meshy / 混元 3D 產生的), 轉換時自動走「匯入」流程
MODEL_EXTS = (".glb", ".gltf", ".obj", ".ply", ".stl", ".off", ".3mf")


# 預估時間 (秒/張): RTX 3050 Ti 4GB 實測, 模型已下載好的情況
EST_SEC = {
    "hy_base": 60,  # 去背 + 封口、分色、輸出、預覽
    "hy_shape_fast": 60,  # 混元形狀 Turbo 5 步 (含載入模型)
    "hy_shape_fine": 90,  # 混元形狀完整 30 步 + FlashVDM (含載入模型)
    "hy_shape_ultra": 240,  # 完整版 Hunyuan3D-2, 元件輪流進顯示卡 (實測 2.5～4 分鐘, 含封口 384)
    "hy_shape_v21": 390,  # 旗艦版 Hunyuan3D-2.1 (3.05B MoE, 40 步 + 專用 ShapeVAE + 480 高密封口)
    "hy_shape_d3d": 110,  # Direct3D-V3 雲端 (不含排隊)
    "hy_paint": 95,  # AI 360 度貼圖 (CPU 混用) + 轉換貼圖顏色
    "hy_paint_hq": 165,  # 完整 30 步高品質貼圖 + 80,000 面 UV + 正面 1024px 高清融合
    "hy_project": 45,  # 不用 AI 貼圖, 改照片投影上色
    "ai": 150,  # TripoSR
    "relief": 60,  # 浮雕
    "import": 105,  # 匯入 3D 模型檔
    "trellis": 240,  # TRELLIS 雲端 (排隊 + 運算 + 下載) + 匯入處理
}
HY_SHAPE_TIME = {
    "fast": "快速（約 1 分鐘）", "fine": "精細（約 1.5 分鐘）",
    "ultra": "超精細 2.0（約 4 分鐘）", "v21": "旗艦 2.1（約 6.5 分鐘）",
    "d3d": "Direct3D-V3 雲端（約 2 分鐘，不含排隊）",
}
HY_PAINT_TIME = "約 1.5 分鐘"

# 參數組: 一般人選一個就好; 「自訂」才打開進階設定
PRESETS = {
    "direct3d": ("Direct3D-V3（雲端形狀＋本機上色）", "五官、髮束、衣褶最清楚；圖片會匿名上傳到作者的網站做形狀，顏色在本機畫。免費，網站不能用時自動改用本機"),
    "flagship": ("👑 旗艦 2.1（本機最高品質）", "最新混元 2.1 (3.05B MoE) 形狀＋30 步高精貼圖＋正臉 1024px 原圖高清融合；首次下載約 7.4 GB"),
    "ultra": ("超精細 2.0", "完整版混元 1.1B 形狀，髮束、裙褶等複雜細節好；第一次要下載約 5 GB"),
    "fine": ("精細（均衡建議）", "形狀細節較多＋AI 360 度貼圖"),
    "standard": ("標準", "混元形狀＋AI 貼圖，稍快"),
    "preview": ("快速預覽", "先看形狀，顏色用照片投影"),
    "trellis": ("TRELLIS（雲端）", "Hugging Face 雲端，品質高；免費額度每天幾分鐘，用完要等或付費；要網路、圖片會上傳"),
    "custom": ("自訂", "自己調整進階設定"),
}
PRESET_VALUES = {  # mode, 混元形狀品質, AI 貼圖, 細緻度 (0 = 自動: img2print 依形狀品質決定 256 / 384 / 480)
    "direct3d": ("hy", "d3d", True, 0),  # direct3d_cloud.py
    "flagship": ("hy", "v21", True, 0),
    "standard": ("hy", "fast", True, 0),
    "fine": ("hy", "fine", True, 0),
    "ultra": ("hy", "ultra", True, 0),
    "preview": ("hy", "fast", False, 0),
    "trellis": ("trellis", "fast", False, 0),  # Hugging Face 雲端 TRELLIS (trellis_cloud.py)
}


def preset_seconds(key):
    mode, q, paint, _ = PRESET_VALUES[key]
    if mode != "hy":
        return EST_SEC.get(mode, 120)
    paint_key = ("hy_paint_hq" if q in ("v21", "d3d") else "hy_paint") if paint else "hy_project"
    return EST_SEC["hy_base"] + EST_SEC["hy_shape_" + q] + EST_SEC[paint_key]


def fmt_min(sec):
    return f"{sec / 60:.1f} 分鐘".replace(".0 ", " ") if sec >= 90 else f"{sec:.0f} 秒"


def is_model_file(path):
    return os.path.splitext(path)[1].lower() in MODEL_EXTS

CFG_DIR = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "img2print")
CFG_FILE = os.path.join(CFG_DIR, "config.json")
MAX_SAVED_RESULTS = 300
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)

# import 名稱 -> pip 套件名稱
REQUIRED = {
    "numpy": "numpy",
    "PIL": "pillow",
    "scipy": "scipy",
    "skimage": "scikit-image",
    "trimesh": "trimesh",
    "networkx": "networkx",
    "rembg": "rembg",
    "onnxruntime": "onnxruntime",
    "transformers": "transformers",
    "omegaconf": "omegaconf",  # TripoSR (AI 完整 3D)
    "einops": "einops",  # TripoSR
    "diffusers": "diffusers",  # 混元 3D
    "accelerate": "accelerate",  # 混元 3D
    "cv2": "opencv-python-headless",  # 混元 3D
    "gradio_client": "gradio_client",  # TRELLIS 雲端 (Hugging Face Space)
    "yaml": "pyyaml",  # 混元 3D
    "pygltflib": "pygltflib",  # 混元 3D 貼圖
    "xatlas": "xatlas",  # 混元 3D 貼圖 (UV 展開)
    "fast_simplification": "fast-simplification",  # 混元 3D 貼圖 (先減面)
    "torch": None,  # 另外處理 (依 GPU 選 CUDA / CPU 版)
}
PIP_NET = ["--retries", "10", "--timeout", "120", "--disable-pip-version-check"]

CHECK_SCRIPT = r"""
import importlib, json
mods = %r
missing = []
for m in mods:
    try:
        importlib.import_module(m)
    except Exception:
        missing.append(m)
info = {"missing": missing}
try:
    import torch
    info["torch"] = torch.__version__
    info["cuda"] = bool(torch.cuda.is_available())
    info["cuda_build"] = torch.version.cuda
except Exception:
    info["torch"] = None
    info["cuda"] = False
print("CHECK " + json.dumps(info))
"""


# ---------------------------------------------------------------- 設定檔
def results_file():
    """每張圖最後一次轉換的結果 (重新開啟時顯示預覽)"""
    return datadir.path("image_results.json", os.path.join(CFG_DIR, "results.json"))


def images_file():
    """圖片清單; 有作品庫時放在作品庫, 沒有時 ("") 在 config.json 的 images"""
    return datadir.path("image_list.json", "")


def load_cfg():
    try:
        with open(CFG_FILE, encoding="utf-8-sig") as f:  # 容許記事本等工具加上的 BOM
            cfg = json.load(f)
    except Exception:
        cfg = {}
    p = images_file()
    if p:
        try:
            with open(p, encoding="utf-8-sig") as f:
                cfg["images"] = json.load(f)
        except Exception:
            cfg["images"] = []
    return cfg


def save_cfg(cfg):
    p = images_file()
    if p:
        cfg = dict(cfg)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p + ".tmp", "w", encoding="utf-8") as f:
            json.dump(cfg.pop("images", None) or [], f, ensure_ascii=False, indent=1)
        os.replace(p + ".tmp", p)
    os.makedirs(CFG_DIR, exist_ok=True)
    with open(CFG_FILE, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)


def result_key(path):
    return os.path.normcase(os.path.abspath(path))


def load_results():
    try:
        with open(results_file(), encoding="utf-8-sig") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def save_results(results):
    # 只留最近的 N 筆 (dict 保持插入順序, 新的在後面)
    items = list(results.items())[-MAX_SAVED_RESULTS:]
    dst = results_file()
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    tmp = dst + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(dict(items), f, ensure_ascii=False)
    os.replace(tmp, dst)


def sidecar_result(path):
    """轉換程式存在預覽圖旁邊的結果 (檔名規則與 img2print.py 相同)"""
    import hashlib
    name = os.path.splitext(os.path.basename(path))[0]
    key = hashlib.md5(os.path.abspath(path).lower().encode()).hexdigest()[:8]
    base = datadir.path("previews", os.path.join(os.environ.get("LOCALAPPDATA", ""), "img2print", "previews"))
    try:
        with open(os.path.join(base, f"{name}_{key}_result.json"), encoding="utf-8-sig") as f:
            return json.load(f)
    except Exception:
        return None


def result_usable(r):
    """之前的結果還能顯示: 預覽圖都在, 而且 STL 還在 (被刪了就不顯示舊結果)"""
    return bool(r) and all(os.path.isfile(r.get(k) or "") for k in ("nobg", "mid", "preview", "stl"))


# ---------------------------------------------------------------- 環境
def venv_python(venv):
    return os.path.join(venv, "Scripts", "python.exe") if os.name == "nt" else os.path.join(venv, "bin", "python")


def is_venv(path):
    return os.path.isfile(os.path.join(path, "pyvenv.cfg")) and os.path.isfile(venv_python(path))


def venv_dir_state(path):
    """使用者選的資料夾本身就是 venv: 'venv' = 已是 venv; 'empty' = 不存在或空的, 可直接建立;
    'other' = 有其他檔案但不是 venv (要先問使用者)"""
    if is_venv(path):
        return "venv"
    if not os.path.exists(path) or not os.listdir(path):
        return "empty"
    return "other"


def base_python():
    """建立 venv 用的 Python (GUI 若以 pythonw 啟動, 換成同目錄的 python.exe)"""
    exe = sys.executable
    if os.path.basename(exe).lower() == "pythonw.exe":
        alt = os.path.join(os.path.dirname(exe), "python.exe")
        if os.path.isfile(alt):
            exe = alt
    # 若 GUI 本身是在某個 venv 裡跑, 用它的基底 Python 建立
    base = getattr(sys, "_base_executable", None)
    if base and os.path.isfile(base) and "pythonw" not in os.path.basename(base).lower():
        exe = base
    return exe


def detect_nvidia():
    exe = shutil.which("nvidia-smi")
    if not exe:
        return None
    try:
        out = subprocess.run([exe, "--query-gpu=name,memory.total", "--format=csv,noheader"],
                             capture_output=True, text=True, timeout=15, creationflags=NO_WINDOW)
        line = out.stdout.strip().splitlines()
        return line[0].strip() if out.returncode == 0 and line else None
    except Exception:
        return None


def restored_geometry(frac=0.8):
    """視窗「還原」時的大小與位置: 主螢幕工作區 (不含工作列) 的 frac 倍, 置中。回傳 (x, y, w, h) 或 None。
    座標是呼叫端行程看到的邏輯像素 (未宣告 DPI 感知時 = Edge 的 DIP、也和 tkinter 一致)。"""
    if os.name != "nt":
        return None
    try:
        import ctypes
        from ctypes import wintypes
        r = wintypes.RECT()
        if not ctypes.windll.user32.SystemParametersInfoW(0x0030, 0, ctypes.byref(r), 0):  # SPI_GETWORKAREA
            return None
        aw, ah = r.right - r.left, r.bottom - r.top
        w, h = int(aw * frac), int(ah * frac)
        return r.left + (aw - w) // 2, r.top + (ah - h) // 2, w, h
    except Exception:
        return None


def worker_env(venv):
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUNBUFFERED"] = "1"
    # AI 模型快取放在 venv 裡, 不佔用使用者目錄, 刪掉 venv 就一起清掉
    models = os.path.join(os.path.abspath(venv), "models")
    env["HF_HOME"] = os.path.join(models, "huggingface")
    env["U2NET_HOME"] = os.path.join(models, "u2net")
    env["HF_HUB_DISABLE_SYMLINKS_WARNING"] = "1"
    return env


def _allow_fg_and_focus(target_hint="", is_folder=False):
    """Windows 背景 Python 服務開啟檔案總管或瀏覽器時, Edge App 視窗常因 Foreground Lock 搶住前景導致新視窗只在工作列閃爍。
    這裡在啟動前開放前景權限, 並在開啟後短暫輪詢把新開的檔案總管 / 瀏覽器視窗帶到最上層並取得焦點。"""
    if os.name != "nt":
        return
    try:
        import ctypes
        from ctypes import wintypes
        import time
        u32 = ctypes.windll.user32
        k32 = ctypes.windll.kernel32
        u32.AllowSetForegroundWindow(-1)  # ASFW_ANY
        fg0 = u32.GetForegroundWindow()
        hint = (target_hint or "").lower()

        def _bring_up():
            for _ in range(18):
                time.sleep(0.08)
                cur = u32.GetForegroundWindow()
                # 若前景已經不再是原本的 Chibi3D Edge 視窗，代表系統已成功切過去，補一次 Focus 即可
                if cur and cur != fg0:
                    return
                matches = []

                @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
                def _cb(hwnd, _):
                    if not u32.IsWindowVisible(hwnd) or hwnd == fg0:
                        return True
                    cls = ctypes.create_unicode_buffer(64)
                    u32.GetClassNameW(hwnd, cls, 64)
                    cname = cls.value
                    n = u32.GetWindowTextLengthW(hwnd)
                    buf = ctypes.create_unicode_buffer(n + 1) if n > 0 else None
                    title = (u32.GetWindowTextW(hwnd, buf, n + 1) and buf.value) if buf else ""
                    if title.startswith("Chibi3D Studio") or title.startswith("Img2Print Studio"):
                        return True
                    if is_folder and cname in ("CabinetWClass", "ExploreWClass"):
                        if not hint or hint in title.lower():
                            matches.insert(0, hwnd)
                        else:
                            matches.append(hwnd)
                    elif not is_folder and cname in ("Chrome_WidgetWin_1", "MozillaWindowClass", "ApplicationFrameWindow"):
                        if title:
                            matches.append(hwnd)
                    return True

                u32.EnumWindows(_cb, 0)
                if matches:
                    target = matches[0]
                    if u32.IsIconic(target):
                        u32.ShowWindow(target, 9)  # SW_RESTORE
                    else:
                        u32.ShowWindow(target, 5)  # SW_SHOW
                    # 暫借前景執行緒輸入佇列 + 模擬 Alt 鍵放開，解除 Windows SetForegroundWindow 鎖定
                    fg_now = u32.GetForegroundWindow()
                    tid_fg = u32.GetWindowThreadProcessId(fg_now, None) if fg_now else 0
                    tid_me = k32.GetCurrentThreadId()
                    attached = False
                    if tid_fg and tid_fg != tid_me:
                        attached = bool(u32.AttachThreadInput(tid_me, tid_fg, True))
                    try:
                        u32.keybd_event(0x12, 0, 0, 0)       # VK_MENU press
                        u32.keybd_event(0x12, 0, 0x0002, 0)  # VK_MENU keyup
                        u32.BringWindowToTop(target)
                        u32.SetForegroundWindow(target)
                        u32.SetFocus(target)
                    finally:
                        if attached:
                            u32.AttachThreadInput(tid_me, tid_fg, False)
                    if u32.GetForegroundWindow() == target:
                        return

        import threading
        threading.Thread(target=_bring_up, daemon=True).start()
    except Exception:
        pass


def open_folder_focused(path, select_file=False):
    """開啟資料夾（或選取指定檔案）並強制將檔案總管視窗移到前景取得 Focus"""
    if not path or not os.path.exists(path):
        return
    path = os.path.normpath(os.path.abspath(path))
    is_file = os.path.isfile(path)
    folder = os.path.dirname(path) if is_file else path
    if os.name == "nt":
        try:
            import ctypes
            ctypes.windll.user32.AllowSetForegroundWindow(-1)
        except Exception:
            pass
        if is_file:
            # 自己加引號：用清單傳的話，路徑有空格時整個 "/select,…" 會被包進引號，檔案總管看不懂就改開「文件」
            subprocess.Popen(f'explorer.exe /select,"{path}"')
        else:
            subprocess.Popen(["explorer.exe", folder])
        _allow_fg_and_focus(os.path.basename(folder), is_folder=True)
    else:
        subprocess.Popen(["xdg-open", folder])


def open_url_focused(url):
    """開啟網頁並強制將瀏覽器視窗移到前景取得 Focus"""
    u = str(url or "")
    if not u.lower().startswith(("https://", "http://")):
        return
    if os.name == "nt":
        try:
            import ctypes
            ctypes.windll.user32.AllowSetForegroundWindow(-1)
        except Exception:
            pass
        os.startfile(u)
        _allow_fg_and_focus("", is_folder=False)
    else:
        import webbrowser
        webbrowser.open(u)
