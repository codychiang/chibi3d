// Chibi3D Studio — 「儲存位置」視窗：三個工具各自把 3MF / STL 存在哪個資料夾
// 啟動時有還沒設定過的就自動跳出來（maybeAskStorage）；之後按分頁列的「📁 儲存位置」隨時切換（openStorage）
// 按「確定」才會套用；只影響之後做的作品，已經做好的檔案不搬動
import { getStorageFolders, setStorageFolders, pickFolder, openFolder } from "./api.js";

const CSS = `
.stg { width: min(680px, 94vw); box-sizing: border-box; padding: 20px 22px 16px; border-radius: 14px; border: 1px solid #2d3a58; background: var(--panel); color: var(--text);
  box-shadow: 0 18px 50px rgba(0,0,0,.6); }
.stg::backdrop { background: rgba(0,0,0,.6); }
.stg h3 { margin: 0 0 6px; font-size: 16px; }
.stg p { margin: 0 0 12px; color: var(--muted); font-size: 13px; line-height: 1.6; }
.stg .row { border-top: 1px solid var(--line); padding: 11px 0; }
.stg .k { font-weight: 600; margin-bottom: 6px; } .stg .k small { color: var(--muted); font-weight: 400; margin-left: 8px; }
.stg .new { color: #f5a524; font-size: 12px; font-weight: 400; margin-left: 8px; }
.stg .ctl { display: flex; gap: 8px; }
.stg select { flex: 1; min-width: 0; background: var(--bg); color: var(--text); border: 1px solid #2d3a58; border-radius: 9px; padding: 8px; font: inherit; font-size: 13px; }
.stg button { border: 1px solid #2d3a58; background: #172036; color: var(--text); border-radius: 9px; padding: 8px 13px; font: inherit; font-size: 13px;
  cursor: pointer; white-space: nowrap; }
.stg button:hover { filter: brightness(1.2); } .stg button:disabled { opacity: .45; cursor: default; filter: none; }
.stg .ok { background: var(--pink); border-color: var(--pink); color: #3b0a24; font-weight: 600; }
.stg .err { color: #f87171; font-size: 13px; white-space: pre-wrap; min-height: 18px; margin: 4px 0; }
.stg .foot { display: flex; gap: 8px; } .stg .foot .sp { flex: 1; }`;

const el = (tag, props = {}, ...kids) => { const e = Object.assign(document.createElement(tag), props); e.append(...kids); return e; };
let opened = false;

export async function openStorage(info) {
  if (opened) return;
  opened = true;
  try { info = info || await getStorageFolders(); } catch (e) { opened = false; throw e; }
  if (!document.getElementById("stgCss")) document.head.append(el("style", { id: "stgCss", textContent: CSS }));
  const first = info.items.some((x) => !x.set);
  const val = Object.fromEntries(info.items.map((x) => [x.key, x.path]));
  const draws = [], err = el("div", { className: "err" });
  const dlg = el("dialog", { className: "stg" });

  // 選資料夾視窗開著時整個對話框先鎖住, 免得重複開好幾個
  const pick = async (initial) => {
    const btns = [...dlg.querySelectorAll("button, select")].map((b) => [b, b.disabled]);
    btns.forEach(([b]) => (b.disabled = true));
    err.textContent = "";
    try { return await pickFolder(initial); } catch (e) { err.textContent = e.message; return ""; } finally { btns.forEach(([b, d]) => (b.disabled = d)); }
  };

  const rows = info.items.map((x) => {
    const sel = el("select", { title: "選用過的資料夾，直接切換" });
    const open = el("button", { textContent: "開啟", title: "在檔案總管開啟", onclick: () => openFolder(val[x.key]).catch(() => {}) });
    const draw = () => {
      const list = [...new Set([val[x.key], ...x.recent, x.default])];
      sel.replaceChildren(...list.map((p) => el("option", { value: p, textContent: p || "跟原圖放在同一個資料夾" })));
      sel.value = val[x.key];
      open.disabled = !(x.exists && val[x.key] === x.path);
    };
    sel.onchange = () => { val[x.key] = sel.value; draw(); };
    const browse = el("button", { textContent: "選擇資料夾…", onclick: async () => {
      const d = await pick(val[x.key]);
      if (d) { val[x.key] = d; draw(); }
    } });
    draws.push(draw); draw();
    const k = el("div", { className: "k" }, x.name, el("small", { textContent: x.hint }));
    if (!x.set) k.append(el("span", { className: "new", textContent: "還沒設定" }));
    return el("div", { className: "row" }, k, el("div", { className: "ctl" }, sel, browse, open));
  });

  const all = el("button", { textContent: "全部放在同一個地方…", title: "選一個資料夾，裡面會替三個工具各建一個子資料夾", onclick: async () => {
    const d = await pick(val.ai);
    if (!d) return;
    for (const x of info.items) val[x.key] = d.replace(/[\\/]+$/, "") + "\\" + x.sub;
    draws.forEach((f) => f());
  } });
  const ok = el("button", { className: "ok", textContent: "確定", onclick: async () => {
    ok.disabled = true; err.textContent = "";
    try { await setStorageFolders(val); dlg.close(); } catch (e) { err.textContent = e.message; ok.disabled = false; }
  } });
  dlg.append(
    el("h3", { textContent: first ? "📁 選擇 3MF 的儲存位置" : "📁 儲存位置" }),
    el("p", { textContent: "做好的 3MF、STL 和圖片會存在這裡。只影響之後做的作品，已經做好的檔案不會搬動。"
      + (first ? "之後可以按上方的「📁 儲存位置」切換。" : "") }),
    ...rows, err,
    el("div", { className: "foot" }, all, el("span", { className: "sp" }),
      el("button", { textContent: first ? "稍後再說" : "取消", onclick: () => dlg.close() }), ok));
  dlg.addEventListener("close", () => { dlg.remove(); opened = false; });
  document.body.append(dlg);
  dlg.showModal();
  ok.focus();
}

/** 啟動時：有任何一個還沒設定過就跳出來 */
export async function maybeAskStorage() {
  const info = await getStorageFolders();
  if (info.items.some((x) => !x.set)) await openStorage(info);
}
