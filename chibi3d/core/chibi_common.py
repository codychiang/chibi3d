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
VERSION = "0.5.1"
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
CLOUD_GEN_WORKER = os.path.join(CORE_DIR, "cloud_gen.py")  # 雲端 Nano Banana / FLUX -> 超精緻 3D 渲染圖
WORKER_3D = os.path.join(IMG_CORE, "img2print.py")  # 圖 -> 3D 列印模型 (venv, imgTo3d)
BASE_WORKER = os.path.join(CORE_DIR, "addbase.py")  # 3D 後處理: 加底座 (venv)
BLEND_WORKER = os.path.join(CORE_DIR, "to_blend.py")  # 3D 作品 -> Blender 專案 (在 Blender 裡執行, 不是 venv)
CHECK_WORKER = os.path.join(CORE_DIR, "printcheck.py")  # 列印前健檢 (venv)
PREP_WORKER = os.path.join(CORE_DIR, "prep3d.py")  # 轉 3D 前整理概念圖: 只留主角、置中 (venv)

sys.path.insert(0, IMG_CORE)
import app_common as img_common  # noqa: E402  imgTo3d/core/app_common.py
import datadir  # noqa: E402

NO_WINDOW = img_common.NO_WINDOW
venv_python = img_common.venv_python
is_venv = img_common.is_venv
base_python = img_common.base_python
detect_nvidia = img_common.detect_nvidia
restored_geometry = img_common.restored_geometry
worker_env = img_common.worker_env  # HF_HOME = <venv>\models\huggingface (和 imgTo3d 同一份模型快取)
sidecar_result = img_common.sidecar_result
result_usable = img_common.result_usable
open_folder_focused = img_common.open_folder_focused
open_url_focused = img_common.open_url_focused
PIP_NET = img_common.PIP_NET
CHECK_SCRIPT = img_common.CHECK_SCRIPT

# imgTo3d 需要的套件 + 翻譯模型 (中文描述 -> 英文提示詞) 需要的
REQUIRED = dict(img_common.REQUIRED, sentencepiece="sentencepiece", sacremoses="sacremoses")

# ---------------------------------------------------------------- 存放位置
# CHIBI3D_HOME: 測試用, 指到別的資料夾就不會動到使用者自己的設定和作品清單
CFG_DIR = os.environ.get("CHIBI3D_HOME") or os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "chibi3d")
CFG_FILE = os.path.join(CFG_DIR, "config.json")
LOCAL_DIR = (os.path.join(os.environ["CHIBI3D_HOME"], "local") if os.environ.get("CHIBI3D_HOME")
             else os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "chibi3d"))
GEMINI_KEY_FILE = os.path.join(LOCAL_DIR, "gemini_key")  # Google AI Studio 金鑰 (本機存放, 不進日誌)
META_KEY_FILE = os.path.join(LOCAL_DIR, "meta_key")  # Meta Model API 金鑰 (Muse Image 2 生圖; LLM_ 開頭, 本機存放, 不進日誌)
SERVER_FILE = os.path.join(LOCAL_DIR, "server.json")  # 目前執行中的後端服務網址與 PID (關視窗背景續跑、下次啟動自動重連用)
DEFAULT_OUT = os.path.join(os.path.expanduser("~"), "Documents", "Chibi3D")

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

# ---------------------------------------------------------------- 雲端超精緻 3D 生圖引擎與風格
CLOUD_ENGINES = {
    "antigravity": {
        "name": "🤖 Antigravity 雲端精繪（Nano Banana · 最佳免費）",
        "desc": "直接透過本機 Antigravity 呼叫內建 Nano Banana 畫出超精緻 3D 圖（由 Antigravity 啟動即自動連線，免金鑰、可與本機轉 3D 同時跑）",
        "provider": "antigravity", "model_id": "antigravity-nano-banana", "supports_ref": True,
    },
    "sana-local": {
        "name": "💻 本機超精緻 1024px（NVIDIA Sana Sprint 1.6B · 免費無限）",
        "desc": "100% 本機離線免費、不限次數！採用 NVIDIA 次世代線性注意力架構＋Gemma2 長文理解（原生 1024×1024、僅 2 步極速出圖，4GB 顯卡分流執行；首次使用自動下載約 9.7 GB）",
        "provider": "local", "model_id": "Efficient-Large-Model/Sana_Sprint_1.6B_1024px_diffusers", "supports_ref": False,
    },
    "muse-image-2": {
        "name": "🆕 Muse Image 2（Meta · 每張約 US$0.01）",
        "desc": "Meta 2026-12 推出的最新生圖模型：中文長描述、角色一致、支援參考圖立體重繪（最多 10 張）。用自己的 Meta Model API 金鑰，依張數計費",
        "provider": "meta", "model_id": "muse-image-2.0", "supports_ref": True,
    },
    "flux-hf": {
        "name": "FLUX.1 Schnell（Hugging Face 雲端）",
        "desc": "共用現有 Hugging Face Token，1024×1024 高解析快速生圖（僅文字描述，不佔本機顯存）",
        "provider": "hf", "model_id": "black-forest-labs/FLUX.1-schnell", "supports_ref": False,
    },
    "nano-banana": {
        "name": "Nano Banana（Google AI Studio API）",
        "desc": "使用自己的 Gemini API Key（需 Google AI Studio 計費額度），支援長篇中文與參考圖立體重繪",
        "provider": "gemini", "model_id": "gemini-2.5-flash-image", "supports_ref": True,
    },
    "nano-banana-pro": {
        "name": "Nano Banana Pro（Gemini 3 Pro Image API）",
        "desc": "Google 旗艦 API 生圖（需 Google AI Studio 計費額度），支援參考圖重繪",
        "provider": "gemini", "model_id": "gemini-3-pro-image", "supports_ref": True,
    },
}

CLOUD_STYLES = {
    "scale": ("1/7 日系精緻比例公仔", "動態姿勢、細緻髮絲與百褶裙、PVC 柔光膚質（Good Smile / Alter 風格）"),
    "nendo": ("Q 版霧面軟膠黏土人", "二頭身圓潤臉龐、多層次大眼、針織與大衣質感、無底座平站"),
    "plush": ("超柔軟短絨毛坐姿玩偶", "真實短絨毛纖維、刺繡眼神與車縫線細節、圓滾滾坐姿"),
    "arttoy": ("設計師盲盒潮玩公仔", "POP MART 風格緞面樹脂質感、鮮明造型與攝影棚柔光"),
}

CLOUD_SAMPLES = [
    {
        "title": "🎀 1/7 貓耳針織帽跳躍少女",
        "style": "scale",
        "desc": "戴著薄荷綠滾邊白色貓耳針織帽與十字髮夾的奶茶棕長髮少女，左眼俏皮眨眼、右眼琥珀金，穿藍色蝴蝶結白襯衫百褶短裙外搭超大薄荷綠菱格燈籠袖白開襟外套（袖上點綴淡紫與黃色小花），單腳躍起姿勢、大腿腿環、泡泡白短襪與黃色厚底瑪莉珍鞋，身後細長貓尾串著白色小貓頭珠飾與蓬鬆毛刷尾尖",
    },
    {
        "title": "🧝 Q 版銀髮精靈厚圍巾法師",
        "style": "nendo",
        "desc": "二頭身霧面軟膠Q版銀白雙馬尾精靈少女，水平尖長的精靈耳、中分蓬鬆瀏海、翠綠漸層大眼與橢圓小豆眉、臉頰三道斜線腮紅；下巴埋在厚實天藍色雙圈針織圍巾裡（右側有摺疊結與羅紋方尾），身穿米白A字雙排扣冬大衣（兩排共六顆古銅金圓釦）與深棕色小短靴",
    },
    {
        "title": "🐥 抱頭小鴨＆披風企鵝絨毛組",
        "style": "plush",
        "desc": "兩隻並排坐著的超柔軟短絨毛玩偶：左邊是圓胖亮黃色小鴨，雙手抱著頭頂（頭痛姿勢）、寬扁奶油白鴨嘴、呆萌白眼黑點瞳孔與頭頂三根黑毛；右邊是雙色藍小企鵝，深藍頭套、額頭淺藍皇冠尖角、雪白臉頰、圓橘鳥喙、深藍小披風領口下有兩顆白圓點與橘色V字坐姿腳掌",
    },
    {
        "title": "🦊 星夜魔法小狐狸盲盒潮玩",
        "style": "arttoy",
        "desc": "身穿深藍星空金邊斗篷的雪白Q版九尾小狐狸魔法師，戴著微歪的星月尖頂巫師帽，雙手捧著發光淡金色水晶星球的設計師潮玩公仔，緞面霧光樹脂搭配透明漸層星光材質細節",
    },
]

# ---------------------------------------------------------------- 圖 -> 3D (imgTo3d)
FAST_PAINT = ["--paint-steps", "15", "--no-delight"]
HQ_PAINT = ["--paint-steps", "30", "--no-delight", "--paint-faces", "80000", "--fuse-front"]
PRESETS_3D = {  # 依品質由最好到最差排序: key: (名稱, 說明, img2print 參數, 預估用的 EST_SEC 項目)
    "direct3d": ("Direct3D-V3（雲端形狀＋本機上色）", "五官、髮束、衣褶最清楚。形狀在雲端做（圖片會匿名上傳到作者的 Hugging Face 網站，不用 token），顏色由本機混元畫。免費；網站不能用時自動改用本機模型",
                 ["--mode", "hy", "--hy-quality", "d3d", *HQ_PAINT], ["hy_base", "hy_shape_d3d", "hy_paint_hq"]),
    "trellis": ("TRELLIS（雲端 · 最快）", "Hugging Face 雲端大顯卡，形狀和顏色都在雲端做，細節較粗；免費帳號每天有 ZeroGPU 額度（需填 HF token），用完可改用下方本機旗艦／超精細",
                ["--mode", "trellis"], ["trellis"]),
    "flagship": ("👑 旗艦超精細 2.1（本機最強）", "最新混元 Hunyuan3D-2.1 (3.05B MoE) 形狀＋8 萬面 30 步高精貼圖＋480 高密封口＋正面原圖 1024px 高清五官融合（本機免費不限次；首次下載約 7.4 GB）",
                 ["--mode", "hy", "--hy-quality", "v21", *HQ_PAINT], ["hy_base", "hy_shape_v21", "hy_paint_hq"]),
    # 完整版 Hunyuan3D-2 (mini 的兩倍大): 雙馬尾、層層裙襬這類複雜角色明顯較好 (設計手冊 18 節)
    "ultra": ("超精細 2.0（本機高速高質）", "完整版混元 1.1B 形狀＋AI 360° 貼圖＋正面高清五官融合：速度比旗艦 2.1 快一倍，本機免費不限次；首次下載約 5 GB",
              ["--mode", "hy", "--hy-quality", "ultra", *FAST_PAINT, "--fuse-front"], ["hy_base", "hy_shape_ultra", "hy_paint"]),
    # AI 生成的概念圖本來就是柔光: 貼圖不做去光影, 多視角繪圖 15 步 (實測 4 GB 顯卡「標準」16.5 -> 11.6 分鐘, 顏色差不多)
    "fine": ("精細", "混元 2mini 形狀精細＋AI 360° 貼圖（本機速度與品質均衡）", ["--mode", "hy", "--hy-quality", "fine", *FAST_PAINT],
             ["hy_base", "hy_shape_fine", "hy_paint"]),
    "standard": ("標準", "混元形狀快速＋AI 貼圖", ["--mode", "hy", "--hy-quality", "fast", *FAST_PAINT],
                 ["hy_base", "hy_shape_fast", "hy_paint"]),
    "preview": ("快速預覽", "混元形狀快速，顏色只用圖片投影（背面細節較少）", ["--mode", "hy", "--hy-quality", "fast", "--no-paint"],
                ["hy_base", "hy_shape_fast", "hy_project"]),
    "triposr": ("TripoSR（粗略）", "較舊的開源模型：表面凹凸、臉部糊，只適合看大概形狀；要列印請用上方引擎", ["--mode", "ai"], ["ai"]),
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


def detect_bambu(cfg):
    """bambu-studio.exe 的位置: 設定裡指定的優先, 再查安裝紀錄 (登錄檔) 與預設資料夾; 找不到回傳 None。
    不靠 .3mf 的預設程式: 常常被 Windows 的 3D 檢視器之類的 App 佔走"""
    cands = [cfg.get("bambu") or ""]
    try:
        import winreg
        key = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\Bambu Studio"
        for hive in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
            for view in (winreg.KEY_WOW64_64KEY, winreg.KEY_WOW64_32KEY):
                try:
                    with winreg.OpenKey(hive, key, 0, winreg.KEY_READ | view) as k:
                        cands.append(winreg.QueryValueEx(k, "DisplayIcon")[0].strip('"').split(",")[0])
                except OSError:
                    pass
    except ImportError:
        pass
    for root in (os.environ.get("ProgramFiles", r"C:\Program Files"), os.environ.get("ProgramW6432", ""),
                 os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs")):
        if root:
            cands.append(os.path.join(root, "Bambu Studio", "bambu-studio.exe"))
    return next((p for p in cands if p.lower().endswith("bambu-studio.exe") and os.path.isfile(p)), None)


def detect_blender(cfg=None):
    """blender.exe 的位置: 設定裡指定的優先, 否則找 Program Files 裡版本最新的; 找不到回傳 None"""
    import glob
    p = (cfg or {}).get("blender") or ""
    if p and os.path.isfile(p):
        return p
    found = []
    for root in {os.environ.get("ProgramFiles", r"C:\Program Files"), os.environ.get("ProgramW6432", ""),
                 os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs")}:
        if root:
            found += glob.glob(os.path.join(root, "Blender Foundation", "*", "blender.exe"))
    found += [p for p in glob.glob(os.path.join(os.environ.get("ProgramFiles(x86)", ""), "Steam", "steamapps",
                                                "common", "Blender", "blender.exe")) if os.environ.get("ProgramFiles(x86)")]
    return max(found, key=lambda f: version_tuple(os.path.basename(os.path.dirname(f)))) if found else None


def load_cfg():
    cfg = _load_json(CFG_FILE, {})
    if not cfg.get("venv"):  # 第一次: 沿用 imgTo3d 的 venv (模型已經下載好)
        v = img_common.load_cfg().get("venv")
        if v:
            cfg["venv"] = v
    return cfg


def save_cfg(cfg):
    _save_json(CFG_FILE, cfg)


def works_file():
    return datadir.path("works.json", os.path.join(CFG_DIR, "works.json"))


def load_works():
    return _load_json(works_file(), [])


def save_works(works):
    _save_json(works_file(), works[-300:])
