"""Ultra-Detailed Chibi Batch 2: DJ Cat, Explorer Fox, Pastry Panda, Ninja Shiba, Royal Penguin."""

import math
from pathlib import Path

from chibi_lib import (
    add_blush,
    add_bow,
    add_chibi_eyes,
    add_crown,
    add_scalloped_base,
    add_star,
    capsule,
    disc_base,
    ellipsoid,
    rounded_cone,
    torus,
    tube_curve,
    write_3mf,
)

OUT_DIR = Path(__file__).parent / "3mf"
OUT_DIR.mkdir(exist_ok=True)


def build_detail_06_dj_cat():
    colors = {
        "cat":    ("SnowCat",     "#F8F9FA"),
        "hoodie": ("NeonPurple",  "#5E60CE"),
        "cyan":   ("NeonCyan",    "#48CAE4"),
        "pink":   ("NeonPink",    "#FF70A6"),
        "dark":   ("DeckBlack",   "#212529"),
        "eye":    ("InkBlack",    "#1D1D1F"),
        "gold":   ("KnobGold",    "#FFD166"),
        "shine":  ("PureWhite",   "#FFFFFF"),
        "base":   ("ClubBase",    "#2B2D42"),
    }
    parts = []
    add_scalloped_base(parts, 23.0, 3.2, rim_ck="cyan", base_ck="base", lobes=16)

    # Hoodie + kangaroo pocket + drawstrings
    parts.append(("Hoodie", "hoodie", ellipsoid(0, 1.0, 15.0, 13.5, 12.5, 13.0, seg=80, rings=56)))
    parts.append(("Pocket", "cyan", ellipsoid(0, -10.5, 11.5, 6.8, 2.8, 3.8, seg=36, rings=22)))
    parts.append(("HoodRim", "hoodie", torus(0, 0.5, 25.5, 10.5, 2.4, seg_u=64, seg_v=22)))
    for s in (-1, 1):
        parts.append((f"String{'L' if s < 0 else 'R'}", "shine",
                      capsule((s * 2.5, -10.2, 24.5), (s * 2.8, -12.5, 18.0), 0.7, 0.6)))
        parts.append((f"Sneaker{'L' if s < 0 else 'R'}", "cyan",
                      ellipsoid(s * 7.0, -6.5, 5.5, 4.5, 5.8, 3.0, seg=40, rings=24)))
        parts.append((f"Arm{'L' if s < 0 else 'R'}", "hoodie",
                      capsule((s * 11.8, -1.5, 19.5), (s * 9.5, -12.5, 16.5), 3.6, 3.2)))

    # Mini DJ Turntable Console in front
    DX, DY, DZ = 0.0, -16.5, 14.5
    parts.append(("DeckBox", "dark", ellipsoid(DX, DY, DZ, 10.5, 5.5, 2.0, seg=48, rings=20)))
    for s in (-1, 1):
        parts.append((f"Platter{'L' if s < 0 else 'R'}", "cyan",
                      ellipsoid(DX + s * 5.2, DY, DZ + 2.0, 3.8, 3.8, 0.7, seg=36, rings=16)))
        parts.append((f"Vinyl{'L' if s < 0 else 'R'}", "dark",
                      ellipsoid(DX + s * 5.2, DY, DZ + 2.4, 2.8, 2.8, 0.6, seg=32, rings=14)))
    for k in (-1.2, 0.0, 1.2):
        parts.append((f"Knob{k}", "gold", ellipsoid(DX + k, DY - 1.5, DZ + 2.2, 0.6, 0.6, 0.8, seg=16, rings=10)))

    HZ = 38.5
    HRX, HRY, HRZ = 19.0, 17.4, 16.0
    parts.append(("Head", "cat", ellipsoid(0, 0, HZ, HRX, HRY, HRZ, seg=88, rings=60)))
    for s in (-1, 1):
        parts.append((f"Ear{'L' if s < 0 else 'R'}", "cat",
                      rounded_cone(s * 11.5, 0.5, HZ + 11.5, 5.8, 10.5, r_tip=1.5, rot_y=s * 0.35)))
        parts.append((f"InnerEar{'L' if s < 0 else 'R'}", "pink",
                      rounded_cone(s * 11.5, -2.2, HZ + 11.2, 3.5, 7.2, r_tip=0.9, rot_y=s * 0.35)))
        # Over-ear DJ Headphones
        parts.append((f"EarCup{'L' if s < 0 else 'R'}", "dark",
                      ellipsoid(s * 19.2, 0.0, HZ, 3.2, 5.8, 5.8, seg=36, rings=24)))
        parts.append((f"CupRing{'L' if s < 0 else 'R'}", "cyan",
                      torus(s * 20.5, 0.0, HZ, 4.5, 0.9, seg_u=40, seg_v=14, rot_y=math.pi / 2)))
    parts.append(("Headband", "dark",
                  torus(0, 0, HZ + 1.0, 19.2, 1.8, seg_u=56, seg_v=18, rot_x=math.pi / 2, arc=math.pi)))

    add_chibi_eyes(parts, HRX, HRY, HZ, eye_x=6.6, eye_z_off=0.8, eye_rx=2.6, eye_rz=3.4, iris_ck="cyan", lash_ck="dark")
    add_blush(parts, HRX, HRY, HZ, cheek_x=11.2, cheek_z_off=-3.2, ck="pink")
    parts.append(("Nose", "pink", ellipsoid(0, -HRY + 0.1, HZ - 2.2, 1.8, 1.3, 1.3, seg=24, rings=16)))

    write_3mf(OUT_DIR / "detail_06_dj_cat.3mf", "Detailed DJ Cat", colors, parts)


def build_detail_07_explorer():
    colors = {
        "fox":    ("FoxOrange",   "#F77F45"),
        "cream":  ("FluffyCream", "#FFF6EB"),
        "khaki":  ("SafariKhaki", "#D4A373"),
        "olive":  ("PackOlive",   "#606C38"),
        "brass":  ("CompassGold", "#FFB703"),
        "red":    ("MushRed",     "#E63946"),
        "eye":    ("InkBlack",    "#1D1D1F"),
        "shine":  ("PureWhite",   "#FFFFFF"),
        "base":   ("TrailGreen",  "#A3B18A"),
    }
    parts = []
    add_scalloped_base(parts, 23.0, 3.2, rim_ck="olive", base_ck="base", lobes=14)
    # Mini mushrooms on base
    for mx, my, sc in ((-14.5, -10.5, 1.0), (14.0, -11.0, 0.8)):
        parts.append((f"MushStem{mx}", "cream", capsule((mx, my, 3.2), (mx, my, 6.2 * sc), 1.0 * sc, 0.9 * sc)))
        parts.append((f"MushCap{mx}", "red", ellipsoid(mx, my, 6.5 * sc, 2.6 * sc, 2.6 * sc, 1.6 * sc, seg=24, rings=14)))

    # Khaki explorer vest + pockets + backpack + rolled sleeping bag
    parts.append(("Body", "khaki", ellipsoid(0, 1.0, 14.5, 13.2, 12.2, 13.0, seg=80, rings=56)))
    parts.append(("Belt", "olive", torus(0, 0.5, 12.0, 13.0, 1.4, seg_u=64, seg_v=18)))
    parts.append(("Backpack", "olive", ellipsoid(0, 11.5, 17.5, 8.8, 5.2, 8.8, seg=44, rings=28)))
    parts.append(("Bedroll", "cream", capsule((-7.5, 12.5, 25.5), (7.5, 12.5, 25.5), 2.8, 2.8)))
    for s in (-1, 1):
        parts.append((f"Pocket{'L' if s < 0 else 'R'}", "olive",
                      ellipsoid(s * 5.2, -10.8, 16.5, 2.8, 1.8, 3.0, seg=24, rings=16)))
        parts.append((f"Boot{'L' if s < 0 else 'R'}", "olive",
                      ellipsoid(s * 7.0, -7.0, 5.5, 4.5, 5.8, 3.2, seg=40, rings=24)))
        parts.append((f"Arm{'L' if s < 0 else 'R'}", "khaki",
                      capsule((s * 11.5, -1.8, 18.5), (s * 11.0, -9.5, 13.5), 3.5, 3.0)))

    # Brass compass in right hand
    parts.append(("Compass", "brass", ellipsoid(11.5, -10.5, 14.5, 3.4, 3.4, 1.5, seg=32, rings=18)))
    parts.append(("CompassDial", "cream", ellipsoid(11.5, -10.5, 15.5, 2.4, 2.4, 0.8, seg=24, rings=14)))

    HZ = 38.2
    HRX, HRY, HRZ = 18.8, 17.2, 16.0
    parts.append(("Head", "fox", ellipsoid(0, 0, HZ, HRX, HRY, HRZ, seg=88, rings=60)))
    parts.append(("CheekFur", "cream", ellipsoid(0, -7.8, HZ - 4.0, 14.2, 10.8, 8.8, seg=52, rings=36)))
    parts.append(("Nose", "eye", ellipsoid(0, -HRY - 0.5, HZ - 2.0, 1.9, 1.4, 1.3, seg=24, rings=16)))
    for s in (-1, 1):
        parts.append((f"Ear{'L' if s < 0 else 'R'}", "fox",
                      rounded_cone(s * 12.2, 0.5, HZ + 10.5, 5.6, 11.0, r_tip=1.4, rot_y=s * 0.42)))
        parts.append((f"InnerEar{'L' if s < 0 else 'R'}", "cream",
                      rounded_cone(s * 12.2, -2.0, HZ + 10.3, 3.4, 7.5, r_tip=0.9, rot_y=s * 0.42)))

    # Safari Pith Helmet
    parts.append(("HelmBrim", "khaki", ellipsoid(0, -0.5, HZ + 12.2, 20.5, 19.5, 2.2, seg=64, rings=22)))
    parts.append(("HelmDome", "khaki", ellipsoid(0, 0, HZ + 14.5, 13.5, 13.0, 7.5, seg=56, rings=32)))
    parts.append(("HelmBand", "olive", torus(0, 0, HZ + 13.5, 13.5, 1.4, seg_u=56, seg_v=16)))

    add_chibi_eyes(parts, HRX, HRY, HZ, eye_x=6.6, eye_z_off=0.8, eye_rx=2.5, eye_rz=3.3)
    add_blush(parts, HRX, HRY, HZ, cheek_x=11.2, cheek_z_off=-3.2, ck="red")
    write_3mf(OUT_DIR / "detail_07_explorer.3mf", "Detailed Explorer Fox", colors, parts)


def build_detail_08_baker():
    colors = {
        "white":  ("PandaWhite",  "#FFFDF9"),
        "black":  ("PandaBlack",  "#222226"),
        "pink":   ("PastryPink",  "#FFAFCC"),
        "red":    ("BerryRed",    "#E63946"),
        "cream":  ("CakeCream",   "#FFF3B0"),
        "gold":   ("TrayGold",    "#FFD166"),
        "shine":  ("PureWhite",   "#FFFFFF"),
        "base":   ("BakeryBase",  "#FFE5EC"),
    }
    parts = []
    add_scalloped_base(parts, 23.0, 3.2, rim_ck="pink", base_ck="base", lobes=16)

    parts.append(("Body", "white", ellipsoid(0, 1.0, 14.5, 13.8, 12.8, 13.2, seg=80, rings=56)))
    parts.append(("Apron", "pink", ellipsoid(0, -6.5, 14.5, 10.2, 7.2, 9.5, seg=52, rings=36)))
    add_bow(parts, 0, -10.5, 23.5, scale=0.85, ck="red", prefix="ApronBow")
    for s in (-1, 1):
        parts.append((f"Foot{'L' if s < 0 else 'R'}", "black",
                      ellipsoid(s * 7.5, -7.2, 5.6, 4.6, 5.8, 3.5, seg=40, rings=26)))
        parts.append((f"Arm{'L' if s < 0 else 'R'}", "black",
                      capsule((s * 12.0, -1.5, 19.0), (s * 7.5, -12.0, 17.5), 3.8, 3.2)))

    # 2-Tier Strawberry Cream Cake held in front!
    CX, CY, CZ = 0.0, -15.5, 17.5
    parts.append(("CakePlate", "gold", ellipsoid(CX, CY, CZ, 7.2, 7.2, 1.0, seg=44, rings=18)))
    parts.append(("CakeBot", "cream", ellipsoid(CX, CY, CZ + 2.8, 5.8, 5.8, 2.5, seg=44, rings=24)))
    parts.append(("CakeTop", "white", ellipsoid(CX, CY, CZ + 6.2, 4.2, 4.2, 2.2, seg=36, rings=20)))
    for i in range(6):
        th = 2.0 * math.pi * i / 6.0
        parts.append((f"Berry{i}", "red",
                      ellipsoid(CX + 3.2 * math.cos(th), CY + 3.2 * math.sin(th), CZ + 8.5, 1.0, 1.0, 1.2, seg=18, rings=12)))
    parts.append(("TopBerry", "red", ellipsoid(CX, CY, CZ + 9.2, 1.5, 1.5, 1.8, seg=24, rings=16)))

    HZ = 38.5
    HRX, HRY, HRZ = 19.2, 17.6, 16.2
    parts.append(("Head", "white", ellipsoid(0, 0, HZ, HRX, HRY, HRZ, seg=88, rings=60)))
    for s in (-1, 1):
        parts.append((f"Ear{'L' if s < 0 else 'R'}", "black",
                      ellipsoid(s * 14.5, 0.5, HZ + 12.5, 5.6, 3.6, 5.6, seg=40, rings=28)))
        parts.append((f"Patch{'L' if s < 0 else 'R'}", "black",
                      ellipsoid(s * 7.0, -14.8, HZ + 0.8, 4.6, 2.4, 5.5, seg=36, rings=24, rot_z=s * 0.28)))
        parts.append((f"EyeW{'L' if s < 0 else 'R'}", "shine",
                      ellipsoid(s * 6.8, -16.6, HZ + 1.2, 2.0, 1.2, 2.4, seg=28, rings=18)))
        parts.append((f"Pupil{'L' if s < 0 else 'R'}", "black",
                      ellipsoid(s * 6.8, -17.3, HZ + 1.2, 1.2, 0.9, 1.5, seg=24, rings=16)))
    parts.append(("Nose", "black", ellipsoid(0, -HRY + 0.1, HZ - 2.2, 2.2, 1.5, 1.5, seg=24, rings=16)))
    add_blush(parts, HRX, HRY, HZ, cheek_x=12.0, cheek_z_off=-3.2, ck="pink")

    # Puffy Baker Hat
    parts.append(("HatBand", "pink", torus(0, 0, HZ + 13.0, 11.5, 1.8, seg_u=56, seg_v=18)))
    parts.append(("HatPuff", "white", ellipsoid(0, 0, HZ + 18.5, 13.5, 13.0, 6.8, seg=56, rings=32)))

    write_3mf(OUT_DIR / "detail_08_baker.3mf", "Detailed Pastry Panda", colors, parts)


def build_detail_09_ninja():
    colors = {
        "tan":    ("ShibaTan",    "#E59A54"),
        "cream":  ("ShibaCream",  "#FFF5E4"),
        "navy":   ("NinjaNavy",   "#2B2D42"),
        "red":    ("ScarfRed",    "#E63946"),
        "steel":  ("BladeSteel",  "#CED4DA"),
        "gold":   ("GuardGold",   "#FFD166"),
        "eye":    ("InkBlack",    "#1D1D1F"),
        "shine":  ("PureWhite",   "#FFFFFF"),
        "base":   ("SlateBase",   "#8D99AE"),
    }
    parts = []
    add_scalloped_base(parts, 23.0, 3.2, rim_ck="red", base_ck="base", lobes=14)

    # Ninja Suit + Armor + Trailing Red Scarf + Katana
    parts.append(("Suit", "navy", ellipsoid(0, 1.0, 14.5, 13.2, 12.2, 13.0, seg=80, rings=56)))
    parts.append(("Belt", "red", torus(0, 0.5, 13.5, 13.0, 1.5, seg_u=64, seg_v=18)))
    parts.append(("ScarfRing", "red", torus(0, 0, 25.0, 10.5, 2.2, seg_u=56, seg_v=20)))
    parts.append(("ScarfTrail", "red", tube_curve([(-4.5, 9.5, 24.5), (-11.5, 14.5, 20.5), (-15.5, 17.5, 14.5)],
                                                  [2.6, 2.8, 2.2], seg=24)))
    for s in (-1, 1):
        parts.append((f"Boot{'L' if s < 0 else 'R'}", "navy",
                      ellipsoid(s * 7.0, -7.0, 5.5, 4.5, 5.8, 3.2, seg=40, rings=24)))
        parts.append((f"Arm{'L' if s < 0 else 'R'}", "navy",
                      capsule((s * 11.5, -1.8, 18.5), (s * 11.5, -8.5, 13.5), 3.5, 3.0)))
    # Katana on back + Shuriken on belt
    parts.append(("Scabbard", "navy", capsule((-8.5, 10.5, 8.5), (10.5, 10.5, 28.5), 1.5, 1.4)))
    parts.append(("Hilt", "gold", capsule((10.5, 10.5, 28.5), (14.5, 10.5, 32.5), 1.4, 1.3)))
    add_star(parts, 8.5, -11.5, 13.5, r_outer=3.2, r_inner=1.2, thick=0.8, ck="steel", prefix="Shuriken")

    HZ = 38.5
    HRX, HRY, HRZ = 19.0, 17.4, 16.0
    parts.append(("Head", "tan", ellipsoid(0, 0, HZ, HRX, HRY, HRZ, seg=88, rings=60)))
    parts.append(("CheekCream", "cream", ellipsoid(0, -7.5, HZ - 4.0, 14.2, 10.8, 9.2, seg=52, rings=36)))
    parts.append(("Nose", "eye", ellipsoid(0, -HRY - 0.5, HZ - 2.0, 2.0, 1.4, 1.3, seg=24, rings=16)))
    for s in (-1, 1):
        parts.append((f"Ear{'L' if s < 0 else 'R'}", "tan",
                      rounded_cone(s * 11.8, 0.5, HZ + 11.2, 5.6, 10.5, r_tip=1.5, rot_y=s * 0.38)))
        parts.append((f"InnerEar{'L' if s < 0 else 'R'}", "cream",
                      rounded_cone(s * 11.8, -2.2, HZ + 11.0, 3.4, 7.2, r_tip=0.9, rot_y=s * 0.38)))

    # Ninja Headband + Metal Forehead Plate
    parts.append(("Headband", "navy", torus(0, 0, HZ + 7.5, 17.5, 1.8, seg_u=64, seg_v=20)))
    parts.append(("HeadPlate", "steel", ellipsoid(0, -17.5, HZ + 7.5, 4.8, 1.2, 2.4, seg=28, rings=16)))

    add_chibi_eyes(parts, HRX, HRY, HZ, eye_x=6.8, eye_z_off=1.0, eye_rx=2.6, eye_rz=3.3)
    add_blush(parts, HRX, HRY, HZ, cheek_x=11.5, cheek_z_off=-3.2, ck="red")
    write_3mf(OUT_DIR / "detail_09_ninja.3mf", "Detailed Ninja Shiba", colors, parts)


def build_detail_10_king():
    colors = {
        "slate":  ("PenguinBlue", "#3D5A80"),
        "white":  ("SnowBelly",   "#FFFFFF"),
        "red":    ("RoyalRed",    "#D62828"),
        "gold":   ("RoyalGold",   "#FFB703"),
        "orange": ("BeakOrange",  "#FF9F1C"),
        "pink":   ("CheekPink",   "#FF9AA2"),
        "eye":    ("InkBlack",    "#1D1D1F"),
        "shine":  ("PureWhite",   "#FFFFFF"),
        "base":   ("CarpetBase",  "#9E2A2B"),
    }
    parts = []
    # Stepped Royal Carpet Pedestal
    parts.append(("BaseBot", "gold", disc_base(23.5, 2.0, 0.8, seg=96)))
    parts.append(("BaseTop", "base", disc_base(21.0, 3.8, 0.8, seg=96)))

    parts.append(("Body", "slate", ellipsoid(0, 0.5, 16.0, 14.8, 13.8, 15.0, seg=80, rings=56)))
    parts.append(("Belly", "white", ellipsoid(0, -6.5, 15.0, 10.5, 8.0, 12.2, seg=52, rings=36)))
    # Royal Crimson Cape + Ermine Collar
    parts.append(("Cape", "red", rounded_cone(0, 4.5, 4.5, 16.5, 22.0, r_tip=11.5, seg=64)))
    parts.append(("ErmineCollar", "white", torus(0, 0, 26.2, 11.5, 2.6, seg_u=64, seg_v=22)))
    parts.append(("GoldChain", "gold", torus(0, -1.5, 23.5, 10.8, 1.2, seg_u=56, seg_v=16)))

    for s in (-1, 1):
        parts.append((f"Foot{'L' if s < 0 else 'R'}", "orange",
                      ellipsoid(s * 7.2, -7.2, 4.8, 5.0, 6.2, 2.4, seg=40, rings=26, rot_z=s * 0.25)))
        parts.append((f"Wing{'L' if s < 0 else 'R'}", "slate",
                      ellipsoid(s * 14.2, -1.0, 17.5, 3.2, 5.5, 8.5, seg=40, rings=26, rot_y=s * 0.3)))
    # Royal Scepter in right wing
    parts.append(("ScepterStaff", "gold", capsule((14.5, -6.5, 6.5), (16.5, -10.5, 28.5), 1.1, 1.1)))
    parts.append(("ScepterOrb", "red", ellipsoid(16.8, -11.0, 30.5, 3.0, 3.0, 3.0, seg=32, rings=22)))

    HZ = 37.5
    HRX, HRY, HRZ = 18.2, 16.8, 16.0
    parts.append(("Head", "slate", ellipsoid(0, 0, HZ, HRX, HRY, HRZ, seg=88, rings=60)))
    parts.append(("FaceMask", "white", ellipsoid(0, -6.2, HZ - 1.2, 13.5, 11.2, 12.2, seg=64, rings=44)))
    parts.append(("Beak", "orange", rounded_cone(0, -HRY + 1.0, HZ - 2.5, 3.2, 5.8, r_tip=1.0, rot_x=math.pi / 2)))
    add_chibi_eyes(parts, HRX, HRY, HZ, eye_x=6.8, eye_z_off=1.5, eye_rx=2.5, eye_rz=3.2)
    add_blush(parts, HRX, HRY, HZ, cheek_x=11.0, cheek_z_off=-2.5, ck="pink")

    # Ornate Royal Crown
    add_crown(parts, 0, 0, HZ + 14.5, r=7.8, h=6.8, ck="gold", gem_ck="red")

    write_3mf(OUT_DIR / "detail_10_king.3mf", "Detailed Royal King Penguin", colors, parts)


if __name__ == "__main__":
    build_detail_06_dj_cat()
    build_detail_07_explorer()
    build_detail_08_baker()
    build_detail_09_ninja()
    build_detail_10_king()
