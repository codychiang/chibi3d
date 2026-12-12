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
        self.ears()
        self.horns()
        self.piece, self.zone = "figure", "body"
        if self.form not in ("fish", "snake"):
            self.shifted(self.tail, self.tail_root - V(0, 0.17, 0.28))
        self.piece, self.zone = ("hat" if "hat" in self.split else head_piece), "head"
        self.hat()
        self.zone = "body"
        # 手上拿的東西跟著右手 (拆手時一起拆下來)
        if biped:
            self.piece = "arm_r" if "arms" in self.split else "figure"
            self.hold()
        for e in self.sp.get("extras") or []:
            on_head = e in ("glasses", "eyepatch") or (e == "bow" and (not biped or (
                self.sp["hat"]["type"] == "none" and self.sp["hair"]["style"] != "none")))
            self.piece, self.zone = (head_piece, "head") if on_head else ("figure", "body")
            fn = getattr(self, "x_" + e, None)
            if fn:
                self.shifted(fn, self.back_off if e in ("backpack", "wings_angel", "wings_devil", "cape") else V(0, 0, 0))
        self.piece, self.zone = "figure", "body"
        self.apply_build()
        if self.sp.get("base"):
            self.piece, self.zone = ("base" if "base" in self.split else "figure"), "fixed"
            self.base()
            self.piece, self.zone = "figure", "body"
        self.connectors()
        return self.parts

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
