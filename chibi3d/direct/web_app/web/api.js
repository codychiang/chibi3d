// 和本機服務 (web_app/main.py) 溝通的所有函式。
// 介面其他地方只呼叫這裡的具名函式, 不直接碰 fetch / URL / HTTP 細節。

// ---------------------------------------------------------------- 內部: HTTP
async function getJson(path) {
  const r = await fetch(path, { cache: "no-store" });
  if (!r.ok) throw new Error(`${path}: HTTP ${r.status}`);
  return r.json();
}

async function postJson(path, body = {}) {
  const r = await fetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!r.ok) throw new Error(`${path}: HTTP ${r.status}`);
  return r.json();
}

// ---------------------------------------------------------------- 狀態
/** 全部狀態 (環境、作品、設定、語言模型、日誌)。since: 已經拿過幾行日誌 */
export const fetchState = (since = 0) => getJson(`/api/state?since=${since}`);

/** 不會變的資料: 規格選項、顏色、可拆件選項 */
export const fetchStaticInfo = () => getJson("/api/static");

/** 作品資料夾裡檔案的網址 (預覽圖、GLB)。bust: 加在網址後面, 檔案更新時強迫重新下載 */
export const fileUrl = (path, bust) =>
  "/file?path=" + encodeURIComponent(path) + (bust !== undefined ? `&t=${encodeURIComponent(bust)}` : "");

// ---------------------------------------------------------------- 角色規格
/** 自然語言描述 -> 規格 (本地語言模型 + 關鍵字字典) => {spec, desc, found, llm, llm_note} */
export const understandDescription = (text, seed) => postJson("/api/understand", { text, seed });

/** 只用關鍵字字典解析描述 => {spec, desc, found} */
export const parseDescription = (text, seed) => postJson("/api/parse", { text, seed });

/** 隨機角色 => {spec, desc} */
export const randomCharacter = () => postJson("/api/random");

/** 檢查、補齊規格 => {spec, desc} */
export const normalizeSpec = (spec) => postJson("/api/normalize", { spec });

// ---------------------------------------------------------------- 捏塑 / 作品
/** 開始捏塑: 沒有 workId 就建立新作品, 有就重捏那件作品 => {ok, id, error?} */
export const startSculpt = (spec, workId) => postJson("/api/sculpt", { spec, id: workId });

/** 停止目前的工作 */
export const stopJob = () => postJson("/api/stop");

/** 從作品清單移除; files = 連資料夾一起刪 => {ok, error} */
export const removeWork = (workId, files = false) => postJson("/api/remove", { id: workId, files });

/** 復原剛剛移除的作品 (10 分鐘內) => {ok, error} */
export const undoRemove = (workId) => postJson("/api/undo_remove", { id: workId });

/** 一次排很多個: mode "random" (隨機 n 個) / "variants" (這個規格做 n 個變化版) => {ok, ids} */
export const batchSculpt = (mode, n, spec) => postJson("/api/batch", { mode, n, spec });

/** 取消所有排隊中的工作 => {n} */
export const cancelQueue = () => postJson("/api/cancel_queue");

/** 改作品名稱 */
export const renameWork = (workId, title) => postJson("/api/rename", { id: workId, title });

/** 收藏 / 取消收藏 => {fav} */
export const toggleFav = (workId) => postJson("/api/fav", { id: workId });

/** 作品包 ZIP (做好在檔案總管選取) => {ok, path} */
export const exportZip = (workId) => postJson("/api/export", { id: workId });

/** 列印前健檢 => {ok, result: {level, summary, items}} */
export const printCheck = (workId) => postJson("/api/check", { id: workId });

/** Blender (背景): task = blend / render / video / share / export (fmt: usdz / glb / fbx / obj) */
export const blenderTask = (workId, task, fmt = "") => postJson("/api/blender", { id: workId, task, fmt });

/** 存成「我的範本」/ 刪掉 */
export const savePreset = (name, spec) => postJson("/api/preset_save", { name, spec });
export const deletePreset = (name) => postJson("/api/preset_delete", { name });

/** 自由捏塑存檔: 頂點位置 (base64 float32 xyz)、每個頂點的印材 (base64 uint8)、有沒有塗過 (base64 uint8) => {ok, error} */
export const sculptSave = (workId, verts, vlabels, painted) => postJson("/api/sculpt_save", { id: workId, verts, vlabels, painted });

/** 還原成第一次自由捏塑之前 => {ok, error} */
export const sculptRevert = (workId) => postJson("/api/sculpt_revert", { id: workId });

/** 3D 截圖 (PNG dataURL) 存進作品資料夾 => {ok, path} */
export const saveScreenshot = (workId, data) => postJson("/api/screenshot", { id: workId, data });

/** 在檔案總管開啟 (檔案就開它所在的資料夾) */
export const openInExplorer = (path) => postJson("/api/open", { path });

// ---------------------------------------------------------------- 設定 / 環境
/** 更新設定 (只送有變的欄位): {height, colors, quality, split, use_llm, out} */
export const saveSettings = (part) => postJson("/api/settings", part);

/** 跳出選資料夾對話框選輸出位置 => {out} */
export const chooseOutputDir = () => postJson("/api/choose_out");

/** 跳出選資料夾對話框選 venv => {venv} */
export const chooseVenv = () => postJson("/api/choose_venv");

/** 建立 / 修復 Python 環境 (安裝缺少的套件) */
export const installEnvironment = () => postJson("/api/install");

/** 結束程式 */
export const quitApp = () => postJson("/api/quit");
