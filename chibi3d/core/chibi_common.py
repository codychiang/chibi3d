"""
Chibi3D 共用的非介面函式: 設定檔、作品清單、模型目錄、預估時間、venv 檢查。只用 Python 標準函式庫。

圖 -> 3D 這一段直接用 imgTo3d 的核心 (../../imgTo3d/core/img2print.py), 不另外複製:
  - 共用同一個 venv 和已下載的混元 3D / TripoSR 模型 (不用再下載 40 GB)
  - imgTo3d 的 venv 檢查、預估時間等函式從這裡轉接 (img_common)
"""
import json
import os
import sys

APP_NAME = "Chibi3D Studio"
VERSION = "0.5.0"
# 檢查新版本: 版本資訊 JSON 的網址 ({"version": "0.6.0", "url": 下載頁, "notes": 更新說明})。
# 空白 = 不檢查 (不連網); 使用者也可以在「關於」裡自己設定 (config.json 的 update_url)
UPDATE_URL = ""


def version_tuple(v):
    import re
    return tuple(int(x) for x in re.findall(r"\d+", str(v))[:3]) or (0,)

CORE_DIR = os.path.dirname(os.path.abspath(__file__))
APP_DIR = os.path.dirname(CORE_DIR)
IMG_CORE = os.path.join(APP_DIR, "imgto3d", "core")  # 圖 -> 3D 的核心 (原本獨立的 imgTo3d, 已搬進 chibi3d/imgto3d)
# 「直接捏塑」分頁: direct/ (不經過 2D 圖, 用程式直接捏出可拆件公仔; 本身也能單獨執行)
DIRECT_MAIN = os.path.join(APP_DIR, "direct", "web_app", "main.py")
# 「圖片 → 3D」分頁: imgto3d/ (用自己的圖片轉 3D、浮雕、手動塗色; 本身也能單獨執行)
IMAGE_MAIN = os.path.join(APP_DIR, "imgto3d", "web_app", "main.py")
GEN_WORKER = os.path.join(CORE_DIR, "chibi_gen.py")  # 文字 -> Q 版概念圖 (venv)
WORKER_3D = os.path.join(IMG_CORE, "img2print.py")  # 圖 -> 3D 列印模型 (venv, imgTo3d)
BASE_WORKER = os.path.join(CORE_DIR, "addbase.py")  # 3D 後處理: 加底座 (venv)
PREP_WORKER = os.path.join(CORE_DIR, "prep3d.py")  # 轉 3D 前整理概念圖: 只留主角、置中 (venv)

sys.path.insert(0, IMG_CORE)
import app_common as img_common  # noqa: E402  imgTo3d/core/app_common.py

NO_WINDOW = img_common.NO_WINDOW
venv_python = img_common.venv_python
is_venv = img_common.is_venv
base_python = img_common.base_python
detect_nvidia = img_common.detect_nvidia
restored_geometry = img_common.restored_geometry
worker_env = img_common.worker_env  # HF_HOME = <venv>\models\huggingface (和 imgTo3d 同一份模型快取)
sidecar_result = img_common.sidecar_result
result_usable = img_common.result_usable
PIP_NET = img_common.PIP_NET
CHECK_SCRIPT = img_common.CHECK_SCRIPT

# imgTo3d 需要的套件 + 翻譯模型 (中文描述 -> 英文提示詞) 需要的
REQUIRED = dict(img_common.REQUIRED, sentencepiece="sentencepiece", sacremoses="sacremoses")

# ---------------------------------------------------------------- 存放位置
# CHIBI3D_HOME: 測試用, 指到別的資料夾就不會動到使用者自己的設定和作品清單
CFG_DIR = os.environ.get("CHIBI3D_HOME") or os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "chibi3d")
CFG_FILE = os.path.join(CFG_DIR, "config.json")
WORKS_FILE = os.path.join(CFG_DIR, "works.json")
LOCAL_DIR = (os.path.join(os.environ["CHIBI3D_HOME"], "local") if os.environ.get("CHIBI3D_HOME")
             else os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "chibi3d"))
DEFAULT_OUT = os.path.join(os.path.expanduser("~"), "Documents", "Chibi3D")
PREVIEW_DIR_3D = os.path.join(os.environ.get("LOCALAPPDATA", ""), "img2print", "previews")  # img2print 的預覽

# ---------------------------------------------------------------- 文字 -> 圖 模型
# allow: 只下載 fp16 權重 (CPU 執行時載入後轉成 float32), 不下載 repo 裡用不到的單檔版本
_FP16 = ["model_index.json", "*/config.json", "scheduler/*", "tokenizer*/*", "feature_extractor/*",
         "*/*.fp16.safetensors"]
T2I = {
    "sd-turbo": {
        "name": "SD Turbo（最快）", "desc": "1～4 步出圖，CPU 也跑得動；512×512",
        "repo": "stabilityai/sd-turbo", "allow": _FP16, "ignore": [], "check": "unet/diffusion_pytorch_model.fp16.safetensors",
        "gb": 2.6, "steps": [1, 4, 2], "guidance": 0.0, "sizes": [512], "negative": False,
        # 預估 (秒): 載入, 每步 (512×512)。SD Turbo 是 RTX 3050 Ti 4GB / 筆電 CPU 實測, 其他兩個是推估
        "est": {"gpu": (12, 0.25), "cpu": (15, 3.5)}, "license": "Stability AI Community License",
    },
    "sdxl-turbo": {
        "name": "SDXL Turbo（品質較好）", "desc": "細節和構圖比較好；4 GB 顯卡會邊算邊搬模型，比較慢",
        "repo": "stabilityai/sdxl-turbo", "allow": _FP16, "ignore": [], "check": "unet/diffusion_pytorch_model.fp16.safetensors",
        "extra": [{"repo": "madebyollin/sdxl-vae-fp16-fix", "allow": ["config.json", "diffusion_pytorch_model.safetensors"]}],
        "gb": 7.3, "steps": [1, 8, 4], "guidance": 0.0, "sizes": [512, 768], "negative": False,
        "est": {"gpu": (45, 1.6), "cpu": (45, 16.0)}, "license": "Stability AI Community License",
    },
    "dreamshaper-8": {
        "name": "DreamShaper 8（風格化）", "desc": "社群微調的 SD 1.5，可愛風格穩定、支援反向提示詞；要 15～30 步",
        "repo": "Lykon/dreamshaper-8", "allow": _FP16, "ignore": ["safety_checker/*"],
        "check": "unet/diffusion_pytorch_model.fp16.safetensors",
        "gb": 2.1, "steps": [8, 40, 20], "guidance": 6.0, "sizes": [512, 640, 768], "negative": True,
        "est": {"gpu": (20, 0.35), "cpu": (20, 4.5)}, "license": "CreativeML OpenRAIL-M",
    },
}
TRANSLATE = {"repo": "Helsinki-NLP/opus-mt-zh-en", "allow": ["*.json", "*.spm", "pytorch_model.bin"],
             "check": "pytorch_model.bin", "gb": 0.32}

# ---------------------------------------------------------------- 圖 -> 3D (imgTo3d)
FAST_PAINT = ["--paint-steps", "15", "--no-delight"]
PRESETS_3D = {  # key: (名稱, 說明, img2print 參數, 預估用的 EST_SEC 項目)
    # AI 生成的概念圖本來就是柔光: 貼圖不做去光影, 多視角繪圖 15 步 (實測 4 GB 顯卡「標準」16.5 -> 11.6 分鐘, 顏色差不多)
    "fine": ("精細", "混元形狀精細＋AI 360 度貼圖（建議）", ["--mode", "hy", "--hy-quality", "fine", *FAST_PAINT],
             ["hy_base", "hy_shape_fine", "hy_paint"]),
    # 完整版 Hunyuan3D-2 (mini 的兩倍大): 雙馬尾、層層裙襬這類複雜角色明顯較好 (設計手冊 18 節)
    "ultra": ("超精細", "完整版混元形狀＋AI 貼圖：髮束、裙褶等複雜細節最好，約多 2 分鐘；第一次要下載約 5 GB",
              ["--mode", "hy", "--hy-quality", "ultra", *FAST_PAINT], ["hy_base", "hy_shape_ultra", "hy_paint"]),
    "standard": ("標準", "混元形狀快速＋AI 貼圖", ["--mode", "hy", "--hy-quality", "fast", *FAST_PAINT],
                 ["hy_base", "hy_shape_fast", "hy_paint"]),
    "preview": ("快速預覽", "混元形狀快速，顏色用圖片投影", ["--mode", "hy", "--hy-quality", "fast", "--no-paint"],
                ["hy_base", "hy_shape_fast", "hy_project"]),
    "trellis": ("TRELLIS（雲端）", "Hugging Face 雲端，品質高；不是完全免費：免費帳號每天只有幾分鐘 GPU 額度（要填 HF token），用完要等隔天或升級付費的 HF PRO；要網路、圖片會上傳",
                ["--mode", "trellis"], ["trellis"]),
    "triposr": ("TripoSR（粗略）", "較舊的開源模型：表面凹凸、臉部糊，只適合看大概形狀；要列印請用混元", ["--mode", "ai"], ["ai"]),
}
CPU_FACTOR_3D = 8  # 3D 在 CPU 上大約慢幾倍 (粗估; 混元 AI 貼圖在 CPU 上非常慢)


def t2i_seconds(model, steps, size, count, device):
    m = T2I.get(model) or T2I["sd-turbo"]
    load, per = m["est"]["cpu" if device == "cpu" else "gpu"]
    return load + count * (steps * per * (size / 512) ** 2 + (1 if device != "cpu" else 4))


def model3d_seconds(preset, device):
    p = PRESETS_3D.get(preset) or PRESETS_3D["fine"]
    sec = sum(img_common.EST_SEC[k] for k in p[3])
    return sec * (CPU_FACTOR_3D if device == "cpu" else 1)


fmt_min = img_common.fmt_min


# ---------------------------------------------------------------- 模型快取 (只看本機)
def hub_dir(venv):
    return os.path.join(os.path.abspath(venv), "models", "huggingface", "hub")


def cached(venv, repo, check):
    """repo 的某個檔案已經在 venv 的 HuggingFace 快取裡"""
    snaps = os.path.join(hub_dir(venv), "models--" + repo.replace("/", "--"), "snapshots")
    try:
        return any(os.path.isfile(os.path.join(snaps, r, *check.split("/"))) for r in os.listdir(snaps))
    except OSError:
        return False


# ---------------------------------------------------------------- 設定檔 / 作品清單
def _load_json(path, default):
    try:
        with open(path, encoding="utf-8-sig") as f:
            data = json.load(f)
        return data if isinstance(data, type(default)) else default
    except Exception:
        return default


def _save_json(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)


def load_cfg():
    cfg = _load_json(CFG_FILE, {})
    if not cfg.get("venv"):  # 第一次: 沿用 imgTo3d 的 venv (模型已經下載好)
        v = img_common.load_cfg().get("venv")
        if v:
            cfg["venv"] = v
    return cfg


def save_cfg(cfg):
    _save_json(CFG_FILE, cfg)


def load_works():
    return _load_json(WORKS_FILE, [])


def save_works(works):
    _save_json(WORKS_FILE, works[-300:])
