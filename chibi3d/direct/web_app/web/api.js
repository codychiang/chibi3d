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

/** 從作品清單移除 (檔案保留) */
export const removeWork = (workId) => postJson("/api/remove", { id: workId });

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
