// Chibi3D Studio — 「儲存位置」視窗：只選一個資料夾，三個工具的子資料夾由程式自動建立
// 還沒設定過時啟動會自動跳出來（maybeAskStorage）；之後按分頁列的「📁 儲存位置」隨時切換（openStorage）
// 按「確定」才會套用；只影響之後做的作品，已經做好的檔案不搬動
import { getStorage, setStorage, pickFolder, openFolder } from "./api.js";

const CSS = `
.stg { width: min(600px, 94vw); box-sizing: border-box; padding: 20px 22px 16px; border-radius: 14px; border: 1px solid #2d3a58; background: var(--panel); color: var(--text);
  box-shadow: 0 18px 50px rgba(0,0,0,.6); }
.stg::backdrop { background: rgba(0,0,0,.6); }
.stg h3 { margin: 0 0 6px; font-size: 16px; }
.stg p { margin: 0 0 14px; color: var(--muted); font-size: 13px; line-height: 1.6; }
.stg .ctl { display: flex; gap: 8px; }
.stg select { flex: 1; min-width: 0; background: var(--bg); color: var(--text); border: 1px solid #2d3a58; border-radius: 9px; padding: 8px; font: inherit; font-size: 13px; }
.stg .subs { margin: 12px 0 0; color: var(--muted); font-size: 13px; line-height: 1.8; }
.stg button { border: 1px solid #2d3a58; background: #172036; color: var(--text); border-radius: 9px; padding: 8px 13px; font: inherit; font-size: 13px;
  cursor: pointer; white-space: nowrap; }
.stg button:hover { filter: brightness(1.2); } .stg button:disabled { opacity: .45; cursor: default; filter: none; }
.stg .ok { background: var(--pink); border-color: var(--pink); color: #3b0a24; font-weight: 600; }
.stg .err { color: #f87171; font-size: 13px; white-space: pre-wrap; min-height: 18px; margin: 8px 0; }
.stg .foot { display: flex; gap: 8px; justify-content: flex-end; }`;

const el = (tag, props = {}, ...kids) => { const e = Object.assign(document.createElement(tag), props); e.append(...kids); return e; };
let opened = false;

export async function openStorage(info) {
  if (opened) return;
  opened = true;
  try { info = info || await getStorage(); } catch (e) { opened = false; throw e; }
  if (!document.getElementById("stgCss")) document.head.append(el("style", { id: "stgCss", textContent: CSS }));
  let path = info.path;
  const err = el("div", { className: "err" }), dlg = el("dialog", { className: "stg" });
  const sel = el("select", { title: "選用過的資料夾，直接切換", onchange: () => { path = sel.value; draw(); } });
  const open = el("button", { textContent: "開啟", title: "在檔案總管開啟", onclick: () => openFolder(path).catch(() => {}) });
  const draw = () => {
    sel.replaceChildren(...[...new Set([path, ...info.recent, info.default])].map((p) => el("option", { value: p, textContent: p })));
    sel.value = path;
    open.disabled = !(info.exists && path === info.path);
  };
  const browse = el("button", { textContent: "選擇資料夾…", onclick: async () => {
    const btns = [...dlg.querySelectorAll("button, select")];  // 選資料夾視窗開著時鎖住, 免得重複開好幾個
    btns.forEach((b) => (b.disabled = true));
    err.textContent = "";
    try { path = (await pickFolder(path)) || path; } catch (e) { err.textContent = e.message; }
    btns.forEach((b) => (b.disabled = false));
    draw();
  } });
  const ok = el("button", { className: "ok", textContent: "確定", onclick: async () => {
    ok.disabled = true; err.textContent = "";
    try { await setStorage(path); dlg.close(); } catch (e) { err.textContent = e.message; ok.disabled = false; }
  } });
  draw();
  dlg.append(
    el("h3", { textContent: info.set ? "📁 儲存位置" : "📁 選擇 3MF 的儲存位置" }),
    el("p", { textContent: "選一個資料夾，做好的 3MF、STL 和圖片都會存在裡面。只影響之後做的作品，已經做好的檔案不會搬動。"
      + (info.set ? "" : "之後可以按上方的「📁 儲存位置」切換。") }),
    el("div", { className: "ctl" }, sel, browse, open),
    el("div", { className: "subs" }, "裡面會自動分成子資料夾：", ...info.subs.map((s) => el("div", { textContent: `　📂 ${s.sub}　←　${s.name}` }))),
    err,
    el("div", { className: "foot" }, el("button", { textContent: info.set ? "取消" : "稍後再說", onclick: () => dlg.close() }), ok));
  dlg.addEventListener("close", () => { dlg.remove(); opened = false; });
  document.body.append(dlg);
  dlg.showModal();
  ok.focus();
}

/** 啟動時：還沒設定過就跳出來 */
export async function maybeAskStorage() {
  const info = await getStorage();
  if (!info.set) await openStorage(info);
}

// 各分頁裡的「瀏覽」按鈕也開這個視窗 (它們在 iframe 裡, 用 postMessage 通知)
window.addEventListener("message", (e) => {
  if (e.data && e.data.type === "chibi3d:storage") openStorage().catch((x) => alert(x.message));
});
