// Img2Print Studio 介面: 輪詢後端 /api/state, 3D 預覽用 Three.js
import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";

const $ = (id) => document.getElementById(id);
const api = async (path, body) => {
  const r = await fetch(path, body === undefined ? {} : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  return r.json();
};
const fileUrl = (p) => "/file?path=" + encodeURIComponent(p);
const fmtMin = (s) => (s >= 90 ? `${(s / 60).toFixed(1).replace(/\.0$/, "")} 分鐘` : `${Math.round(s)} 秒`);
let toastTimer;
function toast(msg, ms = 2600) {
  const t = $("toast"); t.textContent = msg; t.classList.remove("hidden");
  clearTimeout(toastTimer); toastTimer = setTimeout(() => t.classList.add("hidden"), ms);
}

let S = null;           // 最新狀態
let selId = null;       // 選中的任務
let viewMode = "full";  // full (預設: 全彩原貌) / ams / clay (未上色) / wire
let loadedKey = "";     // 目前載入的模型 (路徑 + 模式)
let logTotal = 0;
let insetShow = "orig"; // orig / nobg
let palEdit = {};       // 印材顏色修改 (尚未套用) { taskId: [hex...] }

// ================================================================ 3D 檢視器
const host = $("viewer");
const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
renderer.outputColorSpace = THREE.SRGBColorSpace;
host.appendChild(renderer.domElement);
const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(32, 1, 1, 5000);
camera.position.set(220, 180, 260);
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
  bed.userData.plate = plate;
  const grid = new THREE.GridHelper(size, Math.round(size / 10), 0x2f7d63, 0x1b2a44);
  grid.material.transparent = true; grid.material.opacity = 0.7; bed.add(grid);
  const edge = new THREE.LineSegments(new THREE.EdgesGeometry(new THREE.BoxGeometry(size, 0.01, size)),
    new THREE.LineBasicMaterial({ color: 0x34d399 }));
  bed.add(edge);
  scene.add(bed);
  $("bedChip").textContent = `參考熱床：${size} × ${size} mm`;
}
buildBed(256);

let model = null, modelBox = null;
// 視角方向 (模型正面朝 +Z; 右側 = 鏡頭在 +X, 左側 = 鏡頭在 -X)
const VIEW_DIRS = {
  full: [0, 0.08, 1], front: [0, 0.12, 1], back: [0, 0.12, -1], left: [-1, 0.12, 0], right: [1, 0.12, 0],
  top: [0.001, 1, 0.001], bottom: [0.001, -1, 0.001], iso: [1, 0.55, 1.15],
};
function fitView(which = "full", animate = true) {
  if (!modelBox) return;
  [...$("segCam").children].forEach((b) => b.classList.toggle("on", b.dataset.c === which));
  const size = modelBox.getSize(new THREE.Vector3()), c = modelBox.getCenter(new THREE.Vector3());
  const dir = new THREE.Vector3(...(VIEW_DIRS[which] || VIEW_DIRS.full)).normalize();
  // 依視窗比例與模型在這個方向看到的寬、高, 算出剛好能完整放進畫面的距離 (留 12% 邊)
  const vf = THREE.MathUtils.degToRad(camera.fov) / 2, hf = Math.atan(Math.tan(vf) * camera.aspect);
  const up = Math.abs(dir.y) > 0.9 ? new THREE.Vector3(0, 0, -1) : new THREE.Vector3(0, 1, 0);
  const right = new THREE.Vector3().crossVectors(up, dir).normalize(), up2 = new THREE.Vector3().crossVectors(dir, right);
  const half = size.clone().multiplyScalar(0.5);
  const ext = (axis) => Math.abs(axis.x) * half.x + Math.abs(axis.y) * half.y + Math.abs(axis.z) * half.z;
  const depth = ext(dir), dist = Math.max(ext(up2) / Math.tan(vf), ext(right) / Math.tan(hf)) * 1.12 + depth;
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
// 中間的說明 (沒有模型時): loading = 轉圈, 表示正在做事、不是壞掉
function setEmpty(title, sub, loading = false) {
  const el = $("empty");
  el.classList.remove("hidden");
  el.classList.toggle("loading", loading);
  el.querySelector(".empty-title").textContent = title;
  el.querySelector(".empty-sub").textContent = sub;
}
function showModel(task) {
  const r = task && task.result;
  const path = r && (viewMode === "ams" ? r.glb_ams : r.glb_full || r.glb_ams);
  const ck = task && task.ckpt;
  const env = (S && S.env) || {};
  const keyNow = path ? `${path}|${viewMode}|${(r.palette || []).join()}|${r.rev || ""}`
    : `empty|${task ? task.id : ""}|${task ? task.status : ""}|${ck ? ck.label : ""}|${env.busy}|${env.ok}|${env.label}`;
  if (keyNow === loadedKey) return;
  loadedKey = keyNow;
  if (!path) {
    if (model) { scene.remove(model); model = null; modelBox = null; }
    if (task && task.status === "running") setEmpty("轉換中", "完成後會顯示 3D 模型", true);
    else if (env.busy) setEmpty("正在準備 Python 環境…", `${env.label || "檢查套件中…"}（第一次開啟要載入 PyTorch 等 AI 套件，約 10～30 秒，好了就能開始轉換）`, true);
    else if (!task) setEmpty("還沒有模型", "加入圖片後按「開始轉換」，完成的 3D 模型會顯示在這裡");
    else if (ck && ck.resumable) setEmpty("上次沒有轉換完", `${ck.label}。按右下角「從中斷處繼續」可以接著做，或按「從頭開始」全部重跑`);
    else if (ck && ck.state !== "done") setEmpty("上次沒有轉換完", `${ck.label}。按右下角「開始轉換」`);
    else setEmpty("還沒有模型", env.ok ? "這張還沒轉換，按右下角「開始轉換」" : `這張還沒轉換。Python 環境還沒準備好：${env.label || ""}（右下角「環境設定」）`);
    return;
  }
  const first = !model;
  if (first) setEmpty("載入 3D 模型中…", `${task.name}（上次轉換的結果，模型較大時要幾秒）`, true);
  loader.load(fileUrl(path) + "&t=" + Date.now(), (g) => {
    if (loadedKey !== keyNow) return;
    $("empty").classList.add("hidden");
    if (model) scene.remove(model);
    model = new THREE.Group();
    g.scene.traverse((o) => {
      if (!o.isMesh) return;
      const geo = o.geometry;
      if (!geo.attributes.normal) geo.computeVertexNormals();
      convertGeoColorsToLinear(geo);
      let mat;
      if (viewMode === "wire") {
        mat = new THREE.MeshBasicMaterial({ color: 0x7dd3fc, wireframe: true, transparent: true, opacity: 0.35 });
        const solid = new THREE.Mesh(geo, new THREE.MeshStandardMaterial({ color: 0x1e293b, roughness: 0.9, polygonOffset: true, polygonOffsetFactor: 1 }));
        model.add(solid);
      } else if (viewMode === "clay") {  // 未上色: 同一個模型, 不用頂點顏色
        mat = new THREE.MeshStandardMaterial({ color: 0xb9bdc6, roughness: 0.85, metalness: 0 });
      } else {
        mat = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.72, metalness: 0.0, flatShading: viewMode === "ams" ? false : false });
      }
      model.add(new THREE.Mesh(geo, mat));
    });
    model.rotation.x = -Math.PI / 2; // 模型是 Z 朝上 (列印座標), Three.js 是 Y 朝上
    scene.add(model);
    // 放到熱床正中央、底部貼齊熱床 (不依賴檔案原本的座標), 再算外框給鏡頭對焦
    model.updateMatrixWorld(true);
    const b0 = new THREE.Box3().setFromObject(model, true), c0 = b0.getCenter(new THREE.Vector3());
    model.position.set(-c0.x, -b0.min.y, -c0.z);
    model.updateMatrixWorld(true);
    modelBox = new THREE.Box3().setFromObject(model, true);
    if (first) fitView("full", false);  // 預設: 正面全身
    if (paint.active) paintInit();  // 塗色模式: 換成新載入的分色模型
  }, undefined, (err) => {
    if (loadedKey !== keyNow) return;
    setEmpty("3D 模型載入失敗", `檔案可能被移動或刪除了，重新轉換這張即可（${err && err.message ? err.message : err}）`);
  });
}

function resize() {
  const w = host.clientWidth, h = host.clientHeight;
  // 第三個參數 (updateStyle) 要開: 高 DPI 螢幕上畫布的實際像素是顯示尺寸的 2 倍, 要設定顯示大小才不會被放大裁切
  renderer.setSize(w, h); camera.aspect = w / h; camera.updateProjectionMatrix();
}
new ResizeObserver(resize).observe(host); resize();
const DEBUG = location.search.includes("debug");
let dbgEl = null;
if (DEBUG) { dbgEl = document.createElement("pre"); dbgEl.style.cssText = "position:fixed;top:70px;left:320px;z-index:99;color:#0f0;font:12px monospace;background:#000a;padding:6px"; document.body.appendChild(dbgEl); }
(function loop() {
  controls.update();
  // 仰視 (鏡頭在熱床下面) 時底板改成幾乎透明, 才看得到模型底部
  if (bed && bed.userData.plate) bed.userData.plate.material.opacity = camera.position.y < 0 ? 0.08 : 0.85;
  renderer.render(scene, camera);
  if (dbgEl) {
    const s = modelBox ? modelBox.getSize(new THREE.Vector3()) : null;
    dbgEl.textContent = `cam ${camera.position.toArray().map(Math.round)} tgt ${controls.target.toArray().map(Math.round)}\nbox ${s ? s.toArray().map(Math.round) : "-"} canvas ${host.clientWidth}x${host.clientHeight}`;
  }
  requestAnimationFrame(loop);
})();

$("segView").onclick = (e) => {
  const b = e.target.closest("button"); if (!b) return;
  viewMode = b.dataset.v;
  [...$("segView").children].forEach((x) => x.classList.toggle("on", x === b));
  loadedKey = ""; showModel(curTask());
};
$("segCam").onclick = (e) => { const b = e.target.closest("button"); if (b) fitView(b.dataset.c); };

// ================================================================ 手動塗色 / 取代顏色
// 在 AMS 分色預覽 (減面過的 GLB, 每個三角形一個印材色) 上即時編輯; 同時把每個動作用「模型座標」記下來,
// 按「套用」時送給後端, 由轉換程式套到完整網格 (apply_paint_edits) 並重新輸出 3MF。
const paint = {
  active: false, taskId: null, tool: "brush", r: 3, sel: 0,
  palette: [], add: [], ops: [], undo: [], basePal: [],
  mesh: null, labels: null, cent: null, rgb: [], adj: null, stroke: null, ring: null,
};
const raycaster = new THREE.Raycaster();
const hexOf = (r, g, b) => "#" + [r, g, b].map((x) => x.toString(16).padStart(2, "0")).join("").toUpperCase();
const rgbOf = (h) => [1, 3, 5].map((i) => srgbToLinear(parseInt(h.slice(i, i + 2), 16) / 255));

function paintEnter() {
  const t = curTask(); if (!t || !t.result || !t.result.glb_ams || S.job) return;
  Object.assign(paint, { active: true, taskId: t.id, ops: [], add: [], undo: [], sel: 0, adj: null, stroke: null,
    basePal: [...t.result.palette], palette: [...(palEdit[t.id] || t.result.palette)] });
  $("paintBar").classList.remove("hidden");
  setTool(paint.tool);
  if (viewMode !== "ams") {  // 塗色要在分色預覽上做
    viewMode = "ams";
    [...$("segView").children].forEach((x) => x.classList.toggle("on", x.dataset.v === "ams"));
    loadedKey = ""; showModel(t);  // 載入完成後會呼叫 paintInit
  } else paintInit();
  renderSwatches(t);
}

function paintExit(reload) {
  paint.active = false; paint.mesh = null; paint.labels = null; paint.stroke = null;
  if (paint.ring) { scene.remove(paint.ring); paint.ring = null; }
  $("paintBar").classList.add("hidden"); $("replaceMenu").classList.add("hidden");
  controls.enabled = true;
  if (reload) { loadedKey = ""; showModel(curTask()); }
  renderSwatches(curTask());
}

// 模型載入後: 讀出每個三角形目前是哪個印材, 算三角形中心 (模型座標)
function paintInit() {
  let mesh = null;
  model && model.traverse((o) => { if (!mesh && o.isMesh && o.geometry.attributes.color) mesh = o; });
  if (!mesh) { toast("找不到分色模型，無法塗色"); paintExit(false); return; }
  if (mesh.geometry.index) mesh.geometry = mesh.geometry.toNonIndexed();
  const geo = mesh.geometry, pos = geo.attributes.position, col0 = geo.attributes.color;
  const nv = pos.count, nf = nv / 3;
  const col = new THREE.BufferAttribute(new Float32Array(nv * 3), 3);  // 改成可寫入的浮點顏色
  for (let i = 0; i < nv; i++) col.setXYZ(i, col0.getX(i), col0.getY(i), col0.getZ(i));
  geo.setAttribute("color", col);
  const base = paint.basePal.map(rgbOf);
  const labels = new Int16Array(nf), cent = new Float32Array(nf * 3);
  for (let f = 0; f < nf; f++) {
    const r = col.getX(f * 3), g = col.getY(f * 3), b = col.getZ(f * 3);
    let best = 0, bd = 1e9;  // 對應到最接近的印材 (GLB 顏色是 8 位元, 應該完全相同)
    base.forEach((c, i) => { const d = (c[0] - r) ** 2 + (c[1] - g) ** 2 + (c[2] - b) ** 2; if (d < bd) { bd = d; best = i; } });
    labels[f] = best;
    for (let k = 0; k < 3; k++) cent[f * 3 + k] = (pos.getComponent(f * 3, k) + pos.getComponent(f * 3 + 1, k) + pos.getComponent(f * 3 + 2, k)) / 3;
  }
  Object.assign(paint, { mesh, labels, cent });
  paintRecolorAll();
  if (!paint.ring) {
    paint.ring = new THREE.Mesh(new THREE.RingGeometry(0.82, 1, 48),
      new THREE.MeshBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0.9, depthTest: false, side: THREE.DoubleSide }));
    paint.ring.renderOrder = 999; paint.ring.visible = false; scene.add(paint.ring);
  }
}

function paintRecolorAll() {
  if (!paint.mesh) return;
  paint.rgb = paint.palette.map(rgbOf);
  const col = paint.mesh.geometry.attributes.color, L = paint.labels;
  for (let f = 0; f < L.length; f++) setFace(col, f, L[f]);
  col.needsUpdate = true;
}
function setFace(col, f, lab) { const c = paint.rgb[lab]; for (let k = 0; k < 3; k++) col.setXYZ(f * 3 + k, c[0], c[1], c[2]); }

function pushUndo() {
  paint.undo.push({ labels: paint.labels.slice(), ops: paint.ops.length, palette: [...paint.palette], add: [...paint.add] });
  if (paint.undo.length > 40) paint.undo.shift();
}
function paintUndo() {
  const u = paint.undo.pop(); if (!u) { toast("沒有可以復原的動作"); return; }
  paint.labels = u.labels; paint.ops.length = u.ops; paint.palette = u.palette; paint.add = u.add;
  if (paint.sel >= paint.palette.length) paint.sel = 0;
  paintRecolorAll(); renderSwatches(curTask());
}

// 滑鼠位置 -> 模型上的點 (模型座標 = 預覽 GLB 座標 = 完整網格座標, 單位 mm)
function pick(e) {
  if (!paint.mesh) return null;
  const rc = renderer.domElement.getBoundingClientRect();
  raycaster.setFromCamera(new THREE.Vector2(((e.clientX - rc.left) / rc.width) * 2 - 1, -((e.clientY - rc.top) / rc.height) * 2 + 1), camera);
  const h = raycaster.intersectObject(paint.mesh, false)[0];
  if (!h) return null;
  return { face: h.faceIndex, world: h.point, local: paint.mesh.worldToLocal(h.point.clone()),
    normal: h.face.normal.clone().transformDirection(paint.mesh.matrixWorld) };
}

function brushAt(p) {
  const { cent, labels } = paint, col = paint.mesh.geometry.attributes.color, r2 = paint.r * paint.r, L = paint.sel;
  for (let f = 0; f < labels.length; f++) {
    const dx = cent[f * 3] - p.x, dy = cent[f * 3 + 1] - p.y, dz = cent[f * 3 + 2] - p.z;
    if (dx * dx + dy * dy + dz * dz <= r2 && labels[f] !== L) { labels[f] = L; setFace(col, f, L); }
  }
  col.needsUpdate = true;
}

// 油漆桶: 預覽網格的頂點不共用, 用頂點座標找相鄰三角形
function buildAdj() {
  const pos = paint.mesh.geometry.attributes.position, nv = pos.count, ids = new Int32Array(nv), map = new Map();
  for (let i = 0; i < nv; i++) {
    const k = `${Math.round(pos.getX(i) * 1000)},${Math.round(pos.getY(i) * 1000)},${Math.round(pos.getZ(i) * 1000)}`;
    let id = map.get(k); if (id === undefined) { id = map.size; map.set(k, id); } ids[i] = id;
  }
  const nu = map.size, cnt = new Int32Array(nu + 1);
  for (let i = 0; i < nv; i++) cnt[ids[i] + 1]++;
  for (let i = 0; i < nu; i++) cnt[i + 1] += cnt[i];
  const faces = new Int32Array(nv), fill = cnt.slice(0, nu);
  for (let i = 0; i < nv; i++) faces[fill[ids[i]]++] = (i / 3) | 0;
  paint.adj = { ids, start: cnt, faces };
}
function fillAt(seed) {
  if (!paint.adj) buildAdj();
  const { ids, start, faces } = paint.adj, labels = paint.labels, from = labels[seed], L = paint.sel;
  if (from === L) return;
  const col = paint.mesh.geometry.attributes.color, stack = [seed];
  labels[seed] = L; setFace(col, seed, L);
  while (stack.length) {
    const f = stack.pop();
    for (let k = 0; k < 3; k++) {
      const v = ids[f * 3 + k];
      for (let j = start[v]; j < start[v + 1]; j++) {
        const g = faces[j];
        if (labels[g] === from) { labels[g] = L; setFace(col, g, L); stack.push(g); }
      }
    }
  }
  col.needsUpdate = true;
}

function replaceLabel(a, b) {
  if (a === b) return;
  pushUndo();
  paint.ops.push({ type: "replace", from: a, to: b });
  const col = paint.mesh.geometry.attributes.color, labels = paint.labels;
  for (let f = 0; f < labels.length; f++) if (labels[f] === a) { labels[f] = b; setFace(col, f, b); }
  col.needsUpdate = true;
  toast(`AMS #${a + 1} 的區塊都改成 AMS #${b + 1} 了（套用後印材會少一個）`);
}

function addColor(hex) {
  paint.palette.push(hex); paint.add.push(hex); paint.rgb = paint.palette.map(rgbOf);
  return paint.palette.length - 1;
}

// 用顏色選擇器選一個新顏色 (回呼拿到 #RRGGBB)
let colorCb = null;
function chooseColor(initial, cb) { colorCb = cb; $("colorPick").value = initial; $("colorPick").click(); }

// 滴管: 點到的顏色要取代成哪一個
function showReplaceMenu(a, x, y) {
  const m = $("replaceMenu");
  m.innerHTML = `<div class="rm-title">把 <i style="background:${paint.palette[a]}"></i> AMS #${a + 1} 全部取代成：</div>`
    + paint.palette.map((c, i) => (i === a ? "" : `<button data-to="${i}"><i style="background:${c}"></i>AMS #${i + 1}　${c}</button>`)).join("")
    + `<button data-to="new"><i style="background:conic-gradient(red,yellow,lime,cyan,blue,magenta,red)"></i>新顏色…</button>`
    + `<button data-to="cancel" style="color:var(--muted)">取消</button>`;
  m.style.left = Math.min(x + 8, innerWidth - 240) + "px"; m.style.top = Math.min(y + 8, innerHeight - 60 - paint.palette.length * 34) + "px";
  m.classList.remove("hidden");
  m.onclick = (e) => {
    const b = e.target.closest("button"); if (!b) return;
    m.classList.add("hidden");
    if (b.dataset.to === "cancel") return;
    if (b.dataset.to === "new") { chooseColor(paint.palette[a], (hex) => { pushUndo(); const i = addColor(hex); paint.undo.pop(); replaceLabel(a, i); renderSwatches(curTask()); }); return; }
    replaceLabel(a, +b.dataset.to); renderSwatches(curTask());
  };
}

function setTool(t) {
  paint.tool = t;
  [...$("segTool").children].forEach((b) => b.classList.toggle("on", b.dataset.t === t));
  $("paintSizeBox").style.display = t === "brush" ? "" : "none";
  $("paintHint").textContent = {
    brush: "左鍵在模型上拖曳塗色；在空白處拖曳旋轉、右鍵平移、滾輪縮放",
    fill: "左鍵點模型：把相連的同色區塊整塊換成目前顏色",
    pick: "左鍵點模型上的顏色：選擇要把它全部取代成哪個顏色",
  }[t];
  if (paint.ring) paint.ring.visible = false;
}
function updatePaintCur() {
  const c = paint.palette[paint.sel] || "#FFFFFF";
  $("paintCurChip").style.background = c; $("paintCurName").textContent = `AMS #${paint.sel + 1}`;
  if (paint.ring) paint.ring.material.color.set(c);
}

$("segTool").onclick = (e) => { const b = e.target.closest("button"); if (b) setTool(b.dataset.t); };
$("rngBrush").oninput = (e) => { paint.r = +e.target.value; $("brushVal").textContent = `${paint.r} mm`; };
$("btnPaint").onclick = () => paintEnter();
$("btnPaintUndo").onclick = () => paintUndo();
$("btnPaintCancel").onclick = () => {
  if (paint.ops.length && !confirm("放棄這次的塗色與取代？")) return;
  paintExit(true);
};
$("btnPaintApply").onclick = async () => {
  const t = curTask(); if (!t) return;
  if (!paint.ops.length && paint.palette.join() === paint.basePal.join()) { paintExit(true); return; }
  const r = await api("/api/recolor", { id: t.id, palette: paint.palette, edits: { add: paint.add, ops: paint.ops } });
  if (!r.ok) { toast("目前有工作在跑，稍後再試"); return; }
  delete palEdit[t.id];
  toast("套用中：重新輸出分色後 3MF（約 25 秒）…", 4000);
  paintExit(false);
};
addEventListener("keydown", (e) => {
  if (!paint.active) return;
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "z") { e.preventDefault(); paintUndo(); }
  if (e.key === "Escape") $("replaceMenu").classList.add("hidden");
  if (e.key === "[" || e.key === "]") {  // 調筆刷大小
    paint.r = Math.max(0.5, Math.min(15, paint.r + (e.key === "]" ? 0.5 : -0.5)));
    $("rngBrush").value = paint.r; $("brushVal").textContent = `${paint.r} mm`;
  }
});

// 滑鼠: 點在模型上 = 塗色 (擋掉旋轉); 點在空白處 = 照常旋轉
const cvs = renderer.domElement;
cvs.addEventListener("pointerdown", (e) => {
  if (!paint.active || e.button !== 0) return;
  $("replaceMenu").classList.add("hidden");
  const h = pick(e); if (!h) return;
  e.stopImmediatePropagation(); e.preventDefault();
  if (paint.tool === "brush") {
    pushUndo();
    paint.stroke = { type: "brush", label: paint.sel, r: paint.r, pts: [] };
    paint.ops.push(paint.stroke);
    paint.stroke.pts.push([+h.local.x.toFixed(2), +h.local.y.toFixed(2), +h.local.z.toFixed(2)]);
    paint.lastPt = h.local; brushAt(h.local);
    controls.enabled = false; cvs.setPointerCapture(e.pointerId);
  } else if (paint.tool === "fill") {
    pushUndo();
    paint.ops.push({ type: "fill", label: paint.sel, pt: [h.local.x, h.local.y, h.local.z].map((v) => +v.toFixed(2)) });
    fillAt(h.face);
  } else if (paint.tool === "pick") {
    showReplaceMenu(paint.labels[h.face], e.clientX, e.clientY);
  }
}, { capture: true });
let moveQueued = null;
cvs.addEventListener("pointermove", (e) => {
  if (!paint.active || !paint.mesh) return;
  if (moveQueued) { moveQueued = e; return; }  // 每個畫面只算一次 (射線檢測比較花時間)
  moveQueued = e;
  requestAnimationFrame(() => {
    const ev = moveQueued; moveQueued = null;
    const h = pick(ev);
    if (paint.ring) {
      paint.ring.visible = !!h && paint.tool === "brush";
      if (h) { paint.ring.position.copy(h.world); paint.ring.lookAt(h.world.clone().add(h.normal)); paint.ring.scale.setScalar(paint.r); }
    }
    if (paint.stroke && h) {
      if (h.local.distanceTo(paint.lastPt) >= paint.r * 0.35) {
        paint.stroke.pts.push([+h.local.x.toFixed(2), +h.local.y.toFixed(2), +h.local.z.toFixed(2)]);
        paint.lastPt = h.local; brushAt(h.local);
      }
    }
  });
});
const endStroke = () => { if (paint.stroke) { paint.stroke = null; controls.enabled = true; } };
cvs.addEventListener("pointerup", endStroke);
cvs.addEventListener("pointercancel", endStroke);
cvs.addEventListener("pointerleave", () => { if (paint.ring) paint.ring.visible = false; });

// 編輯模式的色塊清單: 點 = 選塗色顏色; ✎ = 改這個印材的顏色; ＋ = 新增一個顏色
function renderPaintSwatches() {
  const box = $("swatches");
  box.innerHTML = paint.palette.map((c, i) => `<button class="swatch ${i === paint.sel ? "sel" : ""}" data-i="${i}">
      <i style="background:${c}"></i><div><div class="sn">AMS #${i + 1}${i >= paint.basePal.length ? "（新）" : ""}</div><div class="sh">${c}</div></div>
      <span class="sw-edit" data-edit="${i}" title="改這個印材的顏色">✎</span></button>`).join("")
    + (paint.palette.length < 16 ? `<button class="swatch add" data-add="1">＋ 新增顏色</button>` : "");
  $("btnRecolor").classList.add("hidden"); $("btnPaint").classList.add("hidden");
  updatePaintCur();
}
function paintSwatchClick(e) {
  const ed = e.target.closest("[data-edit]"), b = e.target.closest(".swatch");
  if (ed) {
    const i = +ed.dataset.edit;
    chooseColor(paint.palette[i], (hex) => {
      pushUndo(); paint.palette[i] = hex;
      if (i >= paint.basePal.length) paint.add[i - paint.basePal.length] = hex;
      paintRecolorAll(); renderPaintSwatches();
    });
    return;
  }
  if (!b) return;
  if (b.dataset.add) {
    chooseColor("#FFFFFF", (hex) => { pushUndo(); paint.sel = addColor(hex); renderPaintSwatches(); });
    return;
  }
  paint.sel = +b.dataset.i; renderPaintSwatches();
}

// ================================================================ 任務佇列
const curTask = () => S && S.tasks.find((t) => t.id === selId);
const STATUS = { idle: "尚未轉換", queued: "等待中", running: "轉換中", done: "完成", error: "失敗" };

function renderTasks() {
  const box = $("tasks");
  $("taskCount").textContent = S.tasks.length;
  if (!S.tasks.length) { box.innerHTML = `<div class="swatch-empty">還沒有圖片</div>`; return; }
  box.innerHTML = S.tasks.map((t) => {
    const r = t.result;
    const thumb = t.is_model ? (r && r.nobg ? `style="background-image:url('${fileUrl(r.nobg)}')"` : "")
                             : `style="background-image:url('${fileUrl(t.path)}')"`;
    const icon = t.is_model && !(r && r.nobg) ? `<svg viewBox="0 0 24 24"><path d="m12 2 9 5v10l-9 5-9-5V7l9-5Z"/></svg>` : "";
    let stat = STATUS[t.status] || t.status;
    if (t.status === "done" && r && r.size_mm) stat = `完成 · ${Math.round(r.size_mm[2])} mm`;
    if (t.status === "running") stat = `${t.progress}% · ${t.msg || ""}`;
    if (t.status === "idle" && t.ckpt && t.ckpt.state !== "done")
      stat = `${t.ckpt.state === "failed" ? "上次失敗" : "上次中斷"} · 停在 ${t.ckpt.step}/6${t.ckpt.resumable ? " · 可繼續" : ""}`;
    else if (t.status === "idle" || t.status === "queued") stat += ` · 約 ${fmtMin(t.est)}`;
    if (t.status === "error") stat = t.msg;
    const chips = r && r.palette ? `<div class="chips">${r.palette.map((c) => `<i style="background:${c}"></i>`).join("")}</div>` : "";
    const bar = t.status === "running" ? `<div class="bar"><i style="width:${t.progress}%"></i></div>`
      + `<div class="tdetail">${esc(t.detail || "")}<span>${fmtClock(t.elapsed)}</span></div>`
      + (() => { const ac = activity(t); return ac ? `<div class="tact ${ac.warn ? "warn" : ""}">${esc(ac.text)}</div>` : ""; })() : "";
    return `<div class="task ${t.id === selId ? "sel" : ""}" data-id="${t.id}">
      <div class="thumb" ${thumb}>${icon}</div>
      <div class="info"><div class="tname">${esc(t.name)}</div><div class="tstat ${t.status}">${esc(stat)}</div>${bar}${chips}</div>
      <button class="del" data-del="${t.id}" title="移除"><svg viewBox="0 0 24 24"><path d="M18.3 5.7 12 12l6.3 6.3-1.4 1.4L10.6 13.4 4.3 19.7l-1.4-1.4L9.2 12 2.9 5.7l1.4-1.4 6.3 6.3 6.3-6.3z"/></svg></button>
    </div>`;
  }).join("");
}
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
$("tasks").onclick = async (e) => {
  const del = e.target.closest("[data-del]");
  if (del) { e.stopPropagation(); await api("/api/remove", { id: del.dataset.del }); if (selId === del.dataset.del) selId = null; refresh(); return; }
  const card = e.target.closest(".task"); if (!card) return;
  selId = card.dataset.id; insetShow = "orig"; renderAll();
};
$("btnAdd").onclick = async () => { const r = await api("/api/add", {}); if (r.added && r.added.length) { selId = r.added[r.added.length - 1]; refresh(); } };
$("btnClear").onclick = async () => { if (confirm("清空任務佇列？（已輸出的檔案不會刪除）")) { await api("/api/clear", {}); selId = null; refresh(); } };

// ================================================================ 右欄設定
let settingsTimer;
function pushSettings(part) {
  Object.assign(S.settings, part);
  clearTimeout(settingsTimer);
  settingsTimer = setTimeout(() => api("/api/settings", part).then(refresh), 150);
  renderSettings();
}
function setRange(el, v) {
  if (document.activeElement === el) return;  // 使用者正在拖, 不要拉回去
  el.value = v; el.style.setProperty("--p", ((v - el.min) / (el.max - el.min)) * 100 + "%");
}

// 引擎卡片右上角: 在雲端還是本機跑
const laneIco = (cloud) => `<span class="lane-ico${cloud ? " cloud" : ""}" title="${cloud ? "在雲端跑：要網路，圖片會上傳" : "在這台電腦跑：免費、不限次數"}">${cloud ? "☁" : "💻"}</span>`;
function renderSettings() {
  const s = S.settings;
  $("presets").innerHTML = S.presets.map((p) => `<button class="preset ${s.preset === p.key ? "on" : ""}" data-p="${p.key}">
      <div class="pn"><span>${esc(p.name)}</span>${laneIco(p.key === "trellis" || p.key === "direct3d" || (p.key === "custom" && s.preset === "custom" && s.mode === "trellis"))}</div><div class="pd">${esc(p.desc)}</div>
      ${p.sec ? `<div class="pt">約 ${fmtMin(p.sec)} / 張</div>` : `<div class="pt">依設定</div>`}</button>`).join("");
  if (s.preset === "custom") $("adv").open = true;
  [...$("segMode").children].forEach((b) => b.classList.toggle("on", b.dataset.m === s.mode));
  [...$("segQ").children].forEach((b) => b.classList.toggle("on", b.dataset.q === s.hy_quality));
  $("chkPaint").checked = !!s.hy_paint; $("chkCpu").checked = !!s.cpu; $("selRes").value = String(s.res);
  setRange($("rngH"), s.height); $("hVal").textContent = `${Math.round(s.height)} mm`;
  setRange($("rngC"), s.colors); $("cVal").textContent = `${s.colors} 色`;
  $("selBed").value = String(s.bed || 256);
  $("txtOut").value = s.out || "";
}
$("presets").onclick = (e) => {
  const b = e.target.closest(".preset"); if (!b) return;
  if (b.dataset.p === "direct3d" && S.settings.preset !== "direct3d" && !confirm("Direct3D-V3 會把概念圖上傳到作者架設的 Hugging Face 網站，由它做出形狀，再下載回來由本機上色。\n\n免費、匿名上傳，不會送出你的 HF token；但那是別人的網站，請不要用含個人資料的圖片。\n網站不能用時，會自動改用本機模型（比較久）。\n\n要使用嗎？")) return;
  pushSettings({ preset: b.dataset.p }); if (b.dataset.p === "custom") $("adv").open = true;
};
const custom = (part) => pushSettings({ ...part, preset: "custom" });
$("segMode").onclick = (e) => { const b = e.target.closest("button"); if (b) custom({ mode: b.dataset.m, res: b.dataset.m === "relief" ? 220 : 0 }); };
$("segQ").onclick = (e) => { const b = e.target.closest("button"); if (b) custom({ hy_quality: b.dataset.q }); };
$("chkPaint").onchange = (e) => custom({ hy_paint: e.target.checked });
$("chkCpu").onchange = (e) => custom({ cpu: e.target.checked });
$("selRes").onchange = (e) => custom({ res: +e.target.value });
$("rngH").oninput = (e) => { setRange(e.target, +e.target.value); $("hVal").textContent = `${e.target.value} mm`; };
$("rngH").onchange = (e) => pushSettings({ height: +e.target.value });
$("rngC").oninput = (e) => { setRange(e.target, +e.target.value); $("cVal").textContent = `${e.target.value} 色`; };
$("rngC").onchange = (e) => pushSettings({ colors: +e.target.value });
$("selBed").onchange = (e) => { pushSettings({ bed: +e.target.value }); buildBed(+e.target.value); };
// 在 Chibi3D Studio 的分頁裡: 開它的「儲存位置」視窗 (三個工具共用一個資料夾); 單獨執行時自己選
$("btnOut").onclick = async () => { if (parent !== window) return parent.postMessage({ type: "chibi3d:storage" }, "*"); await api("/api/choose_out", {}); refresh(); };

// 印材色塊: 點了改顏色 (先暫存, 按「套用配色」才送出)
let pickIndex = -1;
function renderSwatches(t) {
  if (paint.active) return renderPaintSwatches();
  const box = $("swatches");
  const r = t && t.result;
  $("btnPaint").classList.toggle("hidden", !(r && r.glb_ams) || !!(S && S.job));
  if (!r || !r.palette) {
    box.innerHTML = `<div class="swatch-empty">轉換完成後，這裡會列出每個 AMS 槽位的顏色，點色塊可以改色</div>`;
    $("btnRecolor").classList.add("hidden"); return;
  }
  const cur = palEdit[t.id] || r.palette;
  box.innerHTML = cur.map((c, i) => `<button class="swatch ${c !== r.palette[i] ? "changed" : ""}" data-i="${i}">
      <i style="background:${c}"></i><div><div class="sn">AMS #${i + 1}</div><div class="sh">${c} · ${Math.round((r.share[i] || 0) * 100)}%</div></div></button>`).join("");
  $("btnRecolor").classList.toggle("hidden", !palEdit[t.id]);
}
$("swatches").onclick = (e) => {
  if (paint.active) return paintSwatchClick(e);
  const b = e.target.closest(".swatch"); const t = curTask(); if (!b || !t) return;
  pickIndex = +b.dataset.i;
  const cur = palEdit[t.id] || t.result.palette;
  $("colorPick").value = cur[pickIndex]; $("colorPick").click();
};
$("colorPick").oninput = (e) => {
  if (colorCb) return;  // 塗色模式選顏色: 關掉選擇器時 (change) 才處理
  const t = curTask(); if (!t || pickIndex < 0) return;
  const cur = [...(palEdit[t.id] || t.result.palette)];
  cur[pickIndex] = e.target.value.toUpperCase();
  palEdit[t.id] = cur.join() === t.result.palette.join() ? undefined : cur;
  if (!palEdit[t.id]) delete palEdit[t.id];
  renderSwatches(t);
};
$("colorPick").onchange = (e) => { if (colorCb) { const cb = colorCb; colorCb = null; cb(e.target.value.toUpperCase()); } };
$("btnRecolor").onclick = async () => {
  const t = curTask(); if (!t || !palEdit[t.id]) return;
  const merged = new Set(palEdit[t.id]).size < palEdit[t.id].length;
  const r = await api("/api/recolor", { id: t.id, palette: palEdit[t.id] });
  if (r.ok) { delete palEdit[t.id]; toast(merged ? "套用中：相同顏色的印材會合併…" : "套用配色中…"); }
  else toast("目前有工作在跑，稍後再試");
};

function renderFiles(t) {
  const r = t && t.result;
  if (!r) { $("files").innerHTML = ""; return; }
  const rows = [["STL", r.stl, "單色幾何"], ["3MF", r["3mf"], "分色後 · 多色印表機"], ["3MF", r["3mf_raw"], "分色前 · 全彩"]]
    .filter((x) => x[1]);
  $("files").innerHTML = rows.map(([ft, p, d]) => `<div class="file"><span class="ft">${ft}</span><span class="fd" title="${esc(p)}">${esc(d)}</span></div>`).join("")
    + `<button class="btn btn-ghost btn-block" id="btnOpenOut" style="margin-top:4px">開啟輸出資料夾</button>`;
  $("btnOpenOut").onclick = () => api("/api/open", { path: r.stl });
}

// ================================================================ 中間浮動資訊
function renderCenter(t) {
  const r = t && t.result;
  // 左下: 原圖 / 去背
  if (t) {
    const src = insetShow === "nobg" && r && r.nobg ? r.nobg : (t.is_model ? (r && r.nobg) : t.path);
    $("inset").classList.toggle("hidden", !src);
    if (src) { $("insetImg").src = fileUrl(src); $("insetTitle").textContent = insetShow === "nobg" && r && r.nobg ? (t.is_model ? "模型正面" : "去背主體") : "原圖"; }
    $("insetToggle").classList.toggle("hidden", !(r && r.nobg) || t.is_model);
  } else $("inset").classList.add("hidden");
  // 右下: 尺寸、面數、水密
  if (r && r.size_mm) {
    const [w, d, h] = r.size_mm;
    $("meta").innerHTML = `<span>尺寸 <b>${w} × ${d} × ${h}</b> mm</span><span><b>${(r.faces || 0).toLocaleString()}</b> 面</span>`
      + (r.watertight ? `<span class="ok">✓ 水密，可直接切片</span>` : `<span>⚠ 非水密</span>`);
    $("meta").classList.remove("hidden");
  } else $("meta").classList.add("hidden");
  // 轉換中遮罩 (只在還沒有舊結果時)
  const running = t && t.status === "running";
  $("busyOverlay").classList.toggle("hidden", !(running && !r));
  if (running) {
    $("busyText").textContent = `${t.progress}% · ${t.msg || "處理中…"}`;
    $("busyDetail").textContent = t.detail || "";
    $("busyTime").textContent = `這一步 ${fmtClock(t.step_elapsed)} · 總共 ${fmtClock(t.elapsed)}`;
    const ac = activity(t);
    $("busyAct").textContent = ac ? ac.text : "";
    $("busyAct").classList.toggle("warn", !!(ac && ac.warn));
  }
}
$("insetToggle").onclick = () => { insetShow = insetShow === "orig" ? "nobg" : "orig"; renderAll(); };
$("insetImg").onclick = () => openLightbox($("insetImg").src);

// ================================================================ 底部 / 執行
function renderStatus() {
  const env = S.env;
  $("envDot").className = "dot " + (env.busy ? "busy" : env.ok ? "ok" : "bad");
  $("envLabel").textContent = env.label;
  $("gpuLabel").textContent = env.gpu || "未偵測到 NVIDIA GPU（使用 CPU）";
  const cur = S.tasks.find((x) => x.id === S.current);
  $("jobLabel").textContent = S.job === "convert" && cur ? `目前任務：${cur.name} — ${cur.progress}%`
    : S.job === "recolor" ? "更新印材顏色中…" : S.job === "install" ? "安裝套件中…" : "";
  const t = curTask();
  $("curName").textContent = t ? t.name : "—";
  const badge = $("curBadge");
  badge.className = "badge " + (t ? t.status : "");
  badge.textContent = t ? (STATUS[t.status] || t.status) : "未選擇";
  // 執行按鈕
  const run = $("btnRun");
  if (S.job === "convert") { run.textContent = "停止"; run.classList.add("stop"); run.disabled = false; }
  else {
    run.classList.remove("stop");
    const ck = t && t.ckpt;
    run.textContent = ck && ck.resumable ? "從中斷處繼續" : t && t.status === "done" ? "重新轉換這張" : "開始轉換";
    run.title = ck && ck.done_stages.length ? "會重用上次已完成的部分（設定相同時）" : "";
    run.disabled = !t || !env.ok || !!S.job;
  }
  // 有上次留下的進度時, 多一個「從頭開始」(全部重跑)
  const ckS = t && t.ckpt;
  $("btnRestart").classList.toggle("hidden", !(ckS && ckS.done_stages.length) || !!S.job);
  $("btnRestart").disabled = !env.ok;
  const pending = S.tasks.filter((x) => x.status !== "done").length;
  $("btnRunAll").textContent = `全部轉換（${S.tasks.length} 張）`;
  $("btnRunAll").classList.toggle("hidden", S.tasks.length < 2 || !!S.job);
  const est = t ? t.est : (S.presets.find((p) => p.key === S.settings.preset) || {}).sec;
  $("estText").textContent = !env.ok ? "環境還沒準備好（右下角「環境設定」）"
    : t ? `預估約 ${fmtMin(t.est)}${pending > 1 ? ` · 全部 ${pending} 張約 ${fmtMin(S.tasks.filter((x) => x.status !== "done").reduce((a, x) => a + x.est, 0))}` : ""}${S.settings.cpu ? "（CPU 會慢很多）" : ""}`
    : est ? `每張約 ${fmtMin(est)}` : "—";
}
$("btnRun").onclick = async () => {
  if (S.job === "convert") { await api("/api/stop", {}); return; }
  const t = curTask(); if (!t) return;
  const r = await api("/api/convert", { ids: [t.id] }); if (!r.ok) toast(r.error || "目前有工作在跑");
  refresh();
};
$("btnRestart").onclick = async () => {
  const t = curTask(); if (!t) return;
  if (!confirm(`「${t.name}」上次留下的去背、形狀、貼圖都會刪掉，全部重新跑一次（要幾分鐘）。確定？`)) return;
  const r = await api("/api/convert", { ids: [t.id], restart: true }); if (!r.ok) toast(r.error || "目前有工作在跑");
  refresh();
};
$("btnRunPending").onclick = async () => {
  const ids = (S && S.tasks || []).filter((t) => !t.result && t.status !== "running" && t.status !== "queued").map((t) => t.id);
  if (!ids.length) { toast("目前佇列中沒有未轉換的項目"); return; }
  const r = await api("/api/convert", { ids });
  if (!r.ok) toast(r.error || "目前有工作在跑");
  else toast(`📦 已排入 ${ids.length} 個未轉換項目（可關視窗背景續跑）`);
  refresh();
};
$("btnRunAll").onclick = async () => { const r = await api("/api/convert", { ids: [] }); if (!r.ok) toast(r.error || "目前有工作在跑"); refresh(); };
$("btnLog").onclick = () => $("logDrawer").classList.toggle("open");
$("btnLogClose").onclick = () => $("logDrawer").classList.remove("open");
$("btnEnv").onclick = () => { $("txtVenv").value = S.env.venv || ""; $("envModal").classList.remove("hidden"); };
$("btnEnvClose").onclick = () => $("envModal").classList.add("hidden");
$("btnVenv").onclick = async () => { const r = await api("/api/choose_venv", {}); $("txtVenv").value = r.venv || ""; refresh(); };
$("btnInstall").onclick = async () => { await api("/api/install", {}); toast("開始檢查 / 安裝套件，進度看「執行日誌」"); };

// ================================================================ 放大檢視 (滾輪縮放、拖曳平移)
let lb = { s: 1, x: 0, y: 0, drag: null };
function lbApply() { $("lbImg").style.transform = `translate(${lb.x}px,${lb.y}px) scale(${lb.s})`; }
function lbFit() {
  const img = $("lbImg"), W = innerWidth, H = innerHeight;
  lb.s = Math.min(W / img.naturalWidth, H / img.naturalHeight) * 0.9;
  lb.x = (W - img.naturalWidth * lb.s) / 2; lb.y = (H - img.naturalHeight * lb.s) / 2; lbApply();
}
function openLightbox(src) { const img = $("lbImg"); img.onload = lbFit; img.src = src.replace(/&t=\d+/, ""); $("lightbox").classList.remove("hidden"); }
$("lightbox").onwheel = (e) => {
  e.preventDefault(); const k = e.deltaY < 0 ? 1.2 : 1 / 1.2;
  lb.x = e.clientX - (e.clientX - lb.x) * k; lb.y = e.clientY - (e.clientY - lb.y) * k; lb.s *= k; lbApply();
};
$("lightbox").onmousedown = (e) => { lb.drag = [e.clientX - lb.x, e.clientY - lb.y]; };
window.addEventListener("mousemove", (e) => { if (lb.drag) { lb.x = e.clientX - lb.drag[0]; lb.y = e.clientY - lb.drag[1]; lbApply(); } });
window.addEventListener("mouseup", () => (lb.drag = null));
$("lightbox").ondblclick = lbFit;
window.addEventListener("keydown", (e) => { if (e.key === "Escape") { $("lightbox").classList.add("hidden"); $("envModal").classList.add("hidden"); } });
$("lightbox").oncontextmenu = (e) => { e.preventDefault(); $("lightbox").classList.add("hidden"); };

// ================================================================ 拖放加入圖片
let dragDepth = 0;
window.addEventListener("dragenter", (e) => { e.preventDefault(); dragDepth++; $("dropOverlay").classList.remove("hidden"); });
window.addEventListener("dragleave", () => { if (--dragDepth <= 0) $("dropOverlay").classList.add("hidden"); });
window.addEventListener("dragover", (e) => e.preventDefault());
window.addEventListener("drop", async (e) => {
  e.preventDefault(); dragDepth = 0; $("dropOverlay").classList.add("hidden");
  for (const f of e.dataTransfer.files) {
    const data = await new Promise((ok) => { const fr = new FileReader(); fr.onload = () => ok(fr.result.split(",")[1]); fr.readAsDataURL(f); });
    const r = await api("/api/upload", { name: f.name, data });
    if (r.added && r.added.length) selId = r.added[0];
  }
  refresh();
});

// ================================================================ 輪詢
// 只有資料真的變了才重畫 (每秒輪詢, 不然縮圖會一直重新載入、正在拖的滑桿會被拉回去)
const memo = {};
// 轉換中的「運作狀態」: 用轉換程式每 3 秒的心跳 (CPU / GPU 使用率) 判斷在運算還是卡住
function activity(t) {
  if (!t || t.status !== "running") return null;
  const a = t.act;
  if (t.act_age === null || t.act_age === undefined || !a) {
    return t.elapsed > 90
      ? { warn: true, text: `⚠ 轉換程式啟動了 ${fmtClock(t.elapsed)} 還沒回報，可能卡住了（可按「停止」再重試）` }
      : { warn: false, text: "啟動中：載入 PyTorch 等套件…" };
  }
  if (t.act_age > 20)
    return { warn: true, text: `⚠ 轉換程式已經 ${t.act_age} 秒沒有回應，可能卡住了，或電腦非常忙` };
  const busy = (a.cores || 0) >= 0.05 || (a.gpu || 0) >= 5;
  if (!busy && t.upd_age > 90)
    return { warn: true, text: `⚠ 已經 ${fmtClock(t.upd_age)} 沒有新進度，CPU 和 GPU 都閒置，可能卡住了。可以按「停止」，再按「從中斷處繼續」` };
  const parts = [busy ? "● 運作中" : "○ 等待中", `CPU ${Math.round(a.cpu || 0)}%`];
  if (a.gpu !== undefined) parts.push(`GPU ${Math.round(a.gpu)}%`, `顯示卡記憶體 ${(a.vram / 1024).toFixed(1)} / ${(a.vram_total / 1024).toFixed(1)} GB`);
  parts.push(t.upd_age <= 2 ? "剛剛更新" : `${fmtClock(t.upd_age)} 前更新`);
  return { warn: false, text: parts.join(" · ") };
}

// 秒數 -> m:ss (給「已經過」時間)
function fmtClock(s) { s = Math.max(0, s | 0); return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`; }

function changed(name, ...data) {
  const k = JSON.stringify(data);
  if (memo[name] === k) return false;
  memo[name] = k; return true;
}
function renderAll() {
  if (!S) return;
  if (!selId || !S.tasks.some((t) => t.id === selId)) selId = S.tasks.length ? S.tasks[0].id : null;
  const t = curTask();
  // 塗色中換了任務、或開始轉換: 離開塗色模式 (沒套用的編輯放棄)
  if (paint.active && (selId !== paint.taskId || S.job === "convert")) { toast("已離開塗色模式（沒套用的塗色已放棄）"); paintExit(true); }
  if (changed("tasks", S.tasks, selId)) renderTasks();
  if (changed("settings", S.settings, S.presets)) renderSettings();
  if (changed("swatch", t && t.id, t && t.result, palEdit[t && t.id], S.job)) renderSwatches(t);
  if (changed("files", t && t.result)) renderFiles(t);
  if (changed("center", t && t.id, t && t.status, t && t.progress, t && t.msg, t && t.detail, t && t.elapsed, t && t.result, insetShow)) renderCenter(t);
  renderStatus();
  showModel(t);
}
let firstBed = true;
async function refresh() {
  try {
    S = await api(`/api/state?since=${logTotal}`);
    if (S.log.length) {
      const el = $("log"), atBottom = el.scrollTop + el.clientHeight >= el.scrollHeight - 30;
      el.textContent += S.log.join("\n") + "\n"; logTotal = S.log_total;
      if (el.textContent.length > 400000) el.textContent = el.textContent.slice(-300000);
      if (atBottom) el.scrollTop = el.scrollHeight;
    }
    if (firstBed) { buildBed(S.settings.bed || 256); firstBed = false; }
    renderAll();
  } catch (e) { $("envLabel").textContent = "後端服務沒有回應"; $("envDot").className = "dot bad"; }
}
refresh();
setInterval(refresh, 1000);
// 主視窗縮小 / 叫回來時告訴後端: 縮小時在螢幕右下角顯示小進度條 (mini.py)
document.addEventListener("visibilitychange", () => api("/api/visible", { visible: !document.hidden }).catch(() => {}));

// 測試用: 網址加 ?view=full&cam=front 會在載入後自動切換 (方便自動截圖檢查)
const qs = new URLSearchParams(location.search);
if (qs.get("view") || qs.get("cam")) {
  const wait = setInterval(() => {
    if (!S || !model) return;  // 等狀態和第一個模型都載入好
    clearInterval(wait);
    if (qs.get("view")) document.querySelector(`#segView [data-v="${qs.get("view")}"]`)?.click();
    if (qs.get("cam")) setTimeout(() => document.querySelector(`#segCam [data-c="${qs.get("cam")}"]`)?.click(), 2500);
  }, 300);
}

// 嵌在 Chibi3D Studio 的分頁裡時: 「AI 生圖」分頁可以把概念圖送過來 (加進清單並選取, 不自動開始轉換)
window.addEventListener("message", async (e) => {
  if (!/^http:\/\/127\.0\.0\.1:\d+$/.test(e.origin)) return;  // 只接受本機的 Chibi3D Studio
  const d = e.data || {};
  let r;
  if (d.type === "chibi3d:add-image" && typeof d.path === "string") r = await api("/api/add_path", { path: d.path });
  else if (d.type === "chibi3d:add-file" && typeof d.name === "string" && typeof d.data === "string")
    r = await api("/api/upload", { name: d.name, data: d.data });  // 「雲端轉 3D」分頁拖進來的模型檔
  else return;
  if (r.added && r.added.length) { selId = r.added[0]; refresh(); }
});

