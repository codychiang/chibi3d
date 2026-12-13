// Chibi3D Studio 的 Python 函式: 介面程式只用這裡的函式, 看不到網址和連線細節。
// 每個函式對應 web_app/main.py 裡 @app.expose 的同名 Python 函式 (makeModel <-> make_model)。
// 全部是 async; Python 端 raise RpcError("…") 時, 這裡會丟出 PyError 例外 (e.message 是給使用者看的話)。
import { call, listen } from "/rpc.js";

export { PyError } from "/rpc.js";

// ---------- 狀態
/** 全部狀態 (每秒呼叫): 作品、進度、設定、模型、預估、從第 since 行開始的新日誌; selected = 選中的作品 id */
export const getState = (since = 0, selected = null) => call("get_state", { since, selected });
/** 儲存設定 (只改有給的欄位), 例如 saveSettings({ model: "sd-turbo", count: 4 }) */
export const saveSettings = (changes) => call("save_settings", { changes });

// ---------- 產生
/** 依目前主題隨機一個角色 → { zh, en } */
export const randomCharacter = () => call("random_character");
/** 新作品 → 作品 id。desc: 描述 (中英文); subject: 英文提示詞; 都空白 = 隨機; then3d: 接著自動轉 3D */
export const generate = (desc, { subject = "", style = null, then3d = false } = {}) =>
  call("generate", { desc, subject, style, then3d });
/** 一次排入 count 個不重複的隨機角色 → 作品 id 清單 */
export const generateBatch = (count, then3d = true) => call("generate_batch", { count, then3d });
/** 同一個作品再產生幾張 */
export const generateMore = (workId) => call("generate_more", { work_id: workId });
/** 以第 index 張概念圖為基礎變化 (保留樣子、改細節) */
export const generateVariant = (workId, index) => call("generate_variant", { work_id: workId, index });
/** 選擇要轉 3D 的那張概念圖 */
export const chooseImage = (workId, index) => call("choose_image", { work_id: workId, index });

// ---------- 3D
/** 把選中的概念圖轉成 3D (restart: 不重用上次的中間結果) */
export const makeModel = (workId, restart = false) => call("make_model", { work_id: workId, restart });
/** 依設定加底座 / 鑰匙圈掛環 */
export const addBase = (workId) => call("add_base", { work_id: workId });
/** 停止目前的工作, 並取消排隊中的 */
export const stopAll = () => call("stop_all");

// ---------- 作品管理
/** 收藏 / 取消收藏 → 新的狀態 (true = 已收藏) */
export const toggleFavorite = (workId) => call("toggle_favorite", { work_id: workId });
/** 從清單移除 (deleteFiles: 連檔案一起刪) */
export const removeWork = (workId, deleteFiles = false) => call("remove_work", { work_id: workId, delete_files: deleteFiles });
/** 匯出作品包 zip → zip 路徑 (同時在檔案總管選取) */
export const exportWork = (workId) => call("export_work", { work_id: workId });
/** 在檔案總管開啟檔案所在的資料夾 */
export const openFolder = (path) => call("open_folder", { path });
/** 用瀏覽器開網址 (只允許 http / https) */
export const openUrl = (url) => call("open_url", { url });

// ---------- 環境與設定
/** 跳出選資料夾視窗 → 新的輸出資料夾 */
export const chooseOutputFolder = () => call("choose_output_folder");
/** 跳出選資料夾視窗 → 新的 venv 路徑 */
export const chooseVenvFolder = () => call("choose_venv_folder");
/** 建立 venv / 安裝缺少的套件 (背景執行) */
export const repairEnvironment = () => call("repair_environment");
/** 首次啟動精靈完成 */
export const finishSetup = ({ applyRecommended = true, commercial = false, region = "TW" } = {}) =>
  call("finish_setup", { apply_recommended: applyRecommended, commercial, region });
/** 檢查新版本 (url 有給就先存起來) → { state, version, url, notes } */
export const checkForUpdate = (url) => call("check_for_update", url === undefined ? {} : { url });
/** 打包問題回報 zip → zip 路徑 */
export const createReport = () => call("create_report");

// ---------- 視窗
/** 主視窗縮小 / 還原 (縮小時右下角顯示小進度條) */
export const setWindowVisible = (visible) => call("set_window_visible", { visible });
/** 結束程式 */
export const quitApp = () => call("quit_app");

// ---------- Python 主動通知
/** 一個工作做完 (成功、失敗或停止): cb({ id, phase, status, name }) */
export const onJobDone = (cb) => listen("job_done", cb);

/** 描述裡認得出的動物 (會畫出牠的臉型) => 中文名或 "" */
export const faceHint = (desc, subject = "") => call("face_hint", { desc, subject });

/** 存 Hugging Face token (TRELLIS 雲端用自己的額度); "" = 刪掉 => 現在有沒有設定 */
export const saveHfToken = (token) => call("save_hf_token", { token });

/** 「下載」資料夾裡最近最新的 3D 模型檔 => { path: 路徑或 null, name, age_min, dir } */
export const newestDownloadModel = (hours = 6) => call("newest_download_model", { hours });

// ---------- 分頁
/** 另外的分頁的網址 => { url: 網址或 null, why: 還不能用的原因 }
 *  name: "direct" = 直接捏塑 (direct/), "image" = 圖片 → 3D (imgto3d/) */
export const getSideTab = (tab) => call("get_side_tab", { tab });
