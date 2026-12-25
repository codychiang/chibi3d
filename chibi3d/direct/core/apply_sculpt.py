"""
apply_sculpt — 自由捏塑 (筆刷) 的結果存回作品 (venv, 幾秒)。

    python apply_sculpt.py --dir <作品資料夾> --name <名稱> --verts v.npy --vlabels l.npy --painted p.npy
    python apply_sculpt.py --dir <作品資料夾> --name <名稱> --revert         還原成捏塑前 (*.orig)

介面在預覽用的全彩網格 (.preview/<name>_full.glb, 頂點相連、水密) 上捏: 只動頂點位置、不改三角形,
所以這裡拿 GLB 的三角形 + 介面送來的新頂點位置, 重新輸出 STL、分色後 / 分色前 3MF、預覽 GLB、預覽圖、網格快取。
  - 每個三角形的印材 = 三個頂點的印材多數決 (介面初始用「最接近的印材顏色」, 塗色的頂點改成塗的那個)
  - 第一次存檔前把原本的檔案備份成 *.orig (「還原」用); 重新照規格捏塑時主程式會刪掉舊備份
進度用 STEP / DETAIL / RESULT 協定回報 (和 sculpt.py 一樣)。
"""
import argparse
import json
import os
import shutil
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
IMG_CORE = os.path.normpath(os.path.join(HERE, "..", "..", "imgto3d", "core"))
sys.path.insert(0, IMG_CORE)


def say(line):
    print(line, flush=True)


def files_of(d, name):
    prev = os.path.join(d, ".preview")
    return [os.path.join(d, f"{name}.stl"), os.path.join(d, f"{name}_分色後.3mf"), os.path.join(d, f"{name}_分色前.3mf"),
            os.path.join(prev, f"{name}_full.glb"), os.path.join(prev, f"{name}_ams.glb"), os.path.join(prev, f"{name}_mesh.npz"),
            os.path.join(prev, f"{name}_result.json"), os.path.join(prev, f"{name}_3d.png"), os.path.join(prev, f"{name}_3d_big.png")]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True)
    ap.add_argument("--name", required=True)
    ap.add_argument("--verts", default="")
    ap.add_argument("--vlabels", default="")
    ap.add_argument("--painted", default="")
    ap.add_argument("--revert", action="store_true")
    a = ap.parse_args()
    d, name = a.dir, a.name
    prev = os.path.join(d, ".preview")
    res_path = os.path.join(prev, f"{name}_result.json")

    if a.revert:
        n = 0
        for f in files_of(d, name):
            if os.path.isfile(f + ".orig"):
                shutil.copyfile(f + ".orig", f)
                os.remove(f + ".orig")
                n += 1
        if not n:
            sys.exit("沒有捏塑前的備份可以還原")
        with open(res_path, encoding="utf-8") as fh:
            result = json.load(fh)
        result["sculpted"] = False
        say("RESULT " + json.dumps(result, ensure_ascii=False))
        return

    import trimesh
    from PIL import Image
    import img2print as I

    say("PROGRESS 1 3 讀取捏好的網格")
    glb = os.path.join(prev, f"{name}_full.glb")
    base = trimesh.load(glb, force="mesh", process=False)
    F = np.asarray(base.faces, np.int64)
    V = np.load(a.verts).astype(np.float64)
    if V.shape != base.vertices.shape:
        sys.exit(f"網格對不上（頂點數 {len(V)} ≠ {len(base.vertices)}），請重新進入自由捏塑再存一次")
    vl = np.load(a.vlabels).astype(np.int64)
    painted = np.load(a.painted).astype(bool) if a.painted else np.zeros(len(V), bool)
    with open(res_path, encoding="utf-8") as fh:
        result = json.load(fh)
    palette = [tuple(int(h[i:i + 2], 16) for i in (1, 3, 5)) for h in result["palette"]]
    vl = np.clip(vl, 0, len(palette) - 1)

    # 第一次存捏塑結果: 備份原本的檔案
    for f in files_of(d, name):
        if os.path.isfile(f) and not os.path.isfile(f + ".orig"):
            shutil.copyfile(f, f + ".orig")

    say("PROGRESS 2 3 計算分色")
    # 沒塗過的頂點: 沿用原本的分色 (捏之前的網格快取, 每個頂點找最近的原始三角形); 塗過的才用介面給的印材
    npz0 = os.path.join(prev, f"{name}_mesh.npz")
    src = npz0 + ".orig" if os.path.isfile(npz0 + ".orig") else npz0
    if os.path.isfile(src):
        from scipy.spatial import cKDTree
        d0 = np.load(src, allow_pickle=False)
        fc = np.asarray(d0["vertices"], float)[np.asarray(d0["faces"])].mean(1)
        _, fi = cKDTree(fc).query(np.asarray(base.vertices), workers=-1)
        vl = np.where(painted, vl, np.asarray(d0["labels"])[fi])
    l0, l1, l2 = vl[F[:, 0]], vl[F[:, 1]], vl[F[:, 2]]
    labels = np.where((l0 == l1) | (l0 == l2), l0, np.where(l1 == l2, l1, l0))  # 三個頂點多數決
    vc = np.asarray(base.visual.vertex_colors)[:, :3].copy() if base.visual.kind == "vertex" else np.full((len(V), 3), 200)
    pal = np.asarray(palette, np.uint8)
    vc[painted] = pal[vl[painted]]
    mesh = trimesh.Trimesh(V, F, process=False)
    mesh.visual.vertex_colors = np.column_stack([vc, np.full(len(vc), 255)]).astype(np.uint8)
    mesh.apply_translation((0, 0, -mesh.bounds[0][2]))  # 底部貼齊平台

    say("PROGRESS 3 3 輸出 STL / 3MF / 預覽")
    p_stl, p_3mf, p_raw = files_of(d, name)[:3]
    mesh.export(p_stl)
    I.export_3mf(mesh, p_3mf, name, labels, palette)
    I.export_3mf(mesh, p_raw, name, vertex_colors=True)
    p_full, p_ams = I.export_preview_glbs(mesh, labels, palette, prev, name)
    p_big, p_png = os.path.join(prev, f"{name}_3d_big.png"), os.path.join(prev, f"{name}_3d.png")
    I.render_preview(mesh, pal.astype(float)[labels], p_big, 1024)
    Image.open(p_big).resize((300, 300), Image.LANCZOS).save(p_png)
    npz = os.path.join(prev, f"{name}_mesh.npz")
    meta = "{}"
    if os.path.isfile(npz):
        try:
            meta = str(np.load(npz, allow_pickle=False)["meta"])
        except Exception:
            pass
    # 網格快取 (mm, 和輸出的 STL 同一個座標): Blender、健檢、分享網頁都讀它
    np.savez_compressed(npz, vertices=np.asarray(mesh.vertices), faces=F, labels=labels, palette=pal, meta=meta)
    area = mesh.area_faces
    share = np.bincount(labels, weights=area, minlength=len(palette)) / max(area.sum(), 1e-9)
    result.update(sculpted=True, faces=int(len(F)), watertight=bool(mesh.is_watertight),
                  size_mm=[round(float(x), 1) for x in mesh.extents], share=[round(float(x), 3) for x in share],
                  glb_full=p_full, glb_ams=p_ams, preview=p_png, preview_big=p_big, glb_exploded=None, glb_exploded_ams=None)
    with open(res_path, "w", encoding="utf-8") as fh:
        json.dump(result, fh, ensure_ascii=False)
    say(f"DETAIL {result['size_mm'][0]} × {result['size_mm'][1]} × {result['size_mm'][2]} mm，{len(F):,} 面，"
        f"{'水密' if result['watertight'] else '不水密'}")
    say("RESULT " + json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
