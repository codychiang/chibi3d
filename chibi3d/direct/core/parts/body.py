"""身體: 梨形軀幹、脖子、上臂 / 前臂 / 連指手套手 (有大拇指)、短腿、有鞋底的鞋子、人魚尾巴。"""
import numpy as np

from sdf import align, capsule, ellipsoid, intersect, offset, ring, rotate, round_cone, slab, sphere, tube, bezier

from .base import V, shade, unit


class BodyMixin:
    def torso_shape(self):
        return round_cone((0, 0, 0.28), (0, 0, 0.56), 0.215, 0.15)

    def body(self):
        self.add("torso", self.torso_shape(), self.ocol, "blob")
        self.add("torso", ellipsoid((0, -0.025, 0.36), (0.205, 0.195, 0.15)), self.ocol, "blob")  # 小肚子
        self.add("neck", capsule((0, 0, 0.54), (0, 0, 0.7), 0.08), self.skin, "blob")
        if self.animal and self.sp.get("belly"):
            self.add("belly", ellipsoid((0, -0.2, 0.39), (0.14, 0.2, 0.15)), shade(self.skin, 0.65), "decal",
                     only=("torso",))

    def arm_targets(self):
        """(肩膀, 手肘, 手) x 2, 依姿勢。+X 那隻手拿東西"""
        pose = self.sp["pose"]
        hold = self.sp["hold"]["type"]
        R = [V(0.18, 0, 0.53), V(0.27, -0.01, 0.43), V(0.3, -0.04, 0.32)]
        L = [V(-0.18, 0, 0.53), V(-0.27, -0.01, 0.43), V(-0.3, -0.04, 0.32)]
        if pose == "wave":
            L = [V(-0.18, 0, 0.53), V(-0.36, -0.02, 0.58), V(-0.55, -0.05, 0.78)]
        elif pose == "peace":
            L = [V(-0.18, 0, 0.53), V(-0.35, -0.08, 0.54), V(-0.44, -0.17, 0.7)]
        elif pose == "hips":
            R = [V(0.18, 0, 0.53), V(0.36, 0.04, 0.43), V(0.21, 0.01, 0.33)]
            L = [V(-0.18, 0, 0.53), V(-0.36, 0.04, 0.43), V(-0.21, 0.01, 0.33)]
        elif pose == "cheer":
            R = [V(0.18, 0, 0.53), V(0.36, 0, 0.6), V(0.54, -0.03, 0.78)]
            L = [V(-0.18, 0, 0.53), V(-0.36, 0, 0.6), V(-0.54, -0.03, 0.78)]
        elif pose == "hug":  # 雙手抱在胸前
            R = [V(0.18, 0, 0.53), V(0.27, -0.12, 0.42), V(0.12, -0.27, 0.42)]
            L = [V(-0.18, 0, 0.53), V(-0.27, -0.12, 0.42), V(-0.12, -0.27, 0.42)]
        if hold != "none" and pose == "hips":  # 拿東西的手不叉腰
            R = [V(0.18, 0, 0.53), V(0.27, -0.01, 0.43), V(0.3, -0.04, 0.32)]
        k = getattr(self, "arm_len", 1.0)  # 體型: 手臂長短 (從肩膀往外縮放)
        if abs(k - 1) > 1e-6 and pose not in ("hug", "hips"):
            R = [R[0], R[0] + (R[1] - R[0]) * k, R[0] + (R[2] - R[0]) * k]
            L = [L[0], L[0] + (L[1] - L[0]) * k, L[0] + (L[2] - L[0]) * k]
        return R, L

    def arms(self):
        R, L = self.arm_targets()
        self.hand = R[2]
        self.hand_l = L[2]
        self.arm_joints = [("r", R[0], R[1]), ("l", L[0], L[1])]  # (邊, 肩膀, 手肘): 拆手時的卡榫位置
        wide = self.otype in ("robe", "kimono")
        for side, (s, e, h) in (("r", R), ("l", L)):
            self.piece = f"arm_{side}" if "arms" in self.split else "figure"
            fore = unit(h - e)
            wrist = h - fore * 0.075
            self.add(f"arm_{side}", capsule(s, e, 0.064), self.sleeve, "blob")
            if wide:  # 寬袖子: 前臂變粗, 袖口往下垂
                self.add(f"arm_{side}", round_cone(e, wrist, 0.066, 0.1), self.sleeve, "blob")
                self.add("sleeve", ellipsoid(wrist - fore * 0.03 + V(0, 0.0, -0.06), (0.09, 0.08, 0.1)), self.sleeve)
            else:
                self.add(f"arm_{side}", capsule(e, wrist, 0.06), self.sleeve, "blob")
                if not self.bare:  # 袖口
                    self.add("cuff", ring(wrist, fore, 0.058, 0.02), self.cuff_color)
            # 連指手套手 + 大拇指
            hc = h + fore * 0.005
            self.add(f"hand_{side}", align(ellipsoid(hc, (0.058, 0.045, 0.072)), hc, fore), self.skin, "blob")
            inward = unit(V(-np.sign(h[0]) if abs(h[0]) > 0.05 else 0, -0.8, 0.2))
            tb = hc - fore * 0.02 + inward * 0.03
            self.add(f"hand_{side}", capsule(tb, tb + inward * 0.04 + fore * 0.03, 0.022), self.skin, "blob")
        self.piece = "arm_l" if "arms" in self.split else "figure"
        if self.sp["pose"] == "peace":
            h = L[2]
            for dx in (-0.025, 0.025):
                self.add("hand_l", tube([h, h + V(dx * 1.6, -0.01, 0.08), h + V(dx * 2.6, -0.015, 0.13)], (0.024, 0.02)),
                         self.skin, "blob")
        self.piece = "figure"

    def legs(self):
        self.zone = "legs"  # 體型變形: 腿單獨拉伸
        try:
            self._legs()
        finally:
            self.zone = "body"

    def _legs(self):
        if self.sp["legs"] == "mermaid":
            c = self.acc
            pts = bezier(V(0, 0, 0.38), V(0, -0.02, 0.2), V(0.05, -0.08, 0.1), V(0.12, -0.12, 0.08), n=8)
            self.add("mtail", tube(pts, (0.2, 0.17, 0.1, 0.05)), c, "blob")
            for sx in (-1, 1):
                fin = ellipsoid((0.12 + sx * 0.1, -0.14, 0.05), (0.12, 0.08, 0.035))
                self.add("fin", rotate(fin, (0, 1, 0), -sx * 20, (0.12, -0.13, 0.06)), shade(c, 0.2))
            for i in range(3):  # 鱗片花紋
                self.add("scale", ellipsoid((0, -0.17, 0.3 - i * 0.07), (0.15, 0.08, 0.018)), shade(c, -0.2), "decal",
                         only=("mtail",))
            return
        sole = shade(self.sp["shoes"], 0.55) if self.sp["shoes"] != "#F5F5F5" else "#9E9E9E"
        for sx in (-1, 1):
            self.piece = ("leg_r" if sx > 0 else "leg_l") if "legs" in self.split else "figure"
            self.add("leg", capsule((sx * 0.1, 0, 0.3), (sx * 0.11, -0.005, 0.1), 0.08), self.legs_color, "blob")
            shoe = ellipsoid((sx * 0.11, -0.035, 0.065), (0.095, 0.13, 0.075))
            self.add("shoe", shoe, self.sp["shoes"])
            self.add("sole", intersect(offset(shoe, 0.012), slab(-1, self.floor_z + 0.03)), sole)
            self.add("shoe_tip", ellipsoid((sx * 0.11, -0.13, 0.085), (0.06, 0.06, 0.04)), shade(self.sp["shoes"], 0.25),
                     "decal", only=("shoe",))
            if self.legs_color != self.skin and self.otype not in ("armor", "spacesuit", "onesie"):
                self.add("ankle", ring(V(sx * 0.11, -0.005, 0.12), (0, 0, 1), 0.075, 0.02), shade(self.legs_color, -0.15))
        self.piece = "figure"
