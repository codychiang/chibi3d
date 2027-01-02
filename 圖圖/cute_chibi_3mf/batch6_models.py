"""Batch 6: 5 more detailed cute Q-version chibi figurines in .3mf format."""

import math
from pathlib import Path

from chibi_lib import (
    add_blush,
    add_chibi_eyes,
    add_flower,
    add_scalloped_base,
    capsule,
    ellipsoid,
    rounded_cone,
    torus,
    write_3mf,
)

OUT_DIR = Path(__file__).parent / "3mf"
OUT_DIR.mkdir(exist_ok=True)


def build_chibi_hedgehog():
    colors = {
        "cream":  ("PeachCream",  "#FFE8D6"),
        "brown":  ("SpikeBrown",  "#7F5539"),
        "gold":   ("AcornGold",   "#DDA15E"),
        "pink":   ("FlowerPink",  "#FF8FAB"),
        "eye":    ("InkBlack",    "#1D1D1F"),
        "shine":  ("PureWhite",   "#FFFFFF"),
        "base":   ("MossBase",    "#D8F3DC"),
    }
    parts = []
    add_scalloped_base(parts, 22.5, 3.2, rim_ck="gold", base_ck="base", lobes=14)

    parts.append(("Body", "cream", ellipsoid(0, -1.0, 14.5, 13.5, 12.5, 13.0, seg=80, rings=56)))
    parts.append(("SpikeShell", "brown", ellipsoid(0, 4.5, 18.5, 15.2, 13.5, 15.5, seg=64, rings=44)))

    # Cute rounded spikes on the back
    for ring_z, rad, count in [(10.0, 14.5, 7), (18.0, 15.2, 8), (26.0, 13.5, 6), (33.0, 9.5, 5)]:
        for i in range(count):
            th = -math.pi * 0.15 + math.pi * 1.3 * (i / max(1, count - 1))
            sx = rad * math.cos(th)
            sy = 4.5 + rad * math.sin(th)
            if sy > 1.0:
                parts.append((f"Spk_{ring_z}_{i}", "brown",
                              rounded_cone(sx, sy, ring_z, 2.8, 5.8, r_tip=1.0, seg=20,
                                           rot_x=-(math.pi / 2 - 0.3), rot_z=th - math.pi / 2)))

    for s in (-1, 1):
        parts.append((f"Foot{'L' if s < 0 else 'R'}", "cream",
                      ellipsoid(s * 7.0, -7.2, 5.6, 4.5, 5.8, 3.4, seg=40, rings=26, rot_z=s * 0.2)))
        parts.append((f"Arm{'L' if s < 0 else 'R'}", "cream",
                      capsule((s * 11.2, -2.5, 17.5), (s * 5.2, -11.8, 14.5), 3.4, 3.0)))

    # Acorn held in front
    parts.append(("AcornNut", "gold", ellipsoid(0, -13.5, 14.5, 3.6, 3.6, 4.2, seg=32, rings=22)))
    parts.append(("AcornCap", "brown", ellipsoid(0, -13.5, 17.2, 4.0, 4.0, 2.2, seg=32, rings=18)))

    HZ = 36.5
    HRX, HRY, HRZ = 18.2, 17.0, 15.5
    parts.append(("Head", "cream", ellipsoid(0, -1.5, HZ, HRX, HRY, HRZ, seg=88, rings=60)))
    parts.append(("HairCap", "brown", ellipsoid(0, 2.5, HZ + 2.5, 18.5, 16.0, 15.2, seg=64, rings=44)))
    for s in (-1, 1):
        parts.append((f"Ear{'L' if s < 0 else 'R'}", "cream",
                      ellipsoid(s * 14.5, -1.5, HZ + 9.5, 4.2, 2.8, 4.5, seg=32, rings=22)))

    parts.append(("Nose", "brown", ellipsoid(0, -HRY - 1.5, HZ - 2.0, 2.2, 1.8, 1.6, seg=24, rings=16)))
    add_chibi_eyes(parts, HRX, HRY, HZ, eye_x=6.6, eye_z_off=0.8, eye_rx=2.5, eye_rz=3.2)
    add_blush(parts, HRX, HRY, HZ, cheek_x=11.0, cheek_z_off=-3.0)
    add_flower(parts, -7.5, -5.0, HZ + 14.2, petal_ck="pink", center_ck="gold", scale=0.95, prefix="HeadFlower")

    write_3mf(OUT_DIR / "chibi_hedgehog.3mf", "Chibi Flower Hedgehog", colors, parts)


def build_chibi_deer():
    colors = {
        "tan":    ("FawnTan",     "#E09F67"),
        "cream":  ("FawnCream",   "#FFF5E4"),
        "antler": ("AntlerWood",  "#7F5539"),
        "pink":   ("SakuraPink",  "#FF8FAB"),
        "leaf":   ("LeafGreen",   "#52B788"),
        "eye":    ("InkBlack",    "#1D1D1F"),
        "shine":  ("PureWhite",   "#FFFFFF"),
        "base":   ("SakuraBase",  "#FFD6E0"),
    }
    parts = []
    add_scalloped_base(parts, 22.5, 3.2, rim_ck="pink", base_ck="base", lobes=14)

    parts.append(("Body", "tan", ellipsoid(0, 1.0, 14.5, 13.0, 12.2, 13.0, seg=80, rings=56)))
    parts.append(("Belly", "cream", ellipsoid(0, -7.5, 13.8, 7.8, 5.2, 8.2, seg=48, rings=32)))
    parts.append(("Tail", "cream", ellipsoid(0, 13.8, 10.5, 3.5, 3.5, 3.5, seg=28, rings=18)))
    # Fawn spots on back
    for sx, sy, sz in ((-6.5, 10.5, 17.0), (6.5, 10.5, 16.5), (0.0, 12.5, 13.5)):
        parts.append((f"Spot_{sx}", "cream", ellipsoid(sx, sy, sz, 2.2, 1.4, 2.2, seg=20, rings=14)))

    for s in (-1, 1):
        parts.append((f"Foot{'L' if s < 0 else 'R'}", "antler",
                      ellipsoid(s * 7.0, -7.2, 5.6, 4.4, 5.6, 3.4, seg=40, rings=26, rot_z=s * 0.2)))
        parts.append((f"Arm{'L' if s < 0 else 'R'}", "tan",
                      capsule((s * 11.2, -1.8, 18.0), (s * 10.2, -8.5, 11.8), 3.5, 3.0)))

    parts.append(("LeafCollar", "leaf", torus(0, 0, 24.8, 10.2, 1.8, seg_u=56, seg_v=20)))

    HZ = 38.5
    HRX, HRY, HRZ = 18.6, 17.2, 16.0
    parts.append(("Head", "tan", ellipsoid(0, 0, HZ, HRX, HRY, HRZ, seg=88, rings=60)))
    parts.append(("Muzzle", "cream", ellipsoid(0, -HRY + 0.5, HZ - 3.0, 6.2, 4.0, 4.0, seg=40, rings=28)))
    parts.append(("Nose", "antler", ellipsoid(0, -HRY - 2.8, HZ - 1.8, 2.0, 1.4, 1.3, seg=24, rings=16)))

    for s in (-1, 1):
        parts.append((f"Ear{'L' if s < 0 else 'R'}", "tan",
                      ellipsoid(s * 15.5, 0.5, HZ + 7.5, 5.2, 2.5, 3.2, seg=32, rings=22, rot_z=s * 0.35)))
        # Branched antlers
        parts.append((f"AntMain{'L' if s < 0 else 'R'}", "antler",
                      capsule((s * 7.5, 0, HZ + 13.5), (s * 12.5, 0, HZ + 24.5), 1.4, 1.1)))
        parts.append((f"AntBranch{'L' if s < 0 else 'R'}", "antler",
                      capsule((s * 10.0, 0, HZ + 19.0), (s * 7.5, -2.0, HZ + 24.5), 1.0, 0.8)))

    add_flower(parts, 11.5, -1.5, HZ + 21.5, petal_ck="pink", center_ck="cream", scale=0.85, prefix="AntFlower")
    add_chibi_eyes(parts, HRX, HRY, HZ, eye_x=6.6, eye_z_off=0.8, eye_rx=2.6, eye_rz=3.4, lash_ck="eye")
    add_blush(parts, HRX, HRY, HZ, cheek_x=11.0, cheek_z_off=-3.2)

    write_3mf(OUT_DIR / "chibi_deer.3mf", "Chibi Blossom Fawn", colors, parts)


def build_chibi_knight():
    colors = {
        "steel":  ("SilverArmor", "#C8D3E0"),
        "dark":   ("VisorSlit",   "#2B2D42"),
        "gold":   ("RoyalGold",   "#FFB703"),
        "red":    ("PlumeRed",    "#E63946"),
        "blue":   ("ShieldBlue",  "#3A86FF"),
        "shine":  ("PureWhite",   "#FFFFFF"),
        "base":   ("StoneBase",   "#B8C0CC"),
    }
    parts = []
    add_scalloped_base(parts, 22.5, 3.2, rim_ck="gold", base_ck="base", lobes=14)

    parts.append(("ArmorBody", "steel", ellipsoid(0, 0.5, 15.0, 13.5, 12.2, 13.0, seg=80, rings=56)))
    parts.append(("Belt", "gold", torus(0, 0.5, 12.0, 13.0, 1.5, seg_u=64, seg_v=18)))
    parts.append(("Cape", "red", ellipsoid(0, 10.5, 14.5, 11.5, 4.2, 11.5, seg=48, rings=32)))

    for s in (-1, 1):
        parts.append((f"Boot{'L' if s < 0 else 'R'}", "steel",
                      ellipsoid(s * 6.8, -6.5, 5.6, 4.6, 5.8, 3.5, seg=40, rings=26)))
        parts.append((f"Pauldron{'L' if s < 0 else 'R'}", "gold",
                      ellipsoid(s * 12.5, 0.0, 22.5, 4.8, 4.8, 4.2, seg=32, rings=22)))
        parts.append((f"Arm{'L' if s < 0 else 'R'}", "steel",
                      capsule((s * 12.5, -1.0, 21.0), (s * 12.8, -8.5, 14.5), 3.6, 3.2)))

    # Mini Shield (left) & Sword (right)
    parts.append(("Shield", "blue", ellipsoid(-13.5, -9.5, 14.5, 6.2, 2.2, 7.5, seg=40, rings=26, rot_z=0.35)))
    parts.append(("ShieldTrim", "gold", ellipsoid(-13.5, -10.2, 14.5, 2.8, 1.8, 3.2, seg=28, rings=18, rot_z=0.35)))
    parts.append(("SwordHilt", "gold", capsule((12.8, -8.5, 14.5), (14.5, -10.5, 18.5), 1.2, 1.2)))
    parts.append(("SwordGuard", "gold", capsule((11.5, -10.0, 18.5), (17.5, -10.0, 18.5), 1.1, 1.1)))
    parts.append(("SwordBlade", "steel", rounded_cone(14.5, -10.5, 18.8, 1.8, 12.0, r_tip=0.6, seg=24, rot_x=0.15)))

    HZ = 38.0
    parts.append(("Helmet", "steel", ellipsoid(0, 0, HZ, 18.5, 17.5, 16.8, seg=88, rings=60)))
    parts.append(("HelmetVisor", "dark", ellipsoid(0, -6.5, HZ - 1.5, 14.2, 13.0, 8.2, seg=60, rings=36)))
    parts.append(("HelmetTrim", "gold", torus(0, 0, HZ + 5.5, 17.2, 1.4, seg_u=64, seg_v=18)))

    # Cute glowing chibi eyes inside visor
    add_chibi_eyes(parts, 14.5, 14.0, HZ - 1.5, eye_x=5.6, eye_z_off=0.0, eye_rx=2.2, eye_rz=2.8, eye_ck="gold", shine_ck="shine")

    # Plume on top
    parts.append(("PlumeHolder", "gold", capsule((0, 0, HZ + 15.5), (0, 0, HZ + 19.0), 2.4, 2.2)))
    parts.append(("Plume", "red", ellipsoid(0, 3.5, HZ + 22.0, 4.2, 9.5, 5.2, seg=40, rings=26, rot_x=0.25)))

    write_3mf(OUT_DIR / "chibi_knight.3mf", "Chibi Mini Knight", colors, parts)


def build_chibi_boba():
    colors = {
        "tea":    ("MilkTea",     "#E6CCB2"),
        "foam":   ("CreamFoam",   "#FFFDF9"),
        "boba":   ("Tapioca",     "#2B1E1A"),
        "straw":  ("PinkStraw",   "#FF758F"),
        "pink":   ("CheekPink",   "#FF9AA2"),
        "shine":  ("PureWhite",   "#FFFFFF"),
        "base":   ("MatchaBase",  "#D8F3DC"),
    }
    parts = []
    add_scalloped_base(parts, 22.5, 3.2, rim_ck="straw", base_ck="base", lobes=14)

    # Cup body (rounded tapered cone)
    parts.append(("Cup", "tea", rounded_cone(0, 0, 3.2, 13.5, 36.0, r_tip=16.5, seg=80)))
    # Creamy foam lid
    parts.append(("FoamLid", "foam", ellipsoid(0, 0, 38.5, 17.5, 17.5, 5.5, seg=72, rings=36)))
    for i in range(8):
        th = 2.0 * math.pi * i / 8.0
        parts.append((f"FoamDrip{i}", "foam",
                      ellipsoid(16.2 * math.cos(th), 16.2 * math.sin(th), 34.5, 3.2, 3.2, 4.5, seg=24, rings=16)))

    # Pink boba straw on top
    parts.append(("Straw", "straw", capsule((4.5, -2.5, 38.0), (8.5, -4.5, 55.0), 2.6, 2.6)))

    # Tapioca pearls peeking out around bottom of cup
    for i in range(10):
        th = 2.0 * math.pi * i / 10.0
        parts.append((f"Boba{i}", "boba",
                      ellipsoid(13.2 * math.cos(th), 13.2 * math.sin(th), 7.5 + (i % 2) * 3.0,
                                2.4, 2.4, 2.4, seg=24, rings=16)))

    # Stubby arms & feet
    for s in (-1, 1):
        parts.append((f"Foot{'L' if s < 0 else 'R'}", "tea",
                      ellipsoid(s * 6.8, -11.5, 5.2, 3.6, 4.2, 2.4, seg=32, rings=20)))
        parts.append((f"Arm{'L' if s < 0 else 'R'}", "tea",
                      capsule((s * 14.5, -1.5, 22.0), (s * 17.5, -6.5, 17.5), 3.0, 2.6)))

    add_chibi_eyes(parts, 15.8, 15.8, 25.5, eye_x=5.8, eye_z_off=0.0, eye_rx=2.4, eye_rz=3.0, eye_ck="boba")
    add_blush(parts, 15.8, 15.8, 25.5, cheek_x=10.2, cheek_z_off=-3.2, ck="pink")

    write_3mf(OUT_DIR / "chibi_boba.3mf", "Chibi Boba Tea Spirit", colors, parts)


def build_chibi_capybara():
    colors = {
        "brown":  ("CapyBrown",   "#A47148"),
        "dark":   ("NoseBrown",   "#583101"),
        "orange": ("YuzuOrange",  "#FF9F1C"),
        "leaf":   ("LeafGreen",   "#52B788"),
        "pink":   ("CheekPink",   "#FF9AA2"),
        "water":  ("OnsenAqua",   "#90E0EF"),
        "wood":   ("TubWood",     "#DDA15E"),
        "shine":  ("PureWhite",   "#FFFFFF"),
    }
    parts = []
    # Wooden onsen tub base + aqua water surface
    parts.append(("TubBase", "wood", ellipsoid(0, 0, 4.5, 22.5, 22.5, 4.5, seg=80, rings=32)))
    parts.append(("Water", "water", ellipsoid(0, 0, 7.5, 20.5, 20.5, 2.2, seg=72, rings=24)))

    # Chubby capybara body sitting in the onsen
    parts.append(("Body", "brown", ellipsoid(0, 1.5, 15.5, 14.8, 14.2, 12.5, seg=80, rings=56)))
    for s in (-1, 1):
        parts.append((f"Arm{'L' if s < 0 else 'R'}", "brown",
                      capsule((s * 12.5, -4.5, 17.5), (s * 10.0, -11.5, 12.5), 3.6, 3.2)))

    # Capybara head (slightly loaf-shaped & chill!)
    HZ = 34.5
    HRX, HRY, HRZ = 17.5, 18.8, 14.5
    parts.append(("Head", "brown", ellipsoid(0, -1.0, HZ, HRX, HRY, HRZ, seg=88, rings=60)))
    parts.append(("Snout", "dark", ellipsoid(0, -16.5, HZ - 1.5, 8.2, 5.2, 6.2, seg=48, rings=32)))

    for s in (-1, 1):
        parts.append((f"Ear{'L' if s < 0 else 'R'}", "brown",
                      ellipsoid(s * 13.5, 2.5, HZ + 10.5, 3.5, 2.4, 3.8, seg=28, rings=20)))
        # Chill half-closed cute eyes
        parts.append((f"Eye{'L' if s < 0 else 'R'}", "dark",
                      ellipsoid(s * 7.2, -16.2, HZ + 2.5, 2.4, 1.4, 1.1, seg=24, rings=16)))

    add_blush(parts, HRX, HRY, HZ, cheek_x=11.5, cheek_z_off=-2.0, ck="pink")

    # Iconic yuzu tangerine + leaf balanced on top of head!
    parts.append(("Yuzu", "orange", ellipsoid(0, -1.0, HZ + 18.5, 5.2, 5.2, 4.6, seg=40, rings=28)))
    parts.append(("YuzuLeaf", "leaf", ellipsoid(2.5, -1.0, HZ + 23.2, 2.8, 1.2, 1.4, seg=24, rings=16, rot_y=-0.35)))

    write_3mf(OUT_DIR / "chibi_capybara.3mf", "Chibi Onsen Capybara", colors, parts)


if __name__ == "__main__":
    build_chibi_hedgehog()
    build_chibi_deer()
    build_chibi_knight()
    build_chibi_boba()
    build_chibi_capybara()
