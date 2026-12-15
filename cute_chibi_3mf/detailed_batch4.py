"""Ultra-Detailed Chibi Batch 4: Space Mech Bear, Photographer Fawn, Magician Bunny, Scientist Owl, Picnic Duck."""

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
    ellipsoid,
    rounded_cone,
    torus,
    write_3mf,
)

OUT_DIR = Path(__file__).parent / "3mf"
OUT_DIR.mkdir(exist_ok=True)


def build_detail_16_astronaut_mech():
    colors = {
        "armor":  ("MechWhite",   "#F4F6F9"),
        "navy":   ("MechNavy",    "#2B2D42"),
        "cyan":   ("CoreCyan",    "#48CAE4"),
        "orange": ("ThrusterOrg", "#FB5607"),
        "gold":   ("TrimGold",    "#FFB703"),
        "bear":   ("WarmBear",    "#C68B59"),
        "shine":  ("PureWhite",   "#FFFFFF"),
        "base":   ("MoonBase",    "#B8C0CC"),
    }
    parts = []
    add_scalloped_base(parts, 23.0, 3.2, rim_ck="cyan", base_ck="base", lobes=14)
    parts.append(("TorsoArmor", "armor", ellipsoid(0, 0.5, 16.0, 14.0, 12.8, 12.5, seg=80, rings=56)))
    parts.append(("ChestCore", "cyan", ellipsoid(0, -12.2, 17.5, 3.5, 1.5, 3.5, seg=28, rings=18)))
    parts.append(("CoreRim", "gold", torus(0, -12.0, 17.5, 3.6, 0.7, seg_u=32, seg_v=14, rot_x=math.pi / 2)))
    parts.append(("Jetpack", "navy", ellipsoid(0, 11.5, 17.5, 9.2, 5.2, 9.5, seg=44, rings=28)))
    for s in (-1, 1):
        parts.append((f"Pod{'L' if s < 0 else 'R'}", "armor",
                      capsule((s * 5.2, 13.5, 13.5), (s * 5.2, 13.5, 22.5), 2.5, 2.5)))
        parts.append((f"Flame{'L' if s < 0 else 'R'}", "orange",
                      rounded_cone(s * 5.2, 13.5, 12.5, 2.2, 5.2, r_tip=0.6, rot_x=math.pi)))
        parts.append((f"Pauldron{'L' if s < 0 else 'R'}", "navy",
                      ellipsoid(s * 13.5, 0.0, 22.5, 5.0, 5.0, 4.5, seg=32, rings=22)))
        parts.append((f"Boot{'L' if s < 0 else 'R'}", "navy",
                      ellipsoid(s * 7.0, -5.5, 5.8, 4.6, 5.8, 3.4, seg=40, rings=26)))
        parts.append((f"Arm{'L' if s < 0 else 'R'}", "armor",
                      capsule((s * 13.0, -1.0, 21.0), (s * 14.5, -6.5, 14.0), 3.6, 3.2)))

    HZ = 39.0
    parts.append(("Helmet", "armor", ellipsoid(0, 0, HZ, 19.0, 18.0, 17.5, seg=88, rings=60)))
    parts.append(("Visor", "navy", ellipsoid(0, -6.0, HZ - 0.5, 14.5, 13.5, 11.5, seg=64, rings=40)))
    parts.append(("VisorShine", "shine",
                  ellipsoid(-5.2, -16.8, HZ + 2.2, 2.2, 1.0, 3.0, seg=24, rings=14, rot_z=0.3)))
    for s in (-1, 1):
        parts.append((f"EarPod{'L' if s < 0 else 'R'}", "gold",
                      ellipsoid(s * 14.5, 0.0, HZ + 14.5, 4.5, 3.5, 4.5, seg=32, rings=20)))
    parts.append(("Antenna", "gold", capsule((0, 0, HZ + 16.5), (0, 0, HZ + 24.5), 1.2, 0.9)))
    add_star(parts, 0, 0, HZ + 26.0, r_outer=3.2, r_inner=1.4, thick=1.1, ck="cyan", prefix="AntStar")
    write_3mf(OUT_DIR / "detail_16_astronaut_mech.3mf", "Detailed Space Mech Bear", colors, parts)


def build_detail_17_photographer():
    colors = {
        "tan":    ("FawnTan",     "#E09F67"),
        "cream":  ("FawnCream",   "#FFF5E4"),
        "antler": ("AntlerWood",  "#7F5539"),
        "cap":    ("NewsboyOlive","#606C38"),
        "dark":   ("CamBlack",    "#212529"),
        "silver": ("LensSilver",  "#CED4DA"),
        "pink":   ("CheekPink",   "#FF8FAB"),
        "eye":    ("InkBlack",    "#1D1D1F"),
        "shine":  ("PureWhite",   "#FFFFFF"),
        "base":   ("AutumnBase",  "#FFE1C6"),
    }
    parts = []
    add_scalloped_base(parts, 23.0, 3.2, rim_ck="cap", base_ck="base", lobes=14)
    parts.append(("Body", "tan", ellipsoid(0, 1.0, 14.5, 13.0, 12.2, 13.0, seg=80, rings=56)))
    parts.append(("Vest", "cap", ellipsoid(0, 1.0, 15.0, 13.4, 12.4, 10.5, seg=64, rings=40)))
    parts.append(("Scarf", "cream", torus(0, 0, 25.0, 10.5, 2.0, seg_u=56, seg_v=20)))
    for s in (-1, 1):
        parts.append((f"Foot{'L' if s < 0 else 'R'}", "antler",
                      ellipsoid(s * 7.0, -7.0, 5.5, 4.5, 5.8, 3.4, seg=40, rings=26)))
        parts.append((f"Arm{'L' if s < 0 else 'R'}", "tan",
                      capsule((s * 11.5, -1.8, 18.5), (s * 7.5, -12.0, 16.5), 3.5, 3.0)))

    # Retro DSLR Camera held in front
    CX, CY, CZ = 0.0, -14.5, 17.5
    parts.append(("CamBody", "dark", ellipsoid(CX, CY, CZ, 5.8, 2.6, 3.8, seg=36, rings=20)))
    parts.append(("CamTop", "silver", ellipsoid(CX, CY, CZ + 2.5, 5.4, 2.4, 1.4, seg=32, rings=16)))
    parts.append(("CamLens", "dark", capsule((CX, CY - 1.5, CZ), (CX, CY - 5.2, CZ), 2.5, 2.5)))
    parts.append(("CamGlass", "silver", ellipsoid(CX, CY - 5.4, CZ, 2.0, 0.8, 2.0, seg=24, rings=14)))
    parts.append(("CamShutter", "pink", ellipsoid(CX - 3.5, CY, CZ + 3.8, 0.8, 0.8, 0.8, seg=14, rings=10)))

    HZ = 38.5
    HRX, HRY, HRZ = 18.6, 17.2, 16.0
    parts.append(("Head", "tan", ellipsoid(0, 0, HZ, HRX, HRY, HRZ, seg=88, rings=60)))
    parts.append(("Muzzle", "cream", ellipsoid(0, -HRY + 0.5, HZ - 3.0, 6.2, 4.0, 4.0, seg=40, rings=28)))
    parts.append(("Nose", "antler", ellipsoid(0, -HRY - 2.8, HZ - 1.8, 2.0, 1.4, 1.3, seg=24, rings=16)))
    for s in (-1, 1):
        parts.append((f"Ear{'L' if s < 0 else 'R'}", "tan",
                      ellipsoid(s * 15.5, 0.5, HZ + 7.5, 5.2, 2.5, 3.2, seg=32, rings=22, rot_z=s * 0.35)))
        parts.append((f"Antler{'L' if s < 0 else 'R'}", "antler",
                      capsule((s * 8.5, 0, HZ + 13.5), (s * 13.0, 0, HZ + 23.5), 1.3, 1.0)))
    parts.append(("CapCrown", "cap", ellipsoid(0, 1.0, HZ + 14.2, 13.5, 14.2, 4.8, seg=56, rings=28)))
    parts.append(("CapVisor", "cap", ellipsoid(0, -10.5, HZ + 12.2, 10.5, 6.5, 1.4, seg=36, rings=16, rot_x=0.15)))

    add_chibi_eyes(parts, HRX, HRY, HZ, eye_x=6.6, eye_z_off=0.8, eye_rx=2.6, eye_rz=3.4, lash_ck="eye")
    add_blush(parts, HRX, HRY, HZ, cheek_x=11.0, cheek_z_off=-3.2, ck="pink")
    write_3mf(OUT_DIR / "detail_17_photographer.3mf", "Detailed Photographer Fawn", colors, parts)


def build_detail_18_magician():
    colors = {
        "fur":    ("SnowWhite",   "#FFFDF9"),
        "tux":    ("TuxBlack",    "#212529"),
        "red":    ("MagicRed",    "#E63946"),
        "gold":   ("MagicGold",   "#FFD166"),
        "pink":   ("EarPink",     "#FF9EBB"),
        "shine":  ("PureWhite",   "#FFFFFF"),
        "base":   ("StageBase",   "#3D2C6D"),
    }
    parts = []
    add_scalloped_base(parts, 23.0, 3.2, rim_ck="gold", base_ck="base", lobes=14)
    parts.append(("Tux", "tux", ellipsoid(0, 1.0, 14.5, 13.2, 12.2, 13.0, seg=80, rings=56)))
    parts.append(("Shirt", "fur", ellipsoid(0, -7.8, 16.5, 6.8, 4.5, 7.5, seg=40, rings=28)))
    add_bow(parts, 0, -10.8, 24.0, scale=0.95, ck="red", prefix="TuxBow")
    for s in (-1, 1):
        parts.append((f"Shoe{'L' if s < 0 else 'R'}", "tux",
                      ellipsoid(s * 7.0, -7.0, 5.5, 4.5, 5.8, 3.2, seg=40, rings=26)))
        parts.append((f"Arm{'L' if s < 0 else 'R'}", "tux",
                      capsule((s * 11.5, -1.5, 19.5), (s * 12.5, -8.5, 14.5), 3.5, 3.0)))
    # Magic Wand
    parts.append(("WandBody", "tux", capsule((12.5, -8.5, 14.5), (16.5, -13.5, 25.5), 0.9, 0.8)))
    parts.append(("WandTip", "shine", capsule((16.5, -13.5, 25.5), (17.5, -14.8, 28.2), 0.95, 0.95)))
    add_star(parts, 17.8, -15.2, 29.2, r_outer=3.0, r_inner=1.3, thick=0.9, ck="gold", prefix="WandStar")

    HZ = 37.8
    HRX, HRY, HRZ = 18.5, 17.2, 16.0
    parts.append(("Head", "fur", ellipsoid(0, 0, HZ, HRX, HRY, HRZ, seg=88, rings=60)))
    for s in (-1, 1):
        parts.append((f"Ear{'L' if s < 0 else 'R'}", "fur",
                      ellipsoid(s * 12.5, 1.0, HZ + 16.5, 4.5, 3.4, 11.0, seg=44, rings=28, rot_y=s * 0.35)))
        parts.append((f"InnerEar{'L' if s < 0 else 'R'}", "pink",
                      ellipsoid(s * 12.5, -1.0, HZ + 16.2, 2.5, 1.8, 7.8, seg=32, rings=20, rot_y=s * 0.35)))
    # Tall Top Hat + Red Band
    parts.append(("HatBrim", "tux", ellipsoid(0, 0, HZ + 14.5, 16.5, 16.0, 1.8, seg=64, rings=20)))
    parts.append(("HatBand", "red", torus(0, 0, HZ + 16.2, 10.2, 1.5, seg_u=56, seg_v=18)))
    parts.append(("HatCyl", "tux", capsule((0, 0, HZ + 15.5), (0, 0, HZ + 27.5), 10.2, 11.2, seg=56)))

    add_chibi_eyes(parts, HRX, HRY, HZ, eye_x=6.5, eye_z_off=0.8, eye_rx=2.6, eye_rz=3.4, eye_ck="tux", lash_ck="tux")
    add_blush(parts, HRX, HRY, HZ, cheek_x=10.8, cheek_z_off=-3.2, ck="pink")
    parts.append(("Nose", "pink", ellipsoid(0, -HRY + 0.1, HZ - 2.2, 1.8, 1.3, 1.3, seg=24, rings=16)))
    write_3mf(OUT_DIR / "detail_18_magician.3mf", "Detailed Magician Bunny", colors, parts)


def build_detail_19_scientist():
    colors = {
        "plum":   ("OwlPlum",     "#8D6E63"),
        "cream":  ("BellyCream",  "#FFF3E0"),
        "coat":   ("LabWhite",    "#FFFFFF"),
        "green":  ("PotionGreen", "#38B000"),
        "gold":   ("GearGold",    "#FFB703"),
        "orange": ("BeakOrange",  "#FF9F1C"),
        "pink":   ("CheekPink",   "#FF9AA2"),
        "eye":    ("InkBlack",    "#1D1D1F"),
        "shine":  ("PureWhite",   "#FFFFFF"),
        "base":   ("LabBase",     "#D8F3DC"),
    }
    parts = []
    add_scalloped_base(parts, 23.0, 3.2, rim_ck="gold", base_ck="base", lobes=14)
    parts.append(("LabCoat", "coat", ellipsoid(0, 0.5, 15.5, 14.5, 13.5, 14.2, seg=80, rings=56)))
    parts.append(("Pocket", "green", ellipsoid(-5.2, -12.8, 14.5, 2.6, 1.2, 2.8, seg=24, rings=14)))
    for s in (-1, 1):
        parts.append((f"Foot{'L' if s < 0 else 'R'}", "orange",
                      ellipsoid(s * 6.5, -7.2, 4.6, 4.2, 5.2, 2.2, seg=36, rings=22)))
        parts.append((f"Wing{'L' if s < 0 else 'R'}", "coat",
                      ellipsoid(s * 14.2, -1.0, 16.5, 3.2, 5.8, 8.2, seg=40, rings=26, rot_y=s * 0.3)))
    # Bubbling Erlenmeyer Flask
    parts.append(("FlaskBase", "green", rounded_cone(14.5, -8.5, 12.0, 4.2, 7.5, r_tip=1.5, seg=32)))
    parts.append(("FlaskNeck", "shine", capsule((14.5, -8.5, 18.5), (14.5, -8.5, 22.5), 1.4, 1.5)))
    parts.append(("Bubble1", "green", ellipsoid(14.5, -8.5, 24.5, 1.4, 1.4, 1.4, seg=18, rings=12)))

    HZ = 37.5
    HRX, HRY, HRZ = 18.5, 16.8, 15.8
    parts.append(("Head", "plum", ellipsoid(0, 0, HZ, HRX, HRY, HRZ, seg=88, rings=60)))
    for s in (-1, 1):
        parts.append((f"Disc{'L' if s < 0 else 'R'}", "cream",
                      ellipsoid(s * 6.5, -11.2, HZ + 0.5, 6.2, 3.8, 6.2, seg=40, rings=28)))
        parts.append((f"EarTuft{'L' if s < 0 else 'R'}", "plum",
                      rounded_cone(s * 12.0, 0.0, HZ + 11.5, 4.2, 7.5, r_tip=1.2, rot_y=s * 0.45)))
        # Oversized safety goggles
        parts.append((f"Goggle{'L' if s < 0 else 'R'}", "gold",
                      torus(s * 6.6, -16.8, HZ + 0.8, 4.5, 0.85, seg_u=44, seg_v=14, rot_x=math.pi / 2)))
    parts.append(("Beak", "orange", rounded_cone(0, -HRY + 0.5, HZ - 2.0, 2.5, 4.8, r_tip=0.8, rot_x=math.pi / 2)))
    add_chibi_eyes(parts, HRX, HRY, HZ, eye_x=6.6, eye_z_off=0.8, eye_rx=2.4, eye_rz=3.0)
    add_blush(parts, HRX, HRY, HZ, cheek_x=11.5, cheek_z_off=-3.2, ck="pink")
    write_3mf(OUT_DIR / "detail_19_scientist.3mf", "Detailed Scientist Owl", colors, parts)


def build_detail_20_picnic():
    colors = {
        "yellow": ("DuckyYellow", "#FFE066"),
        "orange": ("BillOrange",  "#FF922B"),
        "straw":  ("HatStraw",    "#F4D35E"),
        "blue":   ("PicnicBlue",  "#4EA8DE"),
        "red":    ("AppleRed",    "#E63946"),
        "wood":   ("BasketWood",  "#B5651D"),
        "pink":   ("CheekPink",   "#FF9AA2"),
        "eye":    ("InkBlack",    "#1D1D1F"),
        "shine":  ("PureWhite",   "#FFFFFF"),
        "base":   ("GrassBase",   "#B7E4C7"),
    }
    parts = []
    add_scalloped_base(parts, 23.0, 3.2, rim_ck="blue", base_ck="base", lobes=14)
    add_flower(parts, -14.5, -10.5, 4.5, petal_ck="shine", center_ck="yellow", scale=0.8, prefix="GrassFlw", rot_x=0.8)

    parts.append(("Body", "yellow", ellipsoid(0, 1.0, 14.5, 13.2, 12.5, 13.0, seg=80, rings=56)))
    parts.append(("Scarf", "blue", torus(0, 0, 24.8, 10.2, 1.8, seg_u=56, seg_v=20)))
    for s in (-1, 1):
        parts.append((f"Foot{'L' if s < 0 else 'R'}", "orange",
                      ellipsoid(s * 6.8, -7.5, 4.8, 4.8, 5.8, 2.2, seg=36, rings=22)))
        parts.append((f"Wing{'L' if s < 0 else 'R'}", "yellow",
                      ellipsoid(s * 13.8, -0.5, 18.5, 3.0, 4.8, 6.2, seg=36, rings=24, rot_y=s * 0.4)))

    # Picnic Basket with Apple & Baguette
    BX, BY, BZ = 14.5, -8.5, 8.5
    parts.append(("Basket", "wood", ellipsoid(BX, BY, BZ, 5.2, 4.2, 4.2, seg=36, rings=22)))
    parts.append(("BasketHandle", "wood", torus(BX, BY, BZ + 3.5, 4.2, 0.8, seg_u=36, seg_v=12, rot_x=math.pi / 2, arc=math.pi)))
    parts.append(("Apple", "red", ellipsoid(BX - 1.5, BY, BZ + 4.5, 2.2, 2.2, 2.0, seg=24, rings=16)))
    parts.append(("Baguette", "straw", capsule((BX + 1.0, BY, BZ + 3.5), (BX + 3.5, BY - 1.5, BZ + 8.5), 1.4, 1.2)))

    HZ = 36.8
    HRX, HRY, HRZ = 18.2, 16.8, 15.8
    parts.append(("Head", "yellow", ellipsoid(0, 0, HZ, HRX, HRY, HRZ, seg=88, rings=60)))
    parts.append(("Bill", "orange", ellipsoid(0, -HRY - 1.5, HZ - 2.5, 5.2, 4.2, 2.4, seg=36, rings=24)))
    add_chibi_eyes(parts, HRX, HRY, HZ, eye_x=6.6, eye_z_off=1.2, eye_rx=2.5, eye_rz=3.2, lash_ck="eye")
    add_blush(parts, HRX, HRY, HZ, cheek_x=11.0, cheek_z_off=-2.5, ck="pink")

    # Straw Boater Hat
    parts.append(("BoaterBrim", "straw", ellipsoid(0, 0, HZ + 13.5, 18.5, 18.0, 1.5, seg=64, rings=18)))
    parts.append(("BoaterBand", "blue", torus(0, 0, HZ + 15.2, 11.5, 1.3, seg_u=56, seg_v=16)))
    parts.append(("BoaterTop", "straw", capsule((0, 0, HZ + 14.0), (0, 0, HZ + 19.5), 11.5, 11.2, seg=56)))

    write_3mf(OUT_DIR / "detail_20_picnic.3mf", "Detailed Picnic Duck", colors, parts)


if __name__ == "__main__":
    build_detail_16_astronaut_mech()
    build_detail_17_photographer()
    build_detail_18_magician()
    build_detail_19_scientist()
    build_detail_20_picnic()
