"""Ultra-Detailed Chibi Batch 3: Pirate Bear, Gamer Bunny, Barista Shiba, Gardener Hedgehog, Diver Penguin."""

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


def build_detail_11_pirate():
    colors = {
        "bear":   ("WarmBear",    "#C68B59"),
        "cream":  ("MilkCream",   "#F6E7CB"),
        "coat":   ("PirateRed",   "#B5172E"),
        "navy":   ("HatNavy",     "#1D2D44"),
        "gold":   ("TreasureGold","#FFD166"),
        "dark":   ("BootBlack",   "#1D1D1F"),
        "pink":   ("CheekPink",   "#FF9AA2"),
        "shine":  ("PureWhite",   "#FFFFFF"),
        "base":   ("SandBase",    "#F4E2B8"),
    }
    parts = []
    add_scalloped_base(parts, 23.0, 3.2, rim_ck="gold", base_ck="base", lobes=14)
    # Scattered gold coins on sandy base
    for cx, cy in ((-14.5, -10.5), (14.0, -11.0), (-11.0, 12.5)):
        parts.append((f"Coin_{cx}", "gold", ellipsoid(cx, cy, 3.6, 2.0, 2.0, 0.7, seg=24, rings=12)))

    parts.append(("Coat", "coat", ellipsoid(0, 1.0, 14.5, 13.5, 12.5, 13.0, seg=80, rings=56)))
    parts.append(("Shirt", "cream", ellipsoid(0, -7.8, 15.0, 7.5, 4.8, 8.2, seg=44, rings=28)))
    parts.append(("Belt", "dark", torus(0, 0.5, 13.0, 13.4, 1.5, seg_u=64, seg_v=18)))
    parts.append(("Buckle", "gold", ellipsoid(0, -13.2, 13.0, 2.6, 1.2, 2.2, seg=24, rings=14)))
    for s in (-1, 1):
        parts.append((f"Boot{'L' if s < 0 else 'R'}", "dark",
                      ellipsoid(s * 7.2, -7.0, 5.6, 4.6, 5.8, 3.4, seg=40, rings=26)))
        parts.append((f"Arm{'L' if s < 0 else 'R'}", "coat",
                      capsule((s * 12.0, -1.5, 19.0), (s * 12.5, -8.5, 14.0), 3.6, 3.2)))
        parts.append((f"Cuff{'L' if s < 0 else 'R'}", "gold",
                      torus(s * 12.2, -7.2, 14.8, 3.3, 0.8, seg_u=28, seg_v=12)))

    # Cutlass sword in right hand
    parts.append(("SwordGuard", "gold", ellipsoid(12.8, -9.5, 15.5, 2.2, 2.2, 1.4, seg=24, rings=14)))
    parts.append(("SwordBlade", "shine",
                  tube_curve([(12.8, -9.5, 16.5), (14.5, -11.5, 23.0), (13.0, -12.5, 29.0)], [1.2, 1.0, 0.4], seg=20)))

    HZ = 38.5
    HRX, HRY, HRZ = 19.0, 17.4, 16.2
    parts.append(("Head", "bear", ellipsoid(0, 0, HZ, HRX, HRY, HRZ, seg=88, rings=60)))
    for s in (-1, 1):
        parts.append((f"Ear{'L' if s < 0 else 'R'}", "bear",
                      ellipsoid(s * 14.2, 0.5, HZ + 12.5, 5.4, 3.5, 5.4, seg=40, rings=28)))
    parts.append(("Muzzle", "cream", ellipsoid(0, -HRY + 0.5, HZ - 3.2, 6.2, 4.2, 4.6, seg=40, rings=28)))
    parts.append(("Nose", "dark", ellipsoid(0, -HRY - 3.0, HZ - 1.8, 2.3, 1.5, 1.5, seg=24, rings=16)))

    # Right eye normal, Left eye has Pirate Eye Patch!
    add_chibi_eyes(parts, HRX, HRY, HZ, eye_x=6.8, eye_z_off=1.2, eye_rx=2.5, eye_rz=3.1, eye_ck="dark")
    parts.append(("EyePatch", "dark", ellipsoid(-6.8, -16.2, HZ + 1.2, 3.6, 1.8, 3.6, seg=28, rings=18)))
    parts.append(("PatchStrap", "dark", capsule((-14.5, -9.5, HZ + 5.5), (12.5, -11.5, HZ - 1.5), 0.75, 0.75)))
    add_blush(parts, HRX, HRY, HZ, cheek_x=11.5, cheek_z_off=-2.8, ck="pink")

    # Tricorne Pirate Hat + Gold Skull Emblem
    parts.append(("HatCrown", "navy", ellipsoid(0, 0, HZ + 14.5, 13.5, 13.0, 6.5, seg=56, rings=32)))
    for i in range(3):
        th = 2.0 * math.pi * i / 3.0 + math.pi / 6.0
        parts.append((f"Tricorne{i}", "navy",
                      ellipsoid(9.5 * math.cos(th), 9.5 * math.sin(th), HZ + 14.0, 12.5, 4.2, 4.8,
                                seg=36, rings=20, rot_z=th + math.pi / 2)))
    parts.append(("Skull", "gold", ellipsoid(0, -13.5, HZ + 15.0, 2.6, 1.4, 2.6, seg=24, rings=16)))

    write_3mf(OUT_DIR / "detail_11_pirate.3mf", "Detailed Pirate Bear", colors, parts)


def build_detail_12_gamer():
    colors = {
        "fur":    ("SnowWhite",   "#FFFDF9"),
        "hoodie": ("GamerBlue",   "#4CC9F0"),
        "pink":   ("NeonPink",    "#FF70A6"),
        "dark":   ("PadBlack",    "#212529"),
        "gold":   ("BtnGold",     "#FFD166"),
        "mint":   ("BtnMint",     "#06D6A0"),
        "eye":    ("InkBlack",    "#1D1D1F"),
        "shine":  ("PureWhite",   "#FFFFFF"),
        "base":   ("CyberBase",   "#3A0CA3"),
    }
    parts = []
    add_scalloped_base(parts, 23.0, 3.2, rim_ck="hoodie", base_ck="base", lobes=16)

    parts.append(("Hoodie", "hoodie", ellipsoid(0, 1.0, 15.0, 13.5, 12.5, 13.0, seg=80, rings=56)))
    parts.append(("Pocket", "pink", ellipsoid(0, -10.5, 11.5, 6.8, 2.8, 3.8, seg=36, rings=22)))
    for s in (-1, 1):
        parts.append((f"Sneaker{'L' if s < 0 else 'R'}", "pink",
                      ellipsoid(s * 7.0, -6.5, 5.5, 4.5, 5.8, 3.0, seg=40, rings=24)))
        parts.append((f"Arm{'L' if s < 0 else 'R'}", "hoodie",
                      capsule((s * 11.8, -1.5, 19.5), (s * 7.5, -12.5, 16.5), 3.6, 3.0)))

    # Detailed Gamepad Controller held in front
    GX, GY, GZ = 0.0, -14.8, 17.0
    parts.append(("PadBody", "dark", ellipsoid(GX, GY, GZ, 7.2, 2.4, 3.6, seg=44, rings=24)))
    for s in (-1, 1):
        parts.append((f"Grip{'L' if s < 0 else 'R'}", "dark",
                      ellipsoid(GX + s * 6.2, GY, GZ - 2.2, 2.4, 2.2, 3.0, seg=24, rings=16, rot_y=s * 0.25)))
        parts.append((f"Stick{'L' if s < 0 else 'R'}", "hoodie",
                      ellipsoid(GX + s * 2.2, GY - 2.2, GZ - 0.8, 1.1, 0.9, 1.1, seg=18, rings=12)))
    for dx, dz, ck in [(3.8, 1.0, "pink"), (5.0, 0.0, "gold"), (3.8, -1.0, "mint"), (2.6, 0.0, "hoodie")]:
        parts.append((f"ABXY_{ck}", ck, ellipsoid(GX + dx, GY - 2.2, GZ + dz, 0.65, 0.6, 0.65, seg=14, rings=10)))

    HZ = 37.8
    HRX, HRY, HRZ = 18.5, 17.2, 16.0
    parts.append(("Head", "fur", ellipsoid(0, 0, HZ, HRX, HRY, HRZ, seg=88, rings=60)))
    for s in (-1, 1):
        parts.append((f"Ear{'L' if s < 0 else 'R'}", "fur",
                      ellipsoid(s * 8.5, 1.0, HZ + 20.5, 4.8, 3.6, 13.0, seg=48, rings=32, rot_y=s * 0.18, rot_x=-0.12)))
        parts.append((f"InnerEar{'L' if s < 0 else 'R'}", "pink",
                      ellipsoid(s * 8.5, -1.2, HZ + 20.0, 2.7, 2.0, 9.2, seg=36, rings=24, rot_y=s * 0.18, rot_x=-0.12)))
        # Gaming Headset Cups + Mic Boom
        parts.append((f"Cup{'L' if s < 0 else 'R'}", "dark",
                      ellipsoid(s * 18.8, 0.0, HZ, 3.0, 5.5, 5.5, seg=36, rings=24)))
        parts.append((f"CupGlow{'L' if s < 0 else 'R'}", "pink",
                      torus(s * 20.0, 0.0, HZ, 4.2, 0.8, seg_u=36, seg_v=14, rot_y=math.pi / 2)))
    parts.append(("MicBoom", "dark", capsule((-18.8, -3.0, HZ - 2.0), (-9.5, -15.5, HZ - 4.5), 0.7, 0.6)))
    parts.append(("MicTip", "pink", ellipsoid(-9.0, -16.0, HZ - 4.5, 1.3, 1.3, 1.3, seg=18, rings=12)))

    add_chibi_eyes(parts, HRX, HRY, HZ, eye_x=6.5, eye_z_off=1.0, eye_rx=2.6, eye_rz=3.4, iris_ck="hoodie", lash_ck="eye")
    add_blush(parts, HRX, HRY, HZ, cheek_x=10.8, cheek_z_off=-3.2, ck="pink")
    parts.append(("Nose", "pink", ellipsoid(0, -HRY + 0.1, HZ - 2.2, 1.8, 1.3, 1.3, seg=24, rings=16)))

    write_3mf(OUT_DIR / "detail_12_gamer.3mf", "Detailed Gamer Bunny", colors, parts)


def build_detail_13_barista():
    colors = {
        "tan":    ("ShibaTan",    "#E59A54"),
        "cream":  ("ShibaCream",  "#FFF5E4"),
        "green":  ("ApronGreen",  "#2D6A4F"),
        "brown":  ("CoffeeBrown", "#6F4E37"),
        "gold":   ("PastryGold",  "#DDA15E"),
        "pink":   ("CheekPink",   "#FF9AA2"),
        "eye":    ("InkBlack",    "#1D1D1F"),
        "shine":  ("PureWhite",   "#FFFFFF"),
        "base":   ("CafeBase",    "#EDE0D4"),
    }
    parts = []
    add_scalloped_base(parts, 23.0, 3.2, rim_ck="brown", base_ck="base", lobes=14)
    # Croissant on cafe base
    parts.append(("Croissant", "gold",
                  torus(-13.5, -10.5, 4.5, 3.0, 1.4, seg_u=28, seg_v=14, arc=math.pi * 1.1)))

    parts.append(("Body", "tan", ellipsoid(0, 1.0, 14.5, 13.5, 12.5, 13.2, seg=80, rings=56)))
    parts.append(("Apron", "green", ellipsoid(0, -6.5, 14.2, 10.2, 7.2, 9.5, seg=52, rings=36)))
    parts.append(("NameTag", "gold", ellipsoid(-4.5, -12.5, 19.5, 2.2, 0.9, 1.3, seg=20, rings=12)))
    add_bow(parts, 0, -10.5, 24.5, scale=0.85, ck="brown", prefix="Bow")

    for s in (-1, 1):
        parts.append((f"Foot{'L' if s < 0 else 'R'}", "cream",
                      ellipsoid(s * 7.2, -7.2, 5.6, 4.6, 5.8, 3.5, seg=40, rings=26)))
        parts.append((f"Arm{'L' if s < 0 else 'R'}", "tan",
                      capsule((s * 11.8, -1.8, 18.5), (s * 7.5, -12.5, 16.5), 3.6, 3.2)))

    # Latte Art Cup + Saucer held in front
    LX, LY, LZ = 0.0, -15.5, 16.5
    parts.append(("Saucer", "shine", ellipsoid(LX, LY, LZ, 6.2, 6.2, 1.0, seg=40, rings=16)))
    parts.append(("Cup", "shine", ellipsoid(LX, LY, LZ + 2.8, 4.2, 4.2, 2.8, seg=36, rings=22)))
    parts.append(("Coffee", "brown", ellipsoid(LX, LY, LZ + 4.8, 3.6, 3.6, 0.8, seg=32, rings=14)))
    parts.append(("LatteHeart", "cream", ellipsoid(LX, LY - 0.5, LZ + 5.3, 1.5, 1.5, 0.5, seg=20, rings=12)))

    HZ = 38.5
    HRX, HRY, HRZ = 19.0, 17.4, 16.0
    parts.append(("Head", "tan", ellipsoid(0, 0, HZ, HRX, HRY, HRZ, seg=88, rings=60)))
    parts.append(("CheekCream", "cream", ellipsoid(0, -7.5, HZ - 4.2, 14.2, 10.8, 9.2, seg=52, rings=36)))
    parts.append(("Muzzle", "cream", ellipsoid(0, -HRY + 0.5, HZ - 3.0, 5.6, 4.2, 4.0, seg=40, rings=28)))
    parts.append(("Nose", "eye", ellipsoid(0, -HRY - 3.0, HZ - 1.8, 2.1, 1.4, 1.4, seg=24, rings=16)))
    for s in (-1, 1):
        parts.append((f"Ear{'L' if s < 0 else 'R'}", "tan",
                      rounded_cone(s * 12.2, 0.5, HZ + 10.5, 5.5, 10.0, r_tip=1.4, rot_y=s * 0.42)))
        parts.append((f"InnerEar{'L' if s < 0 else 'R'}", "cream",
                      rounded_cone(s * 12.2, -2.0, HZ + 10.3, 3.2, 6.8, r_tip=0.9, rot_y=s * 0.42)))

    # Barista Flat Cap
    parts.append(("CapCrown", "green", ellipsoid(0, 1.0, HZ + 14.2, 13.5, 14.5, 4.8, seg=56, rings=28)))
    parts.append(("CapVisor", "green", ellipsoid(0, -10.5, HZ + 12.2, 10.5, 6.5, 1.4, seg=36, rings=16, rot_x=0.15)))

    add_chibi_eyes(parts, HRX, HRY, HZ, eye_x=6.8, eye_z_off=1.0, eye_rx=2.5, eye_rz=3.2)
    add_blush(parts, HRX, HRY, HZ, cheek_x=11.5, cheek_z_off=-3.2, ck="pink")
    write_3mf(OUT_DIR / "detail_13_barista.3mf", "Detailed Barista Shiba", colors, parts)


def build_detail_14_gardener():
    colors = {
        "cream":  ("PeachCream",  "#FFE8D6"),
        "brown":  ("SpikeBrown",  "#7F5539"),
        "denim":  ("GardenBlue",  "#457B9D"),
        "straw":  ("HatStraw",    "#F4D35E"),
        "copper": ("CanCopper",   "#E07A5F"),
        "pink":   ("FlowerPink",  "#FF8FAB"),
        "green":  ("LeafGreen",   "#52B788"),
        "eye":    ("InkBlack",    "#1D1D1F"),
        "shine":  ("PureWhite",   "#FFFFFF"),
        "base":   ("GardenBase",  "#D8F3DC"),
    }
    parts = []
    add_scalloped_base(parts, 23.0, 3.2, rim_ck="green", base_ck="base", lobes=14)
    # 3 blooming flowers on the garden base
    add_flower(parts, -14.5, -10.0, 4.8, petal_ck="pink", center_ck="straw", scale=0.85, prefix="BaseFlw1", rot_x=0.8)
    add_flower(parts, 14.5, -10.5, 4.8, petal_ck="straw", center_ck="copper", scale=0.8, prefix="BaseFlw2", rot_x=0.8)

    parts.append(("Body", "cream", ellipsoid(0, -1.0, 14.5, 13.5, 12.5, 13.0, seg=80, rings=56)))
    parts.append(("Overalls", "denim", ellipsoid(0, -1.5, 13.5, 13.8, 12.8, 9.2, seg=64, rings=40)))
    parts.append(("SpikeShell", "brown", ellipsoid(0, 5.5, 18.5, 14.5, 12.5, 14.5, seg=56, rings=36)))
    for s in (-1, 1):
        parts.append((f"Foot{'L' if s < 0 else 'R'}", "brown",
                      ellipsoid(s * 7.0, -7.2, 5.6, 4.5, 5.8, 3.4, seg=40, rings=26)))
        parts.append((f"Arm{'L' if s < 0 else 'R'}", "cream",
                      capsule((s * 11.2, -2.5, 18.0), (s * 12.0, -9.5, 14.5), 3.4, 3.0)))

    # Copper Watering Can in right hand
    WX, WY, WZ = 13.5, -11.5, 14.5
    parts.append(("CanBody", "copper", ellipsoid(WX, WY, WZ, 3.8, 3.8, 4.2, seg=32, rings=22)))
    parts.append(("CanSpout", "copper", capsule((WX - 2.5, WY - 2.0, WZ), (WX - 7.5, WY - 5.5, WZ + 4.5), 1.0, 0.6)))
    parts.append(("CanRose", "straw", ellipsoid(WX - 7.8, WY - 5.8, WZ + 4.8, 1.4, 1.4, 1.0, seg=20, rings=12)))

    HZ = 36.5
    HRX, HRY, HRZ = 18.2, 17.0, 15.5
    parts.append(("Head", "cream", ellipsoid(0, -1.5, HZ, HRX, HRY, HRZ, seg=88, rings=60)))
    parts.append(("Nose", "brown", ellipsoid(0, -HRY - 1.5, HZ - 2.0, 2.2, 1.8, 1.6, seg=24, rings=16)))
    add_chibi_eyes(parts, HRX, HRY, HZ, eye_x=6.6, eye_z_off=0.8, eye_rx=2.5, eye_rz=3.2)
    add_blush(parts, HRX, HRY, HZ, cheek_x=11.0, cheek_z_off=-3.0, ck="pink")

    # Wide Straw Sun Hat + Pink Ribbon
    parts.append(("StrawBrim", "straw", ellipsoid(0, -1.0, HZ + 11.8, 24.5, 23.5, 2.0, seg=72, rings=22)))
    parts.append(("StrawCrown", "straw", ellipsoid(0, -1.0, HZ + 15.5, 14.5, 14.0, 6.2, seg=56, rings=30)))
    parts.append(("HatRibbon", "pink", torus(0, -1.0, HZ + 13.5, 14.2, 1.5, seg_u=56, seg_v=18)))
    add_flower(parts, -12.5, -10.5, HZ + 13.5, petal_ck="pink", center_ck="straw", scale=0.85, prefix="HatFlw")

    write_3mf(OUT_DIR / "detail_14_gardener.3mf", "Detailed Gardener Hedgehog", colors, parts)


def build_detail_15_diver():
    colors = {
        "suit":   ("DiverYellow", "#FFB703"),
        "brass":  ("HelmetBrass", "#DDA15E"),
        "glass":  ("PortholeCyan","#48CAE4"),
        "slate":  ("PenguinBlue", "#3D5A80"),
        "orange": ("FlipperOrange","#FB5607"),
        "pink":   ("CheekPink",   "#FF9AA2"),
        "eye":    ("InkBlack",    "#1D1D1F"),
        "shine":  ("PureWhite",   "#FFFFFF"),
        "base":   ("OceanBase",   "#90E0EF"),
    }
    parts = []
    add_scalloped_base(parts, 23.0, 3.2, rim_ck="orange", base_ck="base", lobes=14)

    parts.append(("Suit", "suit", ellipsoid(0, 0.5, 15.5, 14.2, 13.2, 14.2, seg=80, rings=56)))
    parts.append(("Belt", "brass", torus(0, 0.5, 12.5, 14.0, 1.6, seg_u=64, seg_v=18)))
    # Twin Oxygen Tanks on back
    for s in (-1, 1):
        parts.append((f"Tank{'L' if s < 0 else 'R'}", "brass",
                      capsule((s * 4.5, 13.0, 10.5), (s * 4.5, 13.0, 23.5), 3.2, 3.2)))
        parts.append((f"Flipper{'L' if s < 0 else 'R'}", "orange",
                      ellipsoid(s * 7.2, -8.5, 4.6, 5.2, 7.2, 2.0, seg=40, rings=24, rot_z=s * 0.25)))
        parts.append((f"Arm{'L' if s < 0 else 'R'}", "suit",
                      capsule((s * 12.5, -1.0, 19.5), (s * 14.5, -6.5, 14.0), 3.6, 3.2)))

    # Retro Brass Diving Helmet with Porthole Window showing Penguin face!
    HZ = 38.0
    parts.append(("Helmet", "brass", ellipsoid(0, 0, HZ, 19.2, 18.5, 17.8, seg=88, rings=60)))
    parts.append(("HelmetCollar", "brass", torus(0, 0, 25.5, 11.8, 2.0, seg_u=64, seg_v=20)))
    parts.append(("PortholeRim", "brass", torus(0, -17.5, HZ, 10.8, 1.8, seg_u=56, seg_v=20, rot_x=math.pi / 2)))
    parts.append(("PortholeGlass", "glass", ellipsoid(0, -15.0, HZ, 10.2, 2.0, 10.2, seg=48, rings=30)))
    parts.append(("TopVent", "brass", ellipsoid(0, 0, HZ + 17.8, 4.5, 4.5, 2.5, seg=32, rings=18)))

    add_chibi_eyes(parts, 10.5, 18.2, HZ, eye_x=4.5, eye_z_off=0.8, eye_rx=2.1, eye_rz=2.7, eye_ck="eye")
    parts.append(("Beak", "orange", rounded_cone(0, -17.5, HZ - 2.0, 2.2, 3.8, r_tip=0.8, rot_x=math.pi / 2)))

    write_3mf(OUT_DIR / "detail_15_diver.3mf", "Detailed Diver Penguin", colors, parts)


if __name__ == "__main__":
    build_detail_11_pirate()
    build_detail_12_gamer()
    build_detail_13_barista()
    build_detail_14_gardener()
    build_detail_15_diver()
