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
/** 把選中的概念圖轉成 3D (restart: 不重用上次的中間結果; preset3d: 可覆寫本次使用的 3D 參數組) */
export const makeModel = (workId, restart = false, preset3d = null) =>
  call("make_model", { work_id: workId, restart, preset3d });
/** 一次把作品清單裡所有「已有圖片但尚未轉成 3D」的作品排入佇列依序轉換（關視窗也會在背景繼續完成）→ { queued, ids, preset3d } */
export const convertUnconvertedWorks = ({ preset3d = null, includeErrors = true, favOnly = false } = {}) =>
  call("convert_unconverted_works", { preset3d, include_errors: includeErrors, fav_only: favOnly });
/** 作品「內容」: 每張圖的來源、每次生圖 / 轉 3D 的引擎、本機或雲端、參數與各步驟耗時 */
export const getWorkDetails = (workId) => call("get_work_details", { work_id: workId });
/** 依設定加底座 / 鑰匙圈掛環 */
export const addBase = (workId) => call("add_base", { work_id: workId });
/** 停止工作: target = "all" (全部停止) / "3d" (只停 3D 佇列) / "cloud" (只停雲端生圖佇列) */
export const stopAll = (target = "all") => call("stop_all", { target });

// ---------- 作品管理
/** 收藏 / 取消收藏 → 新的狀態 (true = 已收藏) */
export const toggleFavorite = (workId) => call("toggle_favorite", { work_id: workId });
/** 從清單移除 (deleteFiles: 連檔案一起刪) */
export const removeWork = (workId, deleteFiles = false) => call("remove_work", { work_id: workId, delete_files: deleteFiles });
/** 選擇要看本機 ("local") 還是雲端 ("cloud") 產生的 3D 模型（兩份都保留；匯出、底座也跟著用這份） */
export const setView3d = (workId, lane) => call("set_view3d", { work_id: workId, lane });
/** 全部重轉分色數：已轉好的 3D 分色數跟設定不同的排入佇列重轉（沿用形狀、貼圖，只重做分色）→ { queued, copies, colors } */
export const reconvertColors = (favOnly = false, workId = "") => call("reconvert_colors", { fav_only: favOnly, work_id: workId });
/** 3D 編輯：換印材顏色 palette（每個印材 #RRGGBB）＋手動塗色 edits {add, ops} → 排進本機佇列 */
export const recolor3d = (workId, palette, edits) => call("recolor_3d", { work_id: workId, palette, edits });
/** 3D 編輯：還原成轉換時的原始結果 */
export const revert3d = (workId) => call("revert_3d", { work_id: workId });
/** 用目前的分色數 / 高度重新輸出目前檢視的那份 3D（沿用形狀與貼圖） */
export const reoutput3d = (workId) => call("reoutput_3d", { work_id: workId });
/** 取消還沒開始執行的排隊工作（作品留在清單，狀態回到待命） */
export const cancelQueued = (workId) => call("cancel_queued", { work_id: workId });
/** 排隊中的工作改成下一個就做 */
export const queueToFront = (workId) => call("queue_to_front", { work_id: workId });
/** 關掉作品的錯誤訊息 */
export const dismissError = (workId) => call("dismiss_error", { work_id: workId });
/** 匯出作品包 zip → zip 路徑 (同時在檔案總管選取) */
export const exportWork = (workId) => call("export_work", { work_id: workId });
/** 存成 Blender 專案 (.blend) 並用 Blender 開啟 → .blend 路徑 (十幾秒) */
export const exportBlend = (workId) => call("export_blend", { work_id: workId });
/** 在背景用 Blender 處理作品: task = "blend" | "render" | "video" | "export"（export 要給 fmt: usdz / glb / fbx / obj）
 *  → { label }；做完送 job_done 事件（失敗帶 msg），並自動開啟結果 */
export const blenderTask = (workId, task, fmt = "") => call("blender_task", { work_id: workId, task, fmt });
/** Blender 狀態 → { path, formats: { fmt: 說明 } } */
export const blenderInfo = () => call("blender_info");
/** 用 Blender 開啟上次轉出的 .blend */
export const openBlend = (workId) => call("open_blend", { work_id: workId });
/** 選 blender.exe 的位置 → 現在用的路徑 (取消 = 不變) */
export const chooseBlender = () => call("choose_blender");
/** 改作品名稱（清單上顯示的描述；資料夾、檔名不動） */
export const renameWork = (workId, desc) => call("rename_work", { work_id: workId, desc });
/** 復原剛剛「從清單移除」的作品（10 分鐘內） */
export const undoRemove = (workId) => call("undo_remove", { work_id: workId });
/** 列印前健檢 → { which, level, summary, items: [{ key, level, title, detail, fix }] } */
export const printCheck = (workId) => call("print_check", { work_id: workId });
/** 作品清單每日備份 → [{ name, date, count, bytes }] */
export const listBackups = () => call("list_backups");
/** 用備份還原作品清單 → 作品數 */
export const restoreBackup = (name) => call("restore_backup", { name });
/** 各項目佔用空間 → { works, previews, orphans, logs, reports: { count, bytes } } */
export const storageUsage = () => call("storage_usage");
/** 清理沒人用的快取、舊日誌、回報 zip（丟資源回收筒）→ { files, bytes } */
export const cleanStorage = () => call("clean_storage");
/** 佇列做完後：none / sleep / shutdown */
export const setAfterQueue = (mode) => call("set_after_queue", { mode });
/** 取消倒數中的睡眠／關機 */
export const cancelAfterQueue = () => call("cancel_after_queue");
/** 作品備註與標籤 */
export const setNote = (workId, note, tags) => call("set_note", { work_id: workId, note, tags });
/** 多選批次：fav / unfav / remove / check / export → { ok, fail, why, results } */
export const batchWorks = (ids, action) => call("batch_works", { ids, action });
/** 作品集網站（背景，做完用瀏覽器打開）；ids 空 = 收藏的作品 → { count } */
export const makePortfolio = (ids = null, title = "") => call("make_portfolio", { ids, title });
/** 3D 截圖（PNG dataURL）存進作品資料夾 → 路徑 */
export const saveScreenshot = (workId, dataUrl) => call("save_screenshot", { work_id: workId, data_b64: dataUrl });
/** 在檔案總管開啟檔案所在的資料夾 */
export const openFolder = (path) => call("open_folder", { path });
/** 用瀏覽器開網址 (只允許 http / https) */
export const openUrl = (url) => call("open_url", { url });

// ---------- 環境與設定
/** 儲存位置 → { path, set, default, exists, recent, subs: [{ sub, name }], items, bytes (現有作品數量、大小) } */
export const getStorage = () => call("get_storage");
/** 換儲存位置 (背景執行): mode "switch" 開那邊的作品庫 / "move" 整個搬過去 / "copy" 複製過去 */
export const setStorage = (path, mode = "switch") => call("set_storage", { path, mode });
/** 換儲存位置的進度 → { running, pct, msg, error, done } */
export const storageJob = () => call("storage_job");
/** 跳出選資料夾視窗 → 路徑 (取消 = "") */
export const pickFolder = (initial = "") => call("pick_folder", { initial });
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
export const serverPing = () => call("server_ping");
export const quitApp = () => call("quit_app");
/** 重新啟動程式（保留目前的 Antigravity 連線環境） */
export const restartApp = () => call("restart_app");

// ---------- Python 主動通知
/** 一個工作做完 (成功、失敗或停止): cb({ id, phase, status, name }) */
export const onJobDone = (cb) => listen("job_done", cb);

/** 描述裡認得出的動物 (會畫出牠的臉型) => 中文名或 "" */
export const faceHint = (desc, subject = "") => call("face_hint", { desc, subject });

/** 存 Hugging Face token (TRELLIS 雲端用自己的額度); "" = 刪掉 => 現在有沒有設定 */
export const saveHfToken = (token) => call("save_hf_token", { token });

/** 轉 3D 前快速預檢 TRELLIS 雲端狀態與 HF Token 有效性（不消耗 ZeroGPU 額度） */
export const checkTrellisStatus = () => call("check_trellis_status");

/** 存 Google Gemini API Key (Nano Banana 雲端超精緻 3D 生圖); "" = 刪掉 => 現在有沒有設定 */
export const saveGeminiKey = (apiKey) => call("save_gemini_key", { api_key: apiKey });
/** 存 Meta Model API 金鑰 (Muse Image 2 雲端生圖); "" = 刪掉 => 現在有沒有設定 */
export const saveMetaKey = (apiKey) => call("save_meta_key", { api_key: apiKey });

/** 雲端超精緻 3D 生圖 (+ 一鍵轉 3D 模型) → 作品 id */
export const cloudGenerate = (desc, {
  style = "scale", engine = "nano-banana", count = 1, for3d = true, then3d = true,
  preset3d = null, refName = "", refData = "", refPath = "", workId = "",
} = {}) => call("cloud_generate", {
  desc, style, engine, count, for3d, then3d, preset3d,
  ref_name: refName, ref_data: refData, ref_path: refPath, work_id: workId,
});

/** 一次批次產生多款雲端超精緻 3D 圖（支援多行描述或隨機多款，與本機轉 3D 佇列並行不互卡）→ { queued, ids } */
export const cloudGenerateBatch = ({
  promptsList = [], randomCount = 4, style = "scale", engine = "antigravity",
  for3d = true, then3d = false, preset3d = null,
} = {}) => call("cloud_generate_batch", {
  prompts_list: promptsList, random_count: randomCount, style, engine, for3d, then3d, preset3d,
});

/** 平面圖片 → 3D 模型 (restyle=false 直接平面轉 3D; restyle=true 先雲端立體化重繪再轉 3D) → 作品 id */
export const convert2dImage = (name, data, {
  restyle = false, style = "nendo", engine = "antigravity", desc = "", preset3d = null, then3d = true,
} = {}) => call("convert_2d_image", { name, data, restyle, style, engine, desc, preset3d, then3d });

/** 產生可直接貼給 Antigravity 的完整超精緻生圖指令與存檔路徑 */
export const buildAntigravityPrompt = (desc, { style = "scale", for3d = true } = {}) =>
  call("build_antigravity_prompt", { desc, style, for3d });

/** 從 antigravity_inbox 匯入最新圖片並一鍵轉成 3D 模型 → 作品 id */
export const importInboxImage = (preset3d = null, then3d = true) =>
  call("import_inbox_image", { preset3d, then3d });

/** 「下載」資料夾裡最近最新的 3D 模型檔 => { path: 路徑或 null, name, age_min, dir } */
export const newestDownloadModel = (hours = 6) => call("newest_download_model", { hours });

// ---------- 混色: 開不屬於作品的 3MF
/** 最近用混色開過的檔案 => [{path, name, dir, size, time}] */
export const mixerRecent = () => call("mixer_recent");
/** 選一個 3MF / blend (path 空白 = 跳出選檔視窗) => {path, name, dir, …}; 取消 = null */
export const openMixerFile = (path = "") => call("open_mixer_file", { path });
/** 清除最近開啟清單 (不刪檔案) */
export const clearMixerRecent = () => call("clear_mixer_recent");

// ---------- 👋 Hello 分頁: 上傳網頁到 claude.ai
/** 檢查必要條件 => {ready, items: [{ok, name, text, fix}], changed, url, version, read, time, job, prompt} */
export const helloCheck = () => call("hello_check");
/** 上傳進度 => {running, msg, ok} */
export const helloJob = () => call("hello_job");
/** 開 Claude Code 視窗上傳 (條件不符會失敗) */
export const helloStartUpload = () => call("hello_start_upload");
/** 查線上網頁現在誰看得到 (約 10~20 秒) => "owner" / "users" / "org" / "public" */
export const helloVisibility = () => call("hello_visibility");
/** 忘記記住的網頁連結 (不刪線上的網頁) */
export const helloForget = () => call("hello_forget");

// ---------- 分頁
/** 另外的分頁的網址 => { url: 網址或 null, why: 還不能用的原因 }
 *  name: "direct" = 直接捏塑 (direct/), "image" = 圖片 → 3D (imgto3d/) */
export const getSideTab = (tab) => call("get_side_tab", { tab });
