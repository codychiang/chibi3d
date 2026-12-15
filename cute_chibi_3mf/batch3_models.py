"""Batch 3: 5 more detailed cute Q-version chibi figurines in .3mf format."""

import math
from pathlib import Path

from chibi_lib import (
    add_blush,
    add_bow,
    add_chibi_eyes,
    add_flower,
    add_scalloped_base,
    capsule,
    ellipsoid,
    rounded_cone,
    torus,
    tube_curve,
    write_3mf,
)

OUT_DIR = Path(__file__).parent / "3mf"
OUT_DIR.mkdir(exist_ok=True)


def build_chibi_fox():
    colors = {
        "orange": ("FoxOrange",   "#F77F45"),
        "cream":  ("FluffyCream", "#FFF6EB"),
        "red":    ("ShrineRed",   "#D62828"),
        "gold":   ("BellGold",    "#FFD166"),
        "pink":   ("BlushPink",   "#FF9AA2"),
        "eye":    ("InkBlack",    "#1D1D1F"),
        "shine":  ("PureWhite",   "#FFFFFF"),
        "base":   ("MapleBase",   "#FFE1C6"),
    }
    parts = []
    add_scalloped_base(parts, 22.5, 3.2, rim_ck="orange", base_ck="base", lobes=14)

    parts.append(("Body", "orange", ellipsoid(0, 1.0, 14.5, 13.0, 12.2, 13.2, seg=80, rings=56)))
    parts.append(("ChestRuff", "cream", ellipsoid(0, -8.0, 17.5, 9.2, 6.0, 7.8, seg=48, rings=32)))

    for s in (-1, 1):
        parts.append((f"Foot{'L' if s < 0 else 'R'}", "orange",
                      ellipsoid(s * 7.0, -7.2, 5.6, 4.5, 5.8, 3.4, seg=40, rings=26, rot_z=s * 0.2)))
        parts.append((f"Arm{'L' if s < 0 else 'R'}", "orange",
                      capsule((s * 11.2, -1.8, 18.0), (s * 10.0, -8.5, 11.5), 3.6, 3.2)))

    # 3 fluffy fanned fox tails with cream tips
    for idx, ang in enumerate((-0.48, 0.0, 0.48)):
        sx = math.sin(ang) * 11.0
        sy = 14.5 + math.cos(ang) * 4.5
        pts = [(0, 11.0, 9.0), (sx * 0.6, sy - 2.0, 14.5), (sx, sy, 21.5)]
        parts.append((f"Tail{idx}", "orange", tube_curve(pts, [3.0, 4.2, 3.8], seg=28)))
        parts.append((f"TailTip{idx}", "cream", ellipsoid(sx, sy + 0.5, 22.8, 3.5, 3.5, 3.8, seg=28, rings=20)))

    parts.append(("Collar", "red", torus(0, 0, 24.8, 10.2, 1.8, seg_u=56, seg_v=20)))
    parts.append(("Bell", "gold", ellipsoid(0, -11.2, 22.8, 2.8, 2.8, 2.8, seg=28, rings=20)))

    HZ = 38.5
    HRX, HRY, HRZ = 19.0, 17.2, 16.0
    parts.append(("Head", "orange", ellipsoid(0, 0, HZ, HRX, HRY, HRZ, seg=88, rings=60)))
    parts.append(("CheekFur", "cream", ellipsoid(0, -7.8, HZ - 4.0, 14.2, 10.8, 8.8, seg=52, rings=36)))
    parts.append(("Nose", "eye", ellipsoid(0, -HRY - 0.5, HZ - 2.0, 1.9, 1.4, 1.3, seg=24, rings=16)))

    for s in (-1, 1):
        parts.append((f"Ear{'L' if s < 0 else 'R'}", "orange",
                      rounded_cone(s * 11.8, 0.5, HZ + 11.2, 6.0, 12.0, r_tip=1.4, rot_y=s * 0.4)))
        parts.append((f"InnerEar{'L' if s < 0 else 'R'}", "cream",
                      rounded_cone(s * 11.8, -2.2, HZ + 11.0, 3.6, 8.2, r_tip=0.9, rot_y=s * 0.4)))

    add_chibi_eyes(parts, HRX, HRY, HZ, eye_x=6.8, eye_z_off=1.2, eye_rx=2.6, eye_rz=3.4, lash_ck="eye")
    add_blush(parts, HRX, HRY, HZ, cheek_x=11.5, cheek_z_off=-3.2)

    write_3mf(OUT_DIR / "chibi_fox.3mf", "Chibi Kitsune Fox", colors, parts)


def build_chibi_dino():
    colors = {
        "mint":   ("MintDino",    "#74C69D"),
        "cream":  ("ButterCream", "#FFF3B0"),
        "coral":  ("BerryCoral",  "#FF758F"),
        "leaf":   ("LeafGreen",   "#40916C"),
        "pink":   ("CheekPink",   "#FF9AA2"),
        "eye":    ("InkBlack",    "#1D1D1F"),
        "shine":  ("PureWhite",   "#FFFFFF"),
        "base":   ("MeadowBase",  "#D8F3DC"),
    }
    parts = []
    add_scalloped_base(parts, 22.5, 3.2, rim_ck="coral", base_ck="base", lobes=14)

    parts.append(("Body", "mint", ellipsoid(0, 1.0, 14.5, 13.8, 12.8, 13.5, seg=80, rings=56)))
    parts.append(("Belly", "cream", ellipsoid(0, -7.8, 13.8, 8.4, 5.5, 8.8, seg=48, rings=32)))

    # Chubby dino tail
    tail_pts = [(0, 11.0, 8.5), (0, 17.5, 9.5), (0, 21.5, 13.0)]
    parts.append(("Tail", "mint", tube_curve(tail_pts, [6.2, 4.5, 2.4], seg=32)))

    for s in (-1, 1):
        parts.append((f"Foot{'L' if s < 0 else 'R'}", "mint",
                      ellipsoid(s * 7.5, -7.2, 5.6, 4.8, 6.0, 3.6, seg=40, rings=26, rot_z=s * 0.22)))
        parts.append((f"Arm{'L' if s < 0 else 'R'}", "mint",
                      capsule((s * 12.0, -2.5, 18.5), (s * 11.5, -8.5, 14.5), 3.4, 2.8)))

    HZ = 37.8
    HRX, HRY, HRZ = 18.8, 17.6, 16.0
    parts.append(("Head", "mint", ellipsoid(0, 0, HZ, HRX, HRY, HRZ, seg=88, rings=60)))
    parts.append(("Snout", "mint", ellipsoid(0, -13.5, HZ - 3.5, 9.0, 6.5, 6.0, seg=48, rings=32)))

    # Coral dino spikes along head & back
    spike_locs = [
        (0, -2.0, HZ + 15.2, 0.2),
        (0, 7.5, HZ + 13.0, 0.65),
        (0, 14.5, HZ + 6.5, 1.15),
        (0, 13.2, 22.0, 1.45),
        (0, 13.5, 15.0, 1.65),
    ]
    for idx, (sx, sy, sz, rx) in enumerate(spike_locs):
        parts.append((f"Spike{idx}", "coral",
                      rounded_cone(sx, sy, sz, 2.6, 5.2, r_tip=1.0, seg=28, rot_x=rx)))

    add_chibi_eyes(parts, HRX, HRY, HZ, eye_x=6.8, eye_z_off=1.5, eye_rx=2.6, eye_rz=3.4)
    add_blush(parts, HRX, HRY, HZ, cheek_x=11.5, cheek_z_off=-2.8)
    add_flower(parts, -6.5, -4.5, HZ + 14.5, petal_ck="coral", center_ck="cream", scale=0.85, prefix="HeadFlower")

    write_3mf(OUT_DIR / "chibi_dino.3mf", "Chibi Strawberry Dino", colors, parts)


def build_chibi_unicorn():
    colors = {
        "white":  ("PearlWhite",  "#FFFDF9"),
        "pink":   ("PastelPink",  "#FFAFCC"),
        "sky":    ("PastelSky",   "#A2D2FF"),
        "gold":   ("HornGold",    "#FFD166"),
        "eye":    ("InkBlack",    "#1D1D1F"),
        "shine":  ("PureWhite",   "#FFFFFF"),
        "base":   ("DreamBase",   "#E9D8FD"),
    }
    parts = []
    add_scalloped_base(parts, 22.5, 3.2, rim_ck="sky", base_ck="base", lobes=14)

    parts.append(("Body", "white", ellipsoid(0, 1.0, 14.5, 13.0, 12.2, 13.2, seg=80, rings=56)))
    parts.append(("Belly", "pink", ellipsoid(0, -7.2, 13.8, 7.6, 5.0, 8.0, seg=44, rings=30)))

    for s in (-1, 1):
        parts.append((f"Foot{'L' if s < 0 else 'R'}", "white",
                      ellipsoid(s * 7.0, -7.2, 5.8, 4.5, 5.8, 3.5, seg=40, rings=26, rot_z=s * 0.2)))
        parts.append((f"Hoof{'L' if s < 0 else 'R'}", "gold",
                      ellipsoid(s * 7.0, -11.5, 5.6, 3.0, 2.2, 2.6, seg=28, rings=18)))
        parts.append((f"Arm{'L' if s < 0 else 'R'}", "white",
                      capsule((s * 11.2, -1.8, 18.0), (s * 10.2, -8.5, 11.8), 3.6, 3.2)))

    # Pastel dual-color tail
    parts.append(("TailPink", "pink", tube_curve([(0, 12.0, 9.0), (-2.5, 16.5, 13.5), (-3.5, 15.5, 19.5)], [3.0, 3.6, 2.8], seg=28)))
    parts.append(("TailSky", "sky", tube_curve([(0, 12.0, 9.0), (2.5, 16.5, 13.5), (3.5, 15.5, 19.5)], [3.0, 3.6, 2.8], seg=28)))

    HZ = 38.5
    HRX, HRY, HRZ = 18.6, 17.2, 16.2
    parts.append(("Head", "white", ellipsoid(0, 0, HZ, HRX, HRY, HRZ, seg=88, rings=60)))

    # Ears
    for s in (-1, 1):
        parts.append((f"Ear{'L' if s < 0 else 'R'}", "white",
                      rounded_cone(s * 11.0, 0.5, HZ + 11.5, 4.8, 9.5, r_tip=1.2, rot_y=s * 0.38)))
        parts.append((f"InnerEar{'L' if s < 0 else 'R'}", "pink",
                      rounded_cone(s * 11.0, -1.8, HZ + 11.3, 2.8, 6.5, r_tip=0.8, rot_y=s * 0.38)))

    # Golden unicorn horn + pastel mane curls
    parts.append(("Horn", "gold", rounded_cone(0, -6.5, HZ + 14.5, 3.2, 11.5, r_tip=0.9, rot_x=0.35)))
    for k, (mx, my, mz, ck) in enumerate([
        (-4.5, -8.5, HZ + 14.5, "pink"),
        (4.5, -8.5, HZ + 14.5, "sky"),
        (0.0, -1.5, HZ + 16.2, "pink"),
        (0.0, 6.5, HZ + 14.8, "sky"),
        (0.0, 13.0, HZ + 9.5, "pink"),
    ]):
        parts.append((f"Mane{k}", ck, ellipsoid(mx, my, mz, 4.2, 4.0, 3.8, seg=32, rings=22)))

    add_chibi_eyes(parts, HRX, HRY, HZ, eye_x=6.6, eye_z_off=0.8, eye_rx=2.6, eye_rz=3.5, iris_ck="sky", lash_ck="eye")
    add_blush(parts, HRX, HRY, HZ, cheek_x=11.0, cheek_z_off=-3.4)

    write_3mf(OUT_DIR / "chibi_unicorn.3mf", "Chibi Pastel Unicorn", colors, parts)


def build_chibi_ghost():
    colors = {
        "white":  ("GhostWhite",  "#F8F9FA"),
        "orange": ("Pumpkin",     "#FF7B00"),
        "green":  ("StemGreen",   "#38B000"),
        "pink":   ("CandyPink",   "#FF85A1"),
        "gold":   ("CandyGold",   "#FFD166"),
        "eye":    ("InkBlack",    "#1D1D1F"),
        "shine":  ("PureWhite",   "#FFFFFF"),
        "base":   ("NightBase",   "#C7B8EA"),
    }
    parts = []
    add_scalloped_base(parts, 22.5, 3.2, rim_ck="orange", base_ck="base", lobes=14)

    # Floating chubby ghost body + wavy hem lobes
    parts.append(("GhostBody", "white", rounded_cone(0, 0, 6.5, 16.5, 36.0, r_tip=14.0, seg=80)))
    for i in range(10):
        th = 2.0 * math.pi * i / 10.0
        parts.append((f"HemLobe{i}", "white",
                      ellipsoid(14.5 * math.cos(th), 14.5 * math.sin(th), 7.5, 4.5, 4.5, 4.5, seg=28, rings=18)))

    # Stubby ghost arms
    for s in (-1, 1):
        parts.append((f"Arm{'L' if s < 0 else 'R'}", "white",
                      capsule((s * 13.5, -1.5, 22.5), (s * 16.5, -7.5, 20.5), 3.8, 3.2)))

    # Cute lollipop in right hand
    parts.append(("LolliStick", "shine", capsule((16.5, -7.5, 20.5), (17.5, -11.0, 30.0), 0.8, 0.8)))
    parts.append(("LolliCandy", "pink", ellipsoid(17.5, -11.2, 33.5, 4.2, 1.8, 4.2, seg=36, rings=24)))
    parts.append(("LolliSwirl", "gold", torus(17.5, -12.6, 33.5, 2.2, 0.55, seg_u=36, seg_v=14, rot_x=math.pi / 2)))

    # Face on upper dome
    HZ = 31.5
    add_chibi_eyes(parts, 14.8, 14.2, HZ, eye_x=5.6, eye_z_off=0.5, eye_rx=2.5, eye_rz=3.3)
    add_blush(parts, 14.8, 14.2, HZ, cheek_x=9.5, cheek_z_off=-3.2)

    # Mini pumpkin hat on top!
    for i in range(6):
        th = math.pi * i / 6.0
        parts.append((f"PumpRib{i}", "orange",
                      ellipsoid(0, 0, HZ + 16.5, 9.5, 6.2, 6.2, seg=36, rings=24, rot_z=th)))
    parts.append(("PumpStem", "green", capsule((0, 0, HZ + 21.5), (1.5, 0.5, HZ + 25.5), 1.4, 1.0)))

    write_3mf(OUT_DIR / "chibi_ghost.3mf", "Chibi Pumpkin Ghost", colors, parts)


def build_chibi_koala():
    colors = {
        "gray":   ("KoalaGray",   "#8D99AE"),
        "white":  ("FluffyWhite", "#F8F9FA"),
        "dark":   ("NoseCharcoal","#2B2D42"),
        "green":  ("Eucalyptus",  "#52B788"),
        "pink":   ("CheekPink",   "#FF9AA2"),
        "shine":  ("PureWhite",   "#FFFFFF"),
        "base":   ("LeafBase",    "#D8F3DC"),
    }
    parts = []
    add_scalloped_base(parts, 22.5, 3.2, rim_ck="green", base_ck="base", lobes=14)

    parts.append(("Body", "gray", ellipsoid(0, 1.0, 14.5, 13.5, 12.5, 13.2, seg=80, rings=56)))
    parts.append(("Belly", "white", ellipsoid(0, -7.5, 13.8, 8.2, 5.2, 8.8, seg=48, rings=32)))

    for s in (-1, 1):
        parts.append((f"Foot{'L' if s < 0 else 'R'}", "gray",
                      ellipsoid(s * 7.2, -7.2, 5.6, 4.6, 5.8, 3.5, seg=40, rings=26, rot_z=s * 0.22)))
        parts.append((f"Arm{'L' if s < 0 else 'R'}", "gray",
                      capsule((s * 11.8, -1.8, 18.0), (s * 6.0, -11.5, 14.5), 3.8, 3.3)))

    # Eucalyptus branch in front
    parts.append(("Branch", "dark", capsule((-6.0, -13.0, 12.5), (8.5, -13.0, 20.5), 1.3, 1.1)))
    for lx, lz, ry in [(-3.0, 16.5, 0.5), (2.5, 19.5, -0.4), (7.5, 22.0, 0.3)]:
        parts.append((f"Leaf_{lx}", "green", ellipsoid(lx, -13.2, lz, 3.4, 1.0, 2.2, seg=28, rings=18, rot_y=ry)))

    HZ = 38.2
    HRX, HRY, HRZ = 19.0, 17.4, 16.2
    parts.append(("Head", "gray", ellipsoid(0, 0, HZ, HRX, HRY, HRZ, seg=88, rings=60)))

    # Big fluffy round koala ears
    for s in (-1, 1):
        parts.append((f"Ear{'L' if s < 0 else 'R'}", "gray",
                      ellipsoid(s * 16.2, 0.5, HZ + 7.5, 7.2, 4.2, 7.2, seg=44, rings=30)))
        parts.append((f"EarTuft{'L' if s < 0 else 'R'}", "white",
                      ellipsoid(s * 16.0, -2.0, HZ + 7.2, 4.6, 2.4, 4.6, seg=32, rings=22)))

    # Iconic big oval koala nose
    parts.append(("Nose", "dark", ellipsoid(0, -HRY - 0.5, HZ - 1.5, 3.4, 2.4, 4.6, seg=36, rings=24)))
    add_chibi_eyes(parts, HRX, HRY, HZ, eye_x=7.2, eye_z_off=1.5, eye_rx=2.5, eye_rz=3.1, eye_ck="dark")
    add_blush(parts, HRX, HRY, HZ, cheek_x=11.8, cheek_z_off=-3.2)

    write_3mf(OUT_DIR / "chibi_koala.3mf", "Chibi Eucalyptus Koala", colors, parts)


if __name__ == "__main__":
    build_chibi_fox()
    build_chibi_dino()
    build_chibi_unicorn()
    build_chibi_ghost()
    build_chibi_koala()
