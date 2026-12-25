"""帽子、手上拿的東西、配件 (圍巾、眼鏡、眼罩、背包、蝴蝶結、翅膀)、底座。"""
import numpy as np

from sdf import (bezier, box, capsule, circle2, cylinder, ellipsoid, halfspace, heart2, intersect, offset, pleat, prism,
                 rbox2, ring, rotate, round_cone, shell, sphere, star, star2, subtract, text2, torus, tube, union)

from .base import DARK, GOLD, WHITE, V, luminance as _light, shade, unit


class PropsMixin:
    # ---------- 帽子
    def hat(self):
        t, col, hs, HC, HR = self.sp["hat"]["type"], self.sp["hat"]["color"], self.hs, self.HC, self.HR
        z0 = HC[2] + 0.3 * hs
        band = self.acc if self.acc != col else shade(col, -0.3)
        if t == "wizard":
            self.add("hat_brim", pleat(cylinder((0, 0, z0), (0, 0, z0 + 0.035 * hs), 0.64 * hs, 0.015), 9, 0.012), col)
            pts = bezier((0, 0.02, z0), (0, 0.04, z0 + 0.45 * hs), (0.05, 0.12, z0 + 0.7 * hs), (0.2, 0.2, z0 + 0.72 * hs), n=10)
            self.add("hat", tube(pts, (0.41 * hs, 0.22 * hs, 0.09 * hs, 0.03 * hs)), col)
            self.add("hat_band", cylinder((0, 0.02, z0), (0, 0.02, z0 + 0.09 * hs), 0.43 * hs), band, "decal", only=("hat",))
            self.add("hat_star", star(V(0.0, -0.33 * hs, z0 + 0.25 * hs), 0.07 * hs, 0.5), "#FDD835", "decal", only=("hat",))
        elif t == "crown":
            zc = HC[2] + 0.36 * hs
            r = 0.3 * hs
            self.add("crown", cylinder((0, 0, zc), (0, 0, zc + 0.11 * hs), r, 0.01), col)
            self.add("crown", torus((0, 0, zc + 0.01), r, 0.02 * hs), shade(col, -0.15))
            for i in range(6):
                a = np.radians(i * 60)
                p = V(np.sin(a) * r * 0.92, -np.cos(a) * r * 0.92, zc + 0.1 * hs)
                self.add("crown", round_cone(p, p + V(0, 0, 0.12) * hs, 0.05 * hs, 0.012 * hs), col)
                self.add("crown", sphere(p + V(0, 0, 0.13) * hs, 0.025 * hs), col)
            self.add("gem", sphere(V(0, -r - 0.005, zc + 0.055 * hs), 0.035 * hs), "#E53935")
            for sx in (-1, 1):
                self.add("gem", sphere(V(sx * r * 0.72, -r * 0.7, zc + 0.055 * hs), 0.025 * hs), "#1E88E5")
        elif t == "straw":
            self.add("hat_brim", cylinder((0, 0, z0), (0, 0, z0 + 0.03 * hs), 0.78 * hs, 0.014), col)
            self.add("hat", ellipsoid((0, 0.01, z0), V(0.42, 0.42, 0.32) * hs), col)
            self.add("hat_band", cylinder((0, 0, z0 + 0.02), (0, 0, z0 + 0.09 * hs), 0.43 * hs), "#E53935", "decal",
                     only=("hat",))
            for i in range(3):  # 草編紋
                self.add("hat_weave", torus((0, 0, z0 + 0.012), (0.5 + 0.08 * i) * hs, 0.008), shade(col, -0.18), "decal",
                         only=("hat_brim",))
        elif t == "beret":
            c = V(0.05 * hs, 0.03, HC[2] + 0.4 * hs)
            self.add("hat", rotate(ellipsoid(c, V(0.5, 0.48, 0.14) * hs), (0, 1, 0), 12, c), col)
            self.add("hat", capsule(c + V(0.02, 0, 0.12) * hs, c + V(0.03, 0, 0.17) * hs, 0.02 * hs), col)
        elif t == "chef":
            self.add("hat", cylinder((0, 0, z0 + 0.03), (0, 0, z0 + 0.32 * hs), 0.36 * hs, 0.02), col)
            for a in range(0, 360, 60):
                r = np.radians(a)
                self.add("hat_top", sphere(V(np.cos(r) * 0.2 * hs, np.sin(r) * 0.2 * hs, z0 + 0.42 * hs), 0.2 * hs), col)
            self.add("hat_top", sphere(V(0, 0, z0 + 0.48 * hs), 0.22 * hs), col)
            self.add("hat_line", cylinder((0, 0, z0 + 0.03), (0, 0, z0 + 0.06 * hs), 0.365 * hs), shade(col, -0.12), "decal",
                     only=("hat",))
        elif t == "helmet":
            sh = intersect(ellipsoid(HC + V(0, 0.015, 0.02), HR + 0.13 * hs), halfspace((0, 0, HC[2] + 0.1 * hs), (0, 0, 1)))
            self.add("hat", sh, col)
            self.add("hat_rim", torus((0, 0.01, HC[2] + 0.12 * hs), 0.6 * hs, 0.04 * hs), shade(col, -0.25))
            self.add("hat_stripe", box((0, 0, HC[2] + 0.4 * hs), (0.04 * hs, 0.6, 0.4)), band, "decal", only=("hat",))
        elif t == "cap":
            sh = intersect(ellipsoid(HC + V(0, 0.015, 0.02), HR + 0.12 * hs), halfspace((0, 0, HC[2] + 0.14 * hs), (0, 0, 1)))
            self.add("hat", sh, col)
            c = V(0, HC[1] - 0.5 * hs, HC[2] + 0.17 * hs)
            bill = intersect(rotate(ellipsoid(c, V(0.3, 0.24, 0.025) * hs), (1, 0, 0), -10, c),
                             halfspace((0, HC[1] - 0.32 * hs, 0), (0, -1, 0)))
            self.add("hat_bill", bill, band)
            self.add("hat_btn", sphere(V(0, 0.015, HC[2] + HR[2] + 0.14 * hs), 0.035 * hs), band)
        elif t == "party":
            b = V(0.0, 0.0, HC[2] + 0.36 * hs)
            self.add("hat", round_cone(b, V(0.06 * hs, 0, HC[2] + 0.88 * hs), 0.2 * hs, 0.02 * hs), col)
            self.add("pompom", sphere(V(0.06 * hs, 0, HC[2] + 0.9 * hs), 0.06 * hs), band)
            for i in range(3):
                self.add("hat_dot", sphere(V(0, -0.2 * hs + 0.04 * i * hs, b[2] + 0.1 * hs + 0.12 * i * hs), 0.04 * hs), band,
                         "decal", only=("hat",))
        elif t == "beanie":
            sh = intersect(ellipsoid(HC + V(0, 0.02, 0.03), HR + 0.12 * hs), halfspace((0, 0, HC[2] + 0.13 * hs), (0, 0, 1)))
            self.add("hat", sh, col)
            self.add("hat_rim", torus((0, 0.015, HC[2] + 0.16 * hs), 0.58 * hs, 0.065 * hs), shade(col, -0.15))
            self.add("pompom", sphere(V(0, 0.02, HC[2] + HR[2] + 0.18 * hs), 0.1 * hs), band)
        elif t == "flower_crown":
            for i in range(9):
                a = np.radians(i * 40)
                c = HC + V(np.sin(a) * 0.42, -np.cos(a) * 0.4, 0.3) * hs
                cc = ("#F48FB1", "#FDD835", "#CE93D8")[i % 3]
                for k in range(5):
                    b = np.radians(k * 72)
                    self.add("flower", sphere(c + V(np.cos(b) * 0.035, 0, np.sin(b) * 0.035) * hs, 0.032 * hs), cc)
                self.add("flower_c", sphere(c + V(0, -0.015, 0) * hs, 0.025 * hs), WHITE)
        elif t == "pirate":
            c = V(0, 0.02, HC[2] + 0.38 * hs)
            body = intersect(ellipsoid(c, V(0.62, 0.32, 0.24) * hs), halfspace(c - V(0, 0, 0.08 * hs), (0, 0, 1)))
            self.add("hat", body, col)
            self.add("hat_skull", sphere(c + V(0, -0.3 * hs, 0.04 * hs), 0.05 * hs), WHITE, "decal", only=("hat",))

    # ---------- 手上拿的
    def hold(self):
        t, col = self.sp["hold"]["type"], self.sp["hold"]["color"]
        if t == "none":
            return
        hug = self.sp["pose"] == "hug"
        H = V(0, -0.33, 0.42) if hug else self.hand
        up = lambda dz, dx=0.0, dy=0.0: H + V(dx, dy, dz)  # noqa: E731
        if t == "sword":
            self.add("handle", capsule(up(-0.09), up(0.06), 0.028), "#6D4C41")
            self.add("handle_wrap", ring(up(-0.02), (0, 0, 1), 0.028, 0.008), shade("#6D4C41", -0.3))
            self.add("guard", box(up(0.085), (0.11, 0.035, 0.025), 0.012), GOLD)
            self.add("blade", box(up(0.34), (0.045, 0.018, 0.24), 0.014), col)
            self.add("blade", round_cone(up(0.56), up(0.64), 0.042, 0.01), col)
            self.add("fuller", box(up(0.32, 0, -0.02), (0.008, 0.01, 0.18)), shade(col, -0.25), "decal", only=("blade",))
            self.add("pommel", sphere(up(-0.11), 0.035), GOLD)
        elif t in ("wand", "staff"):
            if t == "wand":
                self.add("stick", capsule(up(-0.07), up(0.38), 0.022), col)
                self.add("star", star(up(0.5), 0.16, 0.06), "#FDD835")
            else:
                self.add("stick", tube(bezier(up(-0.3), up(0.2), up(0.62, 0.04), n=6), 0.026), "#8D6E63")
                self.add("orb_cage", ring(up(0.66, 0.04), (0, 0, 1), 0.08, 0.018), GOLD)
                self.add("orb", sphere(up(0.74, 0.04), 0.085), col if col != "#6D4C41" else "#7E57C2")
        elif t == "balloon":
            dx = 0.3 if H[2] < 0.6 else 0.12
            self.add("string", capsule(up(0.0), up(0.62, dx), 0.018), "#E0E0E0")
            self.add("balloon", ellipsoid(up(0.84, dx + 0.03), (0.18, 0.18, 0.22)), col)
            self.add("balloon_knot", round_cone(up(0.6, dx), up(0.64, dx), 0.022, 0.035), col)
            self.add("balloon_hl", ellipsoid(up(0.92, dx - 0.04, -0.15), (0.04, 0.1, 0.06)), shade(col, 0.6), "decal",
                     only=("balloon",))
        elif t == "icecream":
            self.add("cone", round_cone(up(-0.05), up(0.17), 0.025, 0.085), "#D9A55B")
            self.add("cone_grid", box(up(0.08), (0.2, 0.2, 0.006)), shade("#D9A55B", -0.25), "decal", only=("cone",))
            self.add("scoop", sphere(up(0.24), 0.105), col)
            self.add("scoop", pleat(torus(up(0.2), 0.09, 0.03), 8, 0.01, H[0], H[1]), col)
            self.add("cherry", sphere(up(0.36), 0.035), "#E53935")
        elif t == "book":
            if hug:
                self.add("book", box(up(0.04, 0, 0.02), (0.13, 0.035, 0.15), 0.012), col)
            else:
                self.add("book", box(up(0.06, 0.02, -0.04), (0.035, 0.12, 0.15), 0.012), col)
            self.add("pages", box(up(0.05, 0.03, -0.02), (0.04, 0.11, 0.14)), WHITE, "decal", only=("book",))
        elif t == "star":
            self.add("star", star(up(0.17 if not hug else 0.05, 0, -0.03), 0.17, 0.08), col)
        elif t == "pan":
            self.add("handle", capsule(up(-0.05), up(0.2), 0.026), "#6D4C41")
            c = up(0.38)
            self.add("pan", cylinder(c + V(0, 0.03, 0), c - V(0, 0.03, 0), 0.18, 0.015), col)
            self.add("egg", ellipsoid(c + V(0, -0.03, 0), (0.1, 0.018, 0.09)), WHITE)
            self.add("yolk", sphere(c + V(0, -0.04, 0), 0.042), "#FDD835")
        elif t == "fish":
            self.add("fin", ellipsoid(up(0.02), (0.03, 0.09, 0.05)), col)
            self.add("fish", ellipsoid(up(0.2), (0.05, 0.085, 0.16)), col)
            self.add("fish_belly", ellipsoid(up(0.18, 0, -0.06), (0.06, 0.05, 0.12)), shade(col, 0.5), "decal", only=("fish",))
            for sx in (-1, 1):
                self.add("fish_eye", sphere(up(0.3, sx * 0.05, -0.02), 0.018), DARK, "decal", only=("fish",))
        elif t == "carrot":
            self.add("carrot", round_cone(up(-0.12), up(0.18), 0.02, 0.07), col)
            for i in range(3):
                self.add("carrot_line", torus(up(0.0 + 0.06 * i), 0.04 + 0.012 * i, 0.008), shade(col, -0.25), "decal",
                         only=("carrot",))
            for dx in (-0.04, 0, 0.04):
                self.add("leaf", tube([up(0.2), up(0.28, dx * 0.6), up(0.34, dx)], (0.022, 0.012)), "#43A047")
        elif t == "flower":
            self.add("stem", capsule(up(-0.06), up(0.32), 0.02), "#43A047")
            self.add("leaf", ellipsoid(up(0.12, 0.05), (0.05, 0.02, 0.025)), "#43A047")
            c = up(0.38, 0, -0.02)
            for i in range(6):
                a = np.radians(i * 60)
                self.add("petal", sphere(c + V(np.cos(a) * 0.065, 0, np.sin(a) * 0.065), 0.048), col)
            self.add("flower_c", sphere(c + V(0, -0.02, 0), 0.045), "#FDD835")
        elif t == "lollipop":
            self.add("stick", capsule(up(-0.06), up(0.3), 0.02), WHITE)
            c = up(0.42)
            self.add("candy", cylinder(c + V(0, 0.03, 0), c - V(0, 0.03, 0), 0.14, 0.02), col)
            self.add("swirl", torus(c + V(0, -0.03, 0), 0.07, 0.022, axis="y"), WHITE, "decal", only=("candy",))
        elif t == "umbrella":
            top = up(0.75, 0.05)
            self.add("shaft", capsule(up(-0.04), top, 0.018), "#8D6E63")
            self.add("handle", tube(bezier(up(-0.04), up(-0.14), up(-0.12, 0.08), n=6), 0.022), "#8D6E63")
            canopy = intersect(pleat(shell(ellipsoid(top - V(0, 0, 0.02), (0.42, 0.42, 0.22)), 0.03), 8, 0.02, top[0], top[1]),
                               halfspace(top - V(0, 0, 0.1), (0, 0, 1)))
            self.add("canopy", canopy, col)
            self.add("canopy_tip", sphere(top + V(0, 0, 0.21), 0.03), "#8D6E63")
        elif t == "cake":
            c = up(0.06, 0, -0.04) if not hug else up(0.02)
            self.add("cake", cylinder(c, c + V(0, 0, 0.12), 0.12, 0.02), "#F3D3A6")
            self.add("cream", pleat(torus(c + V(0, 0, 0.12), 0.1, 0.03), 10, 0.01, c[0], c[1]), WHITE)
            self.add("cake_layer", torus(c + V(0, 0, 0.06), 0.12, 0.012), col)
            self.add("cherry", sphere(c + V(0, 0, 0.18), 0.035), "#E53935")
        elif t == "cup":
            c = up(0.03, 0.02, -0.03)
            cup = subtract(cylinder(c, c + V(0, 0, 0.16), 0.08, 0.012), cylinder(c + V(0, 0, 0.03), c + V(0, 0, 0.2), 0.06))
            self.add("cup", cup, col)
            self.add("cup_handle", torus(c + V(0.09, 0, 0.08), 0.045, 0.015, axis="y"), col)
            self.add("drink", cylinder(c + V(0, 0, 0.11), c + V(0, 0, 0.13), 0.062), "#8D6E63")
        elif t == "shield":
            c = up(0.04, 0.06, -0.06)
            sh = rotate(ellipsoid(c, (0.2, 0.05, 0.24)), (0, 0, 1), 70, c)
            self.add("shield", sh, col)
            self.add("shield_rim", rotate(torus(c, 0.19, 0.022, axis="y"), (0, 0, 1), 70, c), GOLD)
            self.add("shield_star", rotate(star(c, 0.09, 0.6), (0, 0, 1), 70, c), GOLD, "decal", only=("shield",))
        elif t == "plush":  # 布偶 (小熊)
            c = up(0.1) if hug else up(0.12, 0.04, -0.06)
            pc = col if col not in (WHITE,) else "#C69C72"
            self.add("plush", sphere(c + V(0, 0, 0.1), 0.1), pc)
            self.add("plush", ellipsoid(c - V(0, 0, 0.02), (0.09, 0.08, 0.09)), pc)
            pe = self.sp["hold"].get("ears", "bear")  # 抱著的是什麼動物: 耳朵跟著變
            for sx in (-1, 1):
                b0 = c + V(sx * 0.06, 0, 0.17)
                if pe in ("cat", "fox"):
                    self.add("plush", round_cone(b0, b0 + V(sx * 0.03, 0, 0.08), 0.04, 0.01), pc)
                elif pe == "bunny":
                    self.add("plush", tube([b0, b0 + V(sx * 0.02, 0, 0.08), b0 + V(sx * 0.04, 0, 0.15)], (0.025, 0.03, 0.022)), pc)
                elif pe == "dog":
                    self.add("plush", ellipsoid(c + V(sx * 0.1, 0, 0.1), (0.03, 0.035, 0.07)), shade(pc, -0.2))
                else:
                    self.add("plush", sphere(c + V(sx * 0.075, 0, 0.18), 0.04), pc)
                self.add("plush_eye", sphere(c + V(sx * 0.035, -0.1, 0.11), 0.014), DARK, "decal", only=("plush",))
            self.add("plush_muzzle", sphere(c + V(0, -0.1, 0.08), 0.035), shade(pc, 0.5), "decal", only=("plush",))

    # ---------- 配件
    def x_scarf(self):
        c = self.acc if self.acc != self.ocol else "#E53935"
        if self.neck_ring is None:
            return
        nc, nd, R = self.neck_ring
        self.add("scarf", ring(nc, nd, R, 0.055), c)
        o = nc - V(0, 0, 0.6)
        if self.form in ("biped", "sit"):  # 垂下來的一截
            self.add("scarf", tube(bezier(V(0.08, -0.16, 0.58) + o, V(0.13, -0.22, 0.5) + o, V(0.11, -0.22, 0.38) + o, n=6),
                                   (0.045, 0.04)), c)
        self.add("scarf_stripe", box(nc, (0.6, 0.6, 0.012)), shade(c, 0.5), "decal", only=("scarf",))

    def x_glasses(self):
        hs = self.hs
        cs = []
        for x, z in self.eye_pos:
            c = self.fp(x, z, -0.045 * hs)
            cs.append(c)
            self.add("glasses", torus(c, 0.105 * hs, 0.018 * hs, axis="y"), DARK)
        a, b = cs[0] + V(0.105 * hs, 0, 0), cs[1] - V(0.105 * hs, 0, 0)
        mid = (a + b) / 2 + V(0, -0.01 * hs, 0.012)
        self.add("glasses", union(capsule(a, mid, 0.016 * hs), capsule(mid, b, 0.016 * hs)), DARK)

    def x_eyepatch(self):
        hs = self.hs
        x, z = self.eye_pos[1]
        c = self.fp(x, z, -0.012 * hs)
        self.add("eyepatch", ellipsoid(c, V(0.11, 0.04, 0.12) * hs), DARK)
        # 綁帶: 斜斜繞過頭的一圈 (從眼罩往後上方)
        self.add("eyepatch_strap", ring(self.HC + V(0, 0, 0.06) * hs, (0.45, 0, 1), 0.5 * hs, 0.016), DARK)

    def x_backpack(self):
        c = self.acc if self.acc != self.ocol else "#A1714F"
        self.add("backpack", box((0, 0.25, 0.42), (0.17, 0.09, 0.15), 0.06), c)
        self.add("backpack", box((0, 0.33, 0.37), (0.11, 0.03, 0.07), 0.025), shade(c, -0.15))
        self.add("backpack_flap", box((0, 0.3, 0.52), (0.16, 0.08, 0.06)), shade(c, -0.2), "decal", only=("backpack",))
        for sx in (-1, 1):
            self.add("strap", capsule((sx * 0.1, 0.18, 0.54), (sx * 0.12, -0.08, 0.56), 0.022), shade(c, -0.2))

    def x_bow(self):
        hs = self.hs
        col = "#EC407A" if self.acc == self.sp["hair"]["color"] else self.acc
        if self.form == "biped" and (self.sp["hat"]["type"] != "none" or self.sp["hair"]["style"] == "none"):
            c, s = self.chest(0, 0.57, 0.03), 0.7
        else:
            c, _ = self.hp(48, 42, 0.07)
            s = hs
        for sx in (-1, 1):
            p = c + V(sx * 0.075 * s, 0, 0.01 * s)
            self.add("bow", rotate(ellipsoid(p, V(0.08, 0.04, 0.06) * s), (0, 1, 0), sx * 15, p), col)
            self.add("bow", tube([c, c + V(sx * 0.04, -0.01, -0.07) * s, c + V(sx * 0.07, -0.01, -0.12) * s],
                                 (0.022 * s, 0.03 * s)), col)
        self.add("bow", sphere(c, 0.035 * s), shade(col, -0.15))

    def _wings(self, col, feather):
        for sx in (-1, 1):
            for k, (dz, sc, ang) in enumerate(((0.62, 1.0, -30), (0.53, 0.82, -15), (0.45, 0.62, 0))):
                c = V(sx * (0.25 + 0.03 * k), 0.24, dz)
                w = ellipsoid(c, (0.26 * sc, 0.035, 0.11 * sc))
                if not feather and k == 0:  # 惡魔翅膀: 尖角
                    self.add("wing", round_cone(c + V(sx * 0.15, 0, 0.04), c + V(sx * 0.3, 0.02, 0.17), 0.04, 0.008), col)
                self.add("wing", rotate(w, (0, 1, 0), sx * ang * -1, c), col if k == 0 else shade(col, -0.05 * k))

    def x_wings_angel(self):
        self._wings(WHITE, True)

    def x_wings_devil(self):
        self._wings("#4A2A5A", False)

    def base(self):
        cx = getattr(self, "base_cx", 0.0)
        if self.form == "biped":
            r = 0.55 if self.sp.get("tail") == "dino" or self.sp["legs"] == "mermaid" else 0.44
            cy = 0.06 if self.sp.get("tail") == "dino" else 0.0
        else:
            r, cy = self.base_r, self.base_cy
            if self.sp.get("tail") == "dino" and self.form in ("sit", "quad"):
                r += 0.08
        w = self.warp
        if w is not None:  # 體型變胖 / 變寬, 底座跟著放大
            r *= max(1.0, float(w.wxv[0]), float(w.wyv[0]))
            if self.form == "biped":
                cy *= float(w.wyv[0])
        col = shade(self.sp["shoes"], -0.15)
        bottom = -0.09 if "base" in self.split else -0.05  # 拆開時底座加厚, 才有深度給卡榫孔
        top = 0.035
        shape = self.sp.get("base_shape", "round")
        # 公仔多高 (單位) -> 每單位幾 mm: 刻字深度、磁鐵孔要用 mm 算
        geo_top = max((float(p.s.hi[2]) for p in self.parts if p.group != "decal"), default=1.5)
        mmpu = float(self.sp.get("_height_mm") or 80.0) / max(geo_top - bottom, 0.5)
        if shape == "square":
            f2, lo2, hi2 = rbox2(cx, cy, r * 0.98, r * 0.86, 0.07)
        elif shape == "heart":
            f2, lo2, hi2 = heart2(cx, cy + r * 0.12, r * 2.5)
        elif shape == "star":
            f2, lo2, hi2 = star2(cx, cy + r * 0.05, r * 1.55, 0.52)
        else:
            f2, lo2, hi2 = circle2(cx, cy, r)
        base = prism(f2, bottom, top, lo2, hi2, 0.022)
        # 磁鐵孔: 底面正中央, 6.2 mm 寬 × 2.2 mm 深 (放 6×2 mm 圓形磁鐵), 至少留 1 mm 頂
        if self.sp.get("magnet"):
            depth = min(2.2, (top - bottom) * mmpu - 1.0) / mmpu
            if depth > 0.5 / mmpu:
                base = subtract(base, cylinder((cx, cy, bottom - 0.02), (cx, cy, bottom + depth), 3.1 / mmpu))
        # 刻字: 前面那一塊 (腳的前方), 字高約 5 mm、最寬到底座的 6 成
        txt = None
        text = self.sp.get("base_text") or ""
        if text:
            # 前面那一塊 (腳尖前方): 愛心、星星的前面是尖角, 字要小一點、往中間靠
            ty = {"square": cy - r * 0.66, "heart": cy - r * 0.6, "star": cy - r * 0.58}.get(shape, cy - r * 0.7)
            width = {"square": r * 1.6, "heart": r * 0.78, "star": r * 0.72}.get(shape, r * 1.2)
            hgt = min((4.0 if shape in ("heart", "star") else 5.5) / mmpu, r * 0.26)
            txt = text2(text, cx, ty, hgt, width)
        if txt and self.sp.get("base_text_mode") == "engrave":
            dep = 0.7 / mmpu
            tf, tlo, thi = txt
            cut = prism(tf, top - dep, top + 0.05, tlo, thi)
            base = subtract(base, cut)
            self.add("base", base, col)
            self.add("base_text", prism(lambda x, y: tf(x, y) + 0.004, top - dep - 0.01, top + 0.01, tlo, thi),
                     "#F5F5F5" if _light(col) < 0.45 else DARK, "decal", only=("base",))
        else:
            self.add("base", base, col)
            if txt:  # 浮雕: 字凸出 0.8 mm, 超出底座的部分切掉
                tf, tlo, thi = txt
                up = 0.8 / mmpu
                self.add("base_text", prism(lambda x, y: np.maximum(tf(x, y), f2(x, y) + 0.01), top - 0.01, top + up, tlo, thi),
                         GOLD if _light(col) < 0.45 else DARK)
        # 上緣一圈亮一點的飾邊 (各種形狀都有)
        self.add("base_rim", prism(lambda x, y: np.abs(f2(x, y) + 0.012) - 0.014, top - 0.03, top + 0.01, lo2, hi2),
                 shade(col, 0.25), "decal", only=("base",))

    def keyring(self):
        """頭頂 (或帽子頂) 的鑰匙圈掛環: 沿頭頂往下找真正的表面, 圓環下半部埋進去"""
        hc = self.to_world(self.HC, "head")
        geo = [p for p in self.parts if p.group != "decal"]
        top = max(float(p.s.hi[2]) for p in geo) + 0.05
        zs = np.linspace(top, float(hc[2]), 160).astype(np.float32)
        best = None
        for dy in (-0.12, -0.06, 0.0, 0.06, 0.12):
            pts = np.stack([np.full_like(zs, hc[0]), np.full_like(zs, hc[1] + dy), zs], -1)
            d = np.min([p.s(pts) for p in geo if p.s.box_dist(pts.min(0), pts.max(0)) < 0.05] or [np.ones(len(zs))], axis=0)
            hit = np.nonzero(d < 0)[0]
            if len(hit) and (best is None or zs[hit[0]] > best[1]):
                best = (hc[1] + dy, float(zs[hit[0]]))
        if best is None:
            return
        y, z = best
        R, rr = 0.095, 0.032  # 80 mm 高時內徑約 6.5 mm、圈粗約 3.3 mm
        hat = self.sp.get("hat", {}).get("type", "none") != "none"
        col = self.sp["hat"]["color"] if hat else (self.sp["hair"]["color"] if self.sp["hair"]["style"] != "none" else self.sp["skin"])
        self.add("keyring", torus((float(hc[0]), y, z + R * 0.78), R, rr, axis="y"), shade(col, -0.1))  # 下面埋進去一點點就好
