"""Modular high-detail chibi figurine composer for Batches 5-20 (detail_21 to detail_100)."""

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


def _add_base(parts, base_style):
    if base_style == "stepped_gold":
        parts.append(("BaseBot", "accent", disc_base(23.5, 2.0, 0.8, seg=96)))
        parts.append(("BaseTop", "base", disc_base(21.0, 3.8, 0.8, seg=96)))
    elif base_style == "flowers":
        add_scalloped_base(parts, 23.0, 3.2, rim_ck="accent", base_ck="base", lobes=14)
        add_flower(parts, -14.5, -10.5, 4.6, petal_ck="accent2", center_ck="accent", scale=0.8, prefix="BFlw1", rot_x=0.8)
        add_flower(parts, 14.5, -10.5, 4.6, petal_ck="accent", center_ck="shine", scale=0.75, prefix="BFlw2", rot_x=0.8)
    elif base_style == "stars":
        add_scalloped_base(parts, 23.0, 3.2, rim_ck="accent", base_ck="base", lobes=14)
        add_star(parts, -14.5, -10.5, 4.2, r_outer=2.4, r_inner=1.0, thick=0.7, ck="accent2", prefix="BStar1")
        add_star(parts, 14.5, -10.5, 4.2, r_outer=2.2, r_inner=0.9, thick=0.7, ck="accent", prefix="BStar2")
    elif base_style == "mushrooms":
        add_scalloped_base(parts, 23.0, 3.2, rim_ck="accent", base_ck="base", lobes=14)
        for mx, my in ((-14.5, -10.5), (14.5, -10.5)):
            parts.append((f"MStem{mx}", "shine", capsule((mx, my, 3.2), (mx, my, 6.2), 1.0, 0.9)))
            parts.append((f"MCap{mx}", "accent2", ellipsoid(mx, my, 6.5, 2.5, 2.5, 1.5, seg=24, rings=14)))
    elif base_style == "coins":
        add_scalloped_base(parts, 23.0, 3.2, rim_ck="accent", base_ck="base", lobes=14)
        for cx, cy in ((-14.5, -10.5), (14.5, -10.5), (-11.0, 12.5)):
            parts.append((f"Coin{cx}", "accent", ellipsoid(cx, cy, 3.6, 2.0, 2.0, 0.7, seg=22, rings=12)))
    else:
        add_scalloped_base(parts, 23.0, 3.2, rim_ck="accent", base_ck="base", lobes=14)


def _add_outfit(parts, outfit):
    if outfit == "overalls":
        parts.append(("Torso", "body", ellipsoid(0, 1.0, 15.0, 13.5, 12.5, 13.0, seg=80, rings=56)))
        parts.append(("Overalls", "outfit", ellipsoid(0, 0.5, 13.8, 13.8, 12.8, 9.5, seg=64, rings=40)))
        parts.append(("Bib", "outfit", ellipsoid(0, -8.5, 20.5, 7.2, 4.2, 5.2, seg=36, rings=24)))
        parts.append(("Pocket", "accent", ellipsoid(0, -12.5, 16.5, 4.6, 1.8, 3.0, seg=28, rings=18)))
        for s in (-1, 1):
            parts.append((f"Strap{'L' if s < 0 else 'R'}", "outfit",
                          capsule((s * 5.2, -10.5, 23.5), (s * 6.5, -2.5, 26.5), 1.4, 1.4)))
            parts.append((f"SBtn{'L' if s < 0 else 'R'}", "accent2",
                          ellipsoid(s * 5.2, -11.5, 23.5, 1.0, 0.8, 1.0, seg=18, rings=12)))
    elif outfit == "hoodie":
        parts.append(("Hoodie", "outfit", ellipsoid(0, 1.0, 15.0, 13.5, 12.5, 13.0, seg=80, rings=56)))
        parts.append(("Pocket", "accent", ellipsoid(0, -10.5, 11.5, 6.8, 2.8, 3.8, seg=36, rings=22)))
        parts.append(("HoodRim", "outfit", torus(0, 0.5, 25.5, 10.5, 2.4, seg_u=64, seg_v=22)))
        for s in (-1, 1):
            parts.append((f"HStr{'L' if s < 0 else 'R'}", "shine",
                          capsule((s * 2.5, -10.2, 24.5), (s * 2.8, -12.5, 18.0), 0.7, 0.6)))
    elif outfit == "cape":
        parts.append(("Torso", "body", ellipsoid(0, 1.0, 14.5, 13.0, 12.2, 13.0, seg=80, rings=56)))
        parts.append(("Cape", "outfit", rounded_cone(0, 1.8, 6.0, 15.2, 20.0, r_tip=9.8, seg=64)))
        parts.append(("Belt", "accent", torus(0, 0.5, 14.5, 13.2, 1.4, seg_u=64, seg_v=18)))
        parts.append(("Collar", "accent2", torus(0, 0, 25.0, 10.2, 1.8, seg_u=56, seg_v=20)))
    elif outfit == "dress":
        parts.append(("SkirtBot", "shine", rounded_cone(0, 0.5, 3.2, 15.5, 13.5, r_tip=8.5, seg=72)))
        parts.append(("SkirtTop", "outfit", rounded_cone(0, 0.5, 5.5, 14.2, 19.5, r_tip=6.8, seg=72)))
        parts.append(("Collar", "shine", torus(0, 0, 23.8, 8.8, 1.8, seg_u=56, seg_v=20)))
        add_bow(parts, 0, -9.8, 22.8, scale=0.9, ck="accent", prefix="ChestBow")
    elif outfit == "kimono":
        parts.append(("Robe", "outfit", rounded_cone(0, 0.5, 3.2, 14.5, 22.0, r_tip=7.5, seg=72)))
        parts.append(("Obi", "accent", torus(0, 0.5, 14.5, 12.2, 2.2, seg_u=64, seg_v=20)))
        add_bow(parts, 0, 12.5, 15.0, scale=1.1, ck="accent2", prefix="ObiBow")
        parts.append(("Collar", "shine", torus(0, 0, 24.5, 9.2, 1.6, seg_u=56, seg_v=18)))
    elif outfit == "armor":
        parts.append(("Armor", "outfit", ellipsoid(0, 0.5, 15.2, 13.8, 12.6, 13.2, seg=80, rings=56)))
        parts.append(("Belt", "accent", torus(0, 0.5, 12.5, 13.4, 1.5, seg_u=64, seg_v=18)))
        parts.append(("ChestGem", "accent2", ellipsoid(0, -12.4, 17.8, 2.8, 1.4, 2.8, seg=24, rings=16)))
        for s in (-1, 1):
            parts.append((f"Pauldron{'L' if s < 0 else 'R'}", "accent",
                          ellipsoid(s * 13.0, 0.0, 22.2, 4.8, 4.8, 4.2, seg=32, rings=22)))
    elif outfit == "tux":
        parts.append(("Tux", "outfit", ellipsoid(0, 1.0, 14.5, 13.2, 12.2, 13.0, seg=80, rings=56)))
        parts.append(("Shirt", "shine", ellipsoid(0, -7.8, 16.5, 6.8, 4.5, 7.5, seg=40, rings=28)))
        add_bow(parts, 0, -10.8, 24.0, scale=0.9, ck="accent", prefix="TuxBow")
        for bz in (19.5, 16.5, 13.5):
            parts.append((f"TBtn{bz}", "accent2", ellipsoid(0, -12.4, bz, 0.85, 0.7, 0.85, seg=16, rings=10)))
    else:  # apron
        parts.append(("Body", "body", ellipsoid(0, 1.0, 14.5, 13.5, 12.5, 13.0, seg=80, rings=56)))
        parts.append(("Apron", "outfit", ellipsoid(0, -6.5, 14.5, 10.2, 7.2, 9.5, seg=52, rings=36)))
        parts.append(("Pocket", "shine", ellipsoid(0, -12.2, 13.5, 5.0, 2.0, 3.0, seg=28, rings=18)))
        parts.append(("Scarf", "accent", torus(0, 0, 25.0, 10.2, 1.8, seg_u=56, seg_v=20)))

    for s in (-1, 1):
        parts.append((f"Foot{'L' if s < 0 else 'R'}", "accent2",
                      ellipsoid(s * 7.0, -7.0, 5.5, 4.5, 5.8, 3.2, seg=40, rings=26)))
        parts.append((f"Arm{'L' if s < 0 else 'R'}", "outfit" if outfit in ("hoodie", "armor", "tux", "dress", "kimono") else "body",
                      capsule((s * 11.8, -1.5, 19.0), (s * 10.2, -10.5, 15.5), 3.5, 3.0)))


def _add_head(parts, species):
    HZ = 38.2
    HRX, HRY, HRZ = 18.8, 17.2, 16.0
    parts.append(("Head", "body", ellipsoid(0, 0, HZ, HRX, HRY, HRZ, seg=88, rings=60)))

    if species == "cat":
        for s in (-1, 1):
            parts.append((f"Ear{'L' if s < 0 else 'R'}", "body",
                          rounded_cone(s * 11.8, 0.5, HZ + 11.2, 5.8, 10.5, r_tip=1.5, rot_y=s * 0.36)))
            parts.append((f"InnerEar{'L' if s < 0 else 'R'}", "pink",
                          rounded_cone(s * 11.8, -2.2, HZ + 11.0, 3.5, 7.2, r_tip=0.9, rot_y=s * 0.36)))
        parts.append(("Nose", "pink", ellipsoid(0, -HRY + 0.1, HZ - 2.2, 1.8, 1.3, 1.3, seg=24, rings=16)))
    elif species == "bunny":
        for s in (-1, 1):
            parts.append((f"Ear{'L' if s < 0 else 'R'}", "body",
                          ellipsoid(s * 8.5, 1.0, HZ + 20.5, 4.8, 3.6, 13.0, seg=48, rings=32, rot_y=s * 0.18, rot_x=-0.12)))
            parts.append((f"InnerEar{'L' if s < 0 else 'R'}", "pink",
                          ellipsoid(s * 8.5, -1.2, HZ + 20.0, 2.7, 2.0, 9.2, seg=36, rings=24, rot_y=s * 0.18, rot_x=-0.12)))
        parts.append(("Nose", "pink", ellipsoid(0, -HRY + 0.1, HZ - 2.2, 1.8, 1.3, 1.3, seg=24, rings=16)))
    elif species == "bear":
        for s in (-1, 1):
            parts.append((f"Ear{'L' if s < 0 else 'R'}", "body",
                          ellipsoid(s * 14.2, 0.5, HZ + 12.8, 5.6, 3.6, 5.6, seg=40, rings=28)))
            parts.append((f"InnerEar{'L' if s < 0 else 'R'}", "muzzle",
                          ellipsoid(s * 14.2, -1.8, HZ + 12.6, 3.2, 1.8, 3.2, seg=28, rings=20)))
        parts.append(("Muzzle", "muzzle", ellipsoid(0, -HRY + 0.5, HZ - 3.2, 6.2, 4.2, 4.6, seg=40, rings=28)))
        parts.append(("Nose", "eye", ellipsoid(0, -HRY - 3.0, HZ - 1.8, 2.2, 1.5, 1.5, seg=24, rings=16)))
    elif species == "shiba":
        parts.append(("CheekM", "muzzle", ellipsoid(0, -7.5, HZ - 4.2, 14.2, 10.8, 9.2, seg=52, rings=36)))
        parts.append(("Muzzle", "muzzle", ellipsoid(0, -HRY + 0.5, HZ - 3.0, 5.6, 4.2, 4.0, seg=40, rings=28)))
        parts.append(("Nose", "eye", ellipsoid(0, -HRY - 3.0, HZ - 1.8, 2.1, 1.4, 1.4, seg=24, rings=16)))
        for s in (-1, 1):
            parts.append((f"Ear{'L' if s < 0 else 'R'}", "body",
                          rounded_cone(s * 12.0, 0.5, HZ + 10.8, 5.5, 10.0, r_tip=1.4, rot_y=s * 0.4)))
            parts.append((f"InnerEar{'L' if s < 0 else 'R'}", "muzzle",
                          rounded_cone(s * 12.0, -2.0, HZ + 10.6, 3.2, 6.8, r_tip=0.9, rot_y=s * 0.4)))
    elif species == "fox":
        parts.append(("CheekM", "muzzle", ellipsoid(0, -7.8, HZ - 4.0, 14.2, 10.8, 8.8, seg=52, rings=36)))
        parts.append(("Nose", "eye", ellipsoid(0, -HRY - 0.5, HZ - 2.0, 1.9, 1.4, 1.3, seg=24, rings=16)))
        for s in (-1, 1):
            parts.append((f"Ear{'L' if s < 0 else 'R'}", "body",
                          rounded_cone(s * 12.0, 0.5, HZ + 10.8, 5.8, 11.5, r_tip=1.4, rot_y=s * 0.42)))
            parts.append((f"InnerEar{'L' if s < 0 else 'R'}", "muzzle",
                          rounded_cone(s * 12.0, -2.0, HZ + 10.6, 3.4, 7.8, r_tip=0.9, rot_y=s * 0.42)))
    elif species == "penguin":
        parts.append(("FaceMask", "muzzle", ellipsoid(0, -6.2, HZ - 1.2, 13.5, 11.2, 12.2, seg=64, rings=44)))
        parts.append(("Beak", "accent", rounded_cone(0, -HRY + 1.0, HZ - 2.5, 3.0, 5.5, r_tip=1.0, rot_x=math.pi / 2)))
    elif species == "panda":
        for s in (-1, 1):
            parts.append((f"Ear{'L' if s < 0 else 'R'}", "eye",
                          ellipsoid(s * 14.5, 0.5, HZ + 12.5, 5.6, 3.6, 5.6, seg=40, rings=28)))
            parts.append((f"Patch{'L' if s < 0 else 'R'}", "eye",
                          ellipsoid(s * 7.0, -14.8, HZ + 0.8, 4.6, 2.4, 5.5, seg=36, rings=24, rot_z=s * 0.28)))
        parts.append(("Nose", "eye", ellipsoid(0, -HRY + 0.1, HZ - 2.2, 2.2, 1.5, 1.5, seg=24, rings=16)))
    elif species == "frog":
        parts.append(("Chin", "muzzle", ellipsoid(0, -6.5, HZ - 4.8, 14.0, 10.5, 7.5, seg=48, rings=32)))
        for s in (-1, 1):
            parts.append((f"EyeBump{'L' if s < 0 else 'R'}", "body",
                          ellipsoid(s * 9.5, -5.5, HZ + 12.5, 5.2, 4.8, 5.2, seg=36, rings=24)))
    elif species == "duck":
        parts.append(("Bill", "accent", ellipsoid(0, -HRY - 1.5, HZ - 2.5, 5.2, 4.2, 2.4, seg=36, rings=24)))
    else:  # chibi girl/boy
        parts.append(("HairBack", "hair", ellipsoid(0, 2.5, HZ + 1.5, 19.2, 16.5, 16.5, seg=64, rings=44)))
        for s in (-1, 1):
            parts.append((f"SideH{'L' if s < 0 else 'R'}", "hair",
                          capsule((s * 15.5, -3.5, HZ + 5.5), (s * 15.2, -5.5, HZ - 10.5), 4.6, 3.4)))
            parts.append((f"Bangs{'L' if s < 0 else 'R'}", "hair",
                          ellipsoid(s * 6.2, -13.5, HZ + 9.0, 7.0, 4.0, 4.5, seg=32, rings=22, rot_z=s * -0.22)))

    add_chibi_eyes(parts, HRX, HRY, HZ, eye_x=6.6, eye_z_off=0.8, eye_rx=2.5, eye_rz=3.3, lash_ck="eye")
    add_blush(parts, HRX, HRY, HZ, cheek_x=11.2, cheek_z_off=-3.2, ck="pink")
    return HZ


def _add_hat(parts, hat, HZ):
    if hat == "beret":
        parts.append(("Beret", "accent", ellipsoid(-2.0, 0.5, HZ + 14.5, 14.5, 14.0, 5.2, seg=64, rings=32, rot_y=-0.25)))
        parts.append(("BeretStem", "accent", capsule((-3.0, 0.5, HZ + 19.5), (-3.8, 0.5, HZ + 22.0), 1.2, 0.9)))
    elif hat == "tophat":
        parts.append(("HatBrim", "outfit", ellipsoid(0, 0, HZ + 14.5, 16.5, 16.0, 1.8, seg=64, rings=20)))
        parts.append(("HatBand", "accent", torus(0, 0, HZ + 16.2, 10.2, 1.5, seg_u=56, seg_v=18)))
        parts.append(("HatCyl", "outfit", capsule((0, 0, HZ + 15.5), (0, 0, HZ + 27.5), 10.2, 11.2, seg=56)))
    elif hat == "crown":
        add_crown(parts, 0, 0, HZ + 14.5, r=7.5, h=6.5, ck="accent", gem_ck="accent2")
    elif hat == "straw":
        parts.append(("StrawBrim", "accent", ellipsoid(0, 0, HZ + 13.0, 23.5, 22.5, 1.8, seg=72, rings=22)))
        parts.append(("StrawTop", "accent", ellipsoid(0, 0, HZ + 16.5, 14.0, 13.5, 6.0, seg=56, rings=30)))
        parts.append(("StrawRib", "accent2", torus(0, 0, HZ + 14.5, 13.8, 1.5, seg_u=56, seg_v=18)))
    elif hat == "witch":
        parts.append(("HatBrim", "outfit", ellipsoid(0, 0, HZ + 12.5, 23.5, 22.5, 2.2, seg=72, rings=22, rot_x=0.08)))
        parts.append(("HatBand", "accent", torus(0, 0, HZ + 14.2, 13.0, 1.6, seg_u=56, seg_v=18, rot_x=0.08)))
        parts.append(("HatCone", "outfit", rounded_cone(0, 0.5, HZ + 14.0, 13.0, 20.0, r_tip=1.8, seg=56, rot_x=0.18)))
    elif hat == "headphones":
        for s in (-1, 1):
            parts.append((f"Cup{'L' if s < 0 else 'R'}", "outfit",
                          ellipsoid(s * 19.0, 0.0, HZ, 3.0, 5.5, 5.5, seg=36, rings=24)))
            parts.append((f"Glow{'L' if s < 0 else 'R'}", "accent",
                          torus(s * 20.2, 0.0, HZ, 4.2, 0.8, seg_u=36, seg_v=14, rot_y=math.pi / 2)))
        parts.append(("HBand", "outfit", torus(0, 0, HZ + 1.0, 19.0, 1.8, seg_u=56, seg_v=18, rot_x=math.pi / 2, arc=math.pi)))
    elif hat == "beanie":
        parts.append(("HatRim", "accent", torus(0, 0, HZ + 11.5, 12.5, 2.6, seg_u=64, seg_v=22)))
        parts.append(("HatDome", "accent", ellipsoid(0, 0, HZ + 13.5, 12.5, 11.8, 8.5, seg=64, rings=36)))
        parts.append(("PomPom", "shine", ellipsoid(0, 0, HZ + 23.0, 4.2, 4.2, 4.2, seg=32, rings=22)))
    elif hat == "flower_crown":
        for i in range(5):
            ang = -0.8 + 1.6 * (i / 4.0)
            add_flower(parts, 14.0 * math.sin(ang), -10.5 * math.cos(ang), HZ + 12.5,
                       petal_ck="accent" if i % 2 == 0 else "accent2", center_ck="shine", scale=0.75, prefix=f"FC{i}")
    elif hat == "halo":
        parts.append(("Halo", "accent", torus(0, 0, HZ + 20.5, 10.5, 1.5, seg_u=64, seg_v=20)))
    elif hat == "chef":
        parts.append(("HatBand", "accent", torus(0, 0, HZ + 12.5, 13.2, 1.8, seg_u=56, seg_v=18)))
        parts.append(("HatTop", "shine", ellipsoid(0, 0, HZ + 19.5, 14.5, 14.0, 7.5, seg=56, rings=32)))
    elif hat == "sailor":
        parts.append(("SailorCap", "shine", ellipsoid(0, 0, HZ + 15.0, 13.5, 13.0, 4.5, seg=56, rings=26)))
        parts.append(("SailorBand", "accent", torus(0, 0, HZ + 13.5, 13.2, 1.4, seg_u=56, seg_v=18)))
    elif hat == "santa":
        parts.append(("HatFur", "shine", torus(0, 0, HZ + 11.5, 12.8, 2.8, seg_u=64, seg_v=22)))
        parts.append(("HatCone", "accent", rounded_cone(0, 0.5, HZ + 12.5, 12.2, 18.0, r_tip=2.2, rot_x=0.35)))
        parts.append(("HatPom", "shine", ellipsoid(0, 6.5, HZ + 28.5, 3.5, 3.5, 3.5, seg=28, rings=18)))


def _add_prop(parts, prop):
    if prop == "icecream":
        parts.append(("Cone", "accent", rounded_cone(11.0, -12.0, 19.0, 2.8, 7.5, r_tip=0.8, rot_x=math.pi)))
        parts.append(("Scoop1", "accent2", ellipsoid(11.0, -12.0, 20.5, 3.2, 3.2, 3.0, seg=28, rings=20)))
        parts.append(("Scoop2", "pink", ellipsoid(11.0, -12.0, 24.0, 2.6, 2.6, 2.4, seg=24, rings=18)))
    elif prop == "guitar":
        parts.append(("GuitBot", "accent", ellipsoid(-1.0, -13.5, 16.5, 5.2, 1.8, 5.2, seg=36, rings=20)))
        parts.append(("GuitTop", "accent", ellipsoid(1.0, -13.5, 21.0, 3.8, 1.8, 3.8, seg=32, rings=18)))
        parts.append(("GuitNeck", "eye", capsule((1.5, -13.5, 23.0), (5.5, -13.5, 32.5), 1.0, 0.9)))
    elif prop == "telescope":
        parts.append(("ScopeTube", "accent", capsule((10.5, -10.5, 14.5), (15.5, -16.5, 25.5), 2.2, 2.8)))
        parts.append(("ScopeLens", "accent2", ellipsoid(15.8, -16.8, 26.0, 2.5, 2.5, 1.0, seg=24, rings=14)))
    elif prop == "books":
        for k, (dz, ck) in enumerate([(0.0, "accent"), (2.6, "accent2"), (5.2, "outfit")]):
            parts.append((f"Book{k}", ck, ellipsoid(0, -14.2, 14.5 + dz, 6.2, 4.5, 1.2, seg=32, rings=16)))
    elif prop == "bouquet":
        parts.append(("Wrap", "accent2", rounded_cone(0, -13.5, 21.5, 3.8, 9.5, r_tip=1.2, rot_x=math.pi)))
        add_flower(parts, -1.8, -14.2, 22.8, petal_ck="accent", center_ck="shine", scale=0.8, prefix="Bq1")
        add_flower(parts, 1.8, -14.2, 22.8, petal_ck="pink", center_ck="accent", scale=0.8, prefix="Bq2")
    elif prop == "trophy":
        parts.append(("TrophyBase", "eye", ellipsoid(0, -14.0, 13.0, 3.5, 3.5, 1.5, seg=28, rings=14)))
        parts.append(("TrophyStem", "accent", capsule((0, -14.0, 14.0), (0, -14.0, 18.0), 1.0, 1.2)))
        parts.append(("TrophyCup", "accent", ellipsoid(0, -14.0, 20.5, 3.8, 3.8, 3.5, seg=32, rings=20)))
    elif prop == "lantern":
        parts.append(("LanternRod", "eye", capsule((11.0, -11.5, 14.5), (13.5, -14.5, 26.5), 0.75, 0.7)))
        parts.append(("LanternOrb", "accent", ellipsoid(13.5, -14.5, 22.5, 3.4, 3.4, 4.0, seg=32, rings=22)))
    elif prop == "lollipop":
        parts.append(("LolliSt", "shine", capsule((11.5, -11.5, 14.5), (13.5, -14.5, 24.5), 0.75, 0.75)))
        parts.append(("LolliHead", "accent2", ellipsoid(13.5, -14.5, 27.5, 4.0, 1.6, 4.0, seg=32, rings=20)))
        parts.append(("LolliRing", "accent", torus(13.5, -15.8, 27.5, 2.2, 0.55, seg_u=32, seg_v=12, rot_x=math.pi / 2)))
    elif prop == "mic":
        parts.append(("MicStick", "eye", capsule((11.0, -11.0, 14.5), (12.5, -14.0, 22.5), 0.9, 0.8)))
        parts.append(("MicHead", "accent2", ellipsoid(12.8, -14.4, 24.0, 2.4, 2.4, 2.6, seg=24, rings=18)))
    elif prop == "boba":
        parts.append(("BobaCup", "muzzle", rounded_cone(0, -14.2, 13.5, 2.6, 7.5, r_tip=3.2, seg=36)))
        parts.append(("BobaLid", "shine", ellipsoid(0, -14.2, 21.0, 3.4, 3.4, 1.2, seg=28, rings=16)))
        parts.append(("BobaStraw", "accent", capsule((0.8, -14.2, 21.0), (1.8, -14.2, 25.5), 0.55, 0.55)))
    elif prop == "basketball":
        parts.append(("Ball", "accent", ellipsoid(0, -14.5, 16.5, 4.8, 4.8, 4.8, seg=36, rings=24)))
    elif prop == "sword":
        parts.append(("SwGuard", "accent", ellipsoid(11.5, -11.5, 16.5, 2.5, 2.5, 1.2, seg=24, rings=14)))
        parts.append(("SwBlade", "shine", rounded_cone(11.5, -11.5, 17.5, 1.4, 11.0, r_tip=0.5, rot_x=0.25)))


def build_detailed_model(filename, title, palette, species, outfit, hat, prop, base_style):
    colors = {
        "body":    ("MainBody",  palette[0]),
        "outfit":  ("OutfitCol", palette[1]),
        "accent":  ("AccentOne", palette[2]),
        "accent2": ("AccentTwo", palette[3]),
        "base":    ("BaseColor", palette[4]),
        "muzzle":  ("CreamTone", "#FFF5E4"),
        "hair":    ("HairTone",  palette[1]),
        "pink":    ("CheekPink", "#FF8FAB"),
        "eye":     ("InkBlack",  "#1D1D1F"),
        "shine":   ("PureWhite", "#FFFFFF"),
    }
    parts = []
    _add_base(parts, base_style)
    _add_outfit(parts, outfit)
    HZ = _add_head(parts, species)
    _add_hat(parts, hat, HZ)
    _add_prop(parts, prop)
    write_3mf(OUT_DIR / filename, title, colors, parts)
