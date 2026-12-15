/* Chibi3D Studio ↔ 3MF 混色調色盤 (最後載入，可以用混色程式的全域: load、doc、hist、toast、busy、saveBlob…)
   給「超精緻 3D」(ultra.js) 用的介面都掛在 MX 上:
     MX.open(path, name, dir, workId)  開作品的 3MF (匯出就存回那個作品資料夾)
     MX.dirty()                        有沒有還沒匯出的修改
     MX.cmd("export" | "tomix" | "undo" | "redo" | "reset")
   事件 (在 MX.host 上): "mx-saved" {path, kind: "edited" | "converted"}、"mx-loaded" {name} */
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
  async function saveToDisk(blob, filename) {
    busy("存檔中…", 0.5);
    try {
      const path = await rpc("save_mixer_file", { name: filename, data: await b64(blob), dir: cur.dir, work_id: cur.workId });
      busy(false);
      const short = String(path).split(/[\\/]/).pop();
      toast("已存成 " + short + (cur.dir ? "（存在作品資料夾，已在檔案總管選取）" : "（下載資料夾）"));
      if (/\.3mf$/i.test(short)) emit("mx-saved", { path, kind: /-edited(\(\d+\))?\.3mf$/i.test(short) ? "edited" : "converted" });
      return true;
    } catch (err) {
      busy(false);
      toast("存檔失敗：" + (err.message || err));
      return false;
    }
  }
  saveBlob = (blob, base) => saveToDisk(blob, base + ".3mf");  // file3mf.js 的「匯出 3mf」
  saveFile = (blob, name) => saveToDisk(blob, name);             // 存圖、塗色 JSON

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
  if (note) note.textContent = "匯出的 3mf 會存進這個作品的資料夾，可以直接用 Bambu Studio 打開。";

  MX.open = async function (path, name, dir, workId) {
    cur = { path, name: name || String(path).split(/[\\/]/).pop(), dir: dir || "", workId: workId || "" };
    busy("讀取 " + cur.name + "…", 0.2);
    try {
      const r = await fetch("/file?path=" + encodeURIComponent(path));
      if (!r.ok) throw new Error("讀不到檔案（" + r.status + "）");
      const blob = await r.blob();
      busy(false);
      await load(new File([blob], cur.name, { type: "model/3mf" }));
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
