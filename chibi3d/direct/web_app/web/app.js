// Chibi3D Direct 介面: 描述 / 隨機 -> 角色規格 (可逐項調整) -> 捏塑 -> 3D 預覽
import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import {
  chooseOutputDir, chooseVenv, fetchState, fetchStaticInfo, fileUrl, installEnvironment, openInExplorer,
  randomCharacter, removeWork, saveSettings, startSculpt, stopJob, understandDescription,
} from "./api.js";

const $ = (id) => document.getElementById(id);
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
let toastTimer;
function toast(msg, ms = 2600) {
  const t = $("toast"); t.textContent = msg; t.classList.remove("hidden");
  clearTimeout(toastTimer); toastTimer = setTimeout(() => t.classList.add("hidden"), ms);
}

let S = null;          // 最新狀態 (/api/state)
let OPT = {};          // 規格的選項
let SPLITS = [];       // 可拆件的選項
let cur = null;        // 目前編輯中的規格
let lastText = "";     // 上次解析的描述 (換一組細節用)
let selId = null;      // 選中的作品
let viewMode = "full";
let explode = false;   // 拆件的作品: 顯示拆開的樣子
let logTotal = 0;
let busyUnderstand = false;

// ================================================================ 3D 檢視器
const host = $("viewer");
const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
renderer.outputColorSpace = THREE.SRGBColorSpace;
host.appendChild(renderer.domElement);
const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(32, 1, 1, 5000);
camera.position.set(0, 60, 260);
const controls = new OrbitControls(camera, renderer.domElement);
controls.enableDamping = true; controls.dampingFactor = 0.08; controls.target.set(0, 40, 0);
// three.js r155 起燈光是物理單位 (漫射會除以 π): 乘回 π, 正面受光處才會等於模型存的顏色
const LIGHT = Math.PI;
scene.add(new THREE.HemisphereLight(0xffffff, 0x8a95ad, 0.58 * LIGHT));
const key = new THREE.DirectionalLight(0xffffff, 0.58 * LIGHT); key.position.set(150, 240, 220); scene.add(key);
const fill = new THREE.DirectionalLight(0xffffff, 0.24 * LIGHT); fill.position.set(-200, 120, -150); scene.add(fill);

let bed = null;
function buildBed(size) {
  if (bed) scene.remove(bed);
  bed = new THREE.Group();
  const plate = new THREE.Mesh(new THREE.PlaneGeometry(size, size),
    new THREE.MeshStandardMaterial({ color: 0x0f1a2e, roughness: 0.95, transparent: true, opacity: 0.85 }));
  plate.rotation.x = -Math.PI / 2; plate.position.y = -0.3; bed.add(plate);
  const grid = new THREE.GridHelper(size, Math.round(size / 10), 0x2f7d63, 0x1b2a44);
  grid.material.transparent = true; grid.material.opacity = 0.7; bed.add(grid);
  scene.add(bed);
  $("bedChip").textContent = `參考熱床：${size} × ${size} mm`;
}
buildBed(256);

let model = null, modelBox = null, loadedKey = "";
const VIEW_DIRS = { full: [0, 0.08, 1], iso: [1, 0.55, 1.15], left: [-1, 0.12, 0], back: [0, 0.12, -1] };
function fitView(which = "full", animate = true) {
  if (!modelBox) return;
  [...$("segCam").children].forEach((b) => b.classList.toggle("on", b.dataset.c === which));
  const size = modelBox.getSize(new THREE.Vector3()), c = modelBox.getCenter(new THREE.Vector3());
  const dir = new THREE.Vector3(...(VIEW_DIRS[which] || VIEW_DIRS.full)).normalize();
  const vf = THREE.MathUtils.degToRad(camera.fov) / 2, hf = Math.atan(Math.tan(vf) * camera.aspect);
  const up = new THREE.Vector3(0, 1, 0);
  const right = new THREE.Vector3().crossVectors(up, dir).normalize(), up2 = new THREE.Vector3().crossVectors(dir, right);
  const half = size.clone().multiplyScalar(0.5);
  const ext = (a) => Math.abs(a.x) * half.x + Math.abs(a.y) * half.y + Math.abs(a.z) * half.z;
  const dist = Math.max(ext(up2) / Math.tan(vf), ext(right) / Math.tan(hf)) * 1.15 + ext(dir);
  const to = c.clone().add(dir.multiplyScalar(dist));
  if (!animate) { camera.position.copy(to); controls.target.copy(c); return; }
  const from = camera.position.clone(), tFrom = controls.target.clone(), t0 = performance.now();
  const stepA = (now) => {
    const k = Math.min(1, (now - t0) / 450), e = 1 - Math.pow(1 - k, 3);
    camera.position.lerpVectors(from, to, e); controls.target.lerpVectors(tFrom, c, e);
    if (k < 1) requestAnimationFrame(stepA);
  };
  requestAnimationFrame(stepA);
}

// 腳下柔和的接觸陰影 (一張放射狀漸層貼圖)
const shadow = (() => {
  const c = document.createElement("canvas"); c.width = c.height = 128;
  const g = c.getContext("2d"), grd = g.createRadialGradient(64, 64, 4, 64, 64, 64);
  grd.addColorStop(0, "rgba(0,0,0,0.55)"); grd.addColorStop(1, "rgba(0,0,0,0)");
  g.fillStyle = grd; g.fillRect(0, 0, 128, 128);
  const m = new THREE.Mesh(new THREE.PlaneGeometry(1, 1),
    new THREE.MeshBasicMaterial({ map: new THREE.CanvasTexture(c), transparent: true, depthWrite: false }));
  m.rotation.x = -Math.PI / 2; m.position.y = 0.05; m.visible = false; scene.add(m);
  return m;
})();
function placeShadow(box) {
  const s = box.getSize(new THREE.Vector3()), c = box.getCenter(new THREE.Vector3());
  shadow.scale.set(s.x * 1.5, s.z * 1.5, 1); shadow.position.set(c.x, 0.05, c.z); shadow.visible = true;
}
const rim = new THREE.DirectionalLight(0xffe0f0, 0.8 * LIGHT); rim.position.set(-120, 160, -220); scene.add(rim);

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

const loader = new GLTFLoader();
function setEmpty(title, sub, loading = false) {
  const el = $("empty");
  el.classList.remove("hidden"); el.classList.toggle("loading", loading);
  el.querySelector(".empty-title").textContent = title;
  el.querySelector(".empty-sub").textContent = sub;
}
function showModel(w) {
  const r = w && w.result;
  const ex = explode && r && r.glb_exploded;
  const path = r && (ex ? (viewMode === "ams" ? r.glb_exploded_ams : r.glb_exploded)
    : (viewMode === "ams" ? r.glb_ams : r.glb_full || r.glb_ams));
  const keyNow = path ? `${path}|${viewMode}|${r.sec}` : `none|${w ? w.id + w.status : ""}`;
  if (keyNow === loadedKey) return;
  loadedKey = keyNow;
  if (!path) {
    if (model) { scene.remove(model); model = null; modelBox = null; }
    if (w && w.status === "running") setEmpty("捏塑中…", "幾秒到十幾秒就好", true);
    else if (!w) setEmpty("還沒有作品", "在右邊輸入描述或按「隨機角色」，再按「捏出來」");
    else setEmpty("沒有模型", w.status === "error" ? "這次捏塑失敗了，看下方「執行日誌」" : "按右下角「更新目前作品」重新捏一次");
    return;
  }
  const first = !model;
  loader.load(fileUrl(path, Date.now()), (g) => {
    if (loadedKey !== keyNow) return;
    $("empty").classList.add("hidden");
    if (model) scene.remove(model);
    model = new THREE.Group();
    g.scene.traverse((o) => {
      if (!o.isMesh) return;
      if (!o.geometry.attributes.normal) o.geometry.computeVertexNormals();
      convertGeoColorsToLinear(o.geometry);
      // 搪膠公仔的質感: 微亮的透明漆
      model.add(new THREE.Mesh(o.geometry, new THREE.MeshPhysicalMaterial({
        vertexColors: true, roughness: 0.5, clearcoat: 0.55, clearcoatRoughness: 0.35, sheen: 0.2 })));
    });
    model.rotation.x = -Math.PI / 2;  // 模型是 Z 朝上 (列印座標), Three.js 是 Y 朝上
    scene.add(model);
    model.updateMatrixWorld(true);
    const b0 = new THREE.Box3().setFromObject(model, true), c0 = b0.getCenter(new THREE.Vector3());
    model.position.set(-c0.x, -b0.min.y, -c0.z);
    model.updateMatrixWorld(true);
    modelBox = new THREE.Box3().setFromObject(model, true);
    placeShadow(modelBox);
    if (first) fitView("full", false);
  }, undefined, (err) => {
    if (loadedKey === keyNow) setEmpty("3D 模型載入失敗", `檔案可能被移動或刪除了（${err && err.message ? err.message : err}）`);
  });
}
function resize() {
  const w = host.clientWidth, h = host.clientHeight;
  renderer.setSize(w, h); camera.aspect = w / h; camera.updateProjectionMatrix();
}
new ResizeObserver(resize).observe(host); resize();
renderer.setAnimationLoop(() => { controls.update(); renderer.render(scene, camera); });

$("segView").onclick = (e) => {
  const b = e.target.closest("button"); if (!b) return;
  viewMode = b.dataset.v;
  [...$("segView").children].forEach((x) => x.classList.toggle("on", x === b));
  showModel(curWork());
};
$("segCam").onclick = (e) => { const b = e.target.closest("button"); if (b) fitView(b.dataset.c); };
$("segExplode").onclick = (e) => {
  const b = e.target.closest("button"); if (!b) return;
  explode = b.dataset.x === "1";
  [...$("segExplode").children].forEach((x) => x.classList.toggle("on", x === b));
  showModel(curWork());
  setTimeout(() => fitView("full"), 300);
};

// ================================================================ 規格表單
// [群組, [[路徑, 名稱, 種類]]]; 種類: select / color / check / range / text / multi
const FORM = [
  ["角色", [["subject", "名稱", "text"], ["kind", "類型", "select"], ["skin", "膚色 / 毛色", "color"],
    ["head", "頭的大小", "range"], ["legs", "下半身", "select"], ["belly", "露肚子（動物）", "check"]]],
  ["身形", [["form", "身形（動物）", "select"], ["build", "體型", "select"], ["head_shape", "頭形", "select"],
    ["shell", "烏龜殼（四腳）", "check"]]],
  ["頭部", [["hair.style", "髮型", "select"], ["hair.color", "髮色", "color"], ["ears", "耳朵", "select"],
    ["horn", "角", "select"], ["tail", "尾巴", "select"], ["muzzle", "嘴套", "select"]]],
  ["表情", [["face.eyes", "眼睛", "select"], ["face.eye_color", "眼睛顏色", "color"], ["face.mouth", "嘴巴", "select"],
    ["face.blush", "腮紅", "check"], ["face.patch", "黑眼圈（熊貓）", "check"]]],
  ["服裝", [["outfit.type", "衣服", "select"], ["outfit.pattern", "花紋", "select"], ["outfit.color", "主色", "color"], ["outfit.accent", "配色", "color"],
    ["shoes", "鞋子 / 底座", "color"]]],
  ["帽子、道具、姿勢", [["hat.type", "帽子", "select"], ["hat.color", "帽子顏色", "color"], ["hold.type", "手上拿", "select"],
    ["hold.color", "道具顏色", "color"], ["extras", "配件", "multi"], ["pose", "姿勢", "select"], ["base", "圓形底座", "check"]]],
];
const getP = (o, p) => p.split(".").reduce((a, k) => (a == null ? a : a[k]), o);
function setP(o, p, v) { const ks = p.split("."); let d = o; ks.slice(0, -1).forEach((k) => (d = d[k] = d[k] || {})); d[ks.at(-1)] = v; }

function renderForm() {
  const f = $("specForm");
  if (!cur) { f.innerHTML = ""; return; }
  f.innerHTML = FORM.map(([g, fields]) => `<div class="group"><div class="group-title">${g}</div>${fields.map(([p, name, kind]) => {
    const v = getP(cur, p);
    let ctl = "";
    if (kind === "select") ctl = `<select data-p="${p}">${(OPT[p] || []).map(([k, n]) => `<option value="${k}" ${k === v ? "selected" : ""}>${esc(n)}</option>`).join("")}</select>`;
    else if (kind === "color") ctl = `<input type="color" data-p="${p}" value="${v || "#888888"}" list="palette">`;
    else if (kind === "check") ctl = `<input type="checkbox" data-p="${p}" ${v ? "checked" : ""}>`;
    else if (kind === "range") ctl = `<input type="range" data-p="${p}" min="0.85" max="1.25" step="0.01" value="${v}"><span class="val">${Number(v).toFixed(2)}</span>`;
    else if (kind === "text") ctl = `<input type="text" data-p="${p}" value="${esc(v)}">`;
    else if (kind === "multi") ctl = `<div class="multi">${(OPT[p] || []).map(([k, n]) => `<label><input type="checkbox" data-multi="${p}" value="${k}" ${(v || []).includes(k) ? "checked" : ""}>${esc(n)}</label>`).join("")}</div>`;
    return `<div class="field"><label>${name}</label><div class="ctl">${ctl}</div></div>`;
  }).join("")}</div>`).join("");
  $("seed").value = cur.seed;
}
$("specForm").addEventListener("input", (e) => {
  const el = e.target;
  if (!cur) return;
  if (el.dataset.multi) {
    const p = el.dataset.multi;
    setP(cur, p, [...document.querySelectorAll(`[data-multi="${p}"]:checked`)].map((x) => x.value));
  } else if (el.dataset.p) {
    const p = el.dataset.p;
    const v = el.type === "checkbox" ? el.checked : el.type === "range" ? Number(el.value) : el.value;
    setP(cur, p, v);
    if (el.type === "range") el.nextElementSibling.textContent = Number(el.value).toFixed(2);
  }
  $("specDesc").textContent = "（已修改）";
});
$("seed").onchange = () => { if (cur) cur.seed = parseInt($("seed").value, 10) || 1; };

function setSpec(spec, desc, found) {
  cur = spec;
  renderForm();
  $("specDesc").textContent = desc || "";
  $("specDesc").title = desc || "";
  if (found !== undefined) $("found").innerHTML = found.length ? found.map((w) => `<span>${esc(w)}</span>`).join("") : `<span>沒有認得的詞，全部隨機</span>`;
}
// 理解描述: 本地語言模型 + 關鍵字字典 (第一次要載入模型, 約 10 秒)
async function parse(seed) {
  const text = $("desc").value.trim();
  if (!text) { toast("先輸入描述，或按「隨機角色」"); return false; }
  if (busyUnderstand) return false;
  lastText = text;
  busyUnderstand = true;
  const llmOn = $("useLlm").checked;
  $("understood").textContent = llmOn ? "正在理解描述…（第一次要載入語言模型，約 10 秒）" : "正在比對關鍵字…";
  $("btnGenerate").disabled = $("btnParse").disabled = true;
  try {
    const r = await understandDescription(text, seed);
    setSpec(r.spec, r.desc, r.found);
    $("understood").textContent = "理解成：" + r.desc + (r.llm ? "" : `（只用關鍵字${r.llm_note ? "：" + r.llm_note : ""}）`);
    return true;
  } catch (e) {
    $("understood").textContent = "理解失敗：" + e; return false;
  } finally {
    busyUnderstand = false;
    $("btnGenerate").disabled = $("btnParse").disabled = false;
  }
}
async function generate() {
  if (S && S.job) { toast("正在捏塑，等這個完成"); return; }
  if (await parse()) await sculpt(false);
}
$("btnGenerate").onclick = generate;
async function randomize() {
  lastText = "";
  const r = await randomCharacter();
  setSpec(r.spec, r.desc, []);
  $("found").innerHTML = "";
  $("desc").value = r.desc;
  $("understood").textContent = "隨機角色：" + r.desc;
}
$("btnParse").onclick = () => parse();
$("btnRandom").onclick = randomize;
$("btnReroll").onclick = () => (lastText ? parse(Math.floor(Math.random() * 1e6)) : randomize());
$("desc").addEventListener("keydown", (e) => { if (e.key === "Enter" && (e.ctrlKey || !e.shiftKey)) { e.preventDefault(); generate(); } });

// ================================================================ 捏塑
async function sculpt(update) {
  if (S && S.job) { await stopJob(); return; }
  if (!cur) { toast("先解析描述或按「隨機角色」"); return; }
  if (!S || !S.env.ok) { toast("Python 環境還沒準備好（看左下角）"); return; }
  const r = await startSculpt(cur, update ? selId : undefined);
  if (!r.ok) { toast(r.error || "無法開始"); return; }
  selId = r.id; loadedKey = "";
}
$("btnSculpt").onclick = () => sculpt(false);
$("btnUpdate").onclick = () => sculpt(true);

// ================================================================ 作品 / 狀態
const curWork = () => S && S.works.find((w) => w.id === selId);
const ST = { idle: "未完成", queued: "等待中", running: "捏塑中", done: "完成", error: "失敗" };
function renderWorks() {
  $("workCount").textContent = S.works.length;
  $("works").innerHTML = S.works.map((w) => {
    const img = w.result && w.result.preview ? `<img src="${fileUrl(w.result.preview, w.result.sec)}">` : `<div class="ph">?</div>`;
    const st = w.status === "running" ? `${w.msg || "捏塑中"} ${w.progress}%` : (w.msg && w.status !== "done" ? w.msg : ST[w.status] || "");
    return `<div class="work ${w.id === selId ? "sel" : ""}" data-id="${w.id}">${img}<div><div class="w-name">${esc(w.desc || w.name)}</div>
      <div class="w-st ${w.status}">${esc(st)}</div></div><button class="del" data-del="${w.id}" title="從清單移除（檔案保留）">✕</button></div>`;
  }).join("");
}
$("works").onclick = async (e) => {
  const del = e.target.closest("[data-del]");
  if (del) { await removeWork(del.dataset.del); if (selId === del.dataset.del) selId = null; poll(); return; }
  const it = e.target.closest(".work"); if (!it) return;
  selId = it.dataset.id; renderAll();
};
function renderResult() {
  const w = curWork(), r = w && w.result;
  $("resultBox").classList.toggle("hidden", !w);
  if (!w) return;
  $("resDesc").textContent = w.desc || "";
  $("resPal").innerHTML = r ? r.palette.map((c, i) => `<span style="background:${c}" title="印材 ${i + 1}：${c}，佔表面 ${Math.round((r.share[i] || 0) * 100)}%"><b>${i + 1}</b></span>`).join("") : "";
  $("resInfo").textContent = r ? `${r.size_mm.join(" × ")} mm · ${r.faces.toLocaleString()} 面 · ${r.watertight ? "水密" : "不水密"} · ${r.sec} 秒` : "";
  const pcs = (r && r.pieces) || [];
  $("resPieces").innerHTML = pcs.length ? `<span>拆成 ${pcs.length} 件，用卡榫組裝：</span>` + pcs.map((p) =>
    `<span class="${p.watertight ? "" : "bad"}" title="${p.size_mm.join(" × ")} mm">${esc(p.name)}</span>`).join("") : "";
  $("segExplode").classList.toggle("hidden", !(r && r.glb_exploded));
  const run = w.status === "running";
  $("progress").classList.toggle("hidden", !run);
  if (run) {
    $("pgMsg").textContent = `${w.msg || "捏塑中…"}（${w.elapsed} 秒）`;
    $("pgBar").style.width = w.progress + "%";
    $("pgDetail").textContent = w.detail || "";
  }
}
$("btnOpenDir").onclick = () => { const w = curWork(); if (w) openInExplorer(w.result ? w.result.stl : w.dir); };
$("btnLoadSpec").onclick = () => { const w = curWork(); if (w && w.spec) { setSpec(JSON.parse(JSON.stringify(w.spec)), w.desc); toast("已載入這個作品的規格，可以修改後按「更新目前作品」"); } };

function renderSettings() {
  const s = S.settings;
  if (document.activeElement !== $("height")) { $("height").value = s.height; }
  if (document.activeElement !== $("colors")) { $("colors").value = s.colors; }
  $("heightV").textContent = `${$("height").value} mm`;
  $("colorsV").textContent = `${$("colors").value} 色`;
  $("segQuality").innerHTML = S.quality.map((q) => `<button data-q="${q.key}" class="${q.key === s.quality ? "on" : ""}">${q.name}</button>`).join("");
  $("btnOut").textContent = s.out; $("btnOut").title = s.out;
  const want = (s.split || []).join();
  if ($("splitBox").dataset.v !== want) {
    $("splitBox").dataset.v = want;
    $("splitBox").innerHTML = SPLITS.map(([k, n]) => `<label><input type="checkbox" value="${k}" ${(s.split || []).includes(k) ? "checked" : ""}>${n}</label>`).join("");
  }
  if (document.activeElement !== $("useLlm")) $("useLlm").checked = s.use_llm !== false;
}
$("splitBox").onchange = () => {
  const v = [...$("splitBox").querySelectorAll("input:checked")].map((x) => x.value);
  $("splitBox").dataset.v = v.join();
  pushSettings({ split: v });
};
$("useLlm").onchange = () => pushSettings({ use_llm: $("useLlm").checked });
let setTimer;
const pushSettings = (part) => { clearTimeout(setTimer); setTimer = setTimeout(() => saveSettings(part).then(poll), 250); };
$("height").oninput = () => { $("heightV").textContent = `${$("height").value} mm`; pushSettings({ height: Number($("height").value) }); };
$("colors").oninput = () => { $("colorsV").textContent = `${$("colors").value} 色`; pushSettings({ colors: Number($("colors").value) }); };
$("segQuality").onclick = (e) => { const b = e.target.closest("button"); if (b) pushSettings({ quality: b.dataset.q }); };
// 在 Chibi3D Studio 的分頁裡: 開它的「儲存位置」視窗 (三個工具共用一個資料夾); 單獨執行時自己選
$("btnOut").onclick = () => parent !== window ? parent.postMessage({ type: "chibi3d:storage" }, "*") : chooseOutputDir().then(poll);

function renderStatus() {
  const env = S.env;
  $("envDot").className = "dot " + (env.ok ? "ok" : env.busy ? "" : "bad");
  $("envLabel").textContent = `Python 環境：${env.label}${env.venv ? "（" + env.venv + "）" : ""}`;
  $("btnInstall").classList.toggle("hidden", env.ok);
  const L = S.llm || {};
  const ls = $("llmState");
  ls.className = "muted " + (L.state === "ready" ? "ready" : L.state === "loading" ? "loading" : "");
  ls.textContent = !S.settings.use_llm ? "只用關鍵字" : L.state === "ready" ? "語言模型就緒" :
    L.state === "loading" ? (L.msg || "載入語言模型中…") : L.state === "error" ? "語言模型無法使用，改用關鍵字" :
    L.cached ? "語言模型（用到時才載入）" : `第一次使用會下載語言模型（約 ${L.gb} GB）`;
  const busy = !!S.job;
  $("btnSculpt").textContent = busy ? "停止" : "捏出來（新作品）";
  $("btnSculpt").classList.toggle("stop", busy);
  $("btnUpdate").disabled = busy || !curWork();
  if (S.log.length) {
    const pre = $("log"), atEnd = pre.parentElement.scrollTop + pre.parentElement.clientHeight >= pre.parentElement.scrollHeight - 20;
    pre.textContent += S.log.join("\n") + "\n";
    if (atEnd) pre.parentElement.scrollTop = pre.parentElement.scrollHeight;
  }
  logTotal = S.log_total;
}
$("btnInstall").onclick = () => installEnvironment();
$("btnVenv").onclick = () => chooseVenv();
$("btnLog").onclick = () => $("logPanel").classList.toggle("hidden");

function renderAll() {
  if (!S) return;
  if (selId && !curWork()) selId = null;
  if (!selId && S.works.length) selId = S.works[0].id;
  renderWorks(); renderResult(); renderSettings(); renderStatus();
  showModel(curWork());
}
async function poll() {
  try {
    S = await fetchState(logTotal);
    renderAll();
  } catch (e) { /* 服務關掉了 */ }
}

// ================================================================ 啟動
(async () => {
  const st = await fetchStaticInfo();
  OPT = st.options;
  SPLITS = st.splits || [];
  $("palette").innerHTML = st.colors.map(([n, h]) => `<option value="${h.toLowerCase()}">${n}</option>`).join("");
  await poll();
  const w = curWork();
  if (w && w.spec) setSpec(JSON.parse(JSON.stringify(w.spec)), w.desc);
  else await randomize();
  setInterval(poll, 1000);
})();

// 嵌在 Chibi3D Studio 的分頁裡時: 「AI 生圖」分頁可以把描述交過來 (只填進描述框, 不自動開始)
window.addEventListener("message", (e) => {
  if (!/^http:\/\/127\.0\.0\.1:\d+$/.test(e.origin)) return;  // 只接受本機的 Chibi3D Studio
  const d = e.data || {};
  if (d.type !== "chibi3d:describe" || typeof d.text !== "string") return;
  const box = $("desc");
  box.value = d.text.slice(0, 500);
  box.focus();
  box.dispatchEvent(new Event("input"));
});

