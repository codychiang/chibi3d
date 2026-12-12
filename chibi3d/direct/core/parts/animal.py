"""耳朵 (內側凹進去 + 上色)、頭頂一撮毛、臉頰毛、尾巴 (曲線管)、角、斑紋。"""
import numpy as np

from sdf import (bezier, capsule, ellipsoid, field, intersect, rotate, round_cone, sphere, subtract, tube, union)

from .base import DARK, GOLD, WHITE, V, shade, unit


class AnimalMixin:
    def ears(self):
        t, hs = self.sp["ears"], self.hs
        if t == "none" or (self.otype == "onesie" and not self.animal):
            return
        col = self.sp.get("ears_color") or (self.skin if self.animal or t == "elf" else self.sp["hair"]["color"])
        inner = "#F8BBD0" if not self.sp.get("ears_color") else shade(col, 0.4)
        for s in (-1, 1):
            if t in ("cat", "fox"):
                big = t == "fox"
                p, n = self.hp(s * 52, 50, -0.04)
                d = unit(n + V(0, 0, 0.75))
                L = (0.3 if big else 0.24) * hs
                tip = p + d * L
                outer = round_cone(p, tip, (0.16 if big else 0.14) * hs, 0.022 * hs)
                fwd = V(0, -0.06, 0) * hs
                hole = round_cone(p + d * 0.08 * hs + fwd, tip - d * 0.07 * hs + fwd * 0.6, 0.085 * hs, 0.012 * hs)
                self.add("ear", subtract(outer, hole), col)
                self.add("ear_in", round_cone(p + d * 0.07 * hs + fwd, tip - d * 0.05 * hs + fwd, 0.1 * hs, 0.02 * hs),
                         inner, "decal", only=("ear",))
                if big:
                    self.add("ear_tip", sphere(tip, 0.06 * hs), DARK if col != DARK else WHITE, "decal", only=("ear",))
            elif t == "bunny":
                p, n = self.hp(s * 22, 66, -0.03)
                pts = bezier(p, p + V(s * 0.06, 0.02, 0.25) * hs, p + V(s * 0.16, 0.06, 0.48) * hs, n=8)
                self.add("ear", tube(pts, (0.07 * hs, 0.095 * hs, 0.06 * hs)), col)
                fwd = V(0, -0.07, 0) * hs
                self.add("ear_in", tube(pts[1:-1] + fwd, (0.045 * hs, 0.06 * hs, 0.03 * hs)), inner, "decal", only=("ear",))
            elif t == "bear":
                p, _ = self.hp(s * 52, 48, 0.035)
                self.add("ear", sphere(p, 0.125 * hs), col)
                self.add("ear_in", sphere(p + V(0, -0.1, -0.01) * hs, 0.075 * hs), inner, "decal", only=("ear",))
            elif t == "mouse":
                p, _ = self.hp(s * 60, 42, 0.05)
                self.add("ear", rotate(ellipsoid(p, V(0.18, 0.07, 0.18) * hs), (0, 0, 1), s * 25, p), col)
                self.add("ear_in", rotate(ellipsoid(p + V(0, -0.06, 0) * hs, V(0.12, 0.06, 0.12) * hs), (0, 0, 1), s * 25, p),
                         inner, "decal", only=("ear",))
            elif t == "dog":
                p, _ = self.hp(s * 80, 18, 0.05)
                pts = bezier(p, p + V(s * 0.1, 0, -0.05) * hs, p + V(s * 0.1, -0.02, -0.25) * hs, n=7)
                self.add("ear", tube(pts, (0.1 * hs, 0.12 * hs, 0.08 * hs)), shade(col, -0.18))
            elif t == "elf":
                p, _ = self.hp(s * 88, 0, -0.04)
                self.add("ear", round_cone(p, p + V(s * 0.28, 0.06, 0.14) * hs, 0.075 * hs, 0.014 * hs), col)
        if self.animal:
            self.fur_details(col)

    def fur_details(self, col):
        hs = self.hs
        if self.sp["hat"]["type"] == "none" and self.sp["hair"]["style"] == "none":  # 頭頂一撮毛
            for az in (-14, 0, 14):
                p, n = self.hp(az, 72, -0.01)
                self.add("head", tube(bezier(p, p + n * 0.08 * hs + V(0, -0.02, 0.04) * hs,
                                             p + n * 0.1 * hs + V(az * 0.002, -0.08, 0.0) * hs, n=6),
                                      (0.045 * hs, 0.01 * hs)), self.skin, "blob")
        if self.sp.get("ears") in ("cat", "fox") or self.sp.get("tail") == "fox":  # 臉頰毛
            for sx in (-1, 1):
                for dz in (0.0, -0.07):
                    p = self.HC + V(sx * 0.42, -0.12, -0.2 + dz) * hs
                    self.add("head", round_cone(p, p + V(sx * 0.12, -0.02, -0.03) * hs, 0.06 * hs, 0.012 * hs), self.skin,
                             "blob")
        if self.sp.get("subject") in ("小老虎",):  # 老虎斑紋
            def stripes(p):
                return (0.72 - np.sin(p[:, 2] * 32 + np.abs(p[:, 0]) * 6)).astype(np.float32) + \
                    np.maximum(0.12 - np.abs(p[:, 0]), 0) * 20
            self.add("stripe", intersect(ellipsoid((0, 0.2, 0.8), (1.0, 1.1, 1.1)), field(stripes)), DARK, "decal",
                     only=("head", "torso", "tail", "arm_r", "arm_l", "leg", "neck"))

    def horns(self):
        t, hs = self.sp.get("horn", "none"), self.hs
        if t == "unicorn":
            p, _ = self.hp(0, 52, -0.03)
            pts = [p + V(0, -0.025 * i, 0.08 * i) * hs for i in range(5)]
            self.add("horn", tube(pts, (0.06 * hs, 0.012 * hs)), GOLD)
            for i in range(3):  # 螺旋紋
                self.add("horn_line", rotate(ellipsoid(p + V(0, -0.02 - 0.025 * i, 0.07 + 0.075 * i) * hs,
                                                       V(0.08, 0.08, 0.008) * hs), (1, 0, 0), 20, p),
                         shade(GOLD, -0.25), "decal", only=("horn",))
        elif t in ("devil", "dragon"):
            for s in (-1, 1):
                p, n = self.hp(s * 30, 60, -0.02)
                if t == "devil":
                    pts = bezier(p, p + n * 0.1 * hs + V(s * 0.04, 0, 0.03) * hs, p + V(s * 0.04, -0.06, 0.2) * hs, n=7)
                    col = "#8E1B2C"
                else:
                    pts = bezier(p, p + V(s * 0.06, 0.08, 0.12) * hs, p + V(s * 0.08, 0.22, 0.14) * hs, n=7)
                    col = "#EED9B6"
                self.add("horn", tube(pts, (0.055 * hs, 0.012 * hs)), col)
        elif t == "antenna":
            p, _ = self.hp(0, 80, -0.02)
            self.add("antenna", capsule(p, p + V(0, 0, 0.17) * hs, 0.02), "#9E9E9E")
            self.add("antenna_tip", sphere(p + V(0, 0, 0.19) * hs, 0.045 * hs), "#E53935")

    def tail(self):
        t = self.sp.get("tail", "none")
        col = self.skin
        if t == "cat":
            pts = bezier(V(0, 0.17, 0.28), V(0.02, 0.45, 0.22), V(0.14, 0.42, 0.55), V(0.06, 0.32, 0.68), n=10)
            self.add("tail", tube(pts, (0.045, 0.04, 0.035)), col)
            self.add("tail_tip", sphere(pts[-1], 0.06), shade(col, -0.25) if self.sp.get("subject") != "小老虎" else DARK,
                     "decal", only=("tail",))
        elif t == "fox":
            pts = bezier(V(0, 0.17, 0.26), V(0.05, 0.42, 0.22), V(0.12, 0.45, 0.48), V(0.06, 0.36, 0.64), n=10)
            self.add("tail", tube(pts, (0.05, 0.13, 0.12, 0.03)), col)
            self.add("tail_tip", sphere(pts[-1], 0.1), WHITE, "decal", only=("tail",))
        elif t == "puff":
            self.add("tail", sphere((0, 0.22, 0.27), 0.08), shade(col, 0.35))
        elif t == "dino":
            pts = bezier(V(0, 0.12, 0.3), V(0, 0.32, 0.22), V(0.04, 0.46, 0.08), V(0.1, 0.55, 0.05), n=10)
            self.add("tail", tube(pts, (0.15, 0.1, 0.06, 0.03)), col, "blob")
            for i in range(4):  # 背上的小刺
                p = pts[2 + i * 2] + V(0, 0, 0.1 - 0.02 * i)
                self.add("spike", round_cone(p - V(0, 0, 0.05), p + V(0, 0.02, 0.04), 0.04, 0.008), shade(col, -0.25))
        elif t == "devil":
            pts = bezier(V(0, 0.18, 0.28), V(0.1, 0.38, 0.12), V(0.18, 0.44, 0.38), V(0.14, 0.42, 0.48), n=9)
            self.add("tail", tube(pts, 0.024), "#8E1B2C")
            tip = pts[-1] + V(0, 0, 0.04)
            self.add("tail_tip", rotate(ellipsoid(tip, (0.055, 0.022, 0.07)), (0, 0, 1), 0, tip), "#8E1B2C")
