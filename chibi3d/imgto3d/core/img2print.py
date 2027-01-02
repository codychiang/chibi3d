"""
圖片 -> 3D 列印模型 (STL + 多色 3MF)

兩種模式:
  ai     (預設) TripoSR 從單張圖推測完整 360° 立體形狀與顏色
  relief        去背 + 深度估計 -> 前後對稱的厚浮雕 (舊做法, 較快)

共同後處理: 只留最大一塊 -> 平滑 -> 縮放到指定高度 -> 平底 -> 顏色分成 N 種印材色
           -> 輸出 STL (單色幾何) + 3MF (每個三角形帶印材編號, Bambu/Orca/Prusa 開啟即已分色)

用法 (一般用 ../tk_app/main.py 或 ../web_app/main.py 就好, 這是給指令列用的):
  <venv>\\Scripts\\python.exe img2print.py D:\\temp\\images.jpg
  參數: --mode ai|relief  --colors 4 (印材顏色數, 1 = 單色)  --height 80 (mm)
        --res (細緻度; ai 預設 256, relief 預設 220)  --relief 0.35 (浮雕厚度)
        --out <資料夾> (預設: 圖片所在的資料夾)  --cpu (強制用 CPU)
"""
import argparse
import os
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))


def detect_env():
    info = {"python": sys.version.split()[0]}
    try:
        import torch
        info["torch"] = torch.__version__
        info["cuda"] = torch.cuda.is_available()
        if info["cuda"]:
            p = torch.cuda.get_device_properties(0)
            info["gpu"] = f"{p.name} ({p.total_memory / 2**30:.1f} GB)"
    except ImportError:
        info["torch"] = None
        info["cuda"] = False
    for k, v in info.items():
        print(f"  {k:7s}: {v}", flush=True)
    return info


def start_heartbeat(use_gpu, every=3.0):
    """背景每幾秒回報一次「還活著、在忙什麼」: 本程式的 CPU 使用率 + 顯示卡使用率 / 記憶體。
    介面用它分辨「模型正在運算 (CPU/GPU 有在動)」和「卡住了 (都閒置、也沒有新進度)」。"""
    import json as _json
    import shutil
    import subprocess
    import threading
    import time

    smi = shutil.which("nvidia-smi") if use_gpu else None
    ncpu = os.cpu_count() or 1
    no_window = getattr(subprocess, "CREATE_NO_WINDOW", 0)

    def run():
        last_cpu, last_t = time.process_time(), time.time()
        while True:
            time.sleep(every)
            cpu, now = time.process_time(), time.time()
            act = {"cpu": round(100 * (cpu - last_cpu) / max(now - last_t, 1e-6) / ncpu, 1),
                   "cores": round((cpu - last_cpu) / max(now - last_t, 1e-6), 2)}
            last_cpu, last_t = cpu, now
            if smi:
                try:
                    out = subprocess.run([smi, "--query-gpu=utilization.gpu,memory.used,memory.total",
                                          "--format=csv,noheader,nounits"], capture_output=True, text=True,
                                         timeout=5, creationflags=no_window).stdout.strip().splitlines()[0]
                    g, used, tot = (float(x) for x in out.split(","))
                    act.update(gpu=g, vram=used, vram_total=tot)
                except Exception:
                    pass
            print("ACTIVITY " + _json.dumps(act), flush=True)

    threading.Thread(target=run, daemon=True).start()


def detail(msg):
    """目前步驟裡正在做的事 (介面顯示在進度條下方; 另起一行, 不影響 PROGRESS 的步驟數)"""
    print(f"DETAIL {msg}", flush=True)


def remove_bg(img):
    from rembg import remove
    from scipy import ndimage
    sys.path.insert(0, HERE)
    import models
    detail("【載入】去背模型…")
    session = models.download_rembg(report=detail)  # 第一次會先下載 (顯示【下載】進度)
    detail("【AI 運算】辨識主體、去除背景…")
    rgba = remove(img, session=session) if session else remove(img)
    detail("清除雜點、補洞…")
    mask = np.array(rgba)[:, :, 3] > 128
    # 只保留最大連通區塊 (去掉浮水印等雜點), 並補洞
    lab, n = ndimage.label(mask)
    if n > 1:
        sizes = ndimage.sum(mask, lab, range(1, n + 1))
        mask = lab == (np.argmax(sizes) + 1)
    mask = ndimage.binary_fill_holes(mask)
    a = np.array(rgba)
    a[..., 3] = np.where(mask, 255, 0)
    return mask, Image.fromarray(a)


def subdivide_colored(mesh, times=1):
    """每個三角形切成 4 個 (邊中點), 頂點顏色跟著內插。形狀不變, 但分色時色塊邊界的格子變小、比較平順。"""
    import trimesh
    from trimesh.remesh import subdivide
    v, f = mesh.vertices, mesh.faces
    col = np.asarray(mesh.visual.vertex_colors).astype(np.float32)
    for _ in range(times):
        v, f, attr = subdivide(v, f, vertex_attributes={"c": col})
        col = attr["c"]
    return trimesh.Trimesh(v, f, vertex_colors=np.clip(col, 0, 255).astype(np.uint8), process=False)


def largest_part(mesh):
    parts = mesh.split(only_watertight=False)
    return max(parts, key=lambda p: p.area) if len(parts) > 1 else mesh


# ------------------------------------------------------------------ AI 模式 (TripoSR)
def build_ai(rgba, use_cuda, res, k):
    import torch
    import trimesh
    sys.path.insert(0, HERE)
    from tsr.system import TSR
    from tsr.utils import resize_foreground

    dev = "cuda" if use_cuda else "cpu"
    import models
    models.ensure(models.TRIPOSR, "TripoSR 模型", report=detail)
    detail("【載入】TripoSR 模型…")
    model = TSR.from_pretrained("stabilityai/TripoSR", config_name="config.yaml", weight_name="model.ckpt")
    model.renderer.set_chunk_size(8192)
    model.to(dev)

    # TripoSR 要的輸入: 主體佔 85%、灰底的正方形圖
    fg_rgba = resize_foreground(rgba, 0.85)
    fg = np.array(fg_rgba).astype(np.float32) / 255.0
    fg = fg[:, :, :3] * fg[:, :, 3:4] + (1 - fg[:, :, 3:4]) * 0.5
    inp = Image.fromarray((fg * 255).astype(np.uint8))

    with torch.no_grad():
        codes = model([inp], device=dev)
    print("  形狀推測完成，抽取網格中…", flush=True)
    mesh = model.extract_mesh(codes, True, resolution=res)[0]
    del model, codes
    if use_cuda:
        torch.cuda.empty_cache()

    mesh = largest_part(mesh)
    if k > 1:
        mesh = subdivide_colored(mesh)  # 三角形切小 -> 色塊邊界的鋸齒變細
    vis_ratio, palette = photo_colors(mesh, np.array(fg_rgba), k)
    print(f"  正面 {vis_ratio * 100:.0f}% 的頂點改用照片真實顏色與分色，其餘 (背面) 由正面延伸 + AI 顏色參考",
          flush=True)

    # TripoSR 座標: Z 朝上, 正面朝 +X; 轉成正面朝 -Y (切片軟體的「前方」)
    mesh.apply_transform(trimesh.transformations.rotation_matrix(-np.pi / 2, [0, 0, 1]))
    trimesh.smoothing.filter_taubin(mesh, lamb=0.5, nu=-0.53, iterations=8)
    return mesh, palette


def segment_photo(rgb, mask, k, lam=0.8, iters=10):
    """在照片上分色: 調色盤從「平坦區」像素挑 (排除邊界的過渡色), 再用 2D MRF 把色塊整理乾淨。
    rgb: HxWx3 (0~1), mask: HxW bool。回傳 (每個像素的色號, 主體外 = -1; 調色盤 RGB kx3, 0~1)"""
    from skimage.color import rgb2lab
    from scipy import ndimage
    rng = np.random.default_rng(0)
    lab = rgb2lab(rgb)
    m = ndimage.binary_erosion(mask, iterations=2)
    if m.sum() < 200:
        m = mask
    g = sum(np.hypot(ndimage.sobel(lab[..., c], 0), ndimage.sobel(lab[..., c], 1)) for c in range(3))
    flat = m & (g <= max(np.percentile(g[m], 50), 2.0))
    cents = palette_from_pixels(lab[flat] if flat.sum() > 500 else lab[m], k, rng)
    k = len(cents)
    x = lab * LAB_W
    data = ((x[..., None, :] - cents[None, None]) ** 2).sum(-1)
    lbl = data.argmin(-1)
    if k > 1:
        srt = np.sort(data[mask], axis=1)
        lm = lam * np.median(srt[:, 1] - srt[:, 0])
        eye = np.eye(k, dtype=np.float32)
        for _ in range(iters):
            oh = eye[lbl]
            votes = np.zeros_like(oh)
            for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, -1), (1, -1), (-1, 1)):
                votes += np.roll(np.roll(oh, dy, 0), dx, 1)
            lbl = (data - lm * votes).argmin(-1)
        # 只清很小的雜點 (主體 0.03%): 眼睛、嘴巴、髮飾都要留著
        lbl = _merge_small_regions(lbl, mask, k, max(12, int(0.0003 * mask.sum())))
    pal = []
    for j in range(k):
        sel = (lbl == j) & flat & mask
        if sel.sum() < 20:
            sel = (lbl == j) & mask
        pal.append(rgb[sel].mean(0) if sel.any() else np.full(3, 0.5))
    lbl = np.where(mask, lbl, -1)
    return lbl, np.array(pal)


def _merge_small_regions(lbl, mask, k, min_px, rounds=3):
    """照片分色圖上, 面積小於 min_px 的色塊併入周圍最多的顏色 (陰影縫、反光點、雜點)"""
    from scipy import ndimage
    lbl = lbl.copy()
    for _ in range(rounds):
        changed = False
        for j in range(k):
            reg, n = ndimage.label((lbl == j) & mask)
            if n == 0:
                continue
            sizes = np.bincount(reg.ravel(), minlength=n + 1)
            for r_id, sl in enumerate(ndimage.find_objects(reg), start=1):
                if sl is None or sizes[r_id] >= min_px:
                    continue
                # 在色塊外框 +2 像素的範圍內找周圍顏色
                ys = slice(max(0, sl[0].start - 2), sl[0].stop + 2)
                xs = slice(max(0, sl[1].start - 2), sl[1].stop + 2)
                r = reg[ys, xs] == r_id
                ring = ndimage.binary_dilation(r, iterations=2) & ~r & mask[ys, xs]
                around = lbl[ys, xs][ring]
                around = around[around != j]
                if len(around):
                    sub = lbl[ys, xs]
                    sub[r] = np.bincount(around, minlength=k).argmax()
                    changed = True
        if not changed:
            break
    return lbl


def photo_colors(mesh, fg_rgba, k, cam="triposr", cam_dist=1.9, fovy_deg=40.0):
    """把照片投影回模型:
      cam="triposr": TripoSR 座標, 輸入相機固定在 (1.9, 0, 0) 看向原點 (透視), Z 朝上
      cam="ortho_z": 混元座標, Y 朝上、正面朝 +Z; 正交投影, 用剪影外框對齊照片
    正面看得到的頂點直接用照片顏色, 並記下照片分色圖上的色號 (存在頂點色的 alpha: 100+色號);
    看不到的 (背面): 有 AI 顏色時 (TripoSR) 用正面頂點學一個「AI 顏色 -> 照片顏色」的線性校正,
    沒有時 (混元) 沿模型表面取最近的正面顏色; alpha = 254。回傳 (正面頂點比例, 調色盤)。"""
    from scipy import ndimage

    S = fg_rgba.shape[0]
    rgb = fg_rgba[:, :, :3].astype(np.float32) / 255.0
    fmask = fg_rgba[:, :, 3] > 128
    inside = ndimage.binary_erosion(fg_rgba[:, :, 3] > 200, iterations=max(1, S // 200))
    V = np.asarray(mesh.vertices, dtype=np.float64)
    has_ai = cam == "triposr"
    ai = (np.asarray(mesh.visual.vertex_colors)[:, :3].astype(np.float32) / 255.0 if has_ai
          else np.full((len(V), 3), 0.5, np.float32))

    # 頂點法線朝外
    N = np.asarray(mesh.vertex_normals)
    if np.mean(np.einsum("ij,ij->i", N, V - V.mean(0))) < 0:
        N = -N
    if cam == "triposr":
        depth = cam_dist - V[:, 0]
        t = np.tan(np.radians(fovy_deg) / 2)
        to_cam = np.column_stack([cam_dist - V[:, 0], -V[:, 1], -V[:, 2]])
        tol = 0.03

        def project(sign):
            px = (0.5 * sign * V[:, 1] / (depth * t) + 0.5) * S
            py = (0.5 - 0.5 * V[:, 2] / (depth * t)) * S
            return px, py
    else:
        depth = V[:, 2].max() - V[:, 2]
        to_cam = np.tile([0.0, 0.0, 1.0], (len(V), 1))
        tol = 0.015 * np.ptp(V, axis=0).max()
        ys_m, xs_m = np.where(fmask)
        bx0, bx1, by0, by1 = xs_m.min(), xs_m.max() + 1, ys_m.min(), ys_m.max() + 1

        def project(sign, p=(1.0, 1.0, 0.0, 0.0)):
            # 先用模型剪影外框對齊照片主體外框, 再套微調 p = (水平縮放, 垂直縮放, 水平位移, 垂直位移)
            sx, sy, tx, ty = p
            cx, cy, w, h = (bx0 + bx1) / 2, (by0 + by1) / 2, bx1 - bx0, by1 - by0
            x = sign * V[:, 0]
            u = (x - x.min()) / max(np.ptp(x), 1e-9) - 0.5
            v = 0.5 - (V[:, 1].max() - V[:, 1]) / max(np.ptp(V[:, 1]), 1e-9)
            return cx + (u * sx + tx) * w, cy - (v * sy + ty) * h
    facing = np.einsum("ij,ij->i", N, to_cam) / (np.linalg.norm(to_cam, axis=1) + 1e-9) > 0.15

    def visible(px, py, grid=192):
        # 頂點 z-buffer: 每格取最近的深度, 再取 3x3 鄰域最小值, 比它遠太多的視為被擋住
        ix = np.clip((px / S * grid).astype(int), 0, grid - 1)
        iy = np.clip((py / S * grid).astype(int), 0, grid - 1)
        zb = np.full((grid, grid), np.inf)
        np.minimum.at(zb, (iy, ix), depth)
        zb = ndimage.minimum_filter(zb, size=3)
        xi = np.clip(px.astype(int), 0, S - 1)
        yi = np.clip(py.astype(int), 0, S - 1)
        ok = facing & (depth <= zb[iy, ix] + tol) & inside[yi, xi]
        return ok, xi, yi

    def silhouette_err(px, py, grid=128):
        # 模型投影的剪影和照片主體的差異 (1 - IoU), 用來判斷左右有沒有鏡像
        g = np.zeros((grid, grid), bool)
        g[np.clip((py / S * grid).astype(int), 0, grid - 1), np.clip((px / S * grid).astype(int), 0, grid - 1)] = True
        g = ndimage.binary_closing(g, iterations=2)
        mm = np.array(Image.fromarray(fmask.astype(np.uint8) * 255).resize((grid, grid))) > 127
        return 1 - (g & mm).sum() / max((g | mm).sum(), 1)

    # 左右方向: TripoSR 用「AI 顏色和照片顏色比較吻合」的; 混元沒有顏色, 用剪影比較吻合的
    def refine(sign):
        # 座標下降: 微調縮放/位移, 讓模型投影的剪影和照片主體重疊最多 (IoU 最大)
        p = [1.0, 1.0, 0.0, 0.0]
        cur = silhouette_err(*project(sign, p))
        for step_ in (0.06, 0.03, 0.015, 0.008):
            improved = True
            while improved:
                improved = False
                for i in range(4):
                    for d in (step_, -step_):
                        q = list(p)
                        q[i] += d
                        e = silhouette_err(*project(sign, q))
                        if e < cur - 1e-4:
                            p, cur, improved = q, e, True
        return p, cur

    best = None
    for sign in (1, -1):
        if has_ai:
            px, py = project(sign)
        else:
            p, e0 = refine(sign)
            px, py = project(sign, p)
            print(f"  照片對位: {'鏡像 ' if sign < 0 else ''}縮放 {p[0]:.2f}/{p[1]:.2f} 位移 {p[2]:+.2f}/{p[3]:+.2f}"
                  f"  剪影吻合 {(1 - e0) * 100:.0f}%", flush=True)
        ok, xi, yi = visible(px, py)
        if ok.sum() < 100:
            continue
        err = np.abs(ai[ok] - rgb[yi[ok], xi[ok]]).mean() if has_ai else silhouette_err(px, py)
        if best is None or err < best[0]:
            best = (err, ok, xi, yi)
    if best is None:
        _, palette = segment_photo(rgb, fmask, max(1, k))
        mesh.visual.vertex_colors = np.column_stack([ai * 255, np.full(len(ai), 254)]).astype(np.uint8)
        return 0.0, palette
    _, ok, xi, yi = best

    # 光照圖: 正面頂點的光照量 (由法線估) 投影回照片, 模糊內插成每個像素的光照, 把照片的光影除掉,
    # 這樣陰影面不會在分色時被當成另一種顏色
    sh_v = shading_factors(rgb[yi[ok], xi[ok]], N[ok])
    acc = np.zeros((S, S))
    cnt = np.zeros((S, S))
    np.add.at(acc, (yi[ok], xi[ok]), sh_v)
    np.add.at(cnt, (yi[ok], xi[ok]), 1.0)
    sig = max(2.0, S / 80)
    acc, cnt = ndimage.gaussian_filter(acc, sig), ndimage.gaussian_filter(cnt, sig)
    eps = 1e-3 * cnt.max()
    shmap = (acc + eps) / (cnt + eps)  # 沒有資料的地方趨近 1 (不修正)
    rgb_c = np.clip(rgb / shmap[..., None], 0, 1)

    seg, palette = segment_photo(rgb_c, fmask, max(1, k))
    photo = rgb_c[yi[ok], xi[ok]]

    out = ai.copy()
    if has_ai and ok.sum() > 500:
        X = np.column_stack([ai[ok], np.ones(ok.sum())])
        M, *_ = np.linalg.lstsq(X, photo, rcond=None)
        out = np.clip(np.column_stack([ai, np.ones(len(ai))]) @ M, 0, 1)
    out[ok] = photo
    if not has_ai and ok.any():
        # 沒有 AI 顏色: 背面頂點沿模型表面取最近的正面頂點顏色 (多起點 Dijkstra)
        from scipy import sparse
        from scipy.sparse.csgraph import dijkstra
        e = mesh.edges_unique
        w = np.linalg.norm(V[e[:, 0]] - V[e[:, 1]], axis=1) + 1e-9
        G = sparse.csr_matrix((w, (e[:, 0], e[:, 1])), shape=(len(V), len(V)))
        _, _, src = dijkstra(G, directed=False, indices=np.where(ok)[0], min_only=True,
                             return_predecessors=True)
        hid = ~ok & (src >= 0)
        out[hid] = out[src[hid]]
    # alpha 當標記: 100+色號 = 正面 (照片分色圖的色號, 可信), 254 = 背面 (推測)
    alpha = np.full(len(out), 254)
    lab_at = seg[yi[ok], xi[ok]]
    alpha[np.where(ok)[0]] = np.where(lab_at >= 0, 100 + lab_at, 254)
    mesh.visual.vertex_colors = np.column_stack([out * 255, alpha]).astype(np.uint8)
    return float(ok.mean()), palette


def remove_shading(rgb, normals):
    """去掉照片裡的光影: 用面積最大的那種顏色 (假設同一種漆) 的頂點, 擬合「亮度 = a + b·法線」
    (一階球諧光照), 估出光從哪來, 再把每個頂點除以它的光照量。
    陰影處還原成原本的顏色; 真正的深色 (胸甲、護目鏡) 是顏色本身, 和法線無關, 不會被拉亮。"""
    return np.clip(rgb / shading_factors(rgb, normals)[:, None], 0, 1)


def shading_factors(rgb, normals):
    """每個頂點的光照量 (1 = 平均亮度; <1 = 陰影, >1 = 亮面), 見 remove_shading"""
    from skimage.color import rgb2lab
    if len(rgb) < 300:
        return np.ones(len(rgb))
    lum = rgb @ np.array([0.299, 0.587, 0.114])
    rng = np.random.default_rng(0)
    lab = rgb2lab(rgb[None])[0] * np.array([0.5, 1.0, 1.0])  # 找主色時不太看亮度 (陰影也算同色)
    cents = _kmeans(lab, 4, rng)
    lbl = np.argmin(((lab[:, None] - cents[None]) ** 2).sum(-1), axis=1)
    sel = lbl == np.bincount(lbl).argmax()
    if sel.sum() < 200:
        return np.ones(len(rgb))
    X = np.column_stack([np.ones(len(rgb)), normals])
    coef, *_ = np.linalg.lstsq(X[sel], lum[sel], rcond=None)
    sh = X @ coef
    ref = np.median(sh[sel])
    if ref <= 1e-3:
        return np.ones(len(rgb))
    return np.clip(sh / ref, 0.6, 1.4)


# ------------------------------------------------------------------ 匯入模式 (線上服務產生的 3D 模型)
MODEL_EXTS = (".glb", ".gltf", ".obj", ".ply", ".stl", ".off", ".3mf")


def _sample_colored_surface(geoms, n_total=1_500_000, seed=0):
    """在原始模型表面密集取樣「位置 + 顏色」(有貼圖就讀貼圖, 否則用頂點色 / 材質色)"""
    import trimesh
    rng = np.random.default_rng(seed)
    areas = np.array([g.area for g in geoms])
    pts_all, col_all = [], []
    for g, ar in zip(geoms, areas):
        n = max(2000, int(n_total * ar / max(areas.sum(), 1e-9)))
        pts, fi = trimesh.sample.sample_surface(g, n, seed=int(rng.integers(1 << 30)))
        vis = g.visual
        col = None
        if getattr(vis, "kind", None) == "texture" and getattr(vis, "uv", None) is not None:
            mat = vis.material
            img = getattr(mat, "baseColorTexture", None) or getattr(mat, "image", None)
            if img is not None:
                tri = g.vertices[g.faces[fi]]
                bary = trimesh.triangles.points_to_barycentric(tri, pts)
                uv = (vis.uv[g.faces[fi]] * bary[:, :, None]).sum(1)
                tex = np.asarray(img.convert("RGB")).astype(np.float32) / 255.0
                H, W = tex.shape[:2]
                u = np.clip(np.mod(uv[:, 0], 1.0) * (W - 1), 0.0, W - 1.0)
                v = np.clip((1.0 - np.mod(uv[:, 1], 1.0)) * (H - 1), 0.0, H - 1.0)
                # 雙線性浮點內插 (Bilinear UV Interpolation): 消除眼眶、條紋邊界的像素鋸齒
                u0 = np.floor(u).astype(int)
                v0 = np.floor(v).astype(int)
                u1 = np.minimum(u0 + 1, W - 1)
                v1 = np.minimum(v0 + 1, H - 1)
                fu = (u - u0)[:, None]
                fv = (v - v0)[:, None]
                col = ((1.0 - fu) * (1.0 - fv) * tex[v0, u0]
                       + fu * (1.0 - fv) * tex[v0, u1]
                       + (1.0 - fu) * fv * tex[v1, u0]
                       + fu * fv * tex[v1, u1])
                factor = getattr(mat, "baseColorFactor", None)
                if factor is not None:
                    col = col * (np.asarray(factor[:3], np.float32) / (255.0 if np.max(factor) > 1 else 1.0))
            if col is None:
                try:
                    vis = vis.to_color()
                except Exception:
                    vis = None
        if col is None and vis is not None and getattr(vis, "kind", None) in ("vertex", "face"):
            if vis.kind == "vertex":
                vc = np.asarray(vis.vertex_colors)[:, :3].astype(np.float32) / 255.0
                tri = g.vertices[g.faces[fi]]
                bary = trimesh.triangles.points_to_barycentric(tri, pts)
                col = (vc[g.faces[fi]] * bary[:, :, None]).sum(1)
            else:
                col = np.asarray(vis.face_colors)[fi, :3].astype(np.float32) / 255.0
        if col is None:
            col = np.full((len(pts), 3), 0.8, np.float32)
        pts_all.append(pts)
        col_all.append(np.clip(col, 0, 1))
    return np.concatenate(pts_all), np.concatenate(col_all)


def voxel_solid(pts, bounds, res):
    """表面取樣點 -> 體素化 -> 填滿內部 -> 重建表面。
    不管原網格有破洞、多層殼、重疊零件, 都得到可列印的水密實體。"""
    import trimesh
    from scipy import ndimage
    from skimage import measure
    bounds = np.asarray(bounds, float)
    extents = bounds[1] - bounds[0]
    pitch = extents.max() / res
    pad = 12
    origin = bounds[0] - pad * pitch
    shape = np.ceil(extents / pitch).astype(int) + 2 * pad + 1
    shell = np.zeros(shape, bool)
    ijk = np.clip(np.floor((pts - origin) / pitch).astype(int), 0, shape - 1)  # 比逐面體素化快很多
    shell[ijk[:, 0], ijk[:, 1], ijk[:, 2]] = True
    # 先把殼膨脹 r 格 (蓋住破洞) -> 填滿內部 -> 再收縮 r 格回原大小。
    # 每個 r 都試, 取「實心體積已達最大值 90%」的最小 r: 夠封住破洞, 又不會把凹處過度填平
    cands = []
    for r in (1, 2, 4, 7, 11):
        dil = ndimage.binary_dilation(shell, iterations=r)
        filled = ndimage.binary_fill_holes(dil)
        solid_r = ndimage.binary_erosion(filled, iterations=r) | shell
        cands.append((r, solid_r, int(solid_r.sum())))
    vmax = max(c[2] for c in cands)
    r, solid, _ = next(c for c in cands if c[2] >= 0.9 * vmax)
    del cands
    if vmax < shell.sum() * 1.5:  # 怎麼補都沒有內部: 薄片之類的模型, 用加厚外殼
        print("  ⚠ 模型沒有封閉的內部 (可能是薄片)，以加厚外殼處理", flush=True)
        solid = ndimage.binary_dilation(shell, iterations=1)
    elif r > 2:
        print(f"  模型有破洞，以 {r} 格體素 (約 {r * pitch:.3g} 單位) 封口", flush=True)
    # 解析度越高 (>= 448)，體素越小，高斯平滑半徑降到 0.58 與較少 Taubin 迭代，最大化保留尖耳、髮絲、皇冠等細小銳利特徵
    hi_res = res >= 448
    field = ndimage.gaussian_filter(solid.astype(np.float32), 0.58 if hi_res else 0.78)
    verts, faces, _, _ = measure.marching_cubes(field, 0.5)
    mesh = trimesh.Trimesh(verts * pitch + origin, faces, process=True)
    parts = mesh.split(only_watertight=False)
    if len(parts) > 1:  # 丟掉小碎片 (小於最大塊 2%)
        big = max(len(p.faces) for p in parts)
        mesh = trimesh.util.concatenate([p for p in parts if len(p.faces) > 0.02 * big])
    mesh.fix_normals()
    trimesh.smoothing.filter_taubin(mesh, lamb=0.5, nu=-0.53, iterations=12 if hi_res else 20)  # 去掉體素階梯紋且不融化尖角
    return mesh


# 混元 AI 貼圖的加速選項 (main() 依參數設定):
#   PAINT_STEPS  多視角繪圖的步數 (原版 30; 最久的一步, 步數減半約省一半時間)
#   NO_DELIGHT   不做「去光影」(原版 50 步, 4 GB 顯卡約 3 分鐘): AI 生成的概念圖本來就是均勻柔光, 不需要;
#                真實照片 (有陰影、反光) 才需要。不做的話連那個模型都不載入, 也省載入時間
PAINT_STEPS = 30
NO_DELIGHT = False
FUSE_FRONT = False
PAINT_MAX_FACES = 40000


class _NoDelight:
    """代替去光影模型: 圖片原樣交回 (介面和 Light_Shadow_Remover 一樣)"""

    class _P:
        def enable_model_cpu_offload(self, *a, **kw):
            pass

    def __init__(self, *a, **kw):
        self.pipeline = self._P()

    def __call__(self, image):
        return image


def hy_paint(raw, rgba, use_cuda, out_glb):
    """混元 3D 貼圖 (Hunyuan3D-Paint Turbo): AI 從照片畫出 360 度貼圖 (含背面、去掉照片光影)。
    官方建議 16GB 顯示卡; 這裡先把模型都載到 CPU, 再開 CPU 混用 (每個子模型要用時才搬上 GPU),
    4GB 顯示卡也跑得動。光柵化器用 custom_rasterizer_kernel.py (純 PyTorch 版, 不用編譯)。"""
    import torch
    sys.path.insert(0, HERE)
    from hy3dgen.texgen import pipelines as tp

    mesh = largest_part(raw)
    if len(mesh.faces) > PAINT_MAX_FACES:  # 官方流程也是先減面再貼圖 (旗艦檔位保留 80,000 面維持五官與衣褶UV精度)
        detail(f"貼圖前先減面 ({len(mesh.faces):,} → {PAINT_MAX_FACES:,} 面)…")
        mesh = mesh.simplify_quadric_decimation(face_count=PAINT_MAX_FACES)
    orig_init = tp.Hunyuan3DTexGenConfig.__init__

    def cfg_init(self, *a, **kw):
        orig_init(self, *a, **kw)
        self.device = "cpu"
        if PAINT_MAX_FACES > 40000:
            self.bake_exp = 6  # 拉高正面/正視角烘焙指數，減少斜視角投影鬼影與頭頂接縫黑線

    import models
    models.ensure(models.HY_PAINT, "混元貼圖模型", report=detail)
    detail("貼圖 1/6【載入】貼圖模型 (去光影 + 多視角繪圖，約 17 GB，要一點時間)…")
    tp.Hunyuan3DTexGenConfig.__init__ = cfg_init
    orig_remover = tp.Light_Shadow_Remover
    if NO_DELIGHT:
        tp.Light_Shadow_Remover = _NoDelight
    try:
        pipe = tp.Hunyuan3DPaintPipeline.from_pretrained("tencent/Hunyuan3D-2", subfolder="hunyuan3d-paint-v2-0-turbo")
    finally:
        tp.Hunyuan3DTexGenConfig.__init__ = orig_init
        tp.Light_Shadow_Remover = orig_remover
    pipe.models["multiview_model"].num_steps = PAINT_STEPS
    if use_cuda:
        pipe.enable_model_cpu_offload(device="cuda")

    # 在貼圖流程的各階段前回報目前在做什麼 (不改 hy3dgen 原始碼, 只包住它呼叫的函式)
    def announce(fn, msg):
        def wrapped(*a, **kw):
            detail(msg)
            return fn(*a, **kw)
        return wrapped

    pipe.models["delight_model"] = announce(pipe.models["delight_model"], "貼圖 2/6【AI 運算】去掉照片的光影和反光…"
                                            if not NO_DELIGHT else "貼圖 2/6 不用去光影（AI 生成的概念圖本來就是柔光）")
    pipe.render_normal_multiview = announce(pipe.render_normal_multiview, "貼圖 3/6【計算】從 6 個角度算出形狀的法線、位置圖…")
    pipe.models["multiview_model"] = announce(
        pipe.models["multiview_model"], "貼圖 4/6【AI 運算】畫出 6 個角度的外觀 (含背面，最久的一步)…")
    pipe.bake_from_multiview = announce(pipe.bake_from_multiview, "貼圖 5/6【計算】把 6 張圖烘焙到模型表面…")
    pipe.texture_inpaint = announce(pipe.texture_inpaint, "貼圖 6/6【計算】補齊沒拍到的縫隙…")
    # 多視角繪圖每跑完一步回報一次 (包住它的 scheduler.step, 每個去噪步驟呼叫一次)
    mv_sched = pipe.models["multiview_model"].pipeline.scheduler if hasattr(pipe.models["multiview_model"], "pipeline") else None
    if mv_sched is not None:
        orig_sched_step = mv_sched.step
        cnt = {"n": 0}

        def sched_step(*a, **kw):
            cnt["n"] += 1
            tot = len(getattr(mv_sched, "timesteps", []) or []) or PAINT_STEPS
            detail(f"貼圖 4/6【AI 運算】畫出 6 個角度的外觀 (第 {min(cnt['n'], tot)}/{tot} 步，最久的一步)…")
            return orig_sched_step(*a, **kw)

        mv_sched.step = sched_step
    orig_uv = tp.mesh_uv_wrap
    tp.mesh_uv_wrap = announce(orig_uv, "貼圖 3/6【計算】展開模型表面 (UV)…")
    try:
        textured = pipe(mesh, image=rgba)
    finally:
        tp.mesh_uv_wrap = orig_uv
    del pipe
    if use_cuda:
        torch.cuda.empty_cache()
    detail("儲存貼圖模型…")
    textured.export(out_glb)
    return out_glb


# 混元形狀品質: (repo, 子模型, 推論步數, 網格解析度)。都用 FlashVDM (分塊) 加速最後的網格解碼。
HY_SHAPE = {
    "fast": ("tencent/Hunyuan3D-2mini", "hunyuan3d-dit-v2-mini-turbo", 5, 256),  # 步數蒸餾版, 約 30 秒
    "fine": ("tencent/Hunyuan3D-2mini", "hunyuan3d-dit-v2-mini", 30, 384),  # 細節較多 (嘴、扣環、腹部線條)
    # 完整版 Hunyuan3D-2 (1.1B, mini 的兩倍大): 雙馬尾、層層裙襬這類複雜角色明顯較好 (設計手冊 18 節)。
    # 4 GB 顯示卡放不下整組, 讀圖 / 推想形狀 / 轉網格三個元件輪流進顯示卡 (實測峰值約 3.1 GB)
    "ultra": ("tencent/Hunyuan3D-2", "hunyuan3d-dit-v2-0", 30, 512),
    # 最新一代旗艦 Hunyuan3D-2.1 (3.05B MoE 架構 + 專用高精 ShapeVAE): 幾何五官、手指與懸空細節最強 (首次下載約 7.4 GB)
    "v21": ("tencent/Hunyuan3D-2.1", "hunyuan3d-dit-v2-1", 40, 512),
}
HY_QUALITY_NAME = {"fast": "快速", "fine": "精細", "ultra": "超精細 2.0", "v21": "旗艦 2.1 MoE"}


def _hy_swap_components(pipe, t_report):
    """混元形狀管線三個元件 (conditioner 讀圖 / model 推想形狀 / vae 轉網格) 一次只放一個在顯示卡上。
    載入時整組留在 CPU, 用到誰才搬上去, 用完搬回來。"""
    import torch
    pipe.device = torch.device("cuda")
    orig_cond, orig_export = pipe.encode_cond, pipe._export

    def encode_cond(*a, **kw):
        pipe.conditioner.to("cuda")
        try:
            return orig_cond(*a, **kw)
        finally:
            pipe.conditioner.to("cpu")
            torch.cuda.empty_cache()
            t_report("形狀【搬移】讀圖完成，把形狀模型搬到顯示卡…")
            pipe.model.to("cuda")

    def export(*a, **kw):
        pipe.model.to("cpu")
        torch.cuda.empty_cache()
        pipe.vae.to("cuda")
        return orig_export(*a, **kw)

    pipe.encode_cond, pipe._export = encode_cond, export


def _hy_shape(rgba, use_cuda, quality):
    """跑混元形狀模型, 回傳原始網格 (glTF 座標: Y 朝上)"""
    import time
    import torch
    sys.path.insert(0, HERE)
    from hy3dgen.shapegen import Hunyuan3DDiTFlowMatchingPipeline
    import models
    repo, sub, steps, octree = HY_SHAPE[quality]
    qname = HY_QUALITY_NAME[quality]
    models.ensure(models.HY_SHAPE[quality] + models.hy_flashvdm(quality), "混元形狀模型", report=detail)
    swap = use_cuda and quality in ("ultra", "v21")
    is_v21 = quality == "v21"
    detail(f"形狀【載入】混元形狀模型 ({qname}版) 到{'記憶體 (再分批搬到顯示卡)' if swap else '顯示卡' if use_cuda else '記憶體'}…")
    pipe = Hunyuan3DDiTFlowMatchingPipeline.from_pretrained(
        repo, subfolder=sub, device="cuda" if use_cuda and not swap else "cpu",
        dtype=torch.float16 if use_cuda else torch.float32,
        use_safetensors=not is_v21)
    pipe.enable_flashvdm(mc_algo="mc", replace_vae=not is_v21)
    if swap:
        _hy_swap_components(pipe, detail)
    detail(f"形狀【AI 運算】從照片推想 3D 形狀 (共 {steps} 步)…")
    t0 = time.time()

    def on_step(i, t, outputs):
        if i + 1 < steps:
            left = (time.time() - t0) / (i + 1) * (steps - i - 1)
            detail(f"形狀【AI 運算】從照片推想 3D 形狀 (第 {i + 1}/{steps} 步完成，約剩 {left:.0f} 秒)…")

    orig_export = pipe._export

    def export(*a, **kw):
        detail(f"形狀【計算】把 AI 結果轉成網格 (解析度 {octree})…")
        return orig_export(*a, **kw)

    pipe._export = export
    try:
        return pipe(image=rgba, num_inference_steps=steps, octree_resolution=octree, num_chunks=8000,
                    generator=torch.manual_seed(0), output_type="trimesh",
                    callback=on_step, callback_steps=1)[0]
    finally:
        del pipe
        if use_cuda:
            torch.cuda.empty_cache()


def _d3d_shape(image, prog, tmp_dir):
    """Direct3D-V3 雲端形狀 -> (網格, 續跑用的 key); 雲端不能用時回傳 (None, None), 由呼叫端改用本機"""
    import trimesh
    import direct3d_cloud as d3d
    saved = prog.get("shape", d3d.KEY) if prog else None
    if saved:
        detail("形狀【重用】上次 Direct3D-V3 產生的形狀 (不用再上傳)…")
        return trimesh.load(saved, process=False, force="mesh"), d3d.KEY
    glb = os.path.join(tmp_dir or HERE, f"_d3d_{os.getpid()}.glb")
    try:
        d3d.generate_glb(image, glb, report=detail)
        raw = trimesh.load(glb, process=False, force="mesh")
        raw = trimesh.Trimesh(raw.vertices, raw.faces, process=False)
        raw.merge_vertices()
        raw = largest_part(raw)  # 旁邊會有幾十個小碎屑
    except d3d.Direct3DError as e:
        print(f"  ⚠ Direct3D-V3 雲端不能用（{e}）", flush=True)
        return None, None
    finally:
        if os.path.isfile(glb):
            os.remove(glb)
    if prog:
        raw.export(prog.file("shape", ".ply"))
        prog.put("shape", d3d.KEY, prog.file("shape", ".ply"))
    return raw, d3d.KEY


def build_hy(rgba, use_cuda, res, k, paint=True, tmp_dir=None, quality="fast", prog=None, image=None):
    """混元 3D 2mini 從照片產生形狀, 再用混元貼圖畫出 360 度貼圖 -> 走匯入流程 (封口、帶顏色)。
    貼圖失敗 (或 paint=False) 時退回照片投影上色。回傳 (mesh, 調色盤或 None)。"""
    import torch
    import trimesh
    sys.path.insert(0, HERE)
    from tsr.utils import resize_foreground

    dbg = os.environ.get("IMG2PRINT_HY_RAW")  # 開發測試用: 重用上次產生的形狀, 不重跑模型
    raw = None
    hi_shape = False  # True = 封口用原始形狀 (貼圖前會減面, 雲端做出來的細節不要跟著不見)
    if quality == "d3d":
        raw, shape_key = _d3d_shape(image, prog, tmp_dir)
        hi_shape = raw is not None
        if raw is None:  # 雲端不能用: 改用本機已經下載好、品質最好的形狀模型
            import models
            quality = next((q for q in ("v21", "ultra") if models.all_cached(models.hy_models(q, paint=False))), "fine")
            print(f"  → 改用本機的混元形狀模型：{HY_QUALITY_NAME[quality]}（比較久）", flush=True)
    if raw is None and quality not in HY_SHAPE:
        quality = "fast"
    if raw is None:
        shape_key = {"model": HY_SHAPE[quality][0].split("/")[-1], "quality": quality, "seed": 0}
    saved = prog.get("shape", shape_key) if prog and raw is None else None
    if raw is not None:
        pass
    elif dbg and os.path.isfile(dbg):
        raw = trimesh.load(dbg, process=False)
    elif saved:
        detail("形狀【重用】上次產生的形狀 (不用重跑 AI)…")
        raw = trimesh.load(saved, process=False, force="mesh")
    else:
        try:
            raw = _hy_shape(rgba, use_cuda, quality)
        except torch.cuda.OutOfMemoryError:
            if quality not in ("ultra", "v21"):
                raise
            # 大模型在極小顯存卡上若不足: v21 先降 ultra, ultra 再降 fine, 不要整個失敗
            torch.cuda.empty_cache()
            fallback_q = "ultra" if quality == "v21" else "fine"
            detail(f"⚠ 顯示卡記憶體不夠跑 {HY_QUALITY_NAME[quality]}，自動改用 {HY_QUALITY_NAME[fallback_q]}…")
            print(f"  ⚠ 顯示卡記憶體不夠跑 {HY_QUALITY_NAME[quality]}，自動改用 {HY_QUALITY_NAME[fallback_q]}", flush=True)
            quality = fallback_q
            shape_key = {"model": HY_SHAPE[quality][0].split("/")[-1], "quality": quality, "seed": 0}
            raw = _hy_shape(rgba, use_cuda, quality)
        if dbg:
            raw.export(dbg)
        if prog:  # 存起來, 中斷後下次可以直接重用
            raw.export(prog.file("shape", ".ply"))
            prog.put("shape", shape_key, prog.file("shape", ".ply"))
    print(f"  形狀完成 ({len(raw.faces):,} 面)", flush=True)

    if paint:
        try:
            paint_key = dict(shape_key, paint="hunyuan3d-paint-v2-0-turbo")
            if PAINT_STEPS != 30 or NO_DELIGHT or PAINT_MAX_FACES != 40000:
                paint_key.update(steps=PAINT_STEPS, delight=not NO_DELIGHT, max_faces=PAINT_MAX_FACES)
            glb = prog.get("paint", paint_key) if prog else None
            if glb:
                detail("貼圖【重用】上次畫好的貼圖 (不用重跑 AI)…")
            else:
                out = prog.file("paint", ".glb") if prog else os.path.join(tmp_dir or HERE, "_hy_textured.glb")
                glb = hy_paint(raw, rgba, use_cuda, out)
                if prog:
                    prog.put("paint", paint_key, glb)
            detail("貼圖完成，封口成實心、轉換貼圖顏色…")
            return build_import(glb, res, up="y", shape=raw if hi_shape else None), None  # 混元座標 = glTF 慣例 (Y 朝上、正面 +Z)
        except Exception as e:  # 貼圖失敗就退回照片投影, 不要整個轉換失敗
            import traceback
            traceback.print_exc()
            print(f"  ⚠ AI 貼圖失敗 ({e})，改用照片投影上色", flush=True)

    detail("封口成實心、照片投影上色…")
    pts, _ = trimesh.sample.sample_surface(raw, 1_500_000, seed=0)
    mesh = largest_part(voxel_solid(pts, raw.bounds, res))

    fg_rgba = np.array(resize_foreground(rgba, 0.85))
    vis_ratio, palette = photo_colors(mesh, fg_rgba, k, cam="ortho_z")
    print(f"  正面 {vis_ratio * 100:.0f}% 的頂點用照片顏色與分色，背面沿表面延伸正面的顏色", flush=True)
    # 混元座標: Y 朝上、正面朝 +Z -> 轉成 Z 朝上、正面朝 -Y
    mesh.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))
    return mesh, palette


def build_import(path, res, up="auto", shape=None):
    """shape: 另外給的高面數形狀 (同一個模型、同樣的座標軸): 封口用它, path 只拿來取顏色。
    讀入外部 3D 模型 (例如 Tripo / Meshy / 混元 3D 產生的 GLB), 轉正、封口成實心、帶上貼圖顏色。
    回傳 (mesh, 原始外觀的預覽用 mesh)。"""
    import trimesh
    from scipy import ndimage
    from scipy.spatial import cKDTree
    from skimage import measure

    scene = trimesh.load(path, force="scene")
    geoms = [g for g in scene.dump(concatenate=False) if isinstance(g, trimesh.Trimesh) and len(g.faces)]
    if not geoms:
        raise RuntimeError("模型檔裡沒有可用的網格")
    ext = os.path.splitext(path)[1].lower()
    if up == "auto":
        up = "y" if ext in (".glb", ".gltf", ".obj") else "z"
    if up == "y":  # glTF / OBJ 慣例 Y 朝上、正面朝 +Z -> 轉成 Z 朝上、正面朝 -Y
        R = trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0])
        for g in geoms:
            g.apply_transform(R)
    print(f"  讀入 {len(geoms)} 個網格，共 {sum(len(g.faces) for g in geoms):,} 面", flush=True)

    pts, cols = _sample_colored_surface(geoms, n_total=2_400_000 if res >= 448 else 1_500_000)
    whole = trimesh.util.concatenate([trimesh.Trimesh(g.vertices, g.faces, process=False) for g in geoms])
    whole.merge_vertices()

    if shape is not None:
        s = trimesh.Trimesh(shape.vertices, shape.faces, process=False)
        if up == "y":
            s.apply_transform(R)
        # 貼圖流程可能改過大小和位置: 用外框對齊
        s.apply_translation(-s.bounds.mean(axis=0))
        s.apply_scale(whole.extents.max() / s.extents.max())
        s.apply_translation(whole.bounds.mean(axis=0))
        print(f"  用原始形狀 ({len(s.faces):,} 面) 以 {res} 格體素重建成實心…", flush=True)
        mesh = voxel_solid(trimesh.sample.sample_surface(s, 3_000_000, seed=0)[0], s.bounds, res)
    elif whole.is_watertight and whole.is_volume and len(whole.split(only_watertight=False)) == 1:
        print("  模型本身已是封閉實體，直接使用", flush=True)
        mesh = whole
        subdivided = False
        while len(mesh.faces) < (420_000 if res >= 448 else 300_000):  # 面太少時以 Loop 曲面細分，讓表面真正圓滑且分色邊界銳利
            try:
                mesh = mesh.subdivide_loop(iterations=1)
            except Exception:
                mesh = mesh.subdivide()
            subdivided = True
        if subdivided:
            try:
                trimesh.smoothing.filter_taubin(mesh, lamb=0.35, nu=-0.37, iterations=3)
            except Exception:
                pass
    else:
        print(f"  模型不是封閉實體，以 {res} 格體素重建成實心…", flush=True)
        mesh = voxel_solid(pts, whole.bounds, res)

    # 新網格每個頂點取最近的表面取樣點的顏色
    _, idx = cKDTree(pts).query(mesh.vertices, workers=-1)
    vc = (cols[idx] * 255).astype(np.uint8)
    mesh.visual.vertex_colors = np.column_stack([vc, np.full(len(vc), 254, np.uint8)])
    return mesh


def model_thumb(path, dst, size=360, up="auto"):
    """模型檔的快速預覽圖 (GUI「原圖」那格用): 讀入、轉正, 以貼圖/頂點色畫正面"""
    import trimesh
    scene = trimesh.load(path, force="scene")
    geoms = [g for g in scene.dump(concatenate=False) if isinstance(g, trimesh.Trimesh) and len(g.faces)]
    ext = os.path.splitext(path)[1].lower()
    if (up == "auto" and ext in (".glb", ".gltf", ".obj")) or up == "y":
        R = trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0])
        for g in geoms:
            g.apply_transform(R)
    parts, cols = [], []
    for g in geoms:
        fc = None
        vis = g.visual
        try:
            if getattr(vis, "kind", None) == "texture" and getattr(vis, "uv", None) is not None:
                mat = vis.material
                img = getattr(mat, "baseColorTexture", None) or getattr(mat, "image", None)
                if img is not None:  # 每個面取貼圖座標中心點的顏色
                    tex = np.asarray(img.convert("RGB")).astype(float)
                    H, W = tex.shape[:2]
                    uv = vis.uv[g.faces].mean(axis=1)
                    u = (np.mod(uv[:, 0], 1.0) * (W - 1)).round().astype(int)
                    v = ((1 - np.mod(uv[:, 1], 1.0)) * (H - 1)).round().astype(int)
                    fc = tex[np.clip(v, 0, H - 1), np.clip(u, 0, W - 1)]
                if fc is None:
                    vis = vis.to_color()
            if fc is None:
                fc = np.asarray(vis.face_colors)[:, :3].astype(float)
        except Exception:
            fc = np.full((len(g.faces), 3), 200.0)
        parts.append(trimesh.Trimesh(g.vertices, g.faces, process=False))
        cols.append(fc)
    mesh = trimesh.util.concatenate(parts)
    render_view(mesh, np.concatenate(cols), size, yaw=-25).save(dst)


def fuse_front_photo_colors(mesh, rgba):
    """正面原圖高清直投融合（Cosine-Feathered High-Res Front Fusion）：
    - 背面與側面完整保留混元 AI 360° 貼圖的豐富細節
    - 正面朝向鏡頭且無遮擋的表面（Z 朝上、正面朝 -Y），自動透過剪影 IoU 精準對位原 1024px 高清平面圖，
      依視角法線餘弦權重平滑融合原圖雙線性內插色彩 -> 讓正臉大眼睛、眼神高光、針織紋路達到原圖級銳利度，不會被 AI 重繪變糊!"""
    if rgba is None:
        return
    try:
        from scipy import ndimage
        arr = np.asarray(rgba)
        if arr.ndim != 3 or arr.shape[2] < 4:
            return
        H, W = arr.shape[:2]
        fmask = arr[:, :, 3] > 128
        if fmask.sum() < 800:
            return
        inside = ndimage.binary_erosion(arr[:, :, 3] > 215, iterations=max(2, min(H, W) // 180))
        dist_edge = ndimage.distance_transform_edt(inside)
        edge_feather = np.clip(dist_edge / max(3.0, min(H, W) / 90.0), 0.0, 1.0)
        rgb = arr[:, :, :3].astype(np.float32) / 255.0

        V = np.asarray(mesh.vertices, dtype=np.float64)
        N = np.asarray(mesh.vertex_normals, dtype=np.float64)
        if np.mean(np.einsum("ij,ij->i", N, V - V.mean(0))) < 0:
            N = -N

        # 列印座標: Z 朝上, 預設正面鏡頭從 -Y 看向 +Y; 自動搜尋原 2D 圖的水平偏轉角 yaw (因應 3/4 側臉姿勢!)
        vc_center = V.mean(0)
        tol = 0.014 * np.ptp(V, axis=0).max()
        ys_m, xs_m = np.where(fmask)
        bx0, bx1, by0, by1 = xs_m.min(), xs_m.max() + 1, ys_m.min(), ys_m.max() + 1
        cx, cy, bw, bh = (bx0 + bx1) / 2.0, (by0 + by1) / 2.0, bx1 - bx0, by1 - by0

        def project_view(sign, p=(1.0, 1.0, 0.0, 0.0, 0.0)):
            sx, sy, tx, ty, yaw = p
            c_y, s_y = np.cos(yaw), np.sin(yaw)
            vx = V[:, 0] - vc_center[0]
            vy = V[:, 1] - vc_center[1]
            rx = sign * (c_y * vx - s_y * vy)
            ry = s_y * vx + c_y * vy
            u = (rx - rx.min()) / max(np.ptp(rx), 1e-9) - 0.5
            v = 0.5 - (V[:, 2].max() - V[:, 2]) / max(np.ptp(V[:, 2]), 1e-9)
            cos_f = -(s_y * N[:, 0] + c_y * N[:, 1])
            dep = ry - ry.min()
            return cx + (u * sx + tx) * bw, cy - (v * sy + ty) * bh, cos_f, dep

        mm128 = np.asarray(Image.fromarray(fmask.astype(np.uint8) * 255).resize((128, 128))) > 127

        def sil_err(px, py):
            g = np.zeros((128, 128), bool)
            gx = np.clip((px / W * 128).astype(int), 0, 127)
            gy = np.clip((py / H * 128).astype(int), 0, 127)
            g[gy, gx] = True
            g = ndimage.binary_closing(g, iterations=2)
            return 1.0 - (g & mm128).sum() / max((g | mm128).sum(), 1)

        best = None
        # 先掃描初始 yaw (-24° ~ +24°) 找出原圖拍攝角度，再微調縮放/位移/角度
        for sign in (1,):
            init_best = None
            for deg in (-24, -18, -12, -6, 0, 6, 12, 18, 24):
                p0 = [1.0, 1.0, 0.0, 0.0, np.deg2rad(deg)]
                e0 = sil_err(*project_view(sign, p0)[:2])
                if init_best is None or e0 < init_best[0]:
                    init_best = (e0, p0)
            cur, p = init_best[0], list(init_best[1])
            for step_ in (0.04, 0.02, 0.008):
                improved = True
                while improved:
                    improved = False
                    for i in range(5):
                        st = step_ * (1.5 if i == 4 else 1.0)
                        for d in (st, -st):
                            q = list(p)
                            q[i] += d
                            if i == 4 and abs(q[4]) > np.deg2rad(35):
                                continue
                            e = sil_err(*project_view(sign, q)[:2])
                            if e < cur - 1e-4:
                                p, cur, improved = q, e, True
            if best is None or cur < best[0]:
                best = (cur, sign, p)

        if best is None or (1.0 - best[0]) < 0.80:
            # 剪影吻合度不足 80% 時不強行融合，避免錯位
            return
        err0, sign, p = best
        px, py, cos_front, depth = project_view(sign, p)

        # 高解析 z-buffer 遮擋測試 (256x256): 被手或圍巾擋住的身體後面不會誤吃到手掌顏色
        grid = 256
        ix = np.clip((px / W * grid).astype(int), 0, grid - 1)
        iy = np.clip((py / H * grid).astype(int), 0, grid - 1)
        zb = np.full((grid, grid), np.inf)
        np.minimum.at(zb, (iy, ix), depth)
        zb = ndimage.minimum_filter(zb, size=3)

        xi = np.clip(px.astype(int), 0, W - 1)
        yi = np.clip(py.astype(int), 0, H - 1)
        vis = (cos_front > 0.30) & (depth <= zb[iy, ix] + tol) & inside[yi, xi]
        if vis.sum() < 300:
            return

        # 雙線性取樣原圖 RGB
        u = np.clip(px[vis], 0.0, W - 1.0)
        v = np.clip(py[vis], 0.0, H - 1.0)
        u0, v0 = np.floor(u).astype(int), np.floor(v).astype(int)
        u1, v1 = np.minimum(u0 + 1, W - 1), np.minimum(v0 + 1, H - 1)
        fu, fv = (u - u0)[:, None], (v - v0)[:, None]
        photo_col = ((1.0 - fu) * (1.0 - fv) * rgb[v0, u0]
                     + fu * (1.0 - fv) * rgb[v0, u1]
                     + (1.0 - fu) * fv * rgb[v1, u0]
                     + fu * fv * rgb[v1, u1])

        vc_full = np.asarray(mesh.visual.vertex_colors).copy()
        base_col = vc_full[vis, :3].astype(np.float32) / 255.0

        # 餘弦羽化權重: 正中央最高融合 85% 原圖高清細節，往側面彎曲處平滑過渡回 0% 接軌 AI 貼圖
        ang_w = np.clip((cos_front[vis] - 0.30) / 0.52, 0.0, 1.0) ** 1.4
        # 嚴格跨色界保護: 若原圖與 3D 網格局部色差過大 (例如眼眶邊緣些微視差)，融合權重直接降到 0.0 絕不產生殘影!
        col_diff = np.linalg.norm(photo_col - base_col, axis=1)
        safe_w = np.clip(1.18 - col_diff * 2.9, 0.0, 1.0)
        w_blend = (0.85 * ang_w * edge_feather[yi[vis], xi[vis]] * safe_w)[:, None]

        blended = np.clip(base_col * (1.0 - w_blend) + photo_col * w_blend, 0.0, 1.0)
        vc_full[vis, :3] = np.round(blended * 255.0).astype(np.uint8)
        mesh.visual.vertex_colors = vc_full
        print(f"  正面原圖高清融合: 視角 {np.rad2deg(p[4]):+.1f}° · 剪影吻合 {(1.0 - err0) * 100:.0f}% · 強化 {(w_blend[:, 0] > 0.05).sum():,} 個正面紋理頂點", flush=True)
    except Exception as e:
        print(f"  (正面高清融合略過: {e})", flush=True)


def match_mesh_colors_to_photo(mesh, rgba):
    """將 AI 貼圖 (混元 Paint / TRELLIS) 產生的頂點顏色，在 CIE Lab 空間對齊回原平面圖主體的真實明度與彩度分佈：
    - 解決多視角貼圖烘焙後常見的「色調灰灰淡化、偏暗土色或彩度流失」問題
    - 只做溫和分位數/標準差對齊並夾限倍率，保留眼珠黑、白高光等極端對比，不會過曝"""
    if rgba is None:
        return
    try:
        from skimage.color import lab2rgb, rgb2lab
        arr = np.asarray(rgba)
        if arr.ndim != 3 or arr.shape[2] < 4:
            return
        fg_mask = arr[:, :, 3] > 200
        if fg_mask.sum() < 400:
            return
        ref_rgb = arr[fg_mask, :3].astype(np.float32) / 255.0

        vc_full = np.asarray(mesh.visual.vertex_colors).copy()
        vcol = vc_full[:, :3].astype(np.float32) / 255.0
        fcol = vcol[mesh.faces].mean(axis=1)

        # 用正面無陰影渲染畫面抽樣模型正面視覺像素，與原平面圖正面對位比較
        front_img = np.asarray(render_view(mesh, fcol * 255.0, 384, yaw=0, pitch=5, shaded=False)).reshape(-1, 3)
        fg_3d = np.abs(front_img.astype(int) - np.array([238, 240, 243])).sum(1) > 8
        if fg_3d.sum() < 400:
            return
        src_rgb = front_img[fg_3d].astype(np.float32) / 255.0

        rng = np.random.default_rng(0)
        if len(ref_rgb) > 50000:
            ref_rgb = ref_rgb[rng.choice(len(ref_rgb), 50000, replace=False)]
        if len(src_rgb) > 50000:
            src_rgb = src_rgb[rng.choice(len(src_rgb), 50000, replace=False)]

        ref_lab = rgb2lab(ref_rgb[None])[0]
        src_lab = rgb2lab(src_rgb[None])[0]
        v_lab = rgb2lab(vcol[None])[0]

        # 1. 明度 L: 對齊中位數與四分位距 + 消除 3D 側面/背面假環境光遮蔽 (AO 暗沉)，讓全身都是乾淨無陰影的本色 (Albedo)
        l_ref_med, l_src_med = np.median(ref_lab[:, 0]), np.median(src_lab[:, 0])
        iqr_ref = max(np.percentile(ref_lab[:, 0], 82) - np.percentile(ref_lab[:, 0], 18), 8.0)
        iqr_src = max(np.percentile(src_lab[:, 0], 82) - np.percentile(src_lab[:, 0], 18), 8.0)
        l_gain = float(np.clip(iqr_ref / iqr_src, 0.92, 1.28))
        l_shift = float(np.clip(l_ref_med - l_src_med, -10.0, 18.0))
        v_lab[:, 0] = np.clip((v_lab[:, 0] - l_src_med) * l_gain + l_src_med + 0.92 * l_shift, 0.0, 100.0)

        # 針對有明顯色度 (C > 10，非眼珠黑/灰白) 但被烘焙進陰影的中暗部頂點，柔和拉回明度 (防止粉紅毛衣背面變成暗紅褐土色)
        v_c = np.hypot(v_lab[:, 1], v_lab[:, 2])
        mid_shadow = (v_c > 10.0) & (v_lab[:, 0] > 28.0) & (v_lab[:, 0] < l_ref_med)
        if mid_shadow.any():
            lift = 0.28 * (l_ref_med - v_lab[mid_shadow, 0])
            v_lab[mid_shadow, 0] = np.clip(v_lab[mid_shadow, 0] + lift, 0.0, 96.0)

        # 2. 色相偏移 a, b + 彩度倍率 C: 讓整體色溫與鮮豔度貼齊原平面圖
        for ch in (1, 2):
            med_diff = float(np.clip(np.median(ref_lab[:, ch]) - np.median(src_lab[:, ch]), -12.0, 12.0))
            v_lab[:, ch] = v_lab[:, ch] + 0.78 * med_diff

        c_ref = np.hypot(ref_lab[:, 1], ref_lab[:, 2])
        c_src = np.hypot(src_lab[:, 1], src_lab[:, 2])
        c_ref_p75 = float(np.percentile(c_ref, 75))
        c_src_p75 = float(max(np.percentile(c_src, 75), 3.0))
        # 若原圖本身鮮豔而 3D 貼圖偏淡，自動拉回原圖彩度 (並微增 8% 抵消 3D 漫射光照造成的視覺變淡)
        chroma_boost = float(np.clip((c_ref_p75 / c_src_p75) * 1.08, 1.04, 1.48))
        v_lab[:, 1] *= chroma_boost
        v_lab[:, 2] *= chroma_boost

        out_rgb = np.clip(lab2rgb(v_lab[None])[0], 0.0, 1.0)
        vc_full[:, :3] = np.round(out_rgb * 255.0).astype(np.uint8)
        mesh.visual.vertex_colors = vc_full
        print(f"  色彩對齊原圖: 明度補償 {l_shift:+.1f} (對比 x{l_gain:.2f}) · 鮮豔度 x{chroma_boost:.2f}", flush=True)
    except Exception as e:
        print(f"  (色彩對齊略過: {e})", flush=True)


def mesh_palette(mesh, k, ref_rgba=None):
    """從模型顏色挑調色盤：
    - 若有原平面圖 ref_rgba，直接從『原平面圖主體平坦區像素』挑出 k 種印材代表色！
      因為使用者看到的就是原平面圖的真實色彩（亮粉紅毛衣、橘虎斑、深黑眼珠、奶油白臉頰、淡紫耳機），
      不會被 AI 3D 貼圖背面的假陰影拆成「亮粉紅 + 暗紅褐」兩種髒色！
    - 若沒有原平面圖（純匯入外部 GLB），則依模型正面×2 + 背面×1 畫面挑調色盤。"""
    from skimage.color import rgb2lab
    from scipy import ndimage
    rng = np.random.default_rng(0)
    vcol = np.asarray(mesh.visual.vertex_colors)[:, :3].astype(np.float32) / 255.0
    fcol = vcol[mesh.faces].mean(axis=1)
    if k <= 1:
        return np.average(fcol, 0, mesh.area_faces)[None]

    px = None
    if ref_rgba is not None:
        arr = np.asarray(ref_rgba)
        if arr.ndim == 3 and arr.shape[2] >= 4:
            m2d = ndimage.binary_erosion(arr[:, :, 3] > 200, iterations=2)
            if m2d.sum() > 1500:
                rgb2d = arr[:, :, :3].astype(np.float32) / 255.0
                lab2d = rgb2lab(rgb2d)
                # 排除邊緣反鋸齒過渡像素，只取原圖色塊內部乾淨像素
                g = sum(np.hypot(ndimage.sobel(lab2d[..., c], 0), ndimage.sobel(lab2d[..., c], 1)) for c in range(3))
                flat = m2d & (g <= max(np.percentile(g[m2d], 60), 2.5))
                px = rgb2d[flat] if flat.sum() > 1000 else rgb2d[m2d]

    if px is None:
        chunks = []
        for yaw, n in ((0, 2), (180, 1)):  # 正面算兩倍
            img = np.asarray(render_view(mesh, fcol * 255, 384, yaw=yaw, pitch=5, shaded=False)).reshape(-1, 3)
            fg = np.abs(img.astype(int) - np.array([238, 240, 243])).sum(1) > 6
            chunks += [img[fg]] * n
        px = np.concatenate(chunks).astype(np.float32) / 255.0

    if len(px) > 1000:
        lab = rgb2lab(px[None])[0]
        cents = palette_from_pixels(lab, k, rng)
        lbl = np.argmin((((lab * LAB_W)[:, None] - cents[None]) ** 2).sum(-1), axis=1)
        out_cols = []
        for j in range(len(cents)):
            m = lbl == j
            if not m.any():
                out_cols.append(np.full(3, 0.5, dtype=np.float32))
                continue
            sub_px = px[m]
            sub_lab = lab[m]
            if np.median(sub_lab[:, 0]) < 34:
                dark = sub_lab[:, 0] <= np.percentile(sub_lab[:, 0], 60)
                rep = sub_px[dark].mean(0) if dark.sum() >= 20 else sub_px.mean(0)
            else:
                # 取中亮段 (排除暗角 AO 陰影，也排除極端白反光點)，最貼近原圖肉眼看到的真實色彩
                lo, hi = np.percentile(sub_lab[:, 0], [32, 92])
                clean = (sub_lab[:, 0] >= lo) & (sub_lab[:, 0] <= max(hi, lo + 1.0))
                rep = sub_px[clean].mean(0) if clean.sum() >= 20 else sub_px.mean(0)
                if ref_rgba is None:
                    gray = float(rep.mean())
                    rep = np.clip(gray + (rep - gray) * 1.14, 0.0, 1.0)
            out_cols.append(rep)
        return np.array(out_cols)
    return _mesh_palette_by_area(mesh, k, fcol, rng)


def _mesh_palette_by_area(mesh, k, fcol, rng):
    """(備用) 依表面積從模型顏色挑調色盤 (只用顏色平坦區)"""
    from scipy import sparse
    from skimage.color import rgb2lab
    nf = len(mesh.faces)
    adj = mesh.face_adjacency
    a = np.concatenate([adj[:, 0], adj[:, 1]])
    b = np.concatenate([adj[:, 1], adj[:, 0]])
    A = sparse.csr_matrix((np.ones(len(a)), (a, b)), shape=(nf, nf))
    deg = np.asarray(A.sum(1)).ravel() + 1
    wide = fcol.copy()
    for _ in range(6):
        wide = (wide + A @ wide) / deg[:, None]
    lab = rgb2lab(fcol[None])[0]
    var = np.linalg.norm(lab - rgb2lab(wide[None])[0], axis=1)
    # 門檻至少 2 (Lab 色差): 純色貼圖時 var 幾乎全是 0, 只用百分位數會被浮點誤差切掉整塊顏色
    flat = var <= max(np.percentile(var, 45), 2.0)
    cents = palette_from_pixels(lab[flat] if flat.sum() > 1000 else lab, k, rng)
    lab_w = lab * LAB_W
    lbl = np.argmin(((lab_w[:, None] - cents[None]) ** 2).sum(-1), axis=1)
    return np.array([fcol[(lbl == j) & flat].mean(0) if ((lbl == j) & flat).any()
                     else fcol[lbl == j].mean(0) if (lbl == j).any() else np.full(3, 0.5)
                     for j in range(len(cents))])


# ------------------------------------------------------------------ 浮雕模式 (深度)
def estimate_depth(img, use_cuda):
    from transformers import pipeline
    sys.path.insert(0, HERE)
    import models
    models.ensure(models.DEPTH, "深度模型", report=detail)
    detail("【載入】深度模型…")
    pipe = pipeline("depth-estimation", model="depth-anything/Depth-Anything-V2-Small-hf",
                    device=0 if use_cuda else -1)
    detail("【AI 運算】估計每個點的遠近…")
    out = pipe(img)
    depth = out["predicted_depth"].squeeze().detach().cpu().numpy().astype(np.float32)
    return np.array(Image.fromarray(depth).resize(img.size, Image.BILINEAR))  # 數值越大 = 越近


def build_relief(img, mask, depth, res, relief, k):
    import trimesh
    from scipy import ndimage
    from skimage import measure

    ys, xs = np.where(mask)
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    mask, depth = mask[y0:y1, x0:x1], depth[y0:y1, x0:x1]
    rgb = np.array(img)[y0:y1, x0:x1]

    h, w = mask.shape
    s = res / max(h, w)
    nh, nw = max(2, int(h * s)), max(2, int(w * s))
    m = np.array(Image.fromarray(mask.astype(np.uint8) * 255).resize((nw, nh), Image.BILINEAR)) > 127
    d = ndimage.gaussian_filter(np.array(Image.fromarray(depth).resize((nw, nh), Image.BILINEAR)), 1.0)
    col_img = np.array(Image.fromarray(rgb).resize((nw, nh), Image.BILINEAR))
    seg, palette = segment_photo(rgb.astype(np.float32) / 255.0, mask, max(1, k))
    seg_s = np.array(Image.fromarray((seg + 1).astype(np.uint8)).resize((nw, nh), Image.NEAREST)).astype(int) - 1

    lo, hi = np.percentile(d[m], 2), np.percentile(d[m], 98)
    dn = np.clip((d - lo) / max(hi - lo, 1e-6), 0, 1)
    dist = ndimage.distance_transform_edt(m)
    falloff = np.sqrt(np.clip(dist / (0.08 * max(nh, nw)), 0, 1))
    half = (0.10 * max(nh, nw) + relief * max(nh, nw) * dn) * 0.5 * falloff
    half[~m] = 0

    zmax = int(np.ceil(half.max())) + 2
    zs = np.arange(-zmax, zmax + 1, dtype=np.float32)
    vol = np.pad(half[:, :, None] - np.abs(zs)[None, None, :], 1, constant_values=-1)
    verts, faces, _, _ = measure.marching_cubes(vol, level=0.0)
    verts -= 1
    row, col, z = verts[:, 0], verts[:, 1], verts[:, 2] - zmax
    ri = np.clip(np.round(row).astype(int), 0, nh - 1)
    ci = np.clip(np.round(col).astype(int), 0, nw - 1)
    sl = seg_s[ri, ci]
    alpha = np.where(sl >= 0, 100 + sl, 254)  # 浮雕前後都對應照片, 全部都有照片分色的色號
    colors = np.column_stack([col_img[ri, ci], alpha]).astype(np.uint8)
    v = np.column_stack([col, z, (nh - 1) - row])
    mesh = trimesh.Trimesh(v, faces[:, ::-1], vertex_colors=colors, process=True)
    mesh = largest_part(mesh)
    trimesh.smoothing.filter_taubin(mesh, lamb=0.5, nu=-0.53, iterations=15)
    return mesh, palette


# ------------------------------------------------------------------ 共同後處理
def finalize(mesh, height_mm):
    mesh.apply_scale(height_mm / mesh.extents[2])
    # 平底: 最底下 1.2mm 壓平, 方便直接放在列印平台
    v = mesh.vertices.copy()
    v[:, 2] = np.maximum(v[:, 2], v[:, 2].min() + 1.2)
    mesh.vertices = v
    mesh.merge_vertices()
    mesh.update_faces(mesh.nondegenerate_faces())
    mesh.remove_unreferenced_vertices()
    # 壓平底部時可能擠出背對背、零體積的小殘片 (跟主體共用一條邊, 會讓模型被判定不水密): 丟掉
    parts = mesh.split(only_watertight=False)
    if len(parts) > 1:
        keep = [p for p in parts if len(p.faces) > 0.005 * len(mesh.faces) and abs(p.volume) > 1e-6]
        if keep:
            import trimesh
            mesh =trimesh.util.concatenate(keep) if len(keep) > 1 else keep[0]
    mesh.fix_normals()
    b = mesh.bounds
    mesh.apply_translation([-(b[0][0] + b[1][0]) / 2, -(b[0][1] + b[1][1]) / 2, -b[0][2]])
    return mesh


# Lab 色彩空間的分群權重。亮度不能壓太低: 白皙膚色和黑色護目鏡色相接近, 主要差在亮度。
LAB_W = np.array([1.0, 1.2, 1.2])


def _is_skin(lab):
    """Lab 顏色是不是膚色系 (明亮、偏暖的黃紅色調; 涵蓋白皙到小麥膚色)"""
    L, a, b = lab
    return L > 55 and 2 < a < 32 and 6 < b < 38 and b > 0.4 * a


def palette_from_pixels(lab, k, rng):
    """先分成很多小色群, 再用 Ward 準則 (面積 x 色差²) 逐步合併最「便宜」的兩群, 直到剩 k 群。
    面積小但顏色很不一樣的區塊 (例如臉) 合併成本高, 會被保留下來, 不會被平均掉。
    回傳 k 個中心 (加權 Lab 空間)。"""
    x = lab * LAB_W
    if len(x) > 80000:
        x = x[rng.choice(len(x), 80000, replace=False)]
    k0 = min(len(x), max(16, 3 * k))
    cents = _kmeans(x, k0, rng)
    lbl = np.argmin(((x[:, None] - cents[None]) ** 2).sum(-1), axis=1)
    groups = [[cents[j], float((lbl == j).sum())] for j in range(k0) if (lbl == j).any()]
    # 合併時: 亮度差權重壓低 (0.42)、色相/彩度差拉高 (1.45) -> 同一件毛衣或帽子的「亮部 vs 陰影暗部」會優先合併成單一印材槽位,
    # 不會浪費兩個槽位在同一個部位的明暗上, 把寶貴槽位留給耳機、眼睛、衣服、膚色等真正不同色相的部位!
    mw = np.array([0.42, 1.45, 1.45]) / LAB_W
    while len(groups) > k:
        best = None
        for i in range(len(groups)):
            for j in range(i + 1, len(groups)):
                (ci, ni), (cj, nj) = groups[i], groups[j]
                skin_i, skin_j = _is_skin(ci / LAB_W), _is_skin(cj / LAB_W)
                ci, cj = ci * mw, cj * mw
                # 面積只取平方根: 兩種相近的大面積綠色會先合併, 臉、髮飾這種面積小但顏色獨特的會被保留
                # (試過 0.25 次方: 小色塊太優先, 4 色時藍和綠被併在一起, 反而更糟)
                cost = np.sqrt(ni * nj / (ni + nj)) * ((ci - cj) ** 2).sum()
                if skin_i != skin_j:  # 公仔的臉最重要: 膚色不輕易併進別的顏色
                    cost *= 4.0
                if best is None or cost < best[0]:
                    best = (cost, i, j)
        _, i, j = best
        (ci, ni), (cj, nj) = groups[i], groups[j]
        groups[i] = [(ci * ni + cj * nj) / (ni + nj), ni + nj]
        del groups[j]
    return np.array([g[0] for g in groups])


def _kmeans(x, k, rng, iters=30):
    """k-means++ 初始化 + Lloyd"""
    if len(x) > 60000:
        x = x[rng.choice(len(x), 60000, replace=False)]
    cents = [x[rng.integers(len(x))]]
    for _ in range(1, k):
        d2 = np.min(((x[:, None] - np.array(cents)[None]) ** 2).sum(-1), axis=1)
        cents.append(x[rng.choice(len(x), p=d2 / d2.sum())] if d2.sum() > 0 else x[rng.integers(len(x))])
    cents = np.array(cents)
    for _ in range(iters):
        lbl = np.argmin(((x[:, None] - cents[None]) ** 2).sum(-1), axis=1)
        new = np.array([x[lbl == j].mean(0) if np.any(lbl == j) else cents[j] for j in range(k)])
        if np.allclose(new, cents, atol=1e-3):
            break
        cents = new
    return cents


def quantize_colors(mesh, seg_palette, min_island_mm2=3.0):
    """依照片分色的結果, 決定每個三角形用哪種印材, 回傳 (色號, 調色盤 RGB, 各色面積比例)。
    頂點色的 alpha 記著照片分色圖的色號 (100+色號; 254 = 背面看不到)。
    - 正面: 直接用照片分色圖的色號 (可信度高, 只讓 MRF 清掉零星雜點)
    - 背面: 先取「最近的正面面」的色號 (色塊從正面延伸過去), 再參考 AI 推測的顏色
    - MRF (Potts 模型) 讓相鄰三角形傾向同色 -> 色塊邊界平順; 最後清掉零星小色塊"""
    from scipy import sparse
    from scipy.sparse.csgraph import connected_components
    from skimage.color import rgb2lab

    nf = len(mesh.faces)
    vcol = np.asarray(mesh.visual.vertex_colors)
    fcol = (vcol[:, :3].astype(np.float32) / 255.0)[mesh.faces].mean(axis=1)
    area = mesh.area_faces
    pal = np.asarray(seg_palette, dtype=np.float32).reshape(-1, 3)
    k = len(pal)
    if k <= 1:
        c = pal[0] if k else np.average(fcol, 0, area)
        return np.zeros(nf, int), [tuple(int(round(v * 255)) for v in c)], [1.0]

    # 每個面的照片色號: 三個頂點的多數決 (-1 = 背面)
    vl = vcol[:, 3].astype(int) - 100
    vl[(vl < 0) | (vl >= k)] = -1
    fl = vl[mesh.faces]
    face_lbl = np.full(nf, -1)
    for j in range(k):
        face_lbl[(fl == j).sum(1) >= 2] = j
    front = face_lbl >= 0

    adj = mesh.face_adjacency
    a = np.concatenate([adj[:, 0], adj[:, 1]])
    b = np.concatenate([adj[:, 1], adj[:, 0]])

    # 資料成本: 在匯入/AI貼圖模式 (沒有正面投影 alpha) 時壓輕 L 明度權重、加重 a/b 色相權重，
    # 避免貼圖側面/背面的陰影讓粉紅毛衣跳到棕色印材
    assign_w = LAB_W if front.any() else np.array([0.55, 1.35, 1.35])
    lab_f = rgb2lab(fcol[None])[0] * assign_w
    lab_p = rgb2lab(pal[None])[0] * assign_w
    cd = np.sqrt(((lab_f[:, None] - lab_p[None]) ** 2).sum(-1))
    srt = np.sort(cd, axis=1)
    cd = cd / max(np.median(srt[:, 1] - srt[:, 0]), 1e-3)  # 正規化: 最近 vs 次近 差 ~1
    data = np.zeros((nf, k), np.float32)
    data[front] = 2.5
    data[np.where(front)[0], face_lbl[front]] = 0.0
    if (~front).any():
        if front.sum() > 0:
            # 沿著模型表面 (不是穿過身體的直線距離) 找最近的正面面: 多起點 Dijkstra
            from scipy.sparse.csgraph import dijkstra
            ctr = mesh.triangles_center
            w = np.linalg.norm(ctr[a] - ctr[b], axis=1) + 1e-9
            G = sparse.csr_matrix((w, (a, b)), shape=(nf, nf))
            dist, _, src = dijkstra(G, directed=False, indices=np.where(front)[0], min_only=True,
                                    return_predecessors=True)
            src, dist = src[~front], dist[~front]
            near = np.where(src >= 0, face_lbl[np.maximum(src, 0)], cd[~front].argmin(1))
            # 延續正面色塊的力道隨表面距離衰減 (約 10mm): 靠近正面的延續正面的顏色,
            # 深入背面的以 AI 推測的顏色為主, 避免側面的一條陰影縫一路染黑整個背面
            pull = 1.2 * np.exp(-np.where(np.isfinite(dist), dist, 1e9) / 10.0)
        else:
            near = cd[~front].argmin(1)
            pull = np.zeros(len(near))
        hidden = 0.5 * np.minimum(cd[~front], 4.0)
        hidden[np.arange(len(near)), near] -= pull  # 傾向延續最近正面色塊的顏色
        data[~front] = hidden - hidden.min(1, keepdims=True)

    labels = data.argmin(1)
    for _ in range(25):
        votes = sparse.coo_matrix((np.ones(len(a)), (a, labels[b])), shape=(nf, k)).toarray()
        new = (data - votes).argmin(1)
        if (new == labels).mean() > 0.9998:
            labels = new
            break
        labels = new

    # 小色塊併入周圍最多的顏色
    for _ in range(3):
        same = labels[a] == labels[b]
        g = sparse.coo_matrix((np.ones(same.sum()), (a[same], b[same])), shape=(nf, nf))
        ncomp, comp = connected_components(g, directed=False)
        comp_area = np.bincount(comp, weights=area, minlength=ncomp)
        small = comp_area[comp] < min_island_mm2
        if not small.any():
            break
        border = small[a] & (comp[a] != comp[b])
        votes = sparse.coo_matrix((area[b][border], (comp[a][border], labels[b][border])),
                                  shape=(ncomp, k)).toarray()
        has = votes.sum(1) > 0
        target = votes.argmax(1)
        upd = small & has[comp]
        labels = np.where(upd, target[comp], labels)

    # 依面積由大到小重新編號 (色號 1 = 主色)
    used = np.bincount(labels, weights=area, minlength=k)
    order = [j for j in np.argsort(-used) if used[j] > 0]
    remap = np.zeros(k, int)
    remap[order] = np.arange(len(order))
    labels = remap[labels]
    palette, share = [], []
    for new_j, old_j in enumerate(order):
        sel = labels == new_j
        palette.append(tuple(int(round(v * 255)) for v in pal[old_j]))  # 照片平坦區的平均色
        share.append(float(area[sel].sum() / area.sum()))
    return labels, palette, share


def paint_code(extruder):
    """PrusaSlicer / Bambu Studio / OrcaSlicer 的三角形上色編碼 (TriangleSelector, 未細分的三角形)"""
    if extruder < 3:
        return format(extruder << 2, "X")
    return format(extruder - 3, "X") + "C"


def export_3mf(mesh, path, name="model", labels=None, palette=None, vertex_colors=False):
    """輸出 3MF (單位 mm), 不依賴 lxml。
    labels:        分色後 — 每個三角形寫上印材編號 (paint_color = Bambu/Orca,
                   slic3rpe:mmu_segmentation = Prusa) 以及標準 basematerials 顏色。
    vertex_colors: 分色前 — 全彩, 用標準 3MF colorgroup 記錄每個頂點的顏色 (三角形三個角各自指定)。"""
    import zipfile
    v, f = mesh.vertices, mesh.faces
    verts = "".join(f'<vertex x="{x:.4f}" y="{y:.4f}" z="{z:.4f}"/>' for x, y, z in v)
    if vertex_colors:
        rgb = np.asarray(mesh.visual.vertex_colors)[:, :3].astype(np.uint32)
        packed = (rgb[:, 0] << 16) | (rgb[:, 1] << 8) | rgb[:, 2]
        uniq, vidx = np.unique(packed, return_inverse=True)  # 相同顏色共用一筆
        cols = "".join(f'<m:color color="#{c:06X}FF"/>' for c in uniq)
        tris = "".join(f'<triangle v1="{a}" v2="{b}" v3="{c}" pid="1" p1="{vidx[a]}" p2="{vidx[b]}" p3="{vidx[c]}"/>'
                       for a, b, c in f)
        resources = (f'<m:colorgroup id="1">{cols}</m:colorgroup>'
                     f'<object id="2" type="model" pid="1" pindex="0"><mesh>'
                     f'<vertices>{verts}</vertices><triangles>{tris}</triangles></mesh></object>')
        obj_id = 2
    elif labels is not None and palette is not None and len(palette) > 1:
        codes = [paint_code(i + 1) for i in range(len(palette))]
        tris = "".join(
            f'<triangle v1="{t[0]}" v2="{t[1]}" v3="{t[2]}" p1="{l}" paint_color="{codes[l]}" '
            f'slic3rpe:mmu_segmentation="{codes[l]}"/>' for t, l in zip(f, labels))
        mats = "".join(f'<base name="印材 {i + 1}" displaycolor="#{r:02X}{g:02X}{b:02X}FF"/>'
                       for i, (r, g, b) in enumerate(palette))
        resources = (f'<basematerials id="1">{mats}</basematerials>'
                     f'<object id="2" type="model" pid="1" pindex="0"><mesh>'
                     f'<vertices>{verts}</vertices><triangles>{tris}</triangles></mesh></object>')
        obj_id = 2
    else:
        tris = "".join(f'<triangle v1="{a}" v2="{b}" v3="{c}"/>' for a, b, c in f)
        resources = (f'<object id="1" type="model"><mesh><vertices>{verts}</vertices>'
                     f'<triangles>{tris}</triangles></mesh></object>')
        obj_id = 1
    model = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<model unit="millimeter" xml:lang="en-US" '
        'xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" '
        'xmlns:m="http://schemas.microsoft.com/3dmanufacturing/material/2015/02" '
        'xmlns:slic3rpe="http://schemas.slic3r.org/3mf/2017/06">'
        f'<metadata name="Title">{name}</metadata>'
        f'<metadata name="Application">img2print</metadata>'
        f'<resources>{resources}</resources>'
        f'<build><item objectid="{obj_id}"/></build></model>'
    )
    ctypes = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>'
        '</Types>'
    )
    rels = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Target="/3D/3dmodel.model" Id="rel0" '
        'Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>'
        '</Relationships>'
    )
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", ctypes)
        z.writestr("_rels/.rels", rels)
        z.writestr("3D/3dmodel.model", model)


def render_view(mesh, face_rgb, size, yaw, pitch=12.0, shaded=True):
    """不靠 OpenGL 的簡易軟體渲染 (畫家演算法)。鏡頭在 -Y 看向 +Y, Z 朝上。"""
    from PIL import ImageDraw
    v = mesh.vertices - mesh.bounds.mean(axis=0)
    a, b = np.radians(yaw), np.radians(pitch)
    rz = np.array([[np.cos(a), -np.sin(a), 0], [np.sin(a), np.cos(a), 0], [0, 0, 1]])
    rx = np.array([[1, 0, 0], [0, np.cos(b), -np.sin(b)], [0, np.sin(b), np.cos(b)]])
    v = v @ rz.T @ rx.T
    tri = v[mesh.faces]
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
    vis = n[:, 1] < 0
    light = np.array([-0.32, -0.88, 0.36])
    light /= np.linalg.norm(light)
    shade = (np.clip(n @ light, 0, 1) * 0.24 + 0.80)[vis].clip(0, 1.04)
    if not shaded:  # 挑調色盤用: 不加光影, 畫出原本的顏色
        shade = np.ones_like(shade)
    cols = face_rgb[vis]
    tri = tri[vis]
    order = np.argsort(-tri[:, :, 1].mean(axis=1))
    span = max(np.ptp(v[:, 0]), np.ptp(v[:, 2]))
    sc = (size * 0.9) / span
    px = tri[:, :, 0] * sc + size / 2
    py = -tri[:, :, 2] * sc + size / 2
    img = Image.new("RGB", (size, size), (238, 240, 243))
    dr = ImageDraw.Draw(img)
    for i in order:
        c = tuple(min(255, int(round(x))) for x in cols[i] * shade[i])
        dr.polygon([(px[i, 0], py[i, 0]), (px[i, 1], py[i, 1]), (px[i, 2], py[i, 2])], fill=c, outline=c)
    return img


def render_preview(mesh, face_rgb, path, size=360):
    """正面 (大) + 背面 (右下小圖)"""
    img = render_view(mesh, face_rgb, size, yaw=-25)
    small = render_view(mesh, face_rgb, size // 3, yaw=180)
    img.paste(small, (size - small.width - 4, size - small.height - 4))
    img.save(path)


def thumb(src, path, size=360):
    im = src.copy()
    im.thumbnail((size, size))
    bg = Image.new("RGB", (size, size), (238, 240, 243))
    if im.mode == "RGBA":
        bg.paste(im, ((size - im.width) // 2, (size - im.height) // 2), im)
    else:
        bg.paste(im.convert("RGB"), ((size - im.width) // 2, (size - im.height) // 2))
    bg.save(path)


def export_preview_glbs(mesh, labels, palette, prev, name_key, target_faces=150_000, ams_only=False):
    """給介面 3D 檢視器用的預覽 GLB (減面到 15 萬面, 網頁才順):
      {name_key}_full.glb: 全彩 (頂點顏色, 分色前)
      {name_key}_ams.glb : 分色後 (每個三角形塗上印材顏色)
    回傳 (full 路徑或 None, ams 路徑)。"""
    import trimesh
    from scipy.spatial import cKDTree
    V, F = np.asarray(mesh.vertices), np.asarray(mesh.faces)
    if len(F) > target_faces:
        import fast_simplification
        v2, f2 = fast_simplification.simplify(V.astype(np.float32), F.astype(np.int32),
                                             target_reduction=1 - target_faces / len(F))
        v2, f2 = np.asarray(v2, np.float64), np.asarray(f2, np.int64)
    else:
        v2, f2 = V, F
    small = trimesh.Trimesh(v2, f2, process=False)
    p_full = None
    if not ams_only:
        vc = np.asarray(mesh.visual.vertex_colors)[:, :3]
        _, idx = cKDTree(V).query(v2, workers=-1)
        p_full = os.path.join(prev, f"{name_key}_full.glb")
        trimesh.Trimesh(v2, f2, vertex_colors=np.column_stack([vc[idx], np.full(len(idx), 255)]).astype(np.uint8),
                        process=False).export(p_full)
    # 分色: 每個預覽三角形取最近的原始三角形的印材, 頂點不共用 (色塊邊界才會是硬邊)
    _, fi = cKDTree(mesh.triangles_center).query(small.triangles_center, workers=-1)
    pal = np.asarray(palette, np.uint8).reshape(-1, 3)
    fc = pal[np.asarray(labels)[fi]]
    v3 = v2[f2].reshape(-1, 3)
    f3 = np.arange(len(v3)).reshape(-1, 3)
    c3 = np.repeat(fc, 3, axis=0)
    p_ams = os.path.join(prev, f"{name_key}_ams.glb")
    trimesh.Trimesh(v3, f3, vertex_colors=np.column_stack([c3, np.full(len(c3), 255)]).astype(np.uint8),
                    process=False).export(p_ams)
    return p_full, p_ams


def _hex_rgb(s):
    s = s.strip().lstrip("#")
    return tuple(int(s[i:i + 2], 16) for i in (0, 2, 4))


def apply_paint_edits(mesh, labels, palette, edits):
    """介面的手動塗色 / 取代顏色 (依序套用到完整網格; 座標是模型座標 mm, 和預覽 GLB 相同):
      {"add": ["#RRGGBB", ...]}                        新增印材顏色 (編號接在現有的後面)
      {"type": "replace", "from": A, "to": B}          印材 A 的所有區塊改成 B
      {"type": "brush", "label": L, "r": mm, "pts": [[x,y,z], ...]}  筆刷: 中心在半徑內的三角形塗成 L
      {"type": "fill", "label": L, "pt": [x,y,z]}      油漆桶: 點到的那塊相連同色區域塗成 L
    預覽是減面過的, 所以送的是座標不是三角形編號。回傳 (labels, palette)。"""
    from scipy import sparse
    from scipy.sparse.csgraph import connected_components
    from scipy.spatial import cKDTree
    labels = np.asarray(labels).astype(np.int64).copy()
    palette = list(palette) + [_hex_rgb(c) for c in edits.get("add", [])]
    nlab = len(palette)
    tree = cKDTree(mesh.triangles_center)
    adj = None
    for op in edits.get("ops", []):
        kind = op.get("type")
        if kind == "replace":
            a, b = int(op["from"]), int(op["to"])
            if 0 <= a < nlab and 0 <= b < nlab:
                labels[labels == a] = b
        elif kind == "brush":
            lab = int(op["label"])
            pts = np.asarray(op.get("pts") or [], float).reshape(-1, 3)
            if len(pts) and 0 <= lab < nlab:
                hit = tree.query_ball_point(pts, r=float(op["r"]))
                sel = np.unique(np.concatenate([np.asarray(h, np.int64) for h in hit] + [np.zeros(0, np.int64)]))
                if len(sel) == 0:  # 筆刷比三角形還小: 至少塗最近的那一個
                    sel = np.unique(tree.query(pts)[1])
                labels[sel] = lab
        elif kind == "fill":
            lab = int(op["label"])
            if not 0 <= lab < nlab:
                continue
            seed = int(tree.query(np.asarray(op["pt"], float))[1])
            if adj is None:  # 三角形的相鄰關係 (共用一條邊)
                fa = mesh.face_adjacency
                adj = (fa[:, 0], fa[:, 1])
            same = labels[adj[0]] == labels[adj[1]]
            same &= labels[adj[0]] == labels[seed]
            n = len(labels)
            g = sparse.coo_matrix((np.ones(same.sum()), (adj[0][same], adj[1][same])), shape=(n, n))
            _, comp = connected_components(g, directed=False)
            labels[comp == comp[seed]] = lab
    return labels, palette


def recolor(prev, name_key, palette_str, thumb_size, edits_path=None):
    """只換印材顏色 / 手動塗色: 讀上次轉換的快取, 套用塗色編輯與新顏色 (設成同一色的印材自動合併),
    重新輸出分色後 3MF 與預覽。不重跑 AI, 幾秒就好。"""
    import json
    import trimesh
    cache = os.path.join(prev, f"{name_key}_mesh.npz")
    side = os.path.join(prev, f"{name_key}_result.json")
    if not os.path.isfile(cache) or not os.path.isfile(side):
        sys.exit("找不到上次轉換的快取，請先轉換一次")
    step(1, "讀取上次的轉換結果")
    d = np.load(cache, allow_pickle=False)
    meta = json.loads(str(d["meta"]))
    labels = d["labels"]
    mesh = trimesh.Trimesh(d["vertices"], d["faces"], process=False)
    old = [tuple(int(x) for x in c) for c in d["palette"]]
    if edits_path:
        with open(edits_path, encoding="utf-8-sig") as f:  # 容許記事本等工具加上的 BOM
            edits = json.load(f)
        n_ops = len(edits.get("ops", []))
        detail(f"套用手動塗色 / 取代顏色（{n_ops} 個動作）…")
        labels, old = apply_paint_edits(mesh, labels, old, edits)
    new = [_hex_rgb(s) for s in palette_str.split(",")] if palette_str.strip() else list(old)
    if len(new) != len(old):
        sys.exit(f"顏色數量不符: 目前 {len(old)} 個印材, 收到 {len(new)} 個顏色")
    # 同色合併
    uniq = []
    remap = np.zeros(len(new), int)
    for i, c in enumerate(new):
        if c not in uniq:
            uniq.append(c)
        remap[i] = uniq.index(c)
    labels = remap[labels]
    area = mesh.area_faces
    used = np.bincount(labels, weights=area, minlength=len(uniq))
    order = [j for j in np.argsort(-used) if used[j] > 0]
    rm = np.zeros(len(uniq), int)
    rm[order] = np.arange(len(order))
    labels = rm[labels]
    palette = [uniq[j] for j in order]
    share = [float(used[j] / area.sum()) for j in order]
    if len(palette) < len(old):
        print(f"  {len(old)} 個印材合併成 {len(palette)} 個", flush=True)

    step(2, "重新輸出分色後 3MF 與預覽")
    export_3mf(mesh, meta["3mf"], meta["name"], labels, palette)
    p_3d_big = os.path.join(prev, f"{name_key}_3d_big.png")
    p_3d = os.path.join(prev, f"{name_key}_3d.png")
    render_preview(mesh, np.array(palette, float)[labels], p_3d_big, 1024)
    Image.open(p_3d_big).resize((thumb_size, thumb_size), Image.LANCZOS).save(p_3d)
    np.savez_compressed(cache, vertices=d["vertices"], faces=d["faces"], labels=labels,
                        palette=np.array(palette, np.uint8), meta=d["meta"])
    with open(side, encoding="utf-8") as f:
        result = json.load(f)
    _, p_ams = export_preview_glbs(mesh, labels, palette, prev, name_key, ams_only=True)
    result["glb_ams"] = p_ams
    result.update({"palette": ["#%02X%02X%02X" % c for c in palette], "share": [round(s, 3) for s in share],
                   "preview": p_3d, "preview_big": p_3d_big})
    with open(side, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False)
    for i, (c, s) in enumerate(zip(palette, share)):
        print(f"  印材 {i + 1}: #{c[0]:02X}{c[1]:02X}{c[2]:02X}  佔表面 {s * 100:.0f}%", flush=True)
    print("  " + meta["3mf"], flush=True)
    print("RESULT " + json.dumps(result, ensure_ascii=False), flush=True)


PROG = None  # progress_state.Progress: 圖片旁邊的進度狀態檔 (轉換時才有)


def step(i, msg):
    # GUI 會解析這一行來更新進度條
    print(f"PROGRESS {i} 6 {msg}", flush=True)
    if PROG:
        PROG.step(i, msg)


def main():
    try:
        return _main()
    except BaseException as e:
        if PROG:
            PROG.finish("failed", error=f"{type(e).__name__}: {e}")
        raise


def _main():
    global PROG
    import json
    import tempfile
    ap = argparse.ArgumentParser()
    ap.add_argument("image")
    ap.add_argument("--mode", choices=["hy", "ai", "relief", "trellis"], default="hy",
                    help="輸入是圖片時用哪種方式 (trellis = Hugging Face 雲端 TRELLIS, 要網路); "
                         "輸入是 3D 模型檔 (GLB/OBJ/PLY/STL) 時自動改用匯入")
    ap.add_argument("--up", choices=["auto", "y", "z"], default="auto", help="匯入模型的朝上軸 (auto: GLB/OBJ=Y, 其他=Z)")
    ap.add_argument("--hy-quality", choices=["fast", "fine", "ultra", "v21", "d3d"], default="fast",
                    help="混元形狀品質: fast = Turbo 5 步 (快), fine = 完整 30 步、解析度 384 (細節較多), "
                         "ultra = 完整版 Hunyuan3D-2 (1.1B)、解析度 512, "
                         "v21 = 最新旗艦版 Hunyuan3D-2.1 (3.05B MoE)、40 步、解析度 512, "
                         "d3d = 形狀用 Direct3D-V3 雲端 (圖片會上傳; 不能用時自動改本機), 貼圖在本機畫")
    ap.add_argument("--paint-steps", type=int, default=30, help="混元 AI 貼圖多視角繪圖步數 (原版 30; 15 約快一倍)")
    ap.add_argument("--paint-faces", type=int, default=40000, help="貼圖前保留的最大面數 (預設 40000; 旗艦可用 80000)")
    ap.add_argument("--fuse-front", action="store_true",
                    help="AI 貼圖完成後，將原 1024px 高清平面圖以餘弦羽化融合回正面五官與紋理")
    ap.add_argument("--no-delight", action="store_true",
                    help="混元 AI 貼圖不做去光影 (AI 生成的柔光概念圖不需要; 真實照片建議保留)")
    ap.add_argument("--no-paint", action="store_true", help="混元模式不用 AI 貼圖, 改用照片投影上色 (較快, 效果較差)")
    ap.add_argument("--recolor", action="store_true",
                    help="只重新指定印材顏色 (搭配 --palette), 用上次轉換的快取, 不重跑 AI")
    ap.add_argument("--palette", default="", help="--recolor 用: 每個印材的新顏色, 例如 #A7C9B1,#61B4C4,...")
    ap.add_argument("--edits", default=None,
                    help="--recolor 用: 手動塗色 / 取代顏色的編輯 JSON 檔 (格式見 apply_paint_edits)")
    ap.add_argument("--colors", type=int, default=4, help="印材顏色數 (1 = 單色)")
    ap.add_argument("--out", default=None, help="輸出資料夾 (預設: 圖片所在的資料夾)")
    ap.add_argument("--height", type=float, default=80.0, help="成品高度 mm")
    ap.add_argument("--relief", type=float, default=0.35, help="浮雕模式的厚度比例")
    ap.add_argument("--res", type=int, default=None,
                    help="細緻度 (預設: 混元快速 / ai 256、混元精細 / 超精細 / 匯入 / trellis 384、relief 220)")
    ap.add_argument("--cpu", action="store_true", help="強制用 CPU")
    ap.add_argument("--thumb", type=int, default=360, help="預覽圖邊長 (GUI 用)")
    ap.add_argument("--restart", action="store_true",
                    help="重新開始: 不用上次留下的去背 / 形狀 / 貼圖 (預設會從中斷處繼續)")
    a = ap.parse_args()
    global PAINT_STEPS, NO_DELIGHT, FUSE_FRONT, PAINT_MAX_FACES
    is_v21 = (a.mode == "hy" and a.hy_quality in ("v21", "d3d"))  # 旗艦等級的貼圖與封口設定
    PAINT_STEPS, NO_DELIGHT = max(30 if is_v21 else 4, min(50, a.paint_steps)), a.no_delight
    FUSE_FRONT = bool(a.fuse_front or is_v21)
    PAINT_MAX_FACES = max(20000, min(120000, max(80000 if is_v21 else 0, int(a.paint_faces))))
    is_model = os.path.splitext(a.image)[1].lower() in MODEL_EXTS
    if is_model:
        a.mode = "import"
    # 封口成實心時的體素解析度: v21 旗艦用 480 高密保特徵體素; 精細/超精細/TRELLIS 用 384; 快速版維持 256
    res = a.res or {"hy": (480 if a.hy_quality in ("v21", "d3d") else 384 if a.hy_quality in ("fine", "ultra") else 256),
                    "ai": 256, "relief": 220, "import": 384, "trellis": 384}[a.mode]
    k = max(1, min(16, a.colors))  # 8 色以上給有混色功能的印表機 (之後用「轉成混色」以少數線材混出)

    name = os.path.splitext(os.path.basename(a.image))[0]
    a.out = a.out or os.path.dirname(os.path.abspath(a.image))
    os.makedirs(a.out, exist_ok=True)
    # 預覽圖存在不會被系統清掉的地方, GUI 下次開同一張圖時直接顯示;
    # 檔名帶圖片完整路徑的雜湊, 不同資料夾的同名圖片不會互相覆蓋
    import hashlib
    from progress_state import preview_dir
    prev = preview_dir()
    os.makedirs(prev, exist_ok=True)
    name_key = f"{name}_{hashlib.md5(os.path.abspath(a.image).lower().encode()).hexdigest()[:8]}"

    if a.recolor:
        return recolor(prev, name_key, a.palette, a.thumb, a.edits)

    # 進度狀態檔 (圖片旁邊): 記錄做到哪, 下次可從中斷處繼續
    sys.path.insert(0, HERE)
    from progress_state import Progress, STAGE_NAMES
    PROG = Progress(a.image, restart=a.restart)
    if a.restart:
        print("  重新開始 (已清除上次的進度)", flush=True)
    else:
        reuse = [n for s, n in STAGE_NAMES.items() if s in PROG.st["stages"]]
        if reuse:
            print("  從上次的進度繼續 (參數相同的話重用：" + "、".join(reuse) + ")", flush=True)

    step(1, "環境偵測")
    env = detect_env()
    use_cuda = env["cuda"] and not a.cpu
    start_heartbeat(use_cuda)

    p_nobg = os.path.join(prev, f"{name_key}_nobg.png")
    p_nobg_big = os.path.join(prev, f"{name_key}_nobg_big.png")
    mask = rgba = img = None
    if is_model:
        step(2, "讀入 3D 模型")
    else:
        img = Image.open(a.image).convert("RGB")
        nobg_key = {"v": 1}
        saved = PROG.get("nobg", nobg_key)
        if saved:
            step(2, "去背 (重用上次的結果)")
            detail("讀取上次去背的結果…")
            rgba = Image.open(saved).convert("RGBA")
            mask = np.array(rgba)[:, :, 3] > 128
        else:
            step(2, "去背 (第一次會下載去背模型)")
            mask, rgba = remove_bg(img)
            rgba.save(PROG.file("nobg", ".png"))
            PROG.put("nobg", nobg_key, PROG.file("nobg", ".png"))
        thumb(rgba, p_nobg, a.thumb)
        ys, xs = np.where(mask)
        rgba.crop((xs.min(), ys.min(), xs.max() + 1, ys.max() + 1)).save(p_nobg_big)

    dev = "GPU" if use_cuda else "CPU"
    if a.mode == "import":
        step(3, f"封口成實心、轉換貼圖顏色")
        mesh = build_import(a.image, res, a.up)
        seg_palette = None
    elif a.mode == "hy":
        what = "混元 3D 產生形狀" + ("" if a.no_paint else " + AI 貼圖")
        sys.path.insert(0, HERE)
        import models
        need = models.hy_models(a.hy_quality, paint=not a.no_paint)
        step(3, f"{what} ({dev}，要幾分鐘)" if models.all_cached(need)
             else f"{what} ({dev}，第一次要下載模型，會比較久)")
        mesh, seg_palette = build_hy(rgba, use_cuda, res, k, paint=not a.no_paint, tmp_dir=prev,
                                     quality=a.hy_quality, prog=PROG, image=a.image)
    elif a.mode == "ai":
        sys.path.insert(0, HERE)
        import models
        step(3, f"AI 推測完整 3D 形狀 ({dev})" if models.all_cached(models.TRIPOSR)
             else f"AI 推測完整 3D 形狀 ({dev}，第一次會下載約 1.7 GB 模型)")
        mesh, seg_palette = build_ai(rgba, use_cuda, res, k)
    elif a.mode == "trellis":
        # Hugging Face 雲端 TRELLIS 產生帶貼圖的 GLB, 再當成匯入的模型處理 (封口、取貼圖顏色)
        sys.path.insert(0, HERE)
        import trellis_cloud
        tkey = {"v": 1, "space": trellis_cloud.SPACE}
        glb = PROG.get("trellis", tkey)
        if glb:
            step(3, "TRELLIS 雲端產生 3D (重用上次的結果)")
        else:
            step(3, "TRELLIS 雲端產生 3D (要網路，排隊加運算通常 1～3 分鐘)")
            glb = trellis_cloud.generate_glb(a.image, PROG.file("trellis", ".glb"), report=detail)
            PROG.put("trellis", tkey, glb)
        detail("封口成實心、轉換貼圖顏色…")
        mesh = build_import(glb, res, "y")
        seg_palette = None
    else:
        sys.path.insert(0, HERE)
        import models
        step(3, f"深度估計 + 浮雕 ({dev})" if models.all_cached(models.DEPTH)
             else f"深度估計 + 浮雕 ({dev}，第一次會下載深度模型)")
        depth = estimate_depth(img, use_cuda)
        mesh, seg_palette = build_relief(img, mask, depth, res, a.relief, k)

    step(4, f"整理網格、分成 {k} 種顏色")
    detail(f"縮放到高度 {a.height:g} mm、修補網格…")
    mesh = finalize(mesh, a.height)
    if seg_palette is None:  # AI 貼圖 / TRELLIS / 匯入模式: 若有原平面圖先將 3D 貼圖色域對齊回原圖，再挑調色盤
        if rgba is not None:
            detail("校正 3D 貼圖明度與鮮豔度以貼近原平面圖…")
            match_mesh_colors_to_photo(mesh, rgba)
            if FUSE_FRONT:
                detail("融合原圖 1024px 高清正面五官與服裝紋理…")
                fuse_front_photo_colors(mesh, rgba)
        seg_palette = mesh_palette(mesh, k, ref_rgba=rgba)
    detail(f"把顏色歸成 {k} 種印材…")
    labels, palette, share = quantize_colors(mesh, seg_palette)
    ext = mesh.extents
    print(f"  尺寸 (mm): 寬 {ext[0]:.1f} x 厚 {ext[1]:.1f} x 高 {ext[2]:.1f}", flush=True)
    print(f"  面數: {len(mesh.faces)}  水密(可列印): {mesh.is_watertight}  體積: {mesh.volume / 1000:.1f} cm3",
          flush=True)
    for i, (c, s) in enumerate(zip(palette, share)):
        print(f"  印材 {i + 1}: #{c[0]:02X}{c[1]:02X}{c[2]:02X}  佔表面 {s * 100:.0f}%", flush=True)

    step(5, "輸出 STL / 3MF")
    stl = os.path.join(a.out, f"{name}.stl")
    tmf = os.path.join(a.out, f"{name}_分色後.3mf")
    tmf_raw = os.path.join(a.out, f"{name}_分色前.3mf")
    detail("寫出 STL…")
    mesh.export(stl)
    detail("寫出分色後 3MF (多色印表機用)…")
    export_3mf(mesh, tmf, name, labels, palette)
    detail("寫出分色前 3MF (全彩)…")
    export_3mf(mesh, tmf_raw, name, vertex_colors=True)
    print("  " + stl, flush=True)
    print("  " + tmf + "  (分色後: 多色印表機, 每個三角形已指定印材)", flush=True)
    print("  " + tmf_raw + "  (分色前: 全彩, 每個頂點的原始顏色)", flush=True)

    step(6, "產生 3D 預覽")
    BIG = 1024  # 點預覽圖放大時用的高解析版本
    p_3d = os.path.join(prev, f"{name_key}_3d.png")
    p_3d_big = os.path.join(prev, f"{name_key}_3d_big.png")
    face_rgb = np.array(palette, dtype=float)[labels]
    # 只畫大圖 (逐個三角形畫很花時間), 小圖直接從大圖縮小
    detail("畫分色後的預覽圖…")
    render_preview(mesh, face_rgb, p_3d_big, BIG)
    Image.open(p_3d_big).resize((a.thumb, a.thumb), Image.LANCZOS).save(p_3d)
    # 第二張預覽: AI / 匯入模式顯示分色前的顏色, 浮雕模式維持深度圖
    p_mid = os.path.join(prev, f"{name_key}_mid.png")
    p_mid_big = os.path.join(prev, f"{name_key}_mid_big.png")
    if a.mode in ("hy", "ai", "import", "trellis"):
        vc = np.asarray(mesh.visual.vertex_colors)[:, :3].astype(float)
        fc = vc[mesh.faces].mean(axis=1)
        detail("畫分色前的預覽圖…")
        render_preview(mesh, fc, p_mid_big, BIG)
        Image.open(p_mid_big).resize((a.thumb, a.thumb), Image.LANCZOS).save(p_mid)
        if is_model:  # 匯入模式沒有「去背」, 那格改放模型正面的原始外觀
            render_view(mesh, fc, BIG, yaw=0, pitch=5).save(p_nobg_big)
            Image.open(p_nobg_big).resize((a.thumb, a.thumb), Image.LANCZOS).save(p_nobg)
    else:
        dv = (255 * (depth - depth.min()) / max(np.ptp(depth), 1e-6)).astype(np.uint8)
        dv[~mask] = 0
        thumb(Image.fromarray(dv), p_mid, a.thumb)
        Image.fromarray(dv).save(p_mid_big)

    # 介面 3D 檢視器用的預覽 GLB (全彩 / 分色後)
    detail("產生 3D 檢視用的模型…")
    p_glb_full, p_glb_ams = export_preview_glbs(mesh, labels, palette, prev, name_key)
    # 快取: GUI 改印材顏色時 (--recolor) 不用重跑 AI
    np.savez_compressed(os.path.join(prev, f"{name_key}_mesh.npz"), vertices=mesh.vertices, faces=mesh.faces,
                        labels=labels, palette=np.array(palette, np.uint8),
                        meta=json.dumps({"name": name, "3mf": tmf, "mode": a.mode}, ensure_ascii=False))

    result = {
        "name": name, "mode": a.mode, "stl": stl, "3mf": tmf, "3mf_raw": tmf_raw, "nobg": p_nobg, "mid": p_mid, "preview": p_3d,
        "nobg_big": p_nobg_big, "mid_big": p_mid_big, "preview_big": p_3d_big,
        "glb_full": p_glb_full, "glb_ams": p_glb_ams, "height_mm": a.height,
        "size_mm": [round(float(x), 1) for x in ext], "watertight": bool(mesh.is_watertight),
        "faces": int(len(mesh.faces)),
        "palette": ["#%02X%02X%02X" % c for c in palette], "share": [round(s, 3) for s in share],
    }
    # 結果也存一份在預覽圖旁邊: 不管是 GUI 還是指令列轉的, GUI 下次開這張圖都能顯示最新結果
    with open(os.path.join(prev, f"{name_key}_result.json"), "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False)
    PROG.finish("done", outputs={"stl": stl, "3mf": tmf, "3mf_raw": tmf_raw})
    print("RESULT " + json.dumps(result, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
