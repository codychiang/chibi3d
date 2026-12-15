"""Batch 5: 5 more detailed cute Q-version chibi figurines in .3mf format."""

import math
from pathlib import Path

from chibi_lib import (
    add_blush,
    add_bow,
    add_chibi_eyes,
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


def build_chibi_owl():
    colors = {
        "plum":   ("OwlPlum",     "#8D6E63"),
        "cream":  ("BellyCream",  "#FFF3E0"),
        "gold":   ("GlassGold",   "#FFB703"),
        "navy":   ("CapNavy",     "#2B2D42"),
        "orange": ("BeakOrange",  "#FF9F1C"),
        "pink":   ("CheekPink",   "#FF9AA2"),
        "eye":    ("InkBlack",    "#1D1D1F"),
        "shine":  ("PureWhite",   "#FFFFFF"),
        "base":   ("WoodBase",    "#EDE0D4"),
    }
    parts = []
    add_scalloped_base(parts, 22.5, 3.2, rim_ck="gold", base_ck="base", lobes=14)

    parts.append(("Body", "plum", ellipsoid(0, 0.5, 16.0, 14.5, 13.5, 14.8, seg=80, rings=56)))
    parts.append(("Belly", "cream", ellipsoid(0, -6.5, 15.2, 10.2, 8.0, 11.8, seg=52, rings=36)))

    for s in (-1, 1):
        parts.append((f"Foot{'L' if s < 0 else 'R'}", "orange",
                      ellipsoid(s * 6.5, -7.2, 4.6, 4.2, 5.2, 2.2, seg=36, rings=22, rot_z=s * 0.25)))
        parts.append((f"Wing{'L' if s < 0 else 'R'}", "plum",
                      ellipsoid(s * 14.2, -0.5, 16.5, 3.2, 5.8, 8.8, seg=40, rings=26, rot_y=s * 0.3)))

    HZ = 37.5
    HRX, HRY, HRZ = 18.5, 16.8, 15.8
    parts.append(("Head", "plum", ellipsoid(0, 0, HZ, HRX, HRY, HRZ, seg=88, rings=60)))
    # Owl facial discs
    for s in (-1, 1):
        parts.append((f"Disc{'L' if s < 0 else 'R'}", "cream",
                      ellipsoid(s * 6.5, -11.2, HZ + 0.5, 6.2, 3.8, 6.2, seg=40, rings=28)))
        parts.append((f"EarTuft{'L' if s < 0 else 'R'}", "plum",
                      rounded_cone(s * 12.0, 0.0, HZ + 11.5, 4.2, 7.5, r_tip=1.2, rot_y=s * 0.45)))
        # Golden glasses frames
        parts.append((f"GlassRim{'L' if s < 0 else 'R'}", "gold",
                      torus(s * 6.6, -16.8, HZ + 0.8, 4.2, 0.65, seg_u=44, seg_v=14, rot_x=math.pi / 2)))
    parts.append(("GlassBridge", "gold", capsule((-2.4, -17.2, HZ + 0.8), (2.4, -17.2, HZ + 0.8), 0.6, 0.6)))

    parts.append(("Beak", "orange", rounded_cone(0, -HRY + 0.5, HZ - 2.0, 2.5, 4.8, r_tip=0.8, rot_x=math.pi / 2)))
    add_chibi_eyes(parts, HRX, HRY, HZ, eye_x=6.6, eye_z_off=0.8, eye_rx=2.4, eye_rz=3.0)
    add_blush(parts, HRX, HRY, HZ, cheek_x=11.5, cheek_z_off=-3.2)

    # Graduation cap + golden tassel
    parts.append(("CapBase", "navy", ellipsoid(0, 0, HZ + 13.8, 10.0, 9.5, 4.0, seg=48, rings=24)))
    parts.append(("CapBoard", "navy", ellipsoid(0, 0, HZ + 16.5, 13.5, 13.5, 1.2, seg=4, rings=6, rot_z=math.pi / 4)))
    parts.append(("Tassel", "gold", capsule((0, 0, HZ + 17.5), (10.5, -3.5, HZ + 13.5), 0.8, 0.6)))
    parts.append(("TasselTip", "gold", ellipsoid(10.8, -3.6, HZ + 12.0, 1.4, 1.4, 2.0, seg=20, rings=14)))

    write_3mf(OUT_DIR / "chibi_owl.3mf", "Chibi Scholar Owl", colors, parts)


def build_chibi_mermaid():
    colors = {
        "skin":   ("PeachSkin",   "#FFE5D4"),
        "hair":   ("CoralHair",   "#FF758F"),
        "tail":   ("AquaTail",    "#48CAE4"),
        "shell":  ("Lavender",    "#C77DFF"),
        "gold":   ("StarGold",    "#FFD166"),
        "pink":   ("BlushPink",   "#FF9AA2"),
        "eye":    ("InkBlack",    "#1D1D1F"),
        "shine":  ("PureWhite",   "#FFFFFF"),
        "base":   ("OceanBase",   "#CAF0F8"),
    }
    parts = []
    add_scalloped_base(parts, 22.5, 3.2, rim_ck="tail", base_ck="base", lobes=14)

    # Curled mermaid tail sitting on base
    tail_pts = [(0, -1.0, 17.0), (0, 1.5, 10.0), (7.5, 4.5, 6.2), (13.5, -1.5, 6.5)]
    parts.append(("TailBody", "tail", tube_curve(tail_pts, [8.2, 6.8, 4.5, 2.6], seg=36)))
    for s in (-1, 1):
        parts.append((f"Fin{'L' if s < 0 else 'R'}", "tail",
                      ellipsoid(15.0 + s * 2.5, -3.5, 7.2, 4.5, 2.0, 3.5, seg=28, rings=18, rot_z=s * 0.4)))

    # Torso + shell top
    parts.append(("Torso", "skin", ellipsoid(0, -1.0, 20.5, 8.8, 7.5, 7.5, seg=56, rings=36)))
    for s in (-1, 1):
        parts.append((f"Shell{'L' if s < 0 else 'R'}", "shell",
                      ellipsoid(s * 3.8, -7.8, 21.5, 3.4, 2.2, 3.2, seg=28, rings=18)))
        parts.append((f"Arm{'L' if s < 0 else 'R'}", "skin",
                      capsule((s * 8.2, -1.5, 23.0), (s * 11.5, -5.5, 16.5), 2.8, 2.4)))

    HZ = 37.5
    HRX, HRY, HRZ = 17.8, 16.5, 15.8
    parts.append(("Head", "skin", ellipsoid(0, 0, HZ, HRX, HRY, HRZ, seg=88, rings=60)))
    parts.append(("HairBack", "hair", ellipsoid(0, 3.0, HZ + 0.5, 19.2, 16.5, 17.5, seg=64, rings=44)))
    for s in (-1, 1):
        parts.append((f"SideHair{'L' if s < 0 else 'R'}", "hair",
                      capsule((s * 15.5, -3.0, HZ + 5.0), (s * 15.0, -4.5, HZ - 12.0), 4.6, 3.2)))
        parts.append((f"Bangs{'L' if s < 0 else 'R'}", "hair",
                      ellipsoid(s * 6.2, -13.5, HZ + 9.2, 7.0, 4.2, 4.6, seg=32, rings=22, rot_z=s * -0.25)))

    add_star(parts, -10.5, -7.5, HZ + 11.5, r_outer=3.5, r_inner=1.5, thick=1.1, ck="gold", prefix="HairStar")
    add_chibi_eyes(parts, HRX, HRY, HZ, eye_x=6.4, eye_z_off=0.5, eye_rx=2.7, eye_rz=3.6, iris_ck="tail", lash_ck="eye")
    add_blush(parts, HRX, HRY, HZ, cheek_x=10.8, cheek_z_off=-3.6)

    write_3mf(OUT_DIR / "chibi_mermaid.3mf", "Chibi Little Mermaid", colors, parts)


def build_chibi_corgi():
    colors = {
        "tan":    ("CorgiTan",    "#F4A261"),
        "white":  ("CorgiWhite",  "#FFFDF9"),
        "red":    ("CollarRed",   "#E63946"),
        "pink":   ("TonguePink",  "#FF8FAB"),
        "eye":    ("InkBlack",    "#1D1D1F"),
        "shine":  ("PureWhite",   "#FFFFFF"),
        "base":   ("GrassBase",   "#CFE8D5"),
    }
    parts = []
    add_scalloped_base(parts, 22.5, 3.2, rim_ck="tan", base_ck="base", lobes=14)

    parts.append(("Body", "tan", ellipsoid(0, 1.0, 14.5, 13.5, 12.5, 13.2, seg=80, rings=56)))
    parts.append(("ChestWhite", "white", ellipsoid(0, -7.8, 15.2, 8.8, 5.8, 9.2, seg=48, rings=32)))
    parts.append(("TailNub", "white", ellipsoid(0, 14.2, 10.5, 4.2, 4.2, 4.2, seg=28, rings=20)))

    for s in (-1, 1):
        parts.append((f"Foot{'L' if s < 0 else 'R'}", "white",
                      ellipsoid(s * 7.2, -7.2, 5.6, 4.6, 5.8, 3.4, seg=40, rings=26, rot_z=s * 0.2)))
        parts.append((f"Arm{'L' if s < 0 else 'R'}", "tan",
                      capsule((s * 11.8, -1.8, 18.0), (s * 10.5, -8.5, 11.5), 3.6, 3.2)))

    parts.append(("Collar", "red", torus(0, 0, 24.8, 10.5, 1.9, seg_u=64, seg_v=20)))

    HZ = 38.5
    HRX, HRY, HRZ = 19.2, 17.5, 16.2
    parts.append(("Head", "tan", ellipsoid(0, 0, HZ, HRX, HRY, HRZ, seg=88, rings=60)))
    parts.append(("Blaze", "white", ellipsoid(0, -15.5, HZ + 3.0, 3.2, 3.0, 8.5, seg=32, rings=22)))
    parts.append(("Muzzle", "white", ellipsoid(0, -HRY + 0.5, HZ - 3.0, 7.2, 4.8, 4.5, seg=40, rings=28)))
    parts.append(("Nose", "eye", ellipsoid(0, -HRY - 3.6, HZ - 1.8, 2.2, 1.5, 1.5, seg=28, rings=18)))
    parts.append(("Tongue", "pink", ellipsoid(0, -HRY - 2.8, HZ - 5.2, 2.2, 1.2, 2.8, seg=24, rings=16, rot_x=0.3)))

    for s in (-1, 1):
        parts.append((f"Ear{'L' if s < 0 else 'R'}", "tan",
                      rounded_cone(s * 12.2, 0.5, HZ + 11.2, 6.2, 12.5, r_tip=1.6, rot_y=s * 0.35)))
        parts.append((f"InnerEar{'L' if s < 0 else 'R'}", "pink",
                      rounded_cone(s * 12.2, -2.5, HZ + 11.0, 3.8, 8.5, r_tip=1.0, rot_y=s * 0.35)))

    add_chibi_eyes(parts, HRX, HRY, HZ, eye_x=6.8, eye_z_off=1.2, eye_rx=2.6, eye_rz=3.3)
    add_blush(parts, HRX, HRY, HZ, cheek_x=11.5, cheek_z_off=-3.2, ck="pink")

    write_3mf(OUT_DIR / "chibi_corgi.3mf", "Chibi Happy Corgi", colors, parts)


def build_chibi_redpanda():
    colors = {
        "rust":   ("RustRed",     "#D96B27"),
        "dark":   ("Espresso",    "#2B1E1A"),
        "cream":  ("FaceCream",   "#FFF5E4"),
        "apple":  ("AppleRed",    "#E63946"),
        "leaf":   ("LeafGreen",   "#52B788"),
        "pink":   ("CheekPink",   "#FF9AA2"),
        "shine":  ("PureWhite",   "#FFFFFF"),
        "base":   ("AutumnBase",  "#FFE1C6"),
    }
    parts = []
    add_scalloped_base(parts, 22.5, 3.2, rim_ck="rust", base_ck="base", lobes=14)

    parts.append(("Body", "rust", ellipsoid(0, 1.0, 14.5, 13.5, 12.5, 13.2, seg=80, rings=56)))
    parts.append(("Belly", "dark", ellipsoid(0, -7.2, 13.8, 8.2, 5.2, 8.6, seg=48, rings=32)))

    # Striped fluffy tail
    tail_pts = [(0, 11.5, 8.5), (8.5, 16.5, 10.5), (14.5, 13.5, 15.5)]
    parts.append(("Tail", "rust", tube_curve(tail_pts, [4.5, 4.8, 4.0], seg=30)))
    parts.append(("TailRing", "dark", torus(8.5, 16.5, 10.5, 4.6, 1.1, seg_u=32, seg_v=14, rot_y=0.6)))

    for s in (-1, 1):
        parts.append((f"Foot{'L' if s < 0 else 'R'}", "dark",
                      ellipsoid(s * 7.2, -7.2, 5.6, 4.6, 5.8, 3.4, seg=40, rings=26, rot_z=s * 0.22)))
        parts.append((f"Arm{'L' if s < 0 else 'R'}", "dark",
                      capsule((s * 11.8, -1.8, 18.0), (s * 5.8, -11.5, 14.8), 3.6, 3.2)))

    # Cute red apple held in front
    parts.append(("Apple", "apple", ellipsoid(0, -13.2, 15.2, 4.2, 4.2, 3.8, seg=36, rings=24)))
    parts.append(("AppleLeaf", "leaf", ellipsoid(1.5, -13.2, 19.2, 2.2, 1.0, 1.2, seg=20, rings=14, rot_y=-0.3)))

    HZ = 38.5
    HRX, HRY, HRZ = 19.0, 17.2, 16.0
    parts.append(("Head", "rust", ellipsoid(0, 0, HZ, HRX, HRY, HRZ, seg=88, rings=60)))
    parts.append(("Muzzle", "cream", ellipsoid(0, -HRY + 0.5, HZ - 2.8, 6.2, 4.2, 4.0, seg=40, rings=28)))
    parts.append(("Nose", "dark", ellipsoid(0, -HRY - 3.0, HZ - 1.8, 2.0, 1.4, 1.4, seg=24, rings=16)))

    for s in (-1, 1):
        parts.append((f"Ear{'L' if s < 0 else 'R'}", "cream",
                      rounded_cone(s * 12.5, 0.5, HZ + 11.0, 5.6, 9.2, r_tip=1.5, rot_y=s * 0.42)))
        parts.append((f"Brow{'L' if s < 0 else 'R'}", "cream",
                      ellipsoid(s * 5.5, -15.0, HZ + 6.5, 2.2, 1.3, 1.4, seg=24, rings=16)))
        parts.append((f"CheekWhite{'L' if s < 0 else 'R'}", "cream",
                      ellipsoid(s * 10.5, -12.5, HZ - 3.5, 4.5, 2.5, 3.2, seg=28, rings=20)))

    add_chibi_eyes(parts, HRX, HRY, HZ, eye_x=6.8, eye_z_off=1.2, eye_rx=2.6, eye_rz=3.3, eye_ck="dark")
    add_blush(parts, HRX, HRY, HZ, cheek_x=11.5, cheek_z_off=-3.2, ck="pink")

    write_3mf(OUT_DIR / "chibi_redpanda.3mf", "Chibi Red Panda", colors, parts)


def build_chibi_duck():
    colors = {
        "yellow": ("DuckyYellow", "#FFE066"),
        "orange": ("BillOrange",  "#FF922B"),
        "pink":   ("FloatPink",   "#FF8FAB"),
        "white":  ("FloatWhite",  "#FFFFFF"),
        "eye":    ("InkBlack",    "#1D1D1F"),
        "shine":  ("PureWhite",   "#FFFFFF"),
        "base":   ("PoolBlue",    "#A2D2FF"),
    }
    parts = []
    add_scalloped_base(parts, 22.5, 3.2, rim_ck="white", base_ck="base", lobes=14)

    parts.append(("Body", "yellow", ellipsoid(0, 1.0, 14.5, 13.2, 12.5, 13.0, seg=80, rings=56)))
    # Cute pink swim ring around waist
    parts.append(("SwimRing", "pink", torus(0, 0.5, 13.5, 13.2, 4.2, seg_u=64, seg_v=28)))
    for i in range(4):
        th = math.pi * i / 2.0 + math.pi / 4.0
        parts.append((f"RingStripe{i}", "white",
                      torus(13.2 * math.cos(th), 0.5 + 13.2 * math.sin(th), 13.5, 4.2, 0.65,
                            seg_u=28, seg_v=12, rot_z=th)))

    for s in (-1, 1):
        parts.append((f"Foot{'L' if s < 0 else 'R'}", "orange",
                      ellipsoid(s * 6.8, -7.5, 4.8, 4.8, 5.8, 2.2, seg=36, rings=22, rot_z=s * 0.25)))
        parts.append((f"Wing{'L' if s < 0 else 'R'}", "yellow",
                      ellipsoid(s * 13.8, -0.5, 18.5, 3.0, 4.8, 6.2, seg=36, rings=24, rot_y=s * 0.4)))

    HZ = 36.8
    HRX, HRY, HRZ = 18.2, 16.8, 15.8
    parts.append(("Head", "yellow", ellipsoid(0, 0, HZ, HRX, HRY, HRZ, seg=88, rings=60)))
    # Cute little head feather tuft
    parts.append(("Tuft1", "yellow", capsule((0, 0, HZ + 14.5), (-2.0, -1.0, HZ + 21.0), 2.2, 1.2)))
    parts.append(("Tuft2", "yellow", capsule((0, 0, HZ + 14.5), (2.2, 0.5, HZ + 19.5), 1.8, 1.0)))

    # Duck bill
    parts.append(("Bill", "orange", ellipsoid(0, -HRY - 1.5, HZ - 2.5, 5.2, 4.2, 2.4, seg=36, rings=24)))

    add_chibi_eyes(parts, HRX, HRY, HZ, eye_x=6.6, eye_z_off=1.2, eye_rx=2.5, eye_rz=3.2, lash_ck="eye")
    add_blush(parts, HRX, HRY, HZ, cheek_x=11.0, cheek_z_off=-2.5, ck="pink")

    write_3mf(OUT_DIR / "chibi_duck.3mf", "Chibi Pool Float Duck", colors, parts)


if __name__ == "__main__":
    build_chibi_owl()
    build_chibi_mermaid()
    build_chibi_corgi()
    build_chibi_redpanda()
    build_chibi_duck()
