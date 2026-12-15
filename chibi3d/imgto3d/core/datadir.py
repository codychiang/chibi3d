"""
作品庫的位置: 使用者在「📁 儲存位置」選的資料夾, 三個工具的東西全部在裡面:

  <儲存位置>/
    AI生圖/  直接捏塑/  圖片轉3D/   作品
    系統資料/                       作品清單、預覽圖、快取、拖放進來的圖 (path() 給的位置)

換資料夾 = 換一個作品庫。還沒選過 (或 imgTo3d 單獨執行) 時用以前在 AppData 的位置 (legacy)。
不放進來的: 程式設定、金鑰、日誌 (屬於這台電腦, 不屬於作品)。
"""
import json
import os

SUB = "系統資料"
ENV = "CHIBI3D_STORAGE"  # 主程式設好, 它啟動的服務和轉換程式都會繼承; 空字串 = 沒有作品庫


def root() -> str:
    """儲存位置; 沒設定過 = "" """
    if ENV not in os.environ:  # 不是主程式啟動的: 自己看主程式的設定檔
        home = os.environ.get("CHIBI3D_HOME") or os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "chibi3d")
        try:
            with open(os.path.join(home, "config.json"), encoding="utf-8-sig") as f:
                os.environ[ENV] = json.load(f).get("storage_root") or ""
        except (OSError, ValueError, AttributeError):
            os.environ[ENV] = ""
    return os.environ[ENV]


def set_root(path) -> None:
    os.environ[ENV] = path or ""


def path(name, legacy) -> str:
    """系統資料裡的檔案或資料夾; 沒有作品庫時是 legacy"""
    r = root()
    return os.path.join(r, SUB, name) if r else legacy
