"""頭形與五官: 臉頰肉、分層的動漫大眼 (眼白 / 虹膜 / 瞳孔 / 反光 / 上眼線)、眉毛、鼻子、嘴巴、腮紅、嘴套。"""
import numpy as np

from sdf import capsule, cylinder, ellipsoid, halfspace, intersect, rotate, round_cone, sphere, tube, union

from .base import BLUSH, DARK, MOUTH, TONGUE, WHITE, V, shade


class FaceMixin:
    def head(self):
        hs, HC, HR = self.hs, self.HC, self.HR
        self.add("head", ellipsoid(HC, HR), self.skin, "blob")
        self.front.append((HC, HR))
        # 臉頰肉: 下半臉往兩側鼓起 (Q 版的包子臉)
        for sx in (-1, 1):
            c = HC + V(sx * 0.2, -0.17, -0.2) * hs * self.hsh
            r = V(0.25, 0.24, 0.21) * hs * self.hsh
            self.add("head", ellipsoid(c, r), self.skin, "blob")
            self.front.append((c, r))

    # ---------- 嘴套 / 鳥嘴 / 豬鼻
    def muzzle(self):
        hs, cz = self.hs, self.HC[2]
        muz = self.sp.get("muzzle", "none")
        self.mouth_z = cz - 0.2 * hs
        self.nose_z = cz - 0.1 * hs
        if muz == "round":
            c = self.fp(0, cz - 0.15 * hs, 0.085 * hs)
            r = V(0.17, 0.11, 0.11) * hs
            self.add("muzzle", ellipsoid(c, r), shade(self.skin, 0.62), "blob")
            self.front.append((c, r))
            self.nose_z = cz - 0.085 * hs
            self.mouth_z = cz - 0.19 * hs
        elif muz == "snout":
            p = self.fp(0, cz - 0.14 * hs, 0.02)
            self.add("snout", cylinder(p, p + V(0, -0.085, 0) * hs, 0.105 * hs, 0.03 * hs), shade(self.skin, -0.06))
            for sx in (-1, 1):
                q = p + V(sx * 0.038, -0.085, 0) * hs
                self.add("nostril", ellipsoid(q, V(0.018, 0.03, 0.03) * hs), "#8E4B5B", "decal", only=("snout",))
            self.mouth_z = cz - 0.25 * hs
        elif muz == "beak":
            p = self.fp(0, cz - 0.12 * hs, 0.05)
            beak = round_cone(p, p + V(0, -0.13, -0.025) * hs, 0.08 * hs, 0.022 * hs)
            self.add("beak", beak, "#FB8C00")
            self.add("beak_line", intersect(ellipsoid(p + V(0, -0.06, -0.012) * hs, V(0.12, 0.12, 0.008) * hs),
                                            beak), "#C25E00", "decal", only=("beak",))

    # ---------- 眼睛
    def eye(self, sx, kind):
        """一隻眼睛。kind: open / happy / closed / sleepy / angry"""
        hs, cz = self.hs, self.HC[2]
        f = self.sp["face"]
        ex, ez = sx * 0.195 * hs, cz - 0.07 * hs
        rx, rz = 0.088 * hs, 0.112 * hs
        ecol = f["eye_color"]
        on = ("head", "eyeball")
        dk = self.outline
        if kind in ("open", "angry", "sleepy"):
            # 微微凸起的眼球
            self.add("eyeball", ellipsoid(self.fp(ex, ez, 0.05 * hs), V(rx + 0.008, 0.054 * hs, rz + 0.008)), self.skin,
                     "blob")

            def dec(name, dx, dz, a, b, col, tilt=0):
                c = self.fp(ex + dx, ez + dz, 0)
                s = ellipsoid(c, V(a, 0.25 * hs, b))
                if tilt:
                    s = rotate(s, (0, 1, 0), tilt, c)
                self.add(name, s, col, "decal", only=on)
            dec("eye_white", 0, 0, rx, rz, WHITE)
            dec("iris", 0, -0.008 * hs, rx * 0.86, rz * 0.84, ecol)
            dec("iris_low", 0, -0.05 * hs, rx * 0.7, rz * 0.4, shade(ecol, 0.35))
            dec("pupil", 0, -0.012 * hs, rx * 0.42, rz * 0.48, dk)
            dec("eye_hl", -sx * 0.028 * hs, 0.04 * hs, 0.03 * hs, 0.034 * hs, WHITE)
            dec("eye_hl", sx * 0.03 * hs, -0.045 * hs, 0.016 * hs, 0.016 * hs, WHITE)
            if f.get("eyes") == "sparkle":
                dec("eye_hl", sx * 0.0, 0.0, 0.012 * hs, 0.012 * hs, WHITE)
            # 上眼線 (浮雕), 女生的眼尾往外翹 (睫毛)
            a0, a1 = (165, 15) if sx > 0 else (15, 165)
            angs = np.radians(np.linspace(a0, a1, 9))
            lid_z = 0.0
            if kind == "sleepy":
                lid_z = -0.045 * hs
                c = self.fp(ex, ez + rz * 0.55, 0)
                self.add("lid", intersect(ellipsoid(c, V(rx * 1.15, 0.25 * hs, rz * 1.05)),
                                          halfspace(c + V(0, 0, -rz * 0.45 + lid_z), (0, 0, 1))), self.skin, "decal",
                         only=on)
            pts = [(ex + np.cos(a) * rx * 1.04, ez + np.sin(a) * rz * (0.55 if kind == "sleepy" else 1.02) + lid_z)
                   for a in angs]
            if kind == "angry":  # 怒眼: 眼線內側往下壓
                pts = [(x, z - (0.035 * hs) * max(0.0, -sx * (x - ex) / rx)) for x, z in pts]
            if self.girl:
                x1, z1 = pts[-1] if sx > 0 else pts[0]
                tip = (x1 + sx * 0.04 * hs, z1 + 0.03 * hs)
                pts = pts + [tip] if sx > 0 else [tip] + pts
            self.add("lid", tube(self.fpts(pts, 0.008 * hs), (0.013 * hs, 0.02 * hs, 0.013 * hs)), dk, bias=-0.004)
        else:
            k = 1 if kind == "happy" else -1  # ^ 或 ︶
            pts = [(ex - 0.07 * hs, ez - k * 0.015 * hs), (ex, ez + k * 0.035 * hs), (ex + 0.07 * hs, ez - k * 0.015 * hs)]
            from sdf import bezier
            curve = bezier(*self.fpts(pts, 0.008 * hs), n=7)
            self.add("lid", tube(curve, (0.014 * hs, 0.02 * hs, 0.014 * hs)), dk, bias=-0.004)
            if self.girl and kind == "closed":
                for i in (-1, 0, 1):
                    p = self.fp(ex + i * 0.035 * hs, ez - 0.035 * hs, 0.004)
                    self.add("lash", capsule(p, p + V(i * 0.012, -0.012, -0.03) * hs, 0.008 * hs), dk)
        # 眉毛
        bz = cz + 0.075 * hs
        d_in, d_out = {"angry": (-0.035, 0.012), "sad": (0.02, -0.018)}.get(self.expr, (0.0, 0.0))
        xi, xo = ex - sx * 0.055 * hs, ex + sx * 0.055 * hs  # 內側 (靠鼻子) / 外側
        bp = [(xi, bz + d_in * hs), ((xi + xo) / 2, bz + (d_in + d_out) / 2 * hs + 0.012 * hs), (xo, bz + d_out * hs)]
        brow_col = self.sp["hair"]["color"] if self.sp["hair"]["style"] != "none" else shade(self.skin, -0.45)
        self.add("brow", tube(self.fpts(bp, 0.006 * hs), (0.01 * hs, 0.014 * hs, 0.009 * hs)), brow_col, bias=-0.003)

    def face(self):
        sp, hs, cz = self.sp, self.hs, self.HC[2]
        f = sp["face"]
        eyes, mouth = f["eyes"], f["mouth"]
        self.expr = {"angry": "angry", "cry": "sad", "sleepy": "sleepy"}.get(eyes, "")
        self.muzzle()
        if f.get("patch"):
            for sx in (-1, 1):
                c = self.fp(sx * 0.2 * hs, cz - 0.06 * hs, 0)
                self.add("patch", rotate(ellipsoid(c, V(0.13, 0.3, 0.16) * hs), (0, 1, 0), sx * 28, c), DARK, "decal",
                         only=("head", "eyeball"))
        # 眼睛
        for sx in (-1, 1):
            if eyes in ("round", "sparkle"):
                kind = "open"
            elif eyes == "wink":
                kind = "open" if sx < 0 else "happy"
            elif eyes == "cry":
                kind = "closed"
            else:
                kind = eyes
            self.eye(sx, kind)
            if eyes == "cry":  # 淚滴
                c = self.fp(sx * 0.19 * hs, cz - 0.17 * hs, 0)
                self.add("tear", ellipsoid(c, V(0.035, 0.25, 0.08) * hs), "#8FD3F4", "decal", only=("head",))
        self.eye_pos = [(sx * 0.195 * hs, cz - 0.07 * hs) for sx in (-1, 1)]
        # 鼻子
        muz = sp.get("muzzle", "none")
        if self.animal and muz not in ("snout", "beak"):
            p = self.fp(0, self.nose_z, 0.02 * hs)
            self.add("nose", ellipsoid(p, V(0.042, 0.03, 0.03) * hs), "#F48FB1" if sp.get("ears") == "cat" else "#3A2A2A",
                     bias=-0.004)
        elif not self.animal:
            p = self.fp(0, cz - 0.13 * hs, 0.012 * hs)
            self.add("head", sphere(p, 0.018 * hs), self.skin, "blob")
        # 嘴巴
        mz = self.mouth_z
        if muz != "beak":
            if mouth == "smile":
                self.mline([(-0.05, 0.014), (0, -0.016), (0.05, 0.014)], mz)
            elif mouth == "cat":
                self.mline([(-0.062, 0.012), (-0.031, -0.014), (0, 0.006), (0.031, -0.014), (0.062, 0.012)], mz)
            elif mouth == "flat":
                self.mline([(-0.035, 0), (0.035, 0)], mz)
            elif mouth == "pout":
                self.mline([(-0.03, -0.01), (0, 0.008), (0.03, -0.01)], mz)
            else:  # open: D 形張嘴 + 舌頭 (彩繪, 外加一圈唇線)
                c = self.fp(0, mz + 0.008 * hs, 0)
                m = intersect(ellipsoid(c, V(0.062, 0.3, 0.05) * hs), halfspace(c + V(0, 0, 0.012 * hs), (0, 0, -1)))
                self.add("mouth", m, MOUTH, "decal", only=("head", "muzzle"))
                self.add("tongue", ellipsoid(c + V(0, 0, -0.032 * hs), V(0.035, 0.3, 0.02) * hs), TONGUE, "decal",
                         only=("head", "muzzle"))
        if f.get("blush"):
            for sx in (-1, 1):
                c = self.fp(sx * 0.3 * hs, cz - 0.16 * hs, 0)
                self.add("blush", ellipsoid(c, V(0.075, 0.25, 0.042) * hs), BLUSH, "decal", only=("head", "muzzle"))
        if self.animal and sp.get("ears") in ("cat", "fox") and muz != "beak":  # 鬍鬚 (彩繪線)
            for sx in (-1, 1):
                for i, dz in enumerate((0.0, -0.035)):
                    a = self.fp(sx * 0.2 * hs, mz + 0.04 * hs + dz * hs, 0)
                    b = self.fp(sx * 0.36 * hs, mz + 0.05 * hs + dz * 1.6 * hs, 0)
                    self.add("whisker", capsule(a, b, 0.009 * hs), shade(self.skin, -0.5), "decal",
                             only=("head", "muzzle"))

    def mline(self, xz, mz, r=0.013):
        hs = self.hs
        pts = self.fpts([(x * hs, mz + z * hs) for x, z in xz], r * hs * 0.45)
        self.add("mouth", union(*[capsule(a, b, r * hs) for a, b in zip(pts, pts[1:])]), MOUTH, bias=-0.004)
