// Chibi3D Studio — 圖片手勢縮放 / 平移（平面圖卡片、放大看原圖都用）
//   觸控板兩指捏合（瀏覽器送 ctrl+滾輪）/ Ctrl+滾輪：以游標為中心縮放
//   觸控螢幕兩指捏合：縮放 + 平移
//   放大後：拖曳平移；雙擊：放大 2.5 倍 ↔ 還原
//   wheelAlways: true = 不按 Ctrl 的滾輪也縮放（放大看原圖；清單裡一般滾輪要留給捲動）
// attachZoom(img, opts) → { reset(), scale() }；拖曳或捏合過，接下來的 click 會被擋掉（不會誤選圖、誤關視窗）

const MIN = 1, MAX = 8;

export function attachZoom(img, { wheelAlways = false, onChange = null } = {}) {
  let s = 1, x = 0, y = 0;
  let suppressClick = false;
  const pts = new Map();   // pointerId -> {x, y}
  let pinch = null;        // {d0, s0, mx, my, x0, y0}
  let drag = null;         // {px, py, x0, y0}

  img.style.transformOrigin = "0 0";
  img.style.willChange = "transform";
  img.draggable = false;

  const box = () => img.getBoundingClientRect();
  function clamp() {
    if (s <= MIN + 0.001) { s = MIN; x = 0; y = 0; return; }
    // 不讓圖片整個拖出可見範圍: 至少留住原本大小的範圍
    const w = img.offsetWidth, h = img.offsetHeight;
    x = Math.min(0, Math.max(w - w * s, x));
    y = Math.min(0, Math.max(h - h * s, y));
  }
  function apply() {
    clamp();
    img.style.transform = s === 1 ? "" : `translate(${x}px, ${y}px) scale(${s})`;
    img.style.cursor = s > 1 ? (drag ? "grabbing" : "grab") : "";
    img.style.touchAction = s > 1 ? "none" : "pan-x pan-y";  // 沒放大時一指照常捲動清單，兩指交給這裡
    if (onChange) onChange(s);
  }
  // 以畫面上 (cx, cy) 為中心把倍率改成 ns
  function zoomAt(ns, cx, cy) {
    ns = Math.max(MIN, Math.min(MAX, ns));
    const r = box();
    const lx = (cx - r.left) / s, ly = (cy - r.top) / s;  // 游標在原圖座標 (未縮放) 的位置
    // 讓那一點縮放後還在游標下: 新 translate = 舊 translate + 舊縮放位移 - 新縮放位移
    x += lx * s - lx * ns;
    y += ly * s - ly * ns;
    s = ns;
    apply();
  }

  img.addEventListener("wheel", (e) => {
    if (!(e.ctrlKey || wheelAlways)) return;  // 一般滾輪 = 捲動清單
    e.preventDefault();
    e.stopPropagation();
    zoomAt(s * Math.exp(-e.deltaY * (e.ctrlKey ? 0.01 : 0.0018)), e.clientX, e.clientY);
  }, { passive: false });

  // 觸控兩指: 不讓瀏覽器拿去捲動 (不然會送 pointercancel，捏到一半就斷掉)
  for (const t of ["touchstart", "touchmove"]) {
    img.addEventListener(t, (e) => { if (e.touches.length >= 2 && e.cancelable) e.preventDefault(); }, { passive: false });
  }

  img.addEventListener("pointerdown", (e) => {
    if (e.isPrimary) { pts.clear(); pinch = null; drag = null; suppressClick = false; }  // 新的一次操作: 清掉沒收到 pointerup 的殘留
    pts.set(e.pointerId, { x: e.clientX, y: e.clientY });
    if (pts.size === 2) {
      const [a, b] = [...pts.values()];
      pinch = { d0: Math.hypot(a.x - b.x, a.y - b.y) || 1, s0: s, mx: (a.x + b.x) / 2, my: (a.y + b.y) / 2 };
      drag = null;
      suppressClick = true;
      try { img.setPointerCapture(e.pointerId); } catch (er) { /* 沒關係 */ }
    } else if (pts.size === 1 && s > 1 && e.button === 0) {
      drag = { px: e.clientX, py: e.clientY, x0: x, y0: y, moved: false };
      try { img.setPointerCapture(e.pointerId); } catch (er) { /* 沒關係 */ }
      e.preventDefault();
    }
  });
  img.addEventListener("pointermove", (e) => {
    if (!pts.has(e.pointerId)) return;
    pts.set(e.pointerId, { x: e.clientX, y: e.clientY });
    if (pinch && pts.size >= 2) {
      const [a, b] = [...pts.values()];
      const d = Math.hypot(a.x - b.x, a.y - b.y) || 1;
      const mx = (a.x + b.x) / 2, my = (a.y + b.y) / 2;
      // 兩指中點移動 = 平移；距離變化 = 縮放
      x += mx - pinch.mx; y += my - pinch.my;
      pinch.mx = mx; pinch.my = my;
      zoomAt(pinch.s0 * d / pinch.d0, mx, my);
    } else if (drag) {
      const dx = e.clientX - drag.px, dy = e.clientY - drag.py;
      if (Math.abs(dx) + Math.abs(dy) > 3) { drag.moved = true; suppressClick = true; }
      x = drag.x0 + dx; y = drag.y0 + dy;
      apply();
    }
  });
  const up = (e) => {
    pts.delete(e.pointerId);
    if (pts.size < 2) pinch = null;
    if (pts.size === 0) { drag = null; apply(); }
  };
  img.addEventListener("pointerup", up);
  img.addEventListener("pointercancel", up);

  img.addEventListener("dblclick", (e) => {
    e.preventDefault();
    e.stopPropagation();
    if (s > 1.05) { s = 1; x = 0; y = 0; apply(); } else zoomAt(2.5, e.clientX, e.clientY);
  });
  // 拖曳 / 捏合後的那一下 click 不算點擊 (不會選圖、不會關掉放大視窗)
  img.addEventListener("click", (e) => {
    if (suppressClick || s > 1) { e.stopPropagation(); e.preventDefault(); }
    suppressClick = false;
  }, true);

  apply();
  return {
    reset() { s = 1; x = 0; y = 0; apply(); },
    scale: () => s,
  };
}
