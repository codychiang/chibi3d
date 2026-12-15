// Chibi3D Studio — 「儲存位置」視窗：只選一個資料夾（= 一個作品庫），三個工具的作品、清單、預覽圖都在裡面
// 還沒設定過時啟動會自動跳出來（maybeAskStorage）；之後按分頁列的「📁 儲存位置」隨時切換（openStorage）
// 按「確定」才會套用；換資料夾時可以選現在的作品庫要留在原處、搬過去或複製過去
import { getStorage, setStorage, storageJob, pickFolder, openFolder } from "./api.js";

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
.stg .how { margin-top: 14px; padding: 10px 12px; border: 1px solid #2d3a58; border-radius: 10px; font-size: 13px; line-height: 1.5; }
.stg .how label { display: flex; gap: 8px; align-items: flex-start; padding: 4px 0; cursor: pointer; } .stg .how small { color: var(--muted); font-size: 12px; }
.stg .how input { accent-color: var(--pink); margin-top: 3px; }
.stg progress { width: 100%; accent-color: var(--pink); margin-top: 14px; }
.stg [hidden] { display: none; }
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
  // 換到別的資料夾時: 現有作品怎麼辦
  const size = info.bytes >= 1e9 ? `${(info.bytes / 1e9).toFixed(1)} GB` : `${Math.max(1, Math.round(info.bytes / 1e6))} MB`;
  const opt = (value, title, note, checked) => el("label", {}, el("input", { type: "radio", name: "stgMode", value, checked }),
    el("span", {}, title, el("br"), el("small", { textContent: note })));
  const how = el("div", { className: "how", hidden: true }, el("b", { textContent: `現在的 ${info.items} 個項目（${size}）` }),
    opt("switch", "留在原處，只切換", "改開新資料夾裡的作品（沒有就從空的開始）；切換回來就會看到現在這些", true),
    opt("move", "全部搬過去", "舊資料夾會清空", false),
    opt("copy", "複製一份過去", `舊資料夾保留當備份，之後開的是新的那一份；要多用 ${size} 空間`, false));
  const bar = el("progress", { max: 100, value: 0, hidden: true });
  let moving = false;
  const draw = () => {
    sel.replaceChildren(...[...new Set([path, ...info.recent, info.default])].map((p) => el("option", { value: p, textContent: p })));
    sel.value = path;
    open.disabled = !(info.exists && path === info.path);
    how.hidden = !(info.set && info.items && path.toLowerCase() !== info.path.toLowerCase());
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
    const mode = how.hidden ? "switch" : how.querySelector("input:checked").value;
    try {
      if (info.set && path === info.path) dlg.close(); else await runMove(mode);
    } catch (e) { err.textContent = e.message; ok.disabled = false; }
  } });
  // 搬移 / 複製: 鎖住視窗顯示進度, 做完重新載入 (三個分頁的清單都換成新路徑)
  const runMove = async (mode) => {
    await setStorage(path, mode);
    moving = true;
    const ctl = [...dlg.querySelectorAll("button, select, input")];
    ctl.forEach((x) => (x.disabled = true));
    bar.hidden = false; msg.hidden = false;
    let j, fails = 0;
    do {
      await new Promise((r) => setTimeout(r, 500));
      try { j = await storageJob(); fails = 0; } catch (e) { if (++fails > 20) { moving = false; throw e; } continue; }
      bar.value = j.pct; msg.textContent = j.msg;
    } while (!j || j.running);
    moving = false;
    ctl.forEach((x) => (x.disabled = false));
    bar.hidden = msg.hidden = true;
    if (j.error) { draw(); throw new Error(j.error); }
    if (mode === "switch" && !j.done.includes("⚠")) return location.reload();  // 很快, 不用再按一次確定
    dlg.querySelectorAll(".ctl, .subs, p").forEach((x) => (x.hidden = true));
    how.hidden = cancel.hidden = true;
    done.textContent = "✓ " + j.done; done.hidden = false;
    ok.onclick = () => dlg.close();
    dlg.addEventListener("close", () => location.reload());
    ok.focus();
  };
  const msg = el("div", { className: "subs", hidden: true }), done = el("div", { hidden: true, style: "white-space:pre-wrap;line-height:1.7;margin-top:8px" });
  const cancel = el("button", { textContent: info.set ? "取消" : "稍後再說", onclick: () => dlg.close() });
  dlg.addEventListener("cancel", (e) => { if (moving) e.preventDefault(); });  // Esc
  draw();
  dlg.append(
    el("h3", { textContent: info.set ? "📁 儲存位置" : "📁 選擇 3MF 的儲存位置" }),
    info.missing ? el("p", { style: "color:#f5a524;white-space:pre-wrap", textContent: `找不到原本的儲存位置：${info.path}\n如果在外接硬碟，接上後重新開啟程式就好；或是在這裡選別的資料夾。` }) : "",
    el("p", { textContent: "選一個資料夾，所有作品、3MF、STL 和圖片都會存在裡面。"
      + (info.set ? "" : "之後可以按上方的「📁 儲存位置」切換。") }),
    el("div", { className: "ctl" }, sel, browse, open),
    el("div", { className: "subs" }, "裡面會自動分成子資料夾：", ...info.subs.map((s) => el("div", { textContent: `　📂 ${s.sub}　←　${s.name}` }))),
    how, bar, msg, done, err,
    el("div", { className: "foot" }, cancel, ok));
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
