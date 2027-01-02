"""5 More Ultra-Intricate Miniature Diorama & Fantasy Styles (art_051 to art_100):
6. Pagoda Courtyard & Dragon Guardian (051-060)
7. Victorian Carousel Canopy Pony (061-070)
8. Alchemist Cauldron & Potion Rack (071-080)
9. Cyberpunk Neon Arch & Holo-Screens (081-090)
10. Winter Christmas Tree & Gift Village (091-100)
"""

import math
from pathlib import Path

from chibi_lib import (
    add_blush,
    add_bow,
    add_chibi_eyes,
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


# ---------------------------------------------------------------------------
# 6. Pagoda Courtyard & Dragon Guardian (051-060)
# ---------------------------------------------------------------------------

def build_pagoda(idx, name, pal):
    colors = {
        "skin":   ("PeachSkin",   "#FFE5D4"),
        "robe":   ("GuardianCol", pal[0]),
        "roof":   ("PagodaRoof",  pal[1]),
        "pillar": ("RedPillar",   pal[2]),
        "gold":   ("ImperialGold",pal[3]),
        "stone":  ("StoneBase",   pal[4]),
        "pink":   ("CheekPink",   "#FF8FAB"),
        "eye":    ("InkBlack",    "#1D1D1F"),
        "shine":  ("PureWhite",   "#FFFFFF"),
    }
    parts = []
    parts.append(("BaseBot", "gold", disc_base(24.0, 2.0, 0.7, seg=8)))
    parts.append(("BaseTop", "stone", disc_base(21.5, 3.6, 0.7, seg=8)))

    # 3-Tier Miniature Pagoda Spire behind the guardian!
    PX, PY = 0.0, 14.5
    parts.append(("PagodaCore", "pillar", capsule((PX, PY, 3.6), (PX, PY, 52.0), 5.5, 4.2, seg=8)))
    for tz, r_eave in ((24.0, 14.5), (37.0, 12.0), (49.0, 9.5)):
        parts.append((f"Roof_{tz}", "roof", rounded_cone(PX, PY, tz, r_eave, 7.5, r_tip=3.5, seg=8)))
        parts.append((f"Trim_{tz}", "gold", torus(PX, PY, tz + 0.5, r_eave * 0.92, 0.7, seg_u=8, seg_v=12)))
    parts.append(("Spire", "gold", rounded_cone(PX, PY, 55.5, 1.8, 10.5, r_tip=0.4, seg=16)))

    # Stone Courtyard Lanterns on Base
    for s in (-1, 1):
        parts.append((f"LanternPost{'L' if s < 0 else 'R'}", "stone",
                      capsule((s * 15.5, -9.5, 3.6), (s * 15.5, -9.5, 11.5), 1.4, 1.2, seg=8)))
        parts.append((f"LanternGlow{'L' if s < 0 else 'R'}", "gold",
                      ellipsoid(s * 15.5, -9.5, 12.8, 2.0, 2.0, 2.0, seg=16, rings=12)))
        parts.append((f"LanternRoof{'L' if s < 0 else 'R'}", "roof",
                      rounded_cone(s * 15.5, -9.5, 14.2, 3.2, 2.8, r_tip=0.6, seg=8)))

    # Dragon Guardian Figure
    parts.append(("Robe", "robe", rounded_cone(0, 0, 3.6, 13.0, 21.0, r_tip=6.8, seg=64)))
    parts.append(("Sash", "gold", torus(0, 0, 15.5, 10.5, 1.5, seg_u=48, seg_v=16)))
    for s in (-1, 1):
        parts.append((f"Arm{'L' if s < 0 else 'R'}", "robe",
                      capsule((s * 8.5, -1.5, 20.5), (s * 4.5, -11.5, 16.0), 3.0, 2.6)))
    parts.append(("JadePearl", "gold", ellipsoid(0, -12.8, 16.5, 3.8, 3.8, 3.8, seg=32, rings=22)))

    HZ = 36.5
    HRX, HRY, HRZ = 16.8, 15.8, 14.8
    parts.append(("Head", "skin", ellipsoid(0, 0, HZ, HRX, HRY, HRZ, seg=80, rings=52)))
    for s in (-1, 1):
        parts.append((f"Horn{'L' if s < 0 else 'R'}", "gold",
                      rounded_cone(s * 7.5, -0.5, HZ + 12.5, 2.2, 8.5, r_tip=0.7, rot_y=s * 0.3)))
    add_chibi_eyes(parts, HRX, HRY, HZ, eye_x=5.8, eye_z_off=0.5, eye_rx=2.4, eye_rz=3.2, iris_ck="pillar", lash_ck="eye")
    add_blush(parts, HRX, HRY, HZ, cheek_x=10.0, cheek_z_off=-3.2, ck="pink")
    write_3mf(OUT_DIR / f"art_{idx:03d}_{name}.3mf", f"Pagoda {name}", colors, parts)


# ---------------------------------------------------------------------------
# 7. Victorian Carousel Canopy Pony (061-070)
# ---------------------------------------------------------------------------

def build_carousel(idx, name, pal):
    colors = {
        "pony":   ("PonyBody",    pal[0]),
        "mane":   ("ManePastel",  pal[1]),
        "tent1":  ("CanopyMain",  pal[2]),
        "gold":   ("BrassPole",   pal[3]),
        "base":   ("StageBase",   pal[4]),
        "pink":   ("CheekPink",   "#FF8FAB"),
        "eye":    ("InkBlack",    "#1D1D1F"),
        "shine":  ("PureWhite",   "#FFFFFF"),
    }
    parts = []
    add_scalloped_base(parts, 23.5, 3.2, rim_ck="gold", base_ck="base", lobes=16)

    # Central Brass Carousel Pole + Top Canopy Tent!
    parts.append(("CenterPole", "gold", capsule((0, 0, 3.2), (0, 0, 56.0), 1.6, 1.6, seg=28)))
    parts.append(("CanopyCone", "tent1", rounded_cone(0, 0, 52.0, 21.5, 13.5, r_tip=1.8, seg=32)))
    parts.append(("CanopyFinial", "gold", ellipsoid(0, 0, 66.2, 2.2, 2.2, 2.8, seg=24, rings=16)))
    for i in range(12):
        th = 2.0 * math.pi * i / 12.0
        parts.append((f"CanopyScallop{i}", "shine" if i % 2 == 0 else "tent1",
                      ellipsoid(20.5 * math.cos(th), 20.5 * math.sin(th), 51.5, 3.2, 3.2, 2.8, seg=20, rings=14)))

    # Cute Chibi Carousel Pony around the pole
    parts.append(("PonyTorso", "pony", ellipsoid(0, 1.5, 16.5, 11.5, 13.5, 9.5, seg=64, rings=40)))
    parts.append(("Saddle", "tent1", ellipsoid(0, 1.5, 22.0, 9.5, 7.5, 5.2, seg=40, rings=24)))
    parts.append(("SaddleTrim", "gold", torus(0, 1.5, 21.5, 9.8, 1.0, seg_u=40, seg_v=14)))
    for s in (-1, 1):
        parts.append((f"FrontLeg{'L' if s < 0 else 'R'}", "pony",
                      capsule((s * 5.8, -8.5, 14.5), (s * 5.8, -11.5, 6.0), 2.8, 2.4)))
        parts.append((f"BackLeg{'L' if s < 0 else 'R'}", "pony",
                      capsule((s * 5.8, 10.5, 13.5), (s * 5.8, 11.5, 5.5), 2.8, 2.4)))
        parts.append((f"Hoof{'L' if s < 0 else 'R'}", "gold",
                      ellipsoid(s * 5.8, -11.5, 5.2, 2.6, 2.6, 1.8, seg=24, rings=14)))
    parts.append(("Tail", "mane", tube_curve([(0, 13.5, 16.5), (0, 18.5, 13.5), (0, 19.5, 8.5)], [3.0, 3.6, 2.2], seg=24)))

    HZ = 35.5
    HRX, HRY, HRZ = 15.8, 15.5, 14.2
    parts.append(("Head", "pony", ellipsoid(0, 0, HZ, HRX, HRY, HRZ, seg=80, rings=52)))
    parts.append(("Horn", "gold", rounded_cone(0, -6.0, HZ + 12.5, 2.4, 8.5, r_tip=0.7, rot_x=0.3)))
    for k, (my, mz) in enumerate([(-7.0, HZ + 12.5), (-1.0, HZ + 14.2), (5.5, HZ + 13.2)]):
        parts.append((f"Mane{k}", "mane", ellipsoid(0, my, mz, 3.6, 3.6, 3.4, seg=28, rings=18)))
    for s in (-1, 1):
        parts.append((f"Ear{'L' if s < 0 else 'R'}", "pony",
                      rounded_cone(s * 9.5, 0.5, HZ + 10.0, 3.6, 7.5, r_tip=1.0, rot_y=s * 0.35)))
    add_chibi_eyes(parts, HRX, HRY, HZ, eye_x=5.5, eye_z_off=0.5, eye_rx=2.4, eye_rz=3.1, iris_ck="mane", lash_ck="eye")
    add_blush(parts, HRX, HRY, HZ, cheek_x=9.5, cheek_z_off=-3.0, ck="pink")
    write_3mf(OUT_DIR / f"art_{idx:03d}_{name}.3mf", f"Carousel {name}", colors, parts)


# ---------------------------------------------------------------------------
# 8. Alchemist Cauldron & Potion Rack (071-080)
# ---------------------------------------------------------------------------

def build_cauldron(idx, name, pal):
    colors = {
        "skin":   ("PeachSkin",   "#FFE5D4"),
        "robe":   ("RobePlum",    pal[0]),
        "iron":   ("CauldronIron","#2B2D42"),
        "brew":   ("PotionBrew",  pal[1]),
        "gold":   ("BrassTrim",   pal[2]),
        "bottle": ("GlassBottle", pal[3]),
        "base":   ("StoneBase",   pal[4]),
        "pink":   ("BlushPink",   "#FF8FAB"),
        "eye":    ("InkBlack",    "#1D1D1F"),
        "shine":  ("PureWhite",   "#FFFFFF"),
    }
    parts = []
    add_scalloped_base(parts, 23.5, 3.2, rim_ck="gold", base_ck="base", lobes=14)

    # Bubbling Iron Cauldron in front-right + Potion Bottles on base!
    CX, CY, CZ = 11.5, -10.5, 9.5
    parts.append(("Cauldron", "iron", ellipsoid(CX, CY, CZ, 6.8, 6.8, 5.5, seg=40, rings=24)))
    parts.append(("CauldronRim", "iron", torus(CX, CY, CZ + 4.5, 5.6, 1.0, seg_u=36, seg_v=14)))
    parts.append(("Brew", "brew", ellipsoid(CX, CY, CZ + 4.2, 5.2, 5.2, 1.2, seg=32, rings=16)))
    for bx, by, bz, r in ((CX - 1.5, CY - 1.0, CZ + 5.8, 1.1), (CX + 1.8, CY + 0.5, CZ + 6.5, 0.9), (CX, CY, CZ + 8.2, 1.3)):
        parts.append((f"Bubble_{bx}", "brew", ellipsoid(bx, by, bz, r, r, r, seg=18, rings=12)))

    # Potion bottles on left side of base
    for px, py, ck in ((-14.5, -9.5, "bottle"), (-10.5, -13.0, "brew")):
        parts.append((f"Bot_{px}", ck, ellipsoid(px, py, 5.8, 2.4, 2.4, 2.8, seg=24, rings=16)))
        parts.append((f"BotNeck_{px}", "gold", capsule((px, py, 8.0), (px, py, 10.2), 0.9, 1.0)))

    # Alchemist Figure with Ladle + Witch Hat
    parts.append(("Robe", "robe", rounded_cone(-1.5, 1.5, 3.2, 13.0, 21.5, r_tip=6.8, seg=64)))
    parts.append(("Belt", "gold", torus(-1.5, 1.5, 14.5, 10.8, 1.4, seg_u=48, seg_v=16)))
    parts.append(("Ladle", "gold", capsule((6.5, -4.5, 18.0), (CX, CY, CZ + 3.5), 0.7, 0.6)))
    for s in (-1, 1):
        parts.append((f"Arm{'L' if s < 0 else 'R'}", "robe",
                      capsule((-1.5 + s * 8.5, 0.5, 20.5), (-1.5 + s * 10.0, -5.5, 16.0), 3.0, 2.6)))

    HZ = 36.8
    HRX, HRY, HRZ = 16.8, 15.8, 15.0
    parts.append(("Head", "skin", ellipsoid(-1.5, 1.5, HZ, HRX, HRY, HRZ, seg=80, rings=52)))
    parts.append(("HatBrim", "robe", ellipsoid(-1.5, 1.5, HZ + 12.2, 22.0, 21.0, 2.0, seg=64, rings=20, rot_x=0.08)))
    parts.append(("HatBand", "gold", torus(-1.5, 1.5, HZ + 13.8, 12.0, 1.5, seg_u=48, seg_v=16, rot_x=0.08)))
    parts.append(("HatCone", "robe", rounded_cone(-1.5, 2.0, HZ + 13.5, 12.2, 18.5, r_tip=1.6, seg=48, rot_x=0.18)))
    add_chibi_eyes(parts, HRX, HRY, HZ, eye_x=5.8, eye_z_off=0.5, eye_rx=2.4, eye_rz=3.2, iris_ck="brew", lash_ck="eye")
    add_blush(parts, HRX, HRY, HZ, cheek_x=10.0, cheek_z_off=-3.2, ck="pink")
    write_3mf(OUT_DIR / f"art_{idx:03d}_{name}.3mf", f"Alchemist {name}", colors, parts)


# ---------------------------------------------------------------------------
# 9. Cyberpunk Neon Arch & Holo-Screens (081-090)
# ---------------------------------------------------------------------------

def build_cyberpunk(idx, name, pal):
    colors = {
        "suit":   ("CyberSuit",   pal[0]),
        "neon1":  ("NeonCyan",    pal[1]),
        "neon2":  ("NeonPink",    pal[2]),
        "frame":  ("MetalDark",   pal[3]),
        "base":   ("GridBase",    pal[4]),
        "shine":  ("PureWhite",   "#FFFFFF"),
    }
    parts = []
    parts.append(("BaseBot", "neon1", disc_base(23.5, 2.0, 0.7, seg=6)))
    parts.append(("BaseTop", "base", disc_base(21.2, 3.4, 0.7, seg=6)))

    # Neon Cyber-Arch + Twin Holo-Screens behind the figure!
    parts.append(("NeonArch", "neon2", torus(0, 10.5, 28.0, 22.0, 1.8, seg_u=64, seg_v=16, rot_x=math.pi / 2, arc=math.pi)))
    for s in (-1, 1):
        parts.append((f"Tower{'L' if s < 0 else 'R'}", "frame",
                      capsule((s * 22.0, 10.5, 3.4), (s * 22.0, 10.5, 30.0), 2.4, 2.0, seg=8)))
        parts.append((f"Holo{'L' if s < 0 else 'R'}", "neon1",
                      ellipsoid(s * 16.5, -2.5, 26.0, 5.2, 0.8, 3.6, seg=24, rings=14, rot_z=s * 0.45)))

    # Cyber Hoodie & Visor Figure
    parts.append(("Jacket", "suit", ellipsoid(0, -1.0, 15.0, 12.8, 11.8, 12.2, seg=72, rings=48)))
    parts.append(("Collar", "neon1", torus(0, -1.0, 24.5, 10.2, 2.0, seg_u=48, seg_v=18)))
    for s in (-1, 1):
        parts.append((f"Boot{'L' if s < 0 else 'R'}", "frame",
                      ellipsoid(s * 6.5, -6.5, 5.5, 4.2, 5.5, 3.0, seg=32, rings=20)))
        parts.append((f"Arm{'L' if s < 0 else 'R'}", "suit",
                      capsule((s * 11.2, -2.0, 19.0), (s * 11.5, -8.5, 14.0), 3.4, 3.0)))

    HZ = 37.5
    parts.append(("Head", "suit", ellipsoid(0, -1.0, HZ, 17.5, 16.5, 15.2, seg=80, rings=52)))
    parts.append(("CyberVisor", "frame", ellipsoid(0, -11.5, HZ + 0.5, 14.5, 6.2, 5.2, seg=48, rings=24)))
    parts.append(("VisorLine", "neon1", ellipsoid(0, -16.8, HZ + 0.5, 10.5, 1.5, 1.4, seg=32, rings=14)))
    for s in (-1, 1):
        parts.append((f"CyberEar{'L' if s < 0 else 'R'}", "neon2",
                      rounded_cone(s * 13.5, -1.0, HZ + 11.0, 3.6, 9.5, r_tip=0.8, rot_y=s * 0.35)))
    write_3mf(OUT_DIR / f"art_{idx:03d}_{name}.3mf", f"Cyberpunk {name}", colors, parts)


# ---------------------------------------------------------------------------
# 10. Winter Christmas Tree & Gift Village (091-100)
# ---------------------------------------------------------------------------

def build_winter(idx, name, pal):
    colors = {
        "skin":   ("PeachSkin",   "#FFE5D4"),
        "coat":   ("WinterCoat",  pal[0]),
        "tree":   ("PineGreen",   pal[1]),
        "gift":   ("GiftRed",     pal[2]),
        "gold":   ("StarGold",    pal[3]),
        "snow":   ("SnowBase",    pal[4]),
        "pink":   ("CheekPink",   "#FF8FAB"),
        "eye":    ("InkBlack",    "#1D1D1F"),
        "shine":  ("PureWhite",   "#FFFFFF"),
    }
    parts = []
    add_scalloped_base(parts, 23.5, 3.2, rim_ck="shine", base_ck="snow", lobes=16)

    # 3-Tier Decorated Pine Tree behind the figure!
    TX, TY = -8.5, 11.5
    parts.append(("TreeTrunk", "coat", capsule((TX, TY, 3.2), (TX, TY, 14.0), 2.5, 2.2, seg=24)))
    for tz, r_tree, h_tree in ((12.0, 11.5, 14.0), (22.0, 9.5, 13.0), (31.0, 7.2, 12.0)):
        parts.append((f"Pine_{tz}", "tree", rounded_cone(TX, TY, tz, r_tree, h_tree, r_tip=1.5, seg=32)))
    add_star(parts, TX, TY, 44.5, r_outer=3.5, r_inner=1.5, thick=1.0, ck="gold", prefix="TreeStar")
    for ox, oy, oz, ck in ((TX - 5.5, TY - 5.5, 16.5, "gift"), (TX + 4.5, TY - 5.0, 25.5, "gold"), (TX - 3.0, TY - 4.0, 34.0, "gift")):
        parts.append((f"Orn_{oz}", ck, ellipsoid(ox, oy, oz, 1.5, 1.5, 1.5, seg=18, rings=12)))

    # Mini Snowman on right side of base
    SX, SY = 14.5, -8.5
    parts.append(("SnowBot", "shine", ellipsoid(SX, SY, 6.2, 3.6, 3.6, 3.2, seg=24, rings=16)))
    parts.append(("SnowTop", "shine", ellipsoid(SX, SY, 10.8, 2.6, 2.6, 2.5, seg=24, rings=16)))
    parts.append(("SnowHat", "gift", rounded_cone(SX, SY, 12.8, 2.2, 3.5, r_tip=1.2, seg=20)))

    # Winter Coat Chibi holding a Wrapped Gift Box!
    parts.append(("Coat", "coat", rounded_cone(0, 0, 3.2, 12.5, 20.5, r_tip=6.8, seg=64)))
    parts.append(("FurTrim", "shine", torus(0, 0, 4.2, 12.2, 1.6, seg_u=48, seg_v=16)))
    parts.append(("Scarf", "gift", torus(0, 0, 23.5, 8.8, 1.8, seg_u=48, seg_v=18)))
    for s in (-1, 1):
        parts.append((f"Arm{'L' if s < 0 else 'R'}", "coat",
                      capsule((s * 8.5, -1.0, 19.5), (s * 4.5, -10.5, 15.5), 3.0, 2.6)))
    # Gift Box
    parts.append(("GiftBox", "gift", ellipsoid(0, -12.2, 15.5, 4.5, 4.5, 4.2, seg=6, rings=8)))
    add_bow(parts, 0, -12.2, 20.0, scale=0.8, ck="gold", prefix="GiftBow")

    HZ = 35.5
    HRX, HRY, HRZ = 16.5, 15.5, 14.5
    parts.append(("Head", "skin", ellipsoid(0, 0, HZ, HRX, HRY, HRZ, seg=80, rings=52)))
    parts.append(("HatRim", "shine", torus(0, 0, HZ + 10.5, 12.2, 2.4, seg_u=48, seg_v=18)))
    parts.append(("HatCone", "gift", rounded_cone(0, 0.5, HZ + 11.5, 11.8, 16.5, r_tip=2.0, rot_x=0.32)))
    parts.append(("HatPom", "shine", ellipsoid(0, 6.0, HZ + 26.5, 3.2, 3.2, 3.2, seg=24, rings=16)))
    add_chibi_eyes(parts, HRX, HRY, HZ, eye_x=5.6, eye_z_off=0.5, eye_rx=2.4, eye_rz=3.2, lash_ck="eye")
    add_blush(parts, HRX, HRY, HZ, cheek_x=9.8, cheek_z_off=-3.2, ck="pink")
    write_3mf(OUT_DIR / f"art_{idx:03d}_{name}.3mf", f"Winter {name}", colors, parts)


# ---------------------------------------------------------------------------
# 50 Unique Palettes (10 per style)
# ---------------------------------------------------------------------------

PAGODA_PALS = [
    ("jade_emperor",    ("#2A9D8F", "#2B2D42", "#D62828", "#FFD166", "#B8C0CC")),
    ("crimson_palace",  ("#D62828", "#1D2D44", "#B5172E", "#FFB703", "#EDE0D4")),
    ("gold_dynasty",    ("#FFB703", "#9E2A2B", "#D62828", "#FFD166", "#E9D8FD")),
    ("indigo_temple",   ("#1D3557", "#2B2D42", "#E63946", "#FFD166", "#CED4DA")),
    ("sakura_pagoda",   ("#FFAFCC", "#3D405B", "#E63946", "#FFD166", "#FFE5EC")),
    ("emerald_dragon",  ("#40916C", "#1B4332", "#9E2A2B", "#FFB703", "#D8F3DC")),
    ("amber_pavilion",  ("#F77F00", "#5C3D2E", "#D62828", "#FFD166", "#FFE5A3")),
    ("plum_shrine",     ("#7209B7", "#2B2D42", "#E63946", "#FFD166", "#E2D4F0")),
    ("ivory_monastery", ("#F8F9FA", "#457B9D", "#D62828", "#FFB703", "#B8C0CC")),
    ("obsidian_tower",  ("#212529", "#343A40", "#D62828", "#FFD166", "#8D99AE")),
]

CAROUSEL_PALS = [
    ("pastel_circus",   ("#FFFDF9", "#FFAFCC", "#E63946", "#FFD166", "#FFE5EC")),
    ("sky_fairground",  ("#FFFDF9", "#4CC9F0", "#3A86FF", "#FFD166", "#CAF0F8")),
    ("mint_carnival",   ("#FFFDF9", "#80ED99", "#2A9D8F", "#FFB703", "#D8F3DC")),
    ("lavender_dream",  ("#FFFDF9", "#C77DFF", "#7209B7", "#FFD166", "#E9D8FD")),
    ("royal_vintage",   ("#FFF3B0", "#E63946", "#1D3557", "#FFD166", "#EDE0D4")),
    ("peach_parade",    ("#FFFDF9", "#FFB5A7", "#FB5607", "#FFD166", "#FFE1C6")),
    ("berry_merry",     ("#FFE5EC", "#FF70A6", "#D90429", "#FFD166", "#FFD6E0")),
    ("gold_victorian",  ("#FFF8EE", "#DDA15E", "#9E2A2B", "#FFB703", "#FFE5A3")),
    ("midnight_gala",   ("#E9ECEF", "#48CAE4", "#2B2D42", "#FFD166", "#B8C0CC")),
    ("sunshine_pony",   ("#FFF3B0", "#FF9F1C", "#FB5607", "#FFD166", "#FFF3B0")),
]

CAULDRON_PALS = [
    ("emerald_brew",    ("#3D2C6D", "#06D6A0", "#FFD166", "#48CAE4", "#B8C0CC")),
    ("crimson_elixir",  ("#2B2D42", "#FF006E", "#FFB703", "#4CC9F0", "#8D99AE")),
    ("cyber_potion",    ("#1D2D44", "#48CAE4", "#FFD166", "#FF70A6", "#CED4DA")),
    ("amber_alchemy",   ("#4A2C5A", "#FFB703", "#DDA15E", "#06D6A0", "#EDE0D4")),
    ("lavender_tonic",  ("#212529", "#C77DFF", "#FFD166", "#48CAE4", "#E2D4F0")),
    ("forest_remedy",   ("#1B4332", "#80ED99", "#FFB703", "#FF8FAB", "#D8F3DC")),
    ("ruby_transmute",  ("#583101", "#E63946", "#FFD166", "#4CC9F0", "#FFE5A3")),
    ("frost_essence",   ("#1D3557", "#90E0EF", "#FFFFFF", "#FF70A6", "#CAF0F8")),
    ("sunset_serum",    ("#3D2C6D", "#FB5607", "#FFD166", "#48CAE4", "#FFE1C6")),
    ("obsidian_hex",    ("#212529", "#7209B7", "#FFD166", "#06D6A0", "#6C757D")),
]

CYBER_PALS = [
    ("neon_tokyo",      ("#2B2D42", "#48CAE4", "#FF006E", "#212529", "#3A0CA3")),
    ("synth_wave",      ("#3D2C6D", "#FF70A6", "#FFD166", "#2B2D42", "#1D2D44")),
    ("matrix_grid",     ("#212529", "#06D6A0", "#4CC9F0", "#343A40", "#1B4332")),
    ("plasma_orange",   ("#2B2D42", "#FB5607", "#48CAE4", "#212529", "#3D2C6D")),
    ("holo_white",      ("#F8F9FA", "#4CC9F0", "#FF70A6", "#495057", "#2B2D42")),
    ("cyber_gold",      ("#212529", "#FFD166", "#FF006E", "#343A40", "#1D2D44")),
    ("violet_core",     ("#1D2D44", "#C77DFF", "#06D6A0", "#212529", "#3A0CA3")),
    ("crimson_net",     ("#212529", "#E63946", "#48CAE4", "#343A40", "#2B2D42")),
    ("arctic_hacker",   ("#E9ECEF", "#00B4D8", "#7209B7", "#2B2D42", "#B8C0CC")),
    ("midnight_runner", ("#1D3557", "#4CC9F0", "#FB5607", "#212529", "#2B2D42")),
]

WINTER_PALS = [
    ("classic_xmas",    ("#D62828", "#2D6A4F", "#E63946", "#FFD166", "#CAF0F8")),
    ("frost_blue",      ("#457B9D", "#40916C", "#E63946", "#FFD166", "#D6EEFF")),
    ("pastel_holiday",  ("#FFAFCC", "#52B788", "#FF758F", "#FFD166", "#FFE5EC")),
    ("nordic_pine",     ("#1D3557", "#1B4332", "#D62828", "#FFB703", "#E9ECEF")),
    ("gingerbread",     ("#B5651D", "#2D6A4F", "#E63946", "#FFD166", "#FFE5EC")),
    ("velvet_santa",    ("#9E2A2B", "#40916C", "#D62828", "#FFD166", "#CAF0F8")),
    ("mint_winter",     ("#2A9D8F", "#1B4332", "#FF758F", "#FFD166", "#D8F3DC")),
    ("gold_eve",        ("#FFB703", "#2D6A4F", "#E63946", "#FFD166", "#FFF3B0")),
    ("lavender_snow",   ("#7209B7", "#40916C", "#FF70A6", "#FFD166", "#E9D8FD")),
    ("cocoa_scarf",     ("#6F4E37", "#2D6A4F", "#E63946", "#FFD166", "#EDE0D4")),
]


def main():
    idx = 51
    for name, pal in PAGODA_PALS:
        build_pagoda(idx, name, pal); idx += 1
    for name, pal in CAROUSEL_PALS:
        build_carousel(idx, name, pal); idx += 1
    for name, pal in CAULDRON_PALS:
        build_cauldron(idx, name, pal); idx += 1
    for name, pal in CYBER_PALS:
        build_cyberpunk(idx, name, pal); idx += 1
    for name, pal in WINTER_PALS:
        build_winter(idx, name, pal); idx += 1


if __name__ == "__main__":
    main()
