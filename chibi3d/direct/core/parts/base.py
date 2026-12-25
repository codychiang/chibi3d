"""
零件庫的共用部分: Part、顏色工具、Chibi 的座標系統 (頭的中心、臉部表面上的點)。

座標 (單位任意, 最後縮放成指定高度): Z 朝上, 地面 z = 0, 角色面向 -Y。
Q 版比例: 不含帽子約 1.5 高, 頭約佔一半, 身體短圓、手腳短短的。

零件組別:
  blob   身體 (頭、臉頰、脖子、軀幹、手腳): 平滑聯集融成一體
  hair   頭髮 (殼 + 一束一束): 彼此小幅平滑融合
  hard   其他 (衣服飾邊、帽子、配件…): 一般聯集
  decal  只上色、不改形狀: 落在這個體積裡的表面改成它的顏色 (only = 只蓋過哪些零件)
"""
import numpy as np

SMOOTH = {"blob": 0.035, "hair": 0.018}  # 各平滑組的融合半徑
DARK = "#2A2A2A"
WHITE = "#F5F5F5"
BLUSH = "#F49AB0"
MOUTH = "#9C2F3A"
TONGUE = "#F27C8C"
GOLD = "#E3B341"


class Part:
    """piece: 屬於哪一個可拆件 (figure 公仔本體 / base 底座 / hat 帽子)"""
    __slots__ = ("name", "s", "color", "group", "bias", "only", "piece", "zone", "tw")

    def __init__(self, name, s, color, group="hard", bias=0.0, only=None, piece="figure", zone="body"):
        self.name, self.s, self.color, self.group, self.bias, self.only = name, s, color, group, bias, only
        self.piece = piece
        self.zone = zone  # body: 跟著體型變形 / head: 整個平移 / fixed: 不動 (底座)
        self.tw = None  # 「部位大小」的分組 (ears / tail / horn / hat / hold / extras), 造型編輯用


# 體型: (腿長, 軀幹長, 寬 (下, 上), 厚 (下, 上), 手臂長)
BUILDS = {
    "standard": ((1.0, 1.0), (1.0, 1.0), (1.0, 1.0), 1.0),
    "chubby": ((0.8, 0.92), (1.24, 1.1), (1.2, 1.08), 0.9),
    "slim": ((1.3, 1.12), (0.84, 0.88), (0.86, 0.88), 1.12),
    "tall": ((1.75, 1.3), (0.94, 0.96), (0.94, 0.96), 1.3),
    "tiny": ((0.62, 0.8), (1.04, 1.0), (1.04, 1.0), 0.82),
    "buff": ((1.05, 1.08), (1.02, 1.32), (1.0, 1.14), 1.12),
}
# 頭形: 頭的 (寬, 深, 高) 倍數
HEAD_SHAPES = {"round": (1.0, 1.0, 1.0), "egg": (0.9, 0.95, 1.14), "wide": (1.16, 1.02, 0.86)}


def rgb(h):
    return np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)], float)


def shade(h, f):
    """變亮 (f > 0) 或變暗 (f < 0)"""
    c = rgb(h)
    c = c + (255 - c) * f if f > 0 else c * (1 + f)
    return "#%02X%02X%02X" % tuple(int(x) for x in np.clip(c, 0, 255))


def luminance(h):
    r, g, b = rgb(h) / 255
    return 0.299 * r + 0.587 * g + 0.114 * b


def unit(v):
    v = np.asarray(v, float)
    return v / np.linalg.norm(v)


V = lambda *a: np.array(a, float)  # noqa: E731


class Base:
    """座標系統與共用工具 (各部位的 mixin 都繼承它)"""

    def setup(self, spec):
        self.sp = spec
        self.parts = []
        self.piece = "figure"  # 接下來加的零件屬於哪個可拆件
        self.zone = "body"  # 接下來加的零件怎麼跟著體型變形
        self.split = set(spec.get("_split") or [])  # 要拆開的件 (sculpt.py 傳進來)
        self.floor_z = 0.035 if ("base" in self.split and spec.get("base")) else 0.0  # 公仔底面 (拆底座時墊高到底座頂)
        hs = float(spec.get("head", 1.0))
        self.hs = hs
        self.animal = spec["kind"] == "animal"
        self.form = spec.get("form", "biped") if self.animal else "biped"
        self.hsh = V(*HEAD_SHAPES.get(spec.get("head_shape"), HEAD_SHAPES["round"]))
        self.build_kind = spec.get("build", "standard")
        self.HR = V(0.52, 0.47, 0.46) * hs * self.hsh  # 頭的半徑 (寬, 深, 高)
        self.HC = V(0.0, 0.0, 0.66 + 0.44 * hs)  # 頭的中心
        self.form_setup()  # 依身形調整頭的位置、身體的地標 (forms.py)
        self.skin = spec["skin"]
        o = spec["outfit"]
        self.otype, self.ocol, self.acc = o["type"], o["color"], o["accent"]
        self.pattern = o.get("pattern", "none")
        self.bare = self.animal and (spec.get("belly") or self.form != "biped")
        if self.bare:
            self.otype, self.ocol = "plain", self.skin
        self.front = []  # 臉部前方的曲面 (橢球), 五官貼在最前面那一層
        self.girl = spec.get("subject") in ("女孩", "公主", "小魔女", "魔法少女", "美人魚", "小精靈") or \
            spec["hair"]["style"] in ("twin_tails", "long", "double_bun", "ponytail")
        self.outline = DARK if luminance(self.skin) > 0.35 else "#111111"

    def add(self, name, s, color, group="hard", bias=0.0, only=None):
        if s is not None:
            p = Part(name, s, color, group, bias, only, self.piece, self.zone)
            p.tw = getattr(self, "tw", None)
            self.parts.append(p)

    # ---------- 頭部座標
    def hp(self, az, el, out=0.0):
        """頭部表面上的點: az = 方位角 (0 = 正前方, 正值往 +X), el = 仰角; out = 沿法線往外推"""
        a, e = np.radians(az), np.radians(el)
        d = V(np.sin(a) * np.cos(e), -np.cos(a) * np.cos(e), np.sin(e))
        p = self.HC + self.HR * d
        n = unit(d / self.HR)
        return p + n * out, n

    def fp(self, x, z, inset=0.0):
        """臉部正面 (x, z) 處的表面點 (考慮臉頰、嘴套等凸出物), inset > 0 往裡面縮"""
        y = 0.0
        for c, r in self.front:
            t = 1 - ((x - c[0]) / r[0]) ** 2 - ((z - c[2]) / r[2]) ** 2
            if t > 0:
                y = min(y, c[1] - r[1] * np.sqrt(t))
        return V(x, y + inset, z)

    def fpts(self, xz, inset=0.0):
        return [self.fp(x, z, inset) for x, z in xz]

    # ---------- 身體座標
    def torso_r(self, z):
        """軀幹在高度 z 的大約半徑 (給釦子、口袋找表面用)"""
        z0, z1, r0, r1 = 0.28, 0.56, 0.215, 0.15
        t = np.clip((z - z0) / (z1 - z0), 0, 1)
        return r0 + (r1 - r0) * t

    def chest(self, x, z, out=0.0):
        """軀幹正面 (x, z) 的表面點"""
        r = self.torso_r(z)
        y = -np.sqrt(max(r * r - x * x, 1e-6))
        return V(x, y - out, z)
