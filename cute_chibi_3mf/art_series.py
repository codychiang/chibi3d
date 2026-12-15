"""5 Ultra-Intricate New Miniature Diorama & Fantasy Figurine Styles (art_001 to art_050):
1. Japanese Torii Shrine Spirit (001-010)
2. Crescent Moon Botanical Terrarium Sprite (011-020)
3. Celestial Astrolabe Angel (021-030)
4. Kabuto Samurai Shogun (031-040)
5. Deep-Sea Coral & Jellyfish Princess (041-050)
"""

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


# ---------------------------------------------------------------------------
# 1. Japanese Torii Shrine Spirit (001-010)
# ---------------------------------------------------------------------------

def build_shrine(idx, name, pal):
    colors = {
        "skin":   ("PeachSkin",   "#FFE5D4"),
        "kimono": ("KimonoCol",   pal[0]),
        "obi":    ("ObiAccent",   pal[1]),
        "torii":  ("ToriiVermil", pal[2]),
        "gold":   ("ShrineGold",  pal[3]),
        "stone":  ("StoneGray",   pal[4]),
        "hair":   ("HairDark",    "#2B2D42"),
        "pink":   ("SakuraPink",  "#FF8FAB"),
        "eye":    ("InkBlack",    "#1D1D1F"),
        "shine":  ("PureWhite",   "#FFFFFF"),
    }
    parts = []
    # Stepped Stone Shrine Pedestal
    parts.append(("BaseBot", "stone", disc_base(24.0, 2.2, 0.7, seg=8)))
    parts.append(("BaseTop", "stone", disc_base(21.5, 3.8, 0.7, seg=8)))
    add_flower(parts, -14.5, -11.5, 4.6, petal_ck="pink", center_ck="gold", scale=0.85, prefix="Sak1", rot_x=0.8)
    add_flower(parts, 14.5, -11.5, 4.6, petal_ck="pink", center_ck="gold", scale=0.8, prefix="Sak2", rot_x=0.8)

    # Miniature Torii Gate framing the figure from behind!
    for s in (-1, 1):
        parts.append((f"ToriiPillar{'L' if s < 0 else 'R'}", "torii",
                      capsule((s * 16.5, 11.5, 3.8), (s * 15.5, 11.5, 56.0), 2.1, 1.9, seg=28)))
        parts.append((f"ToriiBase{'L' if s < 0 else 'R'}", "hair",
                      capsule((s * 16.5, 11.5, 3.8), (s * 16.5, 11.5, 7.5), 2.6, 2.5, seg=24)))
    parts.append(("ToriiNuki", "torii", capsule((-20.0, 11.5, 48.0), (20.0, 11.5, 48.0), 1.4, 1.4)))
    parts.append(("ToriiKasagi", "torii", capsule((-23.5, 11.5, 56.5), (23.5, 11.5, 56.5), 2.0, 2.0)))
    parts.append(("ToriiTop", "hair", capsule((-24.5, 11.5, 58.2), (24.5, 11.5, 58.2), 1.3, 1.3)))
    parts.append(("ToriiPlaque", "gold", ellipsoid(0, 11.0, 52.5, 2.6, 1.2, 3.8, seg=20, rings=12)))

    # Layered Kimono + Hakama + Obi Sash + Back Bow
    parts.append(("Hakama", "kimono", rounded_cone(0, -1.0, 3.8, 13.5, 21.5, r_tip=7.2, seg=64)))
    parts.append(("Obi", "obi", torus(0, -1.0, 15.5, 11.2, 2.1, seg_u=56, seg_v=20)))
    add_bow(parts, 0, -11.5, 16.0, scale=0.95, ck="gold", prefix="ObiFrontBow")
    parts.append(("Collar", "shine", torus(0, -1.0, 24.5, 8.6, 1.5, seg_u=48, seg_v=18)))
    for s in (-1, 1):
        parts.append((f"Sleeve{'L' if s < 0 else 'R'}", "kimono",
                      ellipsoid(s * 10.5, -2.5, 18.0, 3.6, 5.2, 6.8, seg=32, rings=20, rot_y=s * 0.25)))
        parts.append((f"Sandal{'L' if s < 0 else 'R'}", "torii",
                      ellipsoid(s * 5.8, -7.2, 4.8, 3.4, 4.8, 1.8, seg=28, rings=16)))

    # Handheld Paper Lantern on golden rod
    parts.append(("LanternRod", "gold", capsule((11.5, -7.5, 17.0), (14.5, -13.5, 29.5), 0.75, 0.7)))
    parts.append(("LanternBody", "obi", ellipsoid(14.5, -13.5, 24.5, 3.2, 3.2, 4.0, seg=32, rings=20)))
    parts.append(("LanternCapT", "hair", ellipsoid(14.5, -13.5, 28.2, 2.2, 2.2, 0.9, seg=24, rings=12)))
    parts.append(("LanternCapB", "hair", ellipsoid(14.5, -13.5, 20.8, 2.2, 2.2, 0.9, seg=24, rings=12)))

    # Head + Bob Hair + Side-tilted Kitsune Fox Mask!
    HZ = 37.0
    HRX, HRY, HRZ = 17.2, 16.0, 15.2
    parts.append(("Head", "skin", ellipsoid(0, -1.0, HZ, HRX, HRY, HRZ, seg=80, rings=52)))
    parts.append(("HairBack", "hair", ellipsoid(0, 1.8, HZ + 1.5, 18.2, 15.8, 16.0, seg=60, rings=40)))
    for s in (-1, 1):
        parts.append((f"SideH{'L' if s < 0 else 'R'}", "hair",
                      capsule((s * 14.8, -3.5, HZ + 5.0), (s * 14.5, -5.0, HZ - 10.5), 4.2, 3.0)))
        parts.append((f"Bangs{'L' if s < 0 else 'R'}", "hair",
                      ellipsoid(s * 5.8, -13.5, HZ + 8.8, 6.5, 3.8, 4.2, seg=28, rings=20, rot_z=s * -0.22)))

    # Kitsune Mask tilted on upper-left of head
    MX, MY, MZ = -9.5, -8.5, HZ + 12.5
    parts.append(("FoxMask", "shine", ellipsoid(MX, MY, MZ, 6.5, 3.2, 6.2, seg=36, rings=24, rot_z=0.5, rot_x=-0.4)))
    for s in (-1, 1):
        parts.append((f"MaskEar{s}", "torii",
                      rounded_cone(MX + s * 3.5, MY - 0.5, MZ + 5.2, 2.0, 4.5, r_tip=0.6, rot_y=s * 0.2)))

    add_chibi_eyes(parts, HRX, HRY, HZ, eye_x=6.0, eye_z_off=0.5, eye_rx=2.5, eye_rz=3.4, iris_ck="torii", lash_ck="eye")
    add_blush(parts, HRX, HRY, HZ, cheek_x=10.5, cheek_z_off=-3.4, ck="pink")
    write_3mf(OUT_DIR / f"art_{idx:03d}_{name}.3mf", f"Shrine {name}", colors, parts)


# ---------------------------------------------------------------------------
# 2. Crescent Moon Botanical Terrarium Sprite (011-020)
# ---------------------------------------------------------------------------

def build_terrarium(idx, name, pal):
    colors = {
        "skin":   ("SpriteSkin",  "#FFE5D4"),
        "cloak":  ("ForestCloak", pal[0]),
        "moon":   ("CrescentGold",pal[1]),
        "mush":   ("MushCap",     pal[2]),
        "glow":   ("OrbGlow",     pal[3]),
        "base":   ("WoodBase",    pal[4]),
        "pink":   ("BlushPink",   "#FF8FAB"),
        "eye":    ("InkBlack",    "#1D1D1F"),
        "shine":  ("PureWhite",   "#FFFFFF"),
    }
    parts = []
    add_scalloped_base(parts, 23.5, 3.2, rim_ck="moon", base_ck="base", lobes=14)
    # Mushrooms & Crystals on base
    for mx, my, sc in ((-15.5, -8.5, 1.1), (15.0, -9.5, 0.9)):
        parts.append((f"MStem{mx}", "shine", capsule((mx, my, 3.2), (mx, my, 7.2 * sc), 1.2 * sc, 1.0 * sc)))
        parts.append((f"MCap{mx}", "mush", ellipsoid(mx, my, 7.5 * sc, 3.2 * sc, 3.2 * sc, 1.8 * sc, seg=24, rings=14)))

    # Giant Crescent Moon Arch behind the sprite!
    parts.append(("MoonArch", "moon",
                  torus(0, 10.5, 34.0, 24.5, 2.8, seg_u=64, seg_v=20, rot_x=math.pi / 2, rot_z=0.35, arc=math.pi * 1.35)))
    add_star(parts, -18.5, 10.5, 52.0, r_outer=3.5, r_inner=1.5, thick=1.0, ck="glow", prefix="MoonStar1")
    add_star(parts, 18.5, 10.5, 48.0, r_outer=2.8, r_inner=1.2, thick=0.9, ck="glow", prefix="MoonStar2")

    # Hooded Forest Sprite
    parts.append(("Cloak", "cloak", rounded_cone(0, -1.0, 3.2, 13.5, 22.0, r_tip=7.0, seg=64)))
    parts.append(("Collar", "moon", torus(0, -1.0, 23.5, 8.8, 1.6, seg_u=48, seg_v=18)))
    for s in (-1, 1):
        parts.append((f"Arm{'L' if s < 0 else 'R'}", "cloak",
                      capsule((s * 8.5, -1.5, 20.5), (s * 4.5, -12.0, 16.5), 3.2, 2.8)))
    # Glowing Terrarium Orb held in front
    parts.append(("Orb", "glow", ellipsoid(0, -13.5, 17.0, 4.2, 4.2, 4.2, seg=36, rings=24)))
    parts.append(("OrbRing", "moon", torus(0, -13.5, 17.0, 4.8, 0.55, seg_u=36, seg_v=12, rot_x=0.5)))

    HZ = 36.5
    HRX, HRY, HRZ = 16.8, 15.8, 15.0
    parts.append(("Head", "skin", ellipsoid(0, -1.0, HZ, HRX, HRY, HRZ, seg=80, rings=52)))
    parts.append(("Hood", "cloak", ellipsoid(0, 1.5, HZ + 2.5, 18.8, 17.5, 16.8, seg=64, rings=40)))
    parts.append(("HoodPeak", "cloak", rounded_cone(0, 4.5, HZ + 15.5, 8.5, 12.0, r_tip=1.5, rot_x=0.65)))
    add_chibi_eyes(parts, HRX, HRY, HZ, eye_x=5.8, eye_z_off=0.5, eye_rx=2.5, eye_rz=3.3, iris_ck="glow", lash_ck="eye")
    add_blush(parts, HRX, HRY, HZ, cheek_x=10.2, cheek_z_off=-3.2, ck="pink")
    write_3mf(OUT_DIR / f"art_{idx:03d}_{name}.3mf", f"Terrarium {name}", colors, parts)


# ---------------------------------------------------------------------------
# 3. Celestial Astrolabe Angel (021-030)
# ---------------------------------------------------------------------------

def build_astrolabe(idx, name, pal):
    colors = {
        "skin":   ("PeachSkin",   "#FFE5D4"),
        "robe":   ("CelestRobe",  pal[0]),
        "gold":   ("AstroGold",   pal[1]),
        "wing":   ("FeatherTone", pal[2]),
        "gem":    ("StarGem",     pal[3]),
        "base":   ("OrbitBase",   pal[4]),
        "pink":   ("BlushPink",   "#FF8FAB"),
        "eye":    ("InkBlack",    "#1D1D1F"),
        "shine":  ("PureWhite",   "#FFFFFF"),
    }
    parts = []
    parts.append(("BaseBot", "gold", disc_base(23.5, 2.0, 0.7, seg=64)))
    parts.append(("BaseTop", "base", disc_base(21.2, 3.4, 0.7, seg=64)))

    # 3 Intersecting Tilted Orbital Astrolabe Rings!
    parts.append(("Orbit1", "gold", torus(0, 4.0, 32.0, 26.0, 1.1, seg_u=72, seg_v=14, rot_x=1.25, rot_y=0.35)))
    parts.append(("Orbit2", "gold", torus(0, 4.0, 32.0, 23.0, 1.0, seg_u=72, seg_v=14, rot_x=1.25, rot_y=-0.45)))
    parts.append(("Orbit3", "gem",  torus(0, 4.0, 32.0, 20.0, 0.85, seg_u=64, seg_v=14, rot_x=0.35, rot_y=0.2)))
    add_star(parts, -19.5, 4.0, 48.0, r_outer=3.2, r_inner=1.4, thick=1.0, ck="gold", prefix="OrbStar1")
    add_star(parts, 19.5, 4.0, 46.0, r_outer=2.8, r_inner=1.2, thick=0.9, ck="gem", prefix="OrbStar2")

    # Celestial Robe + Multi-layered Feathered Wings
    parts.append(("Robe", "robe", rounded_cone(0, 0, 3.4, 14.0, 22.0, r_tip=6.8, seg=64)))
    parts.append(("Sash", "gold", torus(0, 0, 16.5, 10.6, 1.4, seg_u=56, seg_v=16)))
    for s in (-1, 1):
        parts.append((f"WingTop{'L' if s < 0 else 'R'}", "wing",
                      ellipsoid(s * 13.5, 8.5, 25.5, 10.5, 2.2, 5.2, seg=36, rings=22, rot_y=s * -0.5, rot_z=s * 0.25)))
        parts.append((f"WingMid{'L' if s < 0 else 'R'}", "wing",
                      ellipsoid(s * 11.5, 8.2, 20.0, 8.2, 2.0, 4.0, seg=32, rings=20, rot_y=s * -0.35, rot_z=s * 0.2)))
        parts.append((f"Arm{'L' if s < 0 else 'R'}", "robe",
                      capsule((s * 8.8, -1.5, 21.0), (s * 11.5, -7.5, 15.5), 3.0, 2.6)))
    parts.append(("StarWand", "gold", capsule((11.5, -7.5, 15.5), (15.5, -12.0, 28.5), 0.85, 0.7)))
    add_star(parts, 15.8, -12.4, 29.8, r_outer=3.5, r_inner=1.5, thick=1.0, ck="gem", prefix="WandStar")

    HZ = 37.5
    HRX, HRY, HRZ = 17.5, 16.2, 15.5
    parts.append(("Head", "skin", ellipsoid(0, 0, HZ, HRX, HRY, HRZ, seg=80, rings=52)))
    parts.append(("Hair", "wing", ellipsoid(0, 2.5, HZ + 1.5, 18.5, 16.0, 16.2, seg=60, rings=40)))
    for s in (-1, 1):
        parts.append((f"Bangs{'L' if s < 0 else 'R'}", "wing",
                      ellipsoid(s * 6.0, -13.2, HZ + 9.0, 6.8, 3.8, 4.2, seg=28, rings=20, rot_z=s * -0.22)))
    parts.append(("Halo", "gold", torus(0, 0, HZ + 19.5, 10.2, 1.4, seg_u=56, seg_v=18)))
    add_chibi_eyes(parts, HRX, HRY, HZ, eye_x=6.2, eye_z_off=0.5, eye_rx=2.5, eye_rz=3.4, iris_ck="gem", lash_ck="eye")
    add_blush(parts, HRX, HRY, HZ, cheek_x=10.5, cheek_z_off=-3.4, ck="pink")
    write_3mf(OUT_DIR / f"art_{idx:03d}_{name}.3mf", f"Astrolabe {name}", colors, parts)


# ---------------------------------------------------------------------------
# 4. Kabuto Samurai Shogun (031-040)
# ---------------------------------------------------------------------------

def build_samurai(idx, name, pal):
    colors = {
        "skin":   ("PeachSkin",   "#FFE5D4"),
        "armor":  ("ArmorLacq",   pal[0]),
        "gold":   ("KabutoGold",  pal[1]),
        "cord":   ("OdoshiCord",  pal[2]),
        "steel":  ("BladeSteel",  pal[3]),
        "base":   ("CastleStone", pal[4]),
        "eye":    ("InkBlack",    "#1D1D1F"),
        "shine":  ("PureWhite",   "#FFFFFF"),
    }
    parts = []
    parts.append(("BaseBot", "gold", disc_base(23.5, 2.0, 0.7, seg=8)))
    parts.append(("BaseTop", "base", disc_base(21.2, 3.4, 0.7, seg=8)))

    # Layered Lamellar Armor + Kusazuri Skirt Plates + Twin Katanas
    parts.append(("Cuirass", "armor", ellipsoid(0, 0.5, 17.5, 13.5, 12.0, 11.5, seg=72, rings=48)))
    for i in range(6):
        th = 2.0 * math.pi * i / 6.0
        parts.append((f"Tasset{i}", "cord",
                      ellipsoid(11.5 * math.cos(th), 11.5 * math.sin(th), 9.5, 4.8, 3.2, 4.5,
                                seg=24, rings=16, rot_z=th + math.pi / 2)))
    parts.append(("ObiBelt", "gold", torus(0, 0.5, 13.5, 13.2, 1.5, seg_u=56, seg_v=18)))
    for s in (-1, 1):
        parts.append((f"Sode{'L' if s < 0 else 'R'}", "cord",
                      ellipsoid(s * 14.5, 0.0, 22.5, 4.2, 5.5, 5.2, seg=28, rings=18, rot_y=s * 0.25)))
        parts.append((f"Boot{'L' if s < 0 else 'R'}", "armor",
                      ellipsoid(s * 6.8, -5.5, 5.2, 4.2, 5.5, 2.8, seg=32, rings=20)))
        parts.append((f"Arm{'L' if s < 0 else 'R'}", "armor",
                      capsule((s * 12.5, -1.0, 20.5), (s * 13.5, -7.5, 14.5), 3.4, 3.0)))

    # Twin Katanas at left waist + Spear/Naginata in right hand
    parts.append(("Katana1", "armor", capsule((-11.5, -6.5, 13.0), (-14.5, 8.5, 18.0), 1.0, 1.0)))
    parts.append(("Katana2", "cord",  capsule((-11.0, -5.5, 11.0), (-13.5, 7.5, 15.5), 0.9, 0.9)))
    parts.append(("SpearPole", "armor", capsule((13.5, -7.5, 4.5), (15.5, -10.5, 46.0), 1.1, 1.1)))
    parts.append(("SpearBlade", "steel", rounded_cone(15.5, -10.5, 46.0, 1.6, 10.5, r_tip=0.4, seg=20)))

    # Head + Kabuto Helmet + Crescent Horn Crest + Neck Guards
    HZ = 37.5
    HRX, HRY, HRZ = 17.5, 16.2, 15.5
    parts.append(("Head", "skin", ellipsoid(0, 0, HZ, HRX, HRY, HRZ, seg=80, rings=52)))
    parts.append(("KabutoDome", "armor", ellipsoid(0, 0, HZ + 6.5, 19.2, 18.2, 12.5, seg=64, rings=36)))
    parts.append(("KabutoRim", "gold", torus(0, -1.0, HZ + 5.5, 18.8, 1.5, seg_u=56, seg_v=16)))
    for s in (-1, 1):
        parts.append((f"Shikoro{'L' if s < 0 else 'R'}", "cord",
                      ellipsoid(s * 16.5, 3.5, HZ - 1.5, 3.2, 7.5, 7.2, seg=28, rings=18, rot_z=s * 0.25)))
        # Crescent Kuwagata Horns
        parts.append((f"Horn{'L' if s < 0 else 'R'}", "gold",
                      tube_curve([(0, -16.5, HZ + 11.5), (s * 8.5, -14.5, HZ + 19.5), (s * 12.5, -11.5, HZ + 27.5)],
                                 [1.6, 1.4, 0.6], seg=22)))
    parts.append(("CrestGem", "cord", ellipsoid(0, -17.5, HZ + 11.5, 2.2, 1.4, 2.6, seg=20, rings=12)))

    add_chibi_eyes(parts, HRX, HRY, HZ, eye_x=6.0, eye_z_off=0.2, eye_rx=2.5, eye_rz=3.2, lash_ck="eye")
    write_3mf(OUT_DIR / f"art_{idx:03d}_{name}.3mf", f"Samurai {name}", colors, parts)


# ---------------------------------------------------------------------------
# 5. Deep-Sea Coral & Jellyfish Princess (041-050)
# ---------------------------------------------------------------------------

def build_jellyfish(idx, name, pal):
    colors = {
        "skin":   ("PearlSkin",   "#FFE5D4"),
        "bell":   ("JellyBell",   pal[0]),
        "frill":  ("FrillGlow",   pal[1]),
        "coral":  ("SeaCoral",    pal[2]),
        "pearl":  ("SeaPearl",    pal[3]),
        "base":   ("OceanBase",   pal[4]),
        "pink":   ("BlushPink",   "#FF8FAB"),
        "eye":    ("InkBlack",    "#1D1D1F"),
        "shine":  ("PureWhite",   "#FFFFFF"),
    }
    parts = []
    add_scalloped_base(parts, 23.5, 3.2, rim_ck="pearl", base_ck="base", lobes=16)

    # Branched Coral Pillars on Base
    for s in (-1, 1):
        parts.append((f"CoralMain{'L' if s < 0 else 'R'}", "coral",
                      capsule((s * 15.5, 4.5, 3.2), (s * 17.5, 5.5, 22.5), 2.2, 1.5)))
        parts.append((f"CoralBr{'L' if s < 0 else 'R'}", "coral",
                      capsule((s * 16.5, 5.0, 12.5), (s * 20.5, 3.5, 19.5), 1.5, 1.0)))
        parts.append((f"Pearl{'L' if s < 0 else 'R'}", "pearl",
                      ellipsoid(s * 12.5, -11.5, 5.2, 2.2, 2.2, 2.2, seg=24, rings=16)))

    # Ruffled Ocean-Gown
    parts.append(("GownBot", "frill", rounded_cone(0, 0, 3.2, 15.5, 13.5, r_tip=8.5, seg=72)))
    parts.append(("GownTop", "bell",  rounded_cone(0, 0, 5.5, 14.0, 19.5, r_tip=6.8, seg=72)))
    parts.append(("ShellBelt", "pearl", torus(0, 0, 16.5, 10.5, 1.4, seg_u=56, seg_v=16)))
    for s in (-1, 1):
        parts.append((f"Arm{'L' if s < 0 else 'R'}", "skin",
                      capsule((s * 8.8, -1.5, 21.0), (s * 11.5, -7.5, 15.5), 2.8, 2.4)))

    # Head + Frilly Jellyfish Bell Hat + Trailing Ribbon Tentacles!
    HZ = 37.5
    HRX, HRY, HRZ = 17.5, 16.2, 15.5
    parts.append(("Head", "skin", ellipsoid(0, 0, HZ, HRX, HRY, HRZ, seg=80, rings=52)))
    parts.append(("Hair", "frill", ellipsoid(0, 2.2, HZ + 1.0, 18.5, 16.0, 16.0, seg=60, rings=40)))
    parts.append(("JellyCap", "bell", ellipsoid(0, 0, HZ + 12.5, 21.5, 20.5, 9.5, seg=72, rings=36)))
    for i in range(12):
        th = 2.0 * math.pi * i / 12.0
        parts.append((f"CapFrill{i}", "frill",
                      ellipsoid(20.5 * math.cos(th), 20.5 * math.sin(th), HZ + 8.5, 3.5, 3.5, 3.5, seg=22, rings=14)))
    for s in (-1, 1):
        parts.append((f"Tentacle{'L' if s < 0 else 'R'}", "bell",
                      tube_curve([(s * 17.5, 3.5, HZ + 7.5), (s * 20.5, 5.5, HZ - 4.5), (s * 18.0, 6.5, HZ - 17.5)],
                                 [2.5, 2.2, 1.4], seg=24)))

    add_chibi_eyes(parts, HRX, HRY, HZ, eye_x=6.2, eye_z_off=0.5, eye_rx=2.5, eye_rz=3.4, iris_ck="bell", lash_ck="eye")
    add_blush(parts, HRX, HRY, HZ, cheek_x=10.5, cheek_z_off=-3.4, ck="pink")
    write_3mf(OUT_DIR / f"art_{idx:03d}_{name}.3mf", f"Jellyfish {name}", colors, parts)


# ---------------------------------------------------------------------------
# 50 Unique Palettes (10 per style)
# ---------------------------------------------------------------------------

SHRINE_PALS = [
    ("crimson_miko",    ("#FFFFFF", "#E63946", "#D62828", "#FFD166", "#B8C0CC")),
    ("sakura_spirit",   ("#FFCAD4", "#FF758F", "#E63946", "#FFD166", "#EDE0D4")),
    ("midnight_kitsune",("#2B2D42", "#FFD166", "#D62828", "#48CAE4", "#8D99AE")),
    ("matcha_maiden",   ("#D8F3DC", "#40916C", "#E63946", "#FFD166", "#B8C0CC")),
    ("lavender_shrine", ("#E2D4F0", "#7209B7", "#D62828", "#FFD166", "#CED4DA")),
    ("golden_inari",    ("#FFF3B0", "#FB5607", "#D62828", "#FFB703", "#EDE0D4")),
    ("azure_kami",      ("#CAF0F8", "#0077B6", "#E63946", "#FFD166", "#B8C0CC")),
    ("autumn_momiji",   ("#FFE1C6", "#D96B27", "#9E2A2B", "#FFD166", "#8D99AE")),
    ("emerald_bamboo",  ("#B7E4C7", "#2D6A4F", "#D62828", "#FFD166", "#CED4DA")),
    ("plum_blossom",    ("#FFC8DD", "#9D4EDD", "#D62828", "#FFD166", "#EDE0D4")),
]

TERRARIUM_PALS = [
    ("emerald_sprite",  ("#2D6A4F", "#FFD166", "#E63946", "#48CAE4", "#8D5524")),
    ("lavender_moon",   ("#5E60CE", "#FFD166", "#FF758F", "#4CC9F0", "#6F4E37")),
    ("sakura_forest",   ("#FF758F", "#FFE066", "#E63946", "#CAF0F8", "#7F5539")),
    ("arctic_aurora",   ("#3A86FF", "#FFFFFF", "#4CC9F0", "#06D6A0", "#495057")),
    ("autumn_acorn",    ("#B5651D", "#FFD166", "#FB5607", "#FFE066", "#583101")),
    ("mint_dew",        ("#40916C", "#FFF3B0", "#FF8FAB", "#80ED99", "#6F4E37")),
    ("twilight_elf",    ("#3D2C6D", "#FFD166", "#9D4EDD", "#48CAE4", "#2B2D42")),
    ("sunflower_grove", ("#606C38", "#FFB703", "#FB5607", "#FFF3B0", "#7F5539")),
    ("rosewood_fey",    ("#9E2A2B", "#FFD166", "#FF758F", "#FFE5EC", "#5C3D2E")),
    ("ocean_cove",      ("#0077B6", "#FFD166", "#FF70A6", "#90E0EF", "#495057")),
]

ASTROLABE_PALS = [
    ("seraph_gold",     ("#FFFFFF", "#FFD166", "#CAF0F8", "#48CAE4", "#E9D8FD")),
    ("astral_violet",   ("#3D2C6D", "#FFD166", "#E2D4F0", "#FF70A6", "#2B2D42")),
    ("solar_archangel", ("#FFF3B0", "#FFB703", "#FFFFFF", "#FB5607", "#FFE5A3")),
    ("nebula_guardian", ("#1D3557", "#FFD166", "#A2D2FF", "#4CC9F0", "#2B2D42")),
    ("rose_celestial",  ("#FFE5EC", "#FFD166", "#FFAFCC", "#FF758F", "#E9D8FD")),
    ("emerald_zodiac",  ("#D8F3DC", "#FFB703", "#80ED99", "#2A9D8F", "#B8C0CC")),
    ("crimson_nova",    ("#9E2A2B", "#FFD166", "#FFE5EC", "#FB5607", "#2B2D42")),
    ("sapphire_star",   ("#CAF0F8", "#FFD166", "#FFFFFF", "#3A86FF", "#BDE0FE")),
    ("obsidian_cosmos", ("#212529", "#FFD166", "#8D99AE", "#4CC9F0", "#3A0CA3")),
    ("peach_dawn",      ("#FFD6A5", "#FFB703", "#FFFDF9", "#FF758F", "#FFE5EC")),
]

SAMURAI_PALS = [
    ("crimson_shogun",  ("#212529", "#FFD166", "#D62828", "#E9ECEF", "#8D99AE")),
    ("azure_daimyo",    ("#1D2D44", "#FFD166", "#3A86FF", "#E9ECEF", "#B8C0CC")),
    ("jade_ronin",      ("#1B4332", "#FFB703", "#52B788", "#FFFFFF", "#8D99AE")),
    ("gold_emperor",    ("#3D2B1F", "#FFD166", "#FFB703", "#E9ECEF", "#EDE0D4")),
    ("sakura_samurai",  ("#3D405B", "#FFD166", "#FF758F", "#FFFFFF", "#CED4DA")),
    ("obsidian_blade",  ("#212529", "#CED4DA", "#7209B7", "#48CAE4", "#495057")),
    ("flame_oni",       ("#2B2D42", "#FFD166", "#FB5607", "#E9ECEF", "#6C757D")),
    ("white_tiger",     ("#F8F9FA", "#FFB703", "#457B9D", "#CED4DA", "#B8C0CC")),
    ("bronze_general",  ("#5C3D2E", "#DDA15E", "#9E2A2B", "#E9ECEF", "#EDE0D4")),
    ("cobalt_kensei",   ("#2B2D42", "#FFD166", "#4CC9F0", "#FFFFFF", "#8D99AE")),
]

JELLYFISH_PALS = [
    ("aqua_moon",       ("#48CAE4", "#CAF0F8", "#FF758F", "#FFFDF9", "#90E0EF")),
    ("sakura_jelly",    ("#FF8FAB", "#FFC8DD", "#FF70A6", "#FFFDF9", "#FFE5EC")),
    ("lavender_sea",    ("#9D4EDD", "#E2D4F0", "#48CAE4", "#FFFDF9", "#D8CCFF")),
    ("coral_princess",  ("#FF758F", "#FFD6E0", "#FB5607", "#FFF3B0", "#CAF0F8")),
    ("mint_lagoon",     ("#06D6A0", "#C7F9CC", "#FF8FAB", "#FFFDF9", "#D8F3DC")),
    ("abyss_biolum",    ("#3A0CA3", "#4CC9F0", "#FF006E", "#FFD166", "#1D2D44")),
    ("peach_nautilus",  ("#FFB5A7", "#FCD5CE", "#E07A5F", "#FFFDF9", "#FFE5EC")),
    ("sky_medusa",      ("#4EA8DE", "#BDE0FE", "#FFD166", "#FFFFFF", "#CAF0F8")),
    ("emerald_reef",    ("#2A9D8F", "#A8DADC", "#E76F51", "#FFF3B0", "#D8F3DC")),
    ("pearl_aurora",    ("#A2D2FF", "#FFAFCC", "#7209B7", "#FFFFFF", "#E9D8FD")),
]


def main():
    idx = 1
    for name, pal in SHRINE_PALS:
        build_shrine(idx, name, pal); idx += 1
    for name, pal in TERRARIUM_PALS:
        build_terrarium(idx, name, pal); idx += 1
    for name, pal in ASTROLABE_PALS:
        build_astrolabe(idx, name, pal); idx += 1
    for name, pal in SAMURAI_PALS:
        build_samurai(idx, name, pal); idx += 1
    for name, pal in JELLYFISH_PALS:
        build_jellyfish(idx, name, pal); idx += 1


if __name__ == "__main__":
    main()
