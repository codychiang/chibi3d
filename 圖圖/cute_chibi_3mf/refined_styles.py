"""5 brand-new refined 3D styles (100 sets: style_01 to style_100):
A. Sci-Fi Mecha Mini-Bots (01-20)
B. Botanical Forest Fairies (21-40)
C. Steampunk Clockwork Automatons (41-60)
D. Crystal Elemental Guardians (61-80)
E. Miniature Dessert Dioramas (81-100)
"""

import math
from pathlib import Path

from chibi_lib import (
    add_blush,
    add_chibi_eyes,
    add_flower,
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


def hex_prism(cx, cy, cz, r, h, rot_x=0.0, rot_y=0.0, rot_z=0.0):
    """Sharp faceted hexagonal crystal prism (tip at top, flat base)."""
    return rounded_cone(cx, cy, cz, r, h, r_tip=r * 0.18, seg=6, rot_x=rot_x, rot_y=rot_y, rot_z=rot_z)


def add_gear(parts, cx, cy, cz, r, teeth=10, thick=1.4, ck="brass", prefix="Gear", rot_x=0.0, rot_y=0.0):
    parts.append((f"{prefix}Rim", ck, torus(cx, cy, cz, r * 0.78, thick * 0.65, seg_u=40, seg_v=14, rot_x=rot_x, rot_y=rot_y)))
    parts.append((f"{prefix}Hub", ck, ellipsoid(cx, cy, cz, r * 0.35, r * 0.35, thick * 0.7, seg=24, rings=14, rot_x=rot_x, rot_y=rot_y)))
    for i in range(teeth):
        th = 2.0 * math.pi * i / teeth
        tx = cx + r * math.cos(th)
        ty = cy + (r * math.sin(th) if abs(rot_x) < 0.5 else 0.0)
        tz = cz + (r * math.sin(th) if abs(rot_x) >= 0.5 else 0.0)
        parts.append((f"{prefix}T{i}", ck, ellipsoid(tx, ty, tz, r * 0.14, r * 0.14, thick * 0.6, seg=14, rings=10)))


def _hex_base(parts, rim_ck="accent", base_ck="base"):
    parts.append(("HexBaseBot", rim_ck, disc_base(23.5, 2.0, 0.7, seg=6)))
    parts.append(("HexBaseTop", base_ck, disc_base(21.2, 3.4, 0.7, seg=6)))


# ---------------------------------------------------------------------------
# Style A: Sci-Fi Mecha Mini-Bots (20 models)
# ---------------------------------------------------------------------------

def build_mecha(idx, name, pal):
    colors = {
        "armor":  ("ArmorMain",  pal[0]),
        "frame":  ("InnerFrame", pal[1]),
        "accent": ("TrimColor",  pal[2]),
        "glow":   ("EnergyGlow", pal[3]),
        "base":   ("TechBase",   pal[4]),
        "shine":  ("PureWhite",  "#FFFFFF"),
    }
    parts = []
    _hex_base(parts, "accent", "base")

    # Mecha Boots + Legs + Knee Guards
    for s in (-1, 1):
        parts.append((f"Boot{'L' if s < 0 else 'R'}", "frame", ellipsoid(s * 6.8, -2.5, 5.8, 4.8, 6.8, 3.2, seg=36, rings=20)))
        parts.append((f"Shin{'L' if s < 0 else 'R'}", "armor", capsule((s * 6.8, 0, 7.5), (s * 6.2, 0, 15.5), 4.2, 4.6, seg=32)))
        parts.append((f"Knee{'L' if s < 0 else 'R'}", "accent", ellipsoid(s * 6.5, -4.6, 13.5, 2.4, 1.6, 2.6, seg=20, rings=14)))

    # Layered Cockpit Chest + Reactor Core + Wing Thrusters
    parts.append(("Waist", "frame", ellipsoid(0, 0, 16.5, 10.5, 8.8, 4.2, seg=48, rings=24)))
    parts.append(("Chest", "armor", ellipsoid(0, -0.5, 22.5, 13.5, 11.2, 7.8, seg=64, rings=36)))
    parts.append(("Cockpit", "accent", ellipsoid(0, -10.5, 22.0, 5.5, 3.2, 5.2, seg=32, rings=20)))
    parts.append(("Core", "glow", ellipsoid(0, -13.2, 22.5, 2.6, 1.4, 2.6, seg=24, rings=16)))

    # Twin Wing Pack
    parts.append(("Backpack", "frame", ellipsoid(0, 10.5, 22.5, 8.8, 4.5, 7.5, seg=40, rings=24)))
    for s in (-1, 1):
        parts.append((f"WingTop{'L' if s < 0 else 'R'}", "armor",
                      ellipsoid(s * 14.5, 11.5, 31.5, 11.5, 2.0, 4.2, seg=32, rings=18, rot_y=s * -0.55)))
        parts.append((f"WingGlow{'L' if s < 0 else 'R'}", "glow",
                      ellipsoid(s * 16.5, 11.0, 32.5, 8.5, 1.4, 2.0, seg=24, rings=14, rot_y=s * -0.55)))
        parts.append((f"Pauldron{'L' if s < 0 else 'R'}", "armor",
                      ellipsoid(s * 15.0, 0.0, 25.5, 5.8, 5.5, 5.2, seg=36, rings=22, rot_y=s * 0.25)))
        parts.append((f"Arm{'L' if s < 0 else 'R'}", "frame",
                      capsule((s * 15.0, 0, 23.0), (s * 15.5, -6.5, 15.0), 3.2, 3.0, seg=28)))

    # Beam Saber (right) + Shield (left)
    parts.append(("Shield", "armor", ellipsoid(-16.5, -7.5, 18.0, 6.2, 2.0, 9.5, seg=32, rings=20, rot_z=0.3)))
    parts.append(("ShieldTrim", "accent", ellipsoid(-16.5, -8.5, 18.0, 3.2, 1.6, 6.0, seg=24, rings=16, rot_z=0.3)))
    parts.append(("SaberHilt", "frame", capsule((15.5, -6.5, 15.0), (16.5, -9.5, 19.5), 1.4, 1.4)))
    parts.append(("SaberBeam", "glow", capsule((16.5, -9.5, 19.5), (18.5, -13.5, 34.5), 1.2, 0.7)))

    # Angular Mecha Helmet + V-Fin + Glowing Visor
    HZ = 40.5
    parts.append(("Head", "armor", ellipsoid(0, 0, HZ, 16.5, 15.8, 14.5, seg=64, rings=40)))
    parts.append(("Visor", "frame", ellipsoid(0, -11.5, HZ - 1.0, 12.0, 5.8, 4.5, seg=40, rings=24)))
    for s in (-1, 1):
        parts.append((f"Optic{'L' if s < 0 else 'R'}", "glow",
                      ellipsoid(s * 5.2, -16.0, HZ - 0.8, 3.2, 1.5, 1.8, seg=24, rings=14, rot_z=s * -0.18)))
        parts.append((f"EarPod{'L' if s < 0 else 'R'}", "accent",
                      ellipsoid(s * 16.5, 0, HZ, 2.8, 4.8, 4.8, seg=28, rings=18)))
        # Iconic V-Fin crest
        parts.append((f"VFin{'L' if s < 0 else 'R'}", "accent",
                      capsule((0, -14.8, HZ + 7.5), (s * 12.5, -12.0, HZ + 17.5), 1.4, 0.5)))
    parts.append(("VGem", "glow", ellipsoid(0, -15.5, HZ + 7.5, 2.2, 1.4, 2.6, seg=24, rings=14)))

    write_3mf(OUT_DIR / f"style_{idx:03d}_{name}.3mf", f"Mecha {name}", colors, parts)


# ---------------------------------------------------------------------------
# Style B: Botanical Forest Fairies (20 models)
# ---------------------------------------------------------------------------

def build_fairy(idx, name, pal):
    colors = {
        "skin":   ("FairySkin",   "#FFE5D4"),
        "hair":   ("HairTone",    pal[0]),
        "petal":  ("PetalDress",  pal[1]),
        "leaf":   ("ForestLeaf",  pal[2]),
        "wing":   ("WingGlow",    pal[3]),
        "base":   ("MossBase",    pal[4]),
        "pink":   ("BlushPink",   "#FF8FAB"),
        "eye":    ("InkBlack",    "#1D1D1F"),
        "shine":  ("PureWhite",   "#FFFFFF"),
    }
    parts = []
    add_scalloped_base(parts, 22.5, 3.2, rim_ck="leaf", base_ck="base", lobes=14)
    add_flower(parts, -14.0, -10.0, 4.6, petal_ck="petal", center_ck="wing", scale=0.85, prefix="BFlw1", rot_x=0.8)
    add_flower(parts, 14.0, -10.5, 4.6, petal_ck="wing", center_ck="petal", scale=0.8, prefix="BFlw2", rot_x=0.8)

    # Layered overlapping petal skirt
    for i in range(8):
        th = 2.0 * math.pi * i / 8.0
        parts.append((f"SkirtPetal{i}", "petal",
                      ellipsoid(7.5 * math.cos(th), 7.5 * math.sin(th), 11.5, 6.2, 6.2, 9.5,
                                seg=28, rings=18, rot_x=-0.3 * math.sin(th), rot_y=0.3 * math.cos(th))))
    parts.append(("Bodice", "leaf", ellipsoid(0, 0, 20.5, 8.8, 7.8, 6.8, seg=48, rings=32)))

    # 4-Wing Translucent-style Butterfly Wings
    for s in (-1, 1):
        parts.append((f"WingUp{'L' if s < 0 else 'R'}", "wing",
                      ellipsoid(s * 13.5, 9.5, 26.5, 10.5, 1.5, 7.2, seg=36, rings=20, rot_y=s * -0.45, rot_z=s * 0.25)))
        parts.append((f"WingDn{'L' if s < 0 else 'R'}", "petal",
                      ellipsoid(s * 10.5, 9.2, 18.5, 7.5, 1.4, 5.2, seg=32, rings=18, rot_y=s * -0.35, rot_z=s * 0.2)))
        parts.append((f"Arm{'L' if s < 0 else 'R'}", "skin",
                      capsule((s * 8.5, -1.0, 22.5), (s * 11.5, -7.5, 16.5), 2.5, 2.2)))

    # Flower-bud Magic Staff
    parts.append(("Staff", "leaf", capsule((11.5, -7.5, 6.5), (15.5, -11.5, 32.5), 1.0, 0.8)))
    add_flower(parts, 15.8, -11.8, 33.8, petal_ck="petal", center_ck="wing", scale=1.0, prefix="StaffFlw")

    # Head + Pointed Elf Ears + Flowing Hair + Flower Crown
    HZ = 37.5
    HRX, HRY, HRZ = 17.5, 16.2, 15.5
    parts.append(("Head", "skin", ellipsoid(0, 0, HZ, HRX, HRY, HRZ, seg=80, rings=52)))
    parts.append(("HairBack", "hair", ellipsoid(0, 2.8, HZ + 1.5, 18.6, 16.2, 16.8, seg=60, rings=40)))
    for s in (-1, 1):
        parts.append((f"ElfEar{'L' if s < 0 else 'R'}", "skin",
                      rounded_cone(s * 16.5, -1.0, HZ, 2.6, 7.5, r_tip=0.6, rot_z=s * -1.15, rot_x=0.15)))
        parts.append((f"SideHair{'L' if s < 0 else 'R'}", "hair",
                      capsule((s * 15.0, -3.5, HZ + 5.5), (s * 14.5, -5.0, HZ - 12.0), 4.2, 2.8)))
        parts.append((f"Bangs{'L' if s < 0 else 'R'}", "hair",
                      ellipsoid(s * 6.0, -13.2, HZ + 9.0, 6.8, 4.0, 4.5, seg=32, rings=20, rot_z=s * -0.22)))
    for i in range(5):
        ang = -0.75 + 1.5 * (i / 4.0)
        add_flower(parts, 13.5 * math.sin(ang), -10.5 * math.cos(ang), HZ + 12.5,
                   petal_ck="petal" if i % 2 == 0 else "wing", center_ck="shine", scale=0.75, prefix=f"FC{i}")

    add_chibi_eyes(parts, HRX, HRY, HZ, eye_x=6.2, eye_z_off=0.5, eye_rx=2.6, eye_rz=3.5, iris_ck="wing", lash_ck="eye")
    add_blush(parts, HRX, HRY, HZ, cheek_x=10.5, cheek_z_off=-3.4, ck="pink")

    write_3mf(OUT_DIR / f"style_{idx:03d}_{name}.3mf", f"Fairy {name}", colors, parts)


# ---------------------------------------------------------------------------
# Style C: Steampunk Clockwork Automatons (20 models)
# ---------------------------------------------------------------------------

def build_steampunk(idx, name, pal):
    colors = {
        "body":   ("MetalBody",   pal[0]),
        "brass":  ("BrassGear",   pal[1]),
        "leather":("LeatherCoat", pal[2]),
        "glass":  ("GaugeCyan",   pal[3]),
        "base":   ("CogBase",     pal[4]),
        "shine":  ("PureWhite",   "#FFFFFF"),
    }
    parts = []
    add_scalloped_base(parts, 23.0, 3.2, rim_ck="brass", base_ck="base", lobes=12)

    parts.append(("Torso", "leather", ellipsoid(0, 0.5, 16.0, 13.5, 12.2, 12.5, seg=72, rings=48)))
    parts.append(("Belt", "brass", torus(0, 0.5, 13.0, 13.4, 1.5, seg_u=56, seg_v=18)))
    add_gear(parts, 0, -12.2, 18.0, 5.2, teeth=10, thick=1.4, ck="brass", prefix="ChestGear", rot_x=math.pi / 2)
    add_gear(parts, 0, 11.5, 20.5, 7.5, teeth=12, thick=1.6, ck="brass", prefix="BackGear", rot_x=math.pi / 2)

    # Clockwork wind-up key on back
    parts.append(("KeyStem", "brass", capsule((0, 12.5, 20.5), (0, 21.5, 20.5), 1.4, 1.4)))
    parts.append(("KeyRing", "brass", torus(0, 23.5, 20.5, 3.2, 1.0, seg_u=32, seg_v=14, rot_y=math.pi / 2)))

    for s in (-1, 1):
        parts.append((f"Boot{'L' if s < 0 else 'R'}", "leather", ellipsoid(s * 6.8, -5.5, 5.5, 4.5, 5.8, 3.2, seg=36, rings=22)))
        parts.append((f"Arm{'L' if s < 0 else 'R'}", "body",
                      capsule((s * 12.5, -1.0, 20.0), (s * 13.5, -7.5, 14.0), 3.4, 3.0)))

    # Brass Wrench/Staff
    parts.append(("Staff", "brass", capsule((13.5, -7.5, 8.0), (16.5, -11.5, 28.5), 1.2, 1.2)))
    add_gear(parts, 16.8, -11.8, 30.0, 4.5, teeth=8, thick=1.2, ck="brass", prefix="StaffGear", rot_x=math.pi / 2)

    HZ = 38.0
    parts.append(("Head", "body", ellipsoid(0, 0, HZ, 18.0, 17.0, 15.8, seg=80, rings=52)))
    for s in (-1, 1):
        parts.append((f"GogRim{'L' if s < 0 else 'R'}", "brass",
                      torus(s * 6.5, -16.8, HZ + 0.5, 4.4, 0.9, seg_u=40, seg_v=14, rot_x=math.pi / 2)))
        parts.append((f"GogLens{'L' if s < 0 else 'R'}", "glass",
                      ellipsoid(s * 6.5, -16.5, HZ + 0.5, 3.8, 1.2, 3.8, seg=28, rings=18)))
        parts.append((f"Shine{'L' if s < 0 else 'R'}", "shine",
                      ellipsoid(s * 6.5 + 1.0, -17.5, HZ + 1.8, 1.1, 0.6, 1.1, seg=16, rings=10)))

    # Top Hat with Brass Gear
    parts.append(("HatBrim", "leather", ellipsoid(0, 0, HZ + 14.0, 17.5, 17.0, 1.8, seg=64, rings=20)))
    parts.append(("HatCyl", "leather", capsule((0, 0, HZ + 15.0), (0, 0, HZ + 26.5), 10.5, 11.5, seg=52)))
    parts.append(("HatBand", "brass", torus(0, 0, HZ + 16.0, 10.6, 1.4, seg_u=52, seg_v=16)))
    add_gear(parts, -7.5, -10.5, HZ + 19.5, 3.8, teeth=8, thick=1.0, ck="brass", prefix="HatGear", rot_x=math.pi / 2)

    write_3mf(OUT_DIR / f"style_{idx:03d}_{name}.3mf", f"Steampunk {name}", colors, parts)


# ---------------------------------------------------------------------------
# Style D: Crystal Elemental Guardians (20 models)
# ---------------------------------------------------------------------------

def build_crystal(idx, name, pal):
    colors = {
        "stone":  ("GolemStone",  pal[0]),
        "crys1":  ("CrystalMain", pal[1]),
        "crys2":  ("CrystalAlt",  pal[2]),
        "rune":   ("RuneGold",    pal[3]),
        "base":   ("GeodeBase",   pal[4]),
        "shine":  ("PureWhite",   "#FFFFFF"),
    }
    parts = []
    _hex_base(parts, "crys1", "base")
    # Crystal clusters on base
    for cx, cy, h, ck in ((-15.5, -9.5, 7.5, "crys1"), (15.5, -10.5, 6.5, "crys2"), (-13.0, 11.5, 8.0, "crys2")):
        parts.append((f"BCrys_{cx}", ck, hex_prism(cx, cy, 3.0, 2.4, h)))

    parts.append(("Torso", "stone", ellipsoid(0, 0.5, 15.5, 14.0, 12.8, 13.0, seg=6, rings=20)))
    parts.append(("CoreGem", "crys2", hex_prism(0, -12.0, 15.5, 3.6, 5.5, rot_x=math.pi / 2)))
    # Floating Rune Ring
    parts.append(("RuneRing", "rune", torus(0, 0, 17.5, 17.5, 0.9, seg_u=64, seg_v=14)))

    # Back Crystal Wings
    for s in (-1, 1):
        for k, (dz, ang) in enumerate([(22.0, 0.45), (27.5, 0.75)]):
            parts.append((f"BackCrys{'L' if s < 0 else 'R'}{k}", "crys1" if k == 0 else "crys2",
                          hex_prism(s * 8.5, 10.5, dz, 3.2, 12.5, rot_y=s * ang, rot_x=-0.2)))
        parts.append((f"Foot{'L' if s < 0 else 'R'}", "stone", ellipsoid(s * 7.2, -6.0, 5.5, 4.8, 6.0, 3.4, seg=6, rings=12)))
        parts.append((f"Arm{'L' if s < 0 else 'R'}", "stone",
                      capsule((s * 13.5, -1.0, 19.5), (s * 14.5, -7.5, 13.5), 3.8, 3.4, seg=6)))

    HZ = 37.5
    parts.append(("Head", "stone", ellipsoid(0, 0, HZ, 18.0, 17.0, 15.8, seg=6, rings=24)))
    # Crystal Crown Spires
    for i in range(5):
        ang = -0.8 + 1.6 * (i / 4.0)
        parts.append((f"CrownCrys{i}", "crys1" if i % 2 == 0 else "crys2",
                      hex_prism(8.5 * math.sin(ang), -4.5 * math.cos(ang), HZ + 13.5, 2.4, 9.5 - abs(i - 2) * 1.2)))
    for s in (-1, 1):
        parts.append((f"Eye{'L' if s < 0 else 'R'}", "crys2",
                      ellipsoid(s * 6.5, -15.5, HZ + 0.5, 2.8, 1.4, 3.2, seg=24, rings=16)))
        parts.append((f"Shine{'L' if s < 0 else 'R'}", "shine",
                      ellipsoid(s * 6.5 + 0.6, -16.6, HZ + 1.6, 1.0, 0.6, 1.1, seg=16, rings=10)))

    write_3mf(OUT_DIR / f"style_{idx:03d}_{name}.3mf", f"Crystal {name}", colors, parts)


# ---------------------------------------------------------------------------
# Style E: Miniature Dessert Dioramas (20 models)
# ---------------------------------------------------------------------------

def build_dessert(idx, name, pal):
    colors = {
        "cake":   ("CakeBase",    pal[0]),
        "cream":  ("WhippedCream","#FFFDF9"),
        "syrup":  ("BerryGlaze",  pal[1]),
        "fruit":  ("FruitTop",    pal[2]),
        "wafer":  ("WaferGold",   pal[3]),
        "base":   ("PlateBase",   pal[4]),
        "eye":    ("ChocoEye",    "#2B1E1A"),
        "pink":   ("CheekPink",   "#FF8FAB"),
        "shine":  ("PureWhite",   "#FFFFFF"),
    }
    parts = []
    add_scalloped_base(parts, 23.0, 3.2, rim_ck="wafer", base_ck="base", lobes=16)

    # 3-Tier Whimsical Dessert Tower Character
    parts.append(("Tier1", "cake", ellipsoid(0, 0, 12.5, 16.5, 16.0, 9.5, seg=80, rings=48)))
    parts.append(("Glaze1", "syrup", ellipsoid(0, 0, 17.5, 15.8, 15.2, 5.2, seg=72, rings=32)))
    for i in range(10):
        th = 2.0 * math.pi * i / 10.0
        parts.append((f"Drip{i}", "syrup",
                      ellipsoid(15.2 * math.cos(th), 15.2 * math.sin(th), 16.5 - (i % 2) * 1.0,
                                2.2, 2.2, 3.0, seg=20, rings=14)))

    # Cute Chibi Face on Tier 1
    add_chibi_eyes(parts, 16.5, 16.0, 10.6, eye_x=5.6, eye_z_off=0.0, eye_rx=2.3, eye_rz=2.8, eye_ck="eye")
    add_blush(parts, 16.5, 16.0, 10.6, cheek_x=10.0, cheek_z_off=-2.0, ck="pink")

    # Tier 2 + Whipped Cream Piping Swirls + Fruit & Wafer Roll Toppers
    parts.append(("Tier2", "cream", ellipsoid(0, 0, 26.5, 12.5, 12.0, 7.2, seg=72, rings=40)))
    for i in range(8):
        th = 2.0 * math.pi * i / 8.0
        parts.append((f"Piping{i}", "cream",
                      rounded_cone(9.5 * math.cos(th), 9.5 * math.sin(th), 32.0, 2.8, 4.5, r_tip=0.7, seg=24)))
    for i in range(6):
        th = 2.0 * math.pi * i / 6.0
        parts.append((f"Berry{i}", "fruit",
                      ellipsoid(7.5 * math.cos(th), 7.5 * math.sin(th), 34.5, 2.0, 2.0, 2.2, seg=24, rings=16)))

    parts.append(("TopCrown", "fruit", rounded_cone(0, 0, 33.0, 4.5, 9.5, r_tip=1.2, seg=36)))
    parts.append(("WaferRoll", "wafer", capsule((3.5, -2.0, 33.5), (10.5, -4.5, 44.5), 1.8, 1.8, seg=24)))

    write_3mf(OUT_DIR / f"style_{idx:03d}_{name}.3mf", f"Dessert {name}", colors, parts)


# ---------------------------------------------------------------------------
# 100 Unique Models across the 5 Styles
# ---------------------------------------------------------------------------

MECHA_SPECS = [
    ("rx_white",     ("#F4F6F9", "#2B2D42", "#E63946", "#48CAE4", "#B8C0CC")),
    ("crimson_ace",  ("#D62828", "#212529", "#FFD166", "#4CC9F0", "#8D99AE")),
    ("cobalt_wing",  ("#3A86FF", "#1D2D44", "#FFFFFF", "#FFD166", "#CAF0F8")),
    ("emerald_z",    ("#2A9D8F", "#264653", "#E9C46A", "#48CAE4", "#D8F3DC")),
    ("gold_frame",   ("#FFD166", "#2B2D42", "#E63946", "#4CC9F0", "#EDE0D4")),
    ("stealth_ops",  ("#343A40", "#212529", "#FB5607", "#06D6A0", "#6C757D")),
    ("sakura_unit",  ("#FFAFCC", "#3D405B", "#FFFFFF", "#48CAE4", "#FFE5EC")),
    ("solar_flare",  ("#FB5607", "#2B2D42", "#FFD166", "#4CC9F0", "#FFE5A3")),
    ("cyber_violet", ("#7209B7", "#212529", "#4CC9F0", "#FF70A6", "#3A0CA3")),
    ("arctic_fox",   ("#E9ECEF", "#457B9D", "#48CAE4", "#FFB703", "#D6EEFF")),
    ("titan_olive",  ("#606C38", "#283618", "#DDA15E", "#48CAE4", "#A3B18A")),
    ("neon_mint",    ("#06D6A0", "#1D3557", "#FFFFFF", "#FF70A6", "#CAF0F8")),
    ("royal_guard",  ("#1D3557", "#2B2D42", "#FFD166", "#E63946", "#B8C0CC")),
    ("sunset_mech",  ("#F77F00", "#3D2C6D", "#FCBF49", "#48CAE4", "#FFE1C6")),
    ("pearl_valk",   ("#FFFDF9", "#6C757D", "#FF758F", "#4CC9F0", "#E9D8FD")),
    ("obsidian_x",   ("#212529", "#495057", "#FF006E", "#3A86FF", "#2B2D42")),
    ("jade_dragon",  ("#52B788", "#1B4332", "#FFB703", "#48CAE4", "#D8F3DC")),
    ("amber_core",   ("#FFB703", "#2B2D42", "#FB5607", "#4CC9F0", "#FFE5A3")),
    ("sky_striker",  ("#4EA8DE", "#1D2D44", "#FFD166", "#FF70A6", "#BDE0FE")),
    ("phoenix_mk2",  ("#E63946", "#3D2C6D", "#FFD166", "#48CAE4", "#FFE5EC")),
]

FAIRY_SPECS = [
    ("sakura_blossom", ("#FF9EBB", "#FFAFCC", "#52B788", "#FFF3B0", "#FFE5EC")),
    ("emerald_fern",   ("#52B788", "#74C69D", "#2D6A4F", "#FFD166", "#D8F3DC")),
    ("moonlight_lily", ("#A2D2FF", "#CAF0F8", "#48CAE4", "#FFD166", "#E9D8FD")),
    ("sunflower_pixie",("#F9C74F", "#FFD166", "#52B788", "#FFF3B0", "#FFE5A3")),
    ("lavender_mist",  ("#9D4EDD", "#C77DFF", "#52B788", "#FFAFCC", "#E2D4F0")),
    ("coral_reef",     ("#FF758F", "#FF8FAB", "#2A9D8F", "#90E0EF", "#CAF0F8")),
    ("autumn_maple",   ("#E07A5F", "#F4A261", "#606C38", "#FFD166", "#FFE1C6")),
    ("snow_crystal",   ("#E9ECEF", "#CAF0F8", "#48CAE4", "#FFFFFF", "#D6EEFF")),
    ("peach_nectar",   ("#FFADAD", "#FFD6A5", "#52B788", "#FFF3B0", "#FFE5EC")),
    ("starlight_elf",  ("#5E60CE", "#7209B7", "#48CAE4", "#FFD166", "#D8CCFF")),
    ("mint_dewdrop",   ("#80ED99", "#C7F9CC", "#38A3A5", "#FFF3B0", "#D8F3DC")),
    ("rose_thorn",     ("#E63946", "#FF758F", "#2D6A4F", "#FFD166", "#FFD6E0")),
    ("honey_clover",   ("#FFB703", "#FFE066", "#52B788", "#FFFDF9", "#FFF3B0")),
    ("ocean_nymph",    ("#00B4D8", "#90E0EF", "#2A9D8F", "#FFD166", "#CAF0F8")),
    ("plum_twilight",  ("#6C5CE7", "#A29BFE", "#52B788", "#FFAFCC", "#E9D8FD")),
    ("buttercup_sylph",("#FFE066", "#FFF3B0", "#74C69D", "#FFAFCC", "#E9EDC9")),
    ("berry_sprite",   ("#D90429", "#FF8FAB", "#40916C", "#FFD166", "#FFE5EC")),
    ("sky_zephyr",     ("#4CC9F0", "#BDE0FE", "#52B788", "#FFF3B0", "#D6EEFF")),
    ("lotus_spirit",   ("#FF8FAB", "#FFC8DD", "#40916C", "#FFD166", "#FFE5EC")),
    ("aurora_fey",     ("#06D6A0", "#4CC9F0", "#52B788", "#FF70A6", "#CAF0F8")),
]

STEAMPUNK_SPECS = [
    ("brass_baron",    ("#CED4DA", "#DDA15E", "#6F4E37", "#48CAE4", "#EDE0D4")),
    ("copper_pilot",   ("#E07A5F", "#FFB703", "#3D2B1F", "#4CC9F0", "#FFE1C6")),
    ("iron_tinker",    ("#8D99AE", "#DDA15E", "#2B2D42", "#06D6A0", "#B8C0CC")),
    ("velvet_clock",   ("#B8C0CC", "#FFD166", "#7209B7", "#48CAE4", "#D8CCFF")),
    ("crimson_gear",   ("#ADB5BD", "#FFB703", "#9E2A2B", "#4CC9F0", "#F4E2B8")),
    ("emerald_valve",  ("#CED4DA", "#DDA15E", "#2D6A4F", "#FFD166", "#D8F3DC")),
    ("navy_admiral",   ("#E9ECEF", "#FFB703", "#1D3557", "#48CAE4", "#BDE0FE")),
    ("obsidian_cog",   ("#495057", "#FFD166", "#212529", "#FB5607", "#8D99AE")),
    ("rose_automaton", ("#FFE5EC", "#DDA15E", "#7F5539", "#4CC9F0", "#FFD6E0")),
    ("gold_chronos",   ("#FFF3B0", "#FFB703", "#583101", "#48CAE4", "#FFE5A3")),
    ("cobalt_boiler",  ("#CED4DA", "#DDA15E", "#3A86FF", "#FFD166", "#CAF0F8")),
    ("plum_alchemist", ("#D8E2DC", "#FFB703", "#4A2C5A", "#06D6A0", "#E9D8FD")),
    ("bronze_scout",   ("#DDB892", "#B08968", "#606C38", "#48CAE4", "#EDE0D4")),
    ("silver_express", ("#F8F9FA", "#DDA15E", "#1D2D44", "#E63946", "#B8C0CC")),
    ("amber_lantern",  ("#E59A54", "#FFB703", "#3D2B1F", "#48CAE4", "#FFE5A3")),
    ("teal_submariner",("#CED4DA", "#DDA15E", "#2A9D8F", "#4CC9F0", "#CAF0F8")),
    ("mahogany_duke",  ("#FFE8D6", "#FFB703", "#5C3D2E", "#48CAE4", "#EDE0D4")),
    ("cyan_dynamo",    ("#E9ECEF", "#FFD166", "#2B2D42", "#48CAE4", "#BDE0FE")),
    ("rust_inventor",  ("#D96B27", "#DDA15E", "#4A2C5A", "#06D6A0", "#FFE1C6")),
    ("ivory_watch",    ("#FFFDF9", "#FFB703", "#6F4E37", "#4CC9F0", "#EDE0D4")),
]

CRYSTAL_SPECS = [
    ("amethyst_king",  ("#6C757D", "#9D4EDD", "#C77DFF", "#FFD166", "#E2D4F0")),
    ("sapphire_guard", ("#495057", "#3A86FF", "#4CC9F0", "#FFD166", "#BDE0FE")),
    ("ruby_warden",    ("#343A40", "#D62828", "#FF758F", "#FFD166", "#FFE5EC")),
    ("emerald_titan",  ("#6C757D", "#2A9D8F", "#52B788", "#FFD166", "#D8F3DC")),
    ("topaz_colossus", ("#5C3D2E", "#FFB703", "#FFE066", "#48CAE4", "#FFE5A3")),
    ("aqua_prism",     ("#8D99AE", "#00B4D8", "#90E0EF", "#FFD166", "#CAF0F8")),
    ("rose_quartz",    ("#B8C0CC", "#FF758F", "#FFAFCC", "#FFD166", "#FFD6E0")),
    ("obsidian_shard", ("#212529", "#7209B7", "#FF006E", "#48CAE4", "#495057")),
    ("jade_monolith",  ("#495057", "#40916C", "#80ED99", "#FFD166", "#D8F3DC")),
    ("citrine_spark",  ("#6F4E37", "#F77F00", "#FFD166", "#4CC9F0", "#FFF3B0")),
    ("diamond_spire",  ("#ADB5BD", "#48CAE4", "#FFFFFF", "#FFD166", "#D6EEFF")),
    ("garnet_knight",  ("#2B2D42", "#9E2A2B", "#E63946", "#FFD166", "#EDE0D4")),
    ("peridot_keeper", ("#606C38", "#7ED957", "#C7F9CC", "#FFD166", "#E9F7CA")),
    ("opal_dream",     ("#CED4DA", "#FFAFCC", "#A2D2FF", "#FFD166", "#E9D8FD")),
    ("cobalt_rune",    ("#2B2D42", "#3A0CA3", "#4CC9F0", "#FFD166", "#BDE0FE")),
    ("amber_fossil",   ("#7F5539", "#E07A5F", "#FFB703", "#48CAE4", "#FFE1C6")),
    ("turquoise_idol", ("#495057", "#2A9D8F", "#48CAE4", "#FFD166", "#CAF0F8")),
    ("magenta_nova",   ("#3D2C6D", "#FF006E", "#FF70A6", "#4CC9F0", "#E2D4F0")),
    ("moonstone_sage", ("#8D99AE", "#A2D2FF", "#FFFDF9", "#FFD166", "#D6EEFF")),
    ("sunstone_lord",  ("#583101", "#FB5607", "#FFD166", "#48CAE4", "#FFE5A3")),
]

DESSERT_SPECS = [
    ("strawberry_cake",("#FFF3B0", "#FF758F", "#E63946", "#DDA15E", "#FFE5EC")),
    ("matcha_parfait", ("#95D5B2", "#40916C", "#E63946", "#F4D35E", "#D8F3DC")),
    ("choco_fondant",  ("#6F4E37", "#3D2B1F", "#FF758F", "#DDA15E", "#EDE0D4")),
    ("blueberry_tart", ("#E9D8FD", "#5E60CE", "#3A0CA3", "#FFD166", "#E2D4F0")),
    ("mango_pudding",  ("#FFE066", "#FF9F1C", "#FB5607", "#DDA15E", "#FFF3B0")),
    ("sakura_mochi",   ("#FFCAD4", "#FF8FAB", "#D62828", "#F4D35E", "#FFE5EC")),
    ("caramel_flan",   ("#FFF3B0", "#B5651D", "#E63946", "#DDA15E", "#FFE5A3")),
    ("mint_choco",     ("#A8DADC", "#3D2B1F", "#52B788", "#DDA15E", "#D8F3DC")),
    ("lemon_meringue", ("#FFF3B0", "#FFD166", "#FF9F1C", "#DDA15E", "#FFE5A3")),
    ("taro_milk_cake", ("#CDB4DB", "#7209B7", "#FFAFCC", "#F4D35E", "#E9D8FD")),
    ("raspberry_mousse",("#FFC8DD","#D90429", "#FF758F", "#DDA15E", "#FFE5EC")),
    ("honey_waffle",   ("#F4D35E", "#FFB703", "#FB5607", "#B5651D", "#FFF3B0")),
    ("peach_shortcake",("#FFD6A5", "#FF758F", "#E63946", "#DDA15E", "#FFE1C6")),
    ("espresso_tiramisu",("#E6CCB2","#583101","#6F4E37", "#DDA15E", "#EDE0D4")),
    ("pistachio_dome", ("#B7E4C7", "#52B788", "#E63946", "#F4D35E", "#D8F3DC")),
    ("cotton_candy",   ("#BDE0FE", "#FFAFCC", "#4CC9F0", "#FFD166", "#E9D8FD")),
    ("cherry_jubilee", ("#FFF8EE", "#B5172E", "#D90429", "#DDA15E", "#FFE5EC")),
    ("orange_creamsicle",("#FFD6A5","#FB5607","#FF9F1C","#DDA15E", "#FFE5A3")),
    ("red_velvet",     ("#9E2A2B", "#FFFDF9", "#E63946", "#FFD166", "#FFE5EC")),
    ("vanilla_berry",  ("#FFFDF9", "#4CC9F0", "#FF758F", "#DDA15E", "#CAF0F8")),
]


def main():
    idx = 1
    for name, pal in MECHA_SPECS:
        build_mecha(idx, name, pal)
        idx += 1
    for name, pal in FAIRY_SPECS:
        build_fairy(idx, name, pal)
        idx += 1
    for name, pal in STEAMPUNK_SPECS:
        build_steampunk(idx, name, pal)
        idx += 1
    for name, pal in CRYSTAL_SPECS:
        build_crystal(idx, name, pal)
        idx += 1
    for name, pal in DESSERT_SPECS:
        build_dessert(idx, name, pal)
        idx += 1


if __name__ == "__main__":
    main()
