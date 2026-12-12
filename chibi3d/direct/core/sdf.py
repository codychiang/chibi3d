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


def translate(s, d):
    d = _v(d)
    f0 = s.f
    return S(lambda p: f0(p - d), s.lo + d, s.hi + d)
