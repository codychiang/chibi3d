// Chibi3D Studio — 置中的確認對話框（取代瀏覽器原生 confirm()：原生的會出現在視窗最上方，滑鼠要移很遠才能點）
// askChoice(訊息, [{ label, value, kind }]) → Promise<value>；按 Esc / 點背景 = null（取消）
// askConfirm(訊息, { ok, danger }) → Promise<boolean>

let styled = false;
function ensureStyle() {
  if (styled) return;
  styled = true;
  const st = document.createElement("style");
  st.textContent = `
  .cdlg-mask { position: fixed; inset: 0; z-index: 300; background: rgba(0,0,0,.55); display: grid; place-items: center; }
  .cdlg-box { width: min(440px, 92vw); background: var(--panel, #111827); color: var(--text, #e5e7eb);
    border: 1px solid var(--line-2, #334155); border-radius: 14px; padding: 18px 18px 14px; box-shadow: 0 18px 50px rgba(0,0,0,.6); }
  .cdlg-title { font-weight: 700; font-size: 15px; margin-bottom: 8px; }
  .cdlg-msg { white-space: pre-wrap; font-size: 13.5px; line-height: 1.6; color: var(--text, #e5e7eb); }
  .cdlg-btns { display: flex; justify-content: flex-end; gap: 8px; margin-top: 16px; flex-wrap: wrap; }
  .cdlg-btns button { border-radius: 9px; padding: 7px 14px; font-size: 13px; cursor: pointer;
    border: 1px solid var(--line-2, #334155); background: var(--panel-2, #1f2937); color: var(--text, #e5e7eb); }
  .cdlg-btns button:hover { filter: brightness(1.2); }
  .cdlg-btns button.primary { border-color: var(--pink, #f472b6); background: var(--pink-bg, rgba(244,114,182,.18)); color: #fce7f3; font-weight: 600; }
  .cdlg-btns button.danger { border-color: #f87171; background: rgba(248,113,113,.18); color: #fecaca; font-weight: 600; }`;
  document.head.appendChild(st);
}

export function askChoice(message, buttons, { title = "" } = {}) {
  ensureStyle();
  return new Promise((resolve) => {
    const mask = document.createElement("div");
    mask.className = "cdlg-mask";
    const box = document.createElement("div");
    box.className = "cdlg-box";
    if (title) {
      const t = document.createElement("div");
      t.className = "cdlg-title";
      t.textContent = title;
      box.appendChild(t);
    }
    const msg = document.createElement("div");
    msg.className = "cdlg-msg";
    msg.textContent = message;
    box.appendChild(msg);
    const row = document.createElement("div");
    row.className = "cdlg-btns";
    let focusBtn = null;
    const done = (v) => {
      document.removeEventListener("keydown", onKey, true);
      mask.remove();
      resolve(v);
    };
    for (const b of buttons) {
      const el = document.createElement("button");
      el.type = "button";
      el.textContent = b.label;
      if (b.kind) el.className = b.kind;
      el.onclick = (e) => { e.stopPropagation(); done(b.value); };
      row.appendChild(el);
      if (b.focus || (!focusBtn && b.kind)) focusBtn = el;
    }
    box.appendChild(row);
    mask.appendChild(box);
    mask.addEventListener("mousedown", (e) => { if (e.target === mask) done(null); });
    const onKey = (e) => {
      if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); done(null); }
    };
    document.addEventListener("keydown", onKey, true);
    const fe = document.fullscreenElement;  // 全螢幕時要放進全螢幕的元素裡才看得到 (Shadow DOM 宿主除外: 放進去不會顯示)
    (fe && !fe.shadowRoot ? fe : document.body).appendChild(mask);
    (focusBtn || row.lastChild)?.focus();
  });
}

export async function askConfirm(message, { ok = "確定", cancel = "取消", danger = false, title = "" } = {}) {
  const v = await askChoice(message, [
    { label: cancel, value: false },
    { label: ok, value: true, kind: danger ? "danger" : "primary" },
  ], { title });
  return v === true;
}
