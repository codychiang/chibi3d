"""Chinese Zodiac Batch 2 (7-12): Horse, Goat, Monkey, Rooster, Dog, Pig."""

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


def build_zodiac_07_horse():
    colors = {
        "brown":  ("PonyChestnut","#B5651D"),
        "mane":   ("GoldenMane",  "#F4A261"),
        "cream":  ("MuzzleCream", "#FFF5E4"),
        "gold":   ("HoofGold",    "#FFD166"),
        "red":    ("LuckyRed",    "#E63946"),
        "pink":   ("CheekPink",   "#FF9AA2"),
        "eye":    ("InkBlack",    "#1D1D1F"),
        "shine":  ("PureWhite",   "#FFFFFF"),
        "base":   ("MeadowBase",  "#D8F3DC"),
    }
    parts = []
    add_scalloped_base(parts, 22.5, 3.2, rim_ck="gold", base_ck="base", lobes=14)
    parts.append(("Body", "brown", ellipsoid(0, 1.0, 14.5, 13.0, 12.2, 13.0, seg=80, rings=56)))
    parts.append(("Belly", "cream", ellipsoid(0, -7.2, 13.8, 7.6, 5.0, 8.2, seg=48, rings=32)))
    for s in (-1, 1):
        parts.append((f"Foot{'L' if s < 0 else 'R'}", "brown",
                      ellipsoid(s * 7.0, -7.2, 5.8, 4.5, 5.8, 3.5, seg=40, rings=26, rot_z=s * 0.2)))
        parts.append((f"Hoof{'L' if s < 0 else 'R'}", "gold",
                      ellipsoid(s * 7.0, -11.5, 5.6, 3.0, 2.2, 2.6, seg=28, rings=18)))
        parts.append((f"Arm{'L' if s < 0 else 'R'}", "brown",
                      capsule((s * 11.2, -1.8, 18.0), (s * 10.2, -8.5, 11.8), 3.6, 3.2)))
    parts.append(("Tail", "mane", tube_curve([(0, 12.0, 9.5), (0, 17.5, 13.5), (0, 18.5, 20.5)],
                                             [3.2, 4.2, 3.0], seg=28)))
    add_bow(parts, 0, -10.8, 24.5, scale=0.95, ck="red", prefix="LuckyBow")

    HZ = 38.5
    HRX, HRY, HRZ = 18.2, 17.2, 16.0
    parts.append(("Head", "brown", ellipsoid(0, 0, HZ, HRX, HRY, HRZ, seg=88, rings=60)))
    parts.append(("Muzzle", "cream", ellipsoid(0, -HRY + 0.5, HZ - 3.2, 6.8, 4.5, 4.5, seg=40, rings=28)))
    for k, (mx, my, mz) in enumerate([(0, -8.5, HZ + 14.5), (0, -2.0, HZ + 16.2), (0, 5.5, HZ + 15.0), (0, 12.5, HZ + 10.0)]):
        parts.append((f"Mane{k}", "mane", ellipsoid(mx, my, mz, 4.0, 4.2, 4.0, seg=32, rings=22)))
    for s in (-1, 1):
        parts.append((f"Ear{'L' if s < 0 else 'R'}", "brown",
                      rounded_cone(s * 10.5, 0.5, HZ + 11.5, 4.2, 9.0, r_tip=1.2, rot_y=s * 0.35)))
    add_chibi_eyes(parts, HRX, HRY, HZ, eye_x=6.6, eye_z_off=1.0, eye_rx=2.5, eye_rz=3.3, lash_ck="eye")
    add_blush(parts, HRX, HRY, HZ, cheek_x=11.0, cheek_z_off=-3.2, ck="pink")
    write_3mf(OUT_DIR / "zodiac_07_horse.3mf", "Zodiac 07 Horse", colors, parts)


def build_zodiac_08_goat():
    colors = {
        "wool":   ("FluffyWhite", "#FFFDF9"),
        "face":   ("PeachFace",   "#FFE5D4"),
        "horn":   ("HornGold",    "#FFB703"),
        "pink":   ("FlowerPink",  "#FF8FAB"),
        "green":  ("LeafGreen",   "#52B788"),
        "eye":    ("InkBlack",    "#1D1D1F"),
        "shine":  ("PureWhite",   "#FFFFFF"),
        "base":   ("CloudBase",   "#E2ECE9"),
    }
    parts = []
    add_scalloped_base(parts, 22.5, 3.2, rim_ck="pink", base_ck="base", lobes=14)
    parts.append(("Body", "wool", ellipsoid(0, 1.0, 14.5, 13.8, 13.0, 12.8, seg=80, rings=56)))
    for i in range(8):
        th = 2.0 * math.pi * i / 8.0
        parts.append((f"Wool{i}", "wool",
                      ellipsoid(10.8 * math.cos(th), 1.0 + 10.2 * math.sin(th), 14.5, 5.2, 5.2, 5.5, seg=32, rings=22)))
    for s in (-1, 1):
        parts.append((f"Hoof{'L' if s < 0 else 'R'}", "horn",
                      ellipsoid(s * 6.8, -7.2, 5.5, 4.2, 5.4, 3.0, seg=36, rings=24, rot_z=s * 0.2)))
        parts.append((f"Arm{'L' if s < 0 else 'R'}", "wool",
                      capsule((s * 11.8, -1.8, 18.0), (s * 10.5, -8.5, 12.0), 3.6, 3.2)))
    parts.append(("Tail", "wool", ellipsoid(0, 14.2, 10.5, 3.8, 3.8, 3.8, seg=28, rings=18)))

    HZ = 37.8
    HRX, HRY, HRZ = 18.0, 16.8, 15.5
    parts.append(("Head", "face", ellipsoid(0, 0, HZ, HRX, HRY, HRZ, seg=88, rings=60)))
    parts.append(("HairWool", "wool", ellipsoid(0, 1.5, HZ + 7.5, 16.5, 14.5, 9.5, seg=56, rings=36)))
    for s in (-1, 1):
        parts.append((f"Ear{'L' if s < 0 else 'R'}", "face",
                      ellipsoid(s * 15.5, 0.5, HZ + 5.5, 4.8, 2.4, 2.8, seg=32, rings=20, rot_z=s * 0.3)))
        # Curled ram horns
        parts.append((f"Horn{'L' if s < 0 else 'R'}", "horn",
                      torus(s * 14.5, 1.5, HZ + 10.5, 4.5, 1.9, seg_u=44, seg_v=18, rot_y=math.pi / 2)))
    add_flower(parts, 0, -9.5, HZ + 13.8, petal_ck="pink", center_ck="horn", scale=0.95, prefix="HeadFlower")
    add_chibi_eyes(parts, HRX, HRY, HZ, eye_x=6.4, eye_z_off=0.5, eye_rx=2.5, eye_rz=3.2, lash_ck="eye")
    add_blush(parts, HRX, HRY, HZ, cheek_x=10.8, cheek_z_off=-3.2, ck="pink")
    write_3mf(OUT_DIR / "zodiac_08_goat.3mf", "Zodiac 08 Goat", colors, parts)


def build_zodiac_09_monkey():
    colors = {
        "brown":  ("MonkeyBrown", "#A47148"),
        "peach":  ("FacePeach",   "#FFE5D4"),
        "pink":   ("PeachFruit",  "#FF758F"),
        "leaf":   ("LeafGreen",   "#52B788"),
        "eye":    ("InkBlack",    "#1D1D1F"),
        "shine":  ("PureWhite",   "#FFFFFF"),
        "base":   ("PeachBase",   "#FFD6E0"),
    }
    parts = []
    add_scalloped_base(parts, 22.5, 3.2, rim_ck="pink", base_ck="base", lobes=14)
    parts.append(("Body", "brown", ellipsoid(0, 1.0, 14.5, 13.0, 12.2, 13.0, seg=80, rings=56)))
    parts.append(("Belly", "peach", ellipsoid(0, -7.5, 13.8, 8.0, 5.2, 8.5, seg=48, rings=32)))
    for s in (-1, 1):
        parts.append((f"Foot{'L' if s < 0 else 'R'}", "peach",
                      ellipsoid(s * 7.0, -7.2, 5.6, 4.4, 5.8, 3.2, seg=40, rings=26, rot_z=s * 0.2)))
        parts.append((f"Arm{'L' if s < 0 else 'R'}", "brown",
                      capsule((s * 11.2, -1.8, 18.0), (s * 5.2, -11.5, 14.8), 3.4, 3.0)))
    # Curled monkey tail
    parts.append(("Tail", "brown", tube_curve([(0, 12.0, 8.0), (10.5, 15.5, 11.0), (15.5, 11.0, 18.0), (12.0, 8.0, 21.0)],
                                              [2.4, 2.2, 2.0, 1.8], seg=28)))
    # Longevity peach held in front
    parts.append(("Peach", "pink", ellipsoid(0, -13.5, 15.0, 4.2, 4.2, 4.5, seg=36, rings=24)))
    parts.append(("PeachLeaf", "leaf", ellipsoid(2.0, -13.5, 19.5, 2.4, 1.0, 1.2, seg=20, rings=14, rot_y=-0.3)))

    HZ = 38.0
    HRX, HRY, HRZ = 18.5, 17.0, 15.8
    parts.append(("Head", "brown", ellipsoid(0, 0, HZ, HRX, HRY, HRZ, seg=88, rings=60)))
    parts.append(("FaceMask", "peach", ellipsoid(0, -6.8, HZ - 1.2, 13.5, 10.5, 11.5, seg=56, rings=36)))
    for s in (-1, 1):
        parts.append((f"Ear{'L' if s < 0 else 'R'}", "brown",
                      ellipsoid(s * 17.5, 0.0, HZ + 1.5, 5.0, 2.6, 5.2, seg=36, rings=24)))
        parts.append((f"InnerEar{'L' if s < 0 else 'R'}", "peach",
                      ellipsoid(s * 17.5, -1.5, HZ + 1.5, 3.2, 1.5, 3.4, seg=28, rings=18)))
    add_chibi_eyes(parts, HRX, HRY, HZ, eye_x=6.4, eye_z_off=0.8, eye_rx=2.5, eye_rz=3.2)
    add_blush(parts, HRX, HRY, HZ, cheek_x=11.0, cheek_z_off=-3.2, ck="pink")
    write_3mf(OUT_DIR / "zodiac_09_monkey.3mf", "Zodiac 09 Monkey", colors, parts)


def build_zodiac_10_rooster():
    colors = {
        "white":  ("FeatherWhite","#FFFDF9"),
        "red":    ("CombRed",     "#E63946"),
        "orange": ("BeakOrange",  "#FF9F1C"),
        "gold":   ("TailGold",    "#FFD166"),
        "teal":   ("TailTeal",    "#2A9D8F"),
        "pink":   ("CheekPink",   "#FF9AA2"),
        "eye":    ("InkBlack",    "#1D1D1F"),
        "shine":  ("PureWhite",   "#FFFFFF"),
        "base":   ("SunBase",     "#FFF3B0"),
    }
    parts = []
    add_scalloped_base(parts, 22.5, 3.2, rim_ck="red", base_ck="base", lobes=14)
    parts.append(("Body", "white", ellipsoid(0, 0.5, 15.5, 14.0, 13.5, 14.2, seg=80, rings=56)))
    for s in (-1, 1):
        parts.append((f"Foot{'L' if s < 0 else 'R'}", "orange",
                      ellipsoid(s * 6.5, -7.2, 4.6, 4.4, 5.4, 2.2, seg=36, rings=22, rot_z=s * 0.25)))
        parts.append((f"Wing{'L' if s < 0 else 'R'}", "white",
                      ellipsoid(s * 14.0, -0.5, 16.5, 3.2, 5.8, 8.2, seg=40, rings=26, rot_y=s * 0.3)))
    # Layered colorful tail feathers
    for idx, (tx, tz, ck) in enumerate([(-3.5, 22.0, "teal"), (0.0, 24.5, "red"), (3.5, 22.0, "gold")]):
        parts.append((f"Tail{idx}", ck,
                      ellipsoid(tx, 14.5, tz, 2.6, 5.5, 7.5, seg=32, rings=20, rot_x=0.45)))

    HZ = 36.8
    HRX, HRY, HRZ = 18.0, 16.8, 15.5
    parts.append(("Head", "white", ellipsoid(0, 0, HZ, HRX, HRY, HRZ, seg=88, rings=60)))
    # Bright red comb on top
    for k, (cy_off, cz_off, sc) in enumerate([(-4.5, 15.5, 1.0), (0.0, 16.8, 1.2), (4.5, 15.0, 0.9)]):
        parts.append((f"Comb{k}", "red", ellipsoid(0, cy_off, HZ + cz_off, 2.4, 3.2 * sc, 4.2 * sc, seg=28, rings=18)))
    parts.append(("Beak", "orange", rounded_cone(0, -HRY + 0.5, HZ - 2.0, 2.8, 5.2, r_tip=0.9, rot_x=math.pi / 2)))
    parts.append(("Wattle", "red", ellipsoid(0, -HRY - 1.2, HZ - 5.2, 2.2, 1.8, 2.5, seg=24, rings=16)))
    add_chibi_eyes(parts, HRX, HRY, HZ, eye_x=6.6, eye_z_off=1.0, eye_rx=2.5, eye_rz=3.2)
    add_blush(parts, HRX, HRY, HZ, cheek_x=11.0, cheek_z_off=-2.8, ck="pink")
    write_3mf(OUT_DIR / "zodiac_10_rooster.3mf", "Zodiac 10 Rooster", colors, parts)


def build_zodiac_11_dog():
    colors = {
        "gold":   ("PuppyGold",   "#F4B942"),
        "cream":  ("PuppyCream",  "#FFF8EE"),
        "red":    ("CollarRed",   "#E63946"),
        "tag":    ("TagGold",     "#FFD166"),
        "pink":   ("CheekPink",   "#FF9AA2"),
        "eye":    ("InkBlack",    "#1D1D1F"),
        "shine":  ("PureWhite",   "#FFFFFF"),
        "base":   ("SkyBase",     "#BDE0FE"),
    }
    parts = []
    add_scalloped_base(parts, 22.5, 3.2, rim_ck="red", base_ck="base", lobes=14)
    parts.append(("Body", "gold", ellipsoid(0, 1.0, 14.5, 13.5, 12.5, 13.2, seg=80, rings=56)))
    parts.append(("Belly", "cream", ellipsoid(0, -7.5, 13.8, 8.2, 5.2, 8.6, seg=48, rings=32)))
    for s in (-1, 1):
        parts.append((f"Foot{'L' if s < 0 else 'R'}", "gold",
                      ellipsoid(s * 7.2, -7.2, 5.6, 4.6, 5.8, 3.5, seg=40, rings=26, rot_z=s * 0.2)))
        parts.append((f"Arm{'L' if s < 0 else 'R'}", "gold",
                      capsule((s * 11.8, -1.8, 18.0), (s * 10.5, -8.5, 11.5), 3.6, 3.2)))
    parts.append(("Tail", "gold", capsule((0, 12.0, 9.0), (5.5, 16.5, 16.5), 2.8, 2.2)))
    parts.append(("Collar", "red", torus(0, 0, 24.8, 10.5, 1.9, seg_u=64, seg_v=20)))
    parts.append(("Tag", "tag", ellipsoid(0, -11.4, 22.8, 2.6, 1.4, 2.6, seg=28, rings=18)))

    HZ = 38.5
    HRX, HRY, HRZ = 19.0, 17.5, 16.0
    parts.append(("Head", "gold", ellipsoid(0, 0, HZ, HRX, HRY, HRZ, seg=88, rings=60)))
    parts.append(("Muzzle", "cream", ellipsoid(0, -HRY + 0.5, HZ - 3.2, 6.8, 4.2, 4.2, seg=40, rings=28)))
    parts.append(("Nose", "eye", ellipsoid(0, -HRY - 3.0, HZ - 1.8, 2.2, 1.5, 1.4, seg=24, rings=16)))
    # Cute floppy puppy ears
    for s in (-1, 1):
        parts.append((f"Ear{'L' if s < 0 else 'R'}", "gold",
                      ellipsoid(s * 17.2, -1.0, HZ + 1.5, 3.6, 5.2, 8.8, seg=36, rings=24, rot_z=s * 0.25)))
    add_chibi_eyes(parts, HRX, HRY, HZ, eye_x=6.6, eye_z_off=1.2, eye_rx=2.6, eye_rz=3.3)
    add_blush(parts, HRX, HRY, HZ, cheek_x=11.5, cheek_z_off=-3.2, ck="pink")
    write_3mf(OUT_DIR / "zodiac_11_dog.3mf", "Zodiac 11 Dog", colors, parts)


def build_zodiac_12_pig():
    colors = {
        "pink":   ("PiggyPink",   "#FFB3C6"),
        "snout":  ("SnoutPink",   "#FF8FAB"),
        "gold":   ("IngotGold",   "#FFD166"),
        "eye":    ("InkBlack",    "#1D1D1F"),
        "shine":  ("PureWhite",   "#FFFFFF"),
        "base":   ("LuckyBase",   "#FFE5EC"),
    }
    parts = []
    add_scalloped_base(parts, 22.5, 3.2, rim_ck="gold", base_ck="base", lobes=14)
    parts.append(("Body", "pink", ellipsoid(0, 1.0, 14.5, 14.2, 13.2, 13.2, seg=80, rings=56)))
    for s in (-1, 1):
        parts.append((f"Hoof{'L' if s < 0 else 'R'}", "snout",
                      ellipsoid(s * 7.2, -7.2, 5.6, 4.6, 5.8, 3.4, seg=40, rings=26, rot_z=s * 0.2)))
        parts.append((f"Arm{'L' if s < 0 else 'R'}", "pink",
                      capsule((s * 12.2, -1.8, 18.0), (s * 5.8, -11.5, 14.5), 3.8, 3.2)))
    # Curly piggy tail
    parts.append(("Tail", "snout", torus(0, 14.2, 10.5, 2.6, 1.1, seg_u=36, seg_v=14, rot_y=math.pi / 2)))
    # Golden ingot (金元寶) held in front
    parts.append(("IngotBase", "gold", ellipsoid(0, -13.5, 14.2, 5.8, 3.2, 2.8, seg=36, rings=24)))
    parts.append(("IngotTop", "gold", ellipsoid(0, -13.5, 16.5, 3.2, 2.6, 2.2, seg=28, rings=18)))

    HZ = 37.8
    HRX, HRY, HRZ = 19.2, 17.6, 16.2
    parts.append(("Head", "pink", ellipsoid(0, 0, HZ, HRX, HRY, HRZ, seg=88, rings=60)))
    parts.append(("Snout", "snout", ellipsoid(0, -HRY - 0.5, HZ - 2.5, 5.2, 3.2, 3.8, seg=40, rings=28)))
    for s in (-1, 1):
        parts.append((f"Nostril{'L' if s < 0 else 'R'}", "eye",
                      ellipsoid(s * 1.8, -HRY - 3.2, HZ - 2.5, 0.85, 0.8, 1.2, seg=18, rings=12)))
        parts.append((f"Ear{'L' if s < 0 else 'R'}", "snout",
                      ellipsoid(s * 13.5, -2.5, HZ + 11.5, 5.2, 3.8, 3.2, seg=32, rings=22, rot_y=s * -0.45, rot_x=0.35)))
    add_chibi_eyes(parts, HRX, HRY, HZ, eye_x=6.8, eye_z_off=1.5, eye_rx=2.5, eye_rz=3.2)
    add_blush(parts, HRX, HRY, HZ, cheek_x=11.8, cheek_z_off=-2.8, ck="snout")
    write_3mf(OUT_DIR / "zodiac_12_pig.3mf", "Zodiac 12 Pig", colors, parts)


if __name__ == "__main__":
    build_zodiac_07_horse()
    build_zodiac_08_goat()
    build_zodiac_09_monkey()
    build_zodiac_10_rooster()
    build_zodiac_11_dog()
    build_zodiac_12_pig()
