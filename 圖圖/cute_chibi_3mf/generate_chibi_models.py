"""Batch 1 (Refined): 5 high-detail cute Q-version chibi figurines in .3mf format."""

import math
from pathlib import Path

from chibi_lib import (
    add_blush,
    add_bow,
    add_chibi_eyes,
    add_crown,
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


def build_chibi_neko():
    colors = {
        "cream": ("CreamWhite", "#FFF8EE"),
        "pink":  ("SakuraPink", "#FF9EBB"),
        "red":   ("CollarRed",  "#E63946"),
        "gold":  ("BellGold",   "#FFD166"),
        "calico":("ApricotTabby","#F4A261"),
        "eye":   ("InkBlack",   "#1D1D1F"),
        "shine": ("PureWhite",  "#FFFFFF"),
        "base":  ("MatchaBase", "#CFE8D5"),
    }
    parts = []
    add_scalloped_base(parts, 22.5, 3.2, rim_ck="gold", base_ck="base", lobes=14)

    parts.append(("Body", "cream", ellipsoid(0, 1.0, 14.5, 13.5, 12.5, 13.5, seg=80, rings=56)))
    parts.append(("Belly", "shine", ellipsoid(0, -7.2, 13.5, 7.8, 5.2, 8.2, seg=48, rings=32)))

    for s in (-1, 1):
        parts.append((f"Foot{'L' if s < 0 else 'R'}", "cream",
                      ellipsoid(s * 7.2, -7.5, 5.8, 4.8, 5.8, 3.6, seg=40, rings=26, rot_z=s * 0.2)))
        parts.append((f"ToeBean{'L' if s < 0 else 'R'}", "pink",
                      ellipsoid(s * 7.2, -12.2, 5.4, 2.2, 1.2, 1.8, seg=24, rings=16)))

    # Raised lucky paw + right paw holding a golden koban coin
    parts.append(("ArmL", "cream", capsule((-11.5, -2.5, 18.0), (-13.8, -7.5, 25.8), 4.0, 3.8)))
    parts.append(("ArmR", "cream", capsule((11.5, -2.0, 17.5), (8.5, -10.0, 12.5), 4.0, 3.6)))
    parts.append(("KobanCoin", "gold", ellipsoid(6.5, -12.5, 14.0, 3.8, 1.4, 5.2, seg=36, rings=24, rot_z=0.3)))

    parts.append(("Collar", "red", torus(0, 0.2, 24.8, 10.6, 2.1, seg_u=64, seg_v=24)))
    parts.append(("Bell", "gold", ellipsoid(0, -11.4, 22.8, 3.2, 3.2, 3.2, seg=36, rings=24)))

    HZ = 39.0
    HRX, HRY, HRZ = 19.5, 17.8, 16.8
    parts.append(("Head", "cream", ellipsoid(0, 0, HZ, HRX, HRY, HRZ, seg=88, rings=60)))

    # Cute tabby forehead stripes
    for k, xoff in enumerate((-3.2, 0.0, 3.2)):
        parts.append((f"Stripe{k}", "calico",
                      ellipsoid(xoff, -13.5 + abs(xoff) * 0.3, HZ + 9.2, 0.9, 1.4, 3.2, seg=20, rings=14, rot_x=0.55)))

    for s in (-1, 1):
        parts.append((f"Ear{'L' if s < 0 else 'R'}", "cream",
                      rounded_cone(s * 11.5, 0.5, HZ + 11.5, 6.2, 11.0, r_tip=1.5, rot_y=s * 0.35)))
        parts.append((f"InnerEar{'L' if s < 0 else 'R'}", "pink",
                      rounded_cone(s * 11.5, -2.5, HZ + 11.2, 3.8, 7.8, r_tip=1.0, rot_y=s * 0.35)))

    add_chibi_eyes(parts, HRX, HRY, HZ, eye_x=6.8, eye_z_off=1.2, eye_rx=2.7, eye_rz=3.6, lash_ck="eye")
    add_blush(parts, HRX, HRY, HZ, cheek_x=11.5, cheek_z_off=-3.5)
    parts.append(("Nose", "pink", ellipsoid(0, -HRY + 0.1, HZ - 2.2, 2.0, 1.4, 1.4, seg=28, rings=18)))
    for s in (-1, 1):
        for k, dz in enumerate((-1.8, -3.8)):
            parts.append((f"Whisker{'L' if s < 0 else 'R'}{k}", "eye",
                          capsule((s * 13.0, -HRY + 4.5, HZ + dz), (s * 18.5, -HRY + 6.5, HZ + dz + 0.6), 0.65, 0.5)))

    tail_pts = [(0, 12.0, 7.5), (10.0, 14.5, 8.5), (15.5, 8.5, 11.0), (16.5, 1.5, 15.5)]
    tail_rad = [3.2, 3.0, 2.8, 3.1]
    parts.append(("Tail", "cream", tube_curve(tail_pts, tail_rad, seg=32)))

    write_3mf(OUT_DIR / "chibi_neko.3mf", "Chibi Lucky Cat", colors, parts)


def build_chibi_usagi():
    colors = {
        "fur":    ("SnowWhite",    "#FFFDF9"),
        "pink":   ("PeachPink",    "#FFA6C1"),
        "orange": ("CarrotOrange", "#FF7B29"),
        "leaf":   ("SproutGreen",  "#4CAF50"),
        "gold":   ("FlowerGold",   "#FFD166"),
        "eye":    ("DarkBrown",    "#2B1E1A"),
        "shine":  ("PureWhite",    "#FFFFFF"),
        "base":   ("LavenderBase", "#E2D4F0"),
    }
    parts = []
    add_scalloped_base(parts, 22.5, 3.2, rim_ck="pink", base_ck="base", lobes=14)

    parts.append(("Body", "fur", ellipsoid(0, 1.0, 14.0, 13.0, 12.0, 13.0, seg=80, rings=56)))
    parts.append(("Belly", "pink", ellipsoid(0, -7.2, 13.5, 7.5, 5.2, 8.2, seg=48, rings=32)))

    for s in (-1, 1):
        parts.append((f"Foot{'L' if s < 0 else 'R'}", "fur",
                      ellipsoid(s * 7.2, -7.0, 5.5, 4.6, 6.2, 3.4, seg=40, rings=26, rot_z=s * 0.25)))
    parts.append(("Tail", "fur", ellipsoid(0, 13.5, 8.5, 4.5, 4.5, 4.5, seg=36, rings=24)))

    # Neck ruffle + bow
    parts.append(("Collar", "pink", torus(0, 0.0, 24.5, 9.8, 1.6, seg_u=56, seg_v=20)))
    add_bow(parts, 0, -10.8, 24.2, scale=0.85, ck="pink", prefix="NeckBow")

    # Arms holding carrot
    for s in (-1, 1):
        parts.append((f"Arm{'L' if s < 0 else 'R'}", "fur",
                      capsule((s * 11.0, -2.0, 17.5), (s * 4.8, -12.5, 15.0), 3.6, 3.2)))
    parts.append(("CarrotBody", "orange",
                  rounded_cone(0, -14.2, 22.0, 3.2, 11.0, r_tip=1.0, rot_x=math.pi + 0.12)))
    for s in (-1, 0, 1):
        parts.append((f"CarrotLeaf{s}", "leaf",
                      capsule((0, -14.5, 21.6), (s * 2.8, -14.8, 25.8), 1.3, 0.9)))

    HZ = 37.5
    HRX, HRY, HRZ = 18.5, 17.2, 16.5
    parts.append(("Head", "fur", ellipsoid(0, 0, HZ, HRX, HRY, HRZ, seg=88, rings=60)))

    for s in (-1, 1):
        parts.append((f"Ear{'L' if s < 0 else 'R'}", "fur",
                      ellipsoid(s * 8.5, 1.0, HZ + 20.5, 4.8, 3.6, 13.0, seg=48, rings=32, rot_y=s * 0.18, rot_x=-0.12)))
        parts.append((f"InnerEar{'L' if s < 0 else 'R'}", "pink",
                      ellipsoid(s * 8.5, -1.2, HZ + 20.0, 2.7, 2.0, 9.2, seg=36, rings=24, rot_y=s * 0.18, rot_x=-0.12)))

    # Cute flower hairclip on right ear
    add_flower(parts, 10.5, -3.2, HZ + 13.5, petal_ck="pink", center_ck="gold", scale=0.95, prefix="EarFlower")

    add_chibi_eyes(parts, HRX, HRY, HZ, eye_x=6.5, eye_z_off=1.0, eye_rx=2.6, eye_rz=3.4, lash_ck="eye")
    add_blush(parts, HRX, HRY, HZ, cheek_x=10.8, cheek_z_off=-3.2)
    parts.append(("Nose", "pink", ellipsoid(0, -HRY + 0.1, HZ - 2.2, 1.8, 1.3, 1.3, seg=28, rings=18)))

    write_3mf(OUT_DIR / "chibi_usagi.3mf", "Chibi Bunny", colors, parts)


def build_chibi_bear():
    colors = {
        "brown": ("CaramelBrown", "#C68B59"),
        "cream": ("MilkCream",    "#F6E7CB"),
        "red":   ("RibbonRed",    "#E04F5F"),
        "gold":  ("CrownGold",    "#FFD166"),
        "pink":  ("RosyPink",     "#FF9AA2"),
        "eye":   ("Espresso",     "#1F140E"),
        "shine": ("PureWhite",    "#FFFFFF"),
        "base":  ("HoneyBase",    "#FFE5A3"),
    }
    parts = []
    add_scalloped_base(parts, 22.5, 3.2, rim_ck="brown", base_ck="base", lobes=14)

    parts.append(("Body", "brown", ellipsoid(0, 1.0, 14.5, 14.0, 12.8, 13.5, seg=80, rings=56)))
    parts.append(("Belly", "cream", ellipsoid(0, -7.8, 14.2, 8.2, 5.5, 8.8, seg=48, rings=32)))

    for s in (-1, 1):
        parts.append((f"Foot{'L' if s < 0 else 'R'}", "brown",
                      ellipsoid(s * 7.8, -7.2, 5.8, 4.8, 6.0, 3.8, seg=40, rings=26, rot_z=s * 0.25)))
        parts.append((f"Pad{'L' if s < 0 else 'R'}", "cream",
                      ellipsoid(s * 7.8, -12.4, 5.6, 2.5, 1.2, 2.2, seg=24, rings=16)))
        parts.append((f"Arm{'L' if s < 0 else 'R'}", "brown",
                      capsule((s * 12.2, -1.5, 18.5), (s * 14.2, -6.5, 12.0), 4.0, 3.6)))
    parts.append(("Tail", "brown", ellipsoid(0, 14.0, 8.5, 3.8, 3.8, 3.8, seg=32, rings=20)))

    add_bow(parts, 0, -11.2, 24.5, scale=1.1, ck="red", prefix="Bow")

    HZ = 39.0
    HRX, HRY, HRZ = 19.2, 17.5, 16.5
    parts.append(("Head", "brown", ellipsoid(0, 0, HZ, HRX, HRY, HRZ, seg=88, rings=60)))
    for s in (-1, 1):
        parts.append((f"Ear{'L' if s < 0 else 'R'}", "brown",
                      ellipsoid(s * 14.2, 0.5, HZ + 13.0, 5.8, 3.8, 5.8, seg=40, rings=28)))
        parts.append((f"InnerEar{'L' if s < 0 else 'R'}", "cream",
                      ellipsoid(s * 14.2, -1.8, HZ + 12.8, 3.4, 2.0, 3.4, seg=32, rings=20)))

    # Cute royal mini-crown
    add_crown(parts, 0, 0, HZ + 15.8, r=5.8, h=5.0, ck="gold", gem_ck="red")

    parts.append(("Muzzle", "cream", ellipsoid(0, -HRY + 0.5, HZ - 3.2, 6.2, 4.2, 4.8, seg=44, rings=30)))
    parts.append(("Nose", "eye", ellipsoid(0, -HRY - 3.0, HZ - 1.8, 2.4, 1.6, 1.6, seg=28, rings=18)))
    add_chibi_eyes(parts, HRX, HRY, HZ, eye_x=6.8, eye_z_off=1.8, eye_rx=2.5, eye_rz=3.1)
    add_blush(parts, HRX, HRY, HZ, cheek_x=11.5, cheek_z_off=-2.8)

    write_3mf(OUT_DIR / "chibi_bear.3mf", "Chibi Honey Bear", colors, parts)


def build_chibi_penguin():
    colors = {
        "slate":  ("PenguinBlue", "#5B7C99"),
        "white":  ("SnowBelly",   "#FAF9F6"),
        "orange": ("BeakOrange",  "#FF9F1C"),
        "red":    ("BeanieRed",   "#E63946"),
        "pink":   ("CheekPink",   "#FF9AA2"),
        "eye":    ("InkBlack",    "#1A1A1D"),
        "shine":  ("PureWhite",   "#FFFFFF"),
        "base":   ("IceBase",     "#D6EEFF"),
    }
    parts = []
    add_scalloped_base(parts, 22.5, 3.2, rim_ck="white", base_ck="base", lobes=14)

    parts.append(("Body", "slate", ellipsoid(0, 0.5, 16.5, 15.0, 14.0, 15.5, seg=80, rings=56)))
    parts.append(("Belly", "white", ellipsoid(0, -6.5, 15.2, 10.8, 8.2, 12.5, seg=56, rings=40)))

    for s in (-1, 1):
        parts.append((f"Foot{'L' if s < 0 else 'R'}", "orange",
                      ellipsoid(s * 7.2, -7.2, 4.6, 5.0, 6.2, 2.4, seg=40, rings=26, rot_z=s * 0.28)))
        parts.append((f"Wing{'L' if s < 0 else 'R'}", "slate",
                      ellipsoid(s * 14.5, -1.0, 16.5, 3.2, 5.5, 8.5, seg=40, rings=26, rot_y=s * 0.35)))

    # Cozy winter scarf
    parts.append(("ScarfRing", "red", torus(0, 0, 26.2, 11.2, 2.3, seg_u=64, seg_v=24)))
    parts.append(("ScarfTail", "red", capsule((-6.5, -10.5, 25.2), (-9.0, -13.0, 17.0), 2.3, 2.6)))
    parts.append(("ScarfStripe", "white", torus(-8.2, -12.2, 19.5, 2.4, 0.7, seg_u=28, seg_v=14, rot_x=0.3)))

    HZ = 37.5
    HRX, HRY, HRZ = 18.2, 16.8, 16.0
    parts.append(("Head", "slate", ellipsoid(0, 0, HZ, HRX, HRY, HRZ, seg=88, rings=60)))
    parts.append(("FaceMask", "white", ellipsoid(0, -6.2, HZ - 1.2, 13.5, 11.2, 12.2, seg=64, rings=44)))
    parts.append(("Beak", "orange",
                  rounded_cone(0, -HRY + 1.0, HZ - 2.5, 3.2, 5.8, r_tip=1.0, rot_x=math.pi / 2)))

    add_chibi_eyes(parts, HRX, HRY, HZ, eye_x=6.8, eye_z_off=1.5, eye_rx=2.5, eye_rz=3.2)
    add_blush(parts, HRX, HRY, HZ, cheek_x=11.0, cheek_z_off=-2.5)

    parts.append(("HatRim", "red", torus(0, 0, HZ + 11.5, 12.0, 2.6, seg_u=64, seg_v=24)))
    parts.append(("HatDome", "red", ellipsoid(0, 0, HZ + 13.5, 12.2, 11.5, 8.5, seg=64, rings=36)))
    parts.append(("PomPom", "white", ellipsoid(0, 0, HZ + 23.0, 4.2, 4.2, 4.2, seg=36, rings=24)))

    write_3mf(OUT_DIR / "chibi_penguin.3mf", "Chibi Baby Penguin", colors, parts)


def build_chibi_astronaut():
    colors = {
        "suit":   ("SpaceWhite",  "#F4F6F9"),
        "visor":  ("VisorNavy",   "#1B263B"),
        "gold":   ("AccentGold",  "#FFB703"),
        "coral":  ("SignalCoral", "#FB5607"),
        "blue":   ("TechBlue",    "#3A86FF"),
        "shine":  ("PureWhite",   "#FFFFFF"),
        "base":   ("MoonGray",    "#B8C0CC"),
    }
    parts = []
    parts.append(("Base", "base", disc_base(22.5, 3.2, 1.0, seg=96)))
    for cx, cy, cr in ((-12.0, -9.0, 3.2), (13.0, 7.0, 3.8), (-10.0, 12.0, 2.6)):
        parts.append((f"Crater_{cx}", "base", torus(cx, cy, 3.3, cr, 0.75, seg_u=36, seg_v=16)))

    for s in (-1, 1):
        parts.append((f"Boot{'L' if s < 0 else 'R'}", "suit",
                      ellipsoid(s * 6.5, -2.0, 6.2, 4.6, 5.8, 3.5, seg=40, rings=26)))
        parts.append((f"BootSole{'L' if s < 0 else 'R'}", "coral",
                      ellipsoid(s * 6.5, -2.0, 3.8, 4.8, 6.0, 1.2, seg=40, rings=20)))
        parts.append((f"Leg{'L' if s < 0 else 'R'}", "suit",
                      capsule((s * 6.5, 0.0, 7.5), (s * 5.8, 0.0, 14.5), 4.2, 4.4)))

    parts.append(("Torso", "suit", ellipsoid(0, 0, 19.0, 12.5, 11.0, 11.0, seg=72, rings=48)))
    parts.append(("Backpack", "suit", ellipsoid(0, 10.5, 20.5, 9.0, 5.5, 9.5, seg=52, rings=36)))
    for s in (-1, 1):
        parts.append((f"Thruster{'L' if s < 0 else 'R'}", "blue",
                      capsule((s * 4.5, 13.0, 14.5), (s * 4.5, 13.0, 23.0), 2.2, 2.2)))

    parts.append(("ChestPack", "suit", ellipsoid(0, -10.2, 19.5, 5.8, 2.5, 4.6, seg=36, rings=24)))
    parts.append(("BtnCoral", "coral", ellipsoid(-2.2, -12.3, 20.2, 1.1, 0.9, 1.1, seg=20, rings=14)))
    parts.append(("BtnBlue", "blue", ellipsoid(2.2, -12.3, 20.2, 1.1, 0.9, 1.1, seg=20, rings=14)))
    parts.append(("Belt", "gold", torus(0, 0, 14.0, 11.0, 1.6, seg_u=64, seg_v=20)))

    parts.append(("ArmL", "suit", capsule((-11.0, 0.0, 22.0), (-16.5, -3.5, 30.0), 3.8, 3.4)))
    parts.append(("GloveL", "coral", ellipsoid(-17.0, -3.8, 31.0, 3.5, 3.5, 3.5, seg=32, rings=20)))
    parts.append(("ArmR", "suit", capsule((11.0, 0.0, 22.0), (14.5, -4.5, 14.5), 3.8, 3.4)))
    parts.append(("GloveR", "coral", ellipsoid(15.0, -5.0, 13.8, 3.5, 3.5, 3.5, seg=32, rings=20)))

    HZ = 39.5
    parts.append(("Helmet", "suit", ellipsoid(0, 0, HZ, 18.8, 18.2, 17.8, seg=88, rings=60)))
    parts.append(("HelmetCollar", "gold", torus(0, 0, 25.5, 11.2, 1.6, seg_u=64, seg_v=20)))
    parts.append(("Visor", "visor", ellipsoid(0, -5.2, HZ - 0.5, 14.6, 14.0, 12.2, seg=72, rings=48)))
    parts.append(("VisorShine", "shine",
                  ellipsoid(-5.2, -16.8, HZ + 2.2, 2.2, 1.0, 3.2, seg=24, rings=16, rot_z=0.3, rot_y=-0.2)))
    parts.append(("AntennaStem", "gold", capsule((0, 0, HZ + 16.5), (0, 0, HZ + 24.5), 1.3, 1.0)))
    add_star(parts, 0, 0, HZ + 26.2, r_outer=3.5, r_inner=1.6, thick=1.2, ck="gold", prefix="AntennaStar")

    write_3mf(OUT_DIR / "chibi_astronaut.3mf", "Chibi Astronaut", colors, parts)


if __name__ == "__main__":
    build_chibi_neko()
    build_chibi_usagi()
    build_chibi_bear()
    build_chibi_penguin()
    build_chibi_astronaut()
