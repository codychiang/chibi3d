"""Batch 4: 5 more detailed cute Q-version chibi figurines in .3mf format."""

import math
from pathlib import Path

from chibi_lib import (
    add_blush,
    add_bow,
    add_chibi_eyes,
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


def build_chibi_alpaca():
    colors = {
        "wool":   ("CreamWool",   "#FFF8EC"),
        "face":   ("PeachFace",   "#FFE8D6"),
        "pink":   ("RibbonPink",  "#FF8FAB"),
        "gold":   ("BellGold",    "#FFD166"),
        "eye":    ("InkBlack",    "#1D1D1F"),
        "shine":  ("PureWhite",   "#FFFFFF"),
        "base":   ("MeadowBase",  "#D8F3DC"),
    }
    parts = []
    add_scalloped_base(parts, 22.5, 3.2, rim_ck="pink", base_ck="base", lobes=14)

    # Fluffy wool body puffs
    parts.append(("BodyCore", "wool", ellipsoid(0, 1.0, 14.5, 13.5, 13.0, 12.5, seg=80, rings=56)))
    for i in range(8):
        th = 2.0 * math.pi * i / 8.0
        parts.append((f"WoolPuff{i}", "wool",
                      ellipsoid(10.5 * math.cos(th), 1.0 + 10.0 * math.sin(th), 14.5, 5.2, 5.2, 5.5, seg=32, rings=22)))

    for s in (-1, 1):
        parts.append((f"Leg{'L' if s < 0 else 'R'}", "face",
                      capsule((s * 6.5, -5.0, 4.5), (s * 6.5, -5.0, 10.5), 3.0, 3.2)))
    parts.append(("Tail", "wool", ellipsoid(0, 14.5, 14.5, 4.2, 4.2, 4.2, seg=28, rings=20)))

    # Neck + pink ribbon bow
    parts.append(("Neck", "wool", capsule((0, -2.5, 22.0), (0, -3.0, 32.0), 6.5, 6.0)))
    parts.append(("Collar", "pink", torus(0, -2.8, 25.5, 6.8, 1.5, seg_u=48, seg_v=18)))
    add_bow(parts, 0, -10.0, 25.0, scale=0.95, ck="pink", prefix="NeckBow")

    HZ = 40.5
    HRX, HRY, HRZ = 16.5, 15.5, 14.8
    parts.append(("HeadWool", "wool", ellipsoid(0, 0, HZ, HRX, HRY, HRZ, seg=84, rings=56)))
    parts.append(("FaceMask", "face", ellipsoid(0, -6.2, HZ - 1.2, 12.0, 10.5, 11.0, seg=60, rings=40)))
    # Fluffy top tuft
    for kx, ky, kz in ((0, -2, HZ + 14.2), (-4.5, -1, HZ + 13.2), (4.5, -1, HZ + 13.2)):
        parts.append((f"Tuft_{kx}", "wool", ellipsoid(kx, ky, kz, 4.8, 4.5, 4.2, seg=32, rings=22)))

    for s in (-1, 1):
        parts.append((f"Ear{'L' if s < 0 else 'R'}", "wool",
                      ellipsoid(s * 11.5, 0.5, HZ + 11.5, 3.2, 2.5, 7.2, seg=32, rings=22, rot_y=s * 0.35)))
        parts.append((f"InnerEar{'L' if s < 0 else 'R'}", "pink",
                      ellipsoid(s * 11.5, -1.2, HZ + 11.5, 1.8, 1.4, 4.8, seg=24, rings=16, rot_y=s * 0.35)))

    add_chibi_eyes(parts, HRX, HRY, HZ, eye_x=5.6, eye_z_off=0.5, eye_rx=2.4, eye_rz=3.1, lash_ck="eye")
    add_blush(parts, HRX, HRY, HZ, cheek_x=9.6, cheek_z_off=-3.2)
    parts.append(("Nose", "pink", ellipsoid(0, -HRY + 0.1, HZ - 2.5, 1.6, 1.2, 1.2, seg=24, rings=16)))

    write_3mf(OUT_DIR / "chibi_alpaca.3mf", "Chibi Fluffy Alpaca", colors, parts)


def build_chibi_bee():
    colors = {
        "yellow": ("HoneyYellow", "#FFD166"),
        "brown":  ("ChocoBrown",  "#3D2B1F"),
        "wing":   ("WingBlue",    "#CAF0F8"),
        "pink":   ("CheekPink",   "#FF9AA2"),
        "amber":  ("HoneyAmber",  "#F77F00"),
        "eye":    ("InkBlack",    "#1D1D1F"),
        "shine":  ("PureWhite",   "#FFFFFF"),
        "base":   ("FlowerBase",  "#FFE5EC"),
    }
    parts = []
    add_scalloped_base(parts, 22.5, 3.2, rim_ck="yellow", base_ck="base", lobes=14)

    parts.append(("Body", "yellow", ellipsoid(0, 1.0, 14.5, 13.5, 12.8, 13.2, seg=80, rings=56)))
    # Brown bee stripes
    for sz, sr in ((18.5, 12.2), (12.5, 13.0), (7.5, 11.2)):
        parts.append((f"Stripe_{sz}", "brown", torus(0, 1.0, sz, sr, 1.7, seg_u=64, seg_v=20)))

    for s in (-1, 1):
        parts.append((f"Foot{'L' if s < 0 else 'R'}", "brown",
                      ellipsoid(s * 6.8, -7.0, 5.4, 4.2, 5.2, 3.0, seg=36, rings=24, rot_z=s * 0.2)))
        parts.append((f"Arm{'L' if s < 0 else 'R'}", "yellow",
                      capsule((s * 11.5, -1.8, 18.0), (s * 12.0, -7.5, 12.5), 3.4, 3.0)))
        # Cute translucent-style bee wings on back
        parts.append((f"Wing{'L' if s < 0 else 'R'}", "wing",
                      ellipsoid(s * 10.5, 11.5, 22.0, 7.8, 2.2, 4.8, seg=36, rings=24, rot_y=s * -0.45, rot_z=s * 0.25)))

    # Honey dipper held in right hand
    parts.append(("DipperStick", "brown", capsule((12.0, -7.5, 12.5), (14.5, -11.5, 24.0), 0.9, 0.9)))
    parts.append(("DipperHead", "amber", ellipsoid(14.8, -12.0, 25.2, 2.8, 2.8, 3.2, seg=28, rings=20)))

    HZ = 37.8
    HRX, HRY, HRZ = 18.5, 17.0, 16.0
    parts.append(("Head", "yellow", ellipsoid(0, 0, HZ, HRX, HRY, HRZ, seg=88, rings=60)))
    for s in (-1, 1):
        parts.append((f"AntStem{'L' if s < 0 else 'R'}", "brown",
                      capsule((s * 5.5, -1.5, HZ + 14.5), (s * 8.5, -3.5, HZ + 22.0), 1.0, 0.9)))
        parts.append((f"AntTip{'L' if s < 0 else 'R'}", "brown",
                      ellipsoid(s * 8.8, -3.8, HZ + 22.8, 2.4, 2.4, 2.4, seg=24, rings=16)))

    add_chibi_eyes(parts, HRX, HRY, HZ, eye_x=6.6, eye_z_off=0.8, eye_rx=2.6, eye_rz=3.4, lash_ck="eye")
    add_blush(parts, HRX, HRY, HZ, cheek_x=11.0, cheek_z_off=-3.2)

    write_3mf(OUT_DIR / "chibi_bee.3mf", "Chibi Honey Bee", colors, parts)


def build_chibi_axolotl():
    colors = {
        "pink":   ("SakuraBody",  "#FFB3C6"),
        "gill":   ("CoralGill",   "#FB6F92"),
        "belly":  ("CreamBelly",  "#FFE5EC"),
        "eye":    ("InkBlack",    "#1D1D1F"),
        "shine":  ("PureWhite",   "#FFFFFF"),
        "base":   ("AquaBase",    "#CAF0F8"),
    }
    parts = []
    add_scalloped_base(parts, 22.5, 3.2, rim_ck="gill", base_ck="base", lobes=14)

    parts.append(("Body", "pink", ellipsoid(0, 1.0, 14.5, 13.5, 12.5, 13.0, seg=80, rings=56)))
    parts.append(("Belly", "belly", ellipsoid(0, -7.5, 13.8, 8.2, 5.2, 8.5, seg=48, rings=32)))

    # Finned axolotl tail
    tail_pts = [(0, 11.0, 8.5), (5.5, 16.5, 9.5), (10.5, 18.0, 12.0)]
    parts.append(("Tail", "pink", tube_curve(tail_pts, [5.5, 4.0, 2.0], seg=30)))
    parts.append(("TailFin", "gill", ellipsoid(8.5, 17.5, 13.5, 1.5, 5.5, 4.2, seg=28, rings=18, rot_z=-0.5)))

    for s in (-1, 1):
        parts.append((f"Foot{'L' if s < 0 else 'R'}", "pink",
                      ellipsoid(s * 7.2, -7.2, 5.6, 4.6, 5.8, 3.4, seg=40, rings=26, rot_z=s * 0.25)))
        parts.append((f"Arm{'L' if s < 0 else 'R'}", "pink",
                      capsule((s * 11.8, -1.8, 18.0), (s * 11.5, -8.0, 12.5), 3.6, 3.0)))

    HZ = 37.5
    HRX, HRY, HRZ = 19.5, 17.0, 15.2
    parts.append(("Head", "pink", ellipsoid(0, 0, HZ, HRX, HRY, HRZ, seg=88, rings=60)))

    # 3 feathery gill fronds on each side
    for s in (-1, 1):
        for k, (dz, ang_y) in enumerate([(4.5, 0.35), (0.0, 0.15), (-4.5, -0.05)]):
            parts.append((f"Gill{'L' if s < 0 else 'R'}{k}", "gill",
                          capsule((s * 17.5, 0.0, HZ + dz), (s * 25.5, 1.5, HZ + dz + 2.5), 2.1, 1.5)))

    add_chibi_eyes(parts, HRX, HRY, HZ, eye_x=6.8, eye_z_off=0.8, eye_rx=2.5, eye_rz=3.2)
    add_blush(parts, HRX, HRY, HZ, cheek_x=11.5, cheek_z_off=-3.2, ck="gill")

    write_3mf(OUT_DIR / "chibi_axolotl.3mf", "Chibi Pink Axolotl", colors, parts)


def build_chibi_octopus():
    colors = {
        "coral":  ("TakoCoral",   "#FF6B6B"),
        "cream":  ("BellyCream",  "#FFF3E2"),
        "white":  ("BandWhite",   "#FFFFFF"),
        "blue":   ("OceanBlue",   "#4EA8DE"),
        "pink":   ("CheekPink",   "#FF9AA2"),
        "eye":    ("InkBlack",    "#1D1D1F"),
        "shine":  ("PureWhite",   "#FFFFFF"),
        "base":   ("WaveBase",    "#ADE8F4"),
    }
    parts = []
    add_scalloped_base(parts, 22.5, 3.2, rim_ck="blue", base_ck="base", lobes=14)

    # 6 cute curled tentacles around base
    for i in range(6):
        th = 2.0 * math.pi * i / 6.0 + math.pi / 6.0
        tx = 12.5 * math.cos(th)
        ty = 12.5 * math.sin(th)
        parts.append((f"Tentacle{i}", "coral",
                      capsule((6.5 * math.cos(th), 6.5 * math.sin(th), 8.5), (tx, ty, 6.2), 4.2, 3.0)))
        parts.append((f"TentacleTip{i}", "cream",
                      ellipsoid(tx, ty, 5.2, 2.4, 2.4, 1.8, seg=24, rings=16)))

    # Big round chibi octopus head/body
    HZ = 25.5
    HRX, HRY, HRZ = 19.5, 18.5, 17.5
    parts.append(("Head", "coral", ellipsoid(0, 0, HZ, HRX, HRY, HRZ, seg=88, rings=60)))

    # Cute hachimaki headband + knot
    parts.append(("Headband", "white", torus(0, 0, HZ + 7.5, 17.5, 1.8, seg_u=64, seg_v=20)))
    add_bow(parts, 17.5, 2.0, HZ + 7.5, scale=0.9, ck="white", prefix="BandKnot", rot_z=math.pi / 2)

    add_chibi_eyes(parts, HRX, HRY, HZ, eye_x=6.8, eye_z_off=-1.0, eye_rx=2.7, eye_rz=3.4)
    add_blush(parts, HRX, HRY, HZ, cheek_x=11.5, cheek_z_off=-5.0)
    # Cute "o" takoyaki mouth
    parts.append(("Mouth", "cream", ellipsoid(0, -HRY - 0.2, HZ - 4.5, 2.4, 1.5, 2.2, seg=24, rings=16)))

    write_3mf(OUT_DIR / "chibi_octopus.3mf", "Chibi Takoyaki Octopus", colors, parts)


def build_chibi_dragon():
    colors = {
        "jade":   ("JadeGreen",   "#52B788"),
        "cream":  ("BellyCream",  "#FFF3B0"),
        "gold":   ("DragonGold",  "#FFB703"),
        "coral":  ("ManeCoral",   "#FF758F"),
        "eye":    ("InkBlack",    "#1D1D1F"),
        "shine":  ("PureWhite",   "#FFFFFF"),
        "base":   ("CloudBase",   "#D8F3DC"),
    }
    parts = []
    add_scalloped_base(parts, 22.5, 3.2, rim_ck="gold", base_ck="base", lobes=14)

    parts.append(("Body", "jade", ellipsoid(0, 1.0, 14.5, 13.5, 12.5, 13.2, seg=80, rings=56)))
    parts.append(("Belly", "cream", ellipsoid(0, -7.8, 13.8, 8.2, 5.4, 8.8, seg=48, rings=32)))

    # Dragon tail with golden tuft
    tail_pts = [(0, 11.0, 8.5), (7.5, 16.5, 10.5), (12.5, 14.0, 16.0)]
    parts.append(("Tail", "jade", tube_curve(tail_pts, [4.8, 3.6, 2.4], seg=30)))
    parts.append(("TailTuft", "gold", ellipsoid(12.8, 13.8, 17.5, 3.2, 3.2, 3.5, seg=28, rings=20)))

    for s in (-1, 1):
        parts.append((f"Foot{'L' if s < 0 else 'R'}", "jade",
                      ellipsoid(s * 7.2, -7.2, 5.6, 4.6, 5.8, 3.5, seg=40, rings=26, rot_z=s * 0.22)))
        parts.append((f"Arm{'L' if s < 0 else 'R'}", "jade",
                      capsule((s * 11.8, -1.8, 18.0), (s * 6.5, -11.5, 15.0), 3.6, 3.2)))
        parts.append((f"Wing{'L' if s < 0 else 'R'}", "gold",
                      ellipsoid(s * 11.5, 10.5, 20.5, 7.2, 2.2, 4.2, seg=32, rings=20, rot_y=s * -0.4, rot_z=s * 0.3)))

    # Glowing dragon pearl held in front
    parts.append(("DragonPearl", "gold", ellipsoid(0, -13.5, 15.5, 4.2, 4.2, 4.2, seg=40, rings=28)))

    HZ = 38.2
    HRX, HRY, HRZ = 18.8, 17.2, 16.0
    parts.append(("Head", "jade", ellipsoid(0, 0, HZ, HRX, HRY, HRZ, seg=88, rings=60)))

    for s in (-1, 1):
        # Golden dragon horns
        parts.append((f"Horn{'L' if s < 0 else 'R'}", "gold",
                      rounded_cone(s * 8.5, -1.0, HZ + 13.5, 2.6, 9.5, r_tip=0.9, rot_y=s * 0.3, rot_x=-0.15)))
        # Whiskers
        parts.append((f"Whisker{'L' if s < 0 else 'R'}", "gold",
                      capsule((s * 9.5, -15.5, HZ - 3.0), (s * 16.5, -12.5, HZ - 5.5), 0.9, 0.55)))

    add_chibi_eyes(parts, HRX, HRY, HZ, eye_x=6.6, eye_z_off=1.0, eye_rx=2.6, eye_rz=3.4, lash_ck="eye")
    add_blush(parts, HRX, HRY, HZ, cheek_x=11.2, cheek_z_off=-3.2, ck="coral")

    write_3mf(OUT_DIR / "chibi_dragon.3mf", "Chibi Lucky Dragon", colors, parts)


if __name__ == "__main__":
    build_chibi_alpaca()
    build_chibi_bee()
    build_chibi_axolotl()
    build_chibi_octopus()
    build_chibi_dragon()
