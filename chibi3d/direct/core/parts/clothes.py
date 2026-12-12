"""衣服: 領口 / 下擺飾邊、釦子、口袋、百褶裙、和服交領、西裝翻領、連帽、吊帶、披風、條紋 / 圓點花紋。"""
import numpy as np

from sdf import (box, capsule, cylinder, ellipsoid, field, halfspace, intersect, offset, pleat, rim, ring, rotate,
                 round_cone, sphere, subtract, torus, union)

from .base import GOLD, WHITE, V, shade


class ClothesMixin:
    def outfit_colors(self):
        t = self.otype
        skin = self.skin
        self.legs_color = (skin if self.bare or t in ("dress", "sailor", "robe", "kimono") else
                           self.ocol if t in ("armor", "suit", "overalls", "onesie", "spacesuit") else self.acc)
        self.sleeve = skin if self.bare else (self.acc if t in ("overalls", "apron") else self.ocol)
        self.cuff_color = self.acc if self.acc != self.sleeve else shade(self.sleeve, -0.2)
        self.top_color = self.acc if t in ("overalls", "apron") else self.ocol

    def button_row(self, zs, col, x=0.0):
        for z in zs:
            self.add("button", sphere(self.chest(x, z, -0.004), 0.018), col)

    def collar_ring(self, col, z=0.575, R=0.12):
        self.add("collar", torus((0, 0, z), R, 0.028), col)

    def outfit(self):
        t, oc, ac = self.otype, self.ocol, self.acc
        torso = self.torso_shape()
        for p in self.parts:
            if p.name == "torso":
                p.color = self.top_color
        if self.bare:
            return
        if t == "plain":
            self.collar_ring(shade(oc, -0.2))
            self.add("hem", rim(torso, 0.27, 0.31, 0.012), shade(oc, -0.2))
        elif t == "dress":
            skirt = pleat(round_cone((0, 0, 0.47), (0, 0, 0.2), 0.17, 0.34), 14, 0.012)
            self.add("skirt", skirt, oc)
            self.add("frill", pleat(torus((0, 0, 0.2), 0.33, 0.035), 14, 0.012), ac)
            self.add("sash", torus((0, 0, 0.45), 0.19, 0.03), ac)
            for sx in (-1, 1):  # 背後的蝴蝶結
                p = V(sx * 0.07, 0.21, 0.46)
                self.add("sash", rotate(ellipsoid(p, (0.07, 0.03, 0.05)), (0, 1, 0), sx * 15, p), ac)
            self.collar_ring(WHITE)
            self.button_row([0.52], ac)
        elif t in ("robe", "kimono"):
            skirt = pleat(round_cone((0, 0, 0.53), (0, 0, 0.07), 0.17, 0.32), 9, 0.008)
            self.add("skirt", skirt, oc)
            self.add("hem", torus((0, 0, 0.075), 0.31, 0.03), ac)
            if t == "robe":
                self.add("belt", torus((0, 0, 0.44), 0.205, 0.03), ac)
                self.add("robe_front", box((0, -0.3, 0.3), (0.035, 0.2, 0.25)), ac, "decal", only=("skirt", "torso"))
                self.collar_ring(ac, 0.57, 0.13)
            else:
                self.add("obi", cylinder((0, 0, 0.38), (0, 0, 0.49), 0.225, 0.015), ac)
                self.add("obi_cord", torus((0, 0, 0.435), 0.232, 0.012), shade(ac, -0.3))
                for sx in (-1, 1):  # 交領 (V 字)
                    c = V(sx * 0.05, -0.15, 0.53)
                    self.add("collar", rotate(box(c, (0.025, 0.08, 0.075)), (0, 1, 0), sx * 35, c), WHITE, "decal",
                             only=("torso",))
        elif t == "armor":
            plate = intersect(offset(torso, 0.018), halfspace((0, -0.05, 0), (0, -1, 0)), halfspace((0, 0, 0.34), (0, 0, 1)),
                              halfspace((0, 0, 0.53), (0, 0, -1)))
            self.add("plate", plate, shade(oc, 0.3))
            for sx in (-1, 1):
                c = V(sx * 0.2, 0, 0.56)
                self.add("pauldron", ellipsoid(c, (0.1, 0.1, 0.075)), ac)
                self.add("pauldron", torus(c + V(0, 0, -0.04), 0.085, 0.018), shade(ac, -0.25))
            self.add("belt", torus((0, 0, 0.32), 0.218, 0.03), shade(oc, -0.3))
            self.add("buckle", box(self.chest(0, 0.32, 0.02), (0.035, 0.015, 0.03), 0.008), GOLD)
            self.add("emblem", ellipsoid(self.chest(0, 0.45, 0), (0.05, 0.1, 0.05)), ac, "decal", only=("plate",))
        elif t == "hoodie":
            hood = subtract(intersect(ellipsoid(self.HC + V(0, 0.1, -0.1) * self.hs, self.HR + 0.06),
                                      halfspace((0, self.HC[1] + 0.12 * self.hs, 0), (0, 1, 0)),
                                      halfspace((0, 0, 0.58), (0, 0, 1))),
                            ellipsoid(self.HC + V(0, 0.05, -0.08) * self.hs, self.HR + 0.02))
            self.add("hood", hood, oc)
            self.add("hood_rim", torus((0, 0.06, 0.6), 0.16, 0.035), oc)
            pocket = intersect(offset(torso, 0.012), box(self.chest(0, 0.36, 0.06), (0.13, 0.12, 0.06)))
            self.add("pocket", pocket, shade(oc, -0.15))
            for sx in (-1, 1):
                self.add("string", capsule(self.chest(sx * 0.05, 0.55, 0.01), self.chest(sx * 0.06, 0.44, 0.012), 0.014),
                         WHITE)
            self.add("hem", rim(torso, 0.27, 0.31, 0.012), shade(oc, -0.2))
        elif t == "suit":
            self.add("shirt", ellipsoid(self.chest(0, 0.5, 0), (0.07, 0.15, 0.11)), WHITE, "decal", only=("torso",))
            for sx in (-1, 1):  # 翻領
                c = self.chest(sx * 0.06, 0.48, 0)
                self.add("lapel", rotate(box(c, (0.03, 0.12, 0.09)), (0, 1, 0), -sx * 22, c), shade(oc, -0.25), "decal",
                         only=("torso",))
                self.add("bowtie", ellipsoid(self.chest(sx * 0.042, 0.56, 0.02), (0.042, 0.025, 0.028)), ac)
            self.add("bowknot", sphere(self.chest(0, 0.56, 0.025), 0.02), ac)
            self.button_row([0.42, 0.35], shade(oc, -0.4))
        elif t == "overalls":
            pants = intersect(offset(torso, 0.012), halfspace((0, 0, 0.44), (0, 0, -1)))
            self.add("pants", pants, oc)
            self.add("bib", box(self.chest(0, 0.48, 0.0), (0.1, 0.04, 0.07), 0.02), oc)
            self.add("bib_pocket", box(self.chest(0, 0.47, 0.04), (0.05, 0.03, 0.035), 0.01), shade(oc, -0.15))
            for sx in (-1, 1):
                self.add("strap", capsule(self.chest(sx * 0.08, 0.53, 0.02), (sx * 0.12, 0.05, 0.6), 0.02), oc)
                self.add("button", sphere(self.chest(sx * 0.075, 0.53, 0.035), 0.018), GOLD)
            self.collar_ring(shade(ac, -0.2))
        elif t == "sailor":
            col = intersect(ellipsoid((0, 0.04, 0.58), (0.25, 0.23, 0.06)), halfspace((0, -0.1, 0), (0, 1, 0)))
            self.add("sailor_collar", col, ac)
            self.add("sailor_line", torus((0, 0.04, 0.6), 0.2, 0.012), WHITE)
            for sx in (-1, 1):  # 領結
                p = self.chest(sx * 0.04, 0.53, 0.02)
                self.add("tie", rotate(ellipsoid(p, (0.045, 0.025, 0.035)), (0, 1, 0), sx * 20, p), "#E53935")
            self.add("skirt", pleat(round_cone((0, 0, 0.4), (0, 0, 0.25), 0.2, 0.3), 16, 0.012), ac)
        elif t == "onesie":
            hood = subtract(ellipsoid(self.HC + V(0, 0.02, 0.01), self.HR + 0.075),
                            ellipsoid(self.HC + V(0, -0.5, -0.06) * self.hs, V(0.4, 0.5, 0.35) * self.hs))
            self.add("hood", hood, oc)
            for sx in (-1, 1):
                p, _ = self.hp(sx * 55, 52, 0.04)
                self.add("hood_ear", sphere(p, 0.11 * self.hs), oc)
                self.add("hood_ear_in", sphere(p + V(0, -0.06, 0) * self.hs, 0.07 * self.hs), shade(oc, 0.5), "decal",
                         only=("hood_ear",))
            self.add("belly", ellipsoid((0, -0.2, 0.39), (0.14, 0.2, 0.15)), shade(oc, 0.6), "decal", only=("torso",))
            self.add("zip", box(self.chest(0, 0.45, 0), (0.008, 0.06, 0.1)), shade(oc, -0.35), "decal", only=("torso",))
        elif t == "spacesuit":
            self.add("panel", box(self.chest(0, 0.45, 0.01), (0.08, 0.035, 0.06), 0.02), shade(oc, -0.15))
            for i, c in enumerate(("#E53935", "#FDD835", "#1E88E5")):
                self.add("btn", sphere(self.chest(-0.04 + i * 0.04, 0.45, 0.05), 0.016), c)
            self.add("belt", torus((0, 0, 0.32), 0.218, 0.03), ac)
            self.add("collar", torus((0, 0, 0.58), 0.14, 0.04), shade(oc, -0.25))
        elif t == "apron":
            self.add("apron", intersect(ellipsoid((0, -0.25, 0.37), (0.17, 0.2, 0.22)), halfspace((0, 0, 0.53), (0, 0, -1))),
                     oc, "decal", only=("torso", "skirt"))
            self.add("apron_pocket", box(self.chest(0, 0.36, 0.0), (0.07, 0.15, 0.04)), shade(oc, -0.2), "decal",
                     only=("torso",))
            self.add("apron_tie", torus((0, 0, 0.44), 0.205, 0.016), oc)
            self.collar_ring(shade(ac, -0.2))
        self.add_pattern()

    def add_pattern(self):
        """衣服花紋 (彩繪): 條紋 / 圓點"""
        pat = self.pattern
        if pat not in ("stripes", "dots"):
            return
        col = self.acc if self.acc != self.ocol else shade(self.ocol, 0.5)
        names = ("torso", "skirt", "pants", "arm_r", "arm_l")
        if pat == "stripes":
            f = field(lambda p: (0.55 - np.sin(p[:, 2] * 70)).astype(np.float32))
        else:
            def dots(p):
                a = np.arctan2(p[:, 1], p[:, 0]) * 0.22
                u, v = np.mod(a * 10, 0.1) - 0.05, np.mod(p[:, 2], 0.1) - 0.05
                return (np.sqrt(u * u + v * v) - 0.022).astype(np.float32)
            f = field(dots)
        self.add("pattern", intersect(ellipsoid((0, 0, 0.35), (0.5, 0.5, 0.35)), f), col, "decal", only=names)

    # ---------- 披風 / 翅膀 / 其他背後的東西
    def x_cape(self):
        c = self.acc if self.acc != self.ocol else "#B71C1C"
        cape = intersect(pleat(ellipsoid((0, 0.21, 0.34), (0.31, 0.06, 0.32)), 7, 0.012, 0, 0.21),
                         halfspace((0, 0, 0.6), (0, 0, -1)))
        self.add("cape", cape, c)
        self.add("cape_in", ellipsoid((0, 0.14, 0.34), (0.3, 0.03, 0.3)), shade(c, -0.3), "decal", only=("cape",))
        self.add("cape", torus((0, 0.02, 0.59), 0.145, 0.035), c)
        self.add("clasp", sphere(self.chest(0, 0.58, 0.04), 0.03), GOLD)
