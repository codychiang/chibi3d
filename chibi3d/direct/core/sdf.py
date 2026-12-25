"""
SDF (有號距離場) 基本形狀與運算 — 用 numpy 一次算一大批點。

每個形狀是一個 S 物件: S(p) 回傳每個點到表面的距離 (裡面是負的), 另外記錄外框 (lo, hi),
捏塑時用外框跳過離某一塊空間很遠的零件 (見 sculpt.py 的分塊計算), 才算得快。
座標: Z 朝上, 角色面向 -Y。
公式大多參考 Inigo Quilez 的 SDF 文章 (https://iquilezles.org/articles/distfunctions/)。
"""
import numpy as np

F = np.float32
BIG = 1e3


def _v(x):
    return np.asarray(x, F)


def _len(v):
    return np.sqrt((v * v).sum(-1))


class S:
    """一個 SDF 形狀: f(p:(N,3)) -> (N,), 外框 lo/hi"""
    __slots__ = ("f", "lo", "hi")

    def __init__(self, f, lo, hi):
        self.f = f
        self.lo = _v(lo)
        self.hi = _v(hi)

    def __call__(self, p):
        return self.f(p)

    def box_dist(self, lo, hi):
        """查詢方塊 [lo, hi] 和本形狀外框之間的距離 (重疊 = 0)"""
        gap = np.maximum(np.maximum(self.lo - hi, lo - self.hi), 0)
        return float(np.sqrt((gap * gap).sum()))


# ---------------------------------------------------------------- 基本形狀
def sphere(c, r):
    c = _v(c)
    return S(lambda p: _len(p - c) - r, c - r, c + r)


def ellipsoid(c, r):
    c, r = _v(c), _v(r)

    def f(p):
        q = (p - c) / r
        k0 = _len(q)
        k1 = _len(q / r)
        return k0 * (k0 - 1) / np.maximum(k1, 1e-6)
    return S(f, c - r, c + r)


def capsule(a, b, r):
    a, b = _v(a), _v(b)
    ba = b - a
    bb = float(ba @ ba) or 1e-9

    def f(p):
        pa = p - a
        h = np.clip(pa @ ba / bb, 0, 1)
        return _len(pa - h[:, None] * ba) - r
    return S(f, np.minimum(a, b) - r, np.maximum(a, b) + r)


def round_cone(a, b, r1, r2):
    """兩端半徑不同的圓錐 (兩端是球), a 端半徑 r1, b 端半徑 r2"""
    a, b = _v(a), _v(b)
    ba = b - a
    l2 = float(ba @ ba)
    rr = r1 - r2
    a2 = l2 - rr * rr
    if a2 <= 1e-9:  # 一端的球包住另一端: 退化成大的那顆球
        return sphere(a, r1) if r1 >= r2 else sphere(b, r2)
    il2 = 1.0 / l2
    sg = float(np.sign(rr))

    def f(p):
        pa = p - a
        y = pa @ ba
        z = y - l2
        q = pa * l2 - y[:, None] * ba
        x2 = (q * q).sum(-1)
        y2 = y * y * l2
        z2 = z * z * l2
        k = sg * rr * rr * x2
        d3 = (np.sqrt(x2 * a2 * il2) + y * rr) * il2 - r1
        d = np.where(np.sign(y) * a2 * y2 < k, np.sqrt(x2 + y2) * il2 - r1, d3)
        return np.where(np.sign(z) * a2 * z2 > k, np.sqrt(x2 + z2) * il2 - r2, d).astype(F)
    m = max(r1, r2)
    return S(f, np.minimum(a, b) - m, np.maximum(a, b) + m)


def cylinder(a, b, r, rnd=0.0):
    """兩點之間的圓柱 (rnd: 邊緣圓角)"""
    a, b = _v(a), _v(b)
    ba = b - a
    baba = float(ba @ ba)
    r0 = r - rnd

    def f(p):
        pa = p - a
        paba = pa @ ba
        x = _len(pa * baba - paba[:, None] * ba) - r0 * baba
        y = np.abs(paba - baba * 0.5) - baba * 0.5
        x2 = x * x
        y2 = y * y * baba
        d = np.where(np.maximum(x, y) < 0, -np.minimum(x2, y2),
                     np.where(x > 0, x2, 0) + np.where(y > 0, y2, 0))
        return (np.sign(d) * np.sqrt(np.abs(d)) / baba - rnd).astype(F)
    return S(f, np.minimum(a, b) - r, np.maximum(a, b) + r)


def box(c, half, rnd=0.0):
    """軸對齊的圓角方塊 (要斜放就再套 rotate)"""
    c, half = _v(c), _v(half)
    h0 = half - rnd

    def f(p):
        q = np.abs(p - c) - h0
        return _len(np.maximum(q, 0)) + np.minimum(q.max(-1), 0) - rnd
    return S(f, c - half, c + half)


def torus(c, R, r, axis="z"):
    """甜甜圈: 圓環所在平面的法線 = axis"""
    c = _v(c)
    i = "xyz".index(axis)
    j, k = [t for t in range(3) if t != i]

    def f(p):
        q = p - c
        return np.sqrt((np.sqrt(q[:, j] ** 2 + q[:, k] ** 2) - R) ** 2 + q[:, i] ** 2) - r
    e = np.full(3, R + r, F)
    e[i] = r
    return S(f, c - e, c + e)


def star(c, r, thick, rf=0.45, rnd=0.015):
    """五角星, 面向 -Y (在 XZ 平面), 厚度 thick"""
    c = _v(c)
    k1 = np.array([0.809016994375, -0.587785252292], F)
    k2 = np.array([-k1[0], k1[1]], F)
    ba = rf * np.array([-k1[1], k1[0]], F) - np.array([0, 1], F)
    r0 = r - rnd

    def f(p):
        q = p - c
        x, y = np.abs(q[:, 0]), q[:, 2].copy()
        for k in (k1, k2):
            t = 2 * np.maximum(k[0] * x + k[1] * y, 0)
            x, y = x - t * k[0], y - t * k[1]
        x = np.abs(x)
        y = y - r0
        h = np.clip((x * ba[0] + y * ba[1]) / float(ba @ ba), 0, r0)
        d2 = np.sqrt((x - ba[0] * h) ** 2 + (y - ba[1] * h) ** 2) * np.sign(y * ba[0] - x * ba[1])
        w1 = np.abs(q[:, 1]) - (thick / 2 - rnd)
        return (np.minimum(np.maximum(d2, w1), 0) + np.sqrt(np.maximum(d2, 0) ** 2 + np.maximum(w1, 0) ** 2)
                - rnd).astype(F)
    e = _v([r, thick / 2, r])
    return S(f, c - e, c + e)


# ---------------------------------------------------------------- 2D 形狀拉伸成實體 (底座形狀、刻字)
def prism(f2, z0, z1, lo2, hi2, rnd=0.0):
    """2D 距離 f2(x, y) (XY 平面) 在 z0~z1 之間拉伸成實體; lo2 / hi2 = 2D 外框。rnd: 上下邊緣圓角"""
    zc, hz = (z0 + z1) / 2, (z1 - z0) / 2 - rnd

    def f(p):
        d = f2(p[:, 0], p[:, 1]) + rnd
        w = np.abs(p[:, 2] - zc) - hz
        return (np.minimum(np.maximum(d, w), 0) + np.sqrt(np.maximum(d, 0) ** 2 + np.maximum(w, 0) ** 2) - rnd).astype(F)
    return S(f, (lo2[0], lo2[1], z0), (hi2[0], hi2[1], z1))


def prism_xz(f2, y0, y1, lo2, hi2, rnd=0.0):
    """2D 距離 f2(x, z) (XZ 平面, 面向前面) 沿 Y 拉厚成實體 (y0~y1)"""
    yc, hy = (y0 + y1) / 2, (y1 - y0) / 2 - rnd

    def f(p):
        d = f2(p[:, 0], p[:, 2]) + rnd
        w = np.abs(p[:, 1] - yc) - hy
        return (np.minimum(np.maximum(d, w), 0) + np.sqrt(np.maximum(d, 0) ** 2 + np.maximum(w, 0) ** 2) - rnd).astype(F)
    return S(f, (lo2[0], y0, lo2[1]), (hi2[0], y1, hi2[1]))


def heart2(cx, cy, size):
    """愛心 (尖端朝 -Y, 也就是朝前面), size = 大約的寬度"""
    k = size / 1.15

    def f(x, y):
        px = np.abs(x - cx) / k
        py = (y - cy) / k + 0.5  # 心形高度 0~1, 中心放在 0.5
        a = np.sqrt((px - 0.25) ** 2 + (py - 0.75) ** 2) - np.sqrt(2) / 4
        m = np.maximum(px + py, 0) * 0.5
        b = np.sqrt(np.minimum(px ** 2 + (py - 1) ** 2, (px - m) ** 2 + (py - m) ** 2)) * np.sign(px - py)
        return np.where(px + py > 1, a, b) * k
    return f, (cx - size * 0.55, cy - size * 0.47), (cx + size * 0.55, cy + size * 0.47)


def star2(cx, cy, r, rf=0.5):
    """五角星 (XY 平面, 一個尖角朝前 -Y), r = 外接圓半徑"""
    k1 = np.array([0.809016994375, -0.587785252292], F)
    k2 = np.array([-k1[0], k1[1]], F)
    ba = rf * np.array([-k1[1], k1[0]], F) - np.array([0, 1], F)

    def f(x, y):
        qx, qy = np.abs(x - cx), -(y - cy)  # 尖角朝 -Y
        for kk in (k1, k2):
            t = 2 * np.maximum(kk[0] * qx + kk[1] * qy, 0)
            qx, qy = qx - t * kk[0], qy - t * kk[1]
        qx = np.abs(qx)
        qy = qy - r
        h = np.clip((qx * ba[0] * r + qy * ba[1] * r) / float(ba @ ba) / (r * r), 0, 1) * r
        return np.sqrt((qx - ba[0] * h) ** 2 + (qy - ba[1] * h) ** 2) * np.sign(qy * ba[0] - qx * ba[1])
    return f, (cx - r, cy - r), (cx + r, cy + r)


def rbox2(cx, cy, hx, hy, rnd):
    """圓角矩形 (XY)"""
    def f(x, y):
        qx, qy = np.abs(x - cx) - (hx - rnd), np.abs(y - cy) - (hy - rnd)
        return np.sqrt(np.maximum(qx, 0) ** 2 + np.maximum(qy, 0) ** 2) + np.minimum(np.maximum(qx, qy), 0) - rnd
    return f, (cx - hx, cy - hy), (cx + hx, cy + hy)


def circle2(cx, cy, r):
    return (lambda x, y: np.sqrt((x - cx) ** 2 + (y - cy) ** 2) - r), (cx - r, cy - r), (cx + r, cy + r)


FONTS = [r"C:\Windows\Fonts\msjhbd.ttc", r"C:\Windows\Fonts\msjh.ttc", r"C:\Windows\Fonts\msyhbd.ttc",
         r"C:\Windows\Fonts\arialbd.ttf", r"C:\Windows\Fonts\arial.ttf"]


def text2(text, cx, cy, height, max_width):
    """文字的 2D 距離場 (XY 平面, 從前面 -Y 往下看是正的): 用字型畫成點陣, 再算有號距離。
    height = 字高, 超過 max_width 就整排縮小。回傳 (f2, lo2, hi2) 或 None (沒有字型 / 空字串)"""
    text = (text or "").strip()
    if not text:
        return None
    from PIL import Image, ImageDraw, ImageFont
    from scipy import ndimage
    px = 96  # 每個字高幾個像素
    font = None
    for fp in FONTS:
        try:
            font = ImageFont.truetype(fp, px)
            break
        except OSError:
            continue
    if font is None:
        return None
    x0, y0, x1, y1 = font.getbbox(text)
    pad = 12
    W, H = x1 - x0 + pad * 2, y1 - y0 + pad * 2
    im = Image.new("L", (W, H), 0)
    ImageDraw.Draw(im).text((pad - x0, pad - y0), text, fill=255, font=font)
    a = np.asarray(im) > 127
    if not a.any():
        return None
    sd = (ndimage.distance_transform_edt(~a) - ndimage.distance_transform_edt(a)).astype(F)  # 外面正、裡面負 (像素)
    scale = height / (y1 - y0)  # 每像素幾單位
    if (x1 - x0) * scale > max_width:
        scale = max_width / (x1 - x0)
    w, h = W * scale, H * scale
    ox, oy = cx - w / 2, cy - h / 2

    def f(x, y):
        col = (x - ox) / scale
        row = (oy + h - y) / scale  # 影像的列往下 = 往 -Y (前面)
        v = ndimage.map_coordinates(sd, [row, col], order=1, mode="constant", cval=float(sd.max()))
        out = (row < 0) | (row > H - 1) | (col < 0) | (col > W - 1)
        v = np.where(out, np.maximum(v, 1.0 / scale), v)
        return (v * scale).astype(F)
    return f, (ox, oy), (ox + w, oy + h)


def halfspace(p0, n):
    """平面的一側 (法線 n 指向的那一側是「裡面」); 沒有外框, 只拿來做交集"""
    p0, n = _v(p0), _v(n) / np.linalg.norm(n)
    return S(lambda p: -((p - p0) @ n), [-BIG] * 3, [BIG] * 3)


def field(f):
    """自訂的距離函式 (沒有外框, 只拿來做交集)"""
    return S(f, [-BIG] * 3, [BIG] * 3)


# ---------------------------------------------------------------- 運算
def smin(a, b, k):
    """平滑的聯集 (k: 融合半徑)"""
    if k <= 0:
        return np.minimum(a, b)
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0, 1)
    return b * (1 - h) + a * h - k * h * (1 - h)


def union(*ss):
    ss = [s for s in ss if s is not None]
    if len(ss) == 1:
        return ss[0]
    return S(lambda p: np.minimum.reduce([s(p) for s in ss]),
             np.min([s.lo for s in ss], 0), np.max([s.hi for s in ss], 0))


def smooth(k, *ss):
    ss = [s for s in ss if s is not None]

    def f(p):
        d = ss[0](p)
        for s in ss[1:]:
            d = smin(d, s(p), k)
        return d
    return S(f, np.min([s.lo for s in ss], 0) - k, np.max([s.hi for s in ss], 0) + k)


def intersect(a, *bs):
    lo, hi = a.lo.copy(), a.hi.copy()
    for b in bs:
        lo, hi = np.maximum(lo, b.lo), np.minimum(hi, b.hi)

    def f(p):
        d = a(p)
        for b in bs:
            d = np.maximum(d, b(p))
        return d
    return S(f, lo, hi)


def subtract(a, b):
    return S(lambda p: np.maximum(a(p), -b(p)), a.lo, a.hi)


def offset(a, r):
    """變胖 (r > 0) 或變瘦"""
    return S(lambda p: a(p) - r, a.lo - max(r, 0), a.hi + max(r, 0))


def rot_matrix(axis, deg):
    axis = np.asarray(axis, float)
    axis = axis / np.linalg.norm(axis)
    t = np.radians(deg)
    x, y, z = axis
    c, s, C = np.cos(t), np.sin(t), 1 - np.cos(t)
    return np.array([[c + x * x * C, x * y * C - z * s, x * z * C + y * s],
                     [y * x * C + z * s, c + y * y * C, y * z * C - x * s],
                     [z * x * C - y * s, z * y * C + x * s, c + z * z * C]])


def rotate(s, axis, deg, center=(0, 0, 0)):
    """把形狀 s 繞著 center 旋轉 (右手定則)"""
    R = rot_matrix(axis, deg)
    c = np.asarray(center, float)
    Rf, cf = R.astype(F), c.astype(F)
    corners = np.array([[x, y, z] for x in (s.lo[0], s.hi[0]) for y in (s.lo[1], s.hi[1])
                        for z in (s.lo[2], s.hi[2])], float)
    rc = (corners - c) @ R.T + c
    return S(lambda p: s((p - cf) @ Rf + cf), rc.min(0), rc.max(0))  # p' = R^T (p - c) + c


# ---------------------------------------------------------------- 第二版: 曲線管、百褶、飾邊
def bezier(p0, p1, p2, p3=None, n=8):
    """二次 (三個控制點) 或三次 (四個控制點) 貝茲曲線上的 n 個點"""
    t = np.linspace(0, 1, n)[:, None]
    p0, p1, p2 = (np.asarray(p, float) for p in (p0, p1, p2))
    if p3 is None:
        return (1 - t) ** 2 * p0 + 2 * (1 - t) * t * p1 + t ** 2 * p2
    p3 = np.asarray(p3, float)
    return (1 - t) ** 3 * p0 + 3 * (1 - t) ** 2 * t * p1 + 3 * (1 - t) * t ** 2 * p2 + t ** 3 * p3


def tube(points, radii, k=0.0):
    """沿著一串點、半徑漸變的管子 (髮束、尾巴、手指)。radii: 每個點的半徑, 或 (起點, 終點) 兩個值"""
    pts = np.asarray(points, float)
    if np.ndim(radii) == 0:
        rs = np.full(len(pts), float(radii))
    elif len(radii) == len(pts):
        rs = np.asarray(radii, float)
    else:
        rs = np.interp(np.linspace(0, 1, len(pts)), np.linspace(0, 1, len(radii)), radii)
    segs = [round_cone(a, b, ra, rb) for a, b, ra, rb in zip(pts, pts[1:], rs, rs[1:])]
    return smooth(k, *segs) if k > 0 else union(*segs)


def align(s, center, direction):
    """把「沿著 +Z 建好」的形狀轉成沿著 direction (繞 center)"""
    d = np.asarray(direction, float)
    d = d / np.linalg.norm(d)
    z = np.array([0.0, 0.0, 1.0])
    axis = np.cross(z, d)
    sn = np.linalg.norm(axis)
    if sn < 1e-6:
        return s if d[2] > 0 else rotate(s, (1, 0, 0), 180, center)
    return rotate(s, axis / sn, np.degrees(np.arctan2(sn, d[2])), center)


def ring(c, direction, R, r):
    """法線朝 direction 的甜甜圈 (袖口、髮圈)"""
    return align(torus(c, R, r, "z"), c, direction)


def pleat(s, n, amp, cx=0.0, cy=0.0):
    """繞著 Z 軸 (cx, cy) 的百褶波浪: 表面往外推 amp*cos(n*角度)"""
    def f(p):
        a = np.arctan2(p[:, 1] - cy, p[:, 0] - cx)
        return s(p) - amp * np.cos(n * a).astype(F)
    return S(f, s.lo - amp, s.hi + amp)


def slab(z0, z1):
    """z0 <= z <= z1 的水平帶 (沒有外框, 只拿來做交集)"""
    return field(lambda p: np.maximum(z0 - p[:, 2], p[:, 2] - z1))


def rim(s, z0, z1, t):
    """形狀 s 表面往外 t 的一圈飾邊, 只留 z0~z1 (領口、袖口、下擺、腰帶)"""
    return intersect(offset(s, t), slab(z0, z1))


def shell(s, t):
    """厚度 t 的殼 (只留表面往內 t 的一層)"""
    return S(lambda p: np.maximum(s(p), -(s(p) + t)), s.lo, s.hi)


# ---------------------------------------------------------------- 體型變形 (整個身體一起拉長 / 變胖)
class BodyWarp:
    """把「標準體型」座標空間變形成指定體型: 高度分段拉伸 (腳、腿、軀幹), 寬度 (X) 和厚度 (Y) 隨高度縮放。
    zk: 標準空間的高度分段點 (z0 < z1 < z2 < z3); sz: 三段各自的拉伸倍數
    wx, wy: (z1 處的倍數, z2 處的倍數), z2 以上在 blend 的距離內漸變回 1 (頭不變形)"""

    def __init__(self, zk, sz, wx, wy, blend=0.08, shift=0.0):
        """shift: 整段往上移 (軀幹用: 腿變長時軀幹整個抬高, 不跟著拉長)"""
        z0, z1, z2 = zk
        self.cz = np.array([-10.0, z0, z1, z2, 10.0])
        w = [-10.0 + shift, z0 + shift, z0 + shift + (z1 - z0) * sz[0], 0, 0]
        w[3] = w[2] + (z2 - z1) * sz[1]
        w[4] = w[3] + (10.0 - z2)
        self.wz = np.array(w)
        self.dz = w[3] - z2  # 頭往上 (下) 移的距離
        self.wk = np.array([-10.0, z0, z2, z2 + blend, 10.0])
        self.wxv = np.array([wx[0], wx[0], wx[1], 1.0, 1.0])
        self.wyv = np.array([wy[0], wy[0], wy[1], 1.0, 1.0])
        self.shift = shift
        scales = [1.0, *sz[:2], *wx, *wy]
        self.k = float(min(scales))  # 距離縮放的保守估計 (外框剔除才安全)
        self.wmin = min(1.0, *wx, *wy)
        self.wmax = max(1.0, *wx, *wy)
        self.identity = all(abs(s - 1) < 1e-6 for s in scales) and abs(shift) < 1e-9

    def to_world(self, p):
        """標準空間的點 -> 變形後的位置"""
        p = np.array(p, float)
        q = p.copy()
        q[..., 2] = np.interp(p[..., 2], self.cz, self.wz)
        q[..., 0] *= np.interp(p[..., 2], self.wk, self.wxv)
        q[..., 1] *= np.interp(p[..., 2], self.wk, self.wyv)
        return q

    def _box(self, lo, hi):
        lo, hi = lo.astype(float).copy(), hi.astype(float).copy()
        z = np.interp([lo[2], hi[2]], self.cz, self.wz)
        for i in (0, 1):
            lo[i] *= self.wmax if lo[i] < 0 else self.wmin
            hi[i] *= self.wmax if hi[i] > 0 else self.wmin
        lo[2], hi[2] = z
        return lo - 1e-3, hi + 1e-3

    def apply(self, s):
        if self.identity:
            return s
        cz, wz, wk, wxv, wyv, k = self.cz, self.wz, self.wk, self.wxv, self.wyv, self.k
        f0 = s.f

        def f(p):
            q = np.empty_like(p)
            qz = np.interp(p[:, 2], wz, cz)
            q[:, 2] = qz
            q[:, 0] = p[:, 0] / np.interp(qz, wk, wxv)
            q[:, 1] = p[:, 1] / np.interp(qz, wk, wyv)
            return f0(q.astype(F)) * F(k)
        lo, hi = self._box(s.lo, s.hi)
        return S(f, lo, hi)

    def lift(self, s):
        """頭部零件: 整個往上平移 (不變形)"""
        if abs(self.dz) < 1e-9:
            return s
        return translate(s, (0, 0, self.dz))


def scale(s, k, center):
    """以 center 為中心等比例放大 k 倍"""
    c = _v(center)
    k = float(k)
    return S(lambda p: s((p - c) / k + c) * k, c + (s.lo - c) * k, c + (s.hi - c) * k)


def translate(s, d):
    d = _v(d)
    f0 = s.f
    return S(lambda p: f0(p - d), s.lo + d, s.hi + d)
