"""身形 (form) 與體型 (build)。

身形決定「身體長什麼樣子」, 頭和五官都還是用同一套 (face.py / hair.py / animal.py), 只是頭的位置不同:
  biped  站立 (人或擬人動物): body.py 的軀幹 + 手 + 腳
  sit    坐姿動物: 直立的身體、兩條前腳撐地、後腿收在兩側
  quad   四腳站立: 橫躺的身體在頭後面, 四條短腿
  bird   鳥: 蛋形身體和頭融在一起, 兩片翅膀, 三趾小腳
  round  圓滾滾一團: 頭就是身體 (倉鼠、海豹、史萊姆)
  fish   魚 / 鯨魚: 圓頭往後收成尾巴, 魚鰭, 站在一根水柱上
  snake  蛇: 盤成一圈一圈, 脖子抬起來

體型 (build) 用空間變形 (sdf.BodyWarp) 做: 先照標準比例捏好, 再把身體那一段拉長 / 變胖 / 變寬肩,
頭整個平移不變形。衣服、配件、手上拿的東西都跟著身體一起變, 不必每個零件各自處理。
"""
import numpy as np

from sdf import BodyWarp, bezier, rot_matrix, capsule, ellipsoid, field, halfspace, intersect, rotate, round_cone, sphere, tube

from .base import BUILDS, DARK, WHITE, V, luminance, shade, unit

# 每種身形的高度分段點 (腳底, 腿頂, 身體頂): 體型變形在這些高度之間拉伸
ZK = {"biped": (0.1, 0.3, 0.6), "sit": (0.08, 0.2, 0.56), "quad": (0.08, 0.24, 0.5), "bird": (0.06, 0.1, 0.6)}
FLAT = ("round", "fish", "snake")  # 這些身形沒有「頭和身體」之分, 不做體型變形、頭不拆件


class FormMixin:
    def form_setup(self):
        hs, f = self.hs, self.form
        if f in FLAT:
            self.build_kind = "standard"
        self.neck_joint = (V(0, 0, 0.58), V(0, 0, 0.66 + 0.44 * hs - 0.22 * hs))
        self.neck_ring = (V(0, 0, 0.6), V(0, 0, 1), 0.15)
        self.tail_root = V(0, 0.17, 0.28)
        self.back_off = V(0, 0, 0)
        self.feet = None  # None = 用 biped 的兩隻腳
        self.base_cy, self.base_r = 0.0, 0.44
        self.yaw, self.yaw_c = 0.0, V(0, 0, 0)  # 身體斜轉 (頭還是朝前): 從正面看得到身體和尾巴
        if f == "sit":
            self.HC = V(0, 0, 0.6 + 0.44 * hs)
            self.neck_joint = (V(0, 0, 0.54), self.HC - V(0, 0, 0.22 * hs))
            self.neck_ring = (V(0, 0, 0.58), V(0, 0, 1), 0.15)
            self.tail_root = V(0, 0.3, 0.12)
            self.back_off = V(0, 0.05, -0.02)
            self.feet = [V(sx * 0.17, -0.1, 0) for sx in (-1, 1)] + [V(sx * 0.09, -0.2, 0) for sx in (-1, 1)]
            self.base_cy, self.base_r = 0.02, 0.46
        elif f == "quad":
            hs = self.hs = hs * 0.86  # 四腳動物頭小一點, 才看得到身體
            self.HR = V(0.52, 0.47, 0.46) * hs * self.hsh
            self.HC = V(0, -0.1, 0.48 + 0.42 * hs)
            self.yaw, self.yaw_c = 32.0, V(0, 0.06, 0)
            self.neck_joint = (V(0, 0.08, 0.48), self.HC + V(0, 0.06, -0.22 * hs))
            self.neck_ring = (V(0, 0.04, 0.53), unit(V(0, -0.55, 1)), 0.155)
            self.tail_root = V(0, 0.62, 0.42)
            self.back_off = V(0, 0.12, 0.06)
            self.feet = [V(sx * 0.13, y - 0.03, 0) for sx in (-1, 1) for y in (0.12, 0.54)]
            self.base_cy, self.base_r = 0.2, 0.58
        elif f == "bird":
            self.HC = V(0, -0.02, 0.58 + 0.4 * hs)
            self.neck_joint = (V(0, 0, 0.62), self.HC - V(0, 0, 0.2 * hs))
            self.neck_ring = (V(0, 0, 0.66), V(0, 0, 1), 0.2)
            self.tail_root = V(0, 0.27, 0.2)
            self.back_off = V(0, 0.08, 0.02)
            self.feet = [V(sx * 0.11, -0.12, 0) for sx in (-1, 1)]
            self.base_cy, self.base_r = 0.0, 0.42
        elif f == "round":
            self.HR = V(0.56, 0.5, 0.44) * hs * self.hsh
            self.HC = V(0, 0, self.HR[2] - 0.02)
            self.neck_joint = None
            self.tail_root = V(0, 0.38 * hs, 0.06)
            self.feet = [V(sx * 0.2, -0.28, 0) for sx in (-1, 1)]
            self.base_cy, self.base_r = 0.0, 0.6 * hs
        elif f == "fish":
            self.HR = V(0.44, 0.4, 0.38) * hs * self.hsh
            self.HC = V(0, -0.04, 0.68)
            self.yaw, self.yaw_c = 40.0, V(0, -0.04, 0)
            self.neck_joint = None
            self.feet = [V(0, 0.18, 0)]
            self.base_cy, self.base_r = 0.15, 0.44
        elif f == "snake":
            self.HC = V(0, -0.18, 0.5 + 0.36 * hs)
            self.neck_joint = (V(0, -0.1, 0.44), self.HC - V(0, -0.02, 0.2 * hs))
            self.neck_ring = None
            self.feet = [V(0.3, 0.08, 0)]
            self.base_cy, self.base_r = 0.06, 0.5
        sz, wx, wy, self.arm_len = BUILDS.get(self.build_kind) or BUILDS["standard"]
        self.warp = self.warp_t = None
        if f not in FLAT:
            zk = ZK.get(f, ZK["biped"])
            # 腿 (zone legs): 整段照比例拉伸; 其他身體 (zone body): 腿變長多出來的高度整個往上移, 軀幹不被拉長
            self.warp = BodyWarp(zk, sz, wx, wy)
            d_leg = max((zk[1] - zk[0]) * (sz[0] - 1), -0.035)
            self.warp_t = BodyWarp(zk, (1.0, sz[1]), wx, wy, shift=d_leg)
            if self.warp.identity and self.warp_t.identity:
                self.warp = self.warp_t = None

    # ---------- 套用體型變形
    def apply_build(self):
        from sdf import rotate
        w, wt = self.warp, self.warp_t
        for p in self.parts:
            if w is not None:
                if p.zone == "legs":
                    p.s = w.apply(p.s)
                elif p.zone == "body":
                    p.s = wt.apply(p.s)
                elif p.zone == "head":
                    p.s = wt.lift(p.s)
            if self.yaw and p.zone in ("body", "legs"):
                p.s = rotate(p.s, (0, 0, 1), self.yaw, self.yaw_c)
        b = self.to_world(V(0, self.base_cy, 0))  # 底座中心跟著身體轉
        self.base_cx, self.base_cy = float(b[0]), float(b[1])

    def to_world(self, p, zone="body"):
        """標準比例的座標 -> 變形、斜轉後的位置 (卡榫、底座位置用)"""
        w = self.warp if zone == "legs" else self.warp_t
        p = V(*p)
        if zone == "head":
            return p + V(0, 0, w.dz) if w is not None else p
        if w is not None:
            p = w.to_world(p)
        if self.yaw:
            p = rot_matrix((0, 0, 1), self.yaw) @ (p - self.yaw_c) + self.yaw_c
        return p

    def form_body(self):
        getattr(self, "f_" + self.form)()

    # ---------- 共用小零件
    @property
    def belly_col(self):
        return WHITE if luminance(self.skin) < 0.3 else shade(self.skin, 0.62)

    def paw(self, c, r=(0.075, 0.095, 0.055)):
        self.add("paw", ellipsoid(c, r), self.skin, "blob")
        for dx in (-0.025, 0.0, 0.025):  # 腳趾縫 (淺淺的線)
            self.add("toe", ellipsoid(c + V(dx, -r[1] * 0.85, r[2] * 0.2), (0.004, 0.03, 0.03)), shade(self.skin, -0.3),
                     "decal", only=("paw",))

    def hooved(self):
        return self.sp.get("subject") in ("小馬", "獨角獸", "小鹿", "小羊")

    # ---------- 坐姿
    def f_sit(self):
        sk = self.skin
        self.add("torso", round_cone((0, 0.06, 0.2), (0, 0.01, 0.5), 0.25, 0.15), sk, "blob")
        self.add("neck", capsule((0, 0, 0.48), (0, 0, 0.68), 0.09), sk, "blob")
        self.zone = "legs"
        for sx in (-1, 1):
            self.add("leg", ellipsoid((sx * 0.17, 0.1, 0.16), (0.12, 0.19, 0.14)), sk, "blob")  # 後腿
            self.paw(V(sx * 0.17, -0.1, 0.05), (0.075, 0.1, 0.05))
            self.add("leg", capsule((sx * 0.09, -0.12, 0.42), (sx * 0.09, -0.18, 0.08), 0.058), sk, "blob")  # 前腳
            self.paw(V(sx * 0.09, -0.2, 0.05), (0.068, 0.085, 0.05))
        self.zone = "body"
        self.add("belly", ellipsoid((0, -0.2, 0.32), (0.13, 0.12, 0.17)), self.belly_col, "decal", only=("torso",))

    # ---------- 四腳站立
    def f_quad(self):
        sk, hs = self.skin, self.hs
        shell = self.sp.get("shell")
        body = ellipsoid((0, 0.34, 0.36), (0.24, 0.34, 0.19 if shell else 0.2))
        self.add("torso", body, sk, "blob")
        self.add("torso", ellipsoid((0, 0.06, 0.4), (0.2, 0.16, 0.17)), sk, "blob")  # 胸口
        self.add("neck", capsule((0, 0.1, 0.42), self.HC + V(0, 0.08, -0.32 * hs), 0.13), sk, "blob")
        long_leg = self.hooved()
        self.zone = "legs"
        for sx in (-1, 1):
            for y in (0.12, 0.54):
                top = V(sx * 0.13, y, 0.34)
                self.add("leg", capsule(top, V(sx * 0.13, y - 0.02, 0.08), 0.07 if not long_leg else 0.06), sk, "blob")
                c = V(sx * 0.13, y - 0.03, 0.05)
                if long_leg:  # 蹄
                    self.add("hoof", ellipsoid(c, (0.07, 0.075, 0.055)), shade(sk, -0.55) if luminance(sk) > 0.3 else
                             "#5D4037")
                else:
                    self.paw(c, (0.078, 0.1, 0.055))
        self.zone = "body"
        if self.sp.get("belly"):
            self.add("belly", ellipsoid((0, 0.3, 0.18), (0.18, 0.3, 0.1)), self.belly_col, "decal", only=("torso",))
        if shell:  # 烏龜殼
            col = self.ocol if self.ocol != sk else "#6D8B3A"
            dome = intersect(ellipsoid((0, 0.32, 0.36), (0.31, 0.42, 0.3)), halfspace((0, 0, 0.28), (0, 0, 1)))
            self.add("shell", dome, col)
            self.add("shell_rim", intersect(ellipsoid((0, 0.32, 0.3), (0.34, 0.45, 0.06)),
                                            halfspace((0, 0, 0.26), (0, 0, 1))), shade(col, 0.35))

            def plates(p):  # 六角形殼紋 (簡化成圓點格子)
                u, v = np.mod(p[:, 0] + 0.08, 0.16) - 0.08, np.mod(p[:, 1] - 0.32 + 0.08, 0.16) - 0.08
                return (0.055 - np.sqrt(u * u + v * v)).astype(np.float32)
            self.add("shell_line", intersect(field(plates), halfspace((0, 0, 0.36), (0, 0, 1))), shade(col, -0.3), "decal",
                     only=("shell",))

    # ---------- 鳥
    def f_bird(self):
        sk = self.skin
        self.add("torso", ellipsoid((0, 0.02, 0.4), (0.3, 0.28, 0.36)), sk, "blob")
        wing = shade(sk, -0.15) if luminance(sk) > 0.25 else shade(sk, 0.18)
        for sx in (-1, 1):
            c = V(sx * 0.29, 0.06, 0.42)
            w = rotate(ellipsoid(c, (0.055, 0.15, 0.22)), (0, 1, 0), sx * 18, c)
            self.add("wing", rotate(w, (1, 0, 0), -12, c), wing)
            foot = V(sx * 0.11, -0.12, 0.025)
            self.zone = "legs"
            self.add("bird_leg", capsule(V(sx * 0.11, -0.02, 0.12), foot + V(0, 0.03, 0), 0.028), "#FB8C00")
            for dx in (-0.05, 0.0, 0.05):
                self.add("toe", capsule(foot, foot + V(dx * sx + 0.0, -0.08, 0), 0.024), "#FB8C00")
            self.zone = "body"
        self.add("tailf", round_cone((0, 0.22, 0.2), (0, 0.38, 0.3), 0.1, 0.035), wing)
        self.add("belly", ellipsoid((0, -0.22, 0.38), (0.22, 0.16, 0.27)), self.belly_col, "decal", only=("torso",))

    # ---------- 圓滾滾一團 (頭就是身體)
    def f_round(self):
        sk, hs = self.skin, self.hs
        HR = self.HR
        self.add("head", ellipsoid(V(0, 0.02, 0.18 * hs), V(HR[0] * 0.92, HR[1] * 0.92, 0.2 * hs)), sk, "blob")  # 底部變寬
        for sx in (-1, 1):
            p, n = self.hp(sx * 30, -42, -0.03)
            self.add("paw", ellipsoid(p, V(0.065, 0.05, 0.055) * hs), sk, "blob")  # 小前掌
            self.paw(V(sx * 0.2, -0.28, 0.04) * V(hs, hs, 1), (0.075, 0.08, 0.045))
        if self.sp.get("belly"):
            self.add("belly", ellipsoid(V(0, -0.42, 0.12) * hs, V(0.3, 0.12, 0.12) * hs), self.belly_col, "decal",
                     only=("head",))

    # ---------- 魚 / 鯨魚
    def f_fish(self):
        sk, hs, HC, HR = self.skin, self.hs, self.HC, self.HR
        whale = self.sp.get("subject") in ("鯨魚", "海豚")
        fin = self.acc if self.acc != sk else shade(sk, -0.2)
        if whale:
            fin = sk
        T = V(0, 0.66, HC[2] + 0.04)
        self.add("head", round_cone(HC + V(0, 0.08, 0), T, HR[2] * 0.92, 0.07), sk, "blob")
        if whale:  # 水平尾鰭
            for sx in (-1, 1):
                c = T + V(sx * 0.13, 0.08, 0.02)
                self.add("fin", rotate(ellipsoid(c, (0.16, 0.08, 0.03)), (0, 0, 1), -sx * 25, c), fin, "blob")
        if whale and self.sp.get("subject") == "海豚":  # 海豚: 背鰭, 不噴水
            c = V(0, 0.2, HC[2] + HR[2] - 0.02)
            self.add("fin", round_cone(c - V(0, 0, 0.05), c + V(0, 0.1, 0.14), 0.07, 0.015), fin, "blob")
        elif whale:  # 鯨魚噴水
            self.add("spout", tube(bezier(HC + V(0, 0.05, HR[2] - 0.02), HC + V(0, 0.02, HR[2] + 0.12),
                                          HC + V(0, 0.0, HR[2] + 0.2), n=5), (0.03, 0.05)), "#81D4FA")
            for sx in (-1, 1):
                self.add("spout", sphere(HC + V(sx * 0.07, 0.0, HR[2] + 0.22), 0.05), "#81D4FA")
        else:  # 上下兩片尾鰭 + 背鰭
            for sz in (-1, 1):
                c = T + V(0, 0.1, sz * 0.12)
                self.add("fin", rotate(ellipsoid(c, (0.03, 0.08, 0.17)), (1, 0, 0), sz * 38, c), fin)
            c = V(0, 0.18, HC[2] + HR[2] - 0.02)
            self.add("fin", rotate(ellipsoid(c, (0.028, 0.18, 0.12)), (1, 0, 0), -25, c), fin)
            for i in range(3):  # 鱗片紋
                y = 0.18 + i * 0.12
                self.add("scale", ellipsoid((0, y, HC[2]), (0.5, 0.012, 0.5)), shade(sk, -0.18), "decal", only=("head",))
        for sx in (-1, 1):  # 胸鰭
            c = HC + V(sx * (HR[0] + 0.02), 0.06, -0.14)
            self.add("fin", rotate(ellipsoid(c, (0.12, 0.05, 0.06)), (0, 1, 0), sx * 35, c), fin)
        self.add("belly", ellipsoid(HC + V(0, -0.12, -0.3), (0.34, 0.4, 0.14)), self.belly_col, "decal", only=("head",))
        # 水柱 (撐著魚的浪花)
        water = "#81D4FA"
        self.add("water", round_cone((0, 0.18, 0.02), (0, 0.18, HC[2] - 0.2), 0.11, 0.07), water)
        for i, (x, z, r) in enumerate(((0.14, 0.18, 0.05), (-0.13, 0.32, 0.04), (0.1, 0.44, 0.03))):
            self.add("bubble", sphere((x, 0.12, z), r), shade(water, 0.4))

    # ---------- 蛇
    def f_snake(self):
        sk, hs = self.skin, self.hs
        th = np.linspace(0, 2.3 * np.pi, 26)
        R = 0.34 - 0.03 * th / np.pi
        pts = np.stack([R * np.cos(th + 1.2), R * np.sin(th + 1.2) + 0.08, 0.1 + 0.035 * th], 1)
        end = pts[-1]
        neck = bezier(end, end + V(0, -0.1, 0.12), self.HC - V(0, -0.04, 0.32 * hs), self.HC - V(0, -0.02, 0.18 * hs), n=8)
        allp = np.vstack([pts, neck[1:]])
        rad = np.interp(np.linspace(0, 1, len(allp)), (0, 0.18, 0.75, 1.0), (0.03, 0.105, 0.11, 0.09))
        self.add("torso", tube(allp, rad), sk, "blob")
        spot = self.acc if self.acc != sk else shade(sk, -0.3)

        def dots(p):  # 背上的菱形斑點
            a = np.arctan2(p[:, 1] - 0.08, p[:, 0])
            u = np.mod(a * 0.3 + p[:, 2] * 0.5, 0.11) - 0.055
            v = np.mod(p[:, 2], 0.09) - 0.045
            return (np.abs(u) + np.abs(v) - 0.035).astype(np.float32)
        self.add("pattern", intersect(field(dots), ellipsoid((0, 0.08, 0.3), (0.6, 0.6, 0.35))), spot, "decal",
                 only=("torso",))
        self.add("belly", intersect(ellipsoid((0, -0.15, 0.55), (0.09, 0.2, 0.25)), halfspace((0, -0.1, 0), (0, -1, 0))),
                 self.belly_col, "decal", only=("torso",))
