"""
Chibi3D Direct 共用的非介面函式: 設定檔、作品清單、venv 檢查。只用 Python 標準函式庫。

venv、Edge 視窗等工具從 imgTo3d 轉接 (../../../imgTo3d/core/app_common.py), 預設也共用 imgTo3d 的 venv。
捏塑只要 numpy / trimesh / scikit-image / scipy, 不需要 PyTorch 和任何 AI 模型。
"""
import json
import os
import sys

CORE_DIR = os.path.dirname(os.path.abspath(__file__))
APP_DIR = os.path.dirname(CORE_DIR)
IMG_CORE = os.path.normpath(os.path.join(APP_DIR, "..", "imgto3d", "core"))  # chibi3d/direct -> chibi3d/imgto3d
WORKER = os.path.join(CORE_DIR, "sculpt.py")
LLM_WORKER = os.path.join(CORE_DIR, "llm_spec.py")  # 自然語言 -> 規格 (本地小型語言模型, 常駐)
LLM_MODEL = "Qwen/Qwen2.5-1.5B-Instruct"
LLM_GB = 3.1

sys.path.insert(0, IMG_CORE)
import app_common as img_common  # noqa: E402  imgTo3d/core/app_common.py
import datadir  # noqa: E402

NO_WINDOW = img_common.NO_WINDOW
venv_python = img_common.venv_python
is_venv = img_common.is_venv
base_python = img_common.base_python
restored_geometry = img_common.restored_geometry
worker_env = img_common.worker_env
PIP_NET = img_common.PIP_NET
CHECK_SCRIPT = img_common.CHECK_SCRIPT

# import 名稱 -> pip 套件名稱 (捏塑 + imgTo3d 的輸出函式要用的)
REQUIRED = {"numpy": "numpy", "PIL": "pillow", "scipy": "scipy", "skimage": "scikit-image", "trimesh": "trimesh",
            "networkx": "networkx", "fast_simplification": "fast-simplification"}

# 細緻度: (名稱, 格子數, 面數上限)
QUALITY = {"quick": ("快速預覽", 130, 200_000), "standard": ("標準", 240, 400_000), "fine": ("精細", 320, 700_000)}
# 可拆件: (代號, 名稱)
SPLITS = [("base", "底座"), ("head", "頭"), ("arms", "手"), ("legs", "腳"), ("hat", "帽子")]


def llm_cached(venv):
    """語言模型已經下載到 venv 的 HuggingFace 快取"""
    snaps = os.path.join(os.path.abspath(venv), "models", "huggingface", "hub",
                         "models--" + LLM_MODEL.replace("/", "--"), "snapshots")
    try:
        return any(os.path.isfile(os.path.join(snaps, r, "model.safetensors")) for r in os.listdir(snaps))
    except OSError:
        return False

CFG_DIR = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "chibi3d_direct")
CFG_FILE = os.path.join(CFG_DIR, "config.json")
LOCAL_DIR = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "chibi3d_direct")
DEFAULT_OUT = os.path.join(os.path.expanduser("~"), "Documents", "Chibi3D_direct")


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
    if not cfg.get("venv"):  # 第一次: 沿用 imgTo3d 的 venv
        v = img_common.load_cfg().get("venv")
        if v:
            cfg["venv"] = v
    return cfg


def save_cfg(cfg):
    _save_json(CFG_FILE, cfg)


def works_file():
    return datadir.path("direct_works.json", os.path.join(CFG_DIR, "works.json"))


def load_works():
    return _load_json(works_file(), [])


def save_works(works):
    _save_json(works_file(), works[-300:])
