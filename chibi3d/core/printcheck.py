"""
printcheck — 列印前健檢 (在 venv 裡跑, 讀 img2print 的網格快取 <name_key>_mesh.npz, 幾秒)

    python printcheck.py <轉 3D 的那張圖> [--bed 256] [--base-stl 含底座的 STL]
    python printcheck.py --npz <網格快取.npz>         (直接捏塑: 作品的 .preview/<name>_mesh.npz)

檢查項目 (每項 ok / warn / bad + 白話原因 + 建議):
  - 尺寸: 放不放得進列印平台 (預設 256 mm, Bambu X1 / P1 / A1)
  - 封閉: 是不是水密 (切片軟體會不會出錯)
  - 飄浮零件: 不碰到平台的獨立零件 (會印在半空中)
  - 懸空: 朝下超過 45° 的面積比例 (需要支撐)
  - 站立穩定: 重心有沒有落在腳底範圍內、腳底接觸面積
  - 細小零件: 很小的獨立碎塊 (容易斷、印不出來)
進度用 core/worker.py 的 report_step / report_result 回報。
"""
import argparse
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import chibi_common as cc  # noqa: E402
from worker import report_result, report_step  # noqa: E402

sys.path.insert(0, cc.IMG_CORE)
import progress_state  # noqa: E402


def item(key, level, title, detail, fix=""):
    return {"key": key, "level": level, "title": title, "detail": detail, "fix": fix}


def components(F, nv):
    """三角形依共用頂點分群 (union-find, 純 numpy 迴圈太慢 -> scipy 稀疏圖)"""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    rows = np.repeat(np.arange(len(F)), 3)
    g = coo_matrix((np.ones(len(rows), np.int8), (rows, F.ravel())), shape=(len(F), nv)).tocsr()
    # 三角形 - 頂點 二部圖: 頂點那邊也當節點
    from scipy.sparse import bmat
    big = bmat([[None, g], [g.T, None]]).tocsr()
    n, lab = connected_components(big, directed=False)
    return lab[:len(F)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("image", nargs="?", default="")
    ap.add_argument("--npz", default="", help="直接給網格快取 (直接捏塑用), 不用從圖片推算")
    ap.add_argument("--bed", type=float, default=256.0)
    ap.add_argument("--base-stl", default="")
    a = ap.parse_args()

    report_step(1, 3, "讀取 3D 模型")
    if a.base_stl and os.path.isfile(a.base_stl):  # 有加底座: 檢查實際要印的那份
        import trimesh
        m = trimesh.load(a.base_stl, force="mesh", process=False)
        V, F = np.asarray(m.vertices, float), np.asarray(m.faces, np.int64)
        which = "含底座／掛環的版本"
    else:
        cache = a.npz or os.path.join(progress_state.preview_dir(), f"{progress_state.name_key(a.image)}_mesh.npz")
        if not os.path.isfile(cache):
            sys.exit("找不到這個模型的轉換快取，請先把這張圖轉成 3D")
        d = np.load(cache, allow_pickle=False)
        V, F = d["vertices"].astype(float), d["faces"].astype(np.int64)
        which = "目前檢視的 3D 模型"

    report_step(2, 3, "分析形狀")
    tri = V[F]
    cross = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    dbl = np.linalg.norm(cross, axis=1)
    area = dbl / 2
    nrm = cross / np.maximum(dbl[:, None], 1e-12)
    cen = tri.mean(axis=1)
    zmin = V[:, 2].min()
    ext = V.max(axis=0) - V.min(axis=0)
    total = area.sum() or 1.0
    items = []

    # 尺寸
    over = [n for n, e in zip("寬深高", ext) if e > a.bed]
    size_txt = f"{ext[0]:.0f} × {ext[1]:.0f} × {ext[2]:.0f} mm（寬×深×高）"
    if over:
        items.append(item("size", "bad", "尺寸超過列印平台", f"{size_txt}，{'、'.join(over)}超過 {a.bed:.0f} mm",
                          "右欄 ④ 把成品高度調小，再按 ✏ 編輯裡的「🔁 用目前設定重新輸出」"))
    elif ext[2] < 25:
        items.append(item("size", "warn", "模型很小", f"{size_txt}，臉、手指等細節可能印不出來",
                          "成品高度建議 40 mm 以上；或用 0.2 mm 噴嘴、0.08 mm 層高"))
    else:
        items.append(item("size", "ok", "尺寸", f"{size_txt}，放得進 {a.bed:.0f} mm 的平台"))

    # 封閉 (水密): 每條邊剛好被兩個三角形共用
    e = np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), axis=1)
    _, cnt = np.unique(e, axis=0, return_counts=True)
    open_edges = int((cnt == 1).sum())
    if open_edges == 0:
        items.append(item("watertight", "ok", "表面封閉（水密）", "切片軟體可以直接處理"))
    else:
        items.append(item("watertight", "warn", "表面有破洞", f"{open_edges:,} 條邊沒有封起來",
                          "大部分切片軟體會自動修補；Bambu Studio 匯入時選「修復模型」"))

    # 零件: 飄浮 (不碰平台) 與細小碎塊
    lab = components(F, len(V))
    ncomp = int(lab.max()) + 1
    comp_area = np.bincount(lab, weights=area, minlength=ncomp)
    comp_zmin = np.full(ncomp, np.inf)
    np.minimum.at(comp_zmin, lab, tri[:, :, 2].min(axis=1))
    main_c = int(np.argmax(comp_area))
    floating = [c for c in range(ncomp) if c != main_c and comp_zmin[c] > zmin + 0.6]
    tiny = [c for c in range(ncomp) if c != main_c and comp_area[c] < 4.0]  # 表面積 < 4 mm²
    if floating:
        fa = sum(comp_area[c] for c in floating)
        items.append(item("floating", "bad" if fa > 20 else "warn", "有飄在空中的零件",
                          f"{len(floating)} 個獨立零件沒碰到平台（合計表面積約 {fa:.0f} mm²），會印在半空中",
                          "切片時開啟支撐；或在 ✏ 編輯裡確認是不是多餘的碎片"))
    else:
        items.append(item("floating", "ok", "沒有飄浮零件", f"共 {ncomp} 個零件，都接在平台或主體上" if ncomp > 1 else "整個模型是一體的"))
    if tiny:
        items.append(item("tiny", "warn", "有很小的碎塊", f"{len(tiny)} 個很小的獨立碎塊，容易印不出來或斷掉",
                          "通常可以忽略；介意的話切片軟體裡刪掉小零件"))

    # 懸空: 朝下超過 45°, 不算貼著平台的底面
    down = (nrm[:, 2] < -0.7071) & (cen[:, 2] > zmin + 0.4)
    ov = float(area[down].sum() / total * 100)
    if ov > 25:
        items.append(item("overhang", "bad", "懸空很多", f"約 {ov:.0f}% 的表面朝下超過 45°",
                          "切片時一定要開支撐（建議樹狀支撐 Tree）；或把模型轉個角度印"))
    elif ov > 8:
        items.append(item("overhang", "warn", "有些懸空", f"約 {ov:.0f}% 的表面朝下超過 45°（例如下巴、手臂下方）",
                          "建議開樹狀支撐（Tree）；混色調色盤匯出時可以勾「開啟支撐」"))
    else:
        items.append(item("overhang", "ok", "懸空少", f"只有約 {ov:.0f}% 的表面朝下超過 45°，不太需要支撐"))

    # 站立: 腳底接觸面積、重心在不在腳底範圍
    foot = V[V[:, 2] < zmin + 1.0][:, :2]
    contact = float(area[(nrm[:, 2] < -0.9) & (cen[:, 2] < zmin + 0.4)].sum())
    w = area / total
    com = (cen * w[:, None]).sum(axis=0)  # 表面重心 (中空列印時接近實際)
    inside = False
    if len(foot) >= 3:
        try:
            from scipy.spatial import Delaunay
            inside = bool(Delaunay(foot).find_simplex(com[:2]) >= 0)
        except Exception:
            inside = False
    if not inside:
        items.append(item("stable", "bad", "可能站不穩", "重心不在腳底範圍內，印好放著可能會倒",
                          "右欄 ④ 選圓形或方形底座，按 🧱 加底座"))
    elif contact < 30 and ext[2] > 30:
        items.append(item("stable", "warn", "腳底接觸面小", f"貼著平台的面積只有約 {contact:.0f} mm²，列印中可能被噴頭撞倒",
                          "建議加底座，或切片時加邊緣（Brim）"))
    else:
        items.append(item("stable", "ok", "站得穩", f"重心在腳底範圍內，接觸面積約 {contact:.0f} mm²"))

    report_step(3, 3, "整理結果")
    order = {"bad": 0, "warn": 1, "ok": 2}
    items.sort(key=lambda x: order[x["level"]])
    worst = items[0]["level"] if items else "ok"
    report_result({"which": which, "level": worst, "items": items,
                   "summary": {"bad": "有問題要先處理", "warn": "可以印，但注意幾個地方", "ok": "可以直接印"}[worst]})


if __name__ == "__main__":
    main()
