// Chibi3D Studio 介面: 每秒呼叫 getState() 取得狀態、更新畫面; 按鈕呼叫 api.js 裡命名好的 Python 函式
import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";

const $ = (id) => document.getElementById(id);
import {
  getState, saveSettings, randomCharacter, generate, generateBatch, generateMore, generateVariant, chooseImage,
  makeModel, convertUnconvertedWorks, addBase, stopAll, toggleFavorite, removeWork, exportWork, openFolder, openUrl,
  chooseVenvFolder, repairEnvironment, finishSetup, checkForUpdate, createReport, setWindowVisible, onJobDone,
  faceHint, saveHfToken,
} from "./api.js";
import { askChoice } from "./dialog.js";

// 呼叫 Python 函式: 成功時顯示 okMsg (字串, 或用回傳值組字串的函式), 失敗時顯示 Python 給的錯誤訊息; 最後更新畫面
function act(promise, okMsg) {
  return promise.then((r) => {
    if (okMsg) toast(typeof okMsg === "function" ? okMsg(r) : okMsg, 3500);
    poll(); return r;
  }).catch((e) => { toast(e.message, 4500); poll(); });
}
/** 引擎卡片右上角的 ☁ 雲端 / 💻 本機圖示 */
const laneIco = (cloud) => `<span class="lane-ico${cloud ? " cloud" : ""}" title="${cloud ? "在雲端跑：要網路，不佔用這台電腦的顯示卡" : "在這台電腦跑：免費、不限次數"}">${cloud ? "☁" : "💻"}</span>`;
const fileUrl = (p) => "/file?path=" + encodeURIComponent(p);
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

let S = null;          // 最新狀態
let selId = null;      // 選中的作品
if (/sel=(\w+)/.test(location.hash)) selId = location.hash.match(/sel=(\w+)/)[1];  // 網址 #3d&sel=作品 id (截圖、捷徑用)
let tab = location.hash.startsWith("#3d") ? "3d" : "img";  // img = 概念圖 / 3d = 3D 模型
let viewMode = "full"; // full / ams / clay (未上色) / wire
let showBase = true;
let favOnly = false;   // 作品清單只看收藏   // 有底座版時預設顯示含底座的
let loadedKey = "";
let logTotal = 0;
const memo = {};
const seen3d = {};     // 作品 id -> 上次看到的 3D 結果 (有新結果時自動切到 3D 分頁)

function toast(msg, ms = 2600) {
  const t = $("toast"); t.textContent = msg; t.classList.remove("hidden");
  clearTimeout(toast.h); toast.h = setTimeout(() => t.classList.add("hidden"), ms);
}
function fmtTime(sec) { return sec >= 90 ? `${(sec / 60).toFixed(1).replace(".0", "")} 分鐘` : `${Math.round(sec)} 秒`; }
function fmtClock(s) { s = Math.max(0, s | 0); return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`; }
function changed(name, ...data) { const k = JSON.stringify(data); if (memo[name] === k) return false; memo[name] = k; return true; }
const curWork = () => (S && S.works.find((w) => w.id === selId)) || null;

// ================================================================ 3D 檢視器 (和 imgTo3d 相同的做法)
const host = $("viewer");
const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
renderer.outputColorSpace = THREE.SRGBColorSpace;
host.appendChild(renderer.domElement);
const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(32, 1, 1, 5000);
camera.position.set(160, 120, 200);
const controls = new OrbitControls(camera, renderer.domElement);
controls.enableDamping = true; controls.dampingFactor = 0.08; controls.target.set(0, 30, 0);
// three.js r155 起燈光是物理單位 (漫射會除以 π): 乘回 π, 正面受光處才會等於模型存的顏色
const LIGHT = Math.PI;
scene.add(new THREE.HemisphereLight(0xffffff, 0x8a95ad, 0.58 * LIGHT));
const keyL = new THREE.DirectionalLight(0xffffff, 0.58 * LIGHT); keyL.position.set(150, 240, 220); scene.add(keyL);
const fillL = new THREE.DirectionalLight(0xffffff, 0.24 * LIGHT); fillL.position.set(-200, 120, -150); scene.add(fillL);
const grid = new THREE.GridHelper(180, 18, 0x9d4b79, 0x232c47); scene.add(grid);

let model = null, modelBox = null;
function fitView(animate = true) {
  if (!modelBox) return;
  const size = modelBox.getSize(new THREE.Vector3()), c = modelBox.getCenter(new THREE.Vector3());
  const dir = new THREE.Vector3(0.35, 0.25, 1).normalize();
  const vf = THREE.MathUtils.degToRad(camera.fov) / 2;
  const dist = (Math.max(size.y, size.x / camera.aspect) / 2) / Math.tan(vf) * 1.25 + size.z / 2;
  const to = c.clone().add(dir.multiplyScalar(dist));
  if (!animate) { camera.position.copy(to); controls.target.copy(c); return; }
  const from = camera.position.clone(), tFrom = controls.target.clone(), t0 = performance.now();
  const step = (now) => {
    const k = Math.min(1, (now - t0) / 450), e = 1 - Math.pow(1 - k, 3);
    camera.position.lerpVectors(from, to, e); controls.target.lerpVectors(tFrom, c, e);
    if (k < 1) requestAnimationFrame(step);
  };
  requestAnimationFrame(step);
}
const loader = new GLTFLoader();
function setEmpty(title, sub, loading = false) {
  const el = $("empty");
  el.classList.remove("hidden"); el.classList.toggle("loading", loading);
  el.querySelector(".empty-title").textContent = title;
  el.querySelector(".empty-sub").textContent = sub;
}
function hideEmpty() { $("empty").classList.add("hidden"); }

const srgbToLinear = (c) => (c <= 0.04045 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4));
function convertGeoColorsToLinear(geo) {
  const col = geo.attributes.color;
  if (!col || col.userData?._linearFixed) return;
  const n = col.count, itemSize = col.itemSize || 3, out = new Float32Array(n * 3);
  for (let i = 0; i < n; i++) {
    out[i * 3] = srgbToLinear(col.getX(i));
    out[i * 3 + 1] = srgbToLinear(col.getY(i));
    out[i * 3 + 2] = srgbToLinear(itemSize >= 3 ? col.getZ(i) : 0);
  }
  const attr = new THREE.BufferAttribute(out, 3);
  attr.userData = { _linearFixed: true };
  geo.setAttribute("color", attr);
}

function showModel(w) {
  const r = w && w.result;
  const useBase = showBase && w && w.base;
  const path = r && (useBase ? w.base.glb_ams : viewMode === "ams" ? r.glb_ams : r.glb_full || r.glb_ams);
  const keyNow = path ? `${path}|${viewMode}|${(r.palette || []).join()}` : `none|${w ? w.id + w.status + w.phase : ""}`;
  if (keyNow === loadedKey) return;
  loadedKey = keyNow;
  if (!path) {
    if (model) { scene.remove(model); model = null; modelBox = null; }
    return;
  }
  const first = !model;
  loader.load(fileUrl(path) + "&t=" + Date.now(), (g) => {
    if (loadedKey !== keyNow) return;
    if (model) scene.remove(model);
    model = new THREE.Group();
    g.scene.traverse((o) => {
      if (!o.isMesh) return;
      const geo = o.geometry;
      if (!geo.attributes.normal) geo.computeVertexNormals();
      convertGeoColorsToLinear(geo);
      if (viewMode === "wire") {
        model.add(new THREE.Mesh(geo, new THREE.MeshStandardMaterial({ color: 0x1e293b, roughness: 0.9, polygonOffset: true, polygonOffsetFactor: 1 })));
        model.add(new THREE.Mesh(geo, new THREE.MeshBasicMaterial({ color: 0xf9a8d4, wireframe: true, transparent: true, opacity: 0.35 })));
      } else if (viewMode === "clay") {  // 未上色: 同一個模型, 不用頂點顏色
        model.add(new THREE.Mesh(geo, new THREE.MeshStandardMaterial({ color: 0xb9bdc6, roughness: 0.85, metalness: 0 })));
      } else {
        model.add(new THREE.Mesh(geo, new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.7, metalness: 0 })));
      }
    });
    model.rotation.x = -Math.PI / 2;  // 列印座標 Z 朝上 -> Three.js Y 朝上
    scene.add(model);
    model.updateMatrixWorld(true);
    const b0 = new THREE.Box3().setFromObject(model, true), c0 = b0.getCenter(new THREE.Vector3());
    model.position.set(-c0.x, -b0.min.y, -c0.z);
    model.updateMatrixWorld(true);
    modelBox = new THREE.Box3().setFromObject(model, true);
    if (first) fitView(false);
    renderCenter();
  }, undefined, (err) => {
    if (loadedKey !== keyNow) return;
    setEmpty("3D 模型載入失敗", `檔案可能被移動或刪除了，重新轉 3D 即可（${err && err.message ? err.message : err}）`);
  });
}
function resize() {
  const w = host.clientWidth, h = host.clientHeight;
  if (!w || !h) return;
  renderer.setSize(w, h); camera.aspect = w / h; camera.updateProjectionMatrix();
}
new ResizeObserver(resize).observe(host);
(function loop() { controls.update(); renderer.render(scene, camera); requestAnimationFrame(loop); })();

// ================================================================ 設定
function setSetting(obj) { Object.assign(S.settings, obj); act(saveSettings(obj)); }

$("segTab").onclick = (e) => { const b = e.target.closest("button"); if (b) { tab = b.dataset.t; renderCenter(); } };
$("segView").onclick = (e) => {
  const b = e.target.closest("button"); if (!b) return;
  viewMode = b.dataset.v; loadedKey = ""; renderCenter();
};
$("btnFit").onclick = () => fitView();
$("btnBaseView").onclick = () => { showBase = !showBase; loadedKey = ""; renderCenter(); };
$("selBaseShape").onchange = (e) => setSetting({ base_shape: e.target.value });
$("selBaseH").onchange = (e) => setSetting({ base_height: +e.target.value });
$("chkLoop").onchange = (e) => setSetting({ loop: e.target.checked });
$("chkPrintable").onchange = (e) => setSetting({ printable: e.target.checked });
$("chkClean3d").onchange = (e) => setSetting({ clean3d: e.target.checked });
$("segStyle").onclick = (e) => { const b = e.target.closest("button"); if (b) setSetting({ style: b.dataset.s }); };
$("segHead").onclick = (e) => { const b = e.target.closest("button"); if (b) setSetting({ head: b.dataset.h }); };
$("segAnimal").onclick = (e) => { const b = e.target.closest("button"); if (b) setSetting({ animal: b.dataset.a }); };
$("segDev").onclick = (e) => { const b = e.target.closest("button"); if (b) setSetting({ device: b.dataset.d }); };
$("models").onclick = (e) => {
  const b = e.target.closest(".card"); if (!b) return;
  if (b.classList.contains("blocked")) return toast(b.dataset.why);
  setSetting({ model: b.dataset.k });
};
$("presets").onclick = (e) => {
  const b = e.target.closest(".card"); if (!b) return;
  if (b.classList.contains("blocked")) return toast(b.dataset.why);
  // TRELLIS 在 Hugging Face 雲端執行: 第一次選的時候說清楚圖片會上傳
  if (b.dataset.k === "trellis" && !S.settings.trellis_ok) {
    const ok = confirm("TRELLIS（雲端）會把概念圖上傳到 Hugging Face 的伺服器轉成 3D。\n"
      + "需要網路；不是完全免費：免費帳號每天只有幾分鐘 GPU 額度（要在「環境設定」填 Hugging Face token），\n用完要等隔天或升級付費的 HF PRO。\n\n要使用 TRELLIS 嗎？");
    if (!ok) return;
    return setSetting({ preset3d: "trellis", trellis_ok: true });
  }
  if (b.dataset.k === "direct3d" && !S.settings.direct3d_ok) {
    if (!confirm("Direct3D-V3 會把概念圖上傳到作者架設的 Hugging Face 網站，由它做出形狀，再下載回來由本機上色。\n\n免費、匿名上傳，不會送出你的 HF token；但那是別人的網站，請不要用含個人資料的圖片。\n網站不能用時，會自動改用本機模型（比較久）。\n\n要使用嗎？")) return;
    return setSetting({ preset3d: "direct3d", direct3d_ok: true });
  }
  setSetting({ preset3d: b.dataset.k });
};
const TRELLIS_URL = "https://huggingface.co/spaces/trellis-community/TRELLIS";
$("lnkTrellis").onclick = (e) => { e.preventDefault(); act(openUrl(TRELLIS_URL)); };
$("lnkHfTokens").onclick = (e) => { e.preventDefault(); act(openUrl("https://huggingface.co/settings/tokens")); };
$("btnHfSave").onclick = () => {
  const v = $("txtHfToken").value.trim();
  if (!v) return toast("先貼上 token");
  act(saveHfToken(v).then(() => { $("txtHfToken").value = ""; }), "已儲存 Hugging Face token");
};
$("btnHfClear").onclick = () => act(saveHfToken(""), "已移除 Hugging Face token");
$("btnReport").onclick = () => act(createReport(), "已建立問題回報 zip（檔案總管已選取），可以寄給開發者");
// 首次啟動精靈
$("suAgree").onchange = (e) => { $("suDone").disabled = !e.target.checked; };
$("suDone").onclick = () => act(finishSetup({
  applyRecommended: $("suApply").checked, commercial: $("suCommercial").checked, region: $("suRegion").value,
})).then(() => { $("setupModal").classList.add("hidden"); setupShown = "done"; });
let setupShown = "";
function renderSetup() {
  const u = S.setup;
  if (!u || setupShown === "done") return;
  if (!setupShown) {  // 第一次: 填好選項
    $("suRegion").innerHTML = Object.entries(S.regions).map(([k, v]) => `<option value="${k}">${esc(v)}</option>`).join("");
    $("suRegion").value = S.settings.region; $("suCommercial").checked = !!S.settings.commercial;
    $("setupModal").classList.remove("hidden"); setupShown = "open";
  }
  $("suGpu").textContent = u.gpu;
  $("suEnv").textContent = u.env_ok ? "✓ 就緒" : u.env_label;
  $("suEnv").classList.toggle("warn", !u.env_ok);
  $("suNeed").textContent = u.need_gb ? `約 ${u.need_gb} GB（第一次使用時自動下載）` : "不用，模型都已下載";
  const low = u.free_venv !== null && u.free_venv < u.need_gb + 5;
  $("suFree").textContent = `模型磁碟 ${u.free_venv ?? "?"} GB · 輸出磁碟 ${u.free_out ?? "?"} GB` + (low ? "（⚠ 空間可能不夠）" : "");
  $("suFree").classList.toggle("warn", low);
  $("suRec").textContent = `生圖 ${u.rec_names.model} · 3D ${u.rec_names.preset3d} · 運算 ${u.rec.device === "cpu" ? "CPU" : "自動（GPU 優先）"}`;
  $("suWhy").textContent = u.rec.why;
}
$("rngStrength").oninput = (e) => { $("strVal").textContent = (+e.target.value).toFixed(2); };
$("rngStrength").onchange = (e) => setSetting({ strength: +e.target.value });
$("selMat").onchange = (e) => setSetting({ material: e.target.value });
$("selInfill").onchange = (e) => setSetting({ infill: +e.target.value });
$("txtPrice").onchange = (e) => setSetting({ price: Math.max(0, +e.target.value || 0) });
$("selTheme").onchange = (e) => setSetting({ theme: e.target.value });
$("chkFavOnly").onchange = (e) => { favOnly = e.target.checked; memo.works = ""; renderWorks(); };
let findText = "";
$("txtFind").oninput = (e) => { findText = e.target.value.trim().toLowerCase(); memo.works = ""; renderWorks(); };
$("btnUpdCheck").onclick = () => {
  $("updStatus").textContent = "檢查中…";
  act(checkForUpdate($("txtUpdUrl").value));
};
$("btnUpdate").onclick = () => {
  const u = S.update;
  if (u.url) act(openUrl(u.url));
  else $("aboutModal").classList.remove("hidden");
};
$("selHistory").onchange = (e) => {
  if (e.target.value) { $("txtDesc").value = e.target.value; $("txtSubject").value = ""; descHint(); }
  e.target.value = "";
};
$("chkPick").onchange = (e) => setSetting({ auto_pick: e.target.checked });
$("selBatch").onchange = (e) => setSetting({ batch: +e.target.value });
$("btnBatch").onclick = () => {
  const n = +$("selBatch").value;
  act(generateBatch(n, true), `已排入 ${n} 個隨機角色（概念圖 → 自動挑圖 → 3D）`).then((ids) => { if (ids) selId = ids[0]; });
};
// 關於 / 授權
$("btnAbout").onclick = () => $("aboutModal").classList.remove("hidden");
$("btnAboutClose").onclick = () => $("aboutModal").classList.add("hidden");
$("chkCommercial").onchange = (e) => setSetting({ commercial: e.target.checked });
$("selRegion").onchange = (e) => setSetting({ region: e.target.value });
$("rngSteps").oninput = (e) => { $("stepsVal").textContent = e.target.value; };
$("rngSteps").onchange = (e) => setSetting({ steps: +e.target.value, model: S.settings.model });
$("selSize").onchange = (e) => setSetting({ size: +e.target.value });
$("selCount").onchange = (e) => setSetting({ count: +e.target.value });
$("rngH").oninput = (e) => { $("hVal").textContent = `${e.target.value} mm`; };
$("rngH").onchange = (e) => setSetting({ height: +e.target.value });
$("rngC").oninput = (e) => { $("cVal").textContent = `${e.target.value} 色`; };
$("rngC").onchange = (e) => setSetting({ colors: +e.target.value });
$("btnOut").onclick = () => parent.postMessage({ type: "chibi3d:storage" }, location.origin);
document.addEventListener("keydown", (e) => {  // F1 = 使用說明 (shell.html 的「❓ 說明」分頁)
  if (e.key === "F1") { e.preventDefault(); parent.postMessage({ type: "chibi3d:help" }, location.origin); }
});  // 統一在 shell.html 的「儲存位置」設定

// 描述: 隨機角色同時填中文描述和英文 (不用翻譯); 改了中文就清掉英文 (改用翻譯)
$("btnRandom").onclick = () => act(randomCharacter()).then((r) => {
  if (r) { $("txtDesc").value = r.zh; $("txtSubject").value = r.en; descHint(); }
});
$("txtDesc").oninput = () => { $("txtSubject").value = ""; descHint(); };
$("txtSubject").oninput = descHint;
function descHint() {
  const d = $("txtDesc").value.trim(), en = $("txtSubject").value.trim();
  let h = "";
  if (en) h = "用英文提示詞，不用翻譯";
  else if (/[㐀-鿿]/.test(d)) h = S && S.translate_cached ? "中文會先翻成英文（幾秒）" : "中文會先翻成英文（第一次下載翻譯模型約 0.3 GB）";
  else if (!d) h = "空白 = 隨機產生一個角色";
  $("descHint").textContent = h;
  // 認得出是哪種動物: 告訴使用者會畫出牠的臉型 (打字停 0.3 秒才問一次)
  clearTimeout(descHint.t);
  if (!d && !en) return;
  descHint.t = setTimeout(() => faceHint(d, en).then((zh) => {
    if (zh && $("txtDesc").value.trim() === d) $("descHint").textContent = `${h}${h ? " · " : ""}🐾 會畫出「${zh}」的臉型`;
  }).catch(() => {}), 300);
}

function startGenerate(then3d, lucky = false) {
  const busy = S.job === "run";
  const p = lucky ? generate("", { then3d }) : generate($("txtDesc").value, { subject: $("txtSubject").value, then3d });
  act(p, busy ? "已排入佇列，前面的工作做完就會開始" : "").then((id) => { if (id) { selId = id; tab = "img"; } });
}
$("btnGo3d").onclick = () => startGenerate(true);
$("btnGen").onclick = () => startGenerate(false);
$("btnLucky").onclick = () => startGenerate(true, true);
// Ctrl+Enter: 在描述框裡直接「一鍵生成 Q 版 3D」(Shift 一起按 = 只產生概念圖)
$("txtDesc").addEventListener("keydown", (e) => {
  if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) { e.preventDefault(); startGenerate(!e.shiftKey); }
});
// 在兩個分頁的外殼 (shell.html) 裡: 描述可以交給「直接捏塑」分頁
if (window.parent !== window) {
  $("btnToDirect").classList.remove("hidden");
  $("btnToDirect").onclick = () => {
    const text = $("txtDesc").value.trim();
    if (!text) return toast("先寫一段描述");
    window.parent.postMessage({ type: "chibi3d:to-direct", text }, location.origin);
  };
}
$("btnMake3d").onclick = () => act(makeModel(selId));
$("btnMore").onclick = () => { tab = "img"; act(generateMore(selId)); };
// 送到「圖片 → 3D」分頁 (shell.html 轉交): 那邊有浮雕模式、3D 手動塗色、換顏色
$("btnToImage").onclick = () => {
  const w = curWork(), im = w && w.images[w.chosen ?? 0];
  if (!im) return toast("先選一張概念圖");
  window.parent.postMessage({ type: "chibi3d:to-image", path: im.path }, location.origin);
};
$("btnStop").onclick = () => act(stopAll());
$("btnBatchUnconverted").onclick = () => act(
  convertUnconvertedWorks({ includeErrors: true, favOnly }),
  (r) => r && r.queued > 0 ? `📦 已排入 ${r.queued} 個未轉換作品！關閉視窗也會在背景繼續轉完，下次啟動自動重連` : "目前沒有未轉換的圖片作品"
);

// 作品清單
$("works").onclick = (e) => {
  const x = e.target.closest(".x");
  const star = e.target.closest(".star");
  if (star) { act(toggleFavorite(star.closest(".work").dataset.id)); return; }
  const el = e.target.closest(".work"); if (!el) return;
  if (x) {
    const wx = (S && S.works || []).find((k) => k.id === el.dataset.id);
    if (wx && wx.status === "running") { toast("工作中的作品不能移除，請先停止"); return; }
    askChoice("從作品清單移除這個作品？"
      + (wx && wx.status === "queued" ? "\n（還沒開始執行的排隊工作會一併取消）" : "")
      + "\n\n「連檔案一起刪除」會刪掉概念圖、STL、3MF 和 3D 預覽，無法復原。", [
      { label: "取消", value: null },
      { label: "🗑 連檔案一起刪除", value: "del", kind: "danger" },
      { label: "只從清單移除", value: "list", kind: "primary", focus: true },
    ]).then((v) => {
      if (v) act(removeWork(el.dataset.id, v === "del"), v === "del" ? "已移除並刪除檔案" : "已從清單移除");
    });
    return;
  }
  selId = el.dataset.id; loadedKey = "";
  const w = curWork(); tab = w && w.result ? "3d" : "img";
  renderAll();
};
// 概念圖: 點一下選擇要轉 3D 的那張; 🔍 放大
$("gallery").onclick = (e) => {
  const z = e.target.closest(".zoom");
  const c = e.target.closest(".cand"); if (!c || c.classList.contains("pending")) return;
  if (z) { $("lbImg").src = c.querySelector("img").src; $("lightbox").classList.remove("hidden"); return; }
  if (e.target.closest(".vary")) {
    act(generateVariant(selId, +c.dataset.i), `以 #${+c.dataset.i + 1} 為基礎變化 ${S.settings.count} 張（變化程度 ${S.settings.strength}）`);
    return;
  }
  act(chooseImage(selId, +c.dataset.i));
};
$("lightbox").onclick = () => $("lightbox").classList.add("hidden");
$("meta").onclick = (e) => {
  const b = e.target.closest("[data-open]"); if (b) act(openFolder(b.dataset.open));
  if (e.target.closest("[data-base]")) { showBase = true; act(addBase(selId), "加工中（約 30 秒）"); }
  if (e.target.closest("[data-export]")) act(exportWork(selId), "已匯出作品包（含 CREDITS.txt 授權標示）");
};

// 狀態列 / 日誌 / 環境
$("btnLog").onclick = () => $("logDrawer").classList.toggle("open");
$("btnLogClose").onclick = () => $("logDrawer").classList.remove("open");
$("btnEnv").onclick = () => {
  $("hfState").textContent = S && S.hf_token_set ? "　✓ 目前已設定 token" : "　（目前沒有設定）";
  $("envModal").classList.remove("hidden");
};
$("btnEnvClose").onclick = () => $("envModal").classList.add("hidden");
$("btnVenv").onclick = () => act(chooseVenvFolder());
$("btnInstall").onclick = () => act(repairEnvironment(), "開始檢查 / 安裝套件，進度看執行日誌");

// ================================================================ 畫面
function actText(w) {
  const a = w.act;
  if (w.act_age === null || w.act_age === undefined || !a)
    return w.elapsed > 90 ? { warn: true, text: `⚠ 啟動了 ${fmtClock(w.elapsed)} 還沒回報，可能卡住了（可按「停止」再重試）` }
      : { warn: false, text: "啟動中：載入 PyTorch 等套件…" };
  if (w.act_age > 20) return { warn: true, text: `⚠ 已經 ${w.act_age} 秒沒有回應，可能卡住了，或電腦非常忙` };
  const busy = (a.cores || 0) >= 0.05 || (a.gpu || 0) >= 5;
  if (!busy && w.upd_age > 90) return { warn: true, text: `⚠ 已經 ${fmtClock(w.upd_age)} 沒有新進度，CPU 和 GPU 都閒置，可能卡住了` };
  const parts = [busy ? "● 運作中" : "○ 等待中", `CPU ${Math.round(a.cpu || 0)}%`];
  if (a.gpu !== undefined) parts.push(`GPU ${Math.round(a.gpu)}%`, `顯存 ${(a.vram / 1024).toFixed(1)} / ${(a.vram_total / 1024).toFixed(1)} GB`);
  return { warn: false, text: parts.join(" · ") };
}

function renderSettings() {
  const s = S.settings;
  if (changed("styles", S.styles, s.style))
    $("segStyle").innerHTML = S.styles.map((x) => `<button data-s="${x.key}" class="${x.key === s.style ? "on" : ""}">${esc(x.name)}</button>`).join("");
  if (changed("animals", S.animals, s.animal))
    $("segAnimal").innerHTML = (S.animals || []).map((x) => `<button data-a="${x.key}" class="${x.key === s.animal ? "on" : ""}">${esc(x.name)}</button>`).join("");
  if (changed("heads", S.heads, s.head))
    $("segHead").innerHTML = (S.heads || []).map((x) => `<button data-h="${x.key}" class="${x.key === s.head ? "on" : ""}">${esc(x.name)}</button>`).join("");
  [...$("segDev").children].forEach((b) => b.classList.toggle("on", b.dataset.d === s.device));
  const m = S.models.find((x) => x.key === s.model) || S.models[0];
  if (changed("models", S.models, s.model))
    $("models").innerHTML = S.models.map((x) => `<button class="card ${x.key === s.model ? "on" : ""} ${x.lic.ok ? "" : "blocked"}" data-k="${x.key}" data-why="${esc(x.lic.why)}">
      <div class="n">${esc(x.name)}${x.cached ? '<span class="tag ok">已下載</span>' : `<span class="tag">需下載 ${x.gb} GB</span>`}${licTag(x.lic)}</div>
      <div class="d">${esc(x.desc)}<br>授權：${esc(x.license)}${x.lic.ok ? "" : `　⛔ ${esc(x.lic.why)}`}</div></button>`).join("");
  if (changed("steps", m.steps, S.steps)) {
    Object.assign($("rngSteps"), { min: m.steps[0], max: m.steps[1], value: S.steps });
    $("stepsVal").textContent = S.steps;
  }
  if (changed("sizes", m.sizes, s.size))
    $("selSize").innerHTML = m.sizes.map((z) => `<option value="${z}" ${z === s.size ? "selected" : ""}>${z} × ${z}</option>`).join("")
      + (m.sizes.includes(s.size) ? "" : `<option selected value="${s.size}">${s.size} × ${s.size}（此模型不建議）</option>`);
  $("selCount").value = String(s.count);
  if (changed("presets", S.presets3d, s.preset3d, S.trellis_block))
    $("presets").innerHTML = S.presets3d.map((p) => `<button class="card ${p.key === s.preset3d ? "on" : ""} ${p.lic.ok ? "" : "blocked"}" data-k="${p.key}" data-why="${esc(p.lic.why)}">
      <div class="n">${esc(p.name)}${licTag(p.lic)}<span class="tag sec">約 ${fmtTime(p.sec)}</span>${laneIco(p.key === "trellis" || p.key === "direct3d")}</div><div class="d">${esc(p.desc)}${p.lic.ok ? "" : `　⛔ ${esc(p.lic.why)}`}</div>${p.key === "trellis" && S.trellis_block ? `<div class="d" style="color:#fca5a5;margin-top:4px">✕ ${esc(S.trellis_block.msg)}</div>` : ""}</button>`).join("");
  $("chkPick").checked = !!s.auto_pick;
  if (document.activeElement !== $("rngStrength")) { $("rngStrength").value = s.strength; $("strVal").textContent = (+s.strength).toFixed(2); }
  $("selBaseShape").value = s.base_shape; $("selBaseH").value = String(s.base_height); $("chkLoop").checked = !!s.loop; $("chkPrintable").checked = s.printable !== false; $("chkClean3d").checked = s.clean3d !== false;
  $("selBaseH").disabled = s.base_shape === "none";
  $("selMat").value = s.material; $("selInfill").value = String(s.infill);
  if (document.activeElement !== $("txtPrice")) $("txtPrice").value = s.price;
  if (changed("themes", S.themes))
    $("selTheme").innerHTML = S.themes.map((t) => `<option value="${t.key}">🎨 ${esc(t.name)}</option>`).join("");
  $("selTheme").value = s.theme;
  if (changed("history", S.history))
    $("selHistory").innerHTML = '<option value="">🕘 最近</option>' + S.history.map((h) => `<option value="${esc(h)}">${esc(h.length > 24 ? h.slice(0, 24) + "…" : h)}</option>`).join("");
  $("selHistory").classList.toggle("hidden", !S.history.length);
  $("selBatch").value = String(s.batch);
  renderAbout();
  if (document.activeElement !== $("rngH")) { $("rngH").value = s.height; $("hVal").textContent = `${s.height} mm`; }
  if (document.activeElement !== $("rngC")) { $("rngC").value = s.colors; $("cVal").textContent = `${s.colors} 色`; }
  $("txtOut").value = s.out;
  const e = S.est, gpu = S.env.gpu;
  $("devHint").textContent = e.device === "cpu"
    ? (s.device === "cpu" ? "CPU：生圖還可以（SD Turbo 一張約 10～20 秒），但混元 3D 在 CPU 上非常慢，貼圖可能要一小時以上；建議選「快速預覽」或 TripoSR"
      : "沒有偵測到可用的 NVIDIA GPU，會用 CPU")
    : `GPU：${gpu || "NVIDIA"}${s.device === "auto" ? "（自動：有 GPU 就用 GPU）" : ""}`;
  const dl = m.cached ? "" : `，第一次另外下載 ${m.gb} GB`;
  $("estText").innerHTML = `預估（${e.device === "cpu" ? "CPU" : "GPU"}${e.tuned ? "，依這台電腦實測修正" : ""}）：概念圖 <b>${fmtTime(e.gen)}</b>${dl} · 轉 3D <b>${fmtTime(e["3d"])}</b>`;
}

function licTag(l) {
  if (!S.settings.commercial) return "";
  return `<span class="tag ${l.level === "yes" ? "ok" : l.level}">${esc(l.label)}</span>`;
}
function renderAbout() {
  const s = S.settings;
  $("aboutTitle").textContent = `${S.app.name} ${S.app.version}`;
  const u = S.update || {};
  if (document.activeElement !== $("txtUpdUrl")) $("txtUpdUrl").value = u.url_set || "";
  $("updStatus").textContent = {
    off: "沒有設定網址：不會連網檢查。之後放上下載頁時，把版本資訊網址填在這裡。",
    checking: "檢查中…",
    latest: `目前 ${u.current} 已是最新版本（最新 ${u.version}）`,
    new: `有新版本 ${u.version}（目前 ${u.current}）${u.notes ? "：" + u.notes : ""}`,
    error: u.msg || "檢查失敗",
  }[u.state] || "";
  $("chkCommercial").checked = !!s.commercial;
  if (changed("regions", S.regions)) $("selRegion").innerHTML = Object.entries(S.regions).map(([k, v]) => `<option value="${k}">${esc(v)}</option>`).join("");
  $("selRegion").value = s.region;
  $("licNote").textContent = s.commercial
    ? "商用模式：每個模型旁邊會標示能不能商用；不可商用、或在你的地區不適用的模型會被停用。"
    : "非商用（個人使用）：只有地區限制會停用模型。要販售成品時請打開商用模式。";
  if (changed("lic", S.licenses)) $("licList").innerHTML = S.licenses.map((l) => `<div class="lic ${l.ok ? "" : "blocked"}">
    <div class="h">${esc(l.name)}<span class="tag ${l.commercial === "yes" ? "ok" : l.commercial}">${esc(l.label)}</span>
      ${l.ok ? "" : `<span class="tag no">⛔ ${esc(l.why)}</span>`}<a href="${esc(l.url)}" target="_blank">${esc(l.license)} ↗</a></div>
    <ul>${l.conditions.map((c) => `<li>${esc(c)}</li>`).join("")}</ul></div>`).join("");
}

function renderWorks() {
  $("workCount").textContent = S.works.length;
  const hit = (w) => !findText || [w.desc, w.subject, w.name].some((x) => (x || "").toLowerCase().includes(findText));
  const list = S.works.filter((w) => (!favOnly || w.fav) && hit(w));
  // 本機、雲端兩份 3D 分開算: 還沒有目前引擎那一份 (選雲端 TRELLIS 時只有本機 3D 的也算)
  const lane = S.settings && S.settings.preset3d === "trellis" ? "cloud" : "local";
  const laneTxt = lane === "cloud" ? "☁ 雲端" : "💻 本機";
  const hasLane = (w) => ((w.lanes3d && w.lanes3d.length) ? w.lanes3d : (w.result && w.src3d ? [w.src3d] : [])).includes(lane);
  const unconv = list.filter((w) => w.images && w.images.length && !hasLane(w) && w.status !== "running" && w.status !== "queued");
  const active3d = S.works.filter((w) => w.status === "running" || w.status === "queued");
  $("batch3dBar").classList.remove("hidden");  // 一律顯示: 沒有要轉的也留著 (停用、寫原因)，不然看起來像功能不見了
  if (unconv.length) {
    $("btnBatchUnconverted").disabled = !S.env.ok;
    $("btnBatchUnconverted").textContent = `🧊 一次轉換未轉列表圖（${unconv.length} 個還沒有${laneTxt} 3D · 可關視窗續跑）`;
  } else if (active3d.length) {
    $("btnBatchUnconverted").disabled = true;
    $("btnBatchUnconverted").textContent = `⏳ 佇列轉換中（剩餘 ${active3d.length} 個 · 可關視窗續跑）`;
  } else {
    $("btnBatchUnconverted").disabled = true;
    $("btnBatchUnconverted").textContent = list.length ? `✓ 列表裡的圖都已經有${laneTxt} 3D` : "🧊 一次轉換未轉列表圖（清單是空的）";
  }
  const data = list.map((w) => [w.id, w.chosen, w.images.length, w.status, w.progress, w.msg, w.desc, !!w.result, w.fav]);
  if (!changed("works", data, selId, favOnly, findText)) return;
  $("works").innerHTML = list.length ? list.map((w) => {
    const img = w.images[w.chosen ?? 0];
    const st = w.status === "running" ? `${w.phase} ${w.progress}% · ${w.msg}` : w.status === "queued" ? `⏳ ${w.msg}`
      : w.result ? "✓ 3D 完成" : w.msg || (w.images.length ? `${w.images.length} 張概念圖` : "");
    return `<div class="work ${w.id === selId ? "sel" : ""}" data-id="${w.id}">
      ${img ? `<img src="${fileUrl(img)}" loading="lazy">` : '<div class="ph">Q</div>'}
      <div class="info"><div class="t">${esc(w.desc || w.subject || w.name)}</div>
        <div class="s ${w.status}">${esc(st)}</div>
        ${w.status === "running" ? `<div class="mini-bar"><i style="width:${w.progress}%"></i></div>` : ""}</div>
      <button class="star ${w.fav ? "on" : ""}" title="${w.fav ? "取消收藏" : "收藏"}">${w.fav ? "★" : "☆"}</button>
      ${w.status !== "running" ? '<button class="link x" title="移除作品">✕</button>' : ""}</div>`;
  }).join("") : `<div class="hint" style="padding:10px">${findText ? "找不到符合的作品" : favOnly ? "還沒有收藏的作品。滑到作品上按 ☆ 收藏。" : "還沒有作品。在右邊寫描述，或按「🎲 隨機一鍵」。"}</div>`;
}

function renderCenter() {
  const w = curWork();
  // 有新的 3D 結果: 自動切到 3D 分頁
  const rk = w && w.result ? w.result.glb_full : "";
  if (w && rk && seen3d[w.id] !== undefined && seen3d[w.id] !== rk) tab = "3d";
  if (w) seen3d[w.id] = rk;
  [...$("segTab").children].forEach((b) => b.classList.toggle("on", b.dataset.t === tab));
  $("segView").classList.toggle("hidden", tab !== "3d" || !!(showBase && w && w.base));  // 底座版只有分色預覽
  $("btnFit").classList.toggle("hidden", tab !== "3d");
  $("btnBaseView").classList.toggle("hidden", !(tab === "3d" && w && w.base));
  $("btnBaseView").classList.toggle("on-base", !!showBase);
  const sfx = w && w.base ? (w.base.suffix || "底座").replace("_", "＋") : "";
  $("btnBaseView").textContent = showBase ? `🧱 含${sfx}（點一下看原版）` : `🧱 原版（點一下看含${sfx}）`;
  [...$("segView").children].forEach((b) => b.classList.toggle("on", b.dataset.v === viewMode));
  $("gallery").classList.toggle("hidden", tab !== "img");
  $("viewer").classList.toggle("hidden", tab !== "3d");
  if (tab === "3d") resize();
  const env = S.env;

  // 概念圖分頁
  if (tab === "img") {
    $("meta").classList.add("hidden");
    const gen = w && w.status === "running" && w.phase === "概念圖";
    if (changed("gallery", w && [w.id, w.images, w.chosen, gen, w.scores, w.from])) {
      const sc = w ? w.scores.filter((x) => x !== null && x !== undefined) : [];
      const top = sc.length ? Math.max(...sc) : null;
      const items = w ? w.images.map((p, i) => {
        const v = w.scores[i], notes = (w.notes[i] || []).join("、");
        const cls = v >= 80 ? "good" : v >= 55 ? "mid" : "bad";
        return `<div class="cand ${i === w.chosen ? "sel" : ""}" data-i="${i}">
        <img src="${fileUrl(p)}"><span class="badge">${i === w.chosen ? "✓ 要轉 3D 的這張" : "#" + (i + 1)}</span>
        ${v !== null && v !== undefined ? `<span class="score ${cls}" title="${esc(notes || "主體完整、置中、單一角色")}">適合度 ${v}${notes ? " · " + esc(notes) : ""}</span>` : ""}
        ${v === top && sc.length > 1 && sc.some((x) => x < top) ? '<span class="best">★ 最適合</span>' : ""}
        ${w.from[i] ? `<span class="from" title="以 ${esc(w.from[i])} 為基礎變化">🔀 變化圖</span>` : ""}
        <button class="vary" title="保留這張的樣子，改細節再產生幾張">🔀 變化</button>
        <button class="zoom" title="放大">🔍</button></div>`;
      }) : [];
      if (gen) items.push('<div class="cand pending"><div class="spinner"></div></div>');
      $("gallery").innerHTML = items.join("");
    }
    if (!w) {
      if (env.busy) setEmpty("正在準備 Python 環境…", env.label || "檢查套件中…", true);
      else if (!env.ok) setEmpty("Python 環境還沒準備好", `${env.label}（右下角「環境設定」）`);
      else setEmpty("來做一隻 Q 版角色吧", "在右邊寫角色描述（中文可以），或直接按「🎲 隨機一鍵」。產生的概念圖會顯示在這裡，選一張轉成可列印的 3D 模型。");
    } else if (!w.images.length && w.status === "running") setEmpty("產生概念圖中…", w.detail || w.msg, true);
    else if (!w.images.length) setEmpty("這個作品沒有概念圖", w.msg || "按「再產生幾張」");
    else hideEmpty();
    const g = w && w.gen;
    $("prompt").classList.toggle("hidden", !g);
    if (g && changed("prompt", w.id, g))
      $("prompt").innerHTML = `<b>提示詞</b>${g.tokens ? ` <span class="${g.tokens > g.token_limit ? "warn" : "muted"}">${g.tokens}/${g.token_limit} token</span>` : ""}　${esc(g.prompt)}<br>`
        + (g.dropped && g.dropped.length ? `<span class="warn">⚠ 太長，省略了：${esc(g.dropped.join("、"))}</span><br>` : "")
        + (g.tokens > g.token_limit ? `<span class="warn">⚠ 角色描述超過模型上限，後面的字被忽略了，請寫短一點</span><br>` : "")
        + `<b>模型</b> ${esc(g.model)} · ${g.steps} 步 · ${g.size}px · seed ${g.seed} · ${g.device === "cpu" ? "CPU" : "GPU"} · ${g.sec} 秒`;
    return;
  }
  // 3D 分頁
  $("prompt").classList.add("hidden");
  showModel(w);
  const r = w && w.result;
  if (!w) setEmpty("還沒有作品", "先產生概念圖");
  else if (w.status === "running" && (w.phase === "3D" || w.phase === "雲端 3D" || w.phase === "雲端預檢" || w.phase === "整理") && !model) setEmpty("轉成 3D 中…", "完成後會顯示在這裡（可以先看概念圖分頁）", true);
  else if (!r) setEmpty("這個作品還沒轉成 3D", w.images.length ? "在概念圖分頁選一張，按右下角「選中的圖轉 3D」" : "先產生概念圖");
  else if (model) hideEmpty();
  else setEmpty("載入 3D 模型中…", "", true);
  $("meta").classList.toggle("hidden", !r);
  const useBase = showBase && w && w.base;
  if (r && changed("meta", w.id, r, w.estimate, w.base, useBase)) {
    const e = useBase ? w.estimate_base || w.estimate : w.estimate;
    const estTxt = e ? `⚖ 約 ${e.grams} g · ${e.material} 材料費約 ${e.cost} 元` : "";
    const estTip = e ? `體積 ${e.volume_cm3} cm³、表面積 ${e.area_cm2} cm²、填充 ${Math.round(e.infill * 100)}%\n`
      + e.colors.map((c, i) => `槽位 ${i + 1} ${c.color}：約 ${c.grams} g`).join("\n")
      + "\n粗估：不含支撐、換色清料；實際以切片軟體為準" : "";
    const sz = (useBase ? w.base.size_mm : r.size_mm) || [];
    $("meta").innerHTML = `<span class="chip">📐 ${sz.map((x) => x.toFixed(0)).join(" × ")} mm</span>
      <span class="chip">${(r.faces / 1000).toFixed(0)}k 面 · ${r.watertight ? "✓ 水密" : "⚠ 不水密"}</span>
      <span class="chip">${(r.palette || []).map((c) => `<i class="sw" style="background:${c}"></i>`).join("")}</span>
      ${estTxt ? `<span class="chip est" title="${esc(estTip)}">${estTxt}</span>` : ""}
      <span class="grow"></span>
      <button class="btn btn-ghost" data-base="1" title="依右邊「底座形狀 / 厚度 / 掛環」加工，另存新檔">🧱 ${w.base ? "重新加工" : "加底座 / 掛環"}</button>
      <button class="btn btn-ghost" data-export="1" title="概念圖 + STL + 3MF + 提示詞 + CREDITS.txt">📦 匯出作品包</button>
      <button class="btn btn-ghost" data-open="${esc(r["3mf"])}">📂 開啟資料夾</button>`;
  }
}

function renderBusy() {
  const running = S.works.filter((x) => x.status === "running");
  const cur = curWork();
  const w = (cur && cur.status === "running") ? cur : running[0];
  const other = running.find((x) => w && x.id !== w.id);
  $("busy").classList.toggle("hidden", !w);
  if (!w) return;
  const pMap = { "3D": "本機轉 3D", "雲端 3D": "雲端轉 3D", "雲端預檢": "雲端轉 3D", "整理": "轉成 3D", "底座": "加底座", "本機精繪": "本機精繪", "雲端精繪": "雲端精繪" };
  $("busyTitle").textContent = `${pMap[w.phase] || "產生概念圖"} · ${w.progress}% · ${w.msg}`;
  $("busyBar").style.width = `${w.progress}%`;
  const parTxt = other ? `⚡ 同步並行：【${(other.desc || other.name).slice(0, 16)}】${other.phase} ${other.progress}%` : "";
  $("busyDetail").textContent = [w.detail || "", parTxt].filter(Boolean).join(" ｜ ");
  $("busyTime").textContent = `這一步 ${fmtClock(w.step_elapsed)} · 總共 ${fmtClock(w.elapsed)}`;
  const a = actText(w);
  $("busyAct").textContent = a.text;
  $("busyAct").classList.toggle("warn", a.warn);
}

function renderFoot() {
  const ok = S.env.ok && S.job !== "install", w = curWork();
  const wBusy = w && (w.status === "running" || w.status === "queued");
  $("btnStop").classList.toggle("hidden", S.job !== "run" && S.cloud_job !== "run");
  ["btnGo3d", "btnGen", "btnLucky", "btnBatch"].forEach((id) => { $(id).disabled = !ok; });
  ["btnMake3d", "btnMore"].forEach((id) => { $(id).disabled = !ok || wBusy; });
  $("btnToImage").classList.toggle("hidden", window.parent === window || !(w && w.images.length));
  $("btnGo3d").textContent = S.job === "run"
    ? "✨ 一鍵生成（排入本機佇列）"
    : (S.cloud_job === "run" ? "⚡ 立即本機生圖（與雲端 3D 並行！）" : "✨ 一鍵生成 Q 版 3D");
  $("workBtns").classList.toggle("hidden", !(w && w.images.length));
  if (w) {
    $("btnMake3d").textContent = w.result ? `重新轉 3D（#${(w.chosen ?? 0) + 1}）` : `選中的圖轉 3D（#${(w.chosen ?? 0) + 1}）`;
    $("btnMore").textContent = `再產生 ${S.settings.count} 張`;
  }
}

function renderStatus() {
  const e = S.env;
  $("envDot").classList.toggle("ok", !!e.ok);
  $("envLabel").textContent = e.label;
  $("gpuLabel").textContent = e.gpu ? `GPU：${e.gpu}` : "沒有 NVIDIA GPU（用 CPU）";
  $("txtVenv").value = e.venv || "";
  const up = S.update || {};
  $("btnUpdate").classList.toggle("hidden", up.state !== "new");
  if (up.state === "new") { $("btnUpdate").textContent = `🔔 有新版本 ${up.version}`; $("btnUpdate").title = up.notes || "點一下開啟下載頁"; }
  const qParts = [];
  if (S.queue) qParts.push(`本機佇列 ${S.queue}`);
  if (S.cloud_queue) qParts.push(`雲端佇列 ${S.cloud_queue}`);
  $("queueLabel").textContent = qParts.length ? `⏳ ${qParts.join(" · ")}` : "";
}

function renderAll() {
  if (!S) return;
  if (!selId || !S.works.some((w) => w.id === selId)) selId = S.works.length ? S.works[0].id : null;
  renderSettings(); renderWorks(); renderCenter(); renderBusy(); renderFoot(); renderStatus(); descHint(); renderSetup();
  const w = curWork(), err = w && w.status === "error";
  $("errBox").classList.toggle("hidden", !err);
  if (err) { $("errMsg").textContent = w.msg; $("errFix").textContent = w.fix ? `建議：${w.fix}` : ""; }
}

async function poll() {
  try {
    const st = await getState(logTotal, selId);
    if (st.log && st.log.length) {
      const el = $("log"), atEnd = el.scrollTop + el.clientHeight >= el.scrollHeight - 30;
      el.textContent += st.log.join("\n") + "\n";
      if (el.textContent.length > 400000) el.textContent = el.textContent.slice(-300000);
      if (atEnd) el.scrollTop = el.scrollHeight;
    }
    logTotal = st.log_total;
    S = st;
    renderAll();
  } catch (e) { console.warn("更新畫面失敗（後端重啟中，或畫面程式出錯）", e); }
}
setInterval(poll, 1000);
poll();
document.addEventListener("keydown", (e) => { if (e.key === "Escape") $("lightbox").classList.add("hidden"); });
if (location.hash === "#about") $("aboutModal").classList.remove("hidden");

// 主視窗縮小 -> 後端在右下角開小進度條; 還原 -> 關掉
document.addEventListener("visibilitychange", () => setWindowVisible(!document.hidden).catch(() => {}));
// 工作做完時 Python 主動通知 (不用等下一次輪詢)
onJobDone((d) => {
  if (d.status === "done") toast(`✓ ${d.name}：${{ "概念圖": "概念圖完成", "3D": "3D 模型完成", "雲端 3D": "雲端 3D 模型完成", "底座": "加工完成" }[d.phase] || "完成"}`);
  else if (d.status === "blocked") toast("TRELLIS 雲端現在不能用（額度或 Token），這次沒有轉", 4500);
  else if (d.status === "error") toast(`✗ ${d.name}：失敗，原因顯示在畫面上方`, 4500);
  poll();
});
