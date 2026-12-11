"""
打包散布用的 zip: dist/Chibi3D-<版本>.zip (只用標準函式庫, 系統 Python 執行)。

  python tools\\build_release.py

zip 內容 (解壓縮後雙擊「Start Chibi3D.bat」或 chibi3d\\setup.bat 就能用):
  Chibi3D/
    Start Chibi3D.bat        呼叫 chibi3d\\setup.bat (檢查 / 安裝 Python, 再啟動)
    讀我.txt                 安裝與使用說明、授權摘要
    chibi3d/                 本程式 (不含 dist、tools、__pycache__)
    imgTo3d/core/            轉 3D 用的 imgTo3d 核心 (含混元 3D、TripoSR 程式碼與授權檔)
不包含: Python 本身、venv、AI 模型 (第一次使用時由程式下載到 venv), 使用者的設定與作品。
"""
import os
import sys
import time
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.dirname(HERE)  # chibi3d/
WS = os.path.dirname(APP)  # 放 chibi3d 和 imgTo3d 的資料夾
sys.path.insert(0, os.path.join(APP, "core"))
import chibi_common as cc  # noqa: E402

SKIP_DIRS = {"__pycache__", "dist", "tools", ".git", ".backup", ".remote"}
SKIP_EXT = {".pyc", ".pyo", ".log", ".tmp"}

START_BAT = (
    "@echo off\r\n"
    "rem Chibi3D Studio: checks / installs Python, then starts the app. Pure ASCII.\r\n"
    'call "%~dp0chibi3d\\setup.bat"\r\n'
)

README = """Chibi3D Studio {ver}
用一句描述或隨機產生 Q 版角色，轉成可以 3D 列印的模型（STL／多色 3MF）。

■ 安裝
1. 把整個 Chibi3D 資料夾放到想要的位置（路徑不要有特殊符號）。
2. 雙擊「Start Chibi3D.bat」。
   - 電腦沒有 Python 時會問要不要自動安裝 Python 3.12（只裝在目前的使用者，不需要系統管理員）。
3. 第一次開啟會出現設定精靈：選一個空資料夾當 AI 環境（venv，約 10 GB），按「建立 / 修復套件」。
   AI 模型第一次使用時才下載：生圖約 2.6 GB；轉 3D 用混元約 32 GB、用 TripoSR 約 1.7 GB。

■ 建議硬體
- NVIDIA 顯示卡 4 GB 以上（沒有也能用 CPU，但轉 3D 會很慢）
- 硬碟可用空間 50 GB 以上

■ 授權
本程式使用多個開源 AI 模型，各有授權條件（例如混元 3D 不適用於歐盟、英國、韓國）。
請在程式右下角「關於 / 授權」查看；每個作品資料夾都會附 CREDITS.txt。
商業使用前請閱讀各授權全文。

打包時間：{when}
"""


def add_tree(z, src, arc_root):
    n = 0
    for root, dirs, files in os.walk(src):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for f in files:
            if os.path.splitext(f)[1].lower() in SKIP_EXT:
                continue
            p = os.path.join(root, f)
            z.write(p, os.path.join(arc_root, os.path.relpath(p, src)))
            n += 1
    return n


def main():
    img_core = os.path.join(WS, "imgTo3d", "core")
    if not os.path.isfile(os.path.join(img_core, "img2print.py")):
        sys.exit(f"找不到 imgTo3d：{img_core}")
    dist = os.path.join(APP, "dist")
    os.makedirs(dist, exist_ok=True)
    dst = os.path.join(dist, f"Chibi3D-{cc.VERSION}.zip")
    with zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as z:
        n = add_tree(z, APP, "Chibi3D/chibi3d")
        n += add_tree(z, img_core, "Chibi3D/imgTo3d/core")
        z.writestr("Chibi3D/Start Chibi3D.bat", START_BAT)
        z.writestr("Chibi3D/讀我.txt", README.format(ver=cc.VERSION, when=time.strftime("%Y-%m-%d %H:%M")))
    print(f"已打包 {n + 2} 個檔案：{dst}（{os.path.getsize(dst) / 1e6:.1f} MB）")


if __name__ == "__main__":
    main()
