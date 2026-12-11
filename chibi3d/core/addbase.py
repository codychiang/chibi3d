"""
3D 後處理: 幫轉好的模型加底座和 / 或鑰匙圈掛環 (在 venv 裡執行)。
Q 版角色頭大腳小, 加底座比較站得穩、也比較好印; 掛環讓小尺寸成品可以當鑰匙圈。

  <venv>\\Scripts\\python.exe addbase.py <概念圖路徑> --shape round --height 3 --margin 3 --slot -1 [--loop]
  --shape none = 不加底座 (只加掛環)

做法:
  - 讀 img2print 轉換時留下的快取 (<name_key>_mesh.npz: 完整網格 + 每個三角形的印材編號 + 調色盤)
  - 依模型腳底 (底部 2 mm 內的點) 的範圍決定底座大小, 再至少是模型寬度的 45% (防止頭重腳輕倒下)
  - 底座是獨立的實心外殼, 頂面比模型底部高 0.2 mm (兩個外殼重疊; 切片軟體每一層會自動合併)
  - 上緣倒角 1 mm, 顏色用指定的印材槽位 (預設最深的顏色)
  - 輸出 <名稱>_底座.stl、<名稱>_底座_分色後.3mf, 預覽 <name_key>_base_ams.glb; 原本的檔案不動
進度用 core/worker.py 的 report_step / report_detail / report_result 回報 (主程式用 run_worker 執行)。
"""
import argparse
import json
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import chibi_common as cc  # noqa: E402
from worker import report_detail, report_result, report_step  # noqa: E402

sys.path.insert(0, cc.IMG_CORE)
import progress_state  # noqa: E402
from img2print import export_3mf, export_preview_glbs  # noqa: E402


def say(s):
    print(s, flush=True)


def base_mesh(cx, cy, z_top, height, rx, ry, shape="round", chamfer=1.0, seg=96):
    """底座網格 (封閉): 側面 + 上緣倒角 + 頂、底蓋。rx, ry: 半寬; shape: round / square (圓角方形)"""
    def ring(sx, sy, z):
        pts = []
        for i in range(seg):
            t = 2 * math.pi * i / seg
            c, s = math.cos(t), math.sin(t)
            if shape == "square":  # 超橢圓: 方形但四角圓滑
                e = 2 / 6.0
                c, s = math.copysign(abs(c) ** e, c), math.copysign(abs(s) ** e, s)
            pts.append((cx + sx * c, cy + sy * s, z))
        return pts

    zb = z_top - height
    ch = min(chamfer, height * 0.4, rx * 0.2, ry * 0.2)
    rings = [ring(rx, ry, zb), ring(rx, ry, z_top - ch), ring(rx - ch, ry - ch, z_top)]
    V = [p for r in rings for p in r] + [(cx, cy, zb), (cx, cy, z_top)]
    F = []
    for k in range(len(rings) - 1):  # 側面 (外法線)
        a0, b0 = k * seg, (k + 1) * seg
        for i in range(seg):
            j = (i + 1) % seg
            F += [(a0 + i, a0 + j, b0 + j), (a0 + i, b0 + j, b0 + i)]
    cb, ct = len(V) - 2, len(V) - 1
    top0 = (len(rings) - 1) * seg
    for i in range(seg):
        j = (i + 1) % seg
        F.append((cb, j, i))  # 底蓋 (法線朝下)
        F.append((ct, top0 + i, top0 + j))  # 頂蓋 (法線朝上)
    return np.array(V, float), np.array(F, np.int64)


def torus(cx, cy, cz, R, r, seg=64, sides=20):
    """直立的圓環 (在 XZ 平面, 洞朝正面), 封閉網格"""
    V, F = [], []
    for i in range(seg):
        u = 2 * math.pi * i / seg
        for j in range(sides):
            v = 2 * math.pi * j / sides
            d = R + r * math.cos(v)
            V.append((cx + d * math.cos(u), cy + r * math.sin(v), cz + d * math.sin(u)))
    for i in range(seg):
        for j in range(sides):
            a, b = i * sides + j, ((i + 1) % seg) * sides + j
            c, d = ((i + 1) % seg) * sides + (j + 1) % sides, i * sides + (j + 1) % sides
            F += [(a, d, c), (a, c, b)]
    return np.array(V, float), np.array(F, np.int64)


def main():
    import trimesh
    ap = argparse.ArgumentParser()
    ap.add_argument("image", help="轉 3D 時用的概念圖 (用來找 img2print 的快取)")
    ap.add_argument("--shape", choices=["round", "square", "none"], default="round")
    ap.add_argument("--loop", action="store_true", help="頭頂加鑰匙圈掛環")
    ap.add_argument("--height", type=float, default=3.0, help="底座厚度 mm")
    ap.add_argument("--margin", type=float, default=3.0, help="底座比腳底多出來的寬度 mm")
    ap.add_argument("--slot", type=int, default=-1, help="底座用第幾個印材槽位 (從 0 開始; -1 = 最深的顏色)")
    a = ap.parse_args()

    report_step(1, 3, "讀取 3D 模型")
    prev = progress_state.preview_dir()
    key = progress_state.name_key(a.image)
    cache = os.path.join(prev, f"{key}_mesh.npz")
    if not os.path.isfile(cache):
        sys.exit("找不到這個模型的轉換快取，請先把這張概念圖轉成 3D")
    d = np.load(cache, allow_pickle=False)
    meta = json.loads(str(d["meta"]))
    V, F, labels = d["vertices"].astype(float), d["faces"].astype(np.int64), d["labels"].astype(np.int64)
    palette = [tuple(int(x) for x in c) for c in d["palette"]]

    if a.shape == "none" and not a.loop:
        sys.exit("沒有選任何加工：底座形狀選了「不加」，也沒有勾掛環")
    report_step(2, 3, "產生底座 / 掛環")
    parts_v, parts_f, parts_l = [V], [F], [labels]
    n0 = len(V)
    zmin = V[:, 2].min()
    foot = V[V[:, 2] < zmin + 2.0]  # 腳底附近的點
    lo, hi = foot[:, :2].min(axis=0), foot[:, :2].max(axis=0)
    cx, cy = (lo + hi) / 2
    ext = V[:, :2].max(axis=0) - V[:, :2].min(axis=0)
    if a.shape == "round":
        r = max(np.linalg.norm(foot[:, :2] - (cx, cy), axis=1).max() + a.margin, 0.45 * ext.max())
        rx = ry = r
    else:
        rx = max((hi[0] - lo[0]) / 2 + a.margin, 0.45 * ext[0])
        ry = max((hi[1] - lo[1]) / 2 + a.margin, 0.45 * ext[1])
    if 0 <= a.slot < len(palette):
        slot = a.slot
    else:  # 最深的顏色 (亮度最低)
        slot = int(np.argmin([0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2] for c in palette]))
    if a.shape != "none":
        bv, bf = base_mesh(cx, cy, zmin + 0.2, a.height + 0.2, rx, ry, a.shape)
        parts_v.append(bv), parts_f.append(bf + n0), parts_l.append(np.full(len(bf), slot))
        n0 += len(bv)
        report_detail(f"底座 {'圓形' if a.shape == 'round' else '圓角方形'} {rx * 2:.0f} × {ry * 2:.0f} mm，"
            f"厚 {a.height:g} mm，顏色：槽位 {slot + 1}")
    if a.loop:
        # 位置: 最高 3 mm 內的點裡最靠近模型中心的那一點 (兩隻耳朵一樣高時, 不會取平均落在耳朵中間的空處)
        # 高度: 那個位置附近 (半徑 1.5 mm) 實際的表面最高點; 環的下半部埋進去 1.6 mm, 一定跟模型連在一起
        zmax = V[:, 2].max()
        top = V[V[:, 2] > zmax - 3.0]
        mid = (V[:, :2].min(axis=0) + V[:, :2].max(axis=0)) / 2
        tx, ty = top[np.argmin(np.linalg.norm(top[:, :2] - mid, axis=1)), :2]
        near = V[np.linalg.norm(V[:, :2] - (tx, ty), axis=1) < 1.5]
        zloc = near[:, 2].max()
        height_mm = zmax - zmin
        R = max(3.0, min(6.0, height_mm * 0.07))  # 環的半徑 (中心線), 依模型大小
        r = max(1.2, R * 0.33)  # 環的粗細 (半徑)
        tv, tf = torus(tx, ty, zloc + R - 1.6, R, r)
        zmax = zloc
        tri_c = V[F].mean(axis=1)  # 掛環顏色 = 頭頂最近的三角形的顏色
        top_lab = int(labels[np.argmin(np.linalg.norm(tri_c - (tx, ty, zmax), axis=1))])
        parts_v.append(tv), parts_f.append(tf + n0), parts_l.append(np.full(len(tf), top_lab))
        report_detail(f"掛環：內徑 {2 * (R - r):.1f} mm、粗 {2 * r:.1f} mm，顏色：槽位 {top_lab + 1}")

    mesh = trimesh.Trimesh(np.vstack(parts_v), np.vstack(parts_f), process=False)
    lab = np.concatenate(parts_l)
    mesh.apply_translation((0, 0, -mesh.bounds[0][2]))  # 底部貼齊 z = 0

    report_step(3, 3, "輸出 STL / 3MF")
    out_dir = os.path.dirname(meta["3mf"])
    name = meta["name"]
    suffix = "_".join(x for x, on in (("底座", a.shape != "none"), ("掛環", a.loop)) if on)
    stl = os.path.join(out_dir, f"{name}_{suffix}.stl")
    tmf = os.path.join(out_dir, f"{name}_{suffix}_分色後.3mf")
    mesh.export(stl)
    export_3mf(mesh, tmf, name + "_base", lab, palette)
    _, glb = export_preview_glbs(mesh, lab, palette, prev, key + "_base", ams_only=True)
    ext3 = mesh.extents
    result = {"stl": stl, "3mf": tmf, "glb_ams": glb, "shape": a.shape, "height": a.height, "slot": slot,
              "loop": a.loop, "suffix": suffix,
              "size_mm": [round(float(x), 1) for x in ext3], "faces": int(len(mesh.faces))}
    say(f"  {stl}")
    say(f"  {tmf}")
    report_result(result)


if __name__ == "__main__":
    main()
