"""Bonus Festive Batch: 5 Lucky / Lunar New Year Chibi Figurines in .3mf format."""

import math
from pathlib import Path

from chibi_lib import (
    add_blush,
    add_chibi_eyes,
    add_scalloped_base,
    capsule,
    ellipsoid,
    rounded_cone,
    torus,
    write_3mf,
)

OUT_DIR = Path(__file__).parent / "3mf"
OUT_DIR.mkdir(exist_ok=True)


def build_festive_01_daruma():
    colors = {
        "red":    ("DarumaRed",   "#D62828"),
        "cream":  ("FaceCream",   "#FFF5E4"),
        "gold":   ("LuckyGold",   "#FFD166"),
        "pink":   ("CheekPink",   "#FF9AA2"),
        "eye":    ("InkBlack",    "#1D1D1F"),
        "shine":  ("PureWhite",   "#FFFFFF"),
        "base":   ("GoldBase",    "#FFE5A3"),
    }
    parts = []
    add_scalloped_base(parts, 22.5, 3.2, rim_ck="red", base_ck="base", lobes=14)
    parts.append(("Body", "red", ellipsoid(0, 0, 21.5, 18.0, 17.2, 18.5, seg=88, rings=60)))
    parts.append(("Face", "cream", ellipsoid(0, -7.5, 25.5, 13.5, 10.8, 10.5, seg=64, rings=44)))
    parts.append(("GoldBelt", "gold", torus(0, 0, 13.5, 16.5, 1.8, seg_u=64, seg_v=20)))
    for s in (-1, 1):
        parts.append((f"Brow{'L' if s < 0 else 'R'}", "eye",
                      capsule((s * 3.5, -16.2, 31.5), (s * 9.5, -14.8, 30.2), 1.4, 1.1)))
    add_chibi_eyes(parts, 13.5, 17.2, 25.5, eye_x=5.4, eye_z_off=0.2, eye_rx=2.5, eye_rz=3.0)
    add_blush(parts, 13.5, 17.2, 25.5, cheek_x=9.5, cheek_z_off=-3.2, ck="pink")
    write_3mf(OUT_DIR / "festive_01_daruma.3mf", "Chibi Lucky Daruma", colors, parts)


def build_festive_02_lantern():
    colors = {
        "red":    ("LanternRed",  "#E63946"),
        "gold":   ("LanternGold", "#FFB703"),
        "pink":   ("CheekPink",   "#FF9AA2"),
        "eye":    ("InkBlack",    "#1D1D1F"),
        "shine":  ("PureWhite",   "#FFFFFF"),
        "base":   ("CreamBase",   "#FFF3B0"),
    }
    parts = []
    add_scalloped_base(parts, 22.5, 3.2, rim_ck="red", base_ck="base", lobes=14)
    parts.append(("LanternBody", "red", ellipsoid(0, 0, 23.5, 18.2, 17.5, 15.5, seg=88, rings=60)))
    parts.append(("CapBot", "gold", torus(0, 0, 10.5, 10.5, 2.2, seg_u=56, seg_v=20)))
    parts.append(("CapTop", "gold", torus(0, 0, 36.5, 10.5, 2.2, seg_u=56, seg_v=20)))
    parts.append(("Handle", "gold", torus(0, 0, 41.5, 4.5, 1.2, seg_u=40, seg_v=16, rot_x=math.pi / 2)))
    for s in (-1, 1):
        parts.append((f"Arm{'L' if s < 0 else 'R'}", "gold",
                      capsule((s * 16.5, -1.5, 22.0), (s * 19.5, -6.5, 17.5), 2.8, 2.5)))
        parts.append((f"Foot{'L' if s < 0 else 'R'}", "gold",
                      ellipsoid(s * 6.8, -6.5, 5.2, 4.0, 5.0, 2.5, seg=32, rings=20)))
    add_chibi_eyes(parts, 18.2, 17.5, 24.0, eye_x=6.4, eye_z_off=0.5, eye_rx=2.5, eye_rz=3.2)
    add_blush(parts, 18.2, 17.5, 24.0, cheek_x=11.0, cheek_z_off=-3.0, ck="pink")
    write_3mf(OUT_DIR / "festive_02_lantern.3mf", "Chibi Lantern Spirit", colors, parts)


def build_festive_03_liondance():
    colors = {
        "red":    ("LionRed",     "#E63946"),
        "gold":   ("LionGold",    "#FFB703"),
        "white":  ("FluffyWhite", "#FFFDF9"),
        "skin":   ("PeachSkin",   "#FFE5D4"),
        "pink":   ("CheekPink",   "#FF9AA2"),
        "eye":    ("InkBlack",    "#1D1D1F"),
        "shine":  ("PureWhite",   "#FFFFFF"),
        "base":   ("GoldBase",    "#FFE5A3"),
    }
    parts = []
    add_scalloped_base(parts, 22.5, 3.2, rim_ck="red", base_ck="base", lobes=14)
    parts.append(("Body", "red", ellipsoid(0, 1.0, 14.5, 13.5, 12.5, 13.2, seg=80, rings=56)))
    parts.append(("BellyTrim", "white", ellipsoid(0, -7.5, 14.0, 8.5, 5.2, 8.8, seg=48, rings=32)))
    for s in (-1, 1):
        parts.append((f"Foot{'L' if s < 0 else 'R'}", "gold",
                      ellipsoid(s * 7.2, -7.2, 5.6, 4.6, 5.8, 3.5, seg=40, rings=26)))
        parts.append((f"Arm{'L' if s < 0 else 'R'}", "red",
                      capsule((s * 11.8, -1.8, 18.0), (s * 11.0, -8.0, 12.5), 3.6, 3.2)))

    HZ = 38.0
    HRX, HRY, HRZ = 19.2, 17.5, 16.5
    parts.append(("LionHood", "red", ellipsoid(0, 0, HZ, HRX, HRY, HRZ, seg=88, rings=60)))
    parts.append(("Face", "skin", ellipsoid(0, -6.5, HZ - 1.5, 13.5, 11.5, 11.5, seg=56, rings=36)))
    # Fluffy white lion mane puffs around face
    for i in range(10):
        th = 2.0 * math.pi * i / 10.0
        parts.append((f"ManePuff{i}", "white",
                      ellipsoid(14.5 * math.cos(th), -10.5, HZ + 14.0 * math.sin(th),
                                3.6, 3.2, 3.6, seg=24, rings=16)))
    parts.append(("LionHorn", "gold", rounded_cone(0, -4.5, HZ + 14.5, 3.2, 8.5, r_tip=1.0, rot_x=0.35)))
    add_chibi_eyes(parts, HRX, HRY, HZ, eye_x=6.2, eye_z_off=0.2, eye_rx=2.5, eye_rz=3.2)
    add_blush(parts, HRX, HRY, HZ, cheek_x=10.5, cheek_z_off=-3.5, ck="pink")
    write_3mf(OUT_DIR / "festive_03_liondance.3mf", "Chibi Lion Dance", colors, parts)


def build_festive_04_mochi():
    colors = {
        "white":  ("MochiWhite",  "#FFFDF9"),
        "orange": ("YuzuOrange",  "#FF9F1C"),
        "leaf":   ("LeafGreen",   "#52B788"),
        "red":    ("RibbonRed",   "#E63946"),
        "pink":   ("CheekPink",   "#FF9AA2"),
        "eye":    ("InkBlack",    "#1D1D1F"),
        "shine":  ("PureWhite",   "#FFFFFF"),
        "base":   ("WoodStand",   "#DDA15E"),
    }
    parts = []
    add_scalloped_base(parts, 22.5, 3.8, rim_ck="red", base_ck="base", lobes=14)
    parts.append(("MochiBot", "white", ellipsoid(0, 0, 12.5, 17.5, 17.0, 9.5, seg=88, rings=56)))
    parts.append(("MochiTop", "white", ellipsoid(0, 0, 26.5, 13.5, 13.0, 8.2, seg=80, rings=52)))
    parts.append(("Yuzu", "orange", ellipsoid(0, 0, 38.2, 6.2, 6.2, 5.2, seg=48, rings=32)))
    parts.append(("YuzuLeaf", "leaf", ellipsoid(3.2, 0, 43.2, 3.2, 1.4, 1.5, seg=24, rings=16, rot_y=-0.35)))
    add_chibi_eyes(parts, 17.5, 17.0, 12.8, eye_x=5.8, eye_z_off=0.5, eye_rx=2.3, eye_rz=2.8)
    add_blush(parts, 17.5, 17.0, 12.8, cheek_x=10.2, cheek_z_off=-2.2, ck="pink")
    write_3mf(OUT_DIR / "festive_04_mochi.3mf", "Chibi Kagami Mochi", colors, parts)


def build_festive_05_fortune():
    colors = {
        "red":    ("RobeRed",     "#D62828"),
        "gold":   ("IngotGold",   "#FFB703"),
        "skin":   ("PeachSkin",   "#FFE5D4"),
        "dark":   ("HatBlack",    "#2B2D42"),
        "pink":   ("CheekPink",   "#FF9AA2"),
        "eye":    ("InkBlack",    "#1D1D1F"),
        "shine":  ("PureWhite",   "#FFFFFF"),
        "base":   ("GoldBase",    "#FFE5A3"),
    }
    parts = []
    add_scalloped_base(parts, 22.5, 3.2, rim_ck="red", base_ck="base", lobes=14)
    parts.append(("Robe", "red", rounded_cone(0, 0.5, 3.2, 14.5, 22.0, r_tip=6.8, seg=64)))
    parts.append(("GoldTrim", "gold", torus(0, 0.2, 15.5, 11.2, 1.6, seg_u=56, seg_v=18)))
    for s in (-1, 1):
        parts.append((f"Arm{'L' if s < 0 else 'R'}", "red",
                      capsule((s * 9.5, -1.5, 20.5), (s * 5.2, -11.0, 15.5), 3.4, 3.0)))
    parts.append(("Ingot", "gold", ellipsoid(0, -13.2, 15.5, 6.2, 3.4, 3.0, seg=36, rings=24)))

    HZ = 37.5
    HRX, HRY, HRZ = 18.0, 16.6, 15.8
    parts.append(("Head", "skin", ellipsoid(0, 0, HZ, HRX, HRY, HRZ, seg=88, rings=60)))
    # Traditional official hat with golden wings
    parts.append(("HatBody", "dark", ellipsoid(0, 0, HZ + 12.5, 14.5, 13.5, 6.5, seg=56, rings=32)))
    parts.append(("HatBand", "gold", torus(0, 0, HZ + 9.5, 14.0, 1.5, seg_u=56, seg_v=18)))
    for s in (-1, 1):
        parts.append((f"HatWing{'L' if s < 0 else 'R'}", "gold",
                      ellipsoid(s * 18.5, 0, HZ + 12.5, 6.5, 1.5, 2.5, seg=28, rings=18)))
    add_chibi_eyes(parts, HRX, HRY, HZ, eye_x=6.4, eye_z_off=0.5, eye_rx=2.5, eye_rz=3.2)
    add_blush(parts, HRX, HRY, HZ, cheek_x=10.8, cheek_z_off=-3.4, ck="pink")
    write_3mf(OUT_DIR / "festive_05_fortune.3mf", "Chibi God of Fortune", colors, parts)


if __name__ == "__main__":
    build_festive_01_daruma()
    build_festive_02_lantern()
    build_festive_03_liondance()
    build_festive_04_mochi()
    build_festive_05_fortune()
