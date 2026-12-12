"""頭髮: 一層薄殼 (不露頭皮) + 一束一束的髮束 (瀏海、鬢角、後髮、呆毛), 再依髮型加馬尾、包包頭。"""
import numpy as np

from sdf import bezier, ellipsoid, field, intersect, ring, round_cone, sphere, torus, tube

from .base import V, shade, unit


class HairMixin:
    def lock(self, p0, p1, p2, r0, r1, col, n=7, name="hair"):
        """一束頭髮: 二次貝茲曲線, 由粗到尖"""
        self.add(name, tube(bezier(p0, p1, p2, n=n), (r0, (r0 + r1) / 2 * 1.1, r1)), col, "hair")

    def hair(self):
        st, col, hs = self.sp["hair"]["style"], self.sp["hair"]["color"], self.hs
        if st == "none" or (self.otype == "onesie" and not self.animal):
            return
        HC, HR = self.HC, self.HR
        if st == "mane":
            self.mane(col)
            return
        hat = self.sp["hat"]["type"]
        zb = HC[2] + 0.12 * hs  # 瀏海下緣
        nape = {"short": -0.22, "spiky": -0.22, "bob": -0.4, "long": -0.4}.get(st, -0.28) * hs + HC[2]

        # 1. 薄殼: 頭頂 + 後腦 (前面留給臉)
        def region(p):
            x, y, z = p[:, 0], p[:, 1], p[:, 2]
            top = (zb + 0.03 * hs) - z
            back = np.maximum((HC[1] + 0.05 * hs) - y, nape - z)
            return np.minimum(top, back)
        self.add("hair", intersect(ellipsoid(HC + V(0, 0.012, 0.025), HR + 0.035 * hs), field(region)), col, "hair")

        # 2. 瀏海: 從頭頂往前垂下, 尖端落在眉毛上方
        n_b = 7
        for i in range(n_b):
            t = (i - (n_b - 1) / 2) / ((n_b - 1) / 2)  # -1..1
            p0, _ = self.hp(t * 22, 58, 0.02 * hs)
            p1, _ = self.hp(t * 30, 26, 0.075 * hs)
            tip_z = zb - (0.03 if i % 2 else 0.0) * hs - 0.02 * hs * (1 - abs(t))
            p2 = self.fp(t * 0.34 * hs, tip_z, -0.03 * hs)
            self.lock(p0, p1, p2, 0.075 * hs, 0.012 * hs, col)
        # 3. 鬢角: 耳朵前面垂到臉頰
        side_len = {"short": 0.16, "spiky": 0.14}.get(st, 0.3)
        for sx in (-1, 1):
            p0, _ = self.hp(sx * 62, 35, 0.02 * hs)
            p1, _ = self.hp(sx * 70, 0, 0.06 * hs)
            p2 = HC + V(sx * 0.47, -0.2, -side_len - 0.05) * hs
            self.lock(p0, p1, p2, 0.08 * hs, 0.018 * hs, col)
        # 4. 後髮: 一圈髮束往下
        back_len = {"long": 0.95, "bob": 0.45}.get(st, 0.28)
        for az in range(95, 270, 22):
            a = az if az <= 180 else az - 360
            p0, _ = self.hp(a, 40, 0.02 * hs)
            p1, n1 = self.hp(a, -5, 0.07 * hs)
            p2 = p1 + V(0, 0.04, -back_len + 0.2) * hs + n1 * 0.03 * hs
            if st == "long":
                p2[2] = max(p2[2], 0.38)
            self.lock(p0, p1, p2, 0.1 * hs, 0.025 * hs, col)
        # 5. 呆毛 (沒戴帽子時)
        if hat == "none":
            p0, _ = self.hp(0, 80, 0.0)
            self.lock(p0, p0 + V(0.02, -0.02, 0.17) * hs, p0 + V(0.09, 0.05, 0.22) * hs, 0.035 * hs, 0.01 * hs, col)
        # 6. 髮型
        tie = self.acc
        if st == "twin_tails":
            for sx in (-1, 1):
                a = HC + V(sx * 0.44, 0.06, 0.18) * hs
                pts = bezier(a, a + V(sx * 0.3, 0.06, 0.05) * hs, a + V(sx * 0.28, 0.12, -0.45) * hs,
                             a + V(sx * 0.2, 0.1, -0.72) * hs, n=10)
                self.add("hair", tube(pts, (0.1 * hs, 0.14 * hs, 0.12 * hs, 0.03 * hs)), col, "hair")
                self.add("hair_tie", ring(a + V(sx * 0.04, 0, 0) * hs, (sx, 0.1, 0.25), 0.075 * hs, 0.03 * hs), tie)
        elif st == "ponytail":
            a = HC + V(0, 0.44, 0.16) * hs
            pts = bezier(a, a + V(0, 0.22, 0.12) * hs, a + V(0, 0.3, -0.3) * hs, a + V(0.05, 0.2, -0.65) * hs, n=10)
            self.add("hair", tube(pts, (0.1 * hs, 0.14 * hs, 0.11 * hs, 0.03 * hs)), col, "hair")
            self.add("hair_tie", ring(a + V(0, 0.03, 0) * hs, (0, 1, 0.3), 0.075 * hs, 0.03 * hs), tie)
        elif st == "bun":
            c = HC + V(0, 0.12, 0.47) * hs
            self.add("hair", sphere(c, 0.16 * hs), col, "hair")
            self.add("hair", torus(c + V(0, 0, -0.02) * hs, 0.1 * hs, 0.05 * hs), shade(col, -0.12), "hair")
            self.add("hair_tie", ring(c + V(0, -0.02, -0.12) * hs, (0, -0.3, 1), 0.1 * hs, 0.028 * hs), tie)
        elif st == "double_bun":
            for sx in (-1, 1):
                c = HC + V(sx * 0.31, 0.06, 0.38) * hs
                self.add("hair", sphere(c, 0.14 * hs), col, "hair")
                self.add("hair_tie", ring(c - unit(V(sx * 0.6, 0, 1)) * 0.11 * hs, (sx * 0.6, 0, 1), 0.09 * hs,
                                          0.026 * hs), tie)
        elif st == "spiky":
            for az, el in ((0, 66), (-40, 54), (40, 54), (-95, 42), (95, 42), (180, 50), (140, 36), (-140, 36), (0, 86),
                           (-70, 70), (70, 70)):
                p, n = self.hp(az, el, -0.02)
                d = unit(n + V(0, 0, 0.5))
                self.add("hair", round_cone(p, p + d * 0.22 * hs, 0.1 * hs, 0.018 * hs), col, "hair")
        elif st == "long":
            # 後面一片長髮 (髮束之間填實)
            self.add("hair", ellipsoid(HC + V(0, 0.2, -0.42) * hs, V(0.45, 0.18, 0.48) * hs), col, "hair")

    def mane(self, col):
        hs, HC = self.hs, self.HC
        # 一圈蓬鬆的鬃毛: 繞著臉的一顆顆毛球 + 頭頂一撮
        for i in range(14):
            a = np.radians(i * 360 / 14)
            c = HC + V(np.cos(a) * 0.46, 0.08, np.sin(a) * 0.44) * hs
            self.add("mane", sphere(c, 0.13 * hs), col, "hair")
        for i, az in enumerate((-20, 0, 20)):
            p, n = self.hp(az, 62, -0.02)
            self.lock(p, p + n * 0.1 * hs + V(0, -0.05, 0.05) * hs, p + n * 0.12 * hs + V(0, -0.12, -0.02) * hs,
                      0.07 * hs, 0.015 * hs, col, name="mane")
