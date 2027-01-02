// Chibi3D Studio — 「✨ 超精緻 3D」分頁前端邏輯
// 串接 Nano Banana / FLUX 雲端超精緻 3D 渲染圖 + 一鍵平面轉 3D 列印模型 (STL / 多色 3MF)
import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";

import {
  getState, saveSettings, randomCharacter, chooseImage, makeModel, convertUnconvertedWorks, addBase, stopAll,
  toggleFavorite, removeWork, exportWork, exportBlend, openBlend, chooseBlender, blenderTask, openFolder, openUrl, setWindowVisible, onJobDone,
  saveHfToken, saveGeminiKey, saveMetaKey, cloudGenerate, cloudGenerateBatch, convert2dImage, buildAntigravityPrompt, importInboxImage,
  checkTrellisStatus, getWorkDetails, cancelQueued, queueToFront, dismissError, setView3d, reconvertColors, recolor3d, revert3d, reoutput3d,
  mixerRecent, openMixerFile, clearMixerRecent,
  renameWork, undoRemove, printCheck, listBackups, restoreBackup, storageUsage, cleanStorage, saveScreenshot,
  setAfterQueue, cancelAfterQueue, setNote, batchWorks, makePortfolio,
} from "./api.js";
import { askChoice, askConfirm, askText } from "./dialog.js";
import { attachZoom } from "./zoompan.js";

const $ = (id) => document.getElementById(id);
/** 引擎卡片右上角的 ☁ 雲端 / 💻 本機圖示 */
const laneIco = (cloud) => `<span class="lane-ico${cloud ? " cloud" : ""}" title="${cloud ? "在雲端跑：要網路，不佔用這台電腦的顯示卡" : "在這台電腦跑：免費、不限次數"}">${cloud ? "☁" : "💻"}</span>`;
const fileUrl = (p) => "/file?path=" + encodeURIComponent(p);
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const fmtClock = (s) => { s = Math.max(0, s | 0); return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`; };
const fmtTime = (sec) => (sec >= 90 ? `${(sec / 60).toFixed(1).replace(".0", "")} 分鐘` : `${Math.round(sec)} 秒`);

let S = null;
let selId = null;
let uiMode = "gen";          // "gen" = 描述生超精緻3D / "2d" = 平面圖轉3D
let centerTab = "img";       // "img" = 圖片 / "3d" = 360° 3D 模型
let viewMode = "full";       // "full" / "ams" / "clay" (未上色) / "wire"
let showBase = true;
let cloudStyle = "scale";
const ENGINE_KEY = "chibi3d.engine2d";
let cloudEngine = "antigravity";
try { cloudEngine = localStorage.getItem(ENGINE_KEY) || cloudEngine; } catch (e) { /* 無痕模式 */ }
let autoEngine = false;  // 目前的引擎是程式代選的 (想用的不能用): 狀況變了要重選, 也不要記成使用者的選擇
let preset3d = "ultra";
let restyle2d = false;

let refGenFile = null;       // { name, data, preview }
let upload2dFile = null;     // { name, data, preview }
let loadedKey = "";
let logTotal = 0;
let logLines = [];
const memo = {};
const seen3d = {};

function changed(name, ...data) {
  const k = JSON.stringify(data);
  if (memo[name] === k) return false;
  memo[name] = k;
  return true;
}

function toast(msg, ms = 3200) {
  const t = $("toast");
  t.textContent = msg;
  t.classList.remove("hidden");
  clearTimeout(toast.h);
  toast.h = setTimeout(() => t.classList.add("hidden"), ms);
}

function act(promise, okMsg) {
  return promise.then((r) => {
    if (okMsg) {
      const m = typeof okMsg === "function" ? okMsg(r) : okMsg;
      toast(m, 3500);
      if (/排入|佇列|開始/.test(m || "")) sfx("pop"); else sfx("tick", true);  // 排進佇列「啵」, 其他小聲「滴」
    }
    poll();
    return r;
  }).catch((e) => {
    toast(e.message || String(e), 5000);
    sfx("error");
    poll();
  });
}

const curWork = () => (S && S.works.find((w) => w.id === selId)) || null;

// ================================================================ Three.js 360° 3D 檢視器
const host = $("viewer");
const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.toneMapping = THREE.NoToneMapping;
host.appendChild(renderer.domElement);

const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(32, 1, 1, 5000);
camera.position.set(160, 120, 200);
const controls = new OrbitControls(camera, renderer.domElement);
controls.enableDamping = true;
controls.dampingFactor = 0.08;
controls.target.set(0, 30, 0);

// 中性平衡棚光 (正面總亮度 ≈ 1.0，不沖淡原圖飽和度，背面保留立體輪廓)
// three.js r155 起燈光是物理單位 (漫射會除以 π): 乘回 π, 正面受光處才會等於模型存的顏色
const LIGHT = Math.PI;
scene.add(new THREE.HemisphereLight(0xffffff, 0x8a95ad, 0.58 * LIGHT));
const keyL = new THREE.DirectionalLight(0xffffff, 0.58 * LIGHT);
keyL.position.set(150, 240, 220);
scene.add(keyL);
const fillL = new THREE.DirectionalLight(0xffffff, 0.24 * LIGHT);
fillL.position.set(-200, 120, -150);
scene.add(fillL);
const rimL = new THREE.DirectionalLight(0xf8fafc, 0.20 * LIGHT);
rimL.position.set(0, 160, -240);
scene.add(rimL);
const grid = new THREE.GridHelper(180, 18, 0x9d4b79, 0x232c47);
scene.add(grid);

let model = null, modelBox = null;
const loader = new GLTFLoader();

function fitView(animate = true) {
  if (!modelBox) return;
  const size = modelBox.getSize(new THREE.Vector3()), c = modelBox.getCenter(new THREE.Vector3());
  const dir = new THREE.Vector3(0.35, 0.25, 1).normalize();
  const vf = THREE.MathUtils.degToRad(camera.fov) / 2;
  const dist = (Math.max(size.y, size.x / (camera.aspect || 1)) / 2) / Math.tan(vf) * 1.25 + size.z / 2;
  const to = c.clone().add(dir.multiplyScalar(dist));
  if (!animate) { camera.position.copy(to); controls.target.copy(c); return; }
  const from = camera.position.clone(), tFrom = controls.target.clone(), t0 = performance.now();
  const step = (now) => {
    const k = Math.min(1, (now - t0) / 420), e = 1 - Math.pow(1 - k, 3);
    camera.position.lerpVectors(from, to, e);
    controls.target.lerpVectors(tFrom, c, e);
    if (k < 1) requestAnimationFrame(step);
  };
  requestAnimationFrame(step);
}

function resize() {
  const w = host.clientWidth, h = host.clientHeight;
  if (!w || !h) return;
  camera.aspect = w / h;
  camera.updateProjectionMatrix();
  renderer.setSize(w, h, false);
}
new ResizeObserver(resize).observe(host);
(function anim() {
  requestAnimationFrame(anim);
  if (!host.classList.contains("hidden")) {
    controls.update();
    renderer.render(scene, camera);
  }
})();

function setEmpty(title, sub, loading = false) {
  const el = $("empty");
  el.classList.remove("hidden");
  el.classList.toggle("loading", loading);
  el.querySelector(".empty-title").textContent = title;
  el.querySelector(".empty-sub").textContent = sub;
}
function hideEmpty() { $("empty").classList.add("hidden"); }

const srgbToLinear = (c) => (c <= 0.04045 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4));

function convertGeoColorsToLinear(geo) {
  // trimesh 輸出的 GLB COLOR_0 存的是 sRGB 8-bit 數值，但 glTF 2.0 規範與 Three.js 會直接把它當作 Linear-sRGB 再套一次 gamma，導致顏色整整被沖淡發白！這裡還原成真正的線性色值。
  const col = geo.attributes.color;
  if (!col || col.userData?._linearFixed) return;
  const n = col.count, itemSize = col.itemSize || 3;
  const out = new Float32Array(n * 3);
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
        model.add(new THREE.Mesh(geo, new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.68, metalness: 0.0 })));
      }
    });
    model.rotation.x = -Math.PI / 2;
    scene.add(model);
    model.updateMatrixWorld(true);
    const b0 = new THREE.Box3().setFromObject(model, true), c0 = b0.getCenter(new THREE.Vector3());
    model.position.set(-c0.x, -b0.min.y, -c0.z);
    model.updateMatrixWorld(true);
    modelBox = new THREE.Box3().setFromObject(model, true);
    resize();
    if (first) fitView(false);
    else fitView(true);
    if (ed.active) edInit();  // 編輯中換成新載入的分色模型
  });
}

// ================================================================ 檔案拖放與讀取工具
function readFileData(file) {
  return new Promise((resolve, reject) => {
    if (!file || !/^image\//i.test(file.type)) {
      reject(new Error("請選擇 PNG、JPG 或 WebP 圖片檔案"));
      return;
    }
    const fr = new FileReader();
    fr.onload = () => {
      const dataUrl = String(fr.result || "");
      resolve({ name: file.name, preview: dataUrl, data: dataUrl.split(",")[1] || "" });
    };
    fr.onerror = () => reject(new Error("讀取圖片失敗"));
    fr.readAsDataURL(file);
  });
}

function bindDropzone(dzEl, inputEl, onLoaded) {
  dzEl.addEventListener("click", (e) => {
    if (e.target.closest(".dz-clear")) return;
    inputEl.click();
  });
  inputEl.addEventListener("change", async () => {
    if (!inputEl.files || !inputEl.files[0]) return;
    try { onLoaded(await readFileData(inputEl.files[0])); } catch (err) { toast(err.message); }
    inputEl.value = "";
  });
  dzEl.addEventListener("dragover", (e) => { e.preventDefault(); dzEl.classList.add("drag"); });
  dzEl.addEventListener("dragleave", () => dzEl.classList.remove("drag"));
  dzEl.addEventListener("drop", async (e) => {
    e.preventDefault();
    dzEl.classList.remove("drag");
    const f = e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0];
    if (!f) return;
    try { onLoaded(await readFileData(f)); } catch (err) { toast(err.message); }
  });
}

bindDropzone($("dzRefGen"), $("fileRefGen"), (info) => {
  refGenFile = info;
  $("imgRefGen").src = info.preview;
  $("lblRefGen").textContent = `參考圖：${info.name}`;
  $("dzRefGenEmpty").classList.add("hidden");
  $("dzRefGenPreview").classList.remove("hidden");
});
$("btnClearRefGen").onclick = (e) => {
  e.stopPropagation();
  refGenFile = null;
  $("dzRefGenEmpty").classList.remove("hidden");
  $("dzRefGenPreview").classList.add("hidden");
};

bindDropzone($("dz2d"), $("file2d"), (info) => {
  upload2dFile = info;
  $("img2d").src = info.preview;
  $("lbl2d").textContent = info.name;
  $("dz2dEmpty").classList.add("hidden");
  $("dz2dPreview").classList.remove("hidden");
});
$("btnClear2d").onclick = (e) => {
  e.stopPropagation();
  upload2dFile = null;
  $("dz2dEmpty").classList.remove("hidden");
  $("dz2dPreview").classList.add("hidden");
};

// ================================================================ 模式切換與按鈕更新
function updateModeUI() {
  const isGen = uiMode === "gen";
  $("modeBtnGen").classList.toggle("on", isGen);
  $("modeBtn2d").classList.toggle("on", !isGen);
  $("paneGen").classList.toggle("hidden", !isGen);
  $("pane2d").classList.toggle("hidden", isGen);

  const needCloud = isGen || restyle2d;
  $("secStyle").classList.toggle("hidden", !needCloud);
  $("genExtraOpts").classList.toggle("hidden", !isGen);
  $("secCloudEngine").classList.toggle("hidden", !needCloud);
  $("box2dNote").classList.toggle("hidden", isGen || !restyle2d);

  updateActionButtons();
}

function isLocalGenEngine(key = cloudEngine) {
  const e = (S && S.cloud_engines || []).find((x) => x.key === key);
  return e ? e.provider === "local" : key === "sana-local";
}

function isCloud3dPreset(key = preset3d) {
  return key === "trellis";
}

function is3dPhase(ph) {
  return ph === "3D" || ph === "雲端 3D" || ph === "雲端預檢" || ph === "整理";
}

function updateActionButtons() {
  const runningLocal = !!(S && S.job === "run");
  const runningCloud = !!(S && S.cloud_job === "run");
  const genUsesLocal = isLocalGenEngine(cloudEngine);
  const p3UsesCloud = isCloud3dPreset(preset3d);
  const genLaneBusy = genUsesLocal ? runningLocal : runningCloud;
  const genOtherBusy = genUsesLocal ? runningCloud : runningLocal;
  const p3LaneBusy = p3UsesCloud ? runningCloud : runningLocal;
  const p3OtherBusy = p3UsesCloud ? runningLocal : runningCloud;
  const btnMain = $("btnOneClick");
  const btnSub = $("btnImgOnly");

  // 本機 GPU 軌（本機 1024px 生圖 / 本機混元 3D）與雲端軌（雲端生圖 / TRELLIS 雲端 3D）完全獨立對稱並行！
  btnMain.classList.remove("stop");
  if (uiMode === "gen") {
    const nImg = Math.max(1, Math.min(12, parseInt($("selCloudCount").value, 10) || 1));
    if (!genLaneBusy && genOtherBusy) {
      btnMain.textContent = genUsesLocal
        ? "⚡ 立即本機生圖 ＋ 自動接續轉 3D（與雲端並行！）"
        : "⚡ 立即雲端生圖 ＋ 自動接續轉 3D（與本機並行！）";
      btnSub.textContent = `🖼 只產生 ${nImg} 張平面圖，不轉 3D（${genUsesLocal ? "本機" : "雲端"}，可與另一軌並行）`;
    } else if (genLaneBusy) {
      btnMain.textContent = "➕ 排入超精緻生圖 ＋ 自動轉 3D 佇列";
      btnSub.textContent = `➕ 只產生 ${nImg} 張平面圖，不轉 3D（排入${genUsesLocal ? "本機" : "雲端"}佇列）`;
    } else {
      btnMain.textContent = "🚀 一鍵：超精緻 3D 圖 ＋ 轉 3D 模型";
      btnSub.textContent = `🖼 只產生 ${nImg} 張平面圖，不轉 3D（${genUsesLocal ? "本機 1024px 免費" : "雲端約 8～15 秒"}）`;
    }
    btnSub.classList.remove("hidden");
  } else if (restyle2d) {
    btnMain.textContent = (!genLaneBusy && genOtherBusy)
      ? "⚡ 立即立體化重繪 ＋ 接續轉 3D"
      : (genLaneBusy ? "➕ 排入立體化重繪 ＋ 轉 3D 佇列" : "🚀 一鍵：立體化重繪 ＋ 轉 3D 模型");
    btnSub.classList.remove("hidden");
    btnSub.textContent = "🪄 只立體化重繪成超精緻 3D 公仔圖";
  } else {
    if (!p3LaneBusy && p3OtherBusy) {
      btnMain.textContent = p3UsesCloud
        ? "⚡ 立即雲端 TRELLIS 轉 3D（與本機生圖同步並行！）"
        : "⚡ 立即本機 GPU 轉 3D（與雲端生圖同步並行！）";
    } else if (p3LaneBusy) {
      btnMain.textContent = p3UsesCloud ? "➕ 把這張平面圖加入雲端 3D 佇列" : "➕ 把這張平面圖加入本機 3D 佇列";
    } else {
      btnMain.textContent = "🚀 一鍵：平面圖片直接轉 3D 列印模型";
    }
    btnSub.classList.add("hidden");
  }

  const stopRow = $("stopRow"), bStopC = $("btnStopCloud"), bStop3 = $("btnStop3d");
  if (stopRow && bStopC && bStop3) {
    stopRow.classList.toggle("hidden", !(runningLocal || runningCloud));
    bStopC.classList.toggle("hidden", !runningCloud);
    bStop3.classList.toggle("hidden", !runningLocal);
    if (runningCloud) {
      const cq = S.cloud_queue || 0;
      const cName = is3dPhase(S.cloud_phase) ? "雲端 3D" : "雲端生圖";
      bStopC.textContent = cq > 0 ? `⏹ 停${cName}（+${cq}）` : `⏹ 停${cName}`;
    }
    if (runningLocal) {
      const lq = S.queue || 0;
      const lName = (S.local_phase === "本機精繪" || S.local_phase === "概念圖") ? "本機生圖" : "本機 3D";
      bStop3.textContent = lq > 0 ? `⏹ 停${lName}（+${lq}）` : `⏹ 停${lName}`;
    }
  }
}

$("modeBtnGen").onclick = () => { uiMode = "gen"; updateModeUI(); };
$("modeBtn2d").onclick = () => { uiMode = "2d"; updateModeUI(); };

$("restyleCards").querySelectorAll(".card").forEach((c) => {
  c.onclick = () => {
    restyle2d = c.dataset.restyle === "1";
    $("restyleCards").querySelectorAll(".card").forEach((x) => x.classList.toggle("sel", x === c));
    if (restyle2d && cloudEngine === "flux-hf") { cloudEngine = "nano-banana"; autoEngine = false; }
    renderRightOptions();
    updateModeUI();
  };
});

// ================================================================ 觸發執行動作
async function runPrimaryAction(then3dFlag = true) {
  if (uiMode === "gen") {
    const desc = $("txtDesc").value.trim();
    const count = Math.max(1, Math.min(12, parseInt($("selCloudCount").value, 10) || 1));
    const for3d = $("selBgMode").value === "3d";
    const srcTag = isLocalGenEngine(cloudEngine) ? "本機 1024px " : "雲端";
    const wid = await act(
      cloudGenerate(desc, {
        style: cloudStyle,
        engine: cloudEngine,
        count,
        for3d,
        then3d: then3dFlag,
        preset3d,
        refName: refGenFile ? refGenFile.name : "",
        refData: refGenFile ? refGenFile.data : "",
      }),
      then3dFlag ? `已排入：${srcTag}超精緻生圖 ＋ 自動轉 3D 模型` : `已開始繪製${srcTag}超精緻 3D 渲染圖`
    );
    if (wid) { selId = wid; centerTab = "img"; renderCenter(); }
  } else {
    if (!upload2dFile) {
      toast("請先拖入或點選一張平面圖片！");
      $("file2d").click();
      return;
    }
    const note = $("txt2dNote").value.trim();
    const wid = await act(
      convert2dImage(upload2dFile.name, upload2dFile.data, {
        restyle: restyle2d,
        style: cloudStyle,
        engine: cloudEngine,
        desc: note,
        preset3d,
        then3d: then3dFlag,
      }),
      restyle2d
        ? (then3dFlag ? "已排入：雲端立體化重繪 ＋ 自動轉 3D 模型" : "已開始雲端立體化重繪")
        : "已開始將平面圖片轉成 3D 模型"
    );
    if (wid) { selId = wid; centerTab = "img"; renderCenter(); }
  }
}

$("btnOneClick").onclick = () => runPrimaryAction(true);
$("btnImgOnly").onclick = () => runPrimaryAction(false);
$("btnStopCloud").onclick = () => act(stopAll("cloud"), "已停止雲端工作佇列");
$("btnStop3d").onclick = () => act(stopAll("local"), "已停止本機 GPU 工作佇列");

async function runBatchCloudGen(then3dFlag = false) {
  const raw = $("txtDesc").value.trim();
  const lines = raw ? raw.split(/\r?\n/).map((x) => x.trim()).filter(Boolean) : [];
  const promptsList = lines.length >= 2 ? lines : [];
  const randomCount = Math.max(1, Math.min(30, parseInt($("selBatchCloudCount").value, 10) || 5));
  const for3d = $("selBgMode").value === "3d";
  const srcTag = isLocalGenEngine(cloudEngine) ? "本機 1024px" : "雲端";
  const r = await act(
    cloudGenerateBatch({
      promptsList,
      randomCount,
      style: cloudStyle,
      engine: cloudEngine,
      for3d,
      then3d: then3dFlag,
      preset3d,
    }),
    (res) => res
      ? `🎨 已一次排入 ${res.queued} 張${srcTag}超精緻生圖${then3dFlag ? "（每畫完一張自動分流接續轉 3D！）" : "（可與另一軌的 3D 同步並行！）"}`
      : ""
  );
  if (r && r.ids && r.ids.length) {
    selId = r.ids[0];
    centerTab = "img";
    renderWorks();
    renderCenter();
  }
}
$("btnBatchImgsOnly").onclick = () => runBatchCloudGen(false);
$("btnBatchImgsAnd3d").onclick = () => runBatchCloudGen(true);

// ================================================================ 右欄控制項與金鑰
$("btnRandom").onclick = async () => {
  try {
    const r = await randomCharacter();
    $("txtDesc").value = r.zh;
  } catch (e) { toast(e.message); }
};
$("selHistory").onchange = () => {
  if ($("selHistory").value) {
    $("txtDesc").value = $("selHistory").value;
    $("selHistory").value = "";
  }
};

$("btnSaveGemini").onclick = () => {
  const k = $("txtGeminiKey").value.trim();
  act(saveGeminiKey(k), k ? "✓ 已儲存 Google Gemini API Key" : "已清除 Gemini API Key").then(() => {
    $("txtGeminiKey").value = "";
  });
};
$("lnkGetGeminiKey").onclick = (e) => {
  e.preventDefault();
  openUrl("https://aistudio.google.com/apikey").catch(() => {});
};
$("btnSaveMeta").onclick = () => {
  const k = $("txtMetaKey").value.trim();
  act(saveMetaKey(k), k ? "✓ 已儲存 Meta Model API 金鑰（Muse Image 2 可以用了）" : "已清除 Meta 金鑰").then(() => {
    $("txtMetaKey").value = "";
  });
};
$("lnkGetMetaKey").onclick = (e) => {
  e.preventDefault();
  openUrl("https://dev.meta.ai/").catch(() => {});
};
$("btnSaveHf").onclick = () => {
  const k = $("txtHfKey").value.trim();
  act(saveHfToken(k), k ? "✓ 已儲存 Hugging Face Token" : "已清除 Hugging Face Token").then(() => {
    $("txtHfKey").value = "";
    if (preset3d === "trellis") refreshTrellisStatus(true);
  });
};

let _trellisChecking = false;
let _trellisLastT = 0;
let _trellisStatus = null; // null | { loading: true } | { ok, msg, fix }

function renderTrellisInlineStatus() {
  const el = document.getElementById("trellisInlineStatus");
  if (!el) return;
  // 沒選 TRELLIS 也要先講不能用 (額度、Token: 本機就知道, 不連網); 可以用就不顯示
  const picked = preset3d === "trellis", block = S && S.trellis_block;
  el.classList.toggle("hidden", !picked && !block);
  if (!picked && !block) return;
  if (!picked || (block && (!_trellisStatus || _trellisStatus.loading))) {
    el.style.background = "rgba(248,113,113,.12)";
    el.style.border = "1px solid rgba(248,113,113,.38)";
    el.style.color = "#fca5a5";
    el.innerHTML = `<b>✕ ${esc(block.msg)}</b>`;
    return;
  }
  if (!_trellisStatus || _trellisStatus.loading) {
    el.style.background = "rgba(148,163,184,.12)";
    el.style.border = "1px solid rgba(148,163,184,.28)";
    el.style.color = "var(--muted)";
    el.innerHTML = `<span>⏳ 正在預檢 Hugging Face TRELLIS 雲端狀態（不扣額度）…</span>`;
    return;
  }
  const r = _trellisStatus;
  if (r.ok) {
    el.style.background = "rgba(52,211,153,.12)";
    el.style.border = "1px solid rgba(52,211,153,.35)";
    el.style.color = "#6ee7b7";
    el.innerHTML = `<div style="display:flex;align-items:center;justify-content:space-between;gap:6px">`
      + `<b>● ${esc(r.msg)}</b>`
      + `<button type="button" data-recheck="1" class="link" style="font-size:11px;padding:0 4px;flex:none">🔄 重檢</button></div>`
      + `<div style="color:var(--muted);margin-top:2px">每次轉 3D 前會自動先預檢，不可用會立刻中止不浪費等待時間（註：HF 未提供剩餘免費秒數查詢）</div>`;
  } else {
    el.style.background = "rgba(248,113,113,.12)";
    el.style.border = "1px solid rgba(248,113,113,.38)";
    el.style.color = "#fca5a5";
    el.innerHTML = `<div style="display:flex;align-items:center;justify-content:space-between;gap:6px">`
      + `<b>✕ ${esc(r.msg)}</b>`
      + `<button type="button" data-recheck="1" class="link" style="font-size:11px;padding:0 4px;flex:none">🔄 重檢</button></div>`
      + (r.fix ? `<div style="color:var(--muted);margin-top:2px">${esc(r.fix)}</div>` : "");
  }
  const btn = el.querySelector("[data-recheck]");
  if (btn) btn.onclick = (e) => { e.stopPropagation(); refreshTrellisStatus(true); };
}

async function refreshTrellisStatus(force = false) {
  if (preset3d !== "trellis") return;
  if (_trellisChecking || (!force && Date.now() - _trellisLastT < 25000 && _trellisStatus && !_trellisStatus.loading)) {
    renderTrellisInlineStatus();
    return;
  }
  _trellisChecking = true;
  _trellisStatus = { loading: true };
  renderTrellisInlineStatus();
  try {
    _trellisStatus = await checkTrellisStatus();
    _trellisLastT = Date.now();
  } catch (e) {
    _trellisStatus = { ok: false, msg: "檢查失敗：" + (e.message || e), fix: "" };
  } finally {
    _trellisChecking = false;
    renderTrellisInlineStatus();
  }
}

$("btnCopyAgPrompt").onclick = async () => {
  try {
    const desc = $("txtDesc").value.trim();
    const for3d = $("selBgMode").value === "3d";
    const r = await buildAntigravityPrompt(desc, { style: cloudStyle, for3d });
    await navigator.clipboard.writeText(r.prompt);
    toast("✓ 已複製完整 Prompt！請直接貼到 Antigravity 對話框，畫完按右邊「📥 收取剛生好的圖轉 3D」", 5000);
  } catch (e) { toast(e.message || "複製失敗"); }
};

$("btnImportInbox").onclick = async () => {
  const wid = await act(importInboxImage(preset3d, true), "✓ 已收取 Antigravity 最新圖並開始轉成 3D 模型");
  if (wid) { selId = wid; centerTab = "img"; renderCenter(); }
};

$("rngHeight").oninput = () => { $("lblHeight").textContent = $("rngHeight").value + " mm"; };
$("rngHeight").onchange = () => saveSettings({ height: parseFloat($("rngHeight").value) });
$("rngColors").oninput = () => { $("lblColors").textContent = $("rngColors").value + " 色"; };
$("rngColors").onchange = () => saveSettings({ colors: parseInt($("rngColors").value, 10) });
$("selBaseShape").onchange = () => saveSettings({ base_shape: $("selBaseShape").value });
$("chkLoop").onchange = () => saveSettings({ loop: $("chkLoop").checked });
$("chkMix").onchange = () => {
  const on = $("chkMix").checked;
  const ch = { mix: on };
  const n = parseInt($("rngColors").value, 10);
  if (!on && n > 8) ch.colors = 8;  // 關掉混色: 分色數回到 AMS 槽位上限
  if (S && S.settings) Object.assign(S.settings, ch);
  act(saveSettings(ch), on ? "已開啟混色：分色數最多 16 色" : (ch.colors ? "已關閉混色：分色數改成 8 色" : "已關閉混色"));
};

// 全部重轉分色數: 已轉好的 3D (本機、雲端各算一份) 分色數跟目前設定不同的
function outdatedColorCopies() {
  const want = S && S.settings ? Number(S.settings.colors) : 0;
  let copies = 0, works = 0;
  for (const w of (S && S.works) || []) {
    if (!w.result || w.status === "running" || w.status === "queued") continue;
    const n = Object.values(w.colors3d || {}).filter((c) => Number(c) !== want).length;
    if (n) { copies += n; works += 1; }
  }
  return { copies, works, want };
}
function updateReconvertBtn() {
  const b = $("btnReconvertColors");
  if (!b || !S) return;
  // 一律顯示: 有要更新的才能按; 沒有就寫「都已是 N 色」; 舊版服務 (沒回傳 colors3d) 提示先重啟
  const o = outdatedColorCopies();
  const anyResult = (S.works || []).some((w) => w.result);
  const oldServer = anyResult && !(S.works || []).some((w) => w.colors3d);
  b.classList.remove("hidden");
  const t = oldServer ? "🔁 全部重轉分色數（要先按右上角「🔄 重啟」才能用）"
    : !anyResult ? "🔁 全部重轉分色數（還沒有轉好的 3D）"
    : o.copies ? `🔁 全部重轉成 ${o.want} 色（${o.works} 個作品 · ${o.copies} 份 3D · 沿用形狀與貼圖）`
    : `✓ 所有 3D 都已經是 ${o.want} 色`;
  if (b.textContent !== t) b.textContent = t;
  b.disabled = oldServer || !o.copies || !(S.env && S.env.ok);
}
$("btnReconvertColors").onclick = async () => {
  const o = outdatedColorCopies();
  if (!o.copies) return;
  const ok = await askConfirm(`把 ${o.works} 個作品、共 ${o.copies} 份 3D 模型重轉成 ${o.want} 色？\n\n`
    + "去背、形狀、AI 貼圖、TRELLIS 雲端模型都沿用上次的結果（不會再用雲端額度），只重做封口、分色、輸出 STL / 3MF。\n"
    + "本機和雲端兩份都有的作品，兩份都會重轉。排進佇列後可以關視窗，會在背景做完。", { ok: "🔁 全部重轉" });
  if (!ok) return;
  act(reconvertColors($("chkFavOnly").checked), (r) => r && r.queued
    ? `已排入 ${r.queued} 個作品（${r.copies} 份 3D）重轉成 ${r.colors} 色`
    : "沒有需要重轉的作品");
};

// 「🎨 用混色調色盤開啟」: 切到中間的「🎨 混色」檢視（混色調色盤在 web/mixer/，放在 Shadow DOM 裡）
function openInMixer(w) {
  if (!w || !w.result) { toast("這個作品還沒有 3MF"); return; }
  selId = w.id;
  mixExt = null;
  centerTab = "mix";
  renderWorks();
  renderCenter();
}

// 混色也可以開不屬於作品的 3MF: 選檔 / 最近開啟 / 直接拖進混色檢視。在左邊點作品就回到那個作品的 3MF
let mixExt = null;  // { path, name, dir, workId: "" }；null = 跟著選中的作品
async function openExternal(path) {
  try {
    const f = await openMixerFile(path);
    if (!f) return;
    mixExt = { path: f.path, name: f.name, dir: f.dir, workId: "" };
    centerTab = "mix";
    renderCenter();
  } catch (e) { toast(e.message || String(e), 5000); }
}
async function openMixFileMenu(x, y) {
  let list = [];
  try { list = await mixerRecent(); } catch (e) { toast("要先按右上角「🔄 重啟」才能用這個功能", 5000); return; }
  if (!list.length) { openExternal(""); return; }
  ctxMenu.innerHTML = "";
  const add = (label, fn, title = "") => {
    const b = document.createElement("button");
    b.type = "button"; b.textContent = label; b.title = title;
    b.onclick = () => { hideCtxMenu(); fn(); };
    ctxMenu.appendChild(b);
  };
  add("📂 選擇檔案…", () => openExternal(""));
  ctxMenu.appendChild(document.createElement("hr"));
  for (const f of list) {
    const nm = f.name.length > 34 ? f.name.slice(0, 20) + "…" + f.name.slice(-12) : f.name;
    add(`🕘 ${nm}（${(f.size / 1048576).toFixed(1)} MB）`, () => openExternal(f.path), f.path);
  }
  ctxMenu.appendChild(document.createElement("hr"));
  add("✕ 清除最近開啟清單（不會刪檔案）", () => act(clearMixerRecent(), "已清除最近開啟清單"));
  placeCtxMenu(x, y);
}

// 混色檢視: 第一次才載入混色程式；換作品 (或本機 / 雲端那份) 時換檔，有沒匯出的修改先問
let mixLoaded = "", mixAsking = false, mixSyncing = null;
function mixTarget(w) {
  const r = w && w.result;
  const p = r && (r["3mf"] || r["3mf_raw"]);
  return p ? { path: p, name: String(p).split(/[\\/]/).pop(), dir: w.dir, workId: w.id } : null;
}
const curMixTarget = (w) => mixExt || mixTarget(w);
function syncMixer(w) {  // 每秒的狀態更新都會叫: 同時只跑一個
  if (mixSyncing) return mixSyncing;
  mixSyncing = syncMixerOnce(w).finally(() => { mixSyncing = null; });
  return mixSyncing;
}
async function syncMixerOnce(w) {
  const t = curMixTarget(w);
  if (!t || t.path === mixLoaded || mixAsking) return;
  const host = $("mixView");
  if (!window.MXHost) { toast("混色調色盤沒有載入（找不到 mixer/mx_host.js）"); return; }
  if (!MXHost.isMounted()) {
    setEmpty("🎨 載入混色調色盤…", "第一次開啟要一兩秒", true);
    try { await MXHost.mount(host); } catch (e) { setEmpty("混色調色盤載入失敗", e.message || String(e)); return; }
    hideEmpty();
    host.addEventListener("mx-saved", () => poll());
    host.addEventListener("mx-openfile", (e) => openMixFileMenu(e.detail.rect.left, e.detail.rect.bottom + 4));
    host.addEventListener("mx-external", (e) => {  // 拖檔案進來: 已經載入好了，只要記住現在不是作品的檔案
      mixExt = { path: "drop:" + e.detail.name + ":" + Date.now(), name: e.detail.name, dir: "", workId: "" };
      mixLoaded = mixExt.path;
      renderCenter();
    });
  }
  if (mixLoaded && MX.dirty()) {
    mixAsking = true;
    const v = await askChoice("混色調色盤裡有還沒匯出的修改。\n要先匯出再換檔案嗎？\n（不匯出也沒關係：下次開同一個 3MF 會問要不要套用這次的修改）", [
      { label: "直接換", value: "go" },
      { label: "💾 先匯出再換", value: "export", kind: "primary", focus: true },
    ], { title: "換檔案" });
    mixAsking = false;
    if (v === "export") {
      await new Promise((ok) => {
        const done = () => { host.removeEventListener("mx-saved", done); ok(); };
        host.addEventListener("mx-saved", done);
        MX.cmd("export");
        setTimeout(done, 20000);
      });
    }
    if (curMixTarget(curWork())?.path !== t.path) return;  // 問的時候又換了別的作品
  }
  mixLoaded = t.path;
  const ok = await MX.open(t.path, t.name, t.dir, t.workId);
  if (!ok) mixLoaded = "";
}

$("btnAddBase").onclick = () => {
  const w = curWork();
  if (w) act(addBase(w.id), "已排入底座／掛環加工");
};

// ================================================================ 中間工具列與 Lightbox
$("segTab").querySelectorAll(".thumb-btn").forEach((b) => {
  b.onclick = () => { centerTab = b.dataset.t; renderCenter(); };
});
$("segView").querySelectorAll("button").forEach((b) => {
  b.onclick = () => { viewMode = b.dataset.v; renderCenter(); };
});
$("btnBaseView").onclick = () => { showBase = !showBase; renderCenter(); };
$("segLane").querySelectorAll("button").forEach((b) => {
  b.onclick = async () => {
    const w = curWork();
    if (!w || b.disabled) return;
    if (w.src3d === b.dataset.l) { centerTab = "3d"; renderCenter(); return; }
    centerTab = "3d";
    await act(setView3d(w.id, b.dataset.l), b.dataset.l === "cloud" ? "已切換成 ☁ 雲端 3D 模型" : "已切換成 💻 本機 3D 模型");
    poll();
  };
});
$("btnMixOpen").onclick = (e) => { const r = e.currentTarget.getBoundingClientRect(); openMixFileMenu(r.left, r.bottom + 4); };
$("btnFit").onclick = () => fitView(true);
$("btnShot").onclick = () => takeShot();
// 浮動工具列的高度 → ✏ 編輯列放在它正下方 (CSS 變數 --tbH)
// 混色檢視: 混色工具列左邊讓出縮圖、右邊讓出動作按鈕、高度至少跟工具列一樣 (--mxL / --mxR / --mxH，會傳進 Shadow DOM)
function mixInsets() {
  const cp = $("centerPane"), tb = cp.querySelector(":scope > .toolbar"), host = $("mixView");
  if (!tb) return;
  cp.style.setProperty("--tbH", tb.offsetHeight + "px");
  host.classList.toggle("mx-inline", cp.classList.contains("ovmix"));
  host.classList.toggle("mx-topfold", cp.classList.contains("mixfold"));
  if (!cp.classList.contains("ovmix")) {  // 非全螢幕: 混色工具列用原本的位置與寬度
    for (const v of ["--mxL", "--mxR", "--mxH"]) host.style.removeProperty(v);
    return;
  }
  const c = cp.getBoundingClientRect(), sw = $("segTab").getBoundingClientRect();
  const acts = tb.querySelector(".tb-actions").getBoundingClientRect();
  host.style.setProperty("--mxL", Math.round(sw.right - c.left + 14) + "px");
  host.style.setProperty("--mxR", Math.round(acts.width ? c.right - acts.left + 14 : 16) + "px");
  host.style.setProperty("--mxH", tb.offsetHeight + "px");
}
new ResizeObserver(mixInsets).observe(document.querySelector("#centerPane > .toolbar"));
new ResizeObserver(mixInsets).observe($("centerPane"));
// 混色檢視上方整排 (縮圖 + 混色工具列) 折疊，記住狀態
const MIX_FOLD_KEY = "ultra.mixTopFold";
let mixFold = false;
try { mixFold = localStorage.getItem(MIX_FOLD_KEY) === "1"; } catch (e) { /* 無痕模式 */ }
$("btnMixFold").onclick = () => {
  mixFold = !mixFold;
  try { localStorage.setItem(MIX_FOLD_KEY, mixFold ? "1" : "0"); } catch (e) { /* 無痕模式 */ }
  renderCenter();
};
// ⛶ 3D 全螢幕: 整個中間區塊進全螢幕 (編輯工具列、本機/雲端切換都還在)；Esc 離開
async function toggleCenterFullscreen() {  // 平面圖 / 3D / 混色共用: 整個中間區塊全螢幕
  try {
    if (document.fullscreenElement) await document.exitFullscreen();
    else await $("centerPane").requestFullscreen();
  } catch (e) { toast("這裡不能全螢幕：" + (e.message || e)); }
}
$("btnFull3d").onclick = toggleCenterFullscreen;
document.addEventListener("fullscreenchange", () => {
  const fe = document.fullscreenElement;
  const on = !!fe && $("centerPane").contains(fe);  // 混色 3D 預覽再全螢幕一層時 (fe = #mixView) 也算
  // 提示訊息、右鍵選單要跟著進出全螢幕的元素，不然全螢幕時看不到
  // 全螢幕裡切到 2D / 3D / 混色都要用得到: 放大看原圖、內容對話框、執行日誌也一起帶進去
  for (const id of ["toast", "ctxMenu", "lightbox", "dlgInfo", "dlgLog", "dlgQueue"]) {
    const el = $(id);
    if (el) (on ? $("centerPane") : document.body).appendChild(el);
  }
  $("btnFull3d").textContent = on ? "⛶ 離開全螢幕" : "⛶ 全螢幕";
  document.querySelectorAll("#gallery .cand .fs").forEach((b) => { b.textContent = on ? "⛶ 離開全螢幕" : "⛶ 全螢幕"; });
  setTimeout(() => { resize(); fitView(false); }, 60);  // 尺寸變了: 重算畫布並把模型放回畫面
  renderCenter();
});
$("btnOpenDir").onclick = () => { const w = curWork(); if (w) openFolder(w.dir); };
// 作品包 ZIP 也含 Blender 專案: 還沒轉過的會先轉一份 (十幾秒), 先告訴使用者在等什麼
function exportZip(w) {
  if (S.blender && !w.blend) toast("正在打包作品包，順便轉成 Blender 專案（約十幾秒）…", 15000);
  return act(exportWork(w.id), S.blender ? "已打包作品包 ZIP（含 Blender 專案）" : "已打包作品包 ZIP");
}
$("btnExportZip").onclick = () => { const w = curWork(); if (w) exportZip(w); };

// 放大看原圖: 滾輪 / 兩指縮放、拖曳移動、雙擊放大還原；點背景關閉 (點圖不關，不然雙擊的第一下就關掉了)
const lbZoom = attachZoom($("lightboxImg"), { wheelAlways: true });
$("lightbox").onclick = (e) => { if (e.target === $("lightboxImg")) return; $("lightbox").classList.add("hidden"); lbZoom.reset(); };
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape" && !$("lightbox").classList.contains("hidden")) { $("lightbox").classList.add("hidden"); lbZoom.reset(); }
});
$("chkFavOnly").onchange = () => renderWorks();
$("txtFind").oninput = () => renderWorks();
$("btnPickClear").onclick = () => { picked.clear(); lastPick = null; renderWorks(); };
$("btnBatchUnconverted").onclick = () => {
  if (picked.size) { convertPicked(); return; }
  const favOnly = $("chkFavOnly").checked;
  const pInfo = (S && S.presets3d || []).find((x) => x.key === preset3d);
  const pLabel = pInfo ? pInfo.name : preset3d;
  act(convertUnconvertedWorks({ preset3d, includeErrors: true, favOnly }), (r) =>
    r && r.queued > 0
      ? `📦 已排入 ${r.queued} 個未轉換作品（${pLabel}）！轉換中可隨時看進度，關閉視窗也會在背景續跑`
      : "目前列表中沒有尚未轉成 3D 的圖片作品"
  );
};

// 主視窗縮小或隱藏 -> 通知後端顯示右下角小進度條
document.addEventListener("visibilitychange", () => setWindowVisible(!document.hidden).catch(() => {}));

$("btnLog").onclick = () => { $("preLog").textContent = logLines.join("\n"); $("dlgLog").classList.remove("hidden"); };
// ---------------------------------------------------------------- 佇列視窗 (開著時跟著狀態每秒更新)
const Q_STATUS = { done: "✓ 完成", error: "✗ 失敗", stopped: "⏹ 已停止", blocked: "– 沒有轉（雲端不能用）" };
let qPress = false;  // 滑鼠按住時不重畫: 按鈕被換掉的話這一下就沒反應
function renderQueue(force = false) {
  if ($("dlgQueue").classList.contains("hidden") || !S || (qPress && !force)) return;
  const q = S.queue_view;
  if (!q) { $("queueBody").innerHTML = `<div class="hint">背景服務還是舊版：重新啟動程式後才能看佇列。</div>`; return; }
  const work = (id) => S.works.find((w) => w.id === id);
  const runs = q.running.map((r) => ({ ...r, w: work(r.wid) })).filter((r) => r.w);
  if (!force && !changed("queue", q, runs.map(({ w }) => [w.phase, w.progress, w.msg, w.elapsed]))) return;
  const row = (r, no, sub, extra = "", bar = "") => {
    const w = work(r.wid), img = w && w.images[w.chosen ?? 0];
    return `<div class="q-row"><span class="no">${no}</span>${img ? `<img src="${fileUrl(img)}" alt="">` : `<span class="ph"></span>`}`
      + `<div class="q-main"><div class="q-name" data-go="${esc(r.wid)}" title="跳到這個作品">${esc((w && (w.desc || w.name)) || r.name || "（作品已移除）")}</div>`
      + `<div class="q-sub">${r.lane === "cloud" ? "☁" : "💻"} ${esc(r.what)}${r.engine ? ` · ${esc(r.engine)}` : ""}${sub}</div>${bar}</div>${extra}</div>`;
  };
  // 本機、雲端各自一個一個做: 分開加總
  const est = q.waiting.filter((r) => r.lane === "local").reduce((s, r) => s + (r.est || 0), 0);
  const order = { local: 0, cloud: 0 };
  let html = "";
  if (!runs.length && !q.waiting.length) html += `<div class="hint">目前沒有工作在跑或排隊。</div>`;
  if (runs.length) {
    html += `<div class="q-sec">正在做</div>` + runs.map((r) => row(r, "▶", ` · ${esc(r.w.msg || r.w.phase || "")} · ${fmtClock(r.w.elapsed)}`,
      `<b style="color:var(--pink)">${r.w.progress || 0}%</b>`, `<div class="q-bar"><i style="width:${r.w.progress || 0}%"></i></div>`)).join("");
  }
  if (q.waiting.length) {
    html += `<div class="q-sec">排隊中 ${q.waiting.length} 個${est ? `<small>本機轉 3D 預估共 ${fmtTime(est)}（不含正在做的）</small>` : ""}</div>`
      + q.waiting.map((r) => {
        const n = ++order[r.lane];
        return row(r, n, r.est ? ` · 約 ${fmtTime(r.est)}` : "",
          (n > 1 ? `<button class="btn btn-ghost" data-front="${esc(r.wid)}" title="下一個就做這個">⬆ 優先</button>` : "")
          + `<button class="btn btn-ghost" data-cancel="${esc(r.wid)}" title="取消排隊，作品會保留">✕ 取消</button>`);
      }).join("");
  }
  if (q.finished.length) {
    html += `<div class="q-sec">這一批做完的 ${q.finished.length} 個</div>`
      + q.finished.map((r) => row(r, "", ` · <span style="color:${r.status === "done" ? "#6ee7b7" : r.status === "error" ? "#fca5a5" : "inherit"}">${Q_STATUS[r.status] || ""}</span> · ${fmtSec(r.sec)}`)).join("");
  }
  const b = S.batch || {};
  $("queueTitle").textContent = `📊 佇列${b.total ? `（${b.done}/${b.total} 完成）` : ""}`;
  $("queueBody").innerHTML = html;
}
$("queueBody").addEventListener("pointerdown", () => { qPress = true; });
window.addEventListener("pointerup", () => setTimeout(() => { qPress = false; }, 0));
window.addEventListener("pointercancel", () => { qPress = false; });
$("queueBody").onclick = (e) => {  // 內容每秒重畫, 事件掛在外層
  const el = e.target.closest("[data-go], [data-front], [data-cancel]");
  if (!el) return;
  if (el.dataset.front) return act(queueToFront(el.dataset.front), "已排到下一個").then(poll);
  if (el.dataset.cancel) return act(cancelQueued(el.dataset.cancel), "已取消排隊").then(poll);
  if (!S.works.some((w) => w.id === el.dataset.go)) return;
  selId = el.dataset.go;
  $("dlgQueue").classList.add("hidden");
  poll();
};
$("btnQueue").onclick = () => { $("dlgQueue").classList.remove("hidden"); renderQueue(true); };
$("btnCloseQueue").onclick = () => $("dlgQueue").classList.add("hidden");
$("dlgQueue").onclick = (e) => { if (e.target === $("dlgQueue")) $("dlgQueue").classList.add("hidden"); };
$("btnCloseLog").onclick = () => $("dlgLog").classList.add("hidden");

// ================================================================ 作品卡片專屬右鍵選單
const ctxMenu = $("ctxMenu");
function hideCtxMenu() { ctxMenu.classList.add("hidden"); }
document.addEventListener("click", hideCtxMenu);
document.addEventListener("keydown", (e) => { if (e.key === "Escape") hideCtxMenu(); });
// F1 = 使用說明 (外框 shell.html 切到「❓ 說明」分頁)
document.addEventListener("keydown", (e) => {
  if (e.key === "F1") { e.preventDefault(); window.parent.postMessage({ type: "chibi3d:help" }, location.origin); }
});
window.addEventListener("blur", hideCtxMenu);

// ---------- Blender（右鍵選單）：專案、3D 模型照、3D 模型 360° 影片、匯出其他格式；都在背景跑，做完自動開啟
const BLENDER_EXPORTS = [
  ["usdz", "📱 USDZ：iPhone / iPad 用 AR 擺在桌上看"],
  ["glb", "🌐 GLB：網頁、遊戲引擎"],
  ["fbx", "🎮 FBX：Unity、Unreal、Maya…"],
  ["obj", "📐 OBJ：大部分 3D 軟體都讀得了"],
];
async function askExportFormat(w) {
  const fmt = await askChoice(`「${w.desc || w.name}」要匯出成哪種格式？\n`
    + "完整解析度，每種印材一個材質；檔案存在作品資料夾，做好會在檔案總管選取它。",
  BLENDER_EXPORTS.map(([value, label], i) => ({ label, value, kind: i === 0 ? "primary" : undefined, focus: i === 0 }))
    .concat([{ label: "取消", value: null }]), { title: "🧩 匯出給其他軟體", column: true });
  if (fmt) runBlender(w, "export", fmt);
}
function runBlender(w, task, fmt = "") {
  const wait = { blend: "約十幾秒，好了會自動開啟 Blender", render: "約二十秒，好了會自動打開圖片",
    video: "約兩分鐘，好了會自動播放", export: "約二十秒，好了會在檔案總管選取它",
    listing: "約三分鐘，好了會在檔案總管選取 ZIP", share: "約十秒，好了會用瀏覽器打開" }[task];
  act(blenderTask(w.id, task, fmt), (r) => `🟠 ${r.label}：已開始（${wait}）`).then((r) => { if (r) sfx("start"); });
}
function addBlenderItems(w, addItem, addSep) {
  addSep();
  if (!S.blender) {  // 找不到 Blender: 讓使用者自己指定 blender.exe
    addItem("🟠 Blender 功能（找不到 Blender，按這裡指定 blender.exe）",
      () => act(chooseBlender(), (p) => p ? "已設定 Blender：" + p : "還是沒有指定 Blender"));
    addItem("❓ Blender 功能說明（要先安裝 Blender）", () => window.parent.postMessage({ type: "chibi3d:help", section: "blender" }, location.origin));
    return;
  }
  const b = w.blending;
  const off = { disabled: !w.result || !!b };
  if (b) addItem(`🟠 正在${b.label}… ${b.msg}（${b.sec} 秒）`, () => {}, { disabled: true });
  addItem("🟠 轉成 Blender 專案並開啟", () => runBlender(w, "blend"), off);
  if (w.blend) addItem("🟠 用 Blender 開啟上次的專案", () => act(openBlend(w.id), "正在開啟 Blender"));
  addItem("📸 拍 3D 模型照（攝影棚打光的 PNG，約 20 秒）", () => runBlender(w, "render"), off);
  addItem("🎬 拍 3D 模型 360° 影片（MP4，轉一圈，約 2 分鐘）", () => runBlender(w, "video"), off);
  addItem("🛒 做上架素材包（四角度照、360° 影片、互動網頁、商品文案與建議售價，約 3 分鐘）", () => runBlender(w, "listing"), off);
  addItem("🌐 做 3D 分享網頁（一個 HTML 檔，傳給客人用瀏覽器就能轉著看）", () => runBlender(w, "share"), off);
  addItem("🧩 匯出給其他軟體（USDZ AR / GLB / FBX / OBJ）…", () => askExportFormat(w), off);
  const files = w.blender_files || {};
  if (files.render) addItem("🖼 打開上次的 3D 模型照", () => openFolder(files.render));
  if (files.video) addItem("▶ 在資料夾顯示上次的 3D 模型 360° 影片", () => openFolder(files.video));
  addItem("❓ Blender 功能說明", () => window.parent.postMessage({ type: "chibi3d:help", section: "blender" }, location.origin));
}

function openWorkCtxMenu(e, w) {
  e.preventDefault();
  e.stopPropagation();
  const pInfo = (S && S.presets3d || []).find((x) => x.key === preset3d);
  const pLabel = pInfo ? pInfo.name : preset3d;
  const hasImg = !!(w.images && w.images.length);
  const running = w.status === "running";
  const queued = w.status === "queued";
  const busy = running || queued;

  ctxMenu.innerHTML = "";
  const addItem = (label, fn, { disabled = false, danger = false } = {}) => {
    const b = document.createElement("button");
    b.type = "button";
    b.textContent = label;
    if (danger) b.className = "danger";
    b.disabled = disabled;
    b.onclick = () => { hideCtxMenu(); fn(); };
    ctxMenu.appendChild(b);
  };
  const addSep = () => ctxMenu.appendChild(document.createElement("hr"));

  addItem("📂 開啟作品資料夾", () => openFolder(w.dir));
  addItem("ℹ 內容（產生方式與耗時）", () => openWorkInfo(w.id));
  addItem("✏ 改名（F2）", () => renameFlow(w));
  addItem(`📝 備註與標籤${w.tags && w.tags.length ? `（${w.tags.map((t) => "#" + t).join(" ")}）` : ""}`, () => noteFlow(w));
  addItem("🩺 列印前健檢（Ctrl+P）", () => runPrintCheck(w), { disabled: !w.result || !(S.env && S.env.ok) });
  addItem(`🧊 轉成 3D（${pLabel}）`, () => act(makeModel(w.id, false, preset3d), `已排入轉 3D（${pLabel}）`), { disabled: !hasImg || busy });
  if ((w.lanes3d || []).length > 1) {
    const other = w.src3d === "cloud" ? "local" : "cloud";
    addItem(`🔀 改看${other === "cloud" ? "☁ 雲端" : "💻 本機"} 3D 模型`, () => {
      act(setView3d(w.id, other), `已切換成${other === "cloud" ? " ☁ 雲端" : " 💻 本機"} 3D 模型`).then(() => { centerTab = "3d"; poll(); });
    }, { disabled: w.status === "running" });
  }
  addItem(w.fav ? "☆ 取消收藏" : "★ 加入收藏", () => act(toggleFavorite(w.id), (ok) => { if (ok) sfx("sparkle"); return ok ? "已加入收藏 ★" : "已取消收藏"; }));
  {  // 這個作品的 3D 分色數跟目前設定不同: AMS 重新分色 (沿用形狀、貼圖，只重做分色)
    const want = S && S.settings ? Number(S.settings.colors) : 0;
    const old = Object.entries(w.colors3d || {}).filter(([, c]) => Number(c) !== want);
    if (w.result && old.length) {
      const lanesTxt = old.map(([l, c]) => `${l === "cloud" ? "☁ 雲端" : "💻 本機"} ${c ?? "?"} 色`).join("、");
      addItem(`🎨 AMS 重新分色為 ${want} 色（目前 ${lanesTxt}）`, () =>
        act(reconvertColors(false, w.id), (r) => r && r.queued
          ? `已排入重新分色為 ${r.colors} 色（${r.copies} 份 3D，沿用形狀與貼圖）` : "這個作品已經是目前的分色數"),
      { disabled: busy || !(S.env && S.env.ok) });
    } else {  // 已經符合 (或還沒轉 3D): 一樣顯示但停用，寫出原因
      addItem(!w.result ? `🎨 AMS 重新分色為 ${want} 色（還沒轉 3D）`
        : !w.colors3d ? `🎨 AMS 重新分色為 ${want} 色（要先按 🔄 重啟）`
        : `🎨 AMS 重新分色（已是 ${want} 色）`, () => {}, { disabled: true });
    }
  }
  addItem("🎨 用混色調色盤開啟 3MF", () => openInMixer(w), { disabled: !w.result });
  addItem("📦 匯出作品包 ZIP（含 Blender 專案）", () => exportZip(w), { disabled: !w.result });
  addBlenderItems(w, addItem, addSep);
  if (queued) addItem("⏸ 取消排隊（保留作品）", () => act(cancelQueued(w.id), "已取消排隊"));
  addSep();
  const qNote = queued ? "\n（還沒開始執行的排隊工作會一併取消）" : "";
  addItem("✕ 從清單移除（保留檔案）", async () => {
    if (await askConfirm(`從清單移除「${w.desc || w.name}」？\n檔案仍會保留在硬碟。${qNote}`, { ok: "從清單移除" })) {
      removeWithUndo(w);
    }
  }, { disabled: running });
  addItem("🗑 刪除作品與檔案", async () => {
    if (await askConfirm(`確定要永久刪除「${w.desc || w.name}」的整個資料夾與 3D 檔案嗎？\n刪除後無法復原。${qNote}`, { ok: "🗑 永久刪除", danger: true })) {
      act(removeWork(w.id, true), "已刪除作品與檔案");
    }
  }, { disabled: running, danger: true });

  placeCtxMenu(e.clientX, e.clientY);
}
function placeCtxMenu(px, py) {
  ctxMenu.classList.remove("hidden");
  const mw = ctxMenu.offsetWidth || 195, mh = ctxMenu.offsetHeight || 220;
  const x = Math.min(px, window.innerWidth - mw - 8);
  const y = Math.min(py, window.innerHeight - mh - 8);
  ctxMenu.style.left = Math.max(6, x) + "px";
  ctxMenu.style.top = Math.max(6, y) + "px";
}

// ================================================================ 作品「內容」對話框（總覽 + 每個模型一個分頁）
const SRC_ICON = { cloud: "☁", local: "💻", upload: "📥" };
const SRC_TIP = { cloud: "雲端產生", local: "本機產生", upload: "使用者上傳" };
const LANE_NAME = { cloud: "☁ 雲端", local: "💻 本機", upload: "📥 上傳" };
let infoData = null, infoTab = "sum";

function fmtSec(s) {
  if (s === null || s === undefined || s === "") return "（未記錄）";
  s = Number(s);
  if (s < 60) return `${s.toFixed(1)} 秒`;
  const m = Math.floor(s / 60), r = Math.round(s % 60);
  return m >= 60 ? `${Math.floor(m / 60)} 小時 ${m % 60} 分 ${r} 秒` : `${m} 分 ${r} 秒`;
}
function fmtTs(t) {
  if (!t) return "—";
  const d = new Date(t * 1000);
  return d.toLocaleString("zh-TW", { hour12: false });
}
const laneTag = (l) => l ? `<span class="lane ${esc(l)}">${LANE_NAME[l] || esc(l)}</span>` : "—";
const STATUS_NAME = { done: "✓ 完成", error: "✗ 失敗", stopped: "⏹ 已停止" };
const PARAM_NAME = {
  steps: "步數", size: "解析度", count: "張數", style: "風格", variant_of: "變化自", provider: "供應者",
  background: "背景", ref_image: "參考圖", restyle2d: "立體化重繪", image: "輸入圖", height_mm: "高度 (mm)",
  colors: "分色數", restart: "重新開始", flags: "引擎參數", clean3d: "先整理概念圖", precheck_sec: "雲端預檢 (秒)",
  shape: "底座形狀", loop: "掛環", file: "檔案", seed: "seed",
};
const RESULT_NAME = {
  images: "產出張數", prompt: "實際提示詞", seed: "seed", model: "模型", device: "裝置", gen_sec: "純生圖耗時 (秒)",
  size: "尺寸", translated: "翻譯後", faces: "面數", size_mm: "成品尺寸 (mm)", watertight: "水密可列印",
  palette: "印材分色", stl: "STL", "3mf": "3MF",
};
function fmtVal(k, v) {
  if (v === true) return "是";
  if (v === false) return "否";
  if (k === "palette" && Array.isArray(v)) {
    return v.map((c) => `<span style="display:inline-block;width:13px;height:13px;border-radius:3px;background:${esc(c)};vertical-align:middle;border:1px solid #fff4" title="${esc(c)}"></span>`).join(" ");
  }
  if (k === "size_mm" && Array.isArray(v)) return v.map((x) => Number(x).toFixed(1)).join(" × ");
  if (k === "faces" && v) return Number(v).toLocaleString();
  if (k === "prompt" || k === "translated") return `<pre>${esc(v)}</pre>`;
  if ((k === "stl" || k === "3mf") && v) return `<a href="#" data-open="${esc(v)}" style="color:var(--pink)">${esc(String(v).split(/[\\/]/).pop())}</a>`;
  return esc(typeof v === "object" ? JSON.stringify(v) : String(v));
}
function kvTable(obj, names) {
  const rows = Object.entries(obj || {}).filter(([, v]) => v !== null && v !== undefined && v !== "");
  if (!rows.length) return `<div class="hint">（無）</div>`;
  return `<table>${rows.map(([k, v]) => `<tr><th>${esc(names[k] || k)}</th><td>${fmtVal(k, v)}</td></tr>`).join("")}</table>`;
}

async function openWorkInfo(wid) {
  try {
    infoData = await getWorkDetails(wid);
  } catch (e) { toast(e.message || "讀取內容失敗"); return; }
  infoTab = "sum";
  $("infoTitle").textContent = `ℹ 內容：${infoData.desc || infoData.name}`;
  renderWorkInfo();
  $("dlgInfo").classList.remove("hidden");
}

/** 要顯示的步驟編號: 同一種步驟 (本機 / 雲端的 3D 分開算) 只留最後成功的那次, 都沒成功就留最後一次。
 *  生圖 / 匯入成功的都留著: 每次做出來的是不同的圖 */
function mainRuns(runs) {
  const last = new Map(), keep = new Set();
  runs.forEach((r, i) => {
    if (!STATUS_NAME[r.status] || ((r.kind === "gen2d" || r.kind === "import") && r.status === "done")) keep.add(i);
    const key = r.kind === "3d" ? `3d|${r.lane}` : r.kind, old = last.get(key);
    if (old === undefined || r.status === "done" || runs[old].status !== "done") last.set(key, i);
  });
  last.forEach((i) => keep.add(i));
  return keep;
}

function renderWorkInfo() {
  const d = infoData;
  if (!d) return;
  const keep = mainRuns(d.runs), others = d.runs.map((_, i) => i).filter((i) => !keep.has(i));
  const tabs = [["sum", "📋 總覽"]].concat(d.runs.map((r, i) => [
    String(i), `${r.kind === "3d" ? "🧊" : r.kind === "gen2d" ? "🖼" : r.kind === "import" ? "📥" : "🔧"} ${(r.engine_name || r.kind_name || "").replace(/（.*?）/g, "")}${keep.has(i) ? "" : "（舊）"}`,
  ]).filter(([k]) => keep.has(Number(k)) || k === infoTab));
  $("infoTabs").innerHTML = tabs.map(([k, label]) => `<button data-k="${k}" class="${k === infoTab ? "on" : ""}">${esc(label)}</button>`).join("");
  $("infoTabs").querySelectorAll("button").forEach((b) => { b.onclick = () => { infoTab = b.dataset.k; renderWorkInfo(); }; });

  let html = "";
  if (infoTab === "sum") {
    const maxSec = Math.max(1, ...d.runs.map((r) => Number(r.sec) || 0));
    const sumSec = d.runs.reduce((s, r, i) => s + (keep.has(i) ? Number(r.sec) || 0 : 0), 0);
    const row = (r, i) => `<tr><th>${esc(r.kind_name)}</th><td>${esc(r.engine_name || "")} · ${laneTag(r.lane)} · ${STATUS_NAME[r.status] || esc(r.status || "")}`
      + ` · <b>${fmtSec(r.sec)}</b>${r.legacy ? ' <span class="hint">（舊作品，細節未記錄）</span>' : ""}`
      + (keep.has(i) ? "" : ` · <a href="#" data-run="${i}" style="color:var(--pink)">細節</a>`)
      + `<div class="tl-bar" style="width:${Math.max(1, ((Number(r.sec) || 0) / maxSec) * 100)}%"></div></td></tr>`;
    html += `<table>
      <tr><th>作品名稱</th><td>${esc(d.name)}</td></tr>
      <tr><th>建立時間</th><td>${fmtTs(d.created)}</td></tr>
      <tr><th>資料夾</th><td><a href="#" data-open="${esc(d.dir)}" style="color:var(--pink)">${esc(d.dir)}</a></td></tr>
      <tr><th>耗時</th><td><b>${fmtSec(sumSec)}</b>（${keep.size} 個步驟）${others.length ? `<span class="hint">　連同之前的紀錄共 ${fmtSec(d.total_sec)}</span>` : ""}</td></tr>
      <tr><th>3D 模型來源</th><td>${d.src3d ? laneTag(d.src3d) : "尚未轉 3D"}</td></tr>
    </table>`;
    html += `<b>流程與耗時</b><table><tr><th>步驟</th><td style="color:var(--muted)">引擎 · 本機 / 雲端 · 狀態 · 耗時</td></tr>`
      + d.runs.map((r, i) => (keep.has(i) ? row(r, i) : "")).join("")
      + `</table>`;
    if (others.length) {
      html += `<details style="margin-bottom:10px"><summary style="cursor:pointer;color:var(--muted)">之前的紀錄 ${others.length} 筆（停止、失敗或已經重做）</summary>`
        + `<table>${others.map((i) => row(d.runs[i], i)).join("")}</table></details>`;
    }
    if (d.images.length) {
      html += `<b>平面圖（${d.images.length} 張）</b><div class="thumbs" style="margin-top:6px">`
        + d.images.map((im, i) => `<figure><img src="${fileUrl(im.path)}" alt=""><div>#${i + 1}${i === d.chosen ? " ✓選中" : ""} ${SRC_ICON[im.src && im.src.lane] || ""}</div>`
          + `<div>${esc((im.src && im.src.engine_name) || "")}</div>${im.score != null ? `<div>適合度 ${im.score}</div>` : ""}</figure>`).join("")
        + `</div>`;
    }
  } else {
    const r = d.runs[Number(infoTab)];
    html += `<table>
      <tr><th>步驟</th><td>${esc(r.kind_name)}${r.phase ? `（${esc(r.phase)}）` : ""}</td></tr>
      <tr><th>模型 / 引擎</th><td><b>${esc(r.engine_name || "")}</b>${r.engine ? ` <span class="hint">${esc(r.engine)}</span>` : ""}</td></tr>
      <tr><th>產生方式</th><td>${laneTag(r.lane)} ${esc(r.device || "")}</td></tr>
      <tr><th>狀態</th><td>${STATUS_NAME[r.status] || esc(r.status || "")}${r.msg ? ` — ${esc(r.msg)}` : ""}</td></tr>
      <tr><th>開始 / 結束</th><td>${fmtTs(r.t_start)} → ${fmtTs(r.t_end)}</td></tr>
      <tr><th>耗時</th><td><b>${fmtSec(r.sec)}</b>${r.downloaded ? "（含第一次下載模型）" : ""}${r.reused ? "（部分重用上次結果）" : ""}</td></tr>
      ${r.wait_sec ? `<tr><th>排隊等候</th><td>${fmtSec(r.wait_sec)}（不算在耗時內）</td></tr>` : ""}
    </table>`;
    if (r.legacy) html += `<div class="hint" style="margin-bottom:8px">這是新版記錄功能之前做的作品，只能顯示推算出的資訊。</div>`;
    html += `<b>參數</b>${kvTable(r.params, PARAM_NAME)}`;
    if (r.steps && r.steps.length) {
      const tot = Number(r.sec) || r.steps[r.steps.length - 1].t || 1;
      html += `<b>各步驟時間軸</b><table>` + r.steps.map((s, i) => {
        const nextT = i + 1 < r.steps.length ? r.steps[i + 1].t : tot;
        const dur = Math.max(0, nextT - s.t);
        return `<tr><th>${s.i}/${s.n} · +${fmtSec(s.t)}</th><td>${esc(s.msg)} · <b>${fmtSec(dur)}</b>`
          + `<div class="tl-bar" style="width:${Math.max(1, dur / tot * 100)}%"></div></td></tr>`;
      }).join("") + `</table>`;
    }
    html += `<b>結果</b>${kvTable(r.result, RESULT_NAME)}`;
    const imgs = d.images.filter((im) => im.src && im.src.run === r.id);
    if (imgs.length) {
      html += `<b>這次產生的圖</b><div class="thumbs" style="margin-top:6px">`
        + imgs.map((im) => `<figure><img src="${fileUrl(im.path)}" alt=""><div>${im.src.t != null ? `第 ${fmtSec(im.src.t)} 完成` : ""}</div></figure>`).join("") + `</div>`;
    }
  }
  $("infoBody").innerHTML = html;
  $("infoBody").querySelectorAll("[data-open]").forEach((a) => {
    a.onclick = (e) => { e.preventDefault(); openFolder(a.dataset.open); };
  });
  $("infoBody").querySelectorAll("[data-run]").forEach((a) => {
    a.onclick = (e) => { e.preventDefault(); infoTab = a.dataset.run; renderWorkInfo(); };
  });
}
$("btnCloseInfo").onclick = () => $("dlgInfo").classList.add("hidden");
$("dlgInfo").onclick = (e) => { if (e.target === $("dlgInfo")) $("dlgInfo").classList.add("hidden"); };

// ================================================================ 畫面渲染
function renderRightOptions() {
  if (!S) return;

  // 招牌範本按鈕
  if (changed("samples", S.cloud_samples)) {
    const box = $("sampleChips");
    box.innerHTML = "";
    for (const smp of S.cloud_samples || []) {
      const b = document.createElement("button");
      b.type = "button";
      b.className = "chip";
      b.textContent = smp.title;
      b.onclick = () => {
        $("txtDesc").value = smp.desc;
        cloudStyle = smp.style;
        renderRightOptions();
        toast(`已套用「${smp.title}」描述與風格`);
      };
      box.appendChild(b);
    }
  }

  // 4 種超精緻質感風格卡片
  if (changed("styles", S.cloud_styles, cloudStyle)) {
    const g = $("styleGrid");
    g.innerHTML = "";
    for (const st of S.cloud_styles || []) {
      const b = document.createElement("button");
      b.type = "button";
      b.className = "style-card" + (st.key === cloudStyle ? " on" : "");
      b.innerHTML = `<b>${esc(st.name)}</b><span>${esc(st.desc)}</span>`;
      b.onclick = () => { cloudStyle = st.key; renderRightOptions(); };
      g.appendChild(b);
    }
  }

  // 精繪引擎卡片 (雲端 / 本機 1024px) + 連線/金鑰狀態
  // 不是由 Antigravity 啟動 → Antigravity 精繪不能用: 卡片停用，已選的話自動改選其他可用引擎
  const agOff = (e) => e && e.provider === "antigravity" && !S.antigravity_connected;
  const curEng = (S.cloud_engines || []).find((x) => x.key === cloudEngine);
  if (!curEng || agOff(curEng) || autoEngine) {
    const others = (S.cloud_engines || []).filter((e) => !agOff(e));
    // 剛啟動時本機環境還在檢查 (要幾秒): 先當成可以用, 不然會跳去選雲端的; 檢查完真的不能用再換
    const localOk = !!S.env && (S.env.ok || S.env.busy);
    const pick = others.find((e) => (e.provider === "local" && localOk)
      || (e.provider === "gemini" && S.gemini_key_set) || (e.provider === "meta" && S.meta_key_set) || (e.provider === "hf" && S.hf_token_set))
      || others.find((e) => e.provider === "local") || others[0];
    if (pick) { cloudEngine = pick.key; autoEngine = true; }
  }
  const engInfo = (S.cloud_engines || []).find((x) => x.key === cloudEngine) || (S.cloud_engines || [])[0];
  const isEngineReady = (e) => {
    if (!e) return false;
    if (e.provider === "local") return !!(S.env && S.env.ok);
    if (e.provider === "antigravity") return !!S.antigravity_connected;
    if (e.provider === "gemini") return !!S.gemini_key_set;
    if (e.provider === "meta") return !!S.meta_key_set;
    return !!S.hf_token_set;
  };
  const keyReady = isEngineReady(engInfo);
  const pill = $("keyStatusPill");
  pill.className = "key-pill " + (keyReady ? "ok" : "miss");
  if (engInfo && engInfo.provider === "local") {
    pill.textContent = keyReady
      ? (engInfo.cached ? "● 本機 1024px 已下載就緒" : "● 本機免費無限（首次自動下載）")
      : "⏳ 正在檢查本機環境…";
  } else if (engInfo && engInfo.provider === "antigravity") {
    pill.textContent = keyReady ? "● Antigravity 已連線（免金鑰）" : "⚠ 獨立啟動模式（可用下方橋接）";
  } else {
    pill.textContent = keyReady
      ? `● ${{ gemini: "Gemini 金鑰已就緒", meta: "Meta 金鑰已就緒" }[engInfo.provider] || "HF Token 已就緒"}`
      : `⚠ 需設定 ${{ hf: "HF Token", meta: "Meta 金鑰" }[engInfo && engInfo.provider] || "Gemini 金鑰"}`;
  }
  // 獨立啟動時一律顯示橋接（複製 Prompt 給 Antigravity / 收取收件匣），不必先選 Antigravity 引擎
  $("agBridgeBox").classList.toggle("hidden", !!S.antigravity_connected
    || !(S.cloud_engines || []).some((e) => e.provider === "antigravity"));
  if (!keyReady && engInfo && !["antigravity", "local"].includes(engInfo.provider) && !renderRightOptions._openedOnce) {
    $("detKeys").open = true;
    renderRightOptions._openedOnce = true;
  }

  if (changed("engines", S.cloud_engines, cloudEngine, S.antigravity_connected, S.gemini_key_set, S.meta_key_set, S.hf_token_set, S.env && S.env.ok, restyle2d, uiMode)) {
    const box = $("engineCards");
    box.innerHTML = "";
    for (const e of S.cloud_engines || []) {
      const noAg = agOff(e);
      const disabled = noAg || (uiMode === "2d" && restyle2d && !e.supports_ref);
      const okKey = isEngineReady(e);
      const tagText = e.provider === "local"
        ? (e.cached ? "本機已下載" : "本機免費")
        : e.provider === "antigravity"
          ? (okKey ? "已自動連線" : "⛔ 需由 Antigravity 啟動")
          : (okKey ? "金鑰就緒" : "待填金鑰");
      const div = document.createElement("div");
      div.className = "card" + (e.key === cloudEngine ? " sel" : "") + (disabled ? " off" : "");
      div.innerHTML = `<div class="card-top"><b>${esc(e.name.replace(/^💻\s*/, ""))}</b>`
        + `<span class="tag ${okKey ? "ok" : noAg ? "no" : ""}">${tagText}</span>${laneIco(e.provider !== "local")}</div>`
        + `<div class="card-desc">${esc(e.desc)}</div>`
        + (noAg ? `<div class="card-desc" style="color:#fca5a5">⚠ 目前不是由 Antigravity 啟動，不能直接用這個引擎精繪。`
          + `請在 Antigravity 說「幫我開 Chibi3D」重新啟動，或用下方「📋 複製 Prompt 給 Antigravity」橋接。</div>` : "");
      if (noAg) {
        div.title = "目前不是由 Antigravity 啟動，無法使用 Antigravity 精繪";
        div.onclick = () => toast("⚠ 目前不是由 Antigravity 啟動，無法使用 Antigravity 精繪：請在 Antigravity 說「幫我開 Chibi3D」，或用下方「📋 複製 Prompt」橋接", 5200);
      } else if (!disabled) {
        div.onclick = () => {
          cloudEngine = e.key;
          autoEngine = false;
          try { localStorage.setItem(ENGINE_KEY, e.key); } catch (x) { /* 無痕模式 */ }
          renderRightOptions();
        };
      }
      box.appendChild(div);
    }
  }

  // 3D 轉換引擎卡片（優先沿用已儲存設定，若剛設好 HF Token 且未指定則優先選 TRELLIS 雲端）
  if (changed("presets3d", S.presets3d, preset3d, S.settings && S.settings.preset3d, S.hf_token_set)) {
    if (!renderRightOptions._initPreset && S.settings) {
      const saved = S.settings.preset3d;
      if (saved && S.presets3d.some((p) => p.key === saved)) {
        preset3d = saved;
      } else if (S.hf_token_set && S.presets3d.some((p) => p.key === "trellis")) {
        preset3d = "trellis";
      } else {
        preset3d = S.presets3d.some((p) => p.key === "ultra") ? "ultra" : (S.presets3d[0]?.key || "fine");
      }
      renderRightOptions._initPreset = true;
    }
    const box = $("preset3dCards");
    box.innerHTML = "";
    const rankOrder = ["direct3d", "trellis", "flagship", "ultra", "fine", "standard", "preview", "triposr"];
    const sortedPresets = [...(S.presets3d || [])].sort((a, b) => {
      const ia = rankOrder.indexOf(a.key), ib = rankOrder.indexOf(b.key);
      return (ia === -1 ? 99 : ia) - (ib === -1 ? 99 : ib);
    });
    for (const p of sortedPresets) {
      const off = p.lic && !p.lic.ok;
      const div = document.createElement("div");
      div.className = "card" + (p.key === preset3d ? " sel" : "") + (off ? " off" : "");
      div.innerHTML = `<div class="card-top"><b>${esc(p.name)}</b>`
        + `<span class="tag">約 ${fmtTime(p.sec)}</span>${laneIco(p.key === "trellis" || p.key === "direct3d")}</div>`
        + `<div class="card-desc">${esc(off ? p.lic.why : p.desc)}</div>`
        + (p.key === "trellis"
            ? `<div id="trellisInlineStatus" style="margin-top:7px;padding:6px 8px;border-radius:7px;font-size:11.5px;line-height:1.45"></div>`
            : "");
      if (!off) {
        div.onclick = async () => {
          const ask = p.key === "direct3d" && !S.settings.direct3d_ok;  // 圖片會上傳到別人的網站: 第一次選先說清楚
          if (ask && !(await askConfirm("Direct3D-V3 會把概念圖上傳到作者架設的 Hugging Face 網站，由它做出形狀，再下載回來由本機上色。\n\n免費、匿名上傳，不會送出你的 HF token；但那是別人的網站，請不要用含個人資料的圖片。\n網站不能用時，會自動改用本機模型（比較久）。\n\n要使用嗎？", { ok: "使用" }))) return;
          preset3d = p.key;
          saveSettings(ask ? { preset3d: p.key, direct3d_ok: true } : { preset3d: p.key });
          renderRightOptions();
          refreshTrellisStatus(true);
        };
      }
      box.appendChild(div);
    }
    if (preset3d === "trellis") refreshTrellisStatus(false);
    renderTrellisInlineStatus();
  }
  if (changed("trellisBlock", S.trellis_block)) renderTrellisInlineStatus();

  // 同步高度/顏色設定值
  if (S.settings && document.activeElement !== $("rngHeight") && document.activeElement !== $("rngColors")) {
    $("rngHeight").value = S.settings.height;
    $("lblHeight").textContent = S.settings.height + " mm";
    const mixOn = !!S.settings.mix;
    $("chkMix").checked = mixOn;
    $("rngColors").max = mixOn ? 16 : 8;
    $("lblColorsName").textContent = mixOn ? "分色數（混色：用少數線材混出）" : "多色列印分色數（AMS 槽位）";
    $("mixHint").classList.toggle("hidden", !mixOn);
    $("rngColors").value = S.settings.colors;
    $("lblColors").textContent = S.settings.colors + " 色";
    $("selBaseShape").value = S.settings.base_shape;
    $("chkLoop").checked = !!S.settings.loop;
  }

  // 描述歷史
  if (changed("hist", S.history)) {
    const sel = $("selHistory");
    sel.innerHTML = `<option value="">🕘 最近輸入過的描述</option>`
      + (S.history || []).map((h) => `<option value="${esc(h)}">${esc(h.slice(0, 34))}</option>`).join("");
  }
}

let shownWorks = [];  // 清單目前顯示的作品（套用搜尋 / 只看收藏之後），上下鍵照這個順序走

function pickWork(w) {
  selId = w.id;
  mixExt = null;
  if (w.result && !w.images.length && centerTab === "img") centerTab = "3d";  // 沒有平面圖: 2D 檢視沒東西看 (混色檢視不動)
  renderWorks();
}

// ---- 多選轉 3D: 勾選框 / Ctrl＋點 = 勾一個，Shift＋點 = 從上次勾的連續勾到這張。轉換中也能再勾別的排進佇列
const picked = new Set();
let lastPick = null, pickSending = false;
// 本機、雲端兩份 3D 分開算: 「還沒轉」= 還沒有目前引擎那一份 (選雲端時只有本機 3D 的也算)
const laneOf3d = (key = preset3d) => (isCloud3dPreset(key) ? "cloud" : "local");
const LANE_TXT = { cloud: "☁ 雲端", local: "💻 本機" };
const hasLane3d = (w, lane = laneOf3d()) =>
  ((w.lanes3d && w.lanes3d.length) ? w.lanes3d : (w.result && w.src3d ? [w.src3d] : [])).includes(lane);
const canPick = (w) => !!(w.images && w.images.length) && w.status !== "running" && w.status !== "queued";

function togglePick(w, range) {
  const a = range ? shownWorks.findIndex((x) => x.id === lastPick) : -1;
  if (a >= 0) {
    const b = shownWorks.findIndex((x) => x.id === w.id);
    for (const x of shownWorks.slice(Math.min(a, b), Math.max(a, b) + 1)) if (canPick(x)) picked.add(x.id);
  } else if (!canPick(w)) {
    toast(w.images && w.images.length ? "這個作品已經在佇列裡" : "這個作品還沒有圖片，不能轉 3D");
    return;
  } else if (!picked.delete(w.id)) picked.add(w.id);
  lastPick = w.id;
  renderWorks();
}

async function convertPicked() {
  if (pickSending) return;
  const preset = preset3d, pInfo = (S.presets3d || []).find((x) => x.key === preset);
  const pLabel = pInfo ? pInfo.name : preset;
  let todo = (S.works || []).filter((w) => picked.has(w.id) && canPick(w));
  pickSending = true;  // 擋連按
  renderWorks();
  try {
    const lane = laneOf3d(preset);
    const done = todo.filter((w) => hasLane3d(w, lane));  // 已經有這一份 (本機 / 雲端) 3D 的
    if (done.length) {
      const edited = done.filter((w) => w.edited3d).length, fresh = todo.length - done.length;
      const v = await askChoice(`選取的 ${todo.length} 個作品中，有 ${done.length} 個已經有${LANE_TXT[lane]} 3D，要重新轉換嗎？\n引擎：${pLabel}`
        + (edited ? `\n⚠ 其中 ${edited} 個有換色 / 塗色，用同一種引擎重轉會被新的結果蓋掉。` : ""), [
        { label: "取消", value: null },
        { label: `全部轉（${todo.length} 個）`, value: "all", kind: fresh ? "" : "primary" },
        ...(fresh ? [{ label: `只轉還沒轉的（${fresh} 個）`, value: "new", kind: "primary", focus: true }] : []),
      ]);
      if (!v) return;
      if (v === "new") todo = todo.filter((w) => !hasLane3d(w, lane));
    }
    if (isCloud3dPreset(preset)) {
      const st = await checkTrellisStatus();
      if (!st.ok) { toast(`TRELLIS 雲端目前無法使用：${st.msg}${st.fix ? `（${st.fix}）` : ""}`, 6000); return; }
    }
    let ok = 0, fail = 0, why = "";
    for (const w of todo) {  // 照清單由上往下排
      try {
        if (w.chosen == null || !w.images[w.chosen]) await chooseImage(w.id, 0);
        await makeModel(w.id, false, preset);
        ok++;
        picked.delete(w.id);
      } catch (e) { fail++; why = e.message || String(e); }
    }
    if (!fail) picked.clear();
    toast((ok ? `📦 已排入 ${ok} 個作品（${pLabel}）` : "") + (fail ? `${ok ? "；" : ""}⚠ ${fail} 個沒排入：${why}` : ""), fail ? 6000 : 3500);
  } catch (e) {
    toast(e.message || String(e), 5000);
  } finally {
    pickSending = false;
    renderWorks();
    poll();
  }
}

// ↑ / ↓ 切換作品。打字、調選單、開著對話框、3D 編輯中不搶按鍵；
// 混色檢視裡要先點過作品清單才算，免得塗到一半誤按就換掉作品
let lastDownInList = false, keyPickTimer = 0;
document.addEventListener("pointerdown", (e) => { lastDownInList = !!e.target.closest?.("#works"); }, true);
document.addEventListener("keydown", (e) => {
  if (e.key !== "ArrowUp" && e.key !== "ArrowDown") return;
  if (e.defaultPrevented || e.isComposing || e.ctrlKey || e.altKey || e.metaKey || e.shiftKey) return;
  const t = e.target;
  if (t !== $("txtFind") && t.closest?.("input:not([type=checkbox]), textarea, select, [contenteditable]")) return;
  if (ed.active || (centerTab === "mix" && !lastDownInList)) return;
  if (document.querySelector(".modal:not(.hidden), .lightbox:not(.hidden), .ctx-menu:not(.hidden), .cdlg-mask")) return;
  if (!shownWorks.length) return;
  e.preventDefault();
  const i = shownWorks.findIndex((w) => w.id === selId);
  const n = i < 0 ? 0 : Math.max(0, Math.min(shownWorks.length - 1, i + (e.key === "ArrowDown" ? 1 : -1)));
  if (n === i) return;
  pickWork(shownWorks[n]);
  document.querySelector("#works .work.sel")?.scrollIntoView({ block: "nearest" });
  clearTimeout(keyPickTimer);
  keyPickTimer = setTimeout(renderCenter, 150);  // 按住連跳時，停下來才載入 3D
});

function renderWorks() {
  if (!S) return;
  const q = $("txtFind").value.trim().toLowerCase();
  const favOnly = $("chkFavOnly").checked;
  const fMode = $("selFilter").value, sMode = $("selSort").value;
  const list = (S.works || []).filter((w) => {
    if (favOnly && !w.fav) return false;
    if (fMode === "has3d" && !w.result) return false;
    if (fMode === "no3d" && w.result) return false;
    if (fMode === "error" && w.status !== "error") return false;
    if (fMode === "busy" && w.status !== "running" && w.status !== "queued" && !w.blending) return false;
    if (fMode.startsWith("#") && !(w.tags || []).includes(fMode.slice(1))) return false;
    if (!q) return true;
    return `${w.desc} ${w.subject} ${w.name} ${w.note || ""} ${(w.tags || []).map((t) => "#" + t).join(" ")}`.toLowerCase().includes(q);
  });
  if (sMode !== "new") {  // 預設 (最新在上) 就是伺服器給的順序
    const idx = new Map(list.map((w, i) => [w.id, i]));
    const by = {
      old: (a, b) => idx.get(b.id) - idx.get(a.id),
      name: (a, b) => (a.desc || a.name).localeCompare(b.desc || b.name, "zh-Hant"),
      fav: (a, b) => (b.fav ? 1 : 0) - (a.fav ? 1 : 0) || idx.get(a.id) - idx.get(b.id),
      todo: (a, b) => (a.result ? 1 : 0) - (b.result ? 1 : 0) || idx.get(a.id) - idx.get(b.id),
    }[sMode];
    if (by) list.sort(by);
  }
  shownWorks = list;
  $("workCount").textContent = list.length;

  // 統計目前列表裡「已有圖片但尚未完成 3D」的作品數，以及正在佇列中/轉換中的作品數
  const lane = laneOf3d();
  const unconv = list.filter((w) => w.images && w.images.length && !hasLane3d(w, lane) && w.status !== "running" && w.status !== "queued");
  const active3d = (S.works || []).filter((w) => w.status === "running" || w.status === "queued");
  const bar = $("batch3dBar"), btnB = $("btnBatchUnconverted"), noteB = $("batch3dNote");
  const pInfo = (S.presets3d || []).find((x) => x.key === preset3d);
  const pShort = pInfo ? pInfo.name.replace(/（.*）/, "") : preset3d;
  const eng = `${isCloud3dPreset() ? "☁ 雲端" : "💻 本機"} ${pShort}`;
  const pickable = new Set((S.works || []).filter(canPick).map((w) => w.id));
  if (!pickSending) for (const id of picked) if (!pickable.has(id)) picked.delete(id);  // 已移除或已排入的不再算
  $("btnPickClear").classList.toggle("hidden", !picked.size || pickSending);
  $("pickActions").classList.toggle("hidden", !picked.size || pickSending);
  if (pickSending) {
    bar.classList.remove("hidden");
    btnB.disabled = true;
    btnB.textContent = "⏳ 正在排入選取的作品…";
  } else if (picked.size) {
    bar.classList.remove("hidden");
    btnB.disabled = !(S.env && S.env.ok);
    btnB.textContent = `🧊 轉換選取的 ${picked.size} 個（${eng}）`;
    const away = [...picked].filter((id) => !list.some((w) => w.id === id)).length;
    noteB.textContent = (active3d.length ? `佇列還有 ${active3d.length} 個，選取的會接在後面` : "Ctrl＋點加選，Shift＋點連續選")
      + (away ? ` · 有 ${away} 個不在目前的篩選結果裡` : "");
  } else if (unconv.length > 0 || active3d.length > 0) {
    bar.classList.remove("hidden");
    if (unconv.length > 0) {
      btnB.disabled = !(S.env && S.env.ok);
      const other = unconv.filter((w) => w.result).length;  // 有另一份 (本機 / 雲端) 3D、還沒有這一份的
      btnB.textContent = `🧊 一次轉換未轉列表圖（共 ${unconv.length} 個還沒有${LANE_TXT[lane]} 3D · ${eng}）`;
      btnB.title = `把還沒有${LANE_TXT[lane]} 3D 的作品一次排入佇列`
        + (other ? `；其中 ${other} 個已經有${LANE_TXT[lane === "cloud" ? "local" : "cloud"]} 3D，轉好兩份會同時保留` : "")
        + "（關閉視窗也會在背景繼續完成）";
    } else {
      btnB.disabled = true;
      btnB.textContent = `⏳ 列表佇列轉換中（剩餘 ${active3d.length} 個）`;
    }
    noteB.textContent = active3d.length > 0
      ? `轉換進行中（佇列共 ${active3d.length} 個）· 可關閉視窗背景續跑，重開自動連回`
      : "可隨時看即時進度，也可直接關閉視窗在背景轉完、下次啟動自動重連";
  } else {  // 沒有要轉的: 一樣顯示 (停用、寫原因)，不然看起來像功能不見了
    bar.classList.remove("hidden");
    btnB.disabled = true;
    btnB.textContent = list.length ? `✓ 列表裡的圖都已經有${LANE_TXT[lane]} 3D` : "🧊 一次轉換未轉列表圖（清單是空的）";
    noteB.textContent = `目前引擎是${LANE_TXT[lane]}（${pShort}）；右欄 ④ 換成${LANE_TXT[lane === "cloud" ? "local" : "cloud"]}引擎，可以一次補轉另一份`;
  }

  // 環境還沒就緒時按鈕是灰的: 寫出原因 (剛啟動要檢查套件，可能要一分多鐘)
  if (!pickSending && (picked.size || unconv.length) && !(S.env && S.env.ok)) {
    noteB.textContent = !S.env || S.env.busy || S.env.label === "尚未檢查"
      ? "⏳ 剛啟動，正在檢查 3D 環境（約 1～2 分鐘），好了就能按；可以先勾選"
      : `⚠ 3D 環境還不能用：${S.env.label || ""}`;
  }

  if (!selId && list.length) selId = list[0].id;
  if (selId && !(S.works || []).some((w) => w.id === selId)) selId = list[0] ? list[0].id : null;

  if (!changed("works", list.map((w) => [w.id, w.desc, w.status, w.progress, w.msg, w.fav, w.images[0], !!w.result, w.chosen, (w.src2d || []).join(), w.src3d, (w.lanes3d || []).join(), w.mixes_n, w.blending && w.blending.msg, (w.tags || []).join(), !!w.note]), selId, fMode, sMode, [...picked])) return;

  const box = $("works");
  box.innerHTML = "";
  box.classList.toggle("picking", picked.size > 0);
  for (const w of list) {
    const div = document.createElement("div");
    div.className = "work" + (w.id === selId ? " sel" : "") + (picked.has(w.id) ? " picked" : "");
    const thumbImg = w.images && w.images.length
      ? `<img src="${fileUrl(w.images[w.chosen ?? 0] || w.images[0])}" alt="">`
      : `<div class="ph">✨</div>`;
    const s2 = (w.src2d || [])[w.chosen ?? 0] || (w.src2d || [])[0];
    const badges = [];
    if (s2) badges.push(`<span class="src-badge ${s2}" title="${SRC_TIP[s2] || ""}（平面圖）">${SRC_ICON[s2] || ""}</span>`);
    if (w.mixes_n) badges.push(`<span class="src-badge" title="有 ${w.mixes_n} 個混色調色盤存的 3MF（改色 / 轉成混色）">🎨</span>`);
    const lanes = (w.lanes3d && w.lanes3d.length) ? w.lanes3d : (w.src3d ? [w.src3d] : []);
    if (lanes.length) {
      const both = lanes.length > 1;
      badges.push(`<span class="src-badge ${lanes.length === 1 ? lanes[0] : ""}" title="3D 模型：${lanes.map((l) => SRC_TIP[l] || l).join(" ＋ ")}`
        + `${both ? `（目前檢視：${SRC_TIP[w.src3d] || ""}）` : ""}">🧊${lanes.map((l) => SRC_ICON[l] || "").join("")}</span>`);
    }
    const thumb = `<div class="thumb">${thumbImg}${canPick(w) ? `<span class="pick" title="勾選後一起轉 3D（Ctrl＋點也可以，Shift＋點連續選）">${picked.has(w.id) ? "✓" : ""}</span>` : ""}</div>`;
    const stClass = w.status === "running" ? "running" : w.status === "error" && !w.result ? "error" : w.result ? "done" : "";
    const stText = w.blending ? `🟠 ${w.blending.label} · ${w.blending.msg}`
      : w.status === "running" ? `${w.phase} · ${w.progress}%`
      : w.status === "queued" ? w.msg
      : w.status === "error" ? (w.result ? "✓ 3D 模型還在 · ⚠ 剛才的動作沒成功" : "✗ 失敗（點此看原因）")
      : w.result ? "✓ 已完成 3D 模型"
      : w.images.length ? `🖼 ${w.images.length} 張圖` : "待命";
    div.innerHTML = `${thumb}<div class="info">`
      + `<div class="t">${w.fav ? "★ " : ""}${esc(w.desc || w.name)}</div>`
      + `<div class="s ${stClass}">${esc(stText)}</div>`
      + ((w.tags && w.tags.length) || w.note ? `<div class="w-tags">${(w.tags || []).map((t) => `<span>#${esc(t)}</span>`).join("")}`
        + `${w.note ? `<span title="${esc(w.note)}">📝</span>` : ""}</div>` : "")
      + (w.status === "running" ? `<div class="mini-bar"><i style="width:${w.progress}%"></i></div>` : "")
      + `</div><div class="side">${badges.length ? `<div class="src-badges">${badges.join("")}</div>` : ""}`
      + `<button class="link open-dir" title="在檔案總管開啟這個作品的資料夾">📂</button></div>`
      + `<button class="link x" title="移除作品">✕</button>`;
    div.onmousedown = (e) => { if (e.shiftKey) e.preventDefault(); };  // Shift＋點不要反白文字
    div.ondblclick = (e) => { if (e.target.closest(".t")) { e.preventDefault(); renameFlow(w); } };  // 雙擊標題改名
    div.onclick = (e) => {
      if (e.target.closest(".pick") || ((e.ctrlKey || e.metaKey || e.shiftKey) && !e.target.closest("button"))) {
        togglePick(w, e.shiftKey);
        return;
      }
      if (e.target.closest(".open-dir")) {
        e.stopPropagation();
        openFolder(w.dir);
        return;
      }
      if (e.target.closest(".x")) {
        e.stopPropagation();
        if (w.status === "running") { toast("工作中的作品不能移除，請先停止"); return; }
        askChoice(`移除「${w.desc || w.name}」？`
          + (w.status === "queued" ? "\n（還沒開始執行的排隊工作會一併取消）" : ""), [
          { label: "取消", value: null },
          { label: "🗑 連檔案一起刪除", value: "del", kind: "danger" },
          { label: "只從清單移除", value: "list", kind: "primary", focus: true },
        ]).then((v) => {
          if (v === "list") removeWithUndo(w);
          else if (v === "del") act(removeWork(w.id, true), "已刪除作品與檔案");
        });
        return;
      }
      pickWork(w);
      renderCenter();
    };
    div.oncontextmenu = (e) => {
      selId = w.id;
      renderWorks();
      renderCenter();
      openWorkCtxMenu(e, w);
    };
    box.appendChild(div);
  }
}

function renderCenter() {
  if (!S) return;
  const w = curWork();

  // 若剛完成新的 3D 模型，自動切到 3D 檢視讓使用者馬上看到成品!
  if (w && w.result && w.result.stl && seen3d[w.id] !== w.result.stl) {
    if (seen3d[w.id] !== undefined) centerTab = "3d";
    seen3d[w.id] = w.result.stl;
  } else if (w && !seen3d[w.id]) {
    seen3d[w.id] = w.result ? w.result.stl : null;
  }

  const runningWorks = (S.works || []).filter((x) => x.status === "running");
  const runWork = (w && w.status === "running") ? w : (runningWorks[0] || null);
  const parallelWork = runningWorks.find((x) => runWork && x.id !== runWork.id) || null;

  const curImg = w && w.images && w.images.length ? (w.images[w.chosen ?? 0] || w.images[0]) : "";
  const thImg = $("tabThumbImg"), thPh = $("tabThumbPh");
  if (thImg && thPh) {
    if (curImg) {
      const u = fileUrl(curImg);
      if (thImg.getAttribute("data-src") !== u) {
        thImg.src = u;
        thImg.setAttribute("data-src", u);
      }
      thImg.classList.remove("hidden");
      thPh.classList.add("hidden");
    } else {
      thImg.classList.add("hidden");
      thPh.classList.remove("hidden");
    }
  }

  const r3 = w && w.result;
  let cur3dThumb = r3
    ? (viewMode === "ams" ? (r3.preview || r3.mid) : (r3.mid || r3.preview))
    : "";
  // 相容尚未重啟的執行中服務：從 glb_ams / glb_full 路徑直接對應同目錄下的 _3d.png / _mid.png 預覽縮圖
  if (!cur3dThumb && r3 && (r3.glb_ams || r3.glb_full)) {
    const gp = r3.glb_ams || r3.glb_full;
    const base = gp.replace(/_(ams|full)\.glb$/i, "");
    if (base !== gp) cur3dThumb = base + (viewMode === "ams" ? "_3d.png" : "_mid.png");
  }
  const th3d = $("tabThumb3d"), th3dPh = $("tabThumb3dPh");
  if (th3d && th3dPh) {
    if (cur3dThumb) {
      const u3 = fileUrl(cur3dThumb) + "&pal=" + encodeURIComponent((r3.palette || []).join(","));
      if (th3d.getAttribute("data-src") !== u3) {
        th3d.onload = () => { th3d.classList.remove("hidden"); th3dPh.classList.add("hidden"); };
        th3d.onerror = () => { th3d.classList.add("hidden"); th3dPh.classList.remove("hidden"); th3dPh.textContent = "🧊 3D 模型"; };
        th3d.src = u3;
        th3d.setAttribute("data-src", u3);
      }
    } else {
      th3d.removeAttribute("data-src");
      th3d.classList.add("hidden");
      th3dPh.classList.remove("hidden");
      th3dPh.textContent = (w && w.status === "running" && is3dPhase(w.phase)) ? "🧊 轉換中…" : "🧊 未轉 3D";
    }
  }

  $("segTab").querySelectorAll(".thumb-btn").forEach((b) => b.classList.toggle("on", b.dataset.t === centerTab));
  $("segView").classList.toggle("hidden", centerTab !== "3d" || !(w && w.result));
  $("segView").querySelectorAll("button").forEach((b) => b.classList.toggle("on", b.dataset.v === viewMode));
  {  // 「AMS 分色（N色）」: N = 目前這個模型實際分了幾色 (還沒轉 3D 時用設定的分色數)
    const nPal = (w && w.result && (w.result.palette || []).length) || (S.settings && S.settings.colors) || 16;
    const t = `AMS 分色（${nPal}色）`;
    if ($("btnViewAms").textContent !== t) $("btnViewAms").textContent = t;
  }
  const mixOn = centerTab === "mix" && !!(mixExt || (w && w.result));  // 混色檢視有檔案可以看 (作品的，或自己開的)
  $("btnMixOpen").classList.toggle("hidden", centerTab !== "mix" || mixOn);  // 有檔案時用混色裡的「載入檔案」
  $("btnFit").classList.toggle("hidden", centerTab !== "3d" || !(w && w.result));
  $("btnShot").classList.toggle("hidden", centerTab !== "3d" || !(w && w.result));
  $("btnFull3d").classList.toggle("hidden", !((centerTab === "3d" && w && w.result) || mixOn
    || (centerTab === "img" && w && w.images && w.images.length) || document.fullscreenElement));
  // 有 3D 模型就一定顯示（就算只有一份，另一份也灰著提示怎麼產生）；舊版服務沒回傳 lanes3d 時用 src3d 推
  const lanes3d = (w && w.lanes3d && w.lanes3d.length) ? w.lanes3d : (w && w.result ? [w.src3d || "local"] : []);
  $("segLane").classList.toggle("hidden", !(w && w.result) || (centerTab === "mix" && !!mixExt));
  $("segLane").querySelectorAll("button").forEach((b) => {
    const has = lanes3d.includes(b.dataset.l);
    b.classList.toggle("on", !!w && w.src3d === b.dataset.l);
    b.disabled = !has;
    b.title = has ? (b.dataset.l === "cloud" ? "看雲端（TRELLIS）轉出的 3D 模型" : "看本機 GPU 轉出的 3D 模型")
      : `還沒有${b.dataset.l === "cloud" ? "雲端" : "本機"}轉出的 3D：選${b.dataset.l === "cloud" ? "雲端 TRELLIS" : "本機混元"}引擎再轉一次，兩份會同時保留`;
  });
  $("btnBaseView").classList.toggle("hidden", centerTab !== "3d" || !(w && w.base));
  $("btnBaseView").classList.toggle("btn-primary", showBase && !!(w && w.base));
  const extMix = centerTab === "mix" && !!mixExt;  // 看的不是作品: 作品的按鈕先收起來
  $("btnOpenDir").classList.toggle("hidden", !w || extMix);
  $("btnExportZip").classList.toggle("hidden", !(w && w.result) || extMix);
  $("btnEdit3d").classList.toggle("hidden", !(w && w.result && w.result.glb_ams) || centerTab !== "3d" || ed.active);
  $("btnEdit3d").disabled = !!(w && (w.status === "running" || w.status === "queued"));
  if (ed.active && (!w || w.id !== ed.workId || centerTab !== "3d")) edExit(true);  // 換作品 / 換檢視: 結束編輯
  if (ed.active) {
    $("edRevert").disabled = !(w && w.edited3d);
    $("edBase").disabled = $("edReout").disabled = !!(w && (w.status === "running" || w.status === "queued"));
  }
  $("btnAddBase").disabled = !(w && w.result) || w.status === "running";

  $("centerPane").classList.toggle("ov3d", centerTab === "3d");  // 3D 檢視: 工具列浮在 3D 畫面上
  // 混色: 只有全螢幕時才把混色工具列填進上方中間 (一般視窗太窄，維持原本的排法: 工具列在縮圖列下面)
  const ovmix = mixOn && !!document.fullscreenElement;
  $("centerPane").classList.toggle("ovimg", centerTab === "img" && !!document.fullscreenElement);  // 平面圖全螢幕: 圖撐滿、按鈕浮著
  $("centerPane").classList.toggle("ovmix", ovmix);
  $("centerPane").classList.toggle("mixfold", mixOn && mixFold);
  $("btnMixFold").classList.toggle("hidden", !mixOn);
  $("btnMixFold").title = mixFold ? "展開上方工具列" : "收起上方工具列（3D 預覽更大）";
  $("btnMixFold").setAttribute("aria-expanded", String(!mixFold));
  mixInsets();
  $("gallery").classList.toggle("hidden", centerTab !== "img");
  $("viewer").classList.toggle("hidden", centerTab !== "3d");
  $("mixView").classList.toggle("hidden", !mixOn);
  {  // 混色縮圖: 用分色後 (AMS) 的預覽圖
    const tm = $("tabThumbMix"), tmPh = $("tabThumbMixPh");
    const p = r3 && (r3.preview || r3.mid);
    const u = p ? fileUrl(p) + "&pal=" + encodeURIComponent((r3.palette || []).join(",")) : "";
    if (u && tm.getAttribute("data-src") !== u) {
      tm.onload = () => { tm.classList.remove("hidden"); tmPh.classList.add("hidden"); };
      tm.onerror = () => { tm.classList.add("hidden"); tmPh.classList.remove("hidden"); };
      tm.src = u; tm.setAttribute("data-src", u);
    } else if (!u) {
      tm.removeAttribute("data-src"); tm.classList.add("hidden"); tmPh.classList.remove("hidden");
      tmPh.textContent = "🎨 未轉 3D";
    }
  }

  // 錯誤框與進度條
  if (w && w.status === "error") {
    $("errBox").classList.remove("hidden");
    $("errMsg").textContent = w.msg || "執行失敗";
    $("errFix").textContent = (w.result ? "這次沒有成功，原本做好的 3D 模型還在，沒有受影響。\n" : "") + (w.fix || "");
  } else {
    $("errBox").classList.add("hidden");
  }

  if (runWork) {
    const qParts = [];
    if (S.queue > 0) qParts.push(`本機待處理 ${S.queue}`);
    if (S.cloud_queue > 0) qParts.push(`雲端待處理 ${S.cloud_queue}`);
    const qTail = qParts.length ? `（${qParts.join(" · ")} · 可關視窗背景續跑）` : "（可關視窗背景續跑）";
    const who = (!w || runWork.id !== w.id) ? `【${runWork.desc || runWork.name}】` : "";
    $("busy").classList.remove("hidden");
    $("busyTitle").textContent = `${who}${runWork.phase || "處理中"}：${runWork.msg || ""}`;
    $("busyTime").textContent = fmtClock(runWork.elapsed);
    $("busyBar").style.width = `${Math.max(3, runWork.progress || 0)}%`;
    $("busyDetail").textContent = (runWork.detail || "") + (runWork.detail ? " " : "") + qTail;
    const actInfo = runWork.act;
    let actLine = actInfo
      ? `CPU ${actInfo.cpu?.toFixed?.(0) ?? 0}%` + (actInfo.gpu !== undefined ? ` · GPU ${actInfo.gpu.toFixed(0)}%（顯存 ${(actInfo.vram / 1024).toFixed(1)} GB）` : "")
      : (runWork.phase === "雲端精繪" ? "☁ 正在等待雲端 GPU 回傳高解析渲染圖…"
        : (runWork.phase === "雲端 3D" ? "☁ Hugging Face ZeroGPU 正在雲端運算 3D 模型…" : ""));
    if (parallelWork) {
      const pText = `⚡ 雙軌同步並行：【${(parallelWork.desc || parallelWork.name).slice(0, 18)}】${parallelWork.phase} · ${parallelWork.progress || 0}%`;
      actLine = actLine ? `${actLine} ｜ ${pText}` : pText;
    }
    $("busyAct").textContent = actLine;
  } else {
    $("busy").classList.add("hidden");
  }

  if (!w && centerTab !== "mix") {
    hideEmpty();
    setEmpty("✨ 準備好製作超精緻 3D 作品", "在右欄輸入角色描述（或點招牌範本／拖入平面圖片），按「🚀 一鍵」即可完成！");
    $("meta").classList.add("hidden");
    return;
  }

  if (centerTab === "img") {
    showModel(null);
    const imgs = w.images || [];
    if (!imgs.length) {
      $("gallery").innerHTML = "";
      setEmpty(
        w.status === "running"
          ? (w.phase === "本機精繪" ? "💻 本機 GPU 正在繪製 1024px 超精緻 3D 圖…" : "☁ 雲端正在繪製超精緻 3D 圖…")
          : "這個作品還沒有圖片",
        w.status === "running" ? "完成後會自動顯示在這裡" : "可在右欄點選生圖或上傳平面圖",
        w.status === "running"
      );
    } else {
      hideEmpty();
      if (changed("gal", w.id, imgs, w.chosen, w.scores, w.status, preset3d)) {
        const gal = $("gallery");
        gal.innerHTML = "";
        const pInfo = (S.presets3d || []).find((x) => x.key === preset3d);
        const pLabel = pInfo ? pInfo.name : preset3d;
        imgs.forEach((p, idx) => {
          const card = document.createElement("div");
          card.className = "cand" + (idx === w.chosen ? " sel" : "");
          const sc = w.scores && w.scores[idx] != null ? ` · 適合度 ${w.scores[idx]}` : "";
          card.innerHTML = `<img src="${fileUrl(p)}" alt="">`
            + `<span class="badge">#${idx + 1}${idx === w.chosen ? " ✓ 選中" : ""}${sc}</span>`
            + `<div class="cand-tools"><button class="fs" title="平面圖全螢幕（連同上面的工具列，還是可以切 2D / 3D / 混色；Esc 離開）">${document.fullscreenElement ? "⛶ 離開全螢幕" : "⛶ 全螢幕"}</button>`
            + `<button class="zoom" title="放大檢視高解析原圖">🔍 放大</button></div>`
            + `<div class="cand-actions">`
            + `  <button data-act="to3d" title="使用目前步驟 ④ 選中的引擎轉成 3D 模型">🧊 轉 3D（${esc(pLabel)}）</button>`
            + `  <button data-act="restyle" title="以這張圖為基礎，用雲端重新立體化精繪">🪄 立體微調</button>`
            + `  <button data-act="paint" title="送到「圖片 → 3D」分頁做手動塗色或浮雕">📤 進階塗色</button>`
            + `</div>`;
          let pickTimer = 0;
          attachZoom(card.querySelector("img"));  // 兩指捏合 / Ctrl+滾輪縮放、拖曳平移、雙擊放大還原
          card.onclick = (e) => {
            if (e.target.closest(".fs")) {
              e.stopPropagation();
              toggleCenterFullscreen();
              return;
            }
            if (e.target.closest(".zoom")) {
              e.stopPropagation();
              $("lightboxImg").src = fileUrl(p);
              lbZoom.reset();
              $("lightbox").classList.remove("hidden");
              return;
            }
            const btn = e.target.closest("[data-act]");
            if (btn) {
              e.stopPropagation();
              const a = btn.dataset.act;
              if (a === "to3d") {
                chooseImage(w.id, idx).then(() => act(makeModel(w.id, false, preset3d), `已排入轉 3D（${pLabel}）`));
              } else if (a === "restyle") {
                act(cloudGenerate(w.desc || "", {
                  style: cloudStyle, engine: cloudEngine === "flux-hf" ? "nano-banana" : cloudEngine,
                  count: 1, for3d: true, then3d: false, refPath: p, workId: w.id,
                }), "已排入雲端微調重繪");
              } else if (a === "paint") {
                window.parent.postMessage({ type: "chibi3d:to-image", path: p }, location.origin);
              }
              return;
            }
            if (idx !== w.chosen && w.status !== "running") {
              // 等一下確定不是雙擊才選圖: 選圖會重畫清單，雙擊放大就沒了
              clearTimeout(pickTimer);
              if (e.detail < 2) pickTimer = setTimeout(() => act(chooseImage(w.id, idx)), 280);
            }
          };
          gal.appendChild(card);
        });
      }
    }
    $("meta").classList.add("hidden");
  } else if (centerTab === "mix") {
    // 🎨 混色檢視: 3MF 混色調色盤 (Shadow DOM)，選中的作品 / 本機雲端那份換了就載入它的 3MF
    showModel(null);
    $("meta").classList.add("hidden");
    if (!mixOn) {
      setEmpty("尚未轉成 3D 模型", "轉好 3D 之後，這裡可以改耗材顏色、調混色比例，或轉成 CMYWK 混色專案。\n也可以直接開電腦裡的 3MF", false);
    } else {
      hideEmpty();
      syncMixer(w);
    }
  } else {
    // 3D 模型檢視模式
    if (!w.result) {
      showModel(null);
      setEmpty(
        w.status === "running" && is3dPhase(w.phase) ? "🧊 正在將平面圖轉成 3D 模型…" : "尚未轉成 3D 模型",
        w.images && w.images.length
          ? "切回「🖼 平面縮圖」點卡片上的「🧊 轉 3D」即可開始轉換"
          : "請先產生或上傳一張圖片",
        w.status === "running" && is3dPhase(w.phase)
      );
      $("meta").classList.add("hidden");
    } else {
      hideEmpty();
      resize();
      showModel(w);
      const r = w.result;
      const est = (showBase && w.estimate_base) ? w.estimate_base : w.estimate;
      const sz = (r.size_mm || []).join(" × ");
      const pal = (r.palette || []).map((c) =>
        `<span style="display:inline-block;width:14px;height:14px;border-radius:4px;background:${esc(c)};border:1px solid #fff4;vertical-align:middle" title="${esc(c)}"></span>`
      ).join(" ");
      $("meta").classList.remove("hidden");
      $("meta").innerHTML = `<b>尺寸</b> ${esc(sz)} mm`
        + ` · <b>面數</b> ${(r.faces || 0).toLocaleString()}`
        + ` · <b>水密可列印</b> ${r.watertight ? "✓ 是" : "△ 已修補"}`
        + (pal ? ` · <b>印材分色</b> ${pal}` : "")
        + (est ? ` · <b>預估耗材</b> 約 ${est.grams} g（NT$ ${est.cost}）` : "")
        + (est && est.price ? ` · <b title="材料費 × ${est.mult} ＋ 手工 NT$${est.labor}，取到 10 元；不含多色清料、運費。右鍵「🛒 做上架素材包」會附完整文案">建議售價</b> NT$ ${est.price}` : "")
        + (w.check ? ` · <b>健檢</b> <a href="#" id="lnkMetaCheck" title="點一下看細節">${CHK_ICON[w.check.level]} ${esc(w.check.summary)}</a>` : "")
        + `<span class="grow"></span>`
        + `<button class="btn btn-ghost" id="btnMetaCheck" style="padding:5px 10px;font-size:12px;margin-right:6px" title="列印前健檢：尺寸、懸空、飄浮零件、站不站得穩（Ctrl+P）">🩺 ${w.check ? "重新健檢" : "列印前健檢"}</button>`
        + `<button class="btn btn-ghost" id="btnMetaMixer" style="padding:5px 10px;font-size:12px;margin-right:6px" title="在「🎨 3MF 混色」分頁開啟這個多色 3MF：改耗材顏色、調混色，或轉成 CMYWK 混色專案">🎨 用混色調色盤開啟</button>`
        + `<button class="btn btn-primary" id="btnMetaOpen3mf" style="padding:5px 10px;font-size:12px">📂 在資料夾顯示 STL / 多色 3MF</button>`;
      const bChk = $("btnMetaCheck");
      if (bChk) bChk.onclick = () => runPrintCheck(w);
      const lChk = $("lnkMetaCheck");
      if (lChk) lChk.onclick = (ev) => { ev.preventDefault(); showCheck(w, w.check); };
      const bMix = $("btnMetaMixer");
      if (bMix) bMix.onclick = () => openInMixer(w);
      const bOpen = $("btnMetaOpen3mf");
      if (bOpen) bOpen.onclick = () => openFolder(r["3mf"] || r.stl || w.dir);
    }
  }
}

// ================================================================ 背景服務是舊版程式: 開啟 App 後問要不要重啟
// (關掉視窗再打開只會連回原本在背景跑的服務，不會換成磁碟上改過的新程式)
let askedStale = false;
async function askRestartStale(s) {
  const t0 = s.server_started ? new Date(s.server_started * 1000).toLocaleTimeString("zh-TW", { hour12: false }) : "";
  const busyN = (s.works || []).filter((w) => w.status === "running" || w.status === "queued").length;
  const msg = `目前連到的是舊的背景服務${t0 ? `（${t0} 啟動）` : ""}，程式已經更新過了。\n`
    + "要重啟成新的服務嗎？新功能要重啟後才會生效（約 2 秒，視窗會自動重新開啟）。"
    + (busyN ? `\n\n⚠ 目前有 ${busyN} 個作品正在處理或排隊，重啟會把它們停掉（之後可以再轉一次，做好的步驟會沿用）。` : "");
  const ok = await askConfirm(msg, { ok: "🔄 重啟新服務", cancel: "稍後再說", danger: busyN > 0, title: "程式已更新" });
  if (ok) window.parent.postMessage({ type: "chibi3d:restart" }, location.origin);
  else toast("之後要更新：按右上角「🔄 重啟」（底部狀態列也會提示）", 4200);
}

// ================================================================ 狀態輪詢
async function poll() {
  try {
    const s = await getState(logTotal, selId);
    S = s;
    if (s.log && s.log.length) {
      logLines.push(...s.log);
      if (logLines.length > 2000) logLines.splice(0, logLines.length - 2000);
      if (!$("dlgLog").classList.contains("hidden")) $("preLog").textContent = logLines.join("\n");
    }
    logTotal = s.log_total || 0;

    $("stEnv").textContent = `本機 3D 環境：${s.env?.label || "檢查中"}`;
    $("stStale").classList.toggle("hidden", !s.code_stale);
    if (s.code_stale && !askedStale) { askedStale = true; askRestartStale(s); }
    // 佇列狀態本身就是按鈕: 點了開佇列視窗 (細節在視窗裡看, 這裡只放重點)
    const stParts = [], nWait = (s.queue || 0) + (s.cloud_queue || 0);
    if (s.job === "run") stParts.push(`💻 ${s.local_phase || "本機"}中`);
    if (s.cloud_job === "run") stParts.push(`☁ ${s.cloud_phase || "雲端"}中`);
    if (nWait) stParts.push(`${nWait} 個排隊中`);
    const busy = stParts.length > 0;
    $("btnQueue").textContent = busy
      ? `📊 佇列${s.batch && s.batch.total > 1 ? ` ${s.batch.done}/${s.batch.total} 完成` : ""}：${stParts.join(" · ")} ▸` : "📊 佇列：待命";
    $("btnQueue").classList.toggle("on", busy);
    $("btnQueue").title = "點一下看佇列：正在做、排隊中、做完的工作" + (busy ? "\n關閉視窗仍會在背景做完，重開會自動連回" : "");
    renderQueue();
    renderExtras(s);
    renderRightOptions();
    renderWorks();
    renderCenter();
    updateActionButtons();
    updateReconvertBtn();
  } catch (e) {
    $("stEnv").textContent = "與本機服務連線中斷";
  }
}

onJobDone((ev) => {
  if (ev && ev.status === "done") {
    toast(`✓ 「${ev.name}」${ev.phase}完成！`, 3800);
  } else if (ev && ev.status === "error" && ev.msg) {  // Blender 等背景工作失敗: 原因只在這裡說
    toast(`✗ 「${ev.name}」${ev.phase}：${ev.msg}`, 7000);
  }
  const blocked = ev && ev.status === "blocked";  // TRELLIS 不能用: 原因只顯示在 TRELLIS 選項那裡
  if (preset3d === "trellis" && ev && (blocked || is3dPhase(ev.phase))) {
    refreshTrellisStatus(true);
    if (blocked) document.getElementById("trellisInlineStatus")?.scrollIntoView({ block: "center", behavior: "smooth" });
  } else if (blocked) {
    toast("TRELLIS 雲端現在不能用，這次沒有轉（選 TRELLIS 引擎可以看原因）", 4500);
  }
  poll();
});

updateModeUI();
poll();
setInterval(poll, 1100);

// 張數: 可直接輸入或按 −／＋，超出範圍自動修正，記住上次的值
for (const id of ["selCloudCount", "selBatchCloudCount"]) {
  const inp = $(id);
  const lo = +inp.min || 1, hi = +inp.max || 12;
  const fix = () => {
    const v = Math.round(Number(inp.value));
    inp.value = String(Number.isFinite(v) ? Math.max(lo, Math.min(hi, v)) : lo);
    try { localStorage.setItem("chibi3d." + id, inp.value); } catch (e) { /* 無痕模式 */ }
    updateActionButtons();
  };
  try { const saved = localStorage.getItem("chibi3d." + id); if (saved) inp.value = saved; } catch (e) { /* 無痕模式 */ }
  inp.addEventListener("change", fix);
  inp.addEventListener("input", () => { if (inp.value !== "") updateActionButtons(); });
  inp.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); inp.blur(); } });
  inp.parentElement.querySelectorAll("button[data-d]").forEach((b) => {
    b.onclick = () => { inp.value = String((parseInt(inp.value, 10) || lo) + Number(b.dataset.d)); fix(); };
  });
  fix();
}


// ================================================================ ✏ 3D 編輯: 換印材顏色 / 筆刷 / 填色 / 滴管取代
// 在 AMS 分色預覽 (減面過的 GLB，每個三角形一個印材色) 上即時編輯；每個動作用「模型座標 (mm)」記下來，
// 按「套用」送給後端 (recolor_3d → img2print --recolor --edits → apply_paint_edits 套到完整網格，重新輸出 3MF)。
// 做法移植自「圖片 → 3D」分頁 (imgto3d/web_app/web/app.js 的手動塗色)。
const ed = {
  active: false, workId: null, tool: "brush", r: 3, sel: 0,
  palette: [], add: [], ops: [], undo: [], basePal: [],
  mesh: null, labels: null, cent: null, rgb: [], adj: null, stroke: null, ring: null, lastPt: null,
};
const raycaster = new THREE.Raycaster();
const rgbOf = (h) => [1, 3, 5].map((i) => srgbToLinear(parseInt(h.slice(i, i + 2), 16) / 255));

function edEnter() {
  const w = curWork();
  if (!w || !w.result || !w.result.glb_ams) return;
  if (w.status === "running" || w.status === "queued") { toast("這個作品正在處理中，等一下再編輯"); return; }
  Object.assign(ed, { active: true, workId: w.id, ops: [], add: [], undo: [], sel: 0, adj: null, stroke: null,
    basePal: [...(w.result.palette || [])], palette: [...(w.result.palette || [])] });
  showBase = false;
  $("editBar").classList.remove("hidden");
  edSetTool(ed.tool);
  if (viewMode !== "ams") {  // 塗色要在分色預覽上做
    viewMode = "ams";
    loadedKey = "";
    renderCenter();  // 載入完成後會呼叫 edInit
  } else if (model) edInit();
  edSwatches();
  renderCenter();
}

function edExit(reload) {
  ed.active = false; ed.mesh = null; ed.labels = null; ed.stroke = null;
  if (ed.ring) { scene.remove(ed.ring); ed.ring = null; }
  $("editBar").classList.add("hidden");
  $("edReplaceMenu").classList.add("hidden");
  controls.enabled = true;
  if (reload) { loadedKey = ""; showModel(curWork()); }
}

// 模型載入後: 讀出每個三角形目前是哪個印材，算三角形中心 (模型座標)
function edInit() {
  let mesh = null;
  model && model.traverse((o) => { if (!mesh && o.isMesh && o.geometry.attributes.color) mesh = o; });
  if (!mesh) { toast("找不到分色模型，無法編輯"); edExit(false); return; }
  if (mesh.geometry.index) mesh.geometry = mesh.geometry.toNonIndexed();
  const geo = mesh.geometry, pos = geo.attributes.position, col0 = geo.attributes.color;
  const nv = pos.count, nf = nv / 3;
  const col = new THREE.BufferAttribute(new Float32Array(nv * 3), 3);
  for (let i = 0; i < nv; i++) col.setXYZ(i, col0.getX(i), col0.getY(i), col0.getZ(i));
  geo.setAttribute("color", col);
  const base = ed.basePal.map(rgbOf);
  const labels = new Int16Array(nf), cent = new Float32Array(nf * 3);
  for (let f = 0; f < nf; f++) {
    const r = col.getX(f * 3), g = col.getY(f * 3), b = col.getZ(f * 3);
    let best = 0, bd = 1e9;
    base.forEach((c, i) => { const d = (c[0] - r) ** 2 + (c[1] - g) ** 2 + (c[2] - b) ** 2; if (d < bd) { bd = d; best = i; } });
    labels[f] = best;
    for (let k = 0; k < 3; k++) cent[f * 3 + k] = (pos.getComponent(f * 3, k) + pos.getComponent(f * 3 + 1, k) + pos.getComponent(f * 3 + 2, k)) / 3;
  }
  Object.assign(ed, { mesh, labels, cent, adj: null });
  edRecolorAll();
  if (!ed.ring) {
    ed.ring = new THREE.Mesh(new THREE.RingGeometry(0.82, 1, 48),
      new THREE.MeshBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0.9, depthTest: false, side: THREE.DoubleSide }));
    ed.ring.renderOrder = 999; ed.ring.visible = false; scene.add(ed.ring);
  }
  edUpdateCur();
}

function edRecolorAll() {
  if (!ed.mesh) return;
  ed.rgb = ed.palette.map(rgbOf);
  const col = ed.mesh.geometry.attributes.color, L = ed.labels;
  for (let f = 0; f < L.length; f++) edSetFace(col, f, L[f]);
  col.needsUpdate = true;
}
function edSetFace(col, f, lab) { const c = ed.rgb[lab]; for (let k = 0; k < 3; k++) col.setXYZ(f * 3 + k, c[0], c[1], c[2]); }

function edPushUndo() {
  ed.undo.push({ labels: ed.labels ? ed.labels.slice() : null, ops: ed.ops.length, palette: [...ed.palette], add: [...ed.add] });
  if (ed.undo.length > 40) ed.undo.shift();
}
function edUndo() {
  const u = ed.undo.pop();
  if (!u) { toast("沒有可以復原的動作"); return; }
  if (u.labels) ed.labels = u.labels;
  ed.ops.length = u.ops; ed.palette = u.palette; ed.add = u.add;
  if (ed.sel >= ed.palette.length) ed.sel = 0;
  edRecolorAll(); edSwatches();
}

// 滑鼠位置 → 模型上的點 (模型座標 = 預覽 GLB 座標 = 完整網格座標，單位 mm)
function edPick(e) {
  if (!ed.mesh) return null;
  const rc = renderer.domElement.getBoundingClientRect();
  raycaster.setFromCamera(new THREE.Vector2(((e.clientX - rc.left) / rc.width) * 2 - 1, -((e.clientY - rc.top) / rc.height) * 2 + 1), camera);
  const h = raycaster.intersectObject(ed.mesh, false)[0];
  if (!h) return null;
  return { face: h.faceIndex, world: h.point, local: ed.mesh.worldToLocal(h.point.clone()),
    normal: h.face.normal.clone().transformDirection(ed.mesh.matrixWorld) };
}

function edBrushAt(p) {
  const { cent, labels } = ed, col = ed.mesh.geometry.attributes.color, r2 = ed.r * ed.r, L = ed.sel;
  for (let f = 0; f < labels.length; f++) {
    const dx = cent[f * 3] - p.x, dy = cent[f * 3 + 1] - p.y, dz = cent[f * 3 + 2] - p.z;
    if (dx * dx + dy * dy + dz * dz <= r2 && labels[f] !== L) { labels[f] = L; edSetFace(col, f, L); }
  }
  col.needsUpdate = true;
}

// 油漆桶: 預覽網格的頂點不共用，用頂點座標找相鄰三角形
function edBuildAdj() {
  const pos = ed.mesh.geometry.attributes.position, nv = pos.count, ids = new Int32Array(nv), map = new Map();
  for (let i = 0; i < nv; i++) {
    const k = `${Math.round(pos.getX(i) * 1000)},${Math.round(pos.getY(i) * 1000)},${Math.round(pos.getZ(i) * 1000)}`;
    let id = map.get(k); if (id === undefined) { id = map.size; map.set(k, id); } ids[i] = id;
  }
  const nu = map.size, cnt = new Int32Array(nu + 1);
  for (let i = 0; i < nv; i++) cnt[ids[i] + 1]++;
  for (let i = 0; i < nu; i++) cnt[i + 1] += cnt[i];
  const faces = new Int32Array(nv), fill = cnt.slice(0, nu);
  for (let i = 0; i < nv; i++) faces[fill[ids[i]]++] = (i / 3) | 0;
  ed.adj = { ids, start: cnt, faces };
}
function edFillAt(seed) {
  if (!ed.adj) edBuildAdj();
  const { ids, start, faces } = ed.adj, labels = ed.labels, from = labels[seed], L = ed.sel;
  if (from === L) return;
  const col = ed.mesh.geometry.attributes.color, stack = [seed];
  labels[seed] = L; edSetFace(col, seed, L);
  while (stack.length) {
    const f = stack.pop();
    for (let k = 0; k < 3; k++) {
      const v = ids[f * 3 + k];
      for (let j = start[v]; j < start[v + 1]; j++) {
        const g = faces[j];
        if (labels[g] === from) { labels[g] = L; edSetFace(col, g, L); stack.push(g); }
      }
    }
  }
  col.needsUpdate = true;
}

function edReplaceLabel(a, b) {
  if (a === b) return;
  edPushUndo();
  ed.ops.push({ type: "replace", from: a, to: b });
  const col = ed.mesh.geometry.attributes.color, labels = ed.labels;
  for (let f = 0; f < labels.length; f++) if (labels[f] === a) { labels[f] = b; edSetFace(col, f, b); }
  col.needsUpdate = true;
  toast(`AMS #${a + 1} 的區塊都改成 AMS #${b + 1} 了（套用後印材會少一個）`);
}
function edAddColor(hex) {
  ed.palette.push(hex); ed.add.push(hex); ed.rgb = ed.palette.map(rgbOf);
  return ed.palette.length - 1;
}

let edColorCb = null;
function edChooseColor(initial, cb) { edColorCb = cb; $("edColorPick").value = initial; $("edColorPick").click(); }
$("edColorPick").addEventListener("change", (e) => { const cb = edColorCb; edColorCb = null; if (cb) cb(e.target.value.toUpperCase()); });

function edShowReplaceMenu(a, x, y) {
  const m = $("edReplaceMenu");
  m.innerHTML = `<div class="rm-title">把 <i style="background:${ed.palette[a]}"></i> AMS #${a + 1} 全部取代成：</div>`
    + ed.palette.map((c, i) => (i === a ? "" : `<button data-to="${i}"><i style="background:${c}"></i>AMS #${i + 1}　${c}</button>`)).join("")
    + `<button data-to="new"><i style="background:conic-gradient(red,yellow,lime,cyan,blue,magenta,red)"></i>新顏色…</button>`
    + `<button data-to="cancel" style="color:var(--muted)">取消</button>`;
  m.classList.remove("hidden");
  m.style.left = Math.min(x + 8, innerWidth - 240) + "px";
  m.style.top = Math.max(8, Math.min(y + 8, innerHeight - m.offsetHeight - 8)) + "px";
  m.onclick = (e) => {
    const b = e.target.closest("button"); if (!b) return;
    m.classList.add("hidden");
    if (b.dataset.to === "cancel") return;
    if (b.dataset.to === "new") {
      edChooseColor(ed.palette[a], (hex) => { edPushUndo(); const i = edAddColor(hex); ed.undo.pop(); edReplaceLabel(a, i); edSwatches(); });
      return;
    }
    edReplaceLabel(a, +b.dataset.to); edSwatches();
  };
}

function edSetTool(t) {
  ed.tool = t;
  $("edTools").querySelectorAll("button").forEach((b) => b.classList.toggle("on", b.dataset.t === t));
  $("edSizeBox").style.display = t === "brush" ? "" : "none";
  $("edHint").textContent = {
    brush: "左鍵在模型上拖曳塗色（[ ] 調筆刷大小）；在空白處拖曳旋轉、右鍵平移、滾輪縮放",
    fill: "左鍵點模型：把相連的同色區塊整塊換成目前顏色",
    pick: "左鍵點模型上的顏色：選擇要把那個印材全部取代成哪個顏色",
  }[t];
  if (ed.ring) ed.ring.visible = false;
}
function edUpdateCur() {
  const c = ed.palette[ed.sel] || "#FFFFFF";
  $("edCurChip").style.background = c; $("edCurName").textContent = `AMS #${ed.sel + 1}`;
  if (ed.ring) ed.ring.material.color.set(c);
}

// 印材清單: 點 = 選要塗的顏色；✎ = 把這個印材整個換色；＋ = 新增一個印材顏色
function edSwatches() {
  const box = $("edSwatches");
  box.innerHTML = ed.palette.map((c, i) => `<button type="button" class="${i === ed.sel ? "sel" : ""}" data-i="${i}" title="點一下選這個顏色來塗；✎ 把這個印材整個換色">`
      + `<i style="background:${c}"></i>#${i + 1}${i >= ed.basePal.length ? "（新）" : ""}<span class="ed" data-edit="${i}">✎</span></button>`).join("")
    + (ed.palette.length < 16 ? `<button type="button" data-add="1" title="新增一個印材顏色（最多 16 個）">＋ 新增</button>` : "");
  edUpdateCur();
}
$("edSwatches").onclick = (e) => {
  const ex = e.target.closest("[data-edit]"), b = e.target.closest("button");
  if (!b) return;
  if (ex) {
    const i = +ex.dataset.edit;
    edChooseColor(ed.palette[i], (hex) => { if (hex === ed.palette[i]) return; edPushUndo(); ed.palette[i] = hex; edRecolorAll(); edSwatches(); });
    return;
  }
  if (b.dataset.add) {
    edChooseColor("#FFFFFF", (hex) => { edPushUndo(); ed.sel = edAddColor(hex); edSwatches(); });
    return;
  }
  ed.sel = +b.dataset.i; edSwatches();
};

$("btnEdit3d").onclick = () => edEnter();
$("edTools").onclick = (e) => { const b = e.target.closest("button"); if (b) edSetTool(b.dataset.t); };
$("edBrush").oninput = (e) => { ed.r = +e.target.value; $("edBrushVal").textContent = `${ed.r} mm`; };
$("edUndo").onclick = () => edUndo();
$("edCancel").onclick = async () => {
  if ((ed.ops.length || ed.palette.join() !== ed.basePal.join()) && !(await askConfirm("放棄這次的換色與塗色？", { ok: "放棄", danger: true }))) return;
  edExit(true);
  renderCenter();
};
$("edApply").onclick = async () => {
  const w = curWork(); if (!w) return;
  if (!ed.ops.length && ed.palette.join() === ed.basePal.join()) { edExit(true); renderCenter(); return; }
  const ok = await act(recolor3d(w.id, ed.palette, { add: ed.add, ops: ed.ops }), "套用中：重新輸出分色後 3MF（幾秒到幾十秒）…");
  if (ok === undefined) return;  // 失敗 (act 已顯示原因)
  edExit(false);
  renderCenter();
};
$("edBase").onclick = () => { const w = curWork(); if (w) act(addBase(w.id), "已排入底座／掛環加工"); };
$("errClose").onclick = () => { const w = curWork(); if (w) act(dismissError(w.id)); };
$("edReout").onclick = async () => {
  const w = curWork(); if (!w) return;
  const st = S && S.settings ? S.settings : {};
  if (!(await askConfirm(`用目前設定重新輸出這份 3D？\n分色 ${st.colors} 色 · 高度 ${st.height} mm\n\n去背、形狀、AI 貼圖都沿用，只重做封口、分色、輸出 STL / 3MF。`
    + (w.edited3d ? "\n⚠ 這份 3D 的換色 / 塗色會被新的結果蓋掉。" : ""), { ok: "🔁 重新輸出" }))) return;
  edExit(false);
  act(reoutput3d(w.id), "已排入重新輸出（沿用形狀與貼圖）");
};
$("edRevert").onclick = async () => {
  const w = curWork(); if (!w) return;
  if (!(await askConfirm("丟掉這份 3D 所有的換色 / 塗色，回到轉換時的原始結果？", { ok: "⟲ 還原", danger: true }))) return;
  edExit(false);
  act(revert3d(w.id), "已排入還原原始結果");
};
addEventListener("keydown", (e) => {
  if (!ed.active || e.target.closest?.("input, textarea")) return;
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "z") { e.preventDefault(); edUndo(); }
  if (e.key === "Escape") $("edReplaceMenu").classList.add("hidden");
  if (e.key === "[" || e.key === "]") {
    ed.r = Math.max(0.5, Math.min(15, ed.r + (e.key === "]" ? 0.5 : -0.5)));
    $("edBrush").value = ed.r; $("edBrushVal").textContent = `${ed.r} mm`;
  }
});

// 滑鼠: 點在模型上 = 塗色 (擋掉旋轉)；點在空白處 = 照常旋轉
{
  const cvs = renderer.domElement;
  cvs.addEventListener("pointerdown", (e) => {
    if (!ed.active || e.button !== 0) return;
    $("edReplaceMenu").classList.add("hidden");
    const h = edPick(e); if (!h) return;
    e.stopImmediatePropagation(); e.preventDefault();
    const pt = [h.local.x, h.local.y, h.local.z].map((v) => +v.toFixed(2));
    if (ed.tool === "brush") {
      edPushUndo();
      ed.stroke = { type: "brush", label: ed.sel, r: ed.r, pts: [pt] };
      ed.ops.push(ed.stroke);
      ed.lastPt = h.local; edBrushAt(h.local);
      controls.enabled = false; cvs.setPointerCapture(e.pointerId);
    } else if (ed.tool === "fill") {
      edPushUndo();
      ed.ops.push({ type: "fill", label: ed.sel, pt });
      edFillAt(h.face);
    } else if (ed.tool === "pick") {
      edShowReplaceMenu(ed.labels[h.face], e.clientX, e.clientY);
    }
  }, { capture: true });
  let moveQueued = null;
  cvs.addEventListener("pointermove", (e) => {
    if (!ed.active || !ed.mesh) return;
    if (moveQueued) { moveQueued = e; return; }
    moveQueued = e;
    requestAnimationFrame(() => {
      const ev = moveQueued; moveQueued = null;
      const h = edPick(ev);
      if (ed.ring) {
        ed.ring.visible = !!h && ed.tool === "brush";
        if (h) { ed.ring.position.copy(h.world); ed.ring.lookAt(h.world.clone().add(h.normal)); ed.ring.scale.setScalar(ed.r); }
      }
      if (ed.stroke && h && h.local.distanceTo(ed.lastPt) >= ed.r * 0.35) {
        ed.stroke.pts.push([h.local.x, h.local.y, h.local.z].map((v) => +v.toFixed(2)));
        ed.lastPt = h.local; edBrushAt(h.local);
      }
    });
  });
  const endStroke = () => { if (ed.stroke) { ed.stroke = null; controls.enabled = true; } };
  cvs.addEventListener("pointerup", endStroke);
  cvs.addEventListener("pointercancel", endStroke);
  cvs.addEventListener("pointerleave", () => { if (ed.ring) ed.ring.visible = false; });
}


// ================================================================ 好用的小功能：改名、復原移除、健檢、截圖、提示音、快捷鍵、空間與備份、導覽、貼上圖片
const fmtBytes = (n) => (n >= 1073741824 ? `${(n / 1073741824).toFixed(2)} GB` : n >= 1048576 ? `${(n / 1048576).toFixed(1)} MB`
  : n >= 1024 ? `${Math.round(n / 1024)} KB` : `${n} B`);
const CHK_ICON = { ok: "🟢", warn: "🟡", bad: "🔴" };

// 提示列帶一個按鈕（例如「↶ 復原」）
function toastAction(msg, label, fn, ms = 8000) {
  const t = $("toast");
  t.textContent = msg;
  const b = document.createElement("button");
  b.className = "t-act";
  b.textContent = label;
  b.onclick = () => { t.classList.add("hidden"); fn(); };
  t.appendChild(b);
  t.classList.remove("hidden");
  clearTimeout(toast.h);
  toast.h = setTimeout(() => t.classList.add("hidden"), ms);
}

// ---------- ✏ 改名
async function renameFlow(w) {
  if (!w) return;
  const v = await askText("新的作品名稱（清單上顯示的名字；資料夾和檔名不會變）：", { value: w.desc || w.name, ok: "改名", title: "✏ 改名" });
  if (v == null || v === (w.desc || w.name)) return;
  if (!v) { toast("名稱不能是空的"); return; }
  act(renameWork(w.id, v), `已改名為「${v}」`);
}

// ---------- ↶ 從清單移除後可以復原
function removeWithUndo(w) {
  const name = w.desc || w.name;
  removeWork(w.id, false).then(() => {
    sfx("swoosh");
    poll();
    toastAction(`已從清單移除「${name}」（檔案還在）`, "↶ 復原", () =>
      act(undoRemove(w.id), `已復原「${name}」`).then(() => { sfx("rewind"); selId = w.id; poll(); }));
  }).catch((e) => toast(e.message || String(e), 5000));
}

// ---------- 🩺 列印前健檢
async function runPrintCheck(w) {
  if (!w || !w.result) { toast("要先轉成 3D 才能健檢"); return; }
  toast("🩺 健檢中…（約 5 秒）", 8000);
  try {
    const r = await printCheck(w.id);
    toast(`${CHK_ICON[r.level]} ${r.summary}`, 3000);
    sfx(r.level);
    showCheck(w, r);
    poll();
  } catch (e) { toast(e.message || String(e), 6000); }
}
function showCheck(w, r) {
  if (!r) return;
  const items = r.items.map((it) => `<div class="chk-item ${it.level}"><b>${CHK_ICON[it.level]} ${esc(it.title)}</b>`
    + `<div class="d">${esc(it.detail)}</div>${it.fix ? `<div class="f">👉 ${esc(it.fix)}</div>` : ""}</div>`).join("");
  const btns = [{ label: "關閉", value: null, kind: "primary", focus: true }];
  const st = (S.settings || {});
  if (r.items.some((it) => it.key === "stable" && it.level !== "ok") && !w.base && (st.base_shape !== "none" || st.loop))
    btns.unshift({ label: "🧱 用右欄的設定加底座", value: "base" });
  askChoice(`<b>${CHK_ICON[r.level]} ${esc(r.summary)}</b><div style="color:var(--muted);font-size:12px">檢查的是：${esc(r.which)}</div>`
    + `<div class="chk-list">${items}</div>`, btns, { title: `🩺 列印前健檢：${w.desc || w.name}`, html: true, wide: true })
    .then((v) => { if (v === "base") act(addBase(w.id), "已排入加底座"); });
}

// ---------- 📷 3D 截圖（存檔＋複製到剪貼簿）
async function takeShot() {
  const w = curWork();
  if (!w || centerTab !== "3d") { toast("切到 3D 檢視才能截圖"); return; }
  renderer.render(scene, camera);  // 沒開 preserveDrawingBuffer: 剛畫完馬上讀
  sfx("shutter");
  const url = renderer.domElement.toDataURL("image/png");
  let copied = false;
  try {
    const blob = await (await fetch(url)).blob();
    await navigator.clipboard.write([new ClipboardItem({ "image/png": blob })]);
    copied = true;
  } catch { /* 剪貼簿不能用就只存檔 */ }
  act(saveScreenshot(w.id, url), (p) => `📷 已存截圖${copied ? "，也複製到剪貼簿了（可以直接貼到 LINE）" : ""}`)
    .then((p) => { if (p) toastAction(`📷 已存截圖${copied ? "，也複製到剪貼簿了" : ""}`, "📂 打開資料夾", () => openFolder(p), 6000); });
}

// ---------- 🔊 音效（全部用 WebAudio 即時合成，不用音檔）＋背景時的 Windows 通知
const sound = {
  on: localStorage.getItem("ultra.sound") !== "0",
  vol: +(localStorage.getItem("ultra.vol") || 0.6),
  ui: localStorage.getItem("ultra.uiSfx") === "1",      // 一般操作的小聲「滴」
  notify: localStorage.getItem("ultra.notify") !== "0",
};
let audioCtx = null, master = null;
function ac() {
  if (!audioCtx) {
    audioCtx = new AudioContext();
    master = audioCtx.createGain();
    master.connect(audioCtx.destination);
  }
  if (audioCtx.state === "suspended") audioCtx.resume();
  master.gain.value = sound.vol;
  return audioCtx;
}
// 一個音: 頻率 (可滑音到 f2)、波形、開始時間、長度、音量
function tone(f, { f2 = 0, type = "sine", at = 0, dur = 0.25, vol = 0.12, attack = 0.012 } = {}) {
  const c = ac(), t = c.currentTime + at;
  const o = c.createOscillator(), g = c.createGain();
  o.type = type;
  o.frequency.setValueAtTime(f, t);
  if (f2) o.frequency.exponentialRampToValueAtTime(f2, t + dur);
  g.gain.setValueAtTime(0.0001, t);
  g.gain.linearRampToValueAtTime(vol, t + attack);
  g.gain.exponentialRampToValueAtTime(0.0001, t + dur);
  o.connect(g).connect(master);
  o.start(t); o.stop(t + dur + 0.05);
}
// 一段雜訊 (快門、刷掉)
function noise({ at = 0, dur = 0.12, vol = 0.15, hp = 1200, lp = 8000 } = {}) {
  const c = ac(), t = c.currentTime + at;
  const buf = c.createBuffer(1, Math.ceil(c.sampleRate * dur), c.sampleRate), d = buf.getChannelData(0);
  for (let i = 0; i < d.length; i++) d[i] = (Math.random() * 2 - 1) * (1 - i / d.length);
  const src = c.createBufferSource(), h = c.createBiquadFilter(), l = c.createBiquadFilter(), g = c.createGain();
  src.buffer = buf; h.type = "highpass"; h.frequency.value = hp; l.type = "lowpass"; l.frequency.value = lp; g.gain.value = vol;
  src.connect(h).connect(l).connect(g).connect(master);
  src.start(t);
}
const SFX = {
  done: () => [660, 880, 1320].forEach((f, i) => tone(f, { at: i * 0.11, dur: 0.35 })),                  // 一般完成
  model: () => {                                                                                          // 3D 模型做好: 小號角
    [523, 659, 784, 1047].forEach((f, i) => tone(f, { at: i * 0.1, dur: 0.3, type: "triangle", vol: 0.13 }));
    tone(1047, { at: 0.42, dur: 0.7, type: "triangle", vol: 0.1 }); tone(1568, { at: 0.42, dur: 0.7, vol: 0.05 });
  },
  error: () => { tone(330, { f2: 220, type: "square", dur: 0.22, vol: 0.05 }); tone(247, { f2: 165, type: "square", at: 0.2, dur: 0.3, vol: 0.05 }); },
  tick: () => tone(1500, { dur: 0.06, vol: 0.05, type: "triangle" }),                                   // 一般操作成功
  pop: () => tone(420, { f2: 900, dur: 0.12, vol: 0.12 }),                                               // 加入佇列
  sparkle: () => [1568, 2093, 2637, 3136].forEach((f, i) => tone(f, { at: i * 0.05, dur: 0.25, vol: 0.05 })),  // 收藏
  swoosh: () => { noise({ dur: 0.25, vol: 0.12, hp: 600, lp: 4000 }); tone(600, { f2: 180, dur: 0.25, vol: 0.05 }); },  // 移除
  rewind: () => tone(300, { f2: 900, dur: 0.22, vol: 0.08, type: "triangle" }),                         // 復原
  shutter: () => { noise({ dur: 0.05, vol: 0.25, hp: 2000 }); noise({ at: 0.08, dur: 0.07, vol: 0.18, hp: 1500 }); },  // 截圖
  ok: () => { tone(880, { dur: 0.15 }); tone(1175, { at: 0.12, dur: 0.3 }); },                          // 健檢: 綠燈
  warn: () => { tone(740, { dur: 0.18, type: "triangle" }); tone(740, { at: 0.22, dur: 0.18, type: "triangle" }); },  // 黃燈
  bad: () => tone(196, { dur: 0.5, type: "sawtooth", vol: 0.05 }),                                       // 紅燈
  beep: () => tone(1000, { dur: 0.08, vol: 0.08, type: "square" }),                                     // 倒數
  start: () => { tone(392, { dur: 0.12 }); tone(523, { at: 0.08, dur: 0.18 }); },                       // 開始背景工作
};
function sfx(name, ui = false) {
  if (!sound.on || (ui && !sound.ui) || !SFX[name]) return;
  try { SFX[name](); } catch { /* 沒有音效裝置 */ }
}
function renderSoundBtn() {
  $("btnSound").textContent = sound.on ? (sound.vol > 0.5 ? "🔊" : "🔉") : "🔇";
  $("btnSound").title = sound.on ? `音效：開（音量 ${Math.round(sound.vol * 100)}%）· 點一下設定` : "音效：關 · 點一下設定";
}
$("btnSound").onclick = async () => {
  const demo = [["done", "完成"], ["model", "3D 做好"], ["error", "失敗"], ["pop", "排入佇列"], ["sparkle", "收藏"],
    ["swoosh", "移除"], ["rewind", "復原"], ["shutter", "截圖"], ["ok", "健檢 🟢"], ["warn", "健檢 🟡"], ["bad", "健檢 🔴"], ["beep", "倒數"]];
  const html = `<label style="display:flex;gap:8px;align-items:center;margin:4px 0"><input type="checkbox" id="sfxOn" ${sound.on ? "checked" : ""}> 開啟音效</label>`
    + `<label style="display:flex;gap:8px;align-items:center;margin:8px 0">音量 <input type="range" id="sfxVol" min="0.05" max="1" step="0.05" value="${sound.vol}" style="flex:1"> <span id="sfxVolTxt">${Math.round(sound.vol * 100)}%</span></label>`
    + `<label style="display:flex;gap:8px;align-items:center;margin:4px 0"><input type="checkbox" id="sfxUi" ${sound.ui ? "checked" : ""}> 一般操作也有小聲的「滴」（改名、存檔、設定…）</label>`
    + `<label style="display:flex;gap:8px;align-items:center;margin:4px 0"><input type="checkbox" id="sfxNotify" ${sound.notify ? "checked" : ""}> 視窗在背景時，工作完成跳出 Windows 通知</label>`
    + `<div style="margin-top:10px;font-size:12.5px;color:var(--muted)">試聽：</div><div style="display:flex;flex-wrap:wrap;gap:5px;margin-top:5px">`
    + demo.map(([k, t]) => `<button data-sfx="${k}" style="font-size:12px;padding:3px 9px;border-radius:7px;border:1px solid var(--line-2);background:var(--panel-2);color:var(--text);cursor:pointer">▶ ${t}</button>`).join("")
    + `</div>`;
  await askChoice(html, [{ label: "完成", value: true, kind: "primary" }], {
    title: "🔊 音效與通知", html: true, wide: true,
    onMount: (box) => {
      const save = () => {
        sound.on = box.querySelector("#sfxOn").checked;
        sound.vol = +box.querySelector("#sfxVol").value;
        sound.ui = box.querySelector("#sfxUi").checked;
        sound.notify = box.querySelector("#sfxNotify").checked;
        box.querySelector("#sfxVolTxt").textContent = Math.round(sound.vol * 100) + "%";
        localStorage.setItem("ultra.sound", sound.on ? "1" : "0");
        localStorage.setItem("ultra.vol", String(sound.vol));
        localStorage.setItem("ultra.uiSfx", sound.ui ? "1" : "0");
        localStorage.setItem("ultra.notify", sound.notify ? "1" : "0");
        if (master) master.gain.value = sound.vol;
        renderSoundBtn();
      };
      box.querySelectorAll("input").forEach((i) => i.addEventListener("input", save));
      box.querySelector("#sfxVol").addEventListener("change", () => sfx("done"));
      box.querySelector("#sfxNotify").addEventListener("change", (e) => {
        if (e.target.checked && "Notification" in window && Notification.permission === "default") Notification.requestPermission();
      });
      box.querySelectorAll("[data-sfx]").forEach((b) => (b.onclick = () => {
        const was = sound.on; sound.on = true; sfx(b.dataset.sfx); sound.on = was;
      }));
    },
  });
};
renderSoundBtn();
onJobDone((ev) => {
  if (!ev || !["done", "error"].includes(ev.status)) return;
  sfx(ev.status === "error" ? "error" : is3dPhase(ev.phase) || ev.phase === "轉 3D" ? "model" : "done");
  if (sound.notify && document.hidden && "Notification" in window && Notification.permission === "granted") {
    try {
      new Notification(ev.status === "done" ? `✓ ${ev.phase}完成` : `✗ ${ev.phase}失敗`,
        { body: ev.name || "", icon: "icon.png", silent: true });
    } catch { /* 有些環境不支援 */ }
  }
});

// ---------- ⌨ 快捷鍵
const KEYS = [
  ["F1", "使用說明"], ["?", "這個快捷鍵一覽"], ["↑ ↓", "切換作品"], ["Ctrl+F", "搜尋作品"], ["F2", "改名"],
  ["Delete", "從清單移除（可以復原）"], ["Ctrl+E", "匯出作品包 ZIP"], ["Ctrl+P", "列印前健檢"],
  ["Ctrl+Shift+S", "3D 截圖（存檔＋複製）"], ["Ctrl+V", "貼上圖片 → 平面圖片轉 3D"],
  ["Ctrl / Shift＋點", "多選作品一起轉 3D"], ["[ ]", "3D 編輯：筆刷變小／變大"], ["Ctrl+Z", "3D 編輯、混色：復原"], ["Esc", "關閉選單、對話框、全螢幕"],
];
function showKeys() {
  askChoice(`<table class="keys-tbl">${KEYS.map(([k, d]) => `<tr><td>${k.split(" ").map((x) => `<kbd>${esc(x)}</kbd>`).join(" ")}</td><td>${esc(d)}</td></tr>`).join("")}</table>`,
    [{ label: "關閉", value: null, kind: "primary", focus: true }], { title: "⌨ 鍵盤快捷鍵", html: true, wide: true });
}
$("btnKeys").onclick = showKeys;
const typing = (e) => { const t = e.target; return t && (t.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName)); };
document.addEventListener("keydown", (e) => {
  if (document.querySelector(".cdlg-mask")) return;  // 對話框開著: 交給對話框
  const k = e.key.toLowerCase(), w = curWork();
  if (e.ctrlKey && !e.shiftKey && k === "f") { e.preventDefault(); $("txtFind").focus(); $("txtFind").select(); return; }
  if (typing(e)) return;
  if (e.key === "?" ) { e.preventDefault(); showKeys(); }
  else if (e.key === "F2" && w) { e.preventDefault(); renameFlow(w); }
  else if (e.key === "Delete" && w) {
    e.preventDefault();
    if (w.status === "running") { toast("工作中的作品不能移除，請先停止"); return; }
    askConfirm(`從清單移除「${w.desc || w.name}」？\n檔案會留在硬碟，之後也可以按「復原」放回來。`, { ok: "從清單移除" })
      .then((ok) => { if (ok) removeWithUndo(w); });
  } else if (e.ctrlKey && !e.shiftKey && k === "e" && w) { e.preventDefault(); if (w.result) exportZip(w); else toast("要先轉成 3D 才能匯出"); }
  else if (e.ctrlKey && !e.shiftKey && k === "p" && w) { e.preventDefault(); runPrintCheck(w); }
  else if (e.ctrlKey && e.shiftKey && k === "s") { e.preventDefault(); takeShot(); }
});

// ---------- 📋 Ctrl+V 貼上圖片 → 平面圖片轉 3D
document.addEventListener("paste", async (e) => {
  if (typing(e) && !(e.clipboardData && [...e.clipboardData.items].some((it) => it.type.startsWith("image/")))) return;
  const item = e.clipboardData && [...e.clipboardData.items].find((it) => it.type.startsWith("image/"));
  if (!item) return;
  e.preventDefault();
  const f = item.getAsFile();
  if (!f) return;
  try {
    const info = await readFileData(new File([f], f.name && f.name !== "image.png" ? f.name : `貼上的圖片_${Date.now()}.png`, { type: f.type }));
    uiMode = "2d"; updateModeUI();
    upload2dFile = info;
    $("img2d").src = info.preview;
    $("lbl2d").textContent = info.name;
    $("dz2dEmpty").classList.add("hidden");
    $("dz2dPreview").classList.remove("hidden");
    toast("📋 已貼上圖片：右欄選做法，按下面的按鈕就能轉 3D");
  } catch (err) { toast(err.message || String(err)); }
});

// ---------- 🧹 空間與備份
$("btnSpace").onclick = async () => {
  let u, bk;
  try { [u, bk] = await Promise.all([storageUsage(), listBackups()]); } catch (e) { toast(e.message || String(e)); return; }
  const can = u.orphans.bytes + u.logs.bytes + u.reports.bytes;
  const row = (t, x, note = "") => `<tr><td>${t}${note ? `<div style="color:var(--muted);font-size:11.5px">${note}</div>` : ""}</td><td>${x.count.toLocaleString()} 個 · ${fmtBytes(x.bytes)}</td></tr>`;
  const html = `<table class="space-tbl">`
    + row("📁 作品資料夾", u.works, "圖片、STL、3MF、.blend…（不會動）")
    + row("🧊 3D 預覽快取", u.previews, "3D 檢視、改色、加底座要用（不會動）")
    + row("🗑 沒有作品在用的快取", u.orphans, "作品已經刪掉、超過 1 天的快取")
    + row("📋 3 天前的日誌", u.logs) + row("📦 問題回報 zip", u.reports)
    + `</table><div style="font-size:12.5px;color:var(--muted)">清理的檔案會丟到資源回收筒，後悔還能救回來。</div>`
    + `<div style="margin-top:14px;font-weight:600">🛟 作品清單每日備份（保留 7 天）</div>`
    + (bk.length ? `<table class="space-tbl">${bk.map((b) => `<tr><td>${b.date}（${b.count} 個作品）</td><td><button data-bk="${esc(b.name)}">還原這一天</button></td></tr>`).join("")}</table>`
      : `<div style="font-size:12.5px;color:var(--muted);margin-top:6px">還沒有備份（每天第一次存檔時自動備份一份）</div>`);
  const v = await askChoice(html, [
    { label: "關閉", value: null },
    { label: can ? `🧹 清理 ${fmtBytes(can)}` : "沒有可以清理的", value: can ? "clean" : null, kind: can ? "primary" : "" },
  ], {
    title: "🧹 空間與備份", html: true, wide: true,
    onMount: (box, done) => box.querySelectorAll("[data-bk]").forEach((b) => (b.onclick = () => done("bk:" + b.dataset.bk))),
  });
  if (v === "clean") act(cleanStorage(), (r) => `🧹 已清理 ${r.files} 個檔案（${fmtBytes(r.bytes)}），在資源回收筒`);
  else if (v && v.startsWith("bk:")) {
    const name = v.slice(3);
    if (await askConfirm(`用 ${name.slice(-8, -4)}-${name.slice(-4, -2)}-${name.slice(-2)} 的備份還原作品清單？\n目前的清單會先另存一份，不會刪任何作品檔案。`, { ok: "還原" }))
      act(restoreBackup(name), (n) => `🛟 已還原作品清單（${n} 個作品）`);
  }
};

// ---------- 排序、篩選（記住上次的選擇）
for (const id of ["selSort", "selFilter"]) {
  const saved = localStorage.getItem("ultra." + id);
  if (saved && [...$(id).options].some((o) => o.value === saved)) $(id).value = saved;
  $(id).onchange = () => { localStorage.setItem("ultra." + id, $(id).value); renderWorks(); };
}

// ---------- 👋 第一次使用導覽（看過就不再出現；說明頁可以再看）
const TOUR = [
  ["#txtDesc", "① 在這裡用一句話描述想要的角色（中文就可以），或按「🎲 隨機角色」。"],
  ["#btnOneClick", "② 按這顆一鍵產生超精緻圖，接著自動轉成 3D 模型。"],
  ["#works", "③ 做好的作品都在這裡。右鍵有更多功能：改名、健檢、匯出、Blender…"],
  ["#btnLog", "④ 遇到問題看這裡的執行日誌；任何時候按 F1 打開使用說明、按 ? 看快捷鍵。"],
];
function startTour(step = 0) {
  document.querySelectorAll(".tour-hi").forEach((x) => x.classList.remove("tour-hi"));
  document.querySelector(".tour-tip")?.remove();
  if (step >= TOUR.length) { localStorage.setItem("ultra.tourDone", "1"); return; }
  const [sel, text] = TOUR[step];
  const el = sel.split(",").map((q) => document.querySelector(q.trim())).find((x) => x && x.offsetParent);
  if (!el) { startTour(step + 1); return; }
  el.classList.add("tour-hi");
  el.scrollIntoView({ block: "nearest" });
  const tip = document.createElement("div");
  tip.className = "tour-tip";
  tip.innerHTML = `<div>${esc(text)}</div><div class="row2"><span>${step + 1} / ${TOUR.length}</span>`
    + `<button data-a="skip">略過</button><button class="p" data-a="next">${step + 1 < TOUR.length ? "下一步" : "開始使用"}</button></div>`;
  document.body.appendChild(tip);
  const r = el.getBoundingClientRect(), tw = tip.offsetWidth, th = tip.offsetHeight;
  let x = r.right + 12, y = r.top;
  if (x + tw > innerWidth - 8) x = Math.max(8, r.left - tw - 12);
  if (x < 8) { x = Math.min(innerWidth - tw - 8, Math.max(8, r.left)); y = r.bottom + 10; }
  if (y + th > innerHeight - 8) y = Math.max(8, r.top - th - 10);
  Object.assign(tip.style, { left: x + "px", top: y + "px" });
  tip.querySelector('[data-a="skip"]').onclick = () => startTour(TOUR.length);
  tip.querySelector('[data-a="next"]').onclick = () => startTour(step + 1);
}
window.addEventListener("message", (e) => {  // 說明頁的「再看一次導覽」
  if (e.origin === location.origin && e.data && e.data.type === "chibi3d:tour") startTour(0);
});
setTimeout(() => { if (!localStorage.getItem("ultra.tourDone") && !document.querySelector(".cdlg-mask")) startTour(0); }, 2500);


// ================================================================ 第二批：備註標籤、多選批次、做完後睡眠／關機、硬碟空間、作品集、3D 檢視工具
// ---------- 📝 備註與標籤
async function noteFlow(w) {
  let ta = null, tg = null;
  const v = await askChoice(`給「${esc(w.desc || w.name)}」寫備註（例如列印設定、客人、要改的地方），和標籤（用空白或逗號分開）：`, [
    { label: "取消", value: null }, { label: "儲存", value: "ok", kind: "primary" },
  ], {
    title: "📝 備註與標籤", html: true, wide: true,
    onMount: (box) => {
      ta = document.createElement("textarea");
      ta.className = "note-ta"; ta.value = w.note || ""; ta.placeholder = "例如：0.08 mm 層高、PETG 支撐、王小姐的訂單、耳朵要再厚一點…";
      tg = document.createElement("input");
      tg.className = "cdlg-input"; tg.value = (w.tags || []).map((t) => "#" + t).join(" ");
      tg.placeholder = "#訂單 #聖誕節 #已印";
      const known = (S.tags || []).slice(0, 12).map(([t]) => `<a href="#" data-t="${esc(t)}" style="color:var(--pink);margin-right:6px">#${esc(t)}</a>`).join("");
      const hint = document.createElement("div");
      hint.style.cssText = "font-size:12px;color:var(--muted);margin-top:6px";
      hint.innerHTML = known ? `常用標籤（點一下加入）：${known}` : "標籤可以在清單上方的篩選選單用來只看某一類作品";
      hint.querySelectorAll("[data-t]").forEach((a) => (a.onclick = (e) => {
        e.preventDefault();
        if (!tg.value.includes("#" + a.dataset.t)) tg.value = (tg.value + " #" + a.dataset.t).trim();
      }));
      box.querySelector(".cdlg-msg").after(ta, tg, hint);
      ta.focus();
    },
  });
  if (v !== "ok") return;
  const tags = tg.value.split(/[\s,，、]+/).map((t) => t.replace(/^#/, "").trim()).filter(Boolean);
  act(setNote(w.id, ta.value, tags), "📝 已儲存備註與標籤");
}

// ---------- ☑ 多選批次
$("pickActions").onclick = async (e) => {
  const b = e.target.closest("[data-b]");
  if (!b) return;
  const ids = [...picked], n = ids.length, a = b.dataset.b;
  if (!n) return;
  if (a === "portfolio") { portfolioFlow(ids); return; }
  if (a === "remove" && !(await askConfirm(`從清單移除選取的 ${n} 個作品？\n檔案會留在硬碟（每日備份也可以還原清單）。`, { ok: "從清單移除" }))) return;
  const label = { fav: "加入收藏", check: "列印前健檢", export: "匯出作品包", remove: "從清單移除" }[a];
  toast(`☑ ${label}中…（${n} 個${a === "check" ? "，每個約 5 秒" : ""}）`, 60000);
  try {
    const r = await batchWorks(ids, a);
    if (a === "remove") { picked.clear(); }
    poll();
    if (a === "check" && r.results.length) {
      const icon = { ok: "🟢", warn: "🟡", bad: "🔴" };
      askChoice(r.results.map((x) => `${icon[x.level]} ${x.name}\n   ${x.summary}`).join("\n")
        + (r.fail ? `\n\n${r.fail} 個沒辦法健檢（${r.why}）` : ""), [{ label: "關閉", value: null, kind: "primary" }],
      { title: `🩺 批次健檢結果（${r.ok} 個）`, wide: true });
    } else {
      toast(`☑ ${label}：成功 ${r.ok} 個${r.fail ? `，${r.fail} 個沒成功（${r.why}）` : ""}`, 5000);
    }
    if (a === "export" && r.ok) openFolder((S.settings && S.settings.out) || "");
  } catch (err) { toast(err.message || String(err), 6000); }
};

// ---------- 🖼 作品集網站
async function portfolioFlow(ids = null) {
  const favN = (S.works || []).filter((w) => w.fav && w.result).length;
  const selN = ids ? ids.length : picked.size;
  const choices = [{ label: "取消", value: null }];
  if (selN) choices.push({ label: `用選取的 ${selN} 個`, value: "sel", kind: "primary" });
  if (favN) choices.push({ label: `用收藏 ★ 的 ${favN} 個`, value: "fav", kind: selN ? "" : "primary" });
  if (choices.length === 1) { toast("先把作品加入收藏 ★，或在清單多選幾個（Ctrl＋點）"); return; }
  const v = await askChoice("做一個作品集網站：首頁是作品卡片，點進去可以 360° 轉著看 3D。\n"
    + "做好會用瀏覽器打開，資料夾也可以整包放上 GitHub Pages、Netlify 等免費網站空間。\n"
    + "還沒做過 3D 分享網頁、3D 模型照的作品，第一次每個要多花約 30 秒（需要 Blender），之後就很快。", choices, { title: "🖼 作品集網站" });
  if (!v) return;
  const title = await askText("作品集的標題：", { value: localStorage.getItem("ultra.portfolioTitle") || "我的 3D 公仔作品集", ok: "開始做" });
  if (title == null) return;
  localStorage.setItem("ultra.portfolioTitle", title);
  act(makePortfolio(v === "sel" ? (ids || [...picked]) : null, title), (r) => `🖼 開始做作品集（${r.count} 個作品），做好會用瀏覽器打開`);
}
$("btnPortfolio").onclick = () => portfolioFlow(picked.size ? [...picked] : null);

// ---------- ⏻ 做完後睡眠／關機、💾 硬碟空間、標籤篩選選項
const AFTER_TXT = { none: "不動作", sleep: "睡眠", shutdown: "關機" };
$("btnPower").onclick = async () => {
  const cur = (S.power && S.power.after) || "none";
  const v = await askChoice("佇列裡的工作全部做完之後：\n（會先倒數 60 秒，可以取消；做一次就恢復成「不動作」）\n\n"
    + "另外，有工作在跑的時候，程式會自動防止電腦睡著，不用改 Windows 的電源設定。", [
    { label: "取消", value: null },
    { label: "不動作", value: "none", kind: cur === "none" ? "primary" : "" },
    { label: "😴 睡眠", value: "sleep", kind: cur === "sleep" ? "primary" : "" },
    { label: "⏻ 關機", value: "shutdown", kind: cur === "shutdown" ? "danger" : "" },
  ], { title: "⏻ 做完後" });
  if (v) act(setAfterQueue(v), `⏻ 做完後：${AFTER_TXT[v]}`);
};
let cdEl = null;
function renderExtras(s) {
  const pw = s.power || {};
  $("btnPower").textContent = `⏻ 做完後：${AFTER_TXT[pw.after] || "不動作"}${pw.awake ? " ☕" : ""}`;
  $("btnPower").classList.toggle("on", pw.after && pw.after !== "none");
  $("btnPower").title = (pw.awake ? "☕ 有工作在跑：正在防止電腦睡著\n" : "") + "佇列做完後要不要讓電腦睡眠或關機";
  if (pw.countdown > 0) {
    if (!cdEl) {
      cdEl = document.createElement("div");
      cdEl.className = "countdown";
      document.body.appendChild(cdEl);
    }
    if (pw.countdown <= 10 && pw.countdown !== renderExtras.lastCd) sfx("beep");  // 最後 10 秒每秒「嗶」
    renderExtras.lastCd = pw.countdown;
    cdEl.innerHTML = `⏻ 佇列做完了：<b>${pw.countdown}</b> 秒後${pw.after === "shutdown" ? "關機" : "睡眠"}<button>取消</button>`;
    cdEl.querySelector("button").onclick = () => act(cancelAfterQueue(), "已取消");
  } else if (cdEl) { cdEl.remove(); cdEl = null; }
  const free = s.disk_free;
  const low = typeof free === "number" && free < 3 * 1073741824;
  $("stDisk").classList.toggle("hidden", !low);
  if (low) {
    $("stDisk").textContent = `⚠ 硬碟只剩 ${fmtBytes(free)}`;
    $("stDisk").title = "作品存放的磁碟快滿了：轉 3D、Blender 可能會失敗。按「🧹 空間與備份」清理，或在「📁 儲存位置」換到別的磁碟";
  }
  if (s.portfolio) $("btnPortfolio").textContent = `🖼 作品集 ${s.portfolio.done}/${s.portfolio.total}…`;
  else $("btnPortfolio").textContent = "🖼 作品集";
  if (changed("tagopts", s.tags)) {  // 篩選選單加上標籤
    const sel = $("selFilter"), cur = sel.value || localStorage.getItem("ultra.selFilter") || "all";
    sel.querySelectorAll("option[data-tag]").forEach((o) => o.remove());
    for (const [t, n] of s.tags || []) {
      const o = document.createElement("option");
      o.value = "#" + t; o.textContent = `#${t}（${n}）`; o.dataset.tag = "1";
      sel.appendChild(o);
    }
    if ([...sel.options].some((o) => o.value === cur)) sel.value = cur;
  }
}

// ---------- 👀 3D 檢視工具：自動旋轉、尺寸、背景、視角
const vt = document.createElement("div");
vt.className = "vtools";
vt.innerHTML = `<button data-v="spin" title="自動旋轉">⟳</button><button data-v="dims" title="顯示尺寸（外框＋寬深高）">📏</button>`
  + `<button data-v="bg" title="背景：深色／淺灰／白（截圖時很好用）">🌗</button><hr>`
  + `<button data-v="front" title="正面">正</button><button data-v="side" title="側面">側</button>`
  + `<button data-v="back" title="背面">背</button><button data-v="top" title="上方">上</button>`;
host.appendChild(vt);
const vdims = document.createElement("div");
vdims.className = "vdims hidden";
host.appendChild(vdims);
const view = { spin: localStorage.getItem("ultra.spin") === "1", dims: localStorage.getItem("ultra.dims") === "1",
  bg: +(localStorage.getItem("ultra.bg") || 0) };
const BGS = [null, 0xe5e7eb, 0xffffff];
let boxHelper = null, boxFor = null;
function applyView() {
  controls.autoRotate = view.spin;
  controls.autoRotateSpeed = 2.0;
  scene.background = BGS[view.bg] == null ? null : new THREE.Color(BGS[view.bg]);
  vt.querySelector('[data-v="spin"]').classList.toggle("on", view.spin);
  vt.querySelector('[data-v="dims"]').classList.toggle("on", view.dims);
  vt.querySelector('[data-v="bg"]').classList.toggle("on", view.bg > 0);
  if (boxHelper && (!view.dims || boxFor !== modelBox || !model)) { scene.remove(boxHelper); boxHelper = null; boxFor = null; }
  if (view.dims && model && modelBox && !boxHelper) {
    boxHelper = new THREE.Box3Helper(modelBox.clone(), 0xf472b6);
    boxFor = modelBox;
    scene.add(boxHelper);
  }
  const show = view.dims && model && modelBox;
  vdims.classList.toggle("hidden", !show);
  if (show) {
    const z = modelBox.getSize(new THREE.Vector3());
    vdims.textContent = `📏 寬 ${z.x.toFixed(1)} × 深 ${z.z.toFixed(1)} × 高 ${z.y.toFixed(1)} mm`;
  }
}
function viewFrom(dir) {
  if (!modelBox) return;
  const size = modelBox.getSize(new THREE.Vector3()), c = modelBox.getCenter(new THREE.Vector3());
  const vf = THREE.MathUtils.degToRad(camera.fov) / 2;
  const dist = (Math.max(size.x, size.y, size.z) / 2) / Math.tan(vf) * 1.35 + Math.max(size.x, size.z) / 2;
  const to = c.clone().add(dir.clone().normalize().multiplyScalar(dist));
  const from = camera.position.clone(), tFrom = controls.target.clone(), t0 = performance.now();
  view.spin = false; applyView();
  const step = (now) => {
    const k = Math.min(1, (now - t0) / 420), e = 1 - Math.pow(1 - k, 3);
    camera.position.lerpVectors(from, to, e);
    controls.target.lerpVectors(tFrom, c, e);
    if (k < 1) requestAnimationFrame(step);
  };
  requestAnimationFrame(step);
}
vt.onclick = (e) => {
  const b = e.target.closest("[data-v]");
  if (!b) return;
  const v = b.dataset.v;
  if (v === "spin") { view.spin = !view.spin; localStorage.setItem("ultra.spin", view.spin ? "1" : "0"); }
  else if (v === "dims") { view.dims = !view.dims; localStorage.setItem("ultra.dims", view.dims ? "1" : "0"); }
  else if (v === "bg") { view.bg = (view.bg + 1) % BGS.length; localStorage.setItem("ultra.bg", String(view.bg)); }
  else viewFrom({ front: new THREE.Vector3(0, 0.12, 1), side: new THREE.Vector3(1, 0.12, 0),
    back: new THREE.Vector3(0, 0.12, -1), top: new THREE.Vector3(0, 1, 0.001) }[v]);
  applyView();
};
renderer.domElement.addEventListener("pointerdown", () => { if (view.spin) { view.spin = false; applyView(); } });
setInterval(() => { if (boxFor !== modelBox || (view.dims && !boxHelper && model)) applyView(); }, 500);  // 換模型時更新外框
applyView();
