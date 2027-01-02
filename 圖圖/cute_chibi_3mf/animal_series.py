"""30 Distinct Animal Species x 2 Variants = 60 Cute Chibi Animal 3MF Models (animal_001 to animal_060)."""

import math
from pathlib import Path

from chibi_lib import (
    add_blush,
    add_chibi_eyes,
    add_crown,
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


def _std_body(parts, body_ck="main", belly_ck="sub", foot_ck="main", arm_ck="main"):
    parts.append(("Body", body_ck, ellipsoid(0, 1.0, 14.5, 13.5, 12.5, 13.0, seg=72, rings=48)))
    parts.append(("Belly", belly_ck, ellipsoid(0, -7.5, 13.8, 8.2, 5.2, 8.5, seg=44, rings=28)))
    for s in (-1, 1):
        parts.append((f"Foot{'L' if s < 0 else 'R'}", foot_ck,
                      ellipsoid(s * 7.2, -7.2, 5.6, 4.6, 5.8, 3.4, seg=36, rings=22, rot_z=s * 0.2)))
        parts.append((f"Arm{'L' if s < 0 else 'R'}", arm_ck,
                      capsule((s * 11.8, -1.8, 18.0), (s * 10.5, -8.5, 12.0), 3.6, 3.0)))


def _std_head(parts, HZ=38.0, rx=18.5, ry=17.0, rz=15.8, ck="main"):
    parts.append(("Head", ck, ellipsoid(0, 0, HZ, rx, ry, rz, seg=80, rings=52)))
    add_chibi_eyes(parts, rx, ry, HZ, eye_x=6.4, eye_z_off=1.0, eye_rx=2.5, eye_rz=3.2)
    add_blush(parts, rx, ry, HZ, cheek_x=11.0, cheek_z_off=-3.0, ck="pink")


def build_animal(idx, sp, var_name, pal):
    colors = {
        "main":  ("MainCol",   pal[0]),
        "sub":   ("SubCol",    pal[1]),
        "acc":   ("AccentCol", pal[2]),
        "base":  ("BaseCol",   pal[3]),
        "pink":  ("CheekPink", "#FF8FAB"),
        "eye":   ("InkBlack",  "#1D1D1F"),
        "shine": ("PureWhite", "#FFFFFF"),
    }
    parts = []
    add_scalloped_base(parts, 22.5, 3.2, rim_ck="acc", base_ck="base", lobes=14)
    HZ = 38.0

    if sp == "elephant":
        _std_body(parts)
        _std_head(parts, HZ)
        for s in (-1, 1):
            parts.append((f"Ear{'L' if s < 0 else 'R'}", "main",
                          ellipsoid(s * 18.5, 1.5, HZ + 1.0, 6.5, 2.5, 11.5, seg=40, rings=26, rot_z=s * 0.2)))
            parts.append((f"InnerEar{'L' if s < 0 else 'R'}", "pink",
                          ellipsoid(s * 18.2, -0.5, HZ + 1.0, 4.2, 1.5, 8.2, seg=28, rings=18, rot_z=s * 0.2)))
            parts.append((f"Tusk{'L' if s < 0 else 'R'}", "shine",
                          tube_curve([(s * 4.5, -16.5, HZ - 4.0), (s * 6.5, -21.5, HZ - 2.5)], [1.4, 0.5], seg=20)))
        parts.append(("Trunk", "main",
                      tube_curve([(0, -16.0, HZ - 2.0), (0, -23.5, HZ - 6.0), (0, -24.5, HZ - 12.5), (0, -21.5, HZ - 14.5)],
                                 [3.4, 2.8, 2.2, 1.8], seg=28)))

    elif sp == "giraffe":
        parts.append(("Body", "main", ellipsoid(0, 1.0, 14.0, 13.0, 12.5, 12.5, seg=72, rings=48)))
        for s in (-1, 1):
            parts.append((f"Foot{'L' if s < 0 else 'R'}", "acc", ellipsoid(s * 7.0, -7.0, 5.5, 4.4, 5.6, 3.2, seg=32, rings=20)))
            parts.append((f"Arm{'L' if s < 0 else 'R'}", "main", capsule((s * 11.2, -1.8, 17.5), (s * 10.2, -8.5, 11.8), 3.4, 2.8)))
        parts.append(("Neck", "main", capsule((0, 0, 22.0), (0, -1.0, 38.0), 5.8, 5.2)))
        for sx, sy, sz in ((-6.5, -8.5, 15.0), (6.5, -8.0, 16.5), (0, -5.8, 30.0), (-8.5, 6.5, 16.0)):
            parts.append((f"Spot_{sx}_{sz}", "acc", ellipsoid(sx, sy, sz, 2.6, 2.0, 2.6, seg=20, rings=14)))
        HZ = 44.0
        _std_head(parts, HZ, rx=16.5, ry=16.0, rz=14.2)
        parts.append(("Muzzle", "sub", ellipsoid(0, -15.5, HZ - 2.8, 6.2, 4.2, 4.2, seg=32, rings=20)))
        for s in (-1, 1):
            parts.append((f"Ossicone{'L' if s < 0 else 'R'}", "acc", capsule((s * 5.0, 0, HZ + 13.0), (s * 6.5, 0, HZ + 19.5), 1.3, 1.1)))
            parts.append((f"OssiTip{'L' if s < 0 else 'R'}", "acc", ellipsoid(s * 6.6, 0, HZ + 20.0, 2.0, 2.0, 2.0, seg=20, rings=14)))
            parts.append((f"Ear{'L' if s < 0 else 'R'}", "main", ellipsoid(s * 14.5, 0.5, HZ + 6.5, 4.5, 2.2, 2.5, seg=24, rings=16, rot_z=s * 0.3)))

    elif sp == "lion":
        _std_body(parts)
        parts.append(("Tail", "main", tube_curve([(0, 12.0, 8.5), (11.5, 15.0, 10.5), (15.5, 9.5, 14.5)], [2.2, 2.0, 1.8], seg=24)))
        parts.append(("TailTuft", "acc", ellipsoid(15.8, 9.0, 15.5, 3.2, 3.2, 3.2, seg=24, rings=16)))
        _std_head(parts, HZ)
        parts.append(("Muzzle", "sub", ellipsoid(0, -16.5, HZ - 3.0, 6.2, 4.2, 4.2, seg=32, rings=20)))
        parts.append(("Nose", "acc", ellipsoid(0, -19.8, HZ - 1.8, 2.2, 1.5, 1.4, seg=20, rings=14)))
        for i in range(12):
            th = 2.0 * math.pi * i / 12.0
            parts.append((f"Mane{i}", "acc", ellipsoid(18.5 * math.cos(th), 1.0, HZ + 16.5 * math.sin(th), 5.5, 5.2, 5.5, seg=28, rings=18)))
        for s in (-1, 1):
            parts.append((f"Ear{'L' if s < 0 else 'R'}", "main", ellipsoid(s * 13.5, -1.5, HZ + 12.5, 4.2, 2.8, 4.2, seg=28, rings=18)))

    elif sp == "hippo":
        _std_body(parts)
        _std_head(parts, HZ, rx=18.5, ry=17.5, rz=15.0)
        parts.append(("BigSnout", "sub", ellipsoid(0, -16.5, HZ - 3.5, 11.5, 6.8, 6.5, seg=48, rings=30)))
        for s in (-1, 1):
            parts.append((f"Nostril{'L' if s < 0 else 'R'}", "eye", ellipsoid(s * 4.5, -22.5, HZ - 1.5, 1.2, 1.0, 1.4, seg=18, rings=12)))
            parts.append((f"Ear{'L' if s < 0 else 'R'}", "main", ellipsoid(s * 12.5, 1.0, HZ + 13.0, 3.2, 2.4, 3.5, seg=24, rings=16)))

    elif sp == "rhino":
        _std_body(parts, belly_ck="acc")
        _std_head(parts, HZ, rx=18.0, ry=17.5, rz=15.5)
        parts.append(("Snout", "main", ellipsoid(0, -15.5, HZ - 3.0, 8.5, 6.5, 6.0, seg=40, rings=24)))
        parts.append(("BigHorn", "sub", rounded_cone(0, -20.5, HZ + 1.0, 3.2, 10.5, r_tip=0.9, rot_x=0.35)))
        parts.append(("SmallHorn", "sub", rounded_cone(0, -16.5, HZ + 5.5, 2.2, 5.5, r_tip=0.7, rot_x=0.2)))
        for s in (-1, 1):
            parts.append((f"Ear{'L' if s < 0 else 'R'}", "main", rounded_cone(s * 12.0, 1.0, HZ + 11.5, 3.5, 6.5, r_tip=1.0, rot_y=s * 0.35)))

    elif sp == "zebra":
        _std_body(parts, belly_ck="sub")
        for sz in (10.5, 15.0, 19.5):
            parts.append((f"BStr{sz}", "sub", torus(0, 1.0, sz, 12.8, 1.1, seg_u=48, seg_v=14)))
        _std_head(parts, HZ)
        parts.append(("Muzzle", "sub", ellipsoid(0, -16.5, HZ - 3.0, 6.2, 4.2, 4.2, seg=32, rings=20)))
        for k in range(5):
            parts.append((f"ZebraMane{k}", "sub" if k % 2 == 0 else "main",
                          ellipsoid(0, -6.0 + k * 4.5, HZ + 14.5 - k * 0.6, 2.6, 3.0, 3.8, seg=22, rings=14)))
        for s in (-1, 1):
            parts.append((f"Ear{'L' if s < 0 else 'R'}", "main", rounded_cone(s * 10.5, 0.5, HZ + 11.5, 3.8, 8.2, r_tip=1.0, rot_y=s * 0.35)))

    elif sp == "kangaroo":
        _std_body(parts)
        parts.append(("Pouch", "sub", ellipsoid(0, -10.5, 13.0, 7.2, 3.8, 5.2, seg=36, rings=22)))
        # Baby Joey peeking out of pouch!
        parts.append(("JoeyHead", "main", ellipsoid(0, -11.5, 18.5, 4.2, 4.0, 4.0, seg=32, rings=20)))
        for s in (-1, 1):
            parts.append((f"JoeyEar{s}", "main", ellipsoid(s * 2.5, -11.5, 22.8, 1.2, 1.0, 3.0, seg=18, rings=12)))
            parts.append((f"JoeyEye{s}", "eye", ellipsoid(s * 1.6, -15.2, 19.0, 0.7, 0.5, 0.9, seg=14, rings=10)))
        parts.append(("Tail", "main", tube_curve([(0, 12.0, 7.5), (0, 20.5, 9.5), (0, 24.5, 14.0)], [5.2, 3.8, 2.2], seg=28)))
        _std_head(parts, HZ)
        for s in (-1, 1):
            parts.append((f"Ear{'L' if s < 0 else 'R'}", "main", ellipsoid(s * 9.5, 1.0, HZ + 17.5, 4.0, 3.0, 10.5, seg=36, rings=24, rot_y=s * 0.25)))
            parts.append((f"InnerEar{'L' if s < 0 else 'R'}", "pink", ellipsoid(s * 9.5, -1.0, HZ + 17.2, 2.2, 1.6, 7.2, seg=24, rings=16, rot_y=s * 0.25)))

    elif sp == "sloth":
        _std_body(parts)
        _std_head(parts, HZ)
        parts.append(("FaceMask", "sub", ellipsoid(0, -8.5, HZ - 1.0, 14.5, 10.5, 11.5, seg=48, rings=32)))
        for s in (-1, 1):
            parts.append((f"EyeBand{'L' if s < 0 else 'R'}", "acc",
                          ellipsoid(s * 6.8, -15.2, HZ + 0.5, 4.8, 2.2, 3.6, seg=28, rings=18, rot_z=s * -0.35)))
        parts.append(("Nose", "eye", ellipsoid(0, -17.2, HZ - 1.8, 2.2, 1.5, 1.5, seg=20, rings=14)))

    elif sp == "platypus":
        _std_body(parts)
        parts.append(("BeaverTail", "acc", ellipsoid(0, 16.5, 7.5, 6.8, 9.5, 2.2, seg=36, rings=20, rot_x=0.25)))
        _std_head(parts, HZ)
        parts.append(("DuckBill", "acc", ellipsoid(0, -18.5, HZ - 2.5, 7.2, 6.2, 2.6, seg=36, rings=22)))

    elif sp == "flamingo":
        parts.append(("Body", "main", ellipsoid(0, 1.0, 15.0, 12.5, 13.5, 10.5, seg=64, rings=40)))
        for s in (-1, 1):
            parts.append((f"Leg{'L' if s < 0 else 'R'}", "acc", capsule((s * 4.5, 0, 3.2), (s * 4.5, 0, 10.5), 1.2, 1.2)))
            parts.append((f"Wing{'L' if s < 0 else 'R'}", "sub", ellipsoid(s * 12.2, 1.0, 16.0, 2.8, 8.5, 5.5, seg=32, rings=20)))
        parts.append(("Neck", "main", tube_curve([(0, -6.5, 20.0), (0, -8.5, 28.0), (0, -2.5, 34.5)], [3.2, 2.8, 2.6], seg=24)))
        HZ = 40.0
        _std_head(parts, HZ, rx=14.5, ry=14.0, rz=12.8)
        parts.append(("BeakBase", "shine", rounded_cone(0, -14.5, HZ - 2.5, 3.0, 6.5, r_tip=1.4, rot_x=math.pi / 2 + 0.3)))
        parts.append(("BeakTip", "eye", rounded_cone(0, -19.5, HZ - 5.0, 1.8, 4.5, r_tip=0.7, rot_x=math.pi - 0.2)))

    elif sp == "toucan":
        parts.append(("Body", "main", ellipsoid(0, 0.5, 15.5, 13.5, 12.8, 14.0, seg=72, rings=48)))
        parts.append(("Chest", "sub", ellipsoid(0, -7.5, 17.5, 9.5, 6.2, 9.5, seg=44, rings=28)))
        for s in (-1, 1):
            parts.append((f"Foot{'L' if s < 0 else 'R'}", "acc", ellipsoid(s * 6.5, -7.0, 4.8, 4.2, 5.2, 2.2, seg=32, rings=18)))
            parts.append((f"Wing{'L' if s < 0 else 'R'}", "main", ellipsoid(s * 13.5, 0.0, 16.5, 3.0, 5.8, 8.2, seg=32, rings=20)))
        _std_head(parts, HZ, rx=17.5, ry=16.5, rz=15.5)
        parts.append(("BigBeak", "acc", ellipsoid(0, -20.5, HZ - 1.5, 4.5, 9.5, 4.5, seg=40, rings=24)))
        parts.append(("BeakTip", "pink", ellipsoid(0, -28.5, HZ - 2.2, 2.8, 2.5, 3.2, seg=24, rings=16)))

    elif sp == "peacock":
        _std_body(parts, belly_ck="sub")
        # Fanned Peacock Tail with Eye-Spots!
        for i in range(9):
            ang = -1.1 + 2.2 * (i / 8.0)
            tx = 22.0 * math.sin(ang)
            tz = 26.0 + 18.0 * math.cos(ang)
            parts.append((f"Feather{i}", "main", capsule((0, 10.5, 14.5), (tx, 14.5, tz), 2.8, 3.2)))
            parts.append((f"EyeSpot{i}", "acc", ellipsoid(tx, 13.5, tz, 2.6, 1.4, 2.6, seg=20, rings=12)))
        _std_head(parts, HZ)
        for i in (-1, 0, 1):
            parts.append((f"Crest{i}", "acc", capsule((0, 0, HZ + 14.5), (i * 3.5, 0, HZ + 22.5), 0.7, 0.6)))
            parts.append((f"CrestTip{i}", "acc", ellipsoid(i * 3.5, 0, HZ + 23.0, 1.4, 1.4, 1.4, seg=18, rings=12)))

    elif sp == "dolphin":
        parts.append(("Body", "main", ellipsoid(0, 0, 20.5, 14.5, 16.5, 14.5, seg=72, rings=48)))
        parts.append(("Belly", "sub", ellipsoid(0, -6.5, 18.5, 11.2, 11.2, 11.5, seg=48, rings=32)))
        parts.append(("DorsalFin", "main", rounded_cone(0, 6.5, 33.5, 3.5, 9.5, r_tip=0.8, rot_x=0.55)))
        for s in (-1, 1):
            parts.append((f"Flipper{'L' if s < 0 else 'R'}", "main", ellipsoid(s * 14.5, -2.5, 16.5, 5.5, 3.2, 2.0, seg=28, rings=18, rot_z=s * 0.4)))
        parts.append(("Snout", "main", ellipsoid(0, -16.5, 18.5, 4.8, 5.5, 3.2, seg=32, rings=20)))
        add_chibi_eyes(parts, 14.5, 16.5, 22.5, eye_x=6.8, eye_z_off=0.5, eye_rx=2.3, eye_rz=2.8)
        add_blush(parts, 14.5, 16.5, 22.5, cheek_x=10.5, cheek_z_off=-2.5, ck="pink")

    elif sp == "whale":
        parts.append(("Body", "main", ellipsoid(0, 0, 19.5, 17.5, 18.5, 15.5, seg=80, rings=52)))
        parts.append(("Belly", "sub", ellipsoid(0, -2.5, 11.5, 15.5, 16.5, 7.5, seg=56, rings=32)))
        for s in (-1, 1):
            parts.append((f"Flipper{'L' if s < 0 else 'R'}", "main", ellipsoid(s * 16.5, -2.5, 13.5, 5.8, 3.5, 2.0, seg=28, rings=18, rot_z=s * 0.3)))
            parts.append((f"Spout{'L' if s < 0 else 'R'}", "sub",
                          tube_curve([(0, 0, 34.5), (s * 4.5, 0, 42.5), (s * 7.5, 0, 40.5)], [1.4, 1.8, 1.2], seg=20)))
        add_chibi_eyes(parts, 17.5, 18.5, 20.5, eye_x=8.5, eye_z_off=0.5, eye_rx=2.4, eye_rz=3.0)
        add_blush(parts, 17.5, 18.5, 20.5, cheek_x=12.5, cheek_z_off=-3.0, ck="pink")

    elif sp == "narwhal":
        parts.append(("Body", "main", ellipsoid(0, 0, 19.5, 16.5, 17.5, 15.5, seg=80, rings=52)))
        parts.append(("Belly", "sub", ellipsoid(0, -2.5, 11.5, 14.5, 15.5, 7.5, seg=56, rings=32)))
        parts.append(("Horn", "acc", rounded_cone(0, -14.5, 27.5, 2.5, 16.5, r_tip=0.5, rot_x=0.65)))
        for s in (-1, 1):
            parts.append((f"Flipper{'L' if s < 0 else 'R'}", "main", ellipsoid(s * 15.5, -2.5, 13.5, 5.2, 3.2, 2.0, seg=28, rings=18)))
        add_chibi_eyes(parts, 16.5, 17.5, 20.5, eye_x=7.5, eye_z_off=0.5, eye_rx=2.4, eye_rz=3.0)
        add_blush(parts, 16.5, 17.5, 20.5, cheek_x=11.5, cheek_z_off=-3.0, ck="pink")

    elif sp == "seal":
        parts.append(("Body", "main", ellipsoid(0, 1.5, 14.5, 14.0, 15.5, 12.0, seg=72, rings=48)))
        for s in (-1, 1):
            parts.append((f"Flipper{'L' if s < 0 else 'R'}", "main", ellipsoid(s * 13.5, -4.5, 8.5, 5.2, 3.5, 2.0, seg=28, rings=18, rot_z=s * 0.4)))
        _std_head(parts, 34.5, rx=16.5, ry=16.0, rz=14.5)
        parts.append(("Ball", "acc", ellipsoid(0, -12.5, 53.5, 5.5, 5.5, 5.5, seg=36, rings=24)))

    elif sp == "otter":
        _std_body(parts)
        parts.append(("Tail", "main", tube_curve([(0, 12.0, 7.5), (0, 20.5, 9.5)], [5.2, 3.2], seg=24)))
        parts.append(("Shell", "acc", ellipsoid(0, -13.5, 15.0, 4.5, 2.2, 4.2, seg=28, rings=18)))
        _std_head(parts, HZ)
        parts.append(("Muzzle", "sub", ellipsoid(0, -16.5, HZ - 3.0, 6.2, 4.2, 4.0, seg=32, rings=20)))
        for s in (-1, 1):
            parts.append((f"Ear{'L' if s < 0 else 'R'}", "main", ellipsoid(s * 14.5, 0.5, HZ + 10.5, 3.5, 2.5, 3.5, seg=24, rings=16)))

    elif sp == "turtle":
        parts.append(("Shell", "acc", ellipsoid(0, 2.5, 16.5, 15.5, 16.5, 12.5, seg=6, rings=24)))
        parts.append(("Belly", "sub", ellipsoid(0, -2.5, 11.5, 13.5, 14.0, 6.5, seg=48, rings=28)))
        for s in (-1, 1):
            parts.append((f"Flipper{'L' if s < 0 else 'R'}", "main", ellipsoid(s * 14.5, -6.5, 8.5, 5.2, 6.5, 2.2, seg=32, rings=18, rot_z=s * 0.3)))
        _std_head(parts, 34.0, rx=15.5, ry=15.5, rz=14.0)

    elif sp == "crab":
        parts.append(("CrabBody", "main", ellipsoid(0, 0, 14.5, 17.5, 14.5, 10.5, seg=72, rings=44)))
        for s in (-1, 1):
            for k in range(3):
                parts.append((f"Leg{'L' if s < 0 else 'R'}{k}", "main",
                              capsule((s * 15.5, -2.0 + k * 4.5, 12.0), (s * 21.5, -3.0 + k * 5.0, 5.5), 1.8, 1.4)))
            parts.append((f"ClawArm{'L' if s < 0 else 'R'}", "main",
                          capsule((s * 14.5, -6.5, 18.0), (s * 16.5, -13.5, 26.5), 2.4, 2.2)))
            parts.append((f"Claw{'L' if s < 0 else 'R'}", "acc",
                          ellipsoid(s * 16.5, -14.5, 29.5, 4.8, 3.8, 4.8, seg=32, rings=20)))
            parts.append((f"EyeStalk{'L' if s < 0 else 'R'}", "main",
                          capsule((s * 6.5, -8.5, 22.5), (s * 7.5, -9.5, 29.5), 1.5, 1.4)))
            parts.append((f"CrabEye{'L' if s < 0 else 'R'}", "eye", ellipsoid(s * 7.5, -9.5, 30.5, 2.5, 2.5, 2.5, seg=24, rings=16)))
            parts.append((f"CrabShine{'L' if s < 0 else 'R'}", "shine", ellipsoid(s * 7.5 + 0.6, -11.6, 31.2, 0.9, 0.6, 0.9, seg=14, rings=10)))

    elif sp == "lobster":
        parts.append(("Body", "main", ellipsoid(0, 0, 15.5, 13.5, 16.5, 11.5, seg=64, rings=40)))
        for s in (-1, 1):
            parts.append((f"Claw{'L' if s < 0 else 'R'}", "acc", ellipsoid(s * 15.5, -13.5, 24.5, 5.2, 4.2, 5.2, seg=32, rings=20)))
            parts.append((f"Ant{'L' if s < 0 else 'R'}", "acc", capsule((s * 4.5, -12.5, 34.5), (s * 10.5, -20.5, 46.5), 0.9, 0.5)))
        _std_head(parts, 32.5, rx=15.5, ry=15.5, rz=13.5)

    elif sp == "squirrel":
        _std_body(parts)
        parts.append(("BigTail", "main",
                      tube_curve([(0, 12.0, 8.5), (0, 20.5, 18.5), (0, 18.5, 34.5), (0, 12.5, 42.5)], [5.2, 7.5, 8.2, 6.2], seg=32)))
        parts.append(("Acorn", "acc", ellipsoid(0, -13.5, 15.0, 3.8, 3.8, 4.2, seg=28, rings=18)))
        _std_head(parts, HZ)
        for s in (-1, 1):
            parts.append((f"Ear{'L' if s < 0 else 'R'}", "main", rounded_cone(s * 11.5, 0.5, HZ + 11.5, 4.2, 8.5, r_tip=1.2, rot_y=s * 0.3)))

    elif sp == "beaver":
        _std_body(parts)
        parts.append(("FlatTail", "acc", ellipsoid(0, 16.5, 7.5, 6.8, 9.5, 2.2, seg=36, rings=20, rot_x=0.25)))
        _std_head(parts, HZ)
        parts.append(("Muzzle", "sub", ellipsoid(0, -16.5, HZ - 3.0, 6.5, 4.2, 4.0, seg=32, rings=20)))
        for s in (-1, 1):
            parts.append((f"Tooth{'L' if s < 0 else 'R'}", "shine", ellipsoid(s * 1.4, -19.5, HZ - 5.2, 1.1, 0.8, 1.6, seg=16, rings=10)))
            parts.append((f"Ear{'L' if s < 0 else 'R'}", "main", ellipsoid(s * 13.5, 0.5, HZ + 11.5, 3.8, 2.5, 3.8, seg=24, rings=16)))

    elif sp == "raccoon":
        _std_body(parts)
        parts.append(("Tail", "main", tube_curve([(0, 12.0, 8.5), (9.5, 16.5, 12.5), (14.5, 12.5, 19.5)], [4.2, 4.8, 3.8], seg=28)))
        parts.append(("TailRing", "acc", torus(9.5, 16.5, 12.5, 4.6, 1.0, seg_u=28, seg_v=12, rot_y=0.5)))
        _std_head(parts, HZ)
        for s in (-1, 1):
            parts.append((f"Mask{'L' if s < 0 else 'R'}", "acc", ellipsoid(s * 6.8, -15.0, HZ + 0.8, 4.8, 2.4, 4.2, seg=28, rings=18)))
            parts.append((f"Ear{'L' if s < 0 else 'R'}", "main", rounded_cone(s * 12.0, 0.5, HZ + 11.0, 5.0, 8.5, r_tip=1.2, rot_y=s * 0.35)))

    elif sp == "skunk":
        _std_body(parts)
        parts.append(("Tail", "main", tube_curve([(0, 12.0, 8.5), (0, 20.5, 20.5), (0, 14.5, 38.5)], [5.2, 7.2, 6.2], seg=32)))
        parts.append(("TailStripe", "sub", tube_curve([(0, 13.5, 9.5), (0, 21.8, 21.0), (0, 15.8, 38.5)], [2.5, 3.5, 2.8], seg=24)))
        _std_head(parts, HZ)
        parts.append(("HeadStripe", "sub", ellipsoid(0, -12.5, HZ + 10.5, 2.4, 6.5, 5.5, seg=24, rings=16)))
        for s in (-1, 1):
            parts.append((f"Ear{'L' if s < 0 else 'R'}", "main", ellipsoid(s * 13.5, 0.5, HZ + 11.5, 3.8, 2.5, 3.8, seg=24, rings=16)))

    elif sp == "bat":
        _std_body(parts, belly_ck="sub")
        for s in (-1, 1):
            parts.append((f"BatWing{'L' if s < 0 else 'R'}", "acc",
                          ellipsoid(s * 16.5, 6.5, 20.5, 11.5, 1.8, 7.5, seg=32, rings=18, rot_y=s * -0.35, rot_z=s * 0.25)))
        _std_head(parts, HZ)
        for s in (-1, 1):
            parts.append((f"Ear{'L' if s < 0 else 'R'}", "main", rounded_cone(s * 11.5, 0.5, HZ + 11.5, 5.2, 12.5, r_tip=1.0, rot_y=s * 0.35)))
            parts.append((f"Fang{'L' if s < 0 else 'R'}", "shine", rounded_cone(s * 2.5, -16.8, HZ - 3.5, 0.8, 2.2, r_tip=0.2, rot_x=math.pi)))

    elif sp == "chameleon":
        _std_body(parts, belly_ck="sub")
        parts.append(("CurlyTail", "main", torus(0, 15.5, 12.5, 5.5, 2.4, seg_u=44, seg_v=16, rot_y=math.pi / 2)))
        _std_head(parts, HZ)
        parts.append(("Casque", "acc", rounded_cone(0, 3.5, HZ + 12.5, 5.5, 10.5, r_tip=1.5, rot_x=0.55)))
        for s in (-1, 1):
            parts.append((f"Turret{'L' if s < 0 else 'R'}", "acc", ellipsoid(s * 8.5, -14.5, HZ + 1.5, 4.2, 3.8, 4.2, seg=28, rings=18)))

    elif sp == "crocodile":
        _std_body(parts)
        parts.append(("Tail", "main", tube_curve([(0, 12.0, 7.5), (8.5, 18.5, 7.5), (15.5, 17.5, 8.5)], [5.2, 3.8, 2.0], seg=28)))
        _std_head(parts, HZ)
        parts.append(("LongSnout", "main", ellipsoid(0, -18.5, HZ - 3.0, 7.8, 8.5, 4.8, seg=40, rings=24)))
        for s in (-1, 1):
            parts.append((f"Tooth{'L' if s < 0 else 'R'}", "shine", rounded_cone(s * 4.5, -22.5, HZ - 6.5, 0.9, 2.4, r_tip=0.2, rot_x=math.pi)))

    elif sp == "camel":
        parts.append(("Body", "main", ellipsoid(0, 1.0, 14.5, 13.0, 14.5, 11.5, seg=72, rings=48)))
        parts.append(("Hump1", "acc", ellipsoid(0, -1.5, 24.5, 6.5, 5.5, 5.5, seg=32, rings=20)))
        parts.append(("Hump2", "acc", ellipsoid(0, 7.5, 24.0, 6.0, 5.2, 5.2, seg=32, rings=20)))
        for s in (-1, 1):
            parts.append((f"Foot{'L' if s < 0 else 'R'}", "acc", ellipsoid(s * 7.0, -7.0, 5.5, 4.2, 5.5, 3.0, seg=32, rings=20)))
        _std_head(parts, HZ + 2.0, rx=16.5, ry=16.0, rz=14.2)
        parts.append(("Muzzle", "sub", ellipsoid(0, -15.5, HZ - 1.0, 6.2, 4.5, 4.2, seg=32, rings=20)))

    elif sp == "reindeer":
        _std_body(parts)
        _std_head(parts, HZ)
        parts.append(("RedNose", "acc", ellipsoid(0, -17.5, HZ - 1.8, 2.8, 2.4, 2.4, seg=24, rings=16)))
        for s in (-1, 1):
            parts.append((f"Antler{'L' if s < 0 else 'R'}", "sub", capsule((s * 7.5, 0, HZ + 13.5), (s * 14.5, 0, HZ + 25.5), 1.5, 1.1)))
            parts.append((f"Branch{'L' if s < 0 else 'R'}", "sub", capsule((s * 11.0, 0, HZ + 19.5), (s * 8.5, -3.0, HZ + 25.5), 1.1, 0.8)))

    elif sp == "swan":
        parts.append(("Body", "main", ellipsoid(0, 1.0, 14.5, 13.5, 14.5, 10.5, seg=72, rings=48)))
        for s in (-1, 1):
            parts.append((f"Wing{'L' if s < 0 else 'R'}", "main", ellipsoid(s * 12.5, 2.0, 17.5, 3.5, 9.5, 6.5, seg=36, rings=22, rot_y=s * 0.2)))
        parts.append(("Neck", "main", tube_curve([(0, -6.5, 19.0), (0, -8.5, 28.0), (0, -2.5, 35.0)], [3.6, 3.2, 3.0], seg=28)))
        HZ = 40.0
        _std_head(parts, HZ, rx=14.5, ry=14.0, rz=12.8)
        parts.append(("Beak", "acc", rounded_cone(0, -14.5, HZ - 2.0, 2.8, 5.5, r_tip=0.9, rot_x=math.pi / 2)))
        add_crown(parts, 0, 0, HZ + 11.5, r=5.2, h=4.5, ck="acc", gem_ck="pink")

    write_3mf(OUT_DIR / f"animal_{idx:03d}_{sp}_{var_name}.3mf", f"{var_name} {sp}", colors, parts)


ANIMALS = [
    ("elephant",  "savanna",  ("#A8B5C2", "#E2ECE9", "#5C677D", "#D8F3DC"), "pastel",   ("#FFAFCC", "#FFE5EC", "#FF758F", "#FFD6E0")),
    ("giraffe",   "gold",     ("#F9C74F", "#FFF3B0", "#8D5524", "#E9EDC9"), "sunset",   ("#FF9F1C", "#FFE5A3", "#9E2A2B", "#FFE1C6")),
    ("lion",      "royal",    ("#F4A261", "#FFF3B0", "#B5651D", "#FFE5A3"), "flame",    ("#FFB703", "#FFF8EE", "#D62828", "#FFD6E0")),
    ("hippo",     "river",    ("#9D8DF1", "#D8CCFF", "#5E60CE", "#CAF0F8"), "berry",    ("#B5838D", "#FFD6E0", "#6D6875", "#FFE5EC")),
    ("rhino",     "steel",    ("#8D99AE", "#EDF2F4", "#495057", "#B8C0CC"), "jade",     ("#52B788", "#D8F3DC", "#1B4332", "#E9F7CA")),
    ("zebra",     "classic",  ("#FFFFFF", "#212529", "#4CC9F0", "#E9ECEF"), "neon",     ("#FFFDF9", "#3A0CA3", "#FF70A6", "#E2D4F0")),
    ("kangaroo",  "outback",  ("#DDA15E", "#FFF5E4", "#BC6C25", "#FFE1C6"), "peach",    ("#E07A5F", "#FFE5D4", "#9E2A2B", "#FFE5EC")),
    ("sloth",     "forest",   ("#A47148", "#FFF5E4", "#583101", "#D8F3DC"), "mint",     ("#8D99AE", "#F8F9FA", "#2B2D42", "#CAF0F8")),
    ("platypus",  "creek",    ("#8D5524", "#FFE8D6", "#FF9F1C", "#BDE0FE"), "aqua",     ("#2A9D8F", "#CAF0F8", "#FFB703", "#D8F3DC")),
    ("flamingo",  "coral",    ("#FF8FAB", "#FFE5EC", "#FF4D6D", "#CAF0F8"), "sunset",   ("#FF758F", "#FFF3B0", "#FB5607", "#FFE5EC")),
    ("toucan",    "jungle",   ("#212529", "#FFD166", "#FB5607", "#D8F3DC"), "tropical", ("#1D3557", "#FFF3B0", "#06D6A0", "#CAF0F8")),
    ("peacock",   "emerald",  ("#2A9D8F", "#48CAE4", "#FFD166", "#D8F3DC"), "royal",    ("#3A0CA3", "#4CC9F0", "#FF70A6", "#E9D8FD")),
    ("dolphin",   "ocean",    ("#4EA8DE", "#CAF0F8", "#0077B6", "#BDE0FE"), "pink",     ("#FFAFCC", "#FFFDF9", "#FF70A6", "#FFE5EC")),
    ("whale",     "navy",     ("#3D5A80", "#E0FBFC", "#48CAE4", "#CAF0F8"), "pastel",   ("#A2D2FF", "#FFFDF9", "#FFAFCC", "#E9D8FD")),
    ("narwhal",   "arctic",   ("#90E0EF", "#FFFDF9", "#FFD166", "#CAF0F8"), "lavender", ("#CDB4DB", "#FFFDF9", "#FFB703", "#E2D4F0")),
    ("seal",      "snow",     ("#F8F9FA", "#E9ECEF", "#FF758F", "#CAF0F8"), "harbor",   ("#8D99AE", "#EDF2F4", "#FFB703", "#BDE0FE")),
    ("otter",     "river",    ("#A47148", "#FFF5E4", "#FFAFCC", "#CAF0F8"), "sea",      ("#7F5539", "#FFE8D6", "#FFD166", "#D8F3DC")),
    ("turtle",    "lagoon",   ("#74C69D", "#FFF3B0", "#2D6A4F", "#CAF0F8"), "sakura",   ("#80ED99", "#FFE5EC", "#FF758F", "#D8F3DC")),
    ("crab",      "coral",    ("#E63946", "#FFE5EC", "#FB5607", "#F4E2B8"), "golden",   ("#FB5607", "#FFF3B0", "#FFB703", "#FFE5A3")),
    ("lobster",   "crimson",  ("#D62828", "#FFE5EC", "#9E2A2B", "#CAF0F8"), "blue",     ("#3A86FF", "#CAF0F8", "#1D3557", "#BDE0FE")),
    ("squirrel",  "autumn",   ("#D96B27", "#FFF5E4", "#7F5539", "#FFE1C6"), "gray",     ("#8D99AE", "#F8F9FA", "#DDA15E", "#EDE0D4")),
    ("beaver",    "timber",   ("#7F5539", "#FFE8D6", "#583101", "#D8F3DC"), "amber",    ("#A47148", "#FFF3B0", "#6F4E37", "#EDE0D4")),
    ("raccoon",   "woodland", ("#8D99AE", "#F8F9FA", "#2B2D42", "#D8F3DC"), "cinnamon", ("#B08968", "#FFF8EE", "#5C3D2E", "#FFE1C6")),
    ("skunk",     "midnight", ("#212529", "#FFFFFF", "#FF8FAB", "#E9D8FD"), "plum",     ("#3D2C6D", "#FFFDF9", "#FF70A6", "#E2D4F0")),
    ("bat",       "vampire",  ("#3D2C6D", "#C77DFF", "#212529", "#E2D4F0"), "berry",    ("#212529", "#FF758F", "#9E2A2B", "#FFE5EC")),
    ("chameleon", "lime",     ("#7ED957", "#E9F7CA", "#06D6A0", "#D8F3DC"), "rainbow",  ("#4CC9F0", "#CAF0F8", "#FF70A6", "#E9D8FD")),
    ("crocodile", "swamp",    ("#52B788", "#FFF3B0", "#1B4332", "#D8F3DC"), "mint",     ("#80ED99", "#F8F9FA", "#2D6A4F", "#E9F7CA")),
    ("camel",     "desert",   ("#E59A54", "#FFF5E4", "#B5651D", "#F4E2B8"), "cream",    ("#F4D35E", "#FFFDF9", "#DDA15E", "#FFE5A3")),
    ("reindeer",  "festive",  ("#B5651D", "#FFE8D6", "#E63946", "#D6EEFF"), "snow",     ("#8D6E63", "#FFF3E0", "#FF758F", "#E9ECEF")),
    ("swan",      "lake",     ("#FFFFFF", "#F8F9FA", "#FFD166", "#CAF0F8"), "black",    ("#2B2D42", "#495057", "#FFB703", "#E2D4F0")),
]


def main():
    idx = 1
    for sp, v1, p1, v2, p2 in ANIMALS:
        build_animal(idx, sp, v1, p1); idx += 1
        build_animal(idx, sp, v2, p2); idx += 1


if __name__ == "__main__":
    main()
