/* Chibi3D Studio ↔ 3MF 混色調色盤 (最後載入，可以用混色程式的全域: load、doc、hist、toast、busy、saveBlob…)
   給「超精緻 3D」(ultra.js) 用的介面都掛在 MX 上:
     MX.open(path, name, dir, workId)  開作品的 3MF (匯出就存回那個作品資料夾)
     MX.dirty()                        有沒有還沒匯出的修改
     MX.cmd("export" | "tomix" | "undo" | "redo" | "reset")
   事件 (在 MX.host 上): "mx-saved" {path, kind: "edited" | "converted"}、"mx-loaded" {name}、
     "mx-external" {name} (直接拖檔案進來開的，不屬於作品)、"mx-openfile" (按了「載入 3mf」，由外面跳選單) */
(function () {
  "use strict";
  let cur = { path: "", name: "", dir: "", workId: "" };

  function rpc(name, kwargs) {
    return fetch("/rpc/" + name, {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ kwargs: kwargs || {} }),
    }).then((r) => r.json()).then((j) => { if (!j.ok) throw new Error(j.error || "失敗"); return j.result; });
  }
  const b64 = (blob) => new Promise((ok, no) => {
    const fr = new FileReader();
    fr.onload = () => ok(String(fr.result).split(",")[1] || "");
    fr.onerror = () => no(fr.error);
    fr.readAsDataURL(blob);
  });
  const emit = (type, detail) => MX.host.dispatchEvent(new CustomEvent(type, { detail }));

  // 匯出 / 存圖 / 轉成混色後匯出: 存進作品資料夾 (不是從作品開的就存到「下載」)，在檔案總管選取它
  let lastSaved = "", toBambu = false;  // toBambu: 這次匯出後要用 Bambu Studio 開，不跳檔案總管
  async function saveToDisk(blob, filename, more = false) {  // more = 後面還有一個檔案: 先不跳檔案總管、不通知
    busy("存檔中…", 0.5);
    try {
      const path = await rpc("save_mixer_file", { name: filename, data: await b64(blob), dir: cur.dir, work_id: cur.workId, reveal: !more && !toBambu });
      lastSaved = path;
      busy(false);
      const short = String(path).split(/[\\/]/).pop();
      toast("已存成 " + short + (cur.workId ? "（存在作品資料夾，已在檔案總管選取）" : cur.dir ? "（存在原檔旁邊，已在檔案總管選取）" : "（下載資料夾）"));
      if (!more && /\.3mf$/i.test(short)) emit("mx-saved", { path, kind: /-(edited|Bambu專案|一般3MF)(\(\d+\))?\.3mf$/i.test(short) ? "edited" : "converted" });
      return true;
    } catch (err) {
      busy(false);
      toast("存檔失敗：" + (err.message || err));
      return false;
    }
  }
  saveBlob = (blob, base, more) => saveToDisk(blob, base + ".3mf", more);  // file3mf.js 的「匯出 3mf」
  saveFile = (blob, name) => saveToDisk(blob, name);             // 存圖、塗色 JSON

  // 存檔後用 Bambu Studio 開最後存的那個檔案。save() 負責存檔 (可能存兩個，Bambu 專案檔最後存)
  async function thenBambu(save) {
    if (toBambu) return;
    lastSaved = "";
    toBambu = true;
    try {
      await save();
      if (!lastSaved) return;  // 取消或存檔失敗: 存檔那邊已經說明原因
      const short = lastSaved.split(/[\\/]/).pop();
      const exe = await rpc("open_in_bambu", { path: lastSaved });
      toast(exe ? "已存檔，正在用 Bambu Studio 開啟 " + short : "已存檔 " + short + "，沒有開啟 Bambu Studio");
    } catch (e) {
      toast("檔案已存好，但 Bambu Studio 沒有開啟：" + (e.message || e));
    } finally { toBambu = false; }
  }
  MX.saveToBambu = (blob, base) => thenBambu(() => saveBlob(blob, base));  // 「轉換並開啟 Bambu Studio」

  // 「匯出並開啟 Bambu Studio」: 照常匯出 (兩個檔案)
  const expB = $("#expBambu");
  if (expB) {
    expB.onclick = async () => {
      expB.disabled = true;
      try { await thenBambu(() => $("#export").onclick()); } finally { expB.disabled = !zip; }
    };
    const al0 = afterLoad;  // 有開檔案才能按 (範例沒有檔案)
    afterLoad = function () { const r = al0.apply(this, arguments); expB.disabled = !zip; return r; };
    expB.disabled = !zip;
  }

  // 混色的「全螢幕」: 改成整個中間區塊 (Chibi3D 工具列 + 混色工具列 + 3D 預覽) 一起全螢幕，所有按鈕都還在
  const vfull = $("#vfull");
  const pane = () => MX.host.closest("#centerPane") || MX.host;
  // 分兩層: 一般視窗 → 整個中間區塊全螢幕 (工具列都在)；已經全螢幕 → 只把 3D 預覽撐滿螢幕；再按 → 回上一層
  const view3d = MX.root.querySelector(".card.view");
  if (vfull) {
    vfull.onclick = async () => {
      try {
        if (view3d && MX.root.fullscreenElement === view3d) await document.exitFullscreen();
        else if (document.fullscreenElement && view3d) await view3d.requestFullscreen();
        else await pane().requestFullscreen();
      } catch (e) { toast("這裡不能全螢幕：" + (e.message || e)); }
    };
    document.addEventListener("fullscreenchange", () => {
      const inner = !!view3d && MX.root.fullscreenElement === view3d;
      const outer = !!document.fullscreenElement && !inner;
      vfull.setAttribute("aria-pressed", inner || outer);
      vfull.title = inner ? "離開 3D 預覽全螢幕（Esc）" : outer ? "只把 3D 預覽撐滿螢幕" : "全螢幕（連同上面的工具列）";
    });
  }

  // 「全部耗材」色塊區可以折疊: 收起時只留一排小色點 (點了照樣選耗材)，狀態記在 localStorage
  const strip = $("#strip");
  if (strip) {
    const KEY = "mix3mf.v1:chibi3d:stripCollapsed";
    const head = document.createElement("div");
    head.className = "mx-strip-head";
    head.innerHTML = `<button type="button" class="mx-fold" aria-expanded="true"><span class="mx-caret">▾</span> 全部耗材 <b class="mx-n"></b></button>`
      + `<div class="mx-dots"></div>`;
    strip.before(head);
    const btn = head.querySelector(".mx-fold"), dots = head.querySelector(".mx-dots");
    const apply = (collapsed) => {
      strip.classList.toggle("mx-collapsed", collapsed);
      head.classList.toggle("collapsed", collapsed);
      btn.setAttribute("aria-expanded", String(!collapsed));
      btn.title = collapsed ? "展開全部耗材色塊" : "收起全部耗材色塊（只留一排小色點）";
    };
    const sync = () => {  // 色塊重畫時更新數量和小色點
      const tiles = [...strip.querySelectorAll(".tile[data-i]")];
      head.querySelector(".mx-n").textContent = `（${tiles.length}）`;
      dots.innerHTML = tiles.map((t) => {
        const sw = t.querySelector(".sw");
        const name = (t.querySelector(".t") || t).textContent.trim();
        return `<button type="button" data-i="${t.dataset.i}" title="${name.replace(/"/g, "&quot;")}" aria-pressed="${t.getAttribute("aria-pressed")}"`
          + ` style="background:${sw ? sw.style.background : "#888"}"></button>`;
      }).join("");
    };
    new MutationObserver(sync).observe(strip, { childList: true, subtree: true, attributes: true, attributeFilter: ["aria-pressed", "style"] });
    btn.onclick = () => {
      const c = !strip.classList.contains("mx-collapsed");
      apply(c);
      try { localStorage.setItem(KEY, c ? "1" : "0"); } catch (e) { /* 無痕模式 */ }
    };
    dots.addEventListener("click", (e) => {  // 跟點大色塊一樣: 交給原本的色塊點擊處理
      const b = e.target.closest("[data-i]");
      const tile = b && strip.querySelector(`.tile[data-i="${b.dataset.i}"]`);
      if (tile) tile.click();
    });
    let saved = null;
    try { saved = localStorage.getItem(KEY); } catch (e) { /* 無痕模式 */ }
    apply(saved !== "0");  // 預設折疊；使用者展開過才記住展開
    sync();
  }

  const note = $("#expNote");
  if (note) note.textContent = "匯出的 3mf 會存進作品的資料夾（自己開的檔案存在原檔旁邊），可以直接用 Bambu Studio 打開。";

  // 「載入檔案」: 交給外面的選單 (選檔視窗 + 最近開啟)，這樣才知道檔案路徑、匯出存回原檔旁邊
  $("#open").onclick = (e) => MX.host.dispatchEvent(new CustomEvent("mx-openfile", { detail: { rect: e.currentTarget.getBoundingClientRect() } }));
  // 直接拖檔案進來: 跟目前的作品脫鉤，不然匯出會存進不相干的作品
  let opening = false, dropped = null;
  const load0 = load;
  load = async function (file, opts) {
    const before = doc, conv = opts && opts.convertedFrom;
    if (!conv) dropped = opening ? null : file;
    const r = await load0.apply(this, arguments);
    if (dropped && doc !== before && (!conv || conv === dropped.name)) {
      cur = { path: "", name: dropped.name, dir: "", workId: "" };
      dropped = null;
      emit("mx-external", { name: cur.name });
    }
    return r;
  };

  MX.open = async function (path, name, dir, workId) {
    const before = doc, cur0 = cur;
    cur = { path, name: name || String(path).split(/[\\/]/).pop(), dir: dir || "", workId: workId || "" };
    busy("讀取 " + cur.name + "…", 0.2);
    try {
      const r = await fetch("/file?path=" + encodeURIComponent(path));
      if (!r.ok) throw new Error("讀不到檔案（" + r.status + "）");
      const blob = await r.blob();
      busy(false);
      opening = true;
      const file = new File([blob], cur.name, { type: "model/3mf" });
      if (/\.obj$/i.test(cur.name)) {  // OBJ 的顏色在旁邊的 .mtl 和貼圖
        const list = await rpc("mixer_side_files", { path }).catch(() => []);
        file.side = async (n) => {
          const f = list.find((x) => x.name.toLowerCase() === String(n).toLowerCase());
          const q = f && await fetch("/file?path=" + encodeURIComponent(f.path));
          return q && q.ok ? q.blob() : null;
        };
      }
      try { await load(file); } finally { opening = false; }
      if (doc === before) { cur = cur0; return true; }  // 取消轉換或讀不了 (原因已經說了): 畫面還是原本的檔案，匯出位置也要維持原本的
      emit("mx-loaded", { name: cur.name, path });
      return true;
    } catch (err) {
      busy(false);
      toast("開啟失敗：" + (err.message || err));
      return false;
    }
  };
  MX.current = () => ({ ...cur });
  MX.dirty = function () {
    try {
      const painted = typeof pcount === "function" && doc && doc.paint && (pcount() || (typeof scount === "function" && scount())) && !doc.paint.exported;
      return !!((hist && hist.length) || painted);
    } catch (e) { return false; }
  };
  MX.cmd = function (name) {
    const id = { export: "#export", tomix: "#tomix", undo: "#undo", redo: "#redo", reset: "#reset", open: "#open" }[name];
    const b = id && $(id);
    if (b && !b.disabled) b.click();
    return !!b;
  };
})();
