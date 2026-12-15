"""Ultra-Detailed Chibi Batch 1: Richly layered outfits, props, and multi-part bases."""

import math
from pathlib import Path

from chibi_lib import (
    add_blush,
    add_bow,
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


def build_detail_01_ramen_chef():
    colors = {
        "skin":   ("PeachSkin",   "#FFE5D4"),
        "white":  ("ChefWhite",   "#FFFFFF"),
        "red":    ("ScarfRed",    "#E63946"),
        "gold":   ("ButtonGold",  "#FFD166"),
        "wood":   ("BowlWood",    "#8D5524"),
        "noodle": ("RamenYellow", "#F9C74F"),
        "pink":   ("NarutoPink",  "#FF8FAB"),
        "brown":  ("HairBrown",   "#5C3D2E"),
        "eye":    ("InkBlack",    "#1D1D1F"),
        "shine":  ("PureWhite",   "#FFFFFF"),
        "base":   ("TatamiBase",  "#E9EDC9"),
    }
    parts = []
    # Stepped wooden-rimmed tatami base
    parts.append(("BaseBot", "wood", disc_base(23.0, 2.0, 0.8, seg=96)))
    parts.append(("BaseTop", "base", disc_base(20.8, 3.8, 0.8, seg=96)))
    for i in range(12):
        th = 2.0 * math.pi * i / 12.0
        parts.append((f"BaseStud{i}", "gold",
                      ellipsoid(21.8 * math.cos(th), 21.8 * math.sin(th), 2.2, 1.2, 1.2, 1.0, seg=18, rings=12)))

    # Shoes + Trousers + Double-breasted Chef Coat + Apron
    for s in (-1, 1):
        parts.append((f"Shoe{'L' if s < 0 else 'R'}", "brown",
                      ellipsoid(s * 6.5, -4.5, 5.5, 4.2, 5.5, 2.8, seg=36, rings=22)))
        parts.append((f"Leg{'L' if s < 0 else 'R'}", "brown",
                      capsule((s * 6.5, -1.0, 6.5), (s * 6.0, -0.5, 13.5), 3.8, 4.0)))
    parts.append(("Coat", "white", ellipsoid(0, 0.5, 18.0, 13.0, 11.8, 11.5, seg=80, rings=56)))
    parts.append(("Apron", "red", ellipsoid(0, -5.5, 16.5, 10.2, 7.5, 9.5, seg=56, rings=36)))
    parts.append(("ApronPocket", "white", ellipsoid(0, -11.5, 13.5, 5.2, 2.2, 3.2, seg=32, rings=20)))
    parts.append(("WaistTie", "red", torus(0, 0.5, 18.5, 12.6, 1.2, seg_u=64, seg_v=18)))
    for k, (bx, bz) in enumerate([(-2.8, 22.0), (2.8, 22.0), (-2.8, 19.2), (2.8, 19.2)]):
        parts.append((f"Btn{k}", "gold", ellipsoid(bx, -11.4, bz, 0.9, 0.7, 0.9, seg=18, rings=12)))

    # Neck & Red Neckerchief
    parts.append(("Scarf", "red", torus(0, 0, 26.5, 9.8, 2.0, seg_u=56, seg_v=20)))
    add_bow(parts, 0, -10.2, 25.8, scale=0.8, ck="red", prefix="ScarfKnot")

    # Arms holding steaming Ramen Bowl
    for s in (-1, 1):
        parts.append((f"Arm{'L' if s < 0 else 'R'}", "white",
                      capsule((s * 11.5, -1.0, 22.0), (s * 8.5, -12.0, 18.5), 3.6, 3.2)))
        parts.append((f"Hand{'L' if s < 0 else 'R'}", "skin",
                      ellipsoid(s * 8.0, -13.0, 18.5, 2.6, 2.6, 2.4, seg=24, rings=16)))

    # Detailed Ramen Bowl + Noodles + Egg + Narutomaki + Chopsticks
    BX, BY, BZ = 0.0, -16.5, 19.5
    parts.append(("RamenBowl", "wood", ellipsoid(BX, BY, BZ, 7.8, 7.8, 4.5, seg=48, rings=28)))
    parts.append(("RamenBroth", "noodle", ellipsoid(BX, BY, BZ + 2.4, 6.8, 6.8, 1.5, seg=40, rings=20)))
    for k in range(5):
        ang = k * 1.2
        parts.append((f"Noodle{k}", "noodle",
                      torus(BX + math.cos(ang) * 1.5, BY + math.sin(ang) * 1.5, BZ + 3.4, 2.2, 0.55, seg_u=28, seg_v=12)))
    parts.append(("Egg", "white", ellipsoid(BX - 2.6, BY - 1.5, BZ + 3.8, 2.0, 1.6, 1.2, seg=24, rings=16)))
    parts.append(("EggYolk", "gold", ellipsoid(BX - 2.6, BY - 1.5, BZ + 4.4, 1.1, 1.0, 0.9, seg=20, rings=14)))
    parts.append(("Naruto", "pink", ellipsoid(BX + 2.6, BY - 1.8, BZ + 3.8, 1.8, 1.6, 1.1, seg=24, rings=16)))
    parts.append(("Chopstick1", "wood", capsule((BX - 4.0, BY - 2.0, BZ + 4.8), (BX + 7.5, BY - 3.5, BZ + 8.5), 0.45, 0.3)))
    parts.append(("Chopstick2", "wood", capsule((BX - 4.0, BY - 0.5, BZ + 4.8), (BX + 7.5, BY - 1.2, BZ + 7.8), 0.45, 0.3)))

    # Head + Hair + Pleated Chef Hat
    HZ = 39.0
    HRX, HRY, HRZ = 18.0, 16.6, 15.8
    parts.append(("Head", "skin", ellipsoid(0, 0, HZ, HRX, HRY, HRZ, seg=88, rings=60)))
    parts.append(("HairBack", "brown", ellipsoid(0, 2.5, HZ + 1.5, 18.6, 16.0, 15.8, seg=64, rings=44)))
    for s in (-1, 1):
        parts.append((f"SideHair{'L' if s < 0 else 'R'}", "brown",
                      ellipsoid(s * 15.5, -2.5, HZ - 1.5, 3.8, 4.2, 6.5, seg=28, rings=20)))
        parts.append((f"Bangs{'L' if s < 0 else 'R'}", "brown",
                      ellipsoid(s * 6.2, -13.5, HZ + 9.0, 7.0, 4.0, 4.5, seg=32, rings=22, rot_z=s * -0.22)))
        parts.append((f"Brow{'L' if s < 0 else 'R'}", "brown",
                      capsule((s * 4.2, -15.0, HZ + 6.2), (s * 8.8, -13.8, HZ + 6.6), 0.7, 0.5)))

    add_chibi_eyes(parts, HRX, HRY, HZ, eye_x=6.4, eye_z_off=0.5, eye_rx=2.6, eye_rz=3.4, lash_ck="eye")
    add_blush(parts, HRX, HRY, HZ, cheek_x=10.8, cheek_z_off=-3.4, ck="pink")

    # Chef Toque Hat with pleats
    parts.append(("HatBand", "red", torus(0, 0, HZ + 12.2, 13.5, 2.0, seg_u=64, seg_v=20)))
    parts.append(("HatCrown", "white", ellipsoid(0, 0, HZ + 20.5, 15.5, 15.0, 8.5, seg=64, rings=36)))
    for i in range(10):
        th = 2.0 * math.pi * i / 10.0
        parts.append((f"Pleat{i}", "white",
                      capsule((12.5 * math.cos(th), 12.5 * math.sin(th), HZ + 13.5),
                              (14.5 * math.cos(th), 14.5 * math.sin(th), HZ + 21.5), 2.4, 2.8)))

    write_3mf(OUT_DIR / "detail_01_ramen_chef.3mf", "Detailed Ramen Chef", colors, parts)


def build_detail_02_painter():
    colors = {
        "bear":   ("WarmBear",    "#C68B59"),
        "cream":  ("MilkCream",   "#F6E7CB"),
        "denim":  ("OverallBlue", "#457B9D"),
        "red":    ("BeretRed",    "#E63946"),
        "gold":   ("BrassGold",   "#FFD166"),
        "wood":   ("PaletteWood", "#DDA15E"),
        "pink":   ("PaintPink",   "#FF758F"),
        "mint":   ("PaintMint",   "#52B788"),
        "sky":    ("PaintSky",    "#4CC9F0"),
        "eye":    ("InkBlack",    "#1D1D1F"),
        "shine":  ("PureWhite",   "#FFFFFF"),
        "base":   ("StudioBase",  "#F1FAEE"),
    }
    parts = []
    add_scalloped_base(parts, 23.0, 3.2, rim_ck="wood", base_ck="base", lobes=14)
    # Paint tubes on base
    parts.append(("Tube1", "pink", capsule((-14.5, -10.5, 4.5), (-11.0, -13.5, 4.5), 1.5, 1.2)))
    parts.append(("Tube2", "sky", capsule((14.5, -10.5, 4.5), (12.0, -14.0, 4.5), 1.5, 1.2)))

    # Bear body + denim overalls + straps + front pocket
    parts.append(("Body", "bear", ellipsoid(0, 1.0, 15.0, 13.5, 12.5, 13.0, seg=80, rings=56)))
    parts.append(("Overalls", "denim", ellipsoid(0, 0.5, 13.8, 13.8, 12.8, 9.5, seg=64, rings=40)))
    parts.append(("Bib", "denim", ellipsoid(0, -8.5, 20.5, 7.2, 4.2, 5.2, seg=36, rings=24)))
    parts.append(("Pocket", "cream", ellipsoid(0, -12.5, 16.5, 4.8, 1.8, 3.2, seg=28, rings=18)))
    for s in (-1, 1):
        parts.append((f"Strap{'L' if s < 0 else 'R'}", "denim",
                      capsule((s * 5.2, -10.5, 23.5), (s * 6.5, -2.5, 26.5), 1.4, 1.4)))
        parts.append((f"StrapBtn{'L' if s < 0 else 'R'}", "gold",
                      ellipsoid(s * 5.2, -11.5, 23.5, 1.0, 0.8, 1.0, seg=18, rings=12)))
        parts.append((f"Foot{'L' if s < 0 else 'R'}", "bear",
                      ellipsoid(s * 7.2, -7.0, 5.6, 4.6, 5.8, 3.5, seg=40, rings=26, rot_z=s * 0.22)))
        parts.append((f"Arm{'L' if s < 0 else 'R'}", "bear",
                      capsule((s * 12.0, -1.5, 19.5), (s * 10.5, -10.5, 15.5), 3.6, 3.2)))

    # Scarf
    parts.append(("Scarf", "red", torus(0, 0, 26.2, 10.2, 1.8, seg_u=56, seg_v=20)))

    # Wooden Palette with 4 paint dabs (left) + Paintbrush (right)
    PX, PY, PZ = -10.5, -13.5, 16.5
    parts.append(("Palette", "wood", ellipsoid(PX, PY, PZ, 6.2, 4.8, 1.2, seg=36, rings=18, rot_x=0.7)))
    for idx, (dx, dz, ck) in enumerate([(-2.5, 1.5, "pink"), (0.0, 2.2, "gold"), (2.5, 1.5, "mint"), (2.0, -1.0, "sky")]):
        parts.append((f"Dab{idx}", ck, ellipsoid(PX + dx, PY - 1.0, PZ + dz, 1.2, 0.9, 1.2, seg=20, rings=12)))
    parts.append(("BrushStick", "wood", capsule((10.5, -10.5, 15.5), (14.5, -15.5, 26.5), 0.8, 0.6)))
    parts.append(("BrushFerrule", "gold", capsule((14.5, -15.5, 26.5), (15.2, -16.2, 28.5), 0.9, 0.8)))
    parts.append(("BrushTip", "sky", rounded_cone(15.2, -16.2, 28.5, 1.1, 3.0, r_tip=0.4, rot_x=0.35)))

    HZ = 38.8
    HRX, HRY, HRZ = 19.0, 17.4, 16.2
    parts.append(("Head", "bear", ellipsoid(0, 0, HZ, HRX, HRY, HRZ, seg=88, rings=60)))
    for s in (-1, 1):
        parts.append((f"Ear{'L' if s < 0 else 'R'}", "bear",
                      ellipsoid(s * 14.2, 0.5, HZ + 12.8, 5.6, 3.6, 5.6, seg=40, rings=28)))
        parts.append((f"InnerEar{'L' if s < 0 else 'R'}", "cream",
                      ellipsoid(s * 14.2, -1.8, HZ + 12.6, 3.2, 1.8, 3.2, seg=28, rings=20)))
    parts.append(("Muzzle", "cream", ellipsoid(0, -HRY + 0.5, HZ - 3.2, 6.2, 4.2, 4.6, seg=40, rings=28)))
    parts.append(("Nose", "eye", ellipsoid(0, -HRY - 3.0, HZ - 1.8, 2.3, 1.5, 1.5, seg=24, rings=16)))
    add_chibi_eyes(parts, HRX, HRY, HZ, eye_x=6.8, eye_z_off=1.5, eye_rx=2.5, eye_rz=3.1)
    add_blush(parts, HRX, HRY, HZ, cheek_x=11.5, cheek_z_off=-2.8, ck="pink")

    # Tilted Red Artist Beret
    parts.append(("Beret", "red", ellipsoid(-2.5, 0.5, HZ + 14.5, 14.5, 14.0, 5.5, seg=64, rings=32, rot_y=-0.28)))
    parts.append(("BeretStem", "red", capsule((-3.5, 0.5, HZ + 19.5), (-4.2, 0.5, HZ + 22.5), 1.2, 0.9)))

    write_3mf(OUT_DIR / "detail_02_painter.3mf", "Detailed Artist Bear", colors, parts)


def build_detail_03_musician():
    colors = {
        "skin":   ("PeachSkin",   "#FFE5D4"),
        "hair":   ("SakuraHair",  "#FF9EBB"),
        "dress":  ("VelvetNavy",  "#2B2D42"),
        "white":  ("LaceWhite",   "#FFFFFF"),
        "gold":   ("RibbonGold",  "#FFD166"),
        "wood":   ("ViolinWood",  "#B5651D"),
        "pink":   ("CheekPink",   "#FF8FAB"),
        "eye":    ("InkBlack",    "#1D1D1F"),
        "shine":  ("PureWhite",   "#FFFFFF"),
        "base":   ("StageBase",   "#EDE0D4"),
    }
    parts = []
    add_scalloped_base(parts, 23.0, 3.2, rim_ck="gold", base_ck="base", lobes=14)
    # Ruffled Layered Dress
    parts.append(("SkirtBot", "white", rounded_cone(0, 0.5, 3.2, 15.5, 14.0, r_tip=8.5, seg=72)))
    parts.append(("SkirtTop", "dress", rounded_cone(0, 0.5, 5.5, 14.2, 19.5, r_tip=6.8, seg=72)))
    parts.append(("Collar", "white", torus(0, 0, 23.8, 8.8, 1.8, seg_u=56, seg_v=20)))
    add_bow(parts, 0, -9.8, 22.5, scale=0.95, ck="gold", prefix="ChestBow")
    for s in (-1, 1):
        parts.append((f"Shoe{'L' if s < 0 else 'R'}", "dress",
                      ellipsoid(s * 5.8, -6.8, 4.8, 3.6, 4.8, 2.4, seg=32, rings=20)))
        parts.append((f"Arm{'L' if s < 0 else 'R'}", "dress",
                      capsule((s * 9.0, -1.5, 21.0), (s * 7.5, -11.5, 18.5), 3.0, 2.6)))
        parts.append((f"Hand{'L' if s < 0 else 'R'}", "skin",
                      ellipsoid(s * 7.2, -12.2, 18.5, 2.4, 2.4, 2.2, seg=24, rings=16)))

    # Sculpted Violin & Bow held in front
    parts.append(("ViolinBot", "wood", ellipsoid(-4.0, -12.5, 20.5, 4.2, 1.8, 4.5, seg=32, rings=20, rot_z=0.35)))
    parts.append(("ViolinTop", "wood", ellipsoid(-2.0, -12.5, 24.5, 3.4, 1.8, 3.5, seg=32, rings=20, rot_z=0.35)))
    parts.append(("ViolinNeck", "eye", capsule((-1.0, -13.0, 26.5), (3.5, -13.5, 33.0), 0.9, 0.8)))
    parts.append(("ViolinBow", "gold", capsule((7.5, -13.5, 18.0), (-8.5, -14.2, 23.5), 0.45, 0.45)))

    HZ = 37.5
    HRX, HRY, HRZ = 17.8, 16.5, 15.8
    parts.append(("Head", "skin", ellipsoid(0, 0, HZ, HRX, HRY, HRZ, seg=88, rings=60)))
    parts.append(("HairCap", "hair", ellipsoid(0, 1.5, HZ + 2.0, 18.8, 16.5, 16.2, seg=64, rings=44)))
    for s in (-1, 1):
        # Twin-tails + golden bows
        parts.append((f"TwinTail{'L' if s < 0 else 'R'}", "hair",
                      tube_curve([(s * 16.5, 1.5, HZ + 6.5), (s * 21.0, 3.5, HZ - 3.5), (s * 19.5, 4.5, HZ - 14.5)],
                                 [4.5, 5.2, 3.2], seg=28)))
        add_bow(parts, s * 16.5, -1.0, HZ + 7.5, scale=0.85, ck="gold", prefix=f"HairBow{s}", rot_z=s * 0.4)
        parts.append((f"Bangs{'L' if s < 0 else 'R'}", "hair",
                      ellipsoid(s * 6.0, -13.5, HZ + 9.2, 7.0, 4.2, 4.5, seg=32, rings=22, rot_z=s * -0.22)))

    add_chibi_eyes(parts, HRX, HRY, HZ, eye_x=6.4, eye_z_off=0.5, eye_rx=2.7, eye_rz=3.6, iris_ck="hair", lash_ck="eye")
    add_blush(parts, HRX, HRY, HZ, cheek_x=10.8, cheek_z_off=-3.6, ck="pink")
    write_3mf(OUT_DIR / "detail_03_musician.3mf", "Detailed Violinist", colors, parts)


def build_detail_04_alchemist():
    colors = {
        "cat":    ("SmokeCat",    "#6C757D"),
        "cream":  ("BellyCream",  "#F8F9FA"),
        "cloak":  ("AlchPlum",    "#4A2C5A"),
        "brass":  ("BrassGold",   "#DDA15E"),
        "cyan":   ("PotionCyan",  "#48CAE4"),
        "pink":   ("EarPink",     "#FF9EBB"),
        "eye":    ("InkBlack",    "#1D1D1F"),
        "shine":  ("PureWhite",   "#FFFFFF"),
        "base":   ("MagicBase",   "#D8CCFF"),
    }
    parts = []
    add_scalloped_base(parts, 23.0, 3.2, rim_ck="brass", base_ck="base", lobes=14)
    parts.append(("Body", "cat", ellipsoid(0, 1.0, 14.5, 13.0, 12.2, 13.0, seg=80, rings=56)))
    parts.append(("Cape", "cloak", rounded_cone(0, 1.5, 6.5, 15.0, 19.5, r_tip=9.5, seg=64)))
    parts.append(("Belt", "brass", torus(0, 0.5, 15.0, 13.2, 1.4, seg_u=64, seg_v=18)))
    for s in (-1, 1):
        parts.append((f"Pouch{'L' if s < 0 else 'R'}", "brass",
                      ellipsoid(s * 12.2, -3.5, 13.5, 2.8, 3.2, 3.5, seg=24, rings=16)))
        parts.append((f"Foot{'L' if s < 0 else 'R'}", "cat",
                      ellipsoid(s * 6.8, -7.2, 5.6, 4.4, 5.6, 3.4, seg=40, rings=26)))
        parts.append((f"Arm{'L' if s < 0 else 'R'}", "cloak",
                      capsule((s * 11.5, -1.5, 20.5), (s * 12.5, -8.5, 14.5), 3.6, 3.2)))

    # Glowing Cyan Potion Flask in right hand
    parts.append(("FlaskBody", "cyan", ellipsoid(13.0, -10.5, 15.5, 3.8, 3.8, 3.8, seg=32, rings=22)))
    parts.append(("FlaskNeck", "brass", capsule((13.0, -10.5, 18.5), (13.0, -10.5, 21.8), 1.4, 1.6)))
    parts.append(("FlaskCork", "brass", ellipsoid(13.0, -10.5, 22.5, 1.5, 1.5, 1.2, seg=20, rings=12)))

    HZ = 38.2
    HRX, HRY, HRZ = 18.8, 17.2, 16.0
    parts.append(("Head", "cat", ellipsoid(0, 0, HZ, HRX, HRY, HRZ, seg=88, rings=60)))
    for s in (-1, 1):
        parts.append((f"Ear{'L' if s < 0 else 'R'}", "cat",
                      rounded_cone(s * 12.5, 0.5, HZ + 10.5, 5.5, 10.0, r_tip=1.4, rot_y=s * 0.45)))
        parts.append((f"InnerEar{'L' if s < 0 else 'R'}", "pink",
                      rounded_cone(s * 12.5, -2.0, HZ + 10.3, 3.2, 6.8, r_tip=0.9, rot_y=s * 0.45)))

    add_chibi_eyes(parts, HRX, HRY, HZ, eye_x=6.6, eye_z_off=0.8, eye_rx=2.6, eye_rz=3.4, iris_ck="cyan", lash_ck="eye")
    add_blush(parts, HRX, HRY, HZ, cheek_x=11.2, cheek_z_off=-3.2, ck="pink")
    parts.append(("Nose", "pink", ellipsoid(0, -HRY + 0.1, HZ - 2.2, 1.8, 1.3, 1.3, seg=24, rings=16)))

    # Wizard Hat + Brass Steampunk Goggles on Brim
    parts.append(("HatBrim", "cloak", ellipsoid(0, 0, HZ + 12.0, 23.5, 22.5, 2.2, seg=72, rings=24, rot_x=0.08)))
    parts.append(("HatCone", "cloak", rounded_cone(0, 0.5, HZ + 13.5, 12.8, 19.5, r_tip=1.8, seg=56, rot_x=0.18, rot_y=-0.1)))
    for s in (-1, 1):
        parts.append((f"GoggleRim{'L' if s < 0 else 'R'}", "brass",
                      torus(s * 5.2, -13.5, HZ + 15.5, 3.4, 0.9, seg_u=36, seg_v=16, rot_x=math.pi / 2)))
        parts.append((f"GoggleLens{'L' if s < 0 else 'R'}", "cyan",
                      ellipsoid(s * 5.2, -13.8, HZ + 15.5, 2.8, 1.0, 2.8, seg=24, rings=16)))

    write_3mf(OUT_DIR / "detail_04_alchemist.3mf", "Detailed Alchemist Cat", colors, parts)


def build_detail_05_tea_maid():
    colors = {
        "fur":    ("SnowWhite",   "#FFFDF9"),
        "pink":   ("TeaPink",     "#FF9EBB"),
        "navy":   ("DressNavy",   "#3D405B"),
        "silver": ("TraySilver",  "#D8E2DC"),
        "gold":   ("TeaGold",     "#FFD166"),
        "eye":    ("InkBlack",    "#1D1D1F"),
        "shine":  ("PureWhite",   "#FFFFFF"),
        "base":   ("PastryBase",  "#FFE5EC"),
    }
    parts = []
    add_scalloped_base(parts, 23.0, 3.2, rim_ck="fur", base_ck="base", lobes=16)

    # Frilly Maid Dress + White Apron + Waist Bow
    parts.append(("SkirtBot", "fur", rounded_cone(0, 0.5, 3.2, 15.5, 13.5, r_tip=8.5, seg=72)))
    parts.append(("SkirtTop", "navy", rounded_cone(0, 0.5, 5.5, 14.2, 19.5, r_tip=6.8, seg=72)))
    parts.append(("Apron", "fur", ellipsoid(0, -7.2, 13.5, 9.5, 6.5, 9.2, seg=48, rings=32)))
    add_bow(parts, 0, -10.5, 23.0, scale=0.9, ck="pink", prefix="ChestBow")
    add_bow(parts, 0, 12.5, 16.5, scale=1.2, ck="pink", prefix="BackBow")

    for s in (-1, 1):
        parts.append((f"Shoe{'L' if s < 0 else 'R'}", "navy",
                      ellipsoid(s * 5.8, -6.8, 4.8, 3.6, 4.8, 2.4, seg=32, rings=20)))
        parts.append((f"Arm{'L' if s < 0 else 'R'}", "navy",
                      capsule((s * 9.0, -1.5, 21.0), (s * 8.5, -11.5, 17.5), 3.2, 2.6)))
        parts.append((f"Cuff{'L' if s < 0 else 'R'}", "fur",
                      torus(s * 8.5, -10.5, 18.0, 2.8, 0.8, seg_u=28, seg_v=12)))

    # Tea Tray + Teapot + Teacup in front
    TX, TY, TZ = 0.0, -15.5, 18.0
    parts.append(("Tray", "silver", ellipsoid(TX, TY, TZ, 8.2, 5.8, 0.9, seg=48, rings=18)))
    parts.append(("Teapot", "pink", ellipsoid(TX - 2.2, TY, TZ + 3.2, 3.2, 3.2, 2.8, seg=32, rings=22)))
    parts.append(("TeapotLid", "gold", ellipsoid(TX - 2.2, TY, TZ + 6.0, 1.2, 1.2, 1.0, seg=20, rings=14)))
    parts.append(("Teacup", "fur", ellipsoid(TX + 3.5, TY - 0.5, TZ + 2.0, 2.0, 2.0, 1.8, seg=28, rings=18)))

    HZ = 37.5
    HRX, HRY, HRZ = 18.5, 17.2, 16.2
    parts.append(("Head", "fur", ellipsoid(0, 0, HZ, HRX, HRY, HRZ, seg=88, rings=60)))
    for s in (-1, 1):
        parts.append((f"Ear{'L' if s < 0 else 'R'}", "fur",
                      ellipsoid(s * 8.5, 1.0, HZ + 20.5, 4.8, 3.6, 13.0, seg=48, rings=32, rot_y=s * 0.18, rot_x=-0.12)))
        parts.append((f"InnerEar{'L' if s < 0 else 'R'}", "pink",
                      ellipsoid(s * 8.5, -1.2, HZ + 20.0, 2.7, 2.0, 9.2, seg=36, rings=24, rot_y=s * 0.18, rot_x=-0.12)))

    # Frilly Maid Headdress Band between ears
    for i in range(7):
        ang = -0.65 + 1.3 * (i / 6.0)
        parts.append((f"Frill{i}", "fur",
                      ellipsoid(13.5 * math.sin(ang), -3.5, HZ + 14.5 * math.cos(ang),
                                2.4, 2.2, 2.4, seg=24, rings=16)))
    add_bow(parts, 0, -7.5, HZ + 14.5, scale=0.95, ck="pink", prefix="HeadBow")

    add_chibi_eyes(parts, HRX, HRY, HZ, eye_x=6.5, eye_z_off=1.0, eye_rx=2.6, eye_rz=3.4, iris_ck="pink", lash_ck="eye")
    add_blush(parts, HRX, HRY, HZ, cheek_x=10.8, cheek_z_off=-3.2, ck="pink")
    parts.append(("Nose", "pink", ellipsoid(0, -HRY + 0.1, HZ - 2.2, 1.8, 1.3, 1.3, seg=24, rings=16)))

    write_3mf(OUT_DIR / "detail_05_tea_maid.3mf", "Detailed Tea Party Bunny", colors, parts)


if __name__ == "__main__":
    build_detail_01_ramen_chef()
    build_detail_02_painter()
    build_detail_03_musician()
    build_detail_04_alchemist()
    build_detail_05_tea_maid()
