/* Chibi3D Studio — 網頁設定 (localStorage) 存到硬碟。
   App 視窗是 Edge InPrivate，而且每次啟動 port 都不同：瀏覽器自己存的 localStorage 每次重啟都會清空。
   這個檔放在每頁 <head> 最前面 (一般 script、同步執行)：
   1) 開頁時用同步請求把硬碟上存的值灌回 localStorage (之後的程式照常用 localStorage，不用改)
   2) 包裝 setItem / removeItem / clear：改了就合併成一批寫回硬碟 (Python ui_store_set) */
(function () {
  "use strict";
  if (window.__chibiUiStore) return;
  window.__chibiUiStore = true;
  const LS = window.localStorage;
  if (!LS) return;
  const P = Storage.prototype;
  const origSet = P.setItem, origRemove = P.removeItem, origClear = P.clear;

  try {  // ① 灌回硬碟上的值
    const x = new XMLHttpRequest();
    x.open("POST", "/rpc/ui_store_get_all", false);
    x.setRequestHeader("Content-Type", "application/json");
    x.send('{"kwargs":{}}');
    const j = JSON.parse(x.responseText || "{}");
    if (j && j.ok && j.result) {
      for (const [k, v] of Object.entries(j.result)) {
        if (LS.getItem(k) === null) origSet.call(LS, k, v);
      }
    }
  } catch (e) { /* 舊版服務沒有 ui_store: 照舊只用瀏覽器的 */ }

  // ② 改了就寫回 (同一輪改很多個合併成一次)
  let items = {}, remove = new Set(), timer = 0;
  function flush(sync) {
    timer = 0;
    const body = JSON.stringify({ kwargs: { items, remove: [...remove] } });
    items = {}; remove = new Set();
    try {
      if (sync && navigator.sendBeacon) {
        navigator.sendBeacon("/rpc/ui_store_set", new Blob([body], { type: "application/json" }));
      } else {
        fetch("/rpc/ui_store_set", { method: "POST", headers: { "Content-Type": "application/json" }, body, keepalive: body.length < 60000 })
          .catch(() => {});
      }
    } catch (e) { /* 服務關了 */ }
  }
  const later = () => { if (!timer) timer = setTimeout(flush, 400); };
  P.setItem = function (k, v) {
    origSet.call(this, k, v);
    if (this === LS) { items[String(k)] = String(v); remove.delete(String(k)); later(); }
  };
  P.removeItem = function (k) {
    origRemove.call(this, k);
    if (this === LS) { delete items[String(k)]; remove.add(String(k)); later(); }
  };
  P.clear = function () {
    if (this === LS) { for (let i = 0; i < LS.length; i++) remove.add(LS.key(i)); items = {}; later(); }
    origClear.call(this);
  };
  addEventListener("pagehide", () => { if (timer) { clearTimeout(timer); flush(true); } });
})();
