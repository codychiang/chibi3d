// Chibi3D Studio — 置中的確認對話框（取代瀏覽器原生 confirm()：原生的會出現在視窗最上方，滑鼠要移很遠才能點）
// askChoice(訊息, [{ label, value, kind }]) → Promise<value>；按 Esc / 點背景 = null（取消）
// askConfirm(訊息, { ok, danger }) → Promise<boolean>
// askText(訊息, { value, placeholder, ok, title }) → Promise<string | null>（輸入一行文字；Enter 確定）
// askChoice 的選項：html（訊息改用 HTML）、wide（寬版）、onMount(box, done)（放進自己的元件、自己決定何時關）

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
  .cdlg-btns.col { flex-direction: column; align-items: stretch; }
  .cdlg-btns.col button { text-align: left; }
  .cdlg-btns button.primary { border-color: var(--pink, #f472b6); background: var(--pink-bg, rgba(244,114,182,.18)); color: #fce7f3; font-weight: 600; }
  .cdlg-box.wide { width: min(640px, 94vw); max-height: 88vh; overflow-y: auto; }
  .cdlg-input { width: 100%; box-sizing: border-box; margin-top: 10px; padding: 8px 10px; border-radius: 9px; font: inherit; font-size: 14px;
    border: 1px solid var(--line-2, #334155); background: var(--bg, #0b0f1a); color: var(--text, #e5e7eb); outline: none; }
  .cdlg-input:focus { border-color: var(--pink, #f472b6); }
  .cdlg-btns button.danger { border-color: #f87171; background: rgba(248,113,113,.18); color: #fecaca; font-weight: 600; }`;
  document.head.appendChild(st);
}

export function askChoice(message, buttons, { title = "", column = false, html = false, wide = false, onMount = null } = {}) {
  ensureStyle();
  return new Promise((resolve) => {
    const mask = document.createElement("div");
    mask.className = "cdlg-mask";
    const box = document.createElement("div");
    box.className = "cdlg-box" + (wide ? " wide" : "");
    if (title) {
      const t = document.createElement("div");
      t.className = "cdlg-title";
      t.textContent = title;
      box.appendChild(t);
    }
    const msg = document.createElement("div");
    msg.className = "cdlg-msg";
    if (html) msg.innerHTML = message; else msg.textContent = message;
    box.appendChild(msg);
    const row = document.createElement("div");
    row.className = "cdlg-btns" + (column ? " col" : "");  // column: 選項多、字長時一個一行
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
    if (onMount) onMount(box, done);
  });
}

export function askText(message, { value = "", placeholder = "", ok = "確定", cancel = "取消", title = "", maxLength = 200 } = {}) {
  let inp = null;
  return askChoice(message, [
    { label: cancel, value: null },
    { label: ok, value: "__ok__", kind: "primary" },
  ], {
    title,
    onMount: (box, done) => {
      inp = document.createElement("input");
      inp.className = "cdlg-input";
      inp.value = value;
      inp.placeholder = placeholder;
      inp.maxLength = maxLength;
      box.querySelector(".cdlg-msg").after(inp);
      inp.addEventListener("keydown", (e) => {
        if (e.key === "Enter" && !e.isComposing) { e.preventDefault(); done("__ok__"); }  // 注音選字中的 Enter 不算
      });
      inp.focus();
      inp.select();
    },
  }).then((v) => (v === "__ok__" ? inp.value.trim() : null));
}

export async function askConfirm(message, { ok = "確定", cancel = "取消", danger = false, title = "" } = {}) {
  const v = await askChoice(message, [
    { label: cancel, value: false },
    { label: ok, value: true, kind: danger ? "danger" : "primary" },
  ], { title });
  return v === true;
}
