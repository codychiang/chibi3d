// Chibi3D Direct 介面: 描述 / 隨機 -> 角色規格 (可逐項調整) -> 捏塑 -> 3D 預覽
import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { mergeGeometries } from "three/addons/utils/BufferGeometryUtils.js";
import {
  chooseOutputDir, chooseVenv, fetchState, fetchStaticInfo, fileUrl, installEnvironment, openInExplorer,
  randomCharacter, removeWork, saveSettings, startSculpt, stopJob, understandDescription,
  undoRemove, batchSculpt, cancelQueue, renameWork, toggleFav, exportZip, printCheck, blenderTask,
  savePreset, deletePreset, saveScreenshot, sculptSave, sculptRevert,
} from "./api.js";
import { askChoice, askConfirm, askText } from "./dialog.js";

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
    model.add(ED.group);  // 造型編輯的形狀預覽跟著模型 (同一個 mm 座標)
    if (ED.on) edRender();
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
    ["hold.color", "道具顏色", "color"], ["extras", "配件", "multi"], ["pose", "姿勢", "select"]]],
  ["底座與加工", [["base", "要底座", "check"], ["base_shape", "底座形狀", "select"], ["base_text", "底座的字（最多 12 字）", "text"],
    ["base_text_mode", "字的做法", "select"], ["magnet", "底座磁鐵孔（6×2 mm 磁鐵）", "check"], ["keyring", "頭頂鑰匙圈掛環", "check"]]],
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
    else if (kind === "text") ctl = `<input type="text" data-p="${p}" value="${esc(v)}"${p === "base_text" ? ` maxlength="12" placeholder="例如：小美、2026、Happy（留空 = 不刻字）"` : ""}>`;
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
  pushHist();
});
$("seed").onchange = () => { if (cur) cur.seed = parseInt($("seed").value, 10) || 1; };

function setSpec(spec, desc, found) {
  cur = spec;
  baseSpec = JSON.parse(JSON.stringify(spec));
  hist = [JSON.stringify(spec)]; histI = 0; updUndo();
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
  if (await parse()) await sculpt(false);  // 正在忙的話會排進佇列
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
  if (!cur) { toast("先解析描述或按「隨機角色」"); return; }
  if (!S || !S.env.ok) { toast("Python 環境還沒準備好（看左下角）"); return; }
  const busyNow = !!(S && S.job);
  const r = await startSculpt(cur, update ? selId : undefined);
  if (!r.ok) { toast(r.error || "無法開始"); sfx("error"); return; }
  selId = r.id; loadedKey = "";
  if (busyNow) { toast("⏳ 已排進佇列，前一個做完會自動接著捏"); sfx("pop"); }
}
$("btnSculpt").onclick = () => (S && S.job ? stopJob().then(() => toast("已要求停止（排隊的會接著做；要全部取消按下方「取消排隊」）")) : sculpt(false));
$("btnUpdate").onclick = () => sculpt(true);

// ================================================================ 作品 / 狀態
const curWork = () => S && S.works.find((w) => w.id === selId);
const ST = { idle: "未完成", queued: "等待中", running: "捏塑中", done: "完成", error: "失敗" };
let worksKey = "";
function shownWorks() {
  const q = $("find").value.trim().toLowerCase(), fav = $("favOnly").checked, sort = $("sortBy").value;
  const list = S.works.filter((w) => (!fav || w.fav) && (!q || `${w.title} ${w.desc} ${w.name}`.toLowerCase().includes(q)));
  if (sort === "old") list.reverse();
  else if (sort === "name") list.sort((a, b) => (a.title || a.desc).localeCompare(b.title || b.desc, "zh-Hant"));
  else if (sort === "fav") list.sort((a, b) => (b.fav ? 1 : 0) - (a.fav ? 1 : 0));
  return list;
}
function renderWorks() {
  const list = shownWorks();
  $("workCount").textContent = list.length === S.works.length ? S.works.length : `${list.length}/${S.works.length}`;
  const key = JSON.stringify([list.map((w) => [w.id, w.title, w.desc, w.status, w.progress, w.msg, w.fav, w.blending && w.blending.msg,
    w.result && w.result.sec]), selId]);
  if (key === worksKey) return;  // 沒變就不重畫 (不打斷滑鼠)
  worksKey = key;
  $("works").innerHTML = (list.length ? "" : `<div class="muted" style="padding:14px;text-align:center">${S.works.length ? "沒有符合的作品" : "還沒有作品"}</div>`)
    + list.map((w) => {
    const img = w.result && w.result.preview ? `<img src="${fileUrl(w.result.preview, w.result.sec)}">` : `<div class="ph">?</div>`;
    const st = w.blending ? `🟠 ${w.blending.label} · ${w.blending.msg}`
      : w.status === "running" ? `${w.msg || "捏塑中"} ${w.progress}%` : (w.msg && w.status !== "done" ? w.msg : ST[w.status] || "");
    return `<div class="work ${w.id === selId ? "sel" : ""}" data-id="${w.id}">${img}<div><div class="w-name">${w.fav ? `<span class="w-fav">★</span>` : ""}${esc(w.title || w.desc || w.name)}</div>
      <div class="w-st ${w.blending ? "running" : w.status}">${esc(st)}</div></div><button class="del" data-del="${w.id}" title="移除">✕</button></div>`;
  }).join("");
}
$("works").onclick = async (e) => {
  const del = e.target.closest("[data-del]");
  if (del) { askRemove(S.works.find((w) => w.id === del.dataset.del)); return; }
  const it = e.target.closest(".work"); if (!it) return;
  selId = it.dataset.id; renderAll();
};
$("works").ondblclick = (e) => { const it = e.target.closest(".work"); if (it && e.target.closest(".w-name")) renameFlow(S.works.find((w) => w.id === it.dataset.id)); };
$("works").oncontextmenu = (e) => {
  const it = e.target.closest(".work"); if (!it) return;
  e.preventDefault();
  selId = it.dataset.id; renderAll();
  openMenu(S.works.find((w) => w.id === it.dataset.id), e.clientX, e.clientY);
};
for (const id of ["find", "favOnly", "sortBy"]) $(id).addEventListener("input", () => { worksKey = ""; renderWorks(); });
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
$("sizePresets").onclick = (e) => {
  const b = e.target.closest("[data-h]"); if (!b) return;
  $("height").value = b.dataset.h; $("heightV").textContent = `${b.dataset.h} mm`;
  pushSettings({ height: Number(b.dataset.h) });
  if (b.dataset.k && cur && !cur.keyring) { cur.keyring = true; renderForm(); pushHist(); toast("已套用鑰匙圈尺寸，也幫你勾了「頭頂鑰匙圈掛環」"); }
  else toast(`高度改成 ${b.dataset.h} mm`);
};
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
  $("btnSculpt").textContent = busy ? "⏹ 停止目前這個" : "捏出來（新作品）";
  $("btnSculpt").classList.toggle("stop", busy);
  $("btnUpdate").disabled = busy || !curWork();
  if (S.log.length) {
    const pre = $("log"), atEnd = pre.parentElement.scrollTop + pre.parentElement.clientHeight >= pre.parentElement.scrollHeight - 20;
    pre.textContent += S.log.join("\n") + "\n";
    if (atEnd) pre.parentElement.scrollTop = pre.parentElement.scrollHeight;
  }
  logTotal = S.log_total;
  const q = S.queue || 0;
  $("queueInfo").textContent = busy || q ? `⏳ ${busy ? "捏塑中" : ""}${q ? `${busy ? " · " : ""}還有 ${q} 個排隊` : ""}` : "";
  $("btnCancelQueue").classList.toggle("hidden", !q);
  renderHistory();
  for (const ev of S.events || []) {  // 做完 / 失敗 的通知 (每個只顯示一次)
    if (ev.t <= lastEventT) continue;
    lastEventT = ev.t;
    toast(ev.msg, ev.kind === "error" ? 6000 : 3500);
    sfx(ev.kind === "error" ? "error" : ev.kind === "sculpt" ? "model" : "done");
  }
}
$("btnInstall").onclick = () => installEnvironment();
$("btnVenv").onclick = () => chooseVenv();
$("btnLog").onclick = () => $("logPanel").classList.toggle("hidden");

function renderAll() {
  if (!S) return;
  if (SC.reloadFor) {  // 自由捏塑存檔 / 還原做完 (看到「處理中」之後、或訊息是做完了): 重新載入模型
    const w = S.works.find((x) => x.id === SC.reloadFor);
    if (w && w.status === "running") SC.reloadSeen = true;
    else if (w && (SC.reloadSeen || /已存自由捏塑|已還原成捏塑前/.test(w.msg || ""))) { SC.reloadFor = null; SC.reloadSeen = false; loadedKey = ""; }
  }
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
  $("samples").innerHTML = (st.samples || []).slice(0, 6).map((t) => `<button data-s="${esc(t)}" title="帶入這個描述">${esc(t)}</button>`).join("");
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


// ================================================================ 第二版：作品管理、規格復原、範本、批次、匯出、Blender、健檢、3D 工具、音效、快捷鍵
let baseSpec = null, hist = [], histI = -1, histTimer = 0, lastEventT = Date.now() / 1000;

// 提示列帶一個按鈕（例如「↶ 復原」）
function toastAction(msg, label, fn, ms = 8000) {
  const t = $("toast");
  t.textContent = msg;
  const b = document.createElement("button");
  b.className = "t-act"; b.textContent = label;
  b.onclick = () => { t.classList.add("hidden"); fn(); };
  t.appendChild(b);
  t.classList.remove("hidden");
  clearTimeout(toastTimer); toastTimer = setTimeout(() => t.classList.add("hidden"), ms);
}
const typing = (e) => { const t = e.target; return t && (t.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName)); };

// ---------- 規格的復原／重做／還原
function updUndo() {
  $("btnUndo").disabled = histI <= 0;
  $("btnRedo").disabled = histI >= hist.length - 1;
  $("btnResetSpec").disabled = !baseSpec || JSON.stringify(cur) === JSON.stringify(baseSpec);
}
function pushHist() {
  clearTimeout(histTimer);
  histTimer = setTimeout(() => {
    const now = JSON.stringify(cur);
    if (hist[histI] === now) return;
    hist = hist.slice(0, histI + 1);
    hist.push(now);
    if (hist.length > 60) hist.shift();
    histI = hist.length - 1;
    updUndo();
  }, 350);
}
function goHist(d) {
  const i = histI + d;
  if (i < 0 || i >= hist.length) return;
  histI = i;
  cur = JSON.parse(hist[i]);
  renderForm(); updUndo();
  $("specDesc").textContent = "（已修改）";
  sfx("rewind", true);
  if (ED.on) edRender();
}
$("btnUndo").onclick = () => goHist(-1);
$("btnRedo").onclick = () => goHist(1);
$("btnResetSpec").onclick = () => {
  if (!baseSpec) return;
  cur = JSON.parse(JSON.stringify(baseSpec));
  renderForm(); pushHist();
  toast("已還原成剛剛理解描述時的規格");
};

// ---------- ⭐ 我的範本
$("btnPresets").onclick = async () => {
  const pr = (S && S.presets) || [];
  const html = (pr.length ? `<div style="display:grid;gap:6px">${pr.map((p, i) => `<div style="display:flex;gap:6px;align-items:center">`
    + `<button data-load="${i}" style="flex:1;text-align:left;padding:6px 10px;border-radius:8px;border:1px solid var(--line-2);background:var(--panel-2);color:var(--text);cursor:pointer">⭐ ${esc(p.name)}</button>`
    + `<button data-del="${i}" title="刪掉這個範本" style="padding:6px 9px;border-radius:8px;border:1px solid var(--line-2);background:var(--panel-2);color:var(--muted);cursor:pointer">✕</button></div>`).join("")}</div>`
    : `<div class="muted">還沒有範本。把喜歡的角色調好之後，按下面的「把目前的規格存成範本」。</div>`);
  const v = await askChoice(html, [{ label: "關閉", value: null }, { label: "＋ 把目前的規格存成範本", value: "save", kind: "primary" }], {
    title: "⭐ 我的範本", html: true, wide: true,
    onMount: (box, done) => {
      box.querySelectorAll("[data-load]").forEach((b) => (b.onclick = () => done("load:" + b.dataset.load)));
      box.querySelectorAll("[data-del]").forEach((b) => (b.onclick = () => done("del:" + b.dataset.del)));
    },
  });
  if (!v) return;
  if (v === "save") {
    if (!cur) { toast("目前沒有規格"); return; }
    const name = await askText("範本名稱：", { value: cur.subject || "", ok: "存起來", title: "⭐ 存成範本", maxLength: 30 });
    if (!name) return;
    const r = await savePreset(name, cur);
    toast(r.ok ? `⭐ 已存成範本「${name}」` : r.error); if (r.ok) sfx("sparkle"); poll();
  } else if (v.startsWith("load:")) {
    const p = pr[+v.slice(5)];
    setSpec(JSON.parse(JSON.stringify(p.spec)), "");
    $("advCard").open = true;
    toast(`已帶入範本「${p.name}」，可以直接按「捏出來」`);
  } else if (v.startsWith("del:")) {
    const p = pr[+v.slice(4)];
    if (await askConfirm(`刪掉範本「${p.name}」？`, { ok: "刪掉", danger: true })) { await deletePreset(p.name); poll(); toast("已刪掉範本"); }
  }
};

// ---------- 範例描述、最近輸入過的描述
$("samples").onclick = (e) => {
  const b = e.target.closest("[data-s]"); if (!b) return;
  $("desc").value = b.dataset.s; $("desc").focus();
  toast("已帶入範例描述：按「✨ 生成」就會捏出來");
};
let histKey = "";
function renderHistory() {
  const h = (S && S.history) || [];
  const k = h.join("|");
  if (k === histKey) return;
  histKey = k;
  $("history").innerHTML = `<option value="">🕘 最近輸入過的描述（${h.length}）…</option>` + h.map((t) => `<option value="${esc(t)}">${esc(t.slice(0, 40))}</option>`).join("");
  $("history").classList.toggle("hidden", !h.length);
}
$("history").onchange = () => { if ($("history").value) { $("desc").value = $("history").value; $("history").value = ""; $("desc").focus(); } };

// ---------- 批次：一次隨機 N 個、做 4 個變化版
$("batchN").onclick = (e) => e.stopPropagation();
$("btnBatchRandom").onclick = async () => {
  const n = Math.max(2, Math.min(20, parseInt($("batchN").value, 10) || 4));
  if (!S || !S.env.ok) { toast("Python 環境還沒準備好（看左下角）"); return; }
  const r = await batchSculpt("random", n);
  if (!r.ok) { toast(r.error); sfx("error"); return; }
  toast(`🎲 已排入 ${n} 個隨機角色，會一個一個捏（左邊清單看進度）`); sfx("pop");
  selId = r.ids[0]; poll();
};
$("btnVariants").onclick = async () => {
  if (!cur) { toast("先理解描述、隨機一個角色，或選一個作品"); return; }
  const r = await batchSculpt("variants", 4, cur);
  if (!r.ok) { toast(r.error); sfx("error"); return; }
  toast("🔀 已排入 4 個變化版（換配色、表情、姿勢）"); sfx("pop");
  poll();
};
$("btnCancelQueue").onclick = async () => { const r = await cancelQueue(); toast(`已取消 ${r.n} 個排隊中的工作`); poll(); };

// ---------- 作品：移除（可復原）、刪除、改名、收藏、右鍵選單
async function askRemove(w) {
  if (!w) return;
  if (w.status === "running") { toast("正在捏的作品不能移除，先按「停止」"); return; }
  const v = await askChoice(`移除「${w.title || w.desc}」？`, [
    { label: "取消", value: null },
    { label: "🗑 連檔案一起刪除", value: "del", kind: "danger" },
    { label: "只從清單移除", value: "list", kind: "primary", focus: true },
  ]);
  if (v === "list") {
    const r = await removeWork(w.id, false);
    if (!r.ok) { toast(r.error); return; }
    sfx("swoosh"); poll();
    toastAction(`已從清單移除「${w.title || w.desc}」（檔案還在）`, "↶ 復原", async () => {
      const u = await undoRemove(w.id);
      toast(u.ok ? "已復原" : u.error); if (u.ok) { sfx("rewind"); selId = w.id; poll(); }
    });
  } else if (v === "del") {
    if (!(await askConfirm(`確定要永久刪除「${w.title || w.desc}」的整個資料夾嗎？\n刪除後無法復原。`, { ok: "🗑 永久刪除", danger: true }))) return;
    const r = await removeWork(w.id, true);
    toast(r.ok ? "已刪除作品與檔案" : r.error); if (r.ok) sfx("swoosh"); poll();
  }
}
async function renameFlow(w) {
  if (!w) return;
  const t = await askText("新的作品名稱：", { value: w.title || w.desc, ok: "改名", title: "✏ 改名" });
  if (!t) return;
  const r = await renameWork(w.id, t);
  toast(r.ok ? `已改名為「${t}」` : r.error); if (r.ok) sfx("tick", true); worksKey = ""; poll();
}
const CHK_ICON = { ok: "🟢", warn: "🟡", bad: "🔴" };
async function runCheck(w) {
  if (!w || !w.result) { toast("這個作品還沒捏好"); return; }
  toast("🩺 健檢中…（約 5 秒）", 8000);
  const r = await printCheck(w.id);
  if (!r.ok) { toast(r.error, 6000); sfx("error"); return; }
  const c = r.result;
  toast(`${CHK_ICON[c.level]} ${c.summary}`); sfx(c.level);
  askChoice(`<b>${CHK_ICON[c.level]} ${esc(c.summary)}</b><div class="chk-list">${c.items.map((it) => `<div class="chk-item ${it.level}"><b>${CHK_ICON[it.level]} ${esc(it.title)}</b>`
    + `<div class="d">${esc(it.detail)}</div>${it.fix ? `<div class="f">👉 ${esc(it.fix.replace("右欄 ④ 選圓形或方形底座，按 🧱 加底座", "在進階調整勾「圓形底座」再更新"))}</div>` : ""}</div>`).join("")}</div>`,
  [{ label: "關閉", value: null, kind: "primary" }], { title: `🩺 列印前健檢：${w.title || w.desc}`, html: true, wide: true });
}
const BL_WAIT = { blend: "約十幾秒，好了會開啟 Blender", render: "約十秒，好了會打開圖片", video: "約一兩分鐘，好了會自動播放",
  share: "幾秒，好了會用瀏覽器打開", export: "幾秒，好了會在檔案總管選取它" };
async function runBlender(w, task, fmt = "") {
  const r = await blenderTask(w.id, task, fmt);
  if (!r.ok) { toast(r.error, 6000); sfx("error"); return; }
  toast(`🟠 已開始（${BL_WAIT[task]}）`); sfx("start"); poll();
}
async function askExport(w) {
  const fmt = await askChoice("匯出成哪種格式？（完整解析度，每種印材一個材質）", [
    { label: "📱 USDZ：iPhone／iPad 用 AR 擺在桌上看", value: "usdz", kind: "primary" },
    { label: "🌐 GLB：網頁、遊戲引擎", value: "glb" }, { label: "🎮 FBX：Unity、Unreal、Maya…", value: "fbx" },
    { label: "📐 OBJ：大部分 3D 軟體", value: "obj" }, { label: "取消", value: null }], { title: "🧩 匯出給其他軟體", column: true });
  if (fmt) runBlender(w, "export", fmt);
}
const menu = $("ctxMenu");
function hideMenu() { menu.classList.add("hidden"); }
document.addEventListener("mousedown", (e) => { if (!menu.contains(e.target)) hideMenu(); });
function openMenu(w, x, y) {
  if (!w) return;
  const done = !!w.result, busy = w.status === "running" || w.status === "queued", bl = !!w.blending, hasB = !!(S && S.blender);
  menu.innerHTML = "";
  const add = (label, fn, opt = {}) => {
    const b = document.createElement("button");
    b.textContent = label; b.disabled = !!opt.disabled; if (opt.danger) b.className = "danger";
    b.onclick = () => { hideMenu(); fn(); };
    menu.appendChild(b);
  };
  const sep = () => menu.appendChild(document.createElement("hr"));
  add("📂 開啟資料夾", () => openInExplorer(done ? w.result.stl : w.dir));
  add("✏ 改名（F2）", () => renameFlow(w));
  add(w.fav ? "☆ 取消收藏" : "★ 加入收藏", async () => { const r = await toggleFav(w.id); if (r.fav) sfx("sparkle"); else sfx("tick", true); worksKey = ""; poll(); });
  add("📋 載入這個規格", () => $("btnLoadSpec").click(), { disabled: !w.spec });
  add("🔁 用目前的設定重新捏", () => { setSpec(JSON.parse(JSON.stringify(w.spec)), w.desc); selId = w.id; sculpt(true); }, { disabled: busy || !w.spec });
  add("🔀 做 4 個變化版", async () => { const r = await batchSculpt("variants", 4, w.spec); toast(r.ok ? "🔀 已排入 4 個變化版" : r.error); if (r.ok) sfx("pop"); poll(); }, { disabled: !w.spec });
  sep();
  add("📦 匯出作品包 ZIP（Ctrl+E）", async () => { const r = await exportZip(w.id); toast(r.ok ? "📦 已打包作品包" : r.error); sfx(r.ok ? "done" : "error"); }, { disabled: !done });
  add("🩺 列印前健檢（Ctrl+P）", () => runCheck(w), { disabled: !done || !(S && S.env.ok) });
  sep();
  if (!hasB) add("🟠 Blender 功能（要先安裝 Blender，blender.org 免費）", () => {}, { disabled: true });
  else {
    if (bl) add(`🟠 正在${w.blending.label}…（${w.blending.sec} 秒）`, () => {}, { disabled: true });
    add("🟠 轉成 Blender 專案並開啟", () => runBlender(w, "blend"), { disabled: !done || bl });
    add("📸 拍 3D 模型照（攝影棚打光的 PNG）", () => runBlender(w, "render"), { disabled: !done || bl });
    add("🎬 拍 3D 模型 360° 影片（MP4）", () => runBlender(w, "video"), { disabled: !done || bl });
    add("🌐 做 3D 分享網頁（傳給朋友用瀏覽器轉著看）", () => runBlender(w, "share"), { disabled: !done || bl });
    add("🧩 匯出給其他軟體（USDZ AR / GLB / FBX / OBJ）…", () => askExport(w), { disabled: !done || bl });
  }
  sep();
  add("✕ 移除…", () => askRemove(w), { disabled: w.status === "running", danger: true });
  menu.classList.remove("hidden");
  const mw = menu.offsetWidth, mh = menu.offsetHeight;
  menu.style.left = Math.max(6, Math.min(x, innerWidth - mw - 8)) + "px";
  menu.style.top = Math.max(6, Math.min(y, innerHeight - mh - 8)) + "px";
}
$("btnMore").onclick = (e) => { const r = e.target.getBoundingClientRect(); openMenu(curWork(), r.left, r.top - 10); };

// ---------- 3D 工具：自動旋轉、尺寸、背景、截圖
const vt = { spin: localStorage.getItem("d.spin") === "1", dims: localStorage.getItem("d.dims") === "1", bg: +(localStorage.getItem("d.bg") || 0) };
const BGS = [null, 0xe5e7eb, 0xffffff];
let boxHelper = null, boxFor = null;
function applyTools() {
  controls.autoRotate = vt.spin; controls.autoRotateSpeed = 2;
  scene.background = BGS[vt.bg] == null ? null : new THREE.Color(BGS[vt.bg]);
  if (bed) bed.visible = vt.bg === 0;
  const btn = (t) => $("segTools").querySelector(`[data-t="${t}"]`);
  btn("spin").classList.toggle("on", vt.spin); btn("dims").classList.toggle("on", vt.dims); btn("bg").classList.toggle("on", vt.bg > 0);
  if (boxHelper && (!vt.dims || boxFor !== modelBox || !model)) { scene.remove(boxHelper); boxHelper = null; boxFor = null; }
  if (vt.dims && model && modelBox && !boxHelper) { boxHelper = new THREE.Box3Helper(modelBox.clone(), 0xf472b6); boxFor = modelBox; scene.add(boxHelper); }
  const show = vt.dims && model && modelBox;
  $("dims").classList.toggle("hidden", !show);
  if (show) { const z = modelBox.getSize(new THREE.Vector3()); $("dims").textContent = `📏 寬 ${z.x.toFixed(1)} × 深 ${z.z.toFixed(1)} × 高 ${z.y.toFixed(1)} mm`; }
}
async function takeShot() {
  const w = curWork();
  if (!w || !model) { toast("要有模型才能截圖"); return; }
  renderer.render(scene, camera);
  const url = renderer.domElement.toDataURL("image/png");
  sfx("shutter");
  let copied = false;
  try { await navigator.clipboard.write([new ClipboardItem({ "image/png": await (await fetch(url)).blob() })]); copied = true; } catch { /* 只存檔 */ }
  const r = await saveScreenshot(w.id, url);
  if (r.ok) toastAction(`📷 已存截圖${copied ? "，也複製到剪貼簿了" : ""}`, "📂 打開資料夾", () => openInExplorer(r.path), 6000);
  else toast(r.error);
}
$("segTools").onclick = (e) => {
  const b = e.target.closest("[data-t]"); if (!b) return;
  const t = b.dataset.t;
  if (t === "shot") { takeShot(); return; }
  if (t === "spin") vt.spin = !vt.spin; else if (t === "dims") vt.dims = !vt.dims; else vt.bg = (vt.bg + 1) % BGS.length;
  localStorage.setItem("d.spin", vt.spin ? "1" : "0"); localStorage.setItem("d.dims", vt.dims ? "1" : "0"); localStorage.setItem("d.bg", String(vt.bg));
  applyTools();
};
renderer.domElement.addEventListener("pointerdown", () => { if (vt.spin) { vt.spin = false; applyTools(); } });
setInterval(() => { if (boxFor !== modelBox || (vt.dims && !boxHelper && model)) applyTools(); }, 500);
applyTools();

// ---------- 🔊 音效（WebAudio 合成）
const snd = { on: localStorage.getItem("d.sound") !== "0", vol: +(localStorage.getItem("d.vol") || 0.6), ui: localStorage.getItem("d.uiSfx") === "1" };
let ac = null, master = null;
function ctx() { if (!ac) { ac = new AudioContext(); master = ac.createGain(); master.connect(ac.destination); } if (ac.state === "suspended") ac.resume(); master.gain.value = snd.vol; return ac; }
function tone(f, { f2 = 0, type = "sine", at = 0, dur = 0.25, vol = 0.12 } = {}) {
  const c = ctx(), t = c.currentTime + at, o = c.createOscillator(), g = c.createGain();
  o.type = type; o.frequency.setValueAtTime(f, t); if (f2) o.frequency.exponentialRampToValueAtTime(f2, t + dur);
  g.gain.setValueAtTime(0.0001, t); g.gain.linearRampToValueAtTime(vol, t + 0.012); g.gain.exponentialRampToValueAtTime(0.0001, t + dur);
  o.connect(g).connect(master); o.start(t); o.stop(t + dur + 0.05);
}
function noise({ at = 0, dur = 0.1, vol = 0.15, hp = 1500 } = {}) {
  const c = ctx(), t = c.currentTime + at, buf = c.createBuffer(1, Math.ceil(c.sampleRate * dur), c.sampleRate), d = buf.getChannelData(0);
  for (let i = 0; i < d.length; i++) d[i] = (Math.random() * 2 - 1) * (1 - i / d.length);
  const src = c.createBufferSource(), h = c.createBiquadFilter(), g = c.createGain();
  src.buffer = buf; h.type = "highpass"; h.frequency.value = hp; g.gain.value = vol; src.connect(h).connect(g).connect(master); src.start(t);
}
const SFX = {
  done: () => [660, 880, 1320].forEach((f, i) => tone(f, { at: i * 0.11, dur: 0.35 })),
  model: () => { [523, 659, 784, 1047].forEach((f, i) => tone(f, { at: i * 0.09, dur: 0.3, type: "triangle", vol: 0.12 })); tone(1568, { at: 0.38, dur: 0.6, vol: 0.05 }); },
  error: () => { tone(330, { f2: 220, type: "square", dur: 0.22, vol: 0.05 }); tone(247, { f2: 165, type: "square", at: 0.2, dur: 0.3, vol: 0.05 }); },
  tick: () => tone(1500, { dur: 0.06, vol: 0.05, type: "triangle" }), pop: () => tone(420, { f2: 900, dur: 0.12 }),
  sparkle: () => [1568, 2093, 2637, 3136].forEach((f, i) => tone(f, { at: i * 0.05, dur: 0.25, vol: 0.05 })),
  swoosh: () => { noise({ dur: 0.25, vol: 0.12, hp: 600 }); tone(600, { f2: 180, dur: 0.25, vol: 0.05 }); },
  rewind: () => tone(300, { f2: 900, dur: 0.2, vol: 0.08, type: "triangle" }),
  shutter: () => { noise({ dur: 0.05, vol: 0.25, hp: 2000 }); noise({ at: 0.08, dur: 0.07, vol: 0.18 }); },
  ok: () => { tone(880, { dur: 0.15 }); tone(1175, { at: 0.12, dur: 0.3 }); },
  warn: () => { tone(740, { dur: 0.18, type: "triangle" }); tone(740, { at: 0.22, dur: 0.18, type: "triangle" }); },
  bad: () => tone(196, { dur: 0.5, type: "sawtooth", vol: 0.05 }), start: () => { tone(392, { dur: 0.12 }); tone(523, { at: 0.08, dur: 0.18 }); },
};
function sfx(n, ui = false) { if (!snd.on || (ui && !snd.ui) || !SFX[n]) return; try { SFX[n](); } catch { /* 沒有音效裝置 */ } }
function renderSnd() { $("btnSound").textContent = snd.on ? "🔊" : "🔇"; $("btnSound").title = snd.on ? `音效：開（${Math.round(snd.vol * 100)}%）· 點一下設定` : "音效：關"; }
$("btnSound").onclick = () => askChoice(
  `<label style="display:flex;gap:8px;align-items:center"><input type="checkbox" id="sOn" ${snd.on ? "checked" : ""}> 開啟音效</label>`
  + `<label style="display:flex;gap:8px;align-items:center;margin-top:8px">音量 <input type="range" id="sVol" min="0.05" max="1" step="0.05" value="${snd.vol}" style="flex:1"></label>`
  + `<label style="display:flex;gap:8px;align-items:center;margin-top:8px"><input type="checkbox" id="sUi" ${snd.ui ? "checked" : ""}> 一般操作也有小聲的「滴」</label>`
  + `<div style="display:flex;flex-wrap:wrap;gap:5px;margin-top:10px">${[["model", "捏好了"], ["done", "完成"], ["error", "失敗"], ["pop", "排入"], ["sparkle", "收藏"], ["swoosh", "移除"], ["shutter", "截圖"], ["ok", "健檢🟢"], ["warn", "健檢🟡"], ["bad", "健檢🔴"]]
    .map(([k, t]) => `<button data-try="${k}" style="font-size:12px;padding:3px 9px;border-radius:7px;border:1px solid var(--line-2);background:var(--panel-2);color:var(--text);cursor:pointer">▶ ${t}</button>`).join("")}</div>`,
  [{ label: "完成", value: true, kind: "primary" }], {
    title: "🔊 音效", html: true,
    onMount: (box) => {
      const save = () => {
        snd.on = box.querySelector("#sOn").checked; snd.vol = +box.querySelector("#sVol").value; snd.ui = box.querySelector("#sUi").checked;
        localStorage.setItem("d.sound", snd.on ? "1" : "0"); localStorage.setItem("d.vol", String(snd.vol)); localStorage.setItem("d.uiSfx", snd.ui ? "1" : "0");
        if (master) master.gain.value = snd.vol; renderSnd();
      };
      box.querySelectorAll("input").forEach((i) => i.addEventListener("input", save));
      box.querySelectorAll("[data-try]").forEach((b) => (b.onclick = () => { const was = snd.on; snd.on = true; sfx(b.dataset.try); snd.on = was; }));
    },
  });
renderSnd();

// ---------- ⌨ 快捷鍵、❓ 說明
const KEYS = [["F1", "使用說明"], ["?", "這個快捷鍵一覽"], ["Enter", "在描述框：✨ 生成（Shift+Enter 換行）"], ["Ctrl+F", "搜尋作品"], ["E", "✏ 造型編輯（開／關）"], ["Shift+點", "造型編輯：連續放形狀"], ["S", "🖐 自由捏塑（開／關）"],
  ["1～8", "自由捏塑：換筆刷"], ["[ ]", "自由捏塑：筆刷大小"], ["X", "自由捏塑：左右對稱"], ["Ctrl / Shift", "自由捏塑：反向／暫時抹平"],
  ["F2", "改名"], ["Delete", "移除作品（可以復原）"], ["Ctrl+E", "匯出作品包 ZIP"], ["Ctrl+P", "列印前健檢"],
  ["Ctrl+Shift+S", "3D 截圖"], ["Ctrl+Z / Ctrl+Y", "規格：復原／重做"], ["Esc", "關閉選單、對話框"]];
function showKeys() {
  askChoice(`<table class="keys-tbl">${KEYS.map(([k, d]) => `<tr><td>${k.split(" ").map((x) => x === "/" ? " ／ " : `<kbd>${esc(x)}</kbd>`).join("")}</td><td>${esc(d)}</td></tr>`).join("")}</table>`,
    [{ label: "關閉", value: null, kind: "primary" }], { title: "⌨ 鍵盤快捷鍵", html: true, wide: true });
}
function openHelp() {
  if (parent !== window) parent.postMessage({ type: "chibi3d:help", section: "direct" }, "*");
  else toast("使用說明在 Chibi3D Studio 的「❓ 說明」分頁（直接捏塑一節）");
}
$("btnKeys").onclick = showKeys;
$("btnHelp").onclick = openHelp;
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape") hideMenu();
  if (document.querySelector(".cdlg-mask")) return;
  const k = e.key.toLowerCase(), w = curWork();
  if (e.key === "F1") { e.preventDefault(); openHelp(); return; }
  if (e.ctrlKey && !e.shiftKey && k === "f") { e.preventDefault(); $("find").focus(); $("find").select(); return; }
  if (typing(e)) return;
  if (e.key === "?") { e.preventDefault(); showKeys(); }
  else if (e.key === "F2" && w) { e.preventDefault(); renameFlow(w); }
  else if (e.key === "Delete" && w) { e.preventDefault(); askRemove(w); }
  else if (e.ctrlKey && !e.shiftKey && k === "e" && w) { e.preventDefault(); exportZip(w.id).then((r) => { toast(r.ok ? "📦 已打包作品包" : r.error); sfx(r.ok ? "done" : "error"); }); }
  else if (e.ctrlKey && !e.shiftKey && k === "p" && w) { e.preventDefault(); runCheck(w); }
  else if (e.ctrlKey && e.shiftKey && k === "s") { e.preventDefault(); takeShot(); }
  else if (e.ctrlKey && !e.shiftKey && k === "z") { e.preventDefault(); goHist(-1); }
  else if (e.ctrlKey && (k === "y" || (e.shiftKey && k === "z"))) { e.preventDefault(); goHist(1); }
});


// ================================================================ ✏ 造型編輯：部位大小、加形狀 / 挖洞（先預覽，按「套用」重新捏）
const SHAPES = [["sphere", "● 球"], ["box", "■ 方塊"], ["cylinder", "▮ 圓柱"], ["cone", "▲ 圓錐"],
  ["capsule", "💊 膠囊"], ["torus", "◯ 甜甜圈"], ["hemisphere", "◓ 半球"], ["pyramid", "◭ 金字塔"],
  ["wedge", "◢ 三角柱"], ["diamond", "◆ 菱形"], ["drop", "💧 水滴"], ["star", "★ 星星"],
  ["heart", "♥ 愛心"], ["moon", "☾ 月亮"], ["cloud", "☁ 雲朵"], ["flower", "✿ 花"],
  ["bone", "🦴 骨頭"], ["bow", "🎀 蝴蝶結"], ["text", "Ａ 文字"]];
const SHAPE_NAME = Object.fromEntries(SHAPES.map(([k, n]) => [k, n.split(" ")[1]]));
const TWEAKS = [["ears", "耳朵", (sp) => sp.ears && sp.ears !== "none"], ["tail", "尾巴", (sp) => sp.tail && sp.tail !== "none"],
  ["horn", "角", (sp) => sp.horn && sp.horn !== "none"], ["hat", "帽子", (sp) => sp.hat && sp.hat.type !== "none"],
  ["hold", "手上拿的", (sp) => sp.hold && sp.hold.type !== "none"],
  ["extras", "背包／翅膀", (sp) => (sp.extras || []).some((e) => ["backpack", "wings_angel", "wings_devil"].includes(e))]];
const ED = { on: false, sel: -1, placing: null, group: new THREE.Group(), color: "#F48FB1", applied: "" };
ED.group.name = "editShapes";
const edWork = () => curWork();
const xf = () => { const w = edWork(); return w && w.result && w.result.xform; };
const u2mm = (u, i) => (u + xf().t[i]) * xf().s;
const mm2u = (mm, i) => mm / xf().s - xf().t[i];

function shapeGeometry(sh) {
  const r = sh.size * xf().s, [sx, sy, sz] = sh.stretch;
  let g;
  const shape2d = (pts) => { const p = new THREE.Shape(); pts.forEach(([x, y], i) => (i ? p.lineTo(x, y) : p.moveTo(x, y))); p.closePath(); return p; };
  if (sh.type === "sphere") { g = new THREE.SphereGeometry(1, 32, 20); g.scale(r * sx, r * sy, r * sz); }
  else if (sh.type === "box") { g = new THREE.BoxGeometry(2 * r * sx, 2 * r * sy, 2 * r * sz); }
  else if (sh.type === "cylinder") { g = new THREE.CylinderGeometry(r * sx, r * sx, 2 * r * sz, 32); g.rotateX(Math.PI / 2); }
  else if (sh.type === "cone") { g = new THREE.CylinderGeometry(r * 0.12, r * sx, 2 * r * sz, 32); g.rotateX(Math.PI / 2); }
  else if (sh.type === "capsule") { g = new THREE.CapsuleGeometry(r * sx * 0.6, 2 * r * sz, 8, 24); g.rotateX(Math.PI / 2); }
  else if (sh.type === "torus") { g = new THREE.TorusGeometry(r * sx, r * 0.32 * sz, 16, 48); }
  else if (sh.type === "star") {
    const pts = []; for (let i = 0; i < 10; i++) { const a = Math.PI / 2 + i * Math.PI / 5, rr = (i % 2 ? 0.45 : 1) * r * sx; pts.push([Math.cos(a) * rr, Math.sin(a) * rr]); }
    g = new THREE.ExtrudeGeometry(shape2d(pts), { depth: r * 0.5 * sy, bevelEnabled: false }); g.translate(0, 0, -r * 0.25 * sy); g.rotateX(Math.PI / 2);
  } else if (sh.type === "hemisphere") {
    g = new THREE.SphereGeometry(1, 32, 16, 0, Math.PI * 2, 0, Math.PI / 2); g.rotateX(Math.PI / 2); g.scale(r * sx, r * sy, r * sz);
  } else if (sh.type === "pyramid") {
    g = new THREE.ConeGeometry(Math.SQRT2, 2, 4); g.rotateY(Math.PI / 4); g.rotateX(Math.PI / 2); g.scale(r * sx, r * sy, r * sz);
  } else if (sh.type === "wedge") {
    g = new THREE.ExtrudeGeometry(shape2d([[-r * sx, -r * sz], [r * sx, -r * sz], [0, r * sz]]), { depth: r * sy, bevelEnabled: false });
    g.translate(0, 0, -r * 0.5 * sy); g.rotateX(Math.PI / 2);
  } else if (sh.type === "diamond") {
    g = new THREE.OctahedronGeometry(1); g.scale(r * sx, r * sy, r * sz * 1.3);
  } else if (sh.type === "drop") {  // 下面圓、上面尖
    const pts = [];
    for (let i = 0; i <= 40; i++) {
      const t = i / 40, z = -1.3 + t * 2.6;
      const w = z < 0 ? Math.sqrt(Math.max(0, 1 - ((z + 0.3) / 1.0) ** 2)) : Math.max(0.04, 1 - z / 1.3);
      pts.push(new THREE.Vector2(Math.max(0.001, w) * r * sx, z * r * sz));
    }
    g = new THREE.LatheGeometry(pts, 32); g.rotateX(Math.PI / 2);
  } else if (sh.type === "moon") {
    const R = r * sx, pts = [];
    for (let i = 0; i <= 64; i++) { const a = (i / 64) * Math.PI * 2; const x = Math.cos(a) * R, y = Math.sin(a) * R; if (Math.hypot(x - R * 0.55, y - R * 0.25) > R * 0.85) pts.push([x, y]); }
    for (let i = 64; i >= 0; i--) { const a = (i / 64) * Math.PI * 2; const x = R * 0.55 + Math.cos(a) * R * 0.85, y = R * 0.25 + Math.sin(a) * R * 0.85; if (Math.hypot(x, y) < R) pts.push([x, y]); }
    g = new THREE.ExtrudeGeometry(shape2d(pts), { depth: r * 0.7 * sy, bevelEnabled: false }); g.translate(0, 0, -r * 0.35 * sy); g.rotateX(Math.PI / 2);
  } else if (sh.type === "cloud" || sh.type === "flower" || sh.type === "bone" || sh.type === "bow") {
    const parts = [];
    const ball = (x, y, z, rx, ry, rz) => { const b = new THREE.SphereGeometry(1, 20, 14); b.scale(rx, ry, rz); b.translate(x, y, z); parts.push(b); };
    if (sh.type === "cloud") {
      [[0, 0, 0.55], [-0.55, -0.12, 0.42], [0.55, -0.12, 0.42], [-0.25, 0.25, 0.45], [0.28, 0.22, 0.4]]
        .forEach(([dx, dz, rr]) => ball(dx * r * sx, 0, dz * r * sz, rr * r * sx, rr * r * 0.7 * sy, rr * r * sz));
    } else if (sh.type === "flower") {
      for (let i = 0; i < 5; i++) { const a = Math.PI / 2 + i * 2 * Math.PI / 5; ball(Math.cos(a) * r * 0.55 * sx, 0, Math.sin(a) * r * 0.55 * sz, r * 0.42 * sx, r * 0.18 * sy, r * 0.42 * sz); }
      ball(0, -r * 0.05, 0, r * 0.3 * sx, r * 0.24 * sy, r * 0.3 * sz);
    } else if (sh.type === "bone") {
      const L = r * sx, b = new THREE.CapsuleGeometry(r * 0.22 * sz, 2 * L, 6, 16); b.rotateZ(Math.PI / 2); parts.push(b);
      for (const ex of [-1, 1]) for (const ez of [-1, 1]) ball(ex * L, 0, ez * r * 0.25 * sz, r * 0.3 * sz, r * 0.3 * sz, r * 0.3 * sz);
    } else {
      for (const d of [-1, 1]) ball(d * r * 0.55 * sx, 0, 0, r * 0.55 * sx, r * 0.2 * sy, r * 0.4 * sz);
      const k = r * 0.24 * Math.min(sx, sz); ball(0, 0, 0, k, k, k);
    }
    g = mergeGeometries(parts.map((q) => q.toNonIndexed()));
  } else if (sh.type === "text") {  // 文字: 薄板預覽, 字的樣子貼在上面
    const hgt = r * 1.6 * sz, wid = Math.min(r * 10 * sx, hgt * 0.85 * Math.max(1, [...(sh.text || "Hi")].length));
    g = new THREE.BoxGeometry(wid, r * 0.6 * sy, hgt);
  } else {  // heart: 尖端朝下
    const k = (r * 2 * sx) / 1.15, pts = [];
    for (let i = 0; i <= 64; i++) { const t = (i / 64) * Math.PI * 2; const x = 16 * Math.sin(t) ** 3, y = 13 * Math.cos(t) - 5 * Math.cos(2 * t) - 2 * Math.cos(3 * t) - Math.cos(4 * t); pts.push([x / 34 * k, (y + 2) / 34 * k]); }
    g = new THREE.ExtrudeGeometry(shape2d(pts), { depth: r * 0.8 * sy, bevelEnabled: false }); g.translate(0, 0, -r * 0.4 * sy); g.rotateX(Math.PI / 2);
  }
  return g;
}
function edRender() {
  ED.group.clear();
  if (!ED.on || !cur || !xf()) return;
  (cur.shapes || []).forEach((sh, i) => {
    const sel = i === ED.sel;
    const mat = new THREE.MeshStandardMaterial({
      color: sh.color, transparent: true, opacity: sh.op === "cut" ? 0.35 : (sel ? 0.92 : 0.8), roughness: 0.5,
      emissive: sel ? 0x553344 : 0x000000, wireframe: sh.op === "cut" && !sel, depthWrite: sh.op !== "cut" });
    if (sh.type === "text") {  // 字貼在薄板正面
      const cv = document.createElement("canvas"); cv.width = 512; cv.height = 128;
      const g2 = cv.getContext("2d"); g2.fillStyle = "#ffffff"; g2.font = "bold 96px 'Microsoft JhengHei', sans-serif";
      g2.textAlign = "center"; g2.textBaseline = "middle"; g2.fillText(sh.text || "Hi", 256, 68);
      mat.alphaMap = new THREE.CanvasTexture(cv); mat.alphaTest = 0.3;
    }
    const m = new THREE.Mesh(shapeGeometry(sh), mat);
    m.position.set(u2mm(sh.pos[0], 0), u2mm(sh.pos[1], 1), u2mm(sh.pos[2], 2));
    m.rotation.set(...sh.rot.map((d) => THREE.MathUtils.degToRad(d)), "ZYX");  // 和捏塑程式一樣: 先 X、再 Y、最後 Z
    m.userData.idx = i;
    ED.group.add(m);
    if (sel) { const box = new THREE.BoxHelper(m, 0xf472b6); ED.group.add(box); }
  });
}
function edSet(fn, label = "") {  // 改規格 -> 記錄復原、更新預覽與面板
  fn();
  pushHist(); edRender(); edPanel();
  $("specDesc").textContent = "（已修改）";
}
const fmt = (v, d = 2) => Number(v).toFixed(d);
function edPanel() {
  const P = $("editPanel");
  if (!ED.on) { P.classList.add("hidden"); return; }
  P.classList.remove("hidden");
  const w = edWork(), ok = !!xf();
  if (!w || !ok) {
    P.innerHTML = `<h4>✏ 造型編輯 <span class="grow"></span><button class="link" data-a="close">✕</button></h4><div class="note">${w ? "這個作品還沒捏好，等它捏好再編輯。" : "先選一個作品，或捏一個新的。"}</div>`;
    P.querySelector('[data-a="close"]').onclick = () => edToggle(false);
    return;
  }
  const sp = cur, tw = sp.tweak || {}, shapes = sp.shapes || [], sh = shapes[ED.sel];
  const dirty = JSON.stringify([sp.tweak || {}, sp.shapes || []]) !== ED.applied;
  const mm = (u) => `${fmt(u * xf().s, 1)}`;
  const row = (label, key, val, min, max, step, show) => `<div class="er"><label>${label}</label><input type="range" data-k="${key}" min="${min}" max="${max}" step="${step}" value="${val}"><span class="v">${show}</span></div>`;
  let h = `<h4>✏ 造型編輯 <span class="grow" style="flex:1"></span><button class="link" data-a="close" title="關閉（E）">✕</button></h4>`;
  const tws = TWEAKS.filter(([, , has]) => has(sp));
  h += `<h4>📐 部位大小</h4>` + (tws.length ? tws.map(([k, n]) => row(n, "tw." + k, tw[k] || 1, 0.5, 1.8, 0.05, `${fmt(tw[k] || 1)}×`)).join("")
    : `<div class="note">這個角色沒有耳朵、尾巴、角、帽子、手持物可以調。頭的大小在右邊「進階調整」。</div>`);
  h += `<h4>➕ 加形狀 <span class="note" style="font-weight:400">選一種，再點模型上要放的位置</span></h4><div class="shape-btns">`
    + SHAPES.map(([k, n]) => `<button data-add="${k}" class="${ED.placing === k ? "on" : ""}">${n}</button>`).join("") + `</div>`;
  h += `<div class="er" style="margin-top:6px"><label>新形狀顏色</label><input type="color" id="edColor" value="${ED.color}" list="palette"><span></span></div>`;
  if (shapes.length) h += `<h4>🧩 我加的形狀（${shapes.length}）</h4><div class="chips">` + shapes.map((x, i) =>
    `<button data-sel="${i}" class="${i === ED.sel ? "on" : ""}" title="${x.op === "cut" ? "挖掉" : "加上"}"><span style="color:${x.color}">${x.op === "cut" ? "◌" : "●"}</span> ${i + 1}. ${SHAPE_NAME[x.type]}</button>`).join("") + `</div>`;
  if (sh) {
    h += `<h4>🎯 ${ED.sel + 1}. ${SHAPE_NAME[sh.type]}</h4>`
      + `<div class="er"><label>做法</label><span class="seg2"><button data-op="add" class="${sh.op !== "cut" ? "on" : ""}">加上</button><button data-op="cut" class="${sh.op === "cut" ? "on" : ""}">挖掉</button></span><span></span></div>`
      + row("大小", "size", sh.size, 0.02, 0.45, 0.005, `${mm(sh.size)}mm`)
      + row("寬（左右）", "st.0", sh.stretch[0], 0.3, 3, 0.05, `${fmt(sh.stretch[0])}×`)
      + row("厚（前後）", "st.1", sh.stretch[1], 0.3, 3, 0.05, `${fmt(sh.stretch[1])}×`)
      + row("高（上下）", "st.2", sh.stretch[2], 0.3, 3, 0.05, `${fmt(sh.stretch[2])}×`)
      + row("左右位置", "pos.0", sh.pos[0], -1.2, 1.2, 0.005, `${mm(sh.pos[0])}`)
      + row("前後位置", "pos.1", sh.pos[1], -1.2, 1.2, 0.005, `${mm(sh.pos[1])}`)
      + row("上下位置", "pos.2", sh.pos[2], -0.1, 2.6, 0.005, `${mm(sh.pos[2])}`)
      + row("前後傾斜", "rot.0", sh.rot[0], -180, 180, 1, `${fmt(sh.rot[0], 0)}°`)
      + row("左右傾斜", "rot.1", sh.rot[1], -180, 180, 1, `${fmt(sh.rot[1], 0)}°`)
      + row("轉向", "rot.2", sh.rot[2], -180, 180, 1, `${fmt(sh.rot[2], 0)}°`)
      + (sh.type === "text" ? `<div class="er"><label>文字</label><input type="text" data-k="text" maxlength="12" value="${esc(sh.text || "")}"><span></span></div>` : "")
      + `<div class="er"><label>顏色</label><input type="color" data-k="color" value="${sh.color}" list="palette"><span></span></div>`
      + (sh.op !== "cut" ? `<label class="chk" style="display:flex;gap:6px;margin:4px 0"><input type="checkbox" data-k="blend" ${sh.blend ? "checked" : ""}> 和身體平滑融合（沒有接縫）</label>` : `<div class="note">挖掉：把這個形狀從模型扣掉（洞壁用它的顏色）。</div>`)
      + `<div class="mini-btns"><button data-a="mirror" title="在另一邊放一個左右對稱的">🪞 左右對稱一份</button><button data-a="dup">⧉ 複製</button><button data-a="del">🗑 刪除</button><button data-a="desel">取消選取</button></div>`;
  }
  h += `<div class="apply"><button class="btn btn-ghost" data-a="undo" title="Ctrl+Z" ${histI <= 0 ? "disabled" : ""}>↶ 復原</button>`
    + `<button class="btn btn-primary" data-a="apply" ${S && S.job ? "disabled" : ""}>${dirty ? "✔ 套用（重新捏）" : "✔ 已套用"}</button></div>`
    + `<div class="note ${dirty ? "dirty" : ""}">${dirty ? "⚠ 還沒套用：半透明的是預覽，按「套用」才會真的捏進模型（約 10～20 秒）。部位大小套用後才看得到。" : "預覽和模型一致。可以拖曳旋轉畫面，從各個角度檢查。"}</div>`;
  P.innerHTML = h;
  P.querySelector('[data-a="close"]').onclick = () => edToggle(false);
  P.querySelectorAll("[data-add]").forEach((b) => (b.onclick = () => edPlace(ED.placing === b.dataset.add ? null : b.dataset.add)));
  const ec = P.querySelector("#edColor"); if (ec) ec.oninput = () => { ED.color = ec.value; };
  P.querySelectorAll("[data-sel]").forEach((b) => (b.onclick = () => { ED.sel = +b.dataset.sel; edRender(); edPanel(); }));
  P.querySelectorAll("[data-op]").forEach((b) => (b.onclick = () => edSet(() => { sh.op = b.dataset.op; if (sh.op === "cut") sh.blend = false; })));
  P.querySelectorAll("input[data-k]").forEach((el) => {
    el.addEventListener("input", () => {
      const k = el.dataset.k, v = el.type === "checkbox" ? el.checked : (el.type === "color" || el.type === "text") ? el.value : Number(el.value);
      if (k.startsWith("tw.")) { cur.tweak = Object.assign({}, cur.tweak, { [k.slice(3)]: v }); }
      else if (k === "size") sh.size = v;
      else if (k.startsWith("st.")) sh.stretch[+k.slice(3)] = v;
      else if (k.startsWith("pos.")) sh.pos[+k.slice(4)] = v;
      else if (k.startsWith("rot.")) sh.rot[+k.slice(4)] = v;
      else sh[k] = v;
      edRender();
      const out = el.parentElement.querySelector(".v");  // 拖曳中只更新數字, 不重畫面板 (不打斷拖曳)
      if (out) out.textContent = k.startsWith("tw.") || k.startsWith("st.") ? `${fmt(v)}×` : k.startsWith("rot.") ? `${fmt(v, 0)}°` : `${mm(v)}${k === "size" ? "mm" : ""}`;
    });
    el.addEventListener("change", () => { pushHist(); edPanel(); $("specDesc").textContent = "（已修改）"; });
  });
  const A = (a, fn) => { const b = P.querySelector(`[data-a="${a}"]`); if (b) b.onclick = fn; };
  A("mirror", () => edSet(() => { const c = JSON.parse(JSON.stringify(sh)); c.pos[0] = -c.pos[0]; c.rot[1] = -c.rot[1]; c.rot[2] = -c.rot[2]; cur.shapes.push(c); ED.sel = cur.shapes.length - 1; }));
  A("dup", () => edSet(() => { const c = JSON.parse(JSON.stringify(sh)); c.pos[0] += sh.size * 1.5; cur.shapes.push(c); ED.sel = cur.shapes.length - 1; }));
  A("del", () => edSet(() => { cur.shapes.splice(ED.sel, 1); ED.sel = -1; }));
  A("desel", () => { ED.sel = -1; edRender(); edPanel(); });
  A("undo", () => { goHist(-1); edPanel(); });
  A("apply", async () => {
    if (!selId) return;
    ED.applied = JSON.stringify([cur.tweak || {}, cur.shapes || []]);
    await sculpt(true);
    toast("✏ 套用中：重新捏塑（左邊清單看進度）");
  });
}
function edPlace(type) {
  ED.placing = type;
  $("viewer").classList.toggle("placing", !!type);
  $("placeHint").classList.toggle("hidden", !type);
  if (type) $("placeHint").textContent = `點模型上要放「${SHAPE_NAME[type]}」的位置（Esc 取消）`;
  edPanel();
}
function edToggle(on = !ED.on) {
  const w = curWork();
  if (on && w && w.spec && (!cur || JSON.stringify(cur.seed) !== JSON.stringify(w.spec.seed) || $("specDesc").textContent !== "（已修改）")) {
    setSpec(JSON.parse(JSON.stringify(w.spec)), w.desc);  // 從這個作品的規格開始改
  }
  ED.on = on; ED.sel = -1;
  if (cur) { cur.shapes = cur.shapes || []; cur.tweak = cur.tweak || {}; }
  ED.applied = cur ? JSON.stringify([cur.tweak, cur.shapes]) : "";
  if (on && explode) $("segExplode").querySelector('[data-x="0"]').click();  // 編輯時看組合的樣子
  $("btnEdit").classList.toggle("on", on);
  $("btnEdit").textContent = on ? "✏ 編輯中（E 關閉）" : "✏ 造型編輯";
  if (!on) edPlace(null);
  edRender(); edPanel();
}
$("btnEdit").onclick = () => edToggle();
// 點模型: 放形狀 / 選形狀 (拖曳是轉畫面, 不算點)
const ray = new THREE.Raycaster(), ndc = new THREE.Vector2();
let downXY = null;
renderer.domElement.addEventListener("pointerdown", (e) => { downXY = [e.clientX, e.clientY]; });
renderer.domElement.addEventListener("pointerup", async (e) => {
  if (!ED.on || !downXY || Math.hypot(e.clientX - downXY[0], e.clientY - downXY[1]) > 5 || !model || !xf()) return;
  const r = renderer.domElement.getBoundingClientRect();
  ndc.set(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
  ray.setFromCamera(ndc, camera);
  if (!ED.placing) {  // 選形狀
    const hit = ray.intersectObjects(ED.group.children.filter((o) => o.isMesh), false)[0];
    if (hit) { ED.sel = hit.object.userData.idx; edRender(); edPanel(); }
    return;
  }
  const meshes = model.children.filter((o) => o.isMesh);
  const hit = ray.intersectObjects(meshes, false)[0];
  if (!hit) { toast("要點在模型上"); return; }
  const local = model.worldToLocal(hit.point.clone());  // 模型座標 (mm, Z 朝上)
  const n = hit.face ? hit.face.normal.clone() : new THREE.Vector3(0, 0, 1);
  const size = 0.06, push = size * 0.35;
  const pos = [0, 1, 2].map((i) => +(mm2u(local.getComponent(i), i) + n.getComponent(i) * push).toFixed(4));
  // 讓形狀的「高」朝外 (圓錐、圓柱長在表面上): 法線轉成旋轉角度
  // R = Rz·Ry·Rx 把 (0,0,1) 轉到 n: X 角 = asin(-ny)、Y 角 = atan2(nx, nz)
  const rotX = THREE.MathUtils.radToDeg(Math.asin(Math.max(-1, Math.min(1, -n.y)))), rotY = THREE.MathUtils.radToDeg(Math.atan2(n.x, n.z));
  const sh = { type: ED.placing, pos, size, stretch: [1, 1, 1], rot: ["cone", "cylinder", "capsule", "drop", "pyramid"].includes(ED.placing) ? [Math.round(rotX), Math.round(rotY), 0] : [0, 0, 0],
    color: ED.color, op: "add", blend: false };
  if (sh.type === "text") {
    const t = await askText("立體文字要寫什麼？（最多 12 個字，中英文都可以）", { value: "Hi", ok: "放上去", title: "Ａ 文字" });
    if (!t) return;
    sh.text = t;
  }
  edSet(() => { cur.shapes = cur.shapes || []; cur.shapes.push(sh); ED.sel = cur.shapes.length - 1; });
  sfx("pop");
  if (!e.shiftKey) edPlace(null);  // Shift + 點: 連續放
});
document.addEventListener("keydown", (e) => {
  if (typing(e) || document.querySelector(".cdlg-mask")) return;
  if (e.key === "Escape" && ED.placing) { edPlace(null); return; }
  if ((e.key === "e" || e.key === "E") && !e.ctrlKey && !e.altKey) { e.preventDefault(); edToggle(); return; }
  if (ED.on && ED.sel >= 0 && (e.key === "Delete" || e.key === "Backspace")) {
    e.preventDefault(); e.stopImmediatePropagation();
    edSet(() => { cur.shapes.splice(ED.sel, 1); ED.sel = -1; });
  }
}, true);
setInterval(() => { if (ED.on) { const P = $("editPanel"); if (P && !P.matches(":hover") && !document.activeElement?.closest?.("#editPanel")) edPanel(); } }, 1500);


// ================================================================ 🖐 自由捏塑（像 Nomad：筆刷直接在網格上捏）
const BRUSHES = [["draw", "⬆ 拉高", "把表面往外拉（按住 Ctrl 往內壓）"], ["smooth", "〰 抹平", "讓表面變平滑（任何筆刷按住 Shift 也會暫時變抹平）"],
  ["grab", "✋ 抓取", "抓住一塊拖到別的地方"], ["inflate", "🎈 膨脹", "沿著表面方向鼓起來（Ctrl 縮小）"],
  ["flatten", "▭ 壓平", "壓成平面"], ["pinch", "🤏 捏緊", "往筆刷中心收，做出稜線"], ["crease", "✂ 刻線", "刻出凹線（Ctrl 變成凸線）"],
  ["paint", "🖌 塗色", "塗上印材顏色"]];
const SC = { on: false, mesh: null, root: null, brush: localStorage.getItem("d.brush") || "draw", radius: +(localStorage.getItem("d.bR") || 6),
  strength: +(localStorage.getItem("d.bS") || 0.5), sym: localStorage.getItem("d.bSym") !== "0", invert: false, paintIdx: 0,
  undo: [], redo: [], dirty: false, stroke: null, cursor: null, reloadFor: null, busy: false };
const srgbLin = (c) => (c <= 0.04045 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4));
const hexLin = (h) => [1, 3, 5].map((i) => srgbLin(parseInt(h.slice(i, i + 2), 16) / 255));

function scBuild(geo, w) {
  const pos = geo.attributes.position.array;
  const n = pos.length / 3, idx = geo.index.array;
  // 頂點鄰居 (CSR)
  const deg = new Uint32Array(n);
  for (let f = 0; f < idx.length; f += 3) { deg[idx[f]] += 2; deg[idx[f + 1]] += 2; deg[idx[f + 2]] += 2; }
  const start = new Uint32Array(n + 1);
  for (let i = 0; i < n; i++) start[i + 1] = start[i] + deg[i];
  const nb = new Uint32Array(start[n]), fill = start.slice(0, n);
  for (let f = 0; f < idx.length; f += 3) {
    const a = idx[f], b = idx[f + 1], c = idx[f + 2];
    nb[fill[a]++] = b; nb[fill[a]++] = c; nb[fill[b]++] = a; nb[fill[b]++] = c; nb[fill[c]++] = a; nb[fill[c]++] = b;
  }
  // 原本的顏色 (線性) + 印材編號 (塗色用)
  const col = geo.attributes.color, pal = w.result.palette.map(hexLin);
  const orig = new Float32Array(n * 3), labels = new Uint8Array(n);
  for (let i = 0; i < n; i++) {
    const r = col ? srgbLin(col.getX(i)) : 0.7, g = col ? srgbLin(col.getY(i)) : 0.7, b = col ? srgbLin(col.getZ(i)) : 0.7;
    orig[i * 3] = r; orig[i * 3 + 1] = g; orig[i * 3 + 2] = b;
    let best = 0, bd = 1e9;
    pal.forEach((p, k) => { const d = (p[0] - r) ** 2 + (p[1] - g) ** 2 + (p[2] - b) ** 2; if (d < bd) { bd = d; best = k; } });
    labels[i] = best;
  }
  Object.assign(SC, { n, nbStart: start, nb, orig, labels, painted: new Uint8Array(n), pal, colors: new Float32Array(orig) });
  geo.setAttribute("color", new THREE.BufferAttribute(SC.colors, 3));
}
function scEnter() {
  const w = curWork(), r = w && w.result;
  if (!r) { toast("先捏好一個作品"); return; }
  if ((r.pieces || []).length) { toast("拆件的作品不能自由捏塑：先在輸出把「可拆件」全部取消勾選，再更新作品"); return; }
  if (w.status === "running" || w.status === "queued") { toast("這個作品正在處理"); return; }
  if (ED.on) edToggle(false);
  if (explode) $("segExplode").querySelector('[data-x="0"]').click();
  SC.busy = true;
  toast("🖐 載入可以捏的網格…", 4000);
  loader.load(fileUrl(r.glb_full, Date.now()), (g) => {
    SC.busy = false;
    let src = null;
    g.scene.traverse((o) => { if (o.isMesh && !src) src = o; });
    if (!src || !src.geometry.index) { toast("這個模型的網格不能捏（沒有相連的頂點）"); return; }
    const geo = src.geometry.clone();
    geo.deleteAttribute("normal");
    scBuild(geo, w);
    geo.computeVertexNormals();
    SC.mesh = new THREE.Mesh(geo, new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.55 }));
    SC.root = new THREE.Group();
    SC.root.rotation.copy(model.rotation); SC.root.position.copy(model.position);
    SC.root.add(SC.mesh);
    scene.add(SC.root);
    model.visible = false;
    SC.cursor = new THREE.Mesh(new THREE.RingGeometry(0.92, 1, 48), new THREE.MeshBasicMaterial({ color: 0xf472b6, side: THREE.DoubleSide, depthTest: false, transparent: true }));
    SC.cursor.renderOrder = 10; SC.cursor.visible = false;
    SC.mesh.add(SC.cursor);
    Object.assign(SC, { on: true, workId: w.id, undo: [], redo: [], dirty: false });
    $("btnSculptMode").classList.add("on"); $("btnSculptMode").textContent = "🖐 捏塑中（S 離開）";
    $("viewer").classList.add("sculpting");
    vt.spin = false; applyTools();
    scPanel();
    toast("🖐 在模型上拖曳就能捏；空白處拖曳轉畫面", 4000);
  }, undefined, () => { SC.busy = false; toast("載入網格失敗"); });
}
async function scExit(force = false) {
  if (!SC.on) return;
  if (SC.dirty && !force && !(await askConfirm("捏好的造型還沒存檔，要放棄嗎？", { ok: "放棄修改", danger: true }))) return;
  scene.remove(SC.root);
  SC.root = SC.mesh = null; SC.on = false;
  if (model) model.visible = true;
  controls.enabled = true;
  $("btnSculptMode").classList.remove("on"); $("btnSculptMode").textContent = "🖐 自由捏塑";
  $("viewer").classList.remove("sculpting");
  $("sculptPanel").classList.add("hidden");
}
$("btnSculptMode").onclick = () => (SC.on ? scExit() : scEnter());

function scPanel() {
  const P = $("sculptPanel");
  if (!SC.on) { P.classList.add("hidden"); return; }
  P.classList.remove("hidden");
  const w = S.works.find((x) => x.id === SC.workId);
  const pal = (w && w.result && w.result.palette) || [];
  const row = (label, id, val, min, max, step, show) => `<div class="er"><label>${label}</label><input type="range" id="${id}" min="${min}" max="${max}" step="${step}" value="${val}"><span class="v" id="${id}V">${show}</span></div>`;
  const tip = (BRUSHES.find((b) => b[0] === SC.brush) || [])[2] || "";
  P.innerHTML = `<h4>🖐 自由捏塑 <span style="flex:1"></span><button class="link" data-a="close" title="離開（S）">✕</button></h4>`
    + `<div class="brushes">${BRUSHES.map(([k, n, t], i) => `<button data-b="${k}" class="${SC.brush === k ? "on" : ""}" title="${t}（${i + 1}）">${n}</button>`).join("")}</div>`
    + `<div class="note" style="margin:6px 0">${esc(tip)}</div>`
    + row("筆刷大小", "scR", SC.radius, 1, 30, 0.5, `${SC.radius} mm`)
    + row("力道", "scS", SC.strength, 0.05, 1, 0.05, `${Math.round(SC.strength * 100)}%`)
    + `<label class="chk" style="display:flex;gap:6px;margin:4px 0"><input type="checkbox" id="scSym" ${SC.sym ? "checked" : ""}> 左右對稱（X）</label>`
    + `<label class="chk" style="display:flex;gap:6px;margin:4px 0"><input type="checkbox" id="scInv" ${SC.invert ? "checked" : ""}> 反向（往內壓／縮小；也可以按住 Ctrl）</label>`
    + (SC.brush === "paint" ? `<h4>🎨 塗色用的印材</h4><div class="paint-pal">${pal.map((c, i) => `<button data-p="${i}" class="${SC.paintIdx === i ? "on" : ""}" style="background:${c}" title="印材 ${i + 1}：${c}"></button>`).join("")}</div>` : "")
    + `<div class="note" style="margin-top:8px">在模型上拖曳＝捏；空白處拖曳＝轉畫面、右鍵＝移動、滾輪＝縮放。<kbd>[</kbd> <kbd>]</kbd> 筆刷大小、<kbd>1</kbd>～<kbd>8</kbd> 換筆刷、<kbd>Shift</kbd> 暫時抹平、<kbd>Ctrl</kbd>+<kbd>Z</kbd> 復原。</div>`
    + `<div class="mini-btns" style="margin-top:8px"><button data-a="undo" ${SC.undo.length ? "" : "disabled"}>↶ 復原（${SC.undo.length}）</button><button data-a="redo" ${SC.redo.length ? "" : "disabled"}>↷ 重做</button>`
    + (w && w.result && w.result.sculpted ? `<button data-a="revert" title="回到第一次自由捏塑之前的樣子">⟲ 還原成捏塑前</button>` : "") + `</div>`
    + `<div class="apply"><button class="btn btn-ghost" data-a="cancel">取消</button><button class="btn btn-primary" data-a="save" ${SC.dirty ? "" : "disabled"}>💾 存檔（重新輸出 STL／3MF）</button></div>`
    + `<div class="note ${SC.dirty ? "dirty" : ""}">${SC.dirty ? "⚠ 還沒存檔。存檔後會重新輸出列印檔，原本的檔案會備份，可以隨時還原。" : "提示：先用大筆刷、低力道慢慢捏，再用抹平修飾。"}</div>`
    + `<div class="note" style="margin-top:6px">⚠ 自由捏塑是改最後的網格：之後如果用「更新目前作品」照規格重新捏，手捏的修改會被蓋掉。</div>`;
  P.querySelector('[data-a="close"]').onclick = () => scExit();
  P.querySelectorAll("[data-b]").forEach((b) => (b.onclick = () => { SC.brush = b.dataset.b; localStorage.setItem("d.brush", SC.brush); scPanel(); }));
  P.querySelectorAll("[data-p]").forEach((b) => (b.onclick = () => { SC.paintIdx = +b.dataset.p; scPanel(); }));
  const R = P.querySelector("#scR"), St = P.querySelector("#scS");
  R.oninput = () => { SC.radius = +R.value; localStorage.setItem("d.bR", R.value); P.querySelector("#scRV").textContent = `${SC.radius} mm`; };
  St.oninput = () => { SC.strength = +St.value; localStorage.setItem("d.bS", St.value); P.querySelector("#scSV").textContent = `${Math.round(SC.strength * 100)}%`; };
  P.querySelector("#scSym").onchange = (e) => { SC.sym = e.target.checked; localStorage.setItem("d.bSym", SC.sym ? "1" : "0"); };
  P.querySelector("#scInv").onchange = (e) => { SC.invert = e.target.checked; };
  const A = (a, fn) => { const b = P.querySelector(`[data-a="${a}"]`); if (b) b.onclick = fn; };
  A("undo", () => scUndo(-1)); A("redo", () => scUndo(1)); A("cancel", () => scExit());
  A("save", scSaveNow);
  A("revert", async () => {
    if (!(await askConfirm("還原成第一次自由捏塑之前的樣子？（目前存過的捏塑結果會被取代）", { ok: "還原" }))) return;
    const r = await sculptRevert(SC.workId);
    if (!r.ok) { toast(r.error); return; }
    SC.reloadFor = SC.workId; await scExit(true); toast("⟲ 還原中…");
  });
}
async function scSaveNow() {
  if (!SC.on || !SC.dirty) return;
  const b64 = (arr) => { const u = new Uint8Array(arr.buffer, arr.byteOffset, arr.byteLength); let s = ""; for (let i = 0; i < u.length; i += 0x8000) s += String.fromCharCode.apply(null, u.subarray(i, i + 0x8000)); return btoa(s); };
  const pos = SC.mesh.geometry.attributes.position.array;
  toast("💾 存檔中…（幾秒）", 6000);
  const r = await sculptSave(SC.workId, b64(pos), b64(SC.labels), b64(SC.painted));
  if (!r.ok) { toast(r.error, 6000); sfx("error"); return; }
  SC.reloadFor = SC.workId; sfx("done");
  await scExit(true);
}
function scSnapshot() {
  const pos = SC.mesh.geometry.attributes.position.array;
  SC.undo.push({ pos: pos.slice(), labels: SC.labels.slice(), painted: SC.painted.slice() });
  if (SC.undo.length > 30) SC.undo.shift();
  SC.redo = [];
}
function scRestore(st) {
  const geo = SC.mesh.geometry;
  geo.attributes.position.array.set(st.pos); SC.labels.set(st.labels); SC.painted.set(st.painted);
  for (let i = 0; i < SC.n; i++) {
    const c = SC.painted[i] ? SC.pal[SC.labels[i]] : [SC.orig[i * 3], SC.orig[i * 3 + 1], SC.orig[i * 3 + 2]];
    SC.colors[i * 3] = c[0]; SC.colors[i * 3 + 1] = c[1]; SC.colors[i * 3 + 2] = c[2];
  }
  geo.attributes.position.needsUpdate = true; geo.attributes.color.needsUpdate = true;
  geo.computeVertexNormals(); geo.computeBoundingSphere(); geo.computeBoundingBox();
}
function scUndo(d) {
  const from = d < 0 ? SC.undo : SC.redo, to = d < 0 ? SC.redo : SC.undo;
  if (!from.length) return;
  const pos = SC.mesh.geometry.attributes.position.array;
  to.push({ pos: pos.slice(), labels: SC.labels.slice(), painted: SC.painted.slice() });
  scRestore(from.pop());
  SC.dirty = SC.undo.length > 0;
  sfx("rewind", true); scPanel();
}

// ---------- 筆刷
const scRay = new THREE.Raycaster(), scNdc = new THREE.Vector2();
function scHit(e) {
  const r = renderer.domElement.getBoundingClientRect();
  scNdc.set(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
  scRay.setFromCamera(scNdc, camera);
  const h = scRay.intersectObject(SC.mesh, false)[0];
  if (!h) return null;
  const p = SC.mesh.worldToLocal(h.point.clone());
  const n = h.face.normal.clone();  // 網格座標 (mm)
  return { p, n };
}
const fall = (t) => { const x = 1 - t * t; return x * x; };  // 中心 1、邊緣 0, 平滑
function scApply(c, n, mirror, shiftSmooth, ctrl) {
  const geo = SC.mesh.geometry, P = geo.attributes.position.array, N = geo.attributes.normal.array;
  const R = SC.radius, R2 = R * R;
  const cx = mirror ? -c.x : c.x, cy = c.y, cz = c.z, nx = mirror ? -n.x : n.x, ny = n.y, nz = n.z;
  const brush = shiftSmooth ? "smooth" : SC.brush;
  const inv = (SC.invert !== !!ctrl) ? -1 : 1, k = SC.strength;
  const ids = [], ws = [];
  for (let i = 0; i < SC.n; i++) {
    const dx = P[i * 3] - cx, dy = P[i * 3 + 1] - cy, dz = P[i * 3 + 2] - cz, d2 = dx * dx + dy * dy + dz * dz;
    if (d2 < R2) { ids.push(i); ws.push(fall(Math.sqrt(d2) / R)); }
  }
  if (!ids.length) return;
  if (brush === "paint") {
    const pc = SC.pal[SC.paintIdx];
    ids.forEach((i, j) => {
      if (ws[j] < 0.25) return;
      SC.labels[i] = SC.paintIdx; SC.painted[i] = 1;
      SC.colors[i * 3] = pc[0]; SC.colors[i * 3 + 1] = pc[1]; SC.colors[i * 3 + 2] = pc[2];
    });
    geo.attributes.color.needsUpdate = true;
    return;
  }
  // 筆刷範圍的平均法線 (拉高、壓平用)
  let ax = 0, ay = 0, az = 0;
  ids.forEach((i, j) => { ax += N[i * 3] * ws[j]; ay += N[i * 3 + 1] * ws[j]; az += N[i * 3 + 2] * ws[j]; });
  const al = Math.hypot(ax, ay, az) || 1; ax /= al; ay /= al; az /= al;
  const step = R * 0.06 * k;
  if (brush === "smooth") {
    const tmp = new Float32Array(ids.length * 3);
    ids.forEach((i, j) => {
      let sx = 0, sy = 0, sz = 0; const a = SC.nbStart[i], b = SC.nbStart[i + 1];
      for (let q = a; q < b; q++) { const m = SC.nb[q]; sx += P[m * 3]; sy += P[m * 3 + 1]; sz += P[m * 3 + 2]; }
      const cnt = Math.max(1, b - a), t = Math.min(1, ws[j] * k * 0.9);
      tmp[j * 3] = P[i * 3] + (sx / cnt - P[i * 3]) * t; tmp[j * 3 + 1] = P[i * 3 + 1] + (sy / cnt - P[i * 3 + 1]) * t; tmp[j * 3 + 2] = P[i * 3 + 2] + (sz / cnt - P[i * 3 + 2]) * t;
    });
    ids.forEach((i, j) => { P[i * 3] = tmp[j * 3]; P[i * 3 + 1] = tmp[j * 3 + 1]; P[i * 3 + 2] = tmp[j * 3 + 2]; });
  } else {
    ids.forEach((i, j) => {
      const w = ws[j], o = i * 3;
      if (brush === "draw") { const s = step * w * inv; P[o] += ax * s; P[o + 1] += ay * s; P[o + 2] += az * s; }
      else if (brush === "inflate") { const s = step * w * inv; P[o] += N[o] * s; P[o + 1] += N[o + 1] * s; P[o + 2] += N[o + 2] * s; }
      else if (brush === "flatten") {
        const dd = (P[o] - cx) * ax + (P[o + 1] - cy) * ay + (P[o + 2] - cz) * az, t = Math.min(1, w * k * 0.5);
        P[o] -= ax * dd * t; P[o + 1] -= ay * dd * t; P[o + 2] -= az * dd * t;
      } else if (brush === "pinch" || brush === "crease") {
        let dx = cx - P[o], dy = cy - P[o + 1], dz = cz - P[o + 2];
        const dn = dx * ax + dy * ay + dz * az; dx -= ax * dn; dy -= ay * dn; dz -= az * dn;  // 只往中心收 (沿表面)
        const t = w * k * 0.08; P[o] += dx * t; P[o + 1] += dy * t; P[o + 2] += dz * t;
        if (brush === "crease") { const s = -step * 0.6 * w * inv; P[o] += ax * s; P[o + 1] += ay * s; P[o + 2] += az * s; }
      }
    });
  }
  geo.attributes.position.needsUpdate = true;
  SC.normalsDirty = true;
}
function scCursor(hit) {
  if (!SC.cursor) return;
  if (!hit) { SC.cursor.visible = false; return; }
  SC.cursor.visible = true;
  SC.cursor.position.copy(hit.p).addScaledVector(hit.n, 0.2);
  SC.cursor.lookAt(SC.mesh.localToWorld(hit.p.clone().add(hit.n)));  // lookAt 用世界座標: 環面向表面法線
  SC.cursor.scale.setScalar(SC.radius);
  SC.cursor.material.color.set(SC.brush === "paint" ? (S.works.find((x) => x.id === SC.workId)?.result.palette[SC.paintIdx] || "#f472b6") : 0xf472b6);
}
let scRaf = 0, scLast = null;
host.addEventListener("pointerdown", (e) => {  // capture: 比 OrbitControls 先拿到, 點在模型上就不轉畫面
  if (!SC.on || e.button !== 0 || !SC.mesh) return;
  const hit = scHit(e);
  if (!hit) return;
  controls.enabled = false;
  scSnapshot();
  SC.dirty = true;
  const plane = new THREE.Plane().setFromNormalAndCoplanarPoint(camera.getWorldDirection(new THREE.Vector3()).negate(), SC.mesh.localToWorld(hit.p.clone()));
  SC.stroke = { last: hit, plane, start: hit.p.clone(), grab: null };
  if (SC.brush === "grab" && !e.shiftKey) {  // 抓取: 記住範圍和原本的位置
    const P = SC.mesh.geometry.attributes.position.array, R2 = SC.radius * SC.radius, sets = [];
    for (const mir of SC.sym ? [false, true] : [false]) {
      const cx = mir ? -hit.p.x : hit.p.x, ids = [], ws = [], p0 = [];
      for (let i = 0; i < SC.n; i++) {
        const dx = P[i * 3] - cx, dy = P[i * 3 + 1] - hit.p.y, dz = P[i * 3 + 2] - hit.p.z, d2 = dx * dx + dy * dy + dz * dz;
        if (d2 < R2) { ids.push(i); ws.push(fall(Math.sqrt(d2) / SC.radius)); p0.push(P[i * 3], P[i * 3 + 1], P[i * 3 + 2]); }
      }
      sets.push({ mir, ids, ws, p0 });
    }
    SC.stroke.grab = sets;
  } else {
    scApply(hit.p, hit.n, false, e.shiftKey, e.ctrlKey);
    if (SC.sym) scApply(hit.p, hit.n, true, e.shiftKey, e.ctrlKey);
  }
  e.preventDefault();
}, true);
window.addEventListener("pointermove", (e) => {
  if (!SC.on || !SC.mesh) return;
  scLast = e;
  if (scRaf) return;
  scRaf = requestAnimationFrame(() => {
    scRaf = 0;
    const ev = scLast;
    if (!SC.stroke) { scCursor(scHit(ev)); return; }
    if (SC.stroke.grab) {
      const r = renderer.domElement.getBoundingClientRect();
      scNdc.set(((ev.clientX - r.left) / r.width) * 2 - 1, -((ev.clientY - r.top) / r.height) * 2 + 1);
      scRay.setFromCamera(scNdc, camera);
      const wp = scRay.ray.intersectPlane(SC.stroke.plane, new THREE.Vector3());
      if (!wp) return;
      const lp = SC.mesh.worldToLocal(wp), d = lp.sub(SC.stroke.start);
      const P = SC.mesh.geometry.attributes.position.array;
      for (const st of SC.stroke.grab) {
        const dx = st.mir ? -d.x : d.x;
        st.ids.forEach((i, j) => { const w = st.ws[j]; P[i * 3] = st.p0[j * 3] + dx * w; P[i * 3 + 1] = st.p0[j * 3 + 1] + d.y * w; P[i * 3 + 2] = st.p0[j * 3 + 2] + d.z * w; });
      }
      SC.mesh.geometry.attributes.position.needsUpdate = true;
      SC.normalsDirty = true;
    } else {
      const hit = scHit(ev);
      scCursor(hit);
      if (!hit) return;
      // 沿著拖曳的路徑每隔 1/4 筆刷大小點一次, 線才會連續
      const from = SC.stroke.last.p, dist = from.distanceTo(hit.p), stepLen = Math.max(0.3, SC.radius * 0.25);
      const nSteps = Math.min(12, Math.max(1, Math.floor(dist / stepLen)));
      for (let s = 1; s <= nSteps; s++) {
        const pt = from.clone().lerp(hit.p, s / nSteps);
        scApply(pt, hit.n, false, ev.shiftKey, ev.ctrlKey);
        if (SC.sym) scApply(pt, hit.n, true, ev.shiftKey, ev.ctrlKey);
      }
      SC.stroke.last = hit;
    }
    if (SC.normalsDirty) { SC.mesh.geometry.computeVertexNormals(); SC.normalsDirty = false; }
  });
});
window.addEventListener("pointerup", () => {
  if (!SC.stroke) return;
  SC.stroke = null;
  controls.enabled = true;
  const g = SC.mesh.geometry; g.computeVertexNormals(); g.computeBoundingSphere(); g.computeBoundingBox();
  scPanel();
});
document.addEventListener("keydown", (e) => {
  if (!SC.on || typing(e) || document.querySelector(".cdlg-mask")) return;
  const k = e.key.toLowerCase();
  if (e.ctrlKey && k === "z" && !e.shiftKey) { e.preventDefault(); e.stopImmediatePropagation(); scUndo(-1); }
  else if (e.ctrlKey && (k === "y" || (e.shiftKey && k === "z"))) { e.preventDefault(); e.stopImmediatePropagation(); scUndo(1); }
  else if (e.ctrlKey && k === "s") { e.preventDefault(); e.stopImmediatePropagation(); scSaveNow(); }
  else if (e.key === "[" || e.key === "]") { SC.radius = Math.max(1, Math.min(30, SC.radius + (e.key === "]" ? 1 : -1))); localStorage.setItem("d.bR", SC.radius); scPanel(); }
  else if (/^[1-8]$/.test(e.key) && !e.ctrlKey) { SC.brush = BRUSHES[+e.key - 1][0]; localStorage.setItem("d.brush", SC.brush); scPanel(); }
  else if (k === "x" && !e.ctrlKey) { SC.sym = !SC.sym; scPanel(); toast(SC.sym ? "左右對稱：開" : "左右對稱：關"); }
  else if (e.key === "Escape") { scExit(); }
  else return;
}, true);
document.addEventListener("keydown", (e) => {
  if (typing(e) || document.querySelector(".cdlg-mask") || e.ctrlKey || e.altKey) return;
  if (e.key === "s" || e.key === "S") { e.preventDefault(); SC.on ? scExit() : scEnter(); }
});
