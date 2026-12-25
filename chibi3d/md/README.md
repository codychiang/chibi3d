# Chibi3D Studio 文件總覽

> 這個資料夾是 Chibi3D Studio 的**全部紀錄**。目標：程式碼遺失或要重寫時，照這些文件的順序讀、照著做，就能把目前的程式還原出來。
> 版本：程式 `core/chibi_common.py` 的 `VERSION`（0.5.1）；最後整理 2026-12-25；原始碼倉庫 https://github.com/codychiang/chibi3d

## 這是什麼

一套 Windows 桌面 App（Python 服務＋Edge App 視窗）：用一句描述、一張圖片，或直接用程式捏，做出**可以 3D 列印的 Q 版公仔**（STL、多色 3MF），再加上分色、混色、編輯、Blender 算圖、上架素材等後續處理。共三個分頁程式：

| 程式 | 資料夾 | 做什麼 | 設計文件 |
|---|---|---|---|
| 主程式（超精緻 3D、AI 生圖、雲端轉 3D、說明、Hello） | `chibi3d/`（`web_app/`、`core/`） | 描述／圖片 → 概念圖 → 3D、混色調色盤、Blender、作品管理 | [設計手冊.md](設計手冊.md) |
| 直接捏塑 | `chibi3d/direct/` | 不經過圖片，用 SDF 程式捏公仔；造型編輯、自由捏塑 | [../direct/md/設計手冊.md](../direct/md/設計手冊.md) |
| 圖片 → 3D（核心 img2print） | `chibi3d/imgto3d/` | 圖片轉 3D 列印模型的核心（主程式和直接捏塑都用它輸出） | [../imgto3d/md/設計手冊.md](../imgto3d/md/設計手冊.md) |

## 文件清單

| 文件 | 內容 | 怎麼來的 |
|---|---|---|
| **README.md**（本檔） | 總覽、閱讀與還原順序 | 手寫 |
| [環境與安裝.md](環境與安裝.md) | Python、venv、AI 模型、Blender、Edge；從零建環境的步驟 | 手寫 |
| [requirements-venv.txt](requirements-venv.txt) | AI venv 的精確套件版本（pip freeze） | 自動 |
| [設計手冊.md](設計手冊.md) | 主程式的完整設計：架構、流程、每個 RPC、每個畫面元件、混色調色盤 | 手寫（隨功能更新） |
| [資料格式與協定.md](資料格式與協定.md) | 所有設定檔、作品清單、結果檔、網格快取、規格的欄位；網頁 ↔ 服務、服務 ↔ 子程序的協定 | 手寫 |
| [檔案清單.md](檔案清單.md) | 每個原始碼檔案的用途與行數 | 自動 |
| [第三方元件.md](第三方元件.md) | 內含的第三方程式碼與函式庫：來源、版本、授權 | 手寫 |
| [測試與驗證.md](測試與驗證.md) | 每個功能怎麼驗證（指令、預期結果） | 手寫 |
| [開發守則與經驗.md](開發守則與經驗.md) | 寫程式的規則、踩過的坑、不能改的地方 | 手寫 |
| [路線圖.md](路線圖.md) | 每個版本做了什麼、接下來的優先順序 | 手寫 |
| [變更紀錄.md](變更紀錄.md) | 完整 git 歷史 | 自動 |
| [多色小重音分析.md](多色小重音分析.md) | 多色列印的小特徵（眼睛、嘴巴）分析 | 手寫（研究紀錄） |
| [產生文件.py](產生文件.py) | 重新產生上面三份「自動」文件 | 程式 |
| `make_icon.py` | 產生程式圖示 `chibi3d.ico` | 程式 |

## 還原程式的順序

1. **建環境**：照 [環境與安裝.md](環境與安裝.md) 裝 Python 3.12 以上、建 AI venv（`requirements-venv.txt`）、裝 Blender 與 Edge。
2. **看全貌**：讀 [設計手冊.md](設計手冊.md) 第 1 部（產品、架構、資料夾）＋ 本資料夾的 [資料格式與協定.md](資料格式與協定.md)。
3. **底層先做**（其他東西都靠它們）：
   1. `core/webrpc.py`、`core/rpc.js`（網頁 ↔ Python 的連線，設計手冊第 6 章）
   2. `core/worker.py`、`core/errors.py`（子程序協定與白話錯誤）
   3. `imgto3d/core/` 的 `app_common.py`、`datadir.py`、`progress_state.py`、`img2print.py`（3D 核心與輸出：STL、3MF、預覽 GLB、預覽圖、網格快取）——見 imgto3d 設計手冊
   4. `core/chibi_common.py`、`core/licensing.py`
4. **主程式服務**：`web_app/main.py`（Studio 狀態、雙軌佇列、全部 RPC），設計手冊第 2～5 部。
5. **主程式介面**：`web_app/web/`（shell、ultra、index、mixer、help），設計手冊第 6、8 部。
6. **AI 子程序**：`core/chibi_gen.py`、`cloud_gen.py`、`prep3d.py`、`addbase.py`、`printcheck.py`、`to_blend.py`（Blender）、`share_template.html`。
7. **直接捏塑**：照 [direct 設計手冊](../direct/md/設計手冊.md)：`sdf.py` → `parts/` → `spec.py` → `sculpt.py` → `apply_sculpt.py` → `web_app/`。
8. **打包**：`tools/`（`build_release.py`、`launcher.py`、`installer.iss`、`packager.pyw`），設計手冊第 22 章「散布」。
9. **驗證**：照 [測試與驗證.md](測試與驗證.md) 一項一項跑。
10. **對照**：用 [檔案清單.md](檔案清單.md) 確認每個檔案都在、用途對得上；第三方程式碼照 [第三方元件.md](第三方元件.md) 從原始來源取得。

## 維護這些文件

- 加功能時：同一個 commit 裡更新 **設計手冊**（或 direct／imgto3d 的設計手冊）、**說明書**（`web_app/web/help.html`，給使用者看的）、**路線圖**。
- 新增資料欄位或檔案格式：更新 **資料格式與協定.md**。
- commit 之後：`python md\產生文件.py` 重新產生檔案清單、變更紀錄、套件版本，再 commit 一次。
