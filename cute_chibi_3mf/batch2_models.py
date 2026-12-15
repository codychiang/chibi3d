"""Batch 2: 5 brand-new detailed cute Q-version chibi figurines in .3mf format."""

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
    tube_curve,
    write_3mf,
)

OUT_DIR = Path(__file__).parent / "3mf"
OUT_DIR.mkdir(exist_ok=True)


def build_chibi_shiba():
    colors = {
        "tan":    ("ShibaTan",    "#E59A54"),
        "cream":  ("ShibaCream",  "#FFF5E4"),
        "green":  ("BandanaGreen","#2A9D8F"),
        "pink":   ("RosyPink",    "#FF9AA2"),
        "eye":    ("InkBlack",    "#1D1D1F"),
        "shine":  ("PureWhite",   "#FFFFFF"),
        "base":   ("SakuraBase",  "#FFD6E0"),
    }
    parts = []
    add_scalloped_base(parts, 22.5, 3.2, rim_ck="cream", base_ck="base", lobes=14)

    parts.append(("Body", "tan", ellipsoid(0, 1.0, 14.5, 13.5, 12.5, 13.5, seg=80, rings=56)))
    parts.append(("Belly", "cream", ellipsoid(0, -7.5, 13.8, 8.2, 5.5, 8.8, seg=48, rings=32)))

    for s in (-1, 1):
        parts.append((f"Foot{'L' if s < 0 else 'R'}", "cream",
                      ellipsoid(s * 7.2, -7.2, 5.6, 4.6, 5.8, 3.5, seg=40, rings=26, rot_z=s * 0.2)))
        parts.append((f"Arm{'L' if s < 0 else 'R'}", "tan",
                      capsule((s * 11.8, -1.8, 18.0), (s * 10.5, -8.5, 11.5), 3.8, 3.4)))
        parts.append((f"Paw{'L' if s < 0 else 'R'}", "cream",
                      ellipsoid(s * 10.4, -9.2, 10.8, 3.4, 3.4, 2.8, seg=28, rings=20)))

    # Green bandana collar
    parts.append(("BandanaRing", "green", torus(0, 0.0, 24.8, 10.6, 2.0, seg_u=64, seg_v=22)))
    parts.append(("BandanaKnot", "green", rounded_cone(0, -11.5, 24.5, 4.5, 6.5, r_tip=1.0, rot_x=math.pi + 0.35)))

    # Curled fluffy Shiba tail
    tail_pts = [(0, 12.0, 9.0), (4.5, 15.8, 14.0), (2.5, 14.5, 20.5), (-2.5, 11.5, 21.0)]
    parts.append(("Tail", "tan", tube_curve(tail_pts, [3.2, 3.8, 3.6, 2.8], seg=30)))

    HZ = 38.8
    HRX, HRY, HRZ = 19.2, 17.5, 16.5
    parts.append(("Head", "tan", ellipsoid(0, 0, HZ, HRX, HRY, HRZ, seg=88, rings=60)))
    parts.append(("CheekCream", "cream", ellipsoid(0, -7.5, HZ - 4.2, 14.5, 11.0, 9.5, seg=56, rings=36)))
    parts.append(("Muzzle", "cream", ellipsoid(0, -HRY + 0.5, HZ - 3.0, 5.6, 4.2, 4.0, seg=40, rings=28)))
    parts.append(("Nose", "eye", ellipsoid(0, -HRY - 3.0, HZ - 1.8, 2.1, 1.4, 1.4, seg=28, rings=18)))

    # Cute Shiba eyebrow dots ("maro" brows)
    for s in (-1, 1):
        parts.append((f"Brow{'L' if s < 0 else 'R'}", "cream",
                      ellipsoid(s * 5.8, -14.8, HZ + 6.8, 2.0, 1.3, 1.4, seg=24, rings=16)))
        parts.append((f"Ear{'L' if s < 0 else 'R'}", "tan",
                      rounded_cone(s * 11.8, 0.5, HZ + 11.2, 5.8, 10.5, r_tip=1.5, rot_y=s * 0.38)))
        parts.append((f"InnerEar{'L' if s < 0 else 'R'}", "cream",
                      rounded_cone(s * 11.8, -2.2, HZ + 11.0, 3.4, 7.2, r_tip=0.9, rot_y=s * 0.38)))

    add_chibi_eyes(parts, HRX, HRY, HZ, eye_x=6.8, eye_z_off=1.2, eye_rx=2.6, eye_rz=3.3)
    add_blush(parts, HRX, HRY, HZ, cheek_x=11.5, cheek_z_off=-3.2)

    write_3mf(OUT_DIR / "chibi_shiba.3mf", "Chibi Shiba Inu", colors, parts)


def build_chibi_frog():
    colors = {
        "green":  ("FrogGreen",   "#7ED957"),
        "belly":  ("MintCream",   "#E9F7CA"),
        "yellow": ("RainYellow",  "#FFD166"),
        "pink":   ("LotusPink",   "#FF8FAB"),
        "eye":    ("InkBlack",    "#1A1A1D"),
        "shine":  ("PureWhite",   "#FFFFFF"),
        "base":   ("PondBlue",    "#BDE0FE"),
    }
    parts = []
    add_scalloped_base(parts, 22.5, 3.2, rim_ck="pink", base_ck="base", lobes=14)

    # Frog body + yellow raincoat
    parts.append(("Body", "yellow", ellipsoid(0, 1.0, 14.5, 13.8, 12.8, 13.2, seg=80, rings=56)))
    parts.append(("CoatCollar", "yellow", torus(0, 0, 24.5, 11.2, 2.4, seg_u=64, seg_v=22)))
    for k in range(3):
        parts.append((f"CoatBtn{k}", "pink", ellipsoid(0, -12.6, 18.5 - k * 3.8, 1.2, 1.0, 1.2, seg=20, rings=14)))

    for s in (-1, 1):
        parts.append((f"Foot{'L' if s < 0 else 'R'}", "green",
                      ellipsoid(s * 7.5, -7.2, 5.2, 5.0, 6.2, 2.6, seg=40, rings=26, rot_z=s * 0.3)))
        parts.append((f"Arm{'L' if s < 0 else 'R'}", "yellow",
                      capsule((s * 12.2, -1.5, 18.5), (s * 14.0, -6.5, 12.0), 3.8, 3.4)))
        parts.append((f"Hand{'L' if s < 0 else 'R'}", "green",
                      ellipsoid(s * 14.2, -7.2, 11.2, 3.2, 3.2, 2.6, seg=28, rings=20)))

    # Wide cute frog head
    HZ = 36.5
    HRX, HRY, HRZ = 20.5, 17.5, 14.5
    parts.append(("Head", "green", ellipsoid(0, 0, HZ, HRX, HRY, HRZ, seg=88, rings=60)))
    parts.append(("Chin", "belly", ellipsoid(0, -6.5, HZ - 4.8, 14.0, 10.5, 7.5, seg=48, rings=32)))

    # Popped-up frog eyes on top of head
    for s in (-1, 1):
        ex, ey, ez = s * 9.5, -5.5, HZ + 12.5
        parts.append((f"EyeDome{'L' if s < 0 else 'R'}", "green",
                      ellipsoid(ex, ey, ez, 5.6, 5.2, 5.6, seg=40, rings=28)))
        parts.append((f"EyeBall{'L' if s < 0 else 'R'}", "eye",
                      ellipsoid(ex, ey - 3.6, ez, 3.2, 2.2, 3.4, seg=32, rings=22)))
        parts.append((f"Shine{'L' if s < 0 else 'R'}", "shine",
                      ellipsoid(ex + 0.8, ey - 5.2, ez + 1.2, 1.1, 0.8, 1.2, seg=20, rings=12)))

    add_blush(parts, HRX, HRY, HZ, cheek_x=12.5, cheek_z_off=-2.5)
    # Cute little lotus flower on head
    add_flower(parts, 0, -2.0, HZ + 14.5, petal_ck="pink", center_ck="yellow", scale=0.95, prefix="HeadLotus")

    write_3mf(OUT_DIR / "chibi_frog.3mf", "Chibi Raincoat Frog", colors, parts)


def build_chibi_panda():
    colors = {
        "white":  ("PandaWhite",  "#FAF9F6"),
        "black":  ("PandaBlack",  "#222226"),
        "bamboo": ("BambooGreen", "#52B788"),
        "pink":   ("CheekPink",   "#FF9AA2"),
        "shine":  ("PureWhite",   "#FFFFFF"),
        "base":   ("BambooBase",  "#D8F3DC"),
    }
    parts = []
    add_scalloped_base(parts, 22.5, 3.2, rim_ck="bamboo", base_ck="base", lobes=14)

    parts.append(("Body", "white", ellipsoid(0, 1.0, 14.5, 14.0, 12.8, 13.5, seg=80, rings=56)))
    parts.append(("ShoulderBand", "black", torus(0, 0.5, 21.8, 11.4, 2.8, seg_u=64, seg_v=24)))
    parts.append(("Tail", "black", ellipsoid(0, 14.0, 8.5, 3.8, 3.8, 3.8, seg=28, rings=20)))

    for s in (-1, 1):
        parts.append((f"Foot{'L' if s < 0 else 'R'}", "black",
                      ellipsoid(s * 7.8, -7.2, 5.8, 4.8, 6.0, 3.8, seg=40, rings=26, rot_z=s * 0.25)))
        parts.append((f"Pad{'L' if s < 0 else 'R'}", "pink",
                      ellipsoid(s * 7.8, -12.4, 5.6, 2.2, 1.2, 2.0, seg=24, rings=16)))
        parts.append((f"Arm{'L' if s < 0 else 'R'}", "black",
                      capsule((s * 12.0, -1.5, 19.0), (s * 5.8, -11.5, 14.5), 4.0, 3.5)))

    # Bamboo stalk held in front
    parts.append(("BambooStalk", "bamboo", capsule((-2.0, -13.5, 6.5), (4.5, -13.5, 25.0), 2.1, 2.0)))
    for znode in (11.5, 17.5, 22.5):
        t = (znode - 6.5) / 18.5
        parts.append((f"BNode{znode}", "bamboo", torus(-2.0 + 6.5 * t, -13.5, znode, 2.2, 0.5, seg_u=28, seg_v=12)))
    parts.append(("BLeaf1", "bamboo", ellipsoid(7.5, -13.5, 25.5, 3.8, 1.2, 1.6, seg=24, rings=16, rot_y=-0.3)))
    parts.append(("BLeaf2", "bamboo", ellipsoid(6.5, -13.5, 23.0, 3.2, 1.1, 1.4, seg=24, rings=16, rot_y=0.4)))

    HZ = 38.8
    HRX, HRY, HRZ = 19.5, 17.8, 16.5
    parts.append(("Head", "white", ellipsoid(0, 0, HZ, HRX, HRY, HRZ, seg=88, rings=60)))
    for s in (-1, 1):
        parts.append((f"Ear{'L' if s < 0 else 'R'}", "black",
                      ellipsoid(s * 14.5, 0.5, HZ + 13.0, 5.8, 3.8, 5.8, seg=40, rings=28)))
        # Panda eye patches
        parts.append((f"Patch{'L' if s < 0 else 'R'}", "black",
                      ellipsoid(s * 7.0, -14.8, HZ + 0.8, 4.6, 2.4, 5.5, seg=36, rings=24, rot_z=s * 0.28)))
        parts.append((f"EyeWhite{'L' if s < 0 else 'R'}", "shine",
                      ellipsoid(s * 6.8, -16.6, HZ + 1.2, 2.0, 1.2, 2.4, seg=28, rings=18)))
        parts.append((f"Pupil{'L' if s < 0 else 'R'}", "black",
                      ellipsoid(s * 6.8, -17.3, HZ + 1.2, 1.2, 0.9, 1.5, seg=24, rings=16)))
        parts.append((f"Shine{'L' if s < 0 else 'R'}", "shine",
                      ellipsoid(s * 6.8 + 0.4, -17.9, HZ + 2.0, 0.6, 0.5, 0.7, seg=16, rings=10)))

    add_blush(parts, HRX, HRY, HZ, cheek_x=12.0, cheek_z_off=-3.2)
    parts.append(("Nose", "black", ellipsoid(0, -HRY + 0.1, HZ - 2.2, 2.3, 1.5, 1.5, seg=28, rings=18)))

    write_3mf(OUT_DIR / "chibi_panda.3mf", "Chibi Bamboo Panda", colors, parts)


def build_chibi_witch():
    colors = {
        "skin":   ("PeachSkin",   "#FFE2D1"),
        "hair":   ("VioletHair",  "#6C5CE7"),
        "hat":    ("WitchPlum",   "#3D2C6D"),
        "gold":   ("MagicGold",   "#FFD166"),
        "pink":   ("BlushPink",   "#FF9AA2"),
        "eye":    ("InkBlack",    "#1D1D1F"),
        "shine":  ("PureWhite",   "#FFFFFF"),
        "base":   ("StarBase",    "#D8CCFF"),
    }
    parts = []
    add_scalloped_base(parts, 22.5, 3.2, rim_ck="gold", base_ck="base", lobes=14)

    # Cloak / Dress body
    parts.append(("Dress", "hat", rounded_cone(0, 0.5, 3.2, 14.5, 22.0, r_tip=6.5, seg=64)))
    parts.append(("CapeCollar", "hair", torus(0, 0, 23.2, 9.2, 2.0, seg_u=56, seg_v=20)))
    add_star(parts, 0, -10.8, 22.2, r_outer=3.2, r_inner=1.4, thick=1.0, ck="gold", prefix="CloakStar")

    for s in (-1, 1):
        parts.append((f"Shoe{'L' if s < 0 else 'R'}", "hat",
                      ellipsoid(s * 6.0, -7.0, 4.8, 3.8, 5.2, 2.6, seg=32, rings=20)))
        parts.append((f"Arm{'L' if s < 0 else 'R'}", "hat",
                      capsule((s * 9.5, -1.5, 20.5), (s * 12.5, -6.5, 14.5), 3.4, 3.0)))
        parts.append((f"Hand{'L' if s < 0 else 'R'}", "skin",
                      ellipsoid(s * 12.8, -7.2, 14.0, 2.6, 2.6, 2.4, seg=24, rings=16)))

    # Magic wand in right hand (+X)
    parts.append(("WandShaft", "gold", capsule((12.8, -7.2, 14.0), (16.5, -12.0, 26.0), 0.9, 0.7)))
    add_star(parts, 16.8, -12.4, 27.5, r_outer=3.8, r_inner=1.7, thick=1.1, ck="gold", prefix="WandStar")

    HZ = 37.0
    HRX, HRY, HRZ = 17.8, 16.5, 15.8
    parts.append(("Head", "skin", ellipsoid(0, 0, HZ, HRX, HRY, HRZ, seg=88, rings=60)))

    # Cute bob hair + side bangs
    parts.append(("HairBack", "hair", ellipsoid(0, 2.5, HZ + 1.5, 18.8, 16.5, 16.5, seg=64, rings=44)))
    for s in (-1, 1):
        parts.append((f"SideHair{'L' if s < 0 else 'R'}", "hair",
                      capsule((s * 15.5, -3.5, HZ + 5.5), (s * 15.2, -5.5, HZ - 10.5), 4.6, 3.5)))
        parts.append((f"Bangs{'L' if s < 0 else 'R'}", "hair",
                      ellipsoid(s * 6.5, -13.5, HZ + 9.2, 7.2, 4.2, 4.8, seg=32, rings=22, rot_z=s * -0.25)))

    add_chibi_eyes(parts, HRX, HRY, HZ, eye_x=6.4, eye_z_off=0.5, eye_rx=2.7, eye_rz=3.6, iris_ck="hair", lash_ck="eye")
    add_blush(parts, HRX, HRY, HZ, cheek_x=10.8, cheek_z_off=-3.6)

    # Big cute witch hat
    parts.append(("HatBrim", "hat", ellipsoid(0, 0, HZ + 12.0, 24.5, 23.5, 2.4, seg=72, rings=24, rot_x=0.08)))
    parts.append(("HatBand", "gold", torus(0, 0, HZ + 13.8, 13.0, 1.8, seg_u=64, seg_v=18, rot_x=0.08)))
    parts.append(("HatCone", "hat", rounded_cone(0, 0.5, HZ + 13.5, 13.2, 21.0, r_tip=1.8, seg=56, rot_x=0.18, rot_y=-0.12)))
    add_star(parts, 0, -14.2, HZ + 14.5, r_outer=3.0, r_inner=1.3, thick=1.0, ck="gold", prefix="HatStar")

    write_3mf(OUT_DIR / "chibi_witch.3mf", "Chibi Little Witch", colors, parts)


def build_chibi_angel():
    colors = {
        "skin":   ("PeachSkin",   "#FFE5D4"),
        "hair":   ("HoneyBlonde", "#F9C74F"),
        "robe":   ("CloudWhite",  "#FFFFFF"),
        "sky":    ("SkyBlue",     "#90E0EF"),
        "gold":   ("HaloGold",    "#FFB703"),
        "pink":   ("BlushPink",   "#FF9AA2"),
        "eye":    ("InkBlack",    "#1D1D1F"),
        "shine":  ("PureWhite",   "#FFFFFF"),
        "base":   ("CloudBase",   "#CAF0F8"),
    }
    parts = []
    add_scalloped_base(parts, 22.5, 3.2, rim_ck="robe", base_ck="base", lobes=12)

    parts.append(("Robe", "robe", rounded_cone(0, 0.5, 3.2, 14.0, 21.5, r_tip=6.8, seg=64)))
    parts.append(("Sash", "sky", torus(0, 0.2, 16.5, 10.6, 1.5, seg_u=56, seg_v=18)))
    add_star(parts, 0, -10.5, 21.0, r_outer=3.0, r_inner=1.4, thick=1.0, ck="gold", prefix="ChestStar")

    for s in (-1, 1):
        parts.append((f"Arm{'L' if s < 0 else 'R'}", "robe",
                      capsule((s * 9.5, -1.5, 20.5), (s * 6.5, -10.0, 17.5), 3.4, 3.0)))
        parts.append((f"Hand{'L' if s < 0 else 'R'}", "skin",
                      ellipsoid(s * 5.8, -10.8, 17.5, 2.5, 2.5, 2.4, seg=24, rings=16)))
        # Feathered angel wings on back
        parts.append((f"WingTop{'L' if s < 0 else 'R'}", "robe",
                      ellipsoid(s * 12.5, 10.5, 22.5, 8.5, 2.6, 4.5, seg=36, rings=24, rot_y=s * -0.45, rot_z=s * 0.3)))
        parts.append((f"WingBot{'L' if s < 0 else 'R'}", "sky",
                      ellipsoid(s * 10.5, 10.2, 17.5, 6.2, 2.2, 3.2, seg=32, rings=20, rot_y=s * -0.3, rot_z=s * 0.2)))

    HZ = 37.5
    HRX, HRY, HRZ = 18.0, 16.6, 15.8
    parts.append(("Head", "skin", ellipsoid(0, 0, HZ, HRX, HRY, HRZ, seg=88, rings=60)))
    parts.append(("HairCap", "hair", ellipsoid(0, 1.8, HZ + 2.2, 18.8, 16.5, 15.8, seg=64, rings=44)))
    for s in (-1, 1):
        parts.append((f"Curl{'L' if s < 0 else 'R'}", "hair",
                      ellipsoid(s * 15.5, -2.5, HZ - 3.5, 4.8, 4.5, 6.5, seg=32, rings=22)))
        parts.append((f"Bangs{'L' if s < 0 else 'R'}", "hair",
                      ellipsoid(s * 6.0, -13.5, HZ + 9.0, 7.0, 4.2, 4.5, seg=32, rings=22, rot_z=s * -0.2)))

    add_chibi_eyes(parts, HRX, HRY, HZ, eye_x=6.4, eye_z_off=0.5, eye_rx=2.7, eye_rz=3.6, iris_ck="sky", lash_ck="eye")
    add_blush(parts, HRX, HRY, HZ, cheek_x=10.8, cheek_z_off=-3.6)

    # Golden halo
    parts.append(("Halo", "gold", torus(0, 0, HZ + 21.5, 10.5, 1.5, seg_u=64, seg_v=20)))

    write_3mf(OUT_DIR / "chibi_angel.3mf", "Chibi Cloud Angel", colors, parts)


if __name__ == "__main__":
    build_chibi_shiba()
    build_chibi_frog()
    build_chibi_panda()
    build_chibi_witch()
    build_chibi_angel()
