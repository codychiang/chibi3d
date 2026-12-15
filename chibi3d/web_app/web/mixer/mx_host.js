/* Chibi3D Studio — 3MF 混色調色盤的宿主 (放在「超精緻 3D」頁面中間的「🎨 混色」檢視)。
   混色程式 (mixer/js/*.js，從 3mf-color-mixer 移植) 是一般 <script>、用很多 id / class / CSS，
   和 Chibi3D 同名的很多 (.btn .seg .card #toast #meta …)，所以整個畫面放在 Shadow DOM 裡：
   - 裡面的 id / class / CSS 跟外面完全隔開，不會互相影響
   - 移植時把 document.querySelector 改成 MX.root.querySelector、全域事件改成 MX.won / MX.don
   第一次切到混色檢視才載入 (MXHost.mount)。 */
(function () {
  "use strict";
  const BASE = "mixer/";
  let mounted = null, ready = false;

  // 事件從 Shadow DOM 冒出來時 e.target 會變成宿主元素: 改回真正的元素 (混色程式靠 e.target 判斷)
  function realTarget(e) {
    const t = e.composedPath && e.composedPath()[0];
    if (t && t !== e.target) {
      try { Object.defineProperty(e, "target", { value: t, configurable: true }); } catch (er) { /* 唯讀就算了 */ }
    }
  }
  // 全域事件 (鍵盤快捷鍵、拖放、貼上…) 只在混色檢視開著時交給混色程式；不然留給 Chibi3D 自己用
  const ALWAYS = new Set(["blur", "resize"]);
  function wrap(type, fn) {
    if (typeof fn !== "function") return fn;
    return function (e) {
      if (!ALWAYS.has(type) && !MX.active()) return undefined;
      realTarget(e);
      return fn.call(this, e);
    };
  }
  const reg = new WeakMap();
  function on(target, type, fn, opt) {
    const w = wrap(type, fn);
    if (typeof fn === "function") reg.set(fn, w);
    target.addEventListener(type, w, opt);
  }

  window.MX = {
    base: BASE,
    root: null,   // ShadowRoot
    host: null,   // 宿主元素 (#mixView)
    layer: null,  // Shadow 裡的浮動層 (原本 append 到 document.body 的東西)
    active() { return !!(MX.host && MX.host.isConnected && !MX.host.classList.contains("hidden") && MX.host.offsetParent !== null); },
    won(type, fn, opt) { on(window, type, fn, opt); },
    don(type, fn, opt) { on(document, type, fn, opt); },
  };

  function loadScript(src) {
    return new Promise((ok, no) => {
      const s = document.createElement("script");
      s.src = src;
      s.async = false;
      s.onload = () => ok();
      s.onerror = () => no(new Error("載入失敗：" + src));
      document.head.appendChild(s);
    });
  }

  async function mount(host) {
    if (mounted) return mounted;
    mounted = (async () => {
      const [body, order] = await Promise.all([
        fetch(BASE + "body.html").then((r) => r.text()),
        fetch(BASE + "scripts.json").then((r) => r.json()).then((j) => j.order),
      ]);
      const root = host.attachShadow({ mode: "open" });
      root.innerHTML = `<link rel="stylesheet" href="${BASE}css/style.css"><link rel="stylesheet" href="${BASE}css/chibi3d.css">`
        + `<div class="mx-body">${body}</div><div class="mx-layer"></div>`;
      host.setAttribute("data-theme", "dark");
      MX.root = root;
      MX.host = host;
      MX.layer = root.querySelector(".mx-layer");
      await loadScript(BASE + "vendor/jszip.min.js");
      for (const f of order) await loadScript(BASE + "js/" + f);
      await loadScript(BASE + "js/chibi3d.js");
      ready = true;
      return MX;
    })();
    mounted.catch(() => { mounted = null; });
    return mounted;
  }

  window.MXHost = { mount, isMounted: () => ready };
})();
