"""Chinese Zodiac Batch 1 (1-6): Rat, Ox, Tiger, Rabbit, Dragon, Snake."""

import math
from pathlib import Path

from chibi_lib import (
    add_blush,
    add_chibi_eyes,
    add_crown,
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


def build_zodiac_01_rat():
    colors = {
        "gray":   ("MouseGray",   "#B8C0CC"),
        "belly":  ("CreamBelly",  "#FFF8EE"),
        "pink":   ("EarPink",     "#FF9EBB"),
        "cheese": ("CheeseGold",  "#FFD166"),
        "eye":    ("InkBlack",    "#1D1D1F"),
        "shine":  ("PureWhite",   "#FFFFFF"),
        "base":   ("CloudBase",   "#E2ECE9"),
    }
    parts = []
    add_scalloped_base(parts, 22.5, 3.2, rim_ck="cheese", base_ck="base", lobes=14)
    parts.append(("Body", "gray", ellipsoid(0, 1.0, 14.2, 13.0, 12.2, 12.8, seg=80, rings=56)))
    parts.append(("Belly", "belly", ellipsoid(0, -7.5, 13.5, 7.8, 5.2, 8.2, seg=48, rings=32)))
    for s in (-1, 1):
        parts.append((f"Foot{'L' if s < 0 else 'R'}", "pink",
                      ellipsoid(s * 6.8, -7.2, 5.5, 4.4, 5.6, 3.0, seg=40, rings=26, rot_z=s * 0.2)))
        parts.append((f"Arm{'L' if s < 0 else 'R'}", "gray",
                      capsule((s * 11.2, -1.8, 17.5), (s * 5.2, -11.5, 14.5), 3.4, 3.0)))
    # Long cute pink mouse tail
    parts.append(("Tail", "pink", tube_curve([(0, 12.0, 7.5), (9.5, 15.5, 8.5), (16.5, 10.5, 11.5), (17.5, 3.5, 15.0)],
                                             [2.2, 1.9, 1.6, 1.3], seg=28)))
    # Cheese wedge held in front
    parts.append(("Cheese", "cheese", rounded_cone(0, -13.8, 12.0, 4.5, 7.5, r_tip=2.0, seg=3, rot_z=math.pi / 2)))

    HZ = 37.5
    HRX, HRY, HRZ = 18.2, 17.2, 15.5
    parts.append(("Head", "gray", ellipsoid(0, 0, HZ, HRX, HRY, HRZ, seg=88, rings=60)))
    for s in (-1, 1):
        parts.append((f"Ear{'L' if s < 0 else 'R'}", "gray",
                      ellipsoid(s * 14.5, 0.5, HZ + 11.5, 6.8, 3.2, 6.8, seg=44, rings=30)))
        parts.append((f"InnerEar{'L' if s < 0 else 'R'}", "pink",
                      ellipsoid(s * 14.5, -1.5, HZ + 11.3, 4.4, 1.8, 4.4, seg=32, rings=20)))
    parts.append(("Nose", "pink", ellipsoid(0, -HRY - 0.5, HZ - 2.0, 2.1, 1.6, 1.5, seg=24, rings=16)))
    add_chibi_eyes(parts, HRX, HRY, HZ, eye_x=6.4, eye_z_off=1.0, eye_rx=2.5, eye_rz=3.2)
    add_blush(parts, HRX, HRY, HZ, cheek_x=11.0, cheek_z_off=-3.2)
    write_3mf(OUT_DIR / "zodiac_01_rat.3mf", "Zodiac 01 Rat", colors, parts)


def build_zodiac_02_ox():
    colors = {
        "cream":  ("CowCream",    "#FFFDF7"),
        "brown":  ("CocoaSpot",   "#6F4E37"),
        "horn":   ("HornGold",    "#FFD166"),
        "pink":   ("MuzzlePink",  "#FFB5C5"),
        "red":    ("BellRed",     "#E63946"),
        "eye":    ("InkBlack",    "#1D1D1F"),
        "shine":  ("PureWhite",   "#FFFFFF"),
        "base":   ("MeadowBase",  "#D8F3DC"),
    }
    parts = []
    add_scalloped_base(parts, 22.5, 3.2, rim_ck="brown", base_ck="base", lobes=14)
    parts.append(("Body", "cream", ellipsoid(0, 1.0, 14.5, 14.0, 12.8, 13.5, seg=80, rings=56)))
    parts.append(("Spot1", "brown", ellipsoid(-7.5, 8.5, 16.5, 4.8, 3.2, 5.2, seg=28, rings=20)))
    parts.append(("Spot2", "brown", ellipsoid(8.0, 6.5, 12.5, 4.5, 3.5, 4.5, seg=28, rings=20)))
    for s in (-1, 1):
        parts.append((f"Hoof{'L' if s < 0 else 'R'}", "brown",
                      ellipsoid(s * 7.5, -7.2, 5.6, 4.6, 5.8, 3.4, seg=40, rings=26, rot_z=s * 0.2)))
        parts.append((f"Arm{'L' if s < 0 else 'R'}", "cream",
                      capsule((s * 12.0, -1.8, 18.0), (s * 10.8, -8.5, 11.8), 3.8, 3.2)))
    parts.append(("Collar", "red", torus(0, 0, 24.8, 10.6, 1.8, seg_u=56, seg_v=20)))
    parts.append(("Bell", "horn", ellipsoid(0, -11.4, 22.8, 2.8, 2.8, 2.8, seg=28, rings=20)))

    HZ = 38.5
    HRX, HRY, HRZ = 19.2, 17.5, 16.2
    parts.append(("Head", "cream", ellipsoid(0, 0, HZ, HRX, HRY, HRZ, seg=88, rings=60)))
    parts.append(("HeadSpot", "brown", ellipsoid(9.5, -8.5, HZ + 7.5, 6.2, 4.8, 5.2, seg=32, rings=22)))
    parts.append(("Muzzle", "pink", ellipsoid(0, -HRY + 0.5, HZ - 3.5, 8.5, 4.8, 5.0, seg=48, rings=32)))
    parts.append(("NoseRing", "horn", torus(0, -HRY - 4.0, HZ - 5.0, 2.2, 0.55, seg_u=32, seg_v=14, rot_x=math.pi / 2)))
    for s in (-1, 1):
        parts.append((f"Ear{'L' if s < 0 else 'R'}", "cream",
                      ellipsoid(s * 16.5, 0.5, HZ + 5.5, 4.8, 2.4, 3.0, seg=32, rings=20, rot_z=s * 0.25)))
        parts.append((f"Horn{'L' if s < 0 else 'R'}", "horn",
                      tube_curve([(s * 9.5, 0, HZ + 13.0), (s * 14.5, -1.0, HZ + 17.5), (s * 13.0, -2.5, HZ + 22.5)],
                                 [3.0, 2.2, 1.1], seg=24)))
    add_chibi_eyes(parts, HRX, HRY, HZ, eye_x=6.8, eye_z_off=1.5, eye_rx=2.5, eye_rz=3.2)
    add_blush(parts, HRX, HRY, HZ, cheek_x=11.8, cheek_z_off=-2.8)
    write_3mf(OUT_DIR / "zodiac_02_ox.3mf", "Zodiac 02 Ox", colors, parts)


def build_zodiac_03_tiger():
    colors = {
        "orange": ("TigerOrange", "#FF8C42"),
        "cream":  ("BellyCream",  "#FFF5E4"),
        "dark":   ("StripeBrown", "#3D2B1F"),
        "pink":   ("NosePink",    "#FF8FAB"),
        "eye":    ("InkBlack",    "#1D1D1F"),
        "shine":  ("PureWhite",   "#FFFFFF"),
        "base":   ("GoldBase",    "#FFE5A3"),
    }
    parts = []
    add_scalloped_base(parts, 22.5, 3.2, rim_ck="orange", base_ck="base", lobes=14)
    parts.append(("Body", "orange", ellipsoid(0, 1.0, 14.5, 13.5, 12.5, 13.2, seg=80, rings=56)))
    parts.append(("Belly", "cream", ellipsoid(0, -7.5, 13.8, 8.2, 5.2, 8.5, seg=48, rings=32)))
    for s in (-1, 1):
        parts.append((f"Foot{'L' if s < 0 else 'R'}", "orange",
                      ellipsoid(s * 7.2, -7.2, 5.6, 4.6, 5.8, 3.5, seg=40, rings=26, rot_z=s * 0.2)))
        parts.append((f"Arm{'L' if s < 0 else 'R'}", "orange",
                      capsule((s * 11.8, -1.8, 18.0), (s * 10.5, -8.5, 11.5), 3.8, 3.3)))
    parts.append(("Tail", "orange", tube_curve([(0, 12.0, 8.0), (10.5, 15.0, 9.5), (15.5, 8.5, 13.5)],
                                               [3.0, 2.8, 2.5], seg=28)))

    HZ = 38.5
    HRX, HRY, HRZ = 19.2, 17.5, 16.2
    parts.append(("Head", "orange", ellipsoid(0, 0, HZ, HRX, HRY, HRZ, seg=88, rings=60)))
    parts.append(("Muzzle", "cream", ellipsoid(0, -HRY + 0.5, HZ - 3.2, 6.8, 4.2, 4.2, seg=40, rings=28)))
    parts.append(("Nose", "pink", ellipsoid(0, -HRY - 3.0, HZ - 1.8, 2.2, 1.5, 1.4, seg=24, rings=16)))

    # Forehead "王" tiger stripes
    for sz in (HZ + 11.2, HZ + 8.8, HZ + 6.4):
        parts.append((f"WangH_{sz}", "dark", ellipsoid(0, -14.8, sz, 3.6, 1.2, 0.7, seg=20, rings=12)))
    parts.append(("WangV", "dark", ellipsoid(0, -14.8, HZ + 8.8, 0.8, 1.2, 3.2, seg=20, rings=12)))

    for s in (-1, 1):
        parts.append((f"Ear{'L' if s < 0 else 'R'}", "orange",
                      ellipsoid(s * 13.8, 0.5, HZ + 12.8, 5.2, 3.4, 5.2, seg=36, rings=24)))
        parts.append((f"InnerEar{'L' if s < 0 else 'R'}", "cream",
                      ellipsoid(s * 13.8, -1.5, HZ + 12.6, 3.0, 1.8, 3.0, seg=28, rings=18)))
        for k, dz in enumerate((0.5, -2.5)):
            parts.append((f"CheekStr{'L' if s < 0 else 'R'}{k}", "dark",
                          ellipsoid(s * 15.8, -8.5, HZ + dz, 1.8, 2.5, 0.75, seg=20, rings=12)))

    add_chibi_eyes(parts, HRX, HRY, HZ, eye_x=6.8, eye_z_off=1.2, eye_rx=2.6, eye_rz=3.3)
    add_blush(parts, HRX, HRY, HZ, cheek_x=11.5, cheek_z_off=-3.2, ck="pink")
    write_3mf(OUT_DIR / "zodiac_03_tiger.3mf", "Zodiac 03 Tiger", colors, parts)


def build_zodiac_04_rabbit():
    colors = {
        "white":  ("MoonWhite",   "#FFFDF9"),
        "pink":   ("PeachPink",   "#FFA6C1"),
        "gold":   ("MoonGold",    "#FFD166"),
        "jade":   ("JadeGreen",   "#74C69D"),
        "eye":    ("InkBlack",    "#1D1D1F"),
        "shine":  ("PureWhite",   "#FFFFFF"),
        "base":   ("MoonBase",    "#FFF3B0"),
    }
    parts = []
    add_scalloped_base(parts, 22.5, 3.2, rim_ck="jade", base_ck="base", lobes=14)
    parts.append(("Body", "white", ellipsoid(0, 1.0, 14.2, 13.0, 12.2, 13.0, seg=80, rings=56)))
    parts.append(("Belly", "pink", ellipsoid(0, -7.2, 13.5, 7.6, 5.0, 8.0, seg=48, rings=32)))
    parts.append(("Tail", "white", ellipsoid(0, 13.5, 8.5, 4.5, 4.5, 4.5, seg=32, rings=22)))
    for s in (-1, 1):
        parts.append((f"Foot{'L' if s < 0 else 'R'}", "white",
                      ellipsoid(s * 7.2, -7.0, 5.5, 4.6, 6.0, 3.4, seg=40, rings=26, rot_z=s * 0.25)))
        parts.append((f"Arm{'L' if s < 0 else 'R'}", "white",
                      capsule((s * 11.0, -2.0, 17.5), (s * 4.8, -12.0, 15.0), 3.6, 3.2)))
    # Golden mooncake held in front
    parts.append(("Mooncake", "gold", ellipsoid(0, -13.5, 15.0, 4.2, 2.2, 4.2, seg=36, rings=24)))

    HZ = 37.5
    HRX, HRY, HRZ = 18.5, 17.2, 16.2
    parts.append(("Head", "white", ellipsoid(0, 0, HZ, HRX, HRY, HRZ, seg=88, rings=60)))
    for s in (-1, 1):
        parts.append((f"Ear{'L' if s < 0 else 'R'}", "white",
                      ellipsoid(s * 8.5, 1.0, HZ + 20.5, 4.8, 3.6, 13.0, seg=48, rings=32, rot_y=s * 0.18, rot_x=-0.12)))
        parts.append((f"InnerEar{'L' if s < 0 else 'R'}", "pink",
                      ellipsoid(s * 8.5, -1.2, HZ + 20.0, 2.7, 2.0, 9.2, seg=36, rings=24, rot_y=s * 0.18, rot_x=-0.12)))
    add_chibi_eyes(parts, HRX, HRY, HZ, eye_x=6.5, eye_z_off=1.0, eye_rx=2.6, eye_rz=3.4, lash_ck="eye")
    add_blush(parts, HRX, HRY, HZ, cheek_x=10.8, cheek_z_off=-3.2)
    parts.append(("Nose", "pink", ellipsoid(0, -HRY + 0.1, HZ - 2.2, 1.8, 1.3, 1.3, seg=24, rings=16)))
    write_3mf(OUT_DIR / "zodiac_04_rabbit.3mf", "Zodiac 04 Rabbit", colors, parts)


def build_zodiac_05_dragon():
    colors = {
        "jade":   ("ImperialJade","#2A9D8F"),
        "gold":   ("DragonGold",  "#FFB703"),
        "cream":  ("BellyCream",  "#FFF3B0"),
        "red":    ("PearlRed",    "#E63946"),
        "pink":   ("CheekPink",   "#FF9AA2"),
        "eye":    ("InkBlack",    "#1D1D1F"),
        "shine":  ("PureWhite",   "#FFFFFF"),
        "base":   ("CloudBase",   "#D8F3DC"),
    }
    parts = []
    add_scalloped_base(parts, 22.5, 3.2, rim_ck="gold", base_ck="base", lobes=14)
    parts.append(("Body", "jade", ellipsoid(0, 1.0, 14.5, 13.5, 12.5, 13.2, seg=80, rings=56)))
    parts.append(("Belly", "cream", ellipsoid(0, -7.8, 13.8, 8.2, 5.4, 8.8, seg=48, rings=32)))
    parts.append(("Tail", "jade", tube_curve([(0, 11.0, 8.5), (7.5, 16.5, 10.5), (12.5, 14.0, 16.0)],
                                             [4.8, 3.6, 2.4], seg=30)))
    parts.append(("TailTuft", "gold", ellipsoid(12.8, 13.8, 17.5, 3.2, 3.2, 3.5, seg=28, rings=20)))
    for s in (-1, 1):
        parts.append((f"Foot{'L' if s < 0 else 'R'}", "jade",
                      ellipsoid(s * 7.2, -7.2, 5.6, 4.6, 5.8, 3.5, seg=40, rings=26, rot_z=s * 0.22)))
        parts.append((f"Arm{'L' if s < 0 else 'R'}", "jade",
                      capsule((s * 11.8, -1.8, 18.0), (s * 6.5, -11.5, 15.0), 3.6, 3.2)))
    parts.append(("DragonPearl", "red", ellipsoid(0, -13.5, 15.5, 4.2, 4.2, 4.2, seg=40, rings=28)))

    HZ = 38.2
    HRX, HRY, HRZ = 18.8, 17.2, 16.0
    parts.append(("Head", "jade", ellipsoid(0, 0, HZ, HRX, HRY, HRZ, seg=88, rings=60)))
    for s in (-1, 1):
        parts.append((f"Horn{'L' if s < 0 else 'R'}", "gold",
                      rounded_cone(s * 8.5, -1.0, HZ + 13.5, 2.6, 9.5, r_tip=0.9, rot_y=s * 0.3, rot_x=-0.15)))
        parts.append((f"Whisker{'L' if s < 0 else 'R'}", "gold",
                      capsule((s * 9.5, -15.5, HZ - 3.0), (s * 16.5, -12.5, HZ - 5.5), 0.9, 0.55)))
    add_chibi_eyes(parts, HRX, HRY, HZ, eye_x=6.6, eye_z_off=1.0, eye_rx=2.6, eye_rz=3.4, lash_ck="eye")
    add_blush(parts, HRX, HRY, HZ, cheek_x=11.2, cheek_z_off=-3.2, ck="pink")
    write_3mf(OUT_DIR / "zodiac_05_dragon.3mf", "Zodiac 05 Dragon", colors, parts)


def build_zodiac_06_snake():
    colors = {
        "mint":   ("JadeSnake",   "#74C69D"),
        "cream":  ("BellyCream",  "#FFF3B0"),
        "gold":   ("CrownGold",   "#FFD166"),
        "pink":   ("TonguePink",  "#FF758F"),
        "eye":    ("InkBlack",    "#1D1D1F"),
        "shine":  ("PureWhite",   "#FFFFFF"),
        "base":   ("LotusBase",   "#FFD6E0"),
    }
    parts = []
    add_scalloped_base(parts, 22.5, 3.2, rim_ck="mint", base_ck="base", lobes=14)
    # Coiled snake body
    parts.append(("CoilBottom", "mint", torus(0, 0, 7.2, 10.5, 4.2, seg_u=64, seg_v=28)))
    parts.append(("CoilMid", "mint", torus(0, 0, 14.2, 7.5, 3.8, seg_u=64, seg_v=28)))
    parts.append(("Belly", "cream", ellipsoid(0, -8.5, 13.5, 5.5, 3.5, 6.5, seg=36, rings=24)))
    parts.append(("TailTip", "mint", rounded_cone(11.5, -6.5, 6.0, 3.2, 7.5, r_tip=0.9, rot_x=math.pi / 2, rot_z=-0.6)))

    HZ = 31.5
    HRX, HRY, HRZ = 16.8, 15.8, 14.2
    parts.append(("Head", "mint", ellipsoid(0, -1.0, HZ, HRX, HRY, HRZ, seg=88, rings=60)))
    add_crown(parts, 0, -1.0, HZ + 13.5, r=5.2, h=4.5, ck="gold", gem_ck="pink")
    add_chibi_eyes(parts, HRX, HRY, HZ, eye_x=6.0, eye_z_off=0.5, eye_rx=2.5, eye_rz=3.2, lash_ck="eye")
    add_blush(parts, HRX, HRY, HZ, cheek_x=10.2, cheek_z_off=-3.2, ck="pink")
    parts.append(("Tongue", "pink", capsule((0, -15.5, HZ - 4.5), (0, -19.5, HZ - 6.0), 0.9, 0.6)))
    write_3mf(OUT_DIR / "zodiac_06_snake.3mf", "Zodiac 06 Snake", colors, parts)


if __name__ == "__main__":
    build_zodiac_01_rat()
    build_zodiac_02_ox()
    build_zodiac_03_tiger()
    build_zodiac_04_rabbit()
    build_zodiac_05_dragon()
    build_zodiac_06_snake()
