"""
零件庫 (第二版): 角色規格 (spec) -> 一組 SDF 零件 (Part)。

  base.py     Part、顏色工具、座標系統 (頭部表面 hp()、臉部正面 fp()、軀幹正面 chest())
  face.py     頭形 (臉頰肉)、分層動漫大眼、眉毛、鼻子、嘴巴、腮紅、嘴套
  hair.py     頭髮: 薄殼 + 一束一束的髮束 (瀏海、鬢角、後髮、呆毛)、馬尾 / 雙馬尾 / 包包頭
  body.py     梨形軀幹、手臂、連指手套手、腿、有鞋底的鞋、人魚尾
  clothes.py  各種衣服的飾邊、釦子、百褶、花紋, 披風
  animal.py   耳朵 (內凹)、毛、尾巴、角、斑紋
  props.py    帽子、手持物、配件、底座
  forms.py    身形 (站立 / 坐姿 / 四腳 / 鳥 / 圓滾滾 / 魚 / 蛇) 與體型變形 (胖瘦高矮)
"""
from .animal import AnimalMixin
from .base import SMOOTH, Base, Part, shade  # noqa: F401
from .body import BodyMixin
from .clothes import ClothesMixin
from .face import FaceMixin
from .forms import FLAT, FormMixin
from .hair import HairMixin
from .props import PropsMixin

import numpy as np  # noqa: E402

from .base import V  # noqa: E402

BLEND = SMOOTH["blob"]


class Chibi(Base, FaceMixin, HairMixin, BodyMixin, ClothesMixin, AnimalMixin, PropsMixin, FormMixin):
    def __init__(self, spec):
        self.setup(spec)

    def shifted(self, fn, off):
        """呼叫 fn() 加零件, 再把這些零件整個平移 off (尾巴、背包、翅膀依身形換位置)"""
        from sdf import translate
        n0 = len(self.parts)
        fn()
        if np.linalg.norm(off) > 1e-9:
            for p in self.parts[n0:]:
                p.s = translate(p.s, off)

    def build(self):
        biped = self.form == "biped"
        head_piece = "head" if "head" in self.split and self.form not in ("round", "fish") else "figure"
        self.outfit_colors()
        self.piece, self.zone = head_piece, "head"
        self.head()
        self.piece, self.zone = "figure", "body"
        if biped:
            self.body()
            self.outfit()
            self.arms()
            self.legs()
        else:
            self.form_body()
        self.piece, self.zone = head_piece, "head"
        self.face()
        self.hair()
        self.tw = "ears"
        self.ears()
        self.tw = "horn"
        self.horns()
        self.tw = None
        self.piece, self.zone = "figure", "body"
        if self.form not in ("fish", "snake"):
            self.tw = "tail"
            self.shifted(self.tail, self.tail_root - V(0, 0.17, 0.28))
        self.piece, self.zone = ("hat" if "hat" in self.split else head_piece), "head"
        self.tw = "hat"
        self.hat()
        self.tw = None
        self.zone = "body"
        # 手上拿的東西跟著右手 (拆手時一起拆下來)
        if biped:
            self.piece = "arm_r" if "arms" in self.split else "figure"
            self.tw = "hold"
            self.hold()
            self.tw = None
        for e in self.sp.get("extras") or []:
            on_head = e in ("glasses", "eyepatch") or (e == "bow" and (not biped or (
                self.sp["hat"]["type"] == "none" and self.sp["hair"]["style"] != "none")))
            self.piece, self.zone = (head_piece, "head") if on_head else ("figure", "body")
            fn = getattr(self, "x_" + e, None)
            if fn:
                self.tw = "extras" if e in ("backpack", "wings_angel", "wings_devil") else None
                self.shifted(fn, self.back_off if e in ("backpack", "wings_angel", "wings_devil", "cape") else V(0, 0, 0))
                self.tw = None
        self.piece, self.zone = "figure", "body"
        self.apply_tweak()
        self.apply_build()
        if self.sp.get("base"):
            self.piece, self.zone = ("base" if "base" in self.split else "figure"), "fixed"
            self.base()
            self.piece, self.zone = "figure", "body"
        self.custom_shapes()
        if self.sp.get("keyring"):  # 頭頂的鑰匙圈掛環 (拆頭 / 帽子時跟著那一件)
            hat_on = self.sp.get("hat", {}).get("type", "none") != "none"
            self.piece, self.zone = ("hat" if "hat" in self.split and hat_on else head_piece), "fixed"
            self.keyring()
            self.piece, self.zone = "figure", "body"
        self.connectors()
        return self.parts

    TWEAK_TARGET = {"ears": "head", "horn": "head", "hat": "head", "tail": "body", "hold": "body", "extras": "body"}

    def apply_tweak(self):
        """造型編輯的「部位大小」: 每組零件 (再分左 / 中 / 右) 以「最靠近頭或身體中心的那一點」為中心縮放, 根部不會脫離"""
        from sdf import scale
        tw = self.sp.get("tweak") or {}
        body_c = V(0, 0, 0.45)
        for g, k in tw.items():
            try:
                k = float(k)
            except (TypeError, ValueError):
                continue
            if abs(k - 1) < 0.01 or g not in self.TWEAK_TARGET:
                continue
            target = self.HC if self.TWEAK_TARGET[g] == "head" else body_c
            ps = [p for p in self.parts if p.tw == g]
            sides = {}
            for p in ps:
                side = 0 if p.s.lo[0] < -0.02 < 0.02 < p.s.hi[0] else (1 if (p.s.lo[0] + p.s.hi[0]) > 0 else -1)
                sides.setdefault(side, []).append(p)
            for side, grp in sides.items():
                lo = np.min([p.s.lo for p in grp], 0)
                hi = np.max([p.s.hi for p in grp], 0)
                a = np.clip(target, lo, hi)  # 根部: 外框裡最靠近頭 / 身體中心的那一點
                for p in grp:
                    p.s = scale(p.s, k, a)

    def custom_shapes(self):
        """造型編輯自己加的形狀 (spec["shapes"]): 加上 (可以和身體平滑融合) 或挖掉; 座標是捏塑單位 (Z 朝上, 角色面向 -Y)"""
        from sdf import (box, capsule, cylinder, ellipsoid, heart2, prism_xz, rotate, round_cone, star, torus,
                         S as _S, halfspace, intersect, smooth, sphere, subtract, text2, union)
        for i, sh in enumerate(self.sp.get("shapes") or []):
            c = V(*sh["pos"])
            r = float(sh["size"])
            sx, sy, sz = (float(v) for v in sh.get("stretch", (1, 1, 1)))
            t = sh["type"]
            if t == "sphere":
                s = ellipsoid(c, V(r * sx, r * sy, r * sz))
            elif t == "box":
                s = box(c, V(r * sx, r * sy, r * sz), min(r * min(sx, sy, sz) * 0.25, r * 0.4))
            elif t == "cylinder":
                s = cylinder(c - V(0, 0, r * sz), c + V(0, 0, r * sz), r * sx, r * 0.1)
            elif t == "cone":  # 平底圓錐 (圓錐的圓角球底切平)
                s = intersect(round_cone(c - V(0, 0, r * sz), c + V(0, 0, r * sz), r * sx, r * 0.1),
                              halfspace(c - V(0, 0, r * sz), (0, 0, 1)))
            elif t == "capsule":
                s = capsule(c - V(0, 0, r * sz), c + V(0, 0, r * sz), r * sx * 0.6)
            elif t == "torus":
                s = torus(c, r * sx, r * 0.32 * sz, "z")
            elif t == "star":
                s = star(c, r * sx, r * 0.5 * sy)
            elif t == "heart":
                f2, lo2, hi2 = heart2(float(c[0]), float(c[2]), r * 2 * sx)  # 第二個座標當 Z: 尖端朝下
                hy = r * 0.4 * sy
                s = prism_xz(f2, float(c[1]) - hy, float(c[1]) + hy, lo2, hi2, hy * 0.3)
            elif t == "hemisphere":  # 平的一面朝下
                s = intersect(ellipsoid(c, V(r * sx, r * sy, r * sz)), halfspace(c, (0, 0, 1)))
            elif t == "pyramid":  # 四角錐: 底面 2r × 2r, 高 2r
                hx, hy, hz = r * sx, r * sy, r * sz
                planes = [(np.array((0, 0, -1), float), c - V(0, 0, hz))]
                for nx, ny in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    n = np.array([nx * 2 * hz, ny * 2 * hz, (hx if nx else hy)], float)
                    planes.append((n / np.linalg.norm(n), c + V(nx * hx, ny * hy, -hz)))
                s = _S(lambda p, pl=planes: np.max([(p - o.astype(np.float32)) @ n.astype(np.float32) for n, o in pl], axis=0),
                       c - V(hx, hy, hz), c + V(hx, hy, hz))
            elif t == "wedge":  # 三角柱: 三角形在 XZ (面向前面), 沿 Y 拉厚
                hx, hz, hy = r * sx, r * sz, r * 0.5 * sy
                cx, cz = float(c[0]), float(c[2])

                def tri(x, z, hx=hx, hz=hz, cx=cx, cz=cz):
                    k = 2 * hz / hx
                    a = (np.abs(x - cx) * k + (z - cz) - hz) / np.sqrt(k * k + 1)  # 兩個斜邊
                    return np.maximum(a, cz - hz - z)  # 底邊
                s = prism_xz(tri, float(c[1]) - hy, float(c[1]) + hy, (cx - hx, cz - hz), (cx + hx, cz + hz))
            elif t == "diamond":  # 八面體
                hx, hy, hz = r * sx, r * sy, r * sz * 1.3
                s = _S(lambda p, c=c, h=np.array([hx, hy, hz], np.float32):
                       (np.abs((p - c) / h).sum(-1) - 1) * float(h.min()) * 0.577, c - V(hx, hy, hz), c + V(hx, hy, hz))
            elif t == "drop":  # 水滴: 圓的在下、尖的朝上
                s = round_cone(c - V(0, 0, r * 0.3 * sz), c + V(0, 0, r * 1.3 * sz), r * sx, r * 0.04)
            elif t == "moon":  # 月亮: 圓扣掉一個偏移的圓 (XZ, 面向前面)
                R, cx, cz = r * sx, float(c[0]), float(c[2])
                hy = r * 0.35 * sy

                def moon(x, z, R=R, cx=cx, cz=cz):
                    a = np.sqrt((x - cx) ** 2 + (z - cz) ** 2) - R
                    b = np.sqrt((x - cx - R * 0.55) ** 2 + (z - cz - R * 0.25) ** 2) - R * 0.85
                    return np.maximum(a, -b)
                s = prism_xz(moon, float(c[1]) - hy, float(c[1]) + hy, (cx - R, cz - R), (cx + R, cz + R), hy * 0.3)
            elif t == "text":  # 立體文字 (XZ, 面向前面)
                tx = text2(sh.get("text") or "Hi", float(c[0]), float(c[2]), r * 1.6 * sz, r * 10 * sx)
                if not tx:
                    continue
                hy = r * 0.3 * sy
                s = prism_xz(tx[0], float(c[1]) - hy, float(c[1]) + hy, tx[1], tx[2])
            elif t == "cloud":  # 雲朵: 幾顆球平滑融合 (XZ 平面)
                k = r * 0.25
                balls = [(0, 0, 0.55), (-0.55, -0.12, 0.42), (0.55, -0.12, 0.42), (-0.25, 0.25, 0.45), (0.28, 0.22, 0.4)]
                s = smooth(k, *[ellipsoid(c + V(dx * r * sx, 0, dz * r * sz), V(rr * r * sx, rr * r * 0.7 * sy, rr * r * sz))
                                for dx, dz, rr in balls])
            elif t == "flower":  # 花: 五片花瓣 + 花心 (面向前面)
                pet = [ellipsoid(c + V(np.cos(a) * r * 0.55 * sx, 0, np.sin(a) * r * 0.55 * sz),
                                 V(r * 0.42 * sx, r * 0.18 * sy, r * 0.42 * sz)) for a in np.linspace(np.pi / 2, np.pi / 2 + 2 * np.pi, 5, endpoint=False)]
                s = union(*pet, ellipsoid(c - V(0, r * 0.05, 0), V(r * 0.3 * sx, r * 0.24 * sy, r * 0.3 * sz)))
            elif t == "bone":  # 骨頭: 左右方向
                L = r * sx
                s = smooth(r * 0.1, capsule(c - V(L, 0, 0), c + V(L, 0, 0), r * 0.22 * sz),
                           *[sphere(c + V(ex * L, 0, ez * r * 0.25 * sz), r * 0.3 * sz) for ex in (-1, 1) for ez in (-1, 1)])
            elif t == "bow":  # 蝴蝶結: 兩個三角翅膀 + 中間結 (面向前面)
                wing = lambda d: ellipsoid(c + V(d * r * 0.55 * sx, 0, 0), V(r * 0.55 * sx, r * 0.2 * sy, r * 0.4 * sz))
                s = smooth(r * 0.08, wing(-1), wing(1), sphere(c, r * 0.24 * min(sx, sz)))
            else:
                continue
            for axis, key in (((1, 0, 0), 0), ((0, 1, 0), 1), ((0, 0, 1), 2)):
                deg = float((sh.get("rot") or (0, 0, 0))[key])
                if abs(deg) > 0.01:
                    s = rotate(s, axis, deg, c)
            col = sh.get("color") or "#F48FB1"
            if sh.get("op") == "cut":
                self.add(f"custom_cut_{i}", s, col, "cut")
                from sdf import offset
                self.add(f"custom_cut_{i}_wall", offset(s, 0.006), col, "decal")  # 挖出來的洞壁上色
            else:
                self.add(f"custom_{i}", s, col, "blob" if sh.get("blend") else "hard")

    def connectors(self):
        """可拆件之間的卡榫: (公頭所在的件, 母孔所在的件, 起點 a, 終點 b, 半徑)。
        公頭是一根圓柱 (a -> b), 母孔是同一根圓柱加上間隙, 再往 b 那頭多挖一點, 才插得到底。"""
        from .base import unit
        J = self.joints = []
        W = self.to_world
        pieces = {p.piece for p in self.parts}
        if "head" in pieces and self.neck_joint is not None:
            a, b = self.neck_joint
            J.append(("figure", "head", W(a), W(b, "head"), 0.042))
        for side, s, e in getattr(self, "arm_joints", []):
            if f"arm_{side}" in pieces:
                s, e = W(s), W(e)
                n = unit(e - s)
                J.append(("figure", f"arm_{side}", s - n * 0.05, s + n * 0.085, 0.028))
        legs_split = self.sp["legs"] != "mermaid"
        for sx, side in ((1, "r"), (-1, "l")):
            if legs_split and f"leg_{side}" in pieces:
                J.append(("figure", f"leg_{side}", W(V(sx * 0.105, -0.01, 0.22), "legs"), W(V(sx * 0.11, -0.025, 0.09), "legs"),
                          0.03))
        if "base" in pieces:
            fz = self.floor_z
            if self.feet is not None:
                spots = [("figure", W(p, "legs")) for p in self.feet]
            elif self.sp["legs"] == "mermaid":
                spots = [("figure", V(0.12, -0.12, 0))]
            else:
                spots = [((f"leg_{side}" if f"leg_{side}" in pieces else "figure"), W(V(sx * 0.11, -0.035, 0), "legs"))
                         for sx, side in ((1, "r"), (-1, "l"))]
            r = 0.04 if self.feet is None and self.sp["legs"] != "mermaid" else 0.028
            for male, p in spots:
                p = V(p[0], p[1], 0)
                J.append((male, "base", p + V(0, 0, fz + 0.04), p + V(0, 0, fz - 0.07), r))
        return J


def build(spec):
    """spec -> [Part]"""
    return Chibi(spec).build()


def build_full(spec):
    """spec -> (零件清單, 卡榫清單)"""
    c = Chibi(spec)
    return c.build(), c.joints
