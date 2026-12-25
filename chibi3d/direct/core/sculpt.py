"""
直接捏出 Q 版 3D 公仔 (不經過 2D 圖): 角色規格 -> SDF 零件 -> 網格 -> 分色 -> STL / 3MF / 預覽。
在 venv 裡執行 (要 numpy、trimesh、scikit-image、scipy; 不用 torch, 不用 AI 模型, 只用 CPU)。

可拆件 (--split): 頭、手、腳、帽子、底座可以拆開分別列印, 用卡榫組裝。
  - 頭 / 手 / 腳: 從身體上「切」下來 (以零件的遠近分界, 兩邊留 0.15 mm 縫), 身體那側長出圓柱卡榫,
    拆下來的件挖對應的孔 (多 0.2 mm 間隙)。
  - 帽子: 內側挖出頭的形狀 (多 0.2 mm), 直接套在頭上。
  - 底座: 加厚, 腳底長卡榫插進底座的孔。

用法:
  python sculpt.py --spec spec.json --out D:\\out --name cat [--split base,head,arms,legs,hat]
  python sculpt.py --desc "戴巫師帽拿魔杖的紫色貓咪" --seed 3
  python sculpt.py --random --seed 7
  參數: --height 80 (mm)  --colors 6 (印材數)  --res 240 (細緻度, 長邊的格子數)  --faces 300000

輸出 (stdout 逐行, 和 imgTo3d 相同的協定):
  PROGRESS i 4 訊息 / DETAIL 訊息 / RESULT {json}
"""
import argparse
import json
import os
import sys
import time
import zipfile

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
IMG_CORE = os.path.normpath(os.path.join(HERE, "..", "..", "imgto3d", "core"))  # chibi3d/direct/core -> chibi3d/imgto3d/core
sys.path.insert(0, HERE)
sys.path.insert(1, IMG_CORE)

import parts as P  # noqa: E402
import spec as SP  # noqa: E402
from sdf import cylinder, smin  # noqa: E402

STEPS = 4
SPLITS = ("base", "head", "arms", "legs", "hat")
PIECE_ZH = {"figure": "身體", "head": "頭", "arm_r": "右手", "arm_l": "左手", "leg_r": "右腳", "leg_l": "左腳",
            "hat": "帽子", "base": "底座"}
GAP_MM = 0.15     # 拆開的兩件之間的縫
CLEAR_MM = 0.2    # 卡榫 / 帽子內側的間隙
# 合併顏色時要優先保留的零件 (臉和手的膚色、眼睛)
IMPORTANT = {"head", "neck", "hand_r", "hand_l", "eyeball", "eye_white", "iris", "pupil", "lid", "muzzle", "hair"}
PRIO_BOOST = {"base_text": 60.0}  # 底座的字面積很小, 合併顏色時一定要保留 (不然凹刻的字看不出來)


def step(i, msg):
    print(f"PROGRESS {i} {STEPS} {msg}", flush=True)


def detail(msg):
    print(f"DETAIL {msg}", flush=True)


def group_eval(parts, pts, lo, hi, margin, owners=None):
    """一組零件的距離場: 平滑組 (身體、頭髮) 各自融合, 再和其他零件取聯集。
    owners: dict, 順便記錄每個件 (piece) 的最近原始距離 (給拆件分界用)"""
    d = np.full(len(pts), margin, np.float32)
    groups = {}
    for p in parts:
        if p.s.box_dist(lo, hi) > margin:
            continue
        v = p.s(pts)
        if owners is not None:
            o = owners.get(p.piece)
            owners[p.piece] = v if o is None else np.minimum(o, v)
        k = P.SMOOTH.get(p.group)
        if k:
            g = groups.get(p.group)
            groups[p.group] = v if g is None else smin(g, v, k)
        else:
            d = np.minimum(d, v)
    for g in groups.values():
        d = np.minimum(d, g)
    return d


# ---------------------------------------------------------------- 拆件
class Assembly:
    """把零件分成可拆件, 每個件一個距離場函式"""

    def __init__(self, parts, joints, spec, height_mm):
        self.decals = [p for p in parts if p.group == "decal"]
        self.cuts = [p.s for p in parts if p.group == "cut"]  # 造型編輯「挖掉」的形狀: 每一件都扣掉
        geo = [p for p in parts if p.group not in ("decal", "cut")]
        self.by_piece = {}
        for p in geo:
            self.by_piece.setdefault(p.piece, []).append(p)
        self.pieces = sorted(self.by_piece, key=lambda k: list(PIECE_ZH).index(k) if k in PIECE_ZH else 99)
        self.conn = [k for k in self.pieces if k not in ("hat", "base")]  # 連在一起、要切開的件
        self.conn_parts = [p for k in self.conn for p in self.by_piece[k]]
        base_sep = "base" in self.by_piece
        has_base = bool(spec.get("base"))
        self.floor_conn = 0.035 if base_sep else (-0.05 if has_base else 0.0)
        z_lo = -0.09 if base_sep else self.floor_conn
        z_hi = max(float(p.s.hi[2]) for p in geo)
        self.mm = height_mm / (z_hi - z_lo)  # 大約每單位幾 mm (給間隙換算)
        self.gap = GAP_MM / self.mm
        self.clear = CLEAR_MM / self.mm
        # 卡榫: 公頭圓柱、母孔 (加間隙、往裡多挖)
        self.male, self.female = {}, {}
        for male, female, a, b, r in joints:
            n = (b - a) / np.linalg.norm(b - a)
            self.male.setdefault(male, []).append(cylinder(a, b, r, r * 0.3))
            self.female.setdefault(female, []).append(cylinder(a - n * 0.02, b + n * 0.012, r + self.clear, r * 0.3))
        self.joints = joints

    def bbox(self, piece):
        ps = self.by_piece[piece]
        lo = np.min([p.s.lo for p in ps], 0)
        hi = np.max([p.s.hi for p in ps], 0)
        for s in self.male.get(piece, []):
            lo, hi = np.minimum(lo, s.lo), np.maximum(hi, s.hi)
        if piece in self.conn:
            lo[2] = max(lo[2], self.floor_conn - 0.01)
            for s in self.male.get(piece, []):
                lo[2] = min(lo[2], s.lo[2])
        return lo - 0.04, hi + 0.04

    def field(self, piece, pts, lo, hi, margin):
        z = pts[:, 2]
        if piece in self.conn:
            owners = {} if len(self.conn) > 1 else None
            F = group_eval(self.conn_parts, pts, lo, hi, margin, owners)
            v = F
            if owners is not None:
                big = np.float32(10.0)
                mine = owners.get(piece, np.full(len(pts), big, np.float32))
                other = np.full(len(pts), big, np.float32)
                for k, d in owners.items():
                    if k != piece:
                        other = np.minimum(other, d)
                v = np.maximum(F, (mine - other) / 2 + self.gap / 2)  # 以零件遠近為界切開, 兩邊各退半個縫
            v = np.maximum(v, self.floor_conn - z)
        elif piece == "hat":
            v = group_eval(self.by_piece["hat"], pts, lo, hi, margin)
            F = group_eval(self.conn_parts, pts, lo, hi, margin)
            v = np.maximum(v, -(F - self.clear))  # 內側挖出頭的形狀
        else:  # base
            v = group_eval(self.by_piece[piece], pts, lo, hi, margin)
        for s in self.male.get(piece, []):
            if s.box_dist(lo, hi) <= margin:
                v = np.minimum(v, s(pts))
        for s in self.female.get(piece, []):
            if s.box_dist(lo, hi) <= margin:
                v = np.maximum(v, -s(pts))
        for s in self.cuts:
            if s.box_dist(lo, hi) <= margin:
                v = np.maximum(v, -s(pts))
        return np.clip(v, -1.0, margin * 4)

    def grid(self, piece, cell, prog=None):
        lo, hi = self.bbox(piece)
        n = np.ceil((hi - lo) / cell).astype(int) + 1
        vol = np.empty(n, np.float32)
        B = 32
        margin = 3 * cell + max(P.SMOOTH.values())
        blocks = [(i, j, k) for i in range(0, n[0], B) for j in range(0, n[1], B) for k in range(0, n[2], B)]
        t0 = time.time()
        for bi, (i, j, k) in enumerate(blocks):
            xs = lo[0] + cell * np.arange(i, min(i + B, n[0]))
            ys = lo[1] + cell * np.arange(j, min(j + B, n[1]))
            zs = lo[2] + cell * np.arange(k, min(k + B, n[2]))
            g = np.stack(np.meshgrid(xs, ys, zs, indexing="ij"), -1).reshape(-1, 3).astype(np.float32)
            blo, bhi = np.array([xs[0], ys[0], zs[0]]), np.array([xs[-1], ys[-1], zs[-1]])
            vol[i:i + len(xs), j:j + len(ys), k:k + len(zs)] = \
                self.field(piece, g, blo, bhi, margin).reshape(len(xs), len(ys), len(zs))
            if prog and (bi % 25 == 0 or bi == len(blocks) - 1):
                prog(f"{PIECE_ZH.get(piece, piece)}：計算形狀 {bi + 1}/{len(blocks)} 區塊（{time.time() - t0:.0f} 秒）")
        # 外框邊緣一定是外面 (避免網格開口)
        vol[[0, -1], :, :] = np.abs(vol[[0, -1], :, :]) + cell
        vol[:, [0, -1], :] = np.abs(vol[:, [0, -1], :]) + cell
        vol[:, :, [0, -1]] = np.abs(vol[:, :, [0, -1]]) + cell
        return vol, lo


# ---------------------------------------------------------------- 上色
class Painter:
    """每個點屬於哪個零件: 最近的幾何零件, 再一層層套上彩繪"""

    def __init__(self, geo, decals):
        self.geo, self.decals = geo, decals
        self.names = np.array([p.name for p in geo])

    def labels(self, pts):
        n = len(pts)
        best = np.full(n, np.inf, np.float32)
        lab = np.zeros(n, np.int64)
        margin = 0.05
        for gi, p in enumerate(self.geo):
            m = np.all((pts >= p.s.lo - margin) & (pts <= p.s.hi + margin), axis=1)
            if not m.any():
                continue
            idx = np.nonzero(m)[0]
            v = p.s(pts[idx]) + p.bias
            better = v < best[idx]
            best[idx[better]] = v[better]
            lab[idx[better]] = gi
        ng = len(self.geo)
        geo_names = self.names[lab]  # 彩繪的 only 看底下的幾何零件 (眼白 -> 虹膜 -> 瞳孔 -> 反光 一層層疊)
        for di, p in enumerate(self.decals):
            m = np.all((pts >= p.s.lo) & (pts <= p.s.hi), axis=1)
            if p.only:
                m &= np.isin(geo_names, p.only)
            if not m.any():
                continue
            idx = np.nonzero(m)[0]
            inside = p.s(pts[idx]) < 0
            lab[idx[inside]] = ng + di
        return lab

    def color(self, i):
        return (self.geo + self.decals)[i].color

    def name(self, i):
        return (self.geo + self.decals)[i].name


# ---------------------------------------------------------------- 顏色
def _lab(rgb):
    c = np.asarray(rgb, float) / 255
    c = np.where(c > 0.04045, ((c + 0.055) / 1.055) ** 2.4, c / 12.92)
    xyz = c @ np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]]).T
    xyz /= np.array([0.9505, 1.0, 1.089])
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)


def merge_colors(face_hex, area, max_colors, prio=None):
    """零件顏色 -> 印材: 相同顏色合併; 超過 max_colors 時, 把最接近 (而且面積小) 的兩個顏色合併, 小的併進大的。
    prio: 每個面的重要度 (臉、手的膚色 = 4), 合併時重要的顏色留下來。
    回傳 (每個面的印材編號, 調色盤 [(r,g,b)], 各印材面積比例), 依面積由大到小排序。"""
    uniq, inv = np.unique(face_hex, return_inverse=True)
    rgb = np.array([[int(h[i:i + 2], 16) for i in (1, 3, 5)] for h in uniq], float)
    real = np.bincount(inv, weights=area, minlength=len(uniq))
    w = np.bincount(inv, weights=area * (prio if prio is not None else 1), minlength=len(uniq))
    alive = list(range(len(uniq)))
    remap = np.arange(len(uniq))
    lab = _lab(rgb)
    while len(alive) > max(1, max_colors):
        best = None
        for a in range(len(alive)):
            for b in range(a + 1, len(alive)):
                i, j = alive[a], alive[b]
                d = np.linalg.norm(lab[i] - lab[j]) * (0.03 + min(real[i], real[j]) / real.sum()) ** 0.5
                if best is None or d < best[0]:
                    best = (d, i, j)
        _, i, j = best
        big, small = (i, j) if w[i] >= w[j] else (j, i)
        remap[remap == small] = big
        w[big] += w[small]
        real[big] += real[small]
        alive.remove(small)
    order = sorted(alive, key=lambda k: -real[k])
    pos = np.zeros(len(uniq), np.int64)
    for n_, k in enumerate(order):
        pos[k] = n_
    labels = pos[remap[inv]]
    palette = [tuple(int(x) for x in rgb[k]) for k in order]
    share = [float(real[k] / real.sum()) for k in order]
    return labels, palette, share


# ---------------------------------------------------------------- 色塊邊界細分
def refine_boundaries(mesh, label_fn, rounds=2):
    """顏色交界的三角形 1->4 細分 (鄰居只被切到一兩條邊的, 改成 1->2 / 1->3), 網格保持水密。
    色塊邊緣 (眼睛、腮紅) 就會平滑, 不必把整個網格的解析度拉高。"""
    import trimesh
    v, f = np.asarray(mesh.vertices), np.asarray(mesh.faces)
    for _ in range(rounds):
        vl = label_fn(v.astype(np.float32))
        fl = vl[f]
        mark = (fl[:, 0] != fl[:, 1]) | (fl[:, 1] != fl[:, 2])
        if not mark.any():
            break
        # 要切的邊: 被標記三角形的三條邊
        e = np.sort(np.stack([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]], 1), axis=2)  # (F, 3, 2)
        key = e[..., 0].astype(np.int64) * len(v) + e[..., 1]
        cut = np.unique(key[mark].ravel())
        mid_idx = {int(k): len(v) + i for i, k in enumerate(cut)}
        a, b = cut // len(v), cut % len(v)
        v = np.vstack([v, (v[a] + v[b]) / 2])
        isc = np.isin(key, cut)  # (F, 3): 每條邊要不要切
        new = []
        for fi in np.nonzero(isc.any(1))[0]:
            c = isc[fi]
            i0, i1, i2 = f[fi]
            m = [mid_idx[int(key[fi, k])] if c[k] else -1 for k in range(3)]  # 邊 01, 12, 20 的中點
            cnt = c.sum()
            if cnt == 3:
                new += [[i0, m[0], m[2]], [m[0], i1, m[1]], [m[2], m[1], i2], [m[0], m[1], m[2]]]
            elif cnt == 1:
                k = int(np.argmax(c))
                p = [i0, i1, i2]
                x, y, z = p[k], p[(k + 1) % 3], p[(k + 2) % 3]
                new += [[x, m[k], z], [m[k], y, z]]
            else:  # 兩條邊
                k = int(np.argmin(c))  # 沒切的那條邊 k: 頂點 p[k] -> p[k+1]
                p = [i0, i1, i2]
                x, y, z = p[k], p[(k + 1) % 3], p[(k + 2) % 3]
                my, mz = m[(k + 1) % 3], m[(k + 2) % 3]  # 邊 y-z 的中點, 邊 z-x 的中點
                new += [[x, y, my], [x, my, mz], [mz, my, z]]
        keep = ~isc.any(1)
        f = np.vstack([f[keep], np.array(new, np.int64)])
    return trimesh.Trimesh(v, f, process=False)


# ---------------------------------------------------------------- 多物件 3MF
def export_3mf_multi(objs, path, title, palette=None, vertex_colors=False):
    """多個物件的 3MF (每個可拆件一個物件)。objs: [(mesh, labels, 名稱)]。
    palette 給了: 分色後 (每個三角形 paint_color = 印材編號); vertex_colors: 分色前全彩。"""
    import img2print as I
    res, build = [], []
    oid = 2
    if vertex_colors:
        allc = np.vstack([np.asarray(m.visual.vertex_colors)[:, :3] for m, _, _ in objs]).astype(np.uint32)
        packed_all = (allc[:, 0] << 16) | (allc[:, 1] << 8) | allc[:, 2]
        uniq = np.unique(packed_all)
        res.append('<m:colorgroup id="1">' + "".join(f'<m:color color="#{c:06X}FF"/>' for c in uniq) + "</m:colorgroup>")
    elif palette is not None and len(palette) > 1:
        res.append('<basematerials id="1">' + "".join(
            f'<base name="印材 {i + 1}" displaycolor="#{r:02X}{g:02X}{b:02X}FF"/>' for i, (r, g, b) in enumerate(palette))
            + "</basematerials>")
    codes = [I.paint_code(i + 1) for i in range(len(palette or []))]
    for mesh, labels, name in objs:
        v, f = mesh.vertices, mesh.faces
        verts = "".join(f'<vertex x="{x:.4f}" y="{y:.4f}" z="{z:.4f}"/>' for x, y, z in v)
        if vertex_colors:
            rgb = np.asarray(mesh.visual.vertex_colors)[:, :3].astype(np.uint32)
            vidx = np.searchsorted(uniq, (rgb[:, 0] << 16) | (rgb[:, 1] << 8) | rgb[:, 2])
            tris = "".join(f'<triangle v1="{a}" v2="{b}" v3="{c}" pid="1" p1="{vidx[a]}" p2="{vidx[b]}" p3="{vidx[c]}"/>'
                           for a, b, c in f)
            head = f'<object id="{oid}" name="{name}" type="model" pid="1" pindex="0">'
        elif palette is not None and len(palette) > 1:
            tris = "".join(f'<triangle v1="{t[0]}" v2="{t[1]}" v3="{t[2]}" p1="{l}" paint_color="{codes[l]}" '
                           f'slic3rpe:mmu_segmentation="{codes[l]}"/>' for t, l in zip(f, labels))
            head = f'<object id="{oid}" name="{name}" type="model" pid="1" pindex="0">'
        else:
            tris = "".join(f'<triangle v1="{a}" v2="{b}" v3="{c}"/>' for a, b, c in f)
            head = f'<object id="{oid}" name="{name}" type="model">'
        res.append(f"{head}<mesh><vertices>{verts}</vertices><triangles>{tris}</triangles></mesh></object>")
        build.append(f'<item objectid="{oid}"/>')
        oid += 1
    model = ('<?xml version="1.0" encoding="UTF-8"?>\n'
             '<model unit="millimeter" xml:lang="en-US" '
             'xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" '
             'xmlns:m="http://schemas.microsoft.com/3dmanufacturing/material/2015/02" '
             'xmlns:slic3rpe="http://schemas.slic3r.org/3mf/2017/06">'
             f'<metadata name="Title">{title}</metadata><metadata name="Application">chibi3d_direct</metadata>'
             f'<resources>{"".join(res)}</resources><build>{"".join(build)}</build></model>')
    ctypes = ('<?xml version="1.0" encoding="UTF-8"?>\n'
              '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
              '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
              '<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>')
    rels = ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Target="/3D/3dmodel.model" Id="rel0" '
            'Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>')
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", ctypes)
        z.writestr("_rels/.rels", rels)
        z.writestr("3D/3dmodel.model", model)


def layout(meshes, gap=6.0, width=220.0):
    """列印用的擺放: 每件底部貼平台, 一排一排排開 (回傳每件的平移量)"""
    shifts, x, y, row_h = [], 0.0, 0.0, 0.0
    for m in meshes:
        b = m.bounds
        w, d = b[1][0] - b[0][0], b[1][1] - b[0][1]
        if x > 0 and x + w > width:
            x, y, row_h = 0.0, y + row_h + gap, 0.0
        shifts.append(np.array([x - b[0][0], y - b[0][1], -b[0][2]]))
        x += w + gap
        row_h = max(row_h, d)
    allb = np.vstack([m.bounds + s for m, s in zip(meshes, shifts)])
    c = (allb.min(0) + allb.max(0)) / 2
    return [s - np.array([c[0], c[1], 0]) for s in shifts]


# ---------------------------------------------------------------- 主程式
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--spec", help="角色規格 JSON 檔")
    ap.add_argument("--desc", help="中文描述 (用關鍵字解析)")
    ap.add_argument("--random", action="store_true")
    ap.add_argument("--seed", type=int)
    ap.add_argument("--out", default=os.path.join(os.path.expanduser("~"), "Documents", "Chibi3D_direct"))
    ap.add_argument("--name")
    ap.add_argument("--height", type=float, default=80.0)
    ap.add_argument("--colors", type=int, default=8)
    ap.add_argument("--res", type=int, default=240)
    ap.add_argument("--faces", type=int, default=350_000)
    ap.add_argument("--split", default="", help="要拆開的件, 逗號分隔: " + ",".join(SPLITS))
    ap.add_argument("--thumb", type=int, default=360)
    a = ap.parse_args()
    t_start = time.time()

    step(1, "整理角色規格")
    if a.spec:
        with open(a.spec, encoding="utf-8-sig") as f:
            spec = SP.normalize(json.load(f), a.seed)
    elif a.desc:
        spec, found = SP.parse(a.desc, a.seed)
        detail("辨識到：" + ("、".join(found) or "（沒有，全部隨機）"))
    else:
        spec = SP.random_spec(a.seed)
    detail(SP.describe(spec))
    name = a.name or SP.slug(spec)
    os.makedirs(a.out, exist_ok=True)
    with open(os.path.join(a.out, f"{name}_spec.json"), "w", encoding="utf-8") as f:
        json.dump(spec, f, ensure_ascii=False, indent=1)

    split = [s for s in a.split.split(",") if s in SPLITS]
    spec_b = dict(spec, _split=split, _height_mm=a.height)  # 高度: 底座刻字、磁鐵孔要換算 mm
    parts, joints = P.build_full(spec_b)
    asm = Assembly(parts, joints, spec, a.height)
    n_geo = sum(len(v) for v in asm.by_piece.values())
    detail(f"{n_geo} 個零件、{len(asm.decals)} 個彩繪" +
           (f"；拆成 {len(asm.pieces)} 件：" + "、".join(PIECE_ZH.get(k, k) for k in asm.pieces) +
            f"，{len(joints)} 個卡榫" if len(asm.pieces) > 1 else ""))

    step(2, "捏塑形狀（計算距離場）")
    import trimesh
    from skimage import measure
    t0 = time.time()
    all_lo = np.min([asm.bbox(k)[0] for k in asm.pieces], 0)
    all_hi = np.max([asm.bbox(k)[1] for k in asm.pieces], 0)
    cell = float((all_hi - all_lo).max() / a.res)
    meshes = {}
    for k in asm.pieces:
        vol, lo = asm.grid(k, cell, detail)
        if vol.min() >= 0:
            detail(f"{PIECE_ZH.get(k, k)}：是空的，略過")
            continue
        v, f, _, _ = measure.marching_cubes(vol, 0.0, spacing=(cell, cell, cell))
        m = trimesh.Trimesh(v + lo, f, process=True)
        comps = m.split(only_watertight=False)
        if len(comps) > 1:  # 沒連上主體的小碎片丟掉
            keep = [c for c in comps if len(c.faces) > 0.01 * len(m.faces)]
            m = trimesh.util.concatenate(keep) if len(keep) > 1 else keep[0]
        meshes[k] = m
    detail(f"形狀完成，{time.time() - t0:.1f} 秒")

    step(3, "建立網格、分色")
    # 不做減面 (減面會弄破網格、讓模型不水密); 面數由細緻度決定, 只在顏色交界細分
    total = sum(len(m.faces) for m in meshes.values())
    rounds = 2 if total < a.faces * 0.75 else 1
    pieces_out = []
    for k, m in meshes.items():
        painter = Painter(asm.by_piece[k], asm.decals)
        m = refine_boundaries(m, painter.labels, rounds=rounds)
        m.merge_vertices()
        m.fix_normals()
        flab = painter.labels(m.triangles_center.astype(np.float32))
        vlab = painter.labels(m.vertices.astype(np.float32))
        pieces_out.append({"piece": k, "mesh": m, "painter": painter, "flab": flab, "vlab": vlab})
    face_hex = np.concatenate([[po["painter"].color(i) for i in po["flab"]] for po in pieces_out])
    prio = np.concatenate([[PRIO_BOOST.get(po["painter"].name(i), 4.0 if po["painter"].name(i) in IMPORTANT else 1.0)
                             for i in po["flab"]] for po in pieces_out])
    areas = np.concatenate([po["mesh"].area_faces for po in pieces_out])
    labels_all, palette, share = merge_colors(face_hex, areas, a.colors, prio)
    ofs = 0
    for po in pieces_out:
        nf = len(po["mesh"].faces)
        po["labels"] = labels_all[ofs:ofs + nf]
        ofs += nf
        vhex = [po["painter"].color(i) for i in po["vlab"]]
        vrgb = np.array([[int(h[i:i + 2], 16) for i in (1, 3, 5)] for h in vhex], np.uint8)
        po["mesh"].visual.vertex_colors = np.column_stack([vrgb, np.full(len(vrgb), 255, np.uint8)])

    # 縮放: 組好之後的高度 = 指定高度; 組合狀態放在平台中央
    asm_mesh = trimesh.util.concatenate([po["mesh"] for po in pieces_out])
    s = a.height / asm_mesh.extents[2]
    b = asm_mesh.bounds
    t_asm = np.array([-(b[0][0] + b[1][0]) / 2, -(b[0][1] + b[1][1]) / 2, -b[0][2]])
    for po in pieces_out:
        po["mesh"].apply_translation(t_asm)
        po["mesh"].apply_scale(s)
    asm_mesh = trimesh.util.concatenate([po["mesh"] for po in pieces_out])
    asm_labels = np.concatenate([po["labels"] for po in pieces_out])

    step(4, "輸出 STL / 3MF / 預覽")
    import img2print as I  # imgTo3d 的輸出函式
    from PIL import Image
    p_stl = os.path.join(a.out, f"{name}.stl")
    p_3mf = os.path.join(a.out, f"{name}_分色後.3mf")
    p_raw = os.path.join(a.out, f"{name}_分色前.3mf")
    piece_info = []
    if len(pieces_out) == 1:
        m = pieces_out[0]["mesh"]
        m.export(p_stl)
        I.export_3mf(m, p_3mf, name, pieces_out[0]["labels"], palette)
        I.export_3mf(m, p_raw, name, vertex_colors=True)
    else:
        # 列印用: 每件分開擺在平台上
        shifts = layout([po["mesh"] for po in pieces_out])
        plate = []
        pdir = os.path.join(a.out, "parts")
        os.makedirs(pdir, exist_ok=True)
        for po, sh in zip(pieces_out, shifts):
            pm = po["mesh"].copy()
            pm.apply_translation(sh)
            zh = PIECE_ZH.get(po["piece"], po["piece"])
            plate.append((pm, po["labels"], f"{name}_{zh}"))
            ps = os.path.join(pdir, f"{name}_{zh}.stl")
            pm.export(ps)
            piece_info.append({"piece": po["piece"], "name": zh, "stl": ps, "faces": int(len(pm.faces)),
                               "watertight": bool(pm.is_watertight), "size_mm": [round(float(x), 1) for x in pm.extents]})
        trimesh.util.concatenate([p[0] for p in plate]).export(p_stl)
        export_3mf_multi(plate, p_3mf, name, palette)
        export_3mf_multi(plate, p_raw, name, vertex_colors=True)
    prev = os.path.join(a.out, ".preview")
    os.makedirs(prev, exist_ok=True)
    p_full, p_ams = I.export_preview_glbs(asm_mesh, asm_labels, palette, prev, name)
    p_big = os.path.join(prev, f"{name}_3d_big.png")
    p_png = os.path.join(prev, f"{name}_3d.png")
    I.render_preview(asm_mesh, np.array(palette, float)[asm_labels], p_big, 1024)
    Image.open(p_big).resize((a.thumb, a.thumb), Image.LANCZOS).save(p_png)
    p_xfull = p_xams = p_xbig = None
    if len(pieces_out) > 1:  # 爆炸圖: 各件沿著「離身體中心」的方向推開, 看得到切面和卡榫
        fig = next((po["mesh"] for po in pieces_out if po["piece"] == "figure"), asm_mesh)
        c0 = fig.bounds.mean(0)
        ex_meshes = []
        for po in pieces_out:
            m = po["mesh"].copy()
            if po["piece"] != "figure":
                d = m.bounds.mean(0) - c0
                if po["piece"] in ("base",):
                    d = np.array([0, 0, -1.0])
                elif po["piece"] in ("head", "hat"):
                    d = np.array([0, 0, 1.0])
                d = d / (np.linalg.norm(d) + 1e-9)
                m.apply_translation(d * a.height * (0.28 if po["piece"] == "hat" else 0.16))
            ex_meshes.append(m)
        ex = trimesh.util.concatenate(ex_meshes)
        p_xfull, p_xams = I.export_preview_glbs(ex, asm_labels, palette, prev, name + "_exploded")
        p_xbig = os.path.join(prev, f"{name}_exploded.png")
        I.render_preview(ex, np.array(palette, float)[asm_labels], p_xbig, 1024)
    np.savez_compressed(os.path.join(prev, f"{name}_mesh.npz"), vertices=asm_mesh.vertices, faces=asm_mesh.faces,
                        labels=asm_labels, palette=np.array(palette, np.uint8),
                        meta=json.dumps({"3mf": p_3mf, "name": name}, ensure_ascii=False))

    ext = asm_mesh.extents
    wt = all(po["mesh"].is_watertight for po in pieces_out)
    result = {
        "name": name, "stl": p_stl, "3mf": p_3mf, "3mf_raw": p_raw, "glb_full": p_full, "glb_ams": p_ams,
        "preview": p_png, "preview_big": p_big, "spec": spec, "desc": SP.describe(spec),
        "palette": ["#%02X%02X%02X" % c for c in palette], "share": [round(x, 3) for x in share],
        "size_mm": [round(float(x), 1) for x in ext], "faces": int(len(asm_mesh.faces)),
        "watertight": wt, "pieces": piece_info, "split": split,
        "xform": {"s": float(s), "t": [float(x) for x in t_asm]},  # 捏塑單位 -> 輸出 mm: (u + t) × s (造型編輯換算點的位置)
        "glb_exploded": p_xfull, "glb_exploded_ams": p_xams, "preview_exploded": p_xbig, "sec": round(time.time() - t_start, 1),
    }
    with open(os.path.join(prev, f"{name}_result.json"), "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False)
    for i, (c, sh) in enumerate(zip(palette, share)):
        print(f"  印材 {i + 1}: #{c[0]:02X}{c[1]:02X}{c[2]:02X}  佔表面 {sh * 100:.0f}%", flush=True)
    for pi in piece_info:
        print(f"  {pi['name']}：{' × '.join(str(x) for x in pi['size_mm'])} mm，{pi['faces']:,} 面，"
              f"{'水密' if pi['watertight'] else '不水密'}", flush=True)
    print(f"  {ext[0]:.1f} × {ext[1]:.1f} × {ext[2]:.1f} mm，{len(asm_mesh.faces):,} 面，"
          f"{'水密' if wt else '不水密'}，{result['sec']} 秒", flush=True)
    print("RESULT " + json.dumps(result, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
