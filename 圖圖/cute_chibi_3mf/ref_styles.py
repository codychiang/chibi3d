"""Generate 90 high-detail 3MF models matching the 3 uploaded reference styles (30 each):
1. ref_scale_01..30 : 1/7 Anime Scale Figurine (dynamic 1-leg leap, pleated skirt, lantern puff sleeves, flowing hair, tail)
2. ref_nendo_01..30 : Soft Nendoroid Chibi Elf/Mage (squishy cheeks, parted bangs, twin-tails, thick ribbed scarf, 6-button coat)
3. ref_plush_01..30 : Sitting Huggable Plushies (30 distinct creature plush designs sitting flat with V-feet, no hard pedestal)
"""

import math
from pathlib import Path

from chibi_lib import (
    add_blush,
    add_bow,
    add_chibi_eyes,
    add_flower,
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


def spline_tube(ctrl_pts, ctrl_radii, steps_per_seg=8, seg=24, cap_start=True, cap_end=True):
    """Seamless, twist-free smooth Catmull-Rom lofted 3D hair/scarf/limb tube."""
    n = len(ctrl_pts)
    pts, rads = [], []

    def _catmull(p0, p1, p2, p3, t):
        t2, t3 = t * t, t * t * t
        return tuple(
            0.5 * ((2.0 * p1[k]) + (-p0[k] + p2[k]) * t
                   + (2.0 * p0[k] - 5.0 * p1[k] + 4.0 * p2[k] - p3[k]) * t2
                   + (-p0[k] + 3.0 * p1[k] - 3.0 * p2[k] + p3[k]) * t3)
            for k in range(3)
        )

    for idx in range(n - 1):
        p0 = ctrl_pts[max(0, idx - 1)]
        p1 = ctrl_pts[idx]
        p2 = ctrl_pts[idx + 1]
        p3 = ctrl_pts[min(n - 1, idx + 2)]
        r1, r2 = ctrl_radii[idx], ctrl_radii[idx + 1]
        sub = steps_per_seg if idx < n - 2 else steps_per_seg + 1
        for s in range(sub):
            t = s / steps_per_seg
            pts.append(_catmull(p0, p1, p2, p3, t))
            st = t * t * (3.0 - 2.0 * t)
            rads.append(r1 + (r2 - r1) * st)

    # Tangents at each sample point
    m = len(pts)
    tans = []
    for i in range(m):
        pa = pts[max(0, i - 1)]
        pb = pts[min(m - 1, i + 1)]
        dx, dy, dz = pb[0] - pa[0], pb[1] - pa[1], pb[2] - pa[2]
        l = math.sqrt(dx * dx + dy * dy + dz * dz) + 1e-9
        tans.append((dx / l, dy / l, dz / l))

    # Add hemispherical end-caps along start/end tangents
    ring_pts, ring_rads, ring_tans = [], [], []
    if cap_start:
        t0 = tans[0]
        p0, r0 = pts[0], rads[0]
        for c in range(4, 0, -1):
            ang = (math.pi * 0.5) * (c / 4.0)
            ring_pts.append((p0[0] - t0[0] * r0 * math.sin(ang) * 0.6,
                             p0[1] - t0[1] * r0 * math.sin(ang) * 0.6,
                             p0[2] - t0[2] * r0 * math.sin(ang) * 0.6))
            ring_rads.append(max(0.02, r0 * math.cos(ang)))
            ring_tans.append(t0)
    for i in range(m):
        ring_pts.append(pts[i])
        ring_rads.append(max(0.02, rads[i]))
        ring_tans.append(tans[i])
    if cap_end:
        t1 = tans[-1]
        p1, r1 = pts[-1], rads[-1]
        for c in range(1, 5):
            ang = (math.pi * 0.5) * (c / 4.0)
            ring_pts.append((p1[0] + t1[0] * r1 * math.sin(ang) * 0.6,
                             p1[1] + t1[1] * r1 * math.sin(ang) * 0.6,
                             p1[2] + t1[2] * r1 * math.sin(ang) * 0.6))
            ring_rads.append(max(0.02, r1 * math.cos(ang)))
            ring_tans.append(t1)

    # Parallel-transport frame along rings
    t_init = ring_tans[0]
    ref = (1.0, 0.0, 0.0) if abs(t_init[0]) < 0.85 else (0.0, 1.0, 0.0)
    nx = ref[1] * t_init[2] - ref[2] * t_init[1]
    ny = ref[2] * t_init[0] - ref[0] * t_init[2]
    nz = ref[0] * t_init[1] - ref[1] * t_init[0]
    nl = math.sqrt(nx * nx + ny * ny + nz * nz) + 1e-9
    N = (nx / nl, ny / nl, nz / nl)

    verts, tris = [], []
    k_rings = len(ring_pts)
    for i in range(k_rings):
        T = ring_tans[i]
        # Project N perpendicular to T
        dot = N[0] * T[0] + N[1] * T[1] + N[2] * T[2]
        px, py, pz = N[0] - dot * T[0], N[1] - dot * T[1], N[2] - dot * T[2]
        pl = math.sqrt(px * px + py * py + pz * pz) + 1e-9
        N = (px / pl, py / pl, pz / pl)
        B = (T[1] * N[2] - T[2] * N[1], T[2] * N[0] - T[0] * N[2], T[0] * N[1] - T[1] * N[0])
        C = ring_pts[i]
        R = ring_rads[i]
        for j in range(seg):
            th = 2.0 * math.pi * j / seg
            ct, st = math.cos(th), math.sin(th)
            verts.append((
                C[0] + R * (ct * N[0] + st * B[0]),
                C[1] + R * (ct * N[1] + st * B[1]),
                C[2] + R * (ct * N[2] + st * B[2]),
            ))

    for i in range(k_rings - 1):
        for j in range(seg):
            nj = (j + 1) % seg
            a = i * seg + j
            b = i * seg + nj
            c = (i + 1) * seg + j
            d = (i + 1) * seg + nj
            tris.append((a, b, c))
            tris.append((b, d, c))

    # End pole caps
    p_start = len(verts)
    verts.append(ring_pts[0])
    p_end = len(verts)
    verts.append(ring_pts[-1])
    last_off = (k_rings - 1) * seg
    for j in range(seg):
        nj = (j + 1) % seg
        tris.append((p_start, nj, j))
        tris.append((p_end, last_off + j, last_off + nj))
    return verts, tris


# ---------------------------------------------------------------------------
# Style 1: 1/7 Anime Scale Figurine (Image 1)
# ---------------------------------------------------------------------------

def build_scale_figure(idx, name, pal, variant=0):
    """Dynamic 1/7 scale anime girl figure (~85mm tall) on circular display base."""
    colors = {
        "skin":   ("AnimeSkin",   "#FFE6D6"),
        "hair":   ("HairMain",    pal[0]),
        "dress":  ("DressMain",   pal[1]),
        "puff":   ("SleevePuff",  pal[2]),
        "trim":   ("RibbonTrim",  pal[3]),
        "shoe":   ("ShoeAccent",  pal[4]),
        "white":  ("PureWhite",   "#FFFFFF"),
        "base":   ("AcrylicSky",  "#BCE3FA"),
        "pink":   ("BlushPink",   "#FF8FAB"),
        "eye":    ("LashDark",    "#23192D"),
    }
    parts = []

    # 1. Translucent-look two-tone circular display base
    parts.append(("BaseRim", "base", disc_base(23.5, 2.4, 0.5, seg=96)))
    parts.append(("BaseInlay", "white", disc_base(19.5, 2.55, 0.3, seg=72)))

    # 2. Dynamic 1-Leg Jumping/Dancing Pose
    # Standing Right Leg (x = +2.4) with chunky platform Mary-Jane shoe & slouchy ankle sock
    parts.append(("SoleR", "white", ellipsoid(2.4, -2.4, 3.3, 3.0, 4.9, 1.1, seg=36, rings=18)))
    parts.append(("ShoeR", "shoe", ellipsoid(2.4, -2.2, 4.6, 2.8, 4.6, 1.8, seg=36, rings=20)))
    parts.append(("StrapR", "shoe", torus(2.4, -1.2, 5.8, 2.2, 0.45, seg_u=28, seg_v=12, rot_x=0.2)))
    # Slouchy white sock folds
    parts.append(("SockR", "white", capsule((2.4, -0.8, 5.5), (2.2, -0.6, 13.5), 2.25, 2.35, seg=28)))
    for fz in (7.2, 9.2, 11.2):
        parts.append((f"SockFoldR_{fz}", "white", torus(2.3, -0.7, fz, 2.05, 0.5, seg_u=28, seg_v=10)))
    parts.append(("CalfR", "skin", capsule((2.2, -0.6, 13.5), (2.0, -0.4, 23.0), 2.1, 2.45, seg=28)))
    parts.append(("ThighR", "skin", capsule((2.0, -0.4, 23.0), (1.8, 0.0, 34.0), 2.45, 3.0, seg=28)))

    # Lifted/Bent Left Leg (x = -3.4) kicking back playfully + thigh garter
    parts.append(("ThighL", "skin", capsule((-2.8, 0.0, 34.0), (-4.2, -4.8, 23.5), 2.95, 2.4, seg=28)))
    parts.append(("GarterL", "shoe", torus(-3.4, -2.0, 29.5, 2.55, 0.55, seg_u=32, seg_v=12, rot_x=0.4)))
    parts.append(("GarterBuckle", "white", ellipsoid(-3.4, -4.6, 29.5, 0.7, 0.5, 0.8, seg=14, rings=10)))
    parts.append(("KneeL", "skin", ellipsoid(-4.2, -4.8, 23.5, 2.35, 2.35, 2.35, seg=24, rings=16)))
    parts.append(("CalfL", "skin", capsule((-4.2, -4.8, 23.5), (-5.0, 1.8, 18.0), 2.3, 2.05, seg=28)))
    parts.append(("SockL", "white", capsule((-4.8, -0.2, 19.6), (-5.4, 3.8, 16.5), 2.2, 2.1, seg=28)))
    parts.append(("ShoeL", "shoe", ellipsoid(-5.6, 5.2, 15.2, 2.7, 4.3, 1.9, seg=32, rings=18, rot_x=0.75)))
    parts.append(("SoleL", "white", ellipsoid(-5.6, 5.9, 14.2, 2.85, 4.5, 1.0, seg=32, rings=16, rot_x=0.75)))

    # 3. Pleated Flaring A-Line Miniskirt + Underskirt Trim + Belted Bodice
    parts.append(("Underskirt", "trim", rounded_cone(0, 0.2, 31.8, 13.0, 11.5, r_tip=5.8, seg=64)))
    parts.append(("SkirtCore", "dress", rounded_cone(0, 0.2, 33.0, 12.4, 12.2, r_tip=5.4, seg=64)))
    # 16 sculpted 3D pleats around the skirt!
    num_pleats = 16
    for i in range(num_pleats):
        th = 2.0 * math.pi * i / num_pleats
        px0, py0 = 5.4 * math.cos(th), 0.2 + 4.8 * math.sin(th)
        px1, py1 = 12.4 * math.cos(th), 0.2 + 11.6 * math.sin(th)
        parts.append((f"Pleat{i}", "dress", capsule((px0, py0, 44.0), (px1, py1, 33.4), 1.25, 2.0, seg=18)))
    # Hem ribbon line
    parts.append(("SkirtStripe", "trim", torus(0, 0.2, 33.6, 11.8, 0.45, seg_u=64, seg_v=12)))

    # Slender Anime Waist & Bodice + Belt + Collar + Double Ribbon Bow
    parts.append(("Waist", "dress", capsule((0, 0, 43.0), (0, -0.2, 53.5), 5.2, 5.6, seg=40)))
    parts.append(("Belt", "white", torus(0, 0, 44.5, 5.25, 0.75, seg_u=48, seg_v=14)))
    parts.append(("BeltBuckle", "trim", ellipsoid(0, -5.8, 44.5, 1.1, 0.5, 0.9, seg=16, rings=10)))
    for bz in (42.0, 39.2, 36.4):
        parts.append((f"SkirtBtn_{bz}", "trim", ellipsoid(0, -7.2 - (44.0 - bz) * 0.42, bz, 0.45, 0.4, 0.45, seg=12, rings=8)))

    parts.append(("Collar", "white", torus(0, -0.3, 54.2, 4.6, 1.0, seg_u=44, seg_v=14, rot_x=0.12)))
    add_bow(parts, 0, -5.4, 52.5, scale=0.72, ck="trim", prefix="CollarBow")
    for s in (-1, 1):
        parts.append((f"BowTail{'L' if s < 0 else 'R'}", "trim",
                      capsule((s * 0.8, -5.5, 52.0), (s * 2.4, -6.0, 48.2), 0.7, 0.45)))

    # 4. Flaring Open Oversized Jacket + Giant Puffy Lantern Sleeves + Dainty Hands
    for s in (-1, 1):
        # Sleek open cardigan coat panels flaring subtly at the hips
        parts.append((f"JacketFlap{'L' if s < 0 else 'R'}", "white",
                      spline_tube([(s * 4.8, 0.4, 52.0), (s * 6.8, 0.8, 43.5), (s * 9.6, 1.4, 34.5)],
                                  [1.9, 2.5, 2.3], steps_per_seg=8, seg=22)))
        parts.append((f"JacketHem{'L' if s < 0 else 'R'}", "puff",
                      ellipsoid(s * 9.8, 1.4, 33.8, 2.5, 2.6, 1.2, seg=24, rings=14)))
        # Upper white sleeve -> Giant pastel lantern puff sleeve -> Ruffled cuff -> Hand + fingers
        arm_z_end = 55.0 if (variant % 2 == 0 or s < 0) else 58.0
        arm_y_end = -3.5 if s < 0 else -6.0
        parts.append((f"UpperSlv{'L' if s < 0 else 'R'}", "white",
                      capsule((s * 5.0, -0.2, 53.0), (s * 11.8, arm_y_end * 0.5, 53.8), 2.8, 4.0, seg=28)))
        px, py, pz = s * 16.0, arm_y_end * 0.85, arm_z_end
        parts.append((f"LanternPuff{'L' if s < 0 else 'R'}", "puff",
                      ellipsoid(px, py, pz, 5.3, 4.9, 4.9, seg=44, rings=30)))
        add_flower(parts, px + s * 1.2, py - 4.5, pz + 0.8, petal_ck="trim", center_ck="shoe", scale=0.45, prefix=f"SlvFlw{s}")
        parts.append((f"Cuff{'L' if s < 0 else 'R'}", "puff",
                      torus(px + s * 4.5, py - 0.5, pz, 2.1, 0.8, seg_u=28, seg_v=12, rot_y=math.pi / 2)))
        hx, hy, hz = px + s * 6.2, py - 0.8, pz
        parts.append((f"Hand{'L' if s < 0 else 'R'}", "skin", ellipsoid(hx, hy, hz, 1.7, 1.4, 1.3, seg=20, rings=14)))
        for fk, fang in enumerate((-0.35, 0.0, 0.35)):
            parts.append((f"Finger{'L' if s < 0 else 'R'}{fk}", "skin",
                          capsule((hx + s * 0.9, hy, hz), (hx + s * 2.8, hy - 0.8, hz + fang * 2.0), 0.38, 0.24)))

    # 5. Long Curved Cat/Lion Tail with Mascot Charm & Fluffy Brush Tip
    parts.append(("TailCurve", "hair",
                  spline_tube([(0, 4.2, 38.0), (3.5, 8.5, 25.0), (9.5, 6.5, 13.5), (15.0, 2.5, 13.0)],
                              [0.9, 0.8, 0.75, 0.7], steps_per_seg=8, seg=20)))
    parts.append(("TailCharm", "white", ellipsoid(15.2, 2.2, 13.5, 1.8, 1.7, 1.5, seg=20, rings=14)))
    parts.append(("TailBrush", "hair", rounded_cone(15.6, 2.0, 14.6, 2.1, 6.2, r_tip=0.45, seg=24, rot_y=0.15)))

    # 6. Seamless Delicate Anime Head + Silky Spline Hair + Varied Headwear
    parts.append(("Neck", "skin", capsule((0, -0.3, 53.5), (0, -0.4, 58.2), 2.0, 1.9, seg=24)))
    HZ = 64.0
    parts.append(("AnimeHead", "skin", ellipsoid(0, -0.5, HZ, 8.2, 7.7, 8.3, seg=80, rings=56)))

    # Anime Face: Eyes, Winking/Open option, Soft Blush, Cute Small Smile
    for s in (-1, 1):
        ex, ey, ez = s * 3.0, -7.45, HZ - 0.8
        if variant % 3 == 0 and s < 0:
            parts.append(("WinkL", "eye",
                          torus(ex, ey - 0.25, ez - 0.2, 1.35, 0.3, seg_u=24, seg_v=10, rot_x=math.pi / 2, arc=math.pi)))
        else:
            parts.append((f"EyeBack{'L' if s < 0 else 'R'}", "white", ellipsoid(ex, ey, ez, 1.65, 0.85, 1.85, seg=28, rings=18)))
            parts.append((f"Iris{'L' if s < 0 else 'R'}", "shoe", ellipsoid(ex, ey - 0.32, ez - 0.1, 1.25, 0.75, 1.45, seg=24, rings=16)))
            parts.append((f"Pupil{'L' if s < 0 else 'R'}", "eye", ellipsoid(ex, ey - 0.6, ez - 0.1, 0.7, 0.55, 0.85, seg=20, rings=14)))
            parts.append((f"Shine{'L' if s < 0 else 'R'}", "white", ellipsoid(ex + 0.42, ey - 0.88, ez + 0.52, 0.42, 0.35, 0.45, seg=14, rings=10)))
            parts.append((f"Lash{'L' if s < 0 else 'R'}", "eye",
                          spline_tube([(ex - s * 1.2, ey - 0.35, ez + 1.3), (ex, ey - 0.6, ez + 1.65), (ex + s * 1.5, ey - 0.1, ez + 1.0)],
                                      [0.24, 0.34, 0.22], steps_per_seg=5, seg=14)))
        parts.append((f"Blush{'L' if s < 0 else 'R'}", "pink", ellipsoid(s * 4.7, -6.7, HZ - 2.6, 1.15, 0.45, 0.65, seg=18, rings=12)))

    parts.append(("SmileMouth", "pink", ellipsoid(0, -7.65, HZ - 3.6, 0.72, 0.42, 0.55, seg=18, rings=12)))

    # Silky Spline Anime Hair (Crown + Tapered Bangs + Side Locks + Fanning Windblown Strands)
    parts.append(("HairCrown", "hair", ellipsoid(0, 0.5, HZ + 1.6, 8.9, 8.5, 8.0, seg=64, rings=40)))
    for bx in (-3.6, -1.3, 1.3, 3.6):
        parts.append((f"Bang_{bx}", "hair",
                      spline_tube([(bx * 0.55, -5.2, HZ + 6.8), (bx * 0.92, -7.8, HZ + 3.2), (bx, -7.85, HZ - 0.1)],
                                  [1.75, 1.35, 0.28], steps_per_seg=6, seg=18)))
    parts.append(("Pin1", "white", capsule((3.0, -7.9, HZ + 4.2), (4.8, -7.3, HZ + 3.1), 0.22, 0.22)))
    parts.append(("Pin2", "white", capsule((3.0, -7.9, HZ + 3.2), (4.8, -7.3, HZ + 4.3), 0.22, 0.22)))

    for s in (-1, 1):
        parts.append((f"FaceLock{'L' if s < 0 else 'R'}", "hair",
                      spline_tube([(s * 7.2, -2.5, HZ + 3.0), (s * 8.4, -3.0, HZ - 3.8), (s * 7.4, -2.5, HZ - 10.8)],
                                  [1.65, 1.3, 0.3], steps_per_seg=7, seg=18)))
        for k, spread in enumerate((0.6, 1.0, 1.4)):
            parts.append((f"FlowHair{'L' if s < 0 else 'R'}{k}", "hair",
                          spline_tube([(s * 4.2 * spread, 5.2, HZ + 1.5),
                                       (s * 10.0 * spread, 7.0, HZ - 7.0),
                                       (s * 16.0 * spread, 8.2, HZ - 16.0 + k * 2.0)],
                                      [2.6, 1.9, 0.35], steps_per_seg=8, seg=20)))

    # Varied Cute Headwear across the 30 figures!
    hw = variant % 3
    if hw == 0:  # Cat-Ear Beanie Hat (Image 1)
        parts.append(("HatDome", "white", ellipsoid(0, 0.8, HZ + 6.4, 8.7, 8.3, 4.2, seg=52, rings=26, rot_x=-0.12)))
        parts.append(("HatBand", "puff", torus(0, 0.4, HZ + 4.9, 8.5, 0.9, seg_u=52, seg_v=14, rot_x=-0.12)))
        for s in (-1, 1):
            parts.append((f"HatCatEar{'L' if s < 0 else 'R'}", "white",
                          rounded_cone(s * 5.8, 1.2, HZ + 7.6, 2.4, 4.3, r_tip=0.65, rot_y=s * 0.38)))
    elif hw == 1:  # Tilted Artist Beret + Ribbon
        parts.append(("Beret", "puff", ellipsoid(-1.5, 0.6, HZ + 7.2, 9.2, 8.8, 3.4, seg=52, rings=26, rot_y=-0.22)))
        add_bow(parts, 5.8, -3.5, HZ + 6.5, scale=0.6, ck="trim", prefix="HatBow", rot_z=-0.4)
    else:  # Twin Hair Ribbons + Maid Frill Headband
        parts.append(("FrillBand", "white", torus(0, 0.0, HZ + 3.5, 8.8, 0.9, seg_u=48, seg_v=14, rot_x=math.pi / 2, arc=math.pi)))
        for s in (-1, 1):
            add_bow(parts, s * 7.8, 0.5, HZ + 5.8, scale=0.65, ck="trim", prefix=f"TwinBow{s}", rot_z=s * 0.35)

    write_3mf(OUT_DIR / f"ref_scale_{idx:02d}_{name}.3mf", f"Scale {name}", colors, parts)


# ---------------------------------------------------------------------------
# Style 2: Soft Nendoroid Chibi Elf with Thick Scarf & Coat (Image 2)
# ---------------------------------------------------------------------------

def build_nendo_chibi(idx, name, pal, variant=0):
    """2-head-tall squishy Nendoroid-style chibi elf (~54mm tall) standing flat on tiny boots."""
    colors = {
        "skin":  ("SoftSkin",   "#FFE9DC"),
        "hair":  ("HairSilky",  pal[0]),
        "coat":  ("WinterCoat", pal[1]),
        "scarf": ("KnitScarf",  pal[2]),
        "iris":  ("IrisGem",    pal[3]),
        "boot":  ("BootBrown",  pal[4]),
        "gold":  ("BrassBtn",   "#C68B59"),
        "pink":  ("SoftBlush",  "#FFA5AB"),
        "eye":   ("LashInk",    "#1B1924"),
        "shine": ("PureWhite",  "#FFFFFF"),
    }
    parts = []

    # 1. Tiny Flat-Bottomed Boots clearly peeking beneath the coat hem (z = 0..5.2)
    for s in (-1, 1):
        parts.append((f"Boot{'L' if s < 0 else 'R'}", "boot",
                      ellipsoid(s * 4.8, -3.2, 2.5, 3.2, 4.8, 2.6, seg=32, rings=20)))

    # 2. Squat Flared Double-Breasted Winter Coat with 6 Brass Buttons & Sleeves
    parts.append(("CoatBody", "coat", rounded_cone(0, 0, 4.8, 14.0, 20.0, r_tip=10.0, seg=80)))
    for s in (-1, 1):
        parts.append((f"Sleeve{'L' if s < 0 else 'R'}", "coat",
                      capsule((s * 10.6, -0.4, 19.2), (s * 15.0, -1.8, 11.2), 3.2, 3.7, seg=32)))
        parts.append((f"TinyHand{'L' if s < 0 else 'R'}", "skin",
                      ellipsoid(s * 15.6, -2.0, 9.8, 2.0, 2.0, 1.8, seg=22, rings=14)))
        for bz in (17.2, 12.8, 8.4):
            y_coat = -11.3 - (17.2 - bz) * 0.22
            parts.append((f"Btn{'L' if s < 0 else 'R'}_{bz}", "gold",
                          ellipsoid(s * 4.3, y_coat, bz, 0.88, 0.65, 0.88, seg=18, rings=12)))

    # 3. Thick, Plush Double-Wrapped Scarf + Ribbed Fringed Tail on Right
    parts.append(("ScarfBot", "scarf", torus(0, -0.4, 22.2, 11.2, 3.1, seg_u=64, seg_v=24, rot_x=0.06)))
    parts.append(("ScarfTop", "scarf", torus(0, -0.6, 24.8, 10.8, 3.3, seg_u=64, seg_v=24, rot_x=-0.04)))
    parts.append(("ScarfFold", "scarf", ellipsoid(7.8, -10.8, 23.4, 3.5, 3.1, 4.3, seg=32, rings=20, rot_z=-0.2)))
    parts.append(("ScarfTail", "scarf", ellipsoid(12.0, -9.8, 23.6, 3.6, 2.3, 4.5, seg=32, rings=20, rot_z=-0.15)))
    for rz in (20.8, 22.2, 23.6, 25.0, 26.4):
        parts.append((f"ScarfRib_{rz}", "scarf",
                      capsule((13.6, -9.5, rz), (16.2, -8.6, rz + 0.2), 0.68, 0.62, seg=16)))

    # 4. Wide Porcelain-Smooth Chibi Head + Prominent Horizontal Pointed Elf Ears
    HZ = 37.2
    HRX, HRY, HRZ = 17.4, 15.8, 14.6
    parts.append(("Head", "skin", ellipsoid(0, 0, HZ, HRX, HRY, HRZ, seg=96, rings=64)))
    for s in (-1, 1):
        parts.append((f"ElfEar{'L' if s < 0 else 'R'}", "skin",
                      rounded_cone(s * 14.5, -1.5, HZ - 1.2, 3.0, 11.2, r_tip=0.55,
                                   rot_y=s * (math.pi / 2 - 0.08), rot_z=s * -0.15)))
        parts.append((f"EarHollow{'L' if s < 0 else 'R'}", "pink",
                      rounded_cone(s * 15.2, -2.3, HZ - 1.3, 1.6, 8.0, r_tip=0.38,
                                   rot_y=s * (math.pi / 2 - 0.08), rot_z=s * -0.15)))

    # 5. Expressive Layered Anime Eyes + Seamless Upper Lash + Tiny Oval Brows + Blush + Tiny Mouth
    for s in (-1, 1):
        ex, ey, ez = s * 6.2, -14.1, HZ - 1.0
        parts.append((f"EyeWhite{'L' if s < 0 else 'R'}", "shine",
                      ellipsoid(ex, ey, ez, 3.35, 1.6, 3.5, seg=36, rings=24)))
        parts.append((f"IrisOuter{'L' if s < 0 else 'R'}", "eye",
                      ellipsoid(ex, ey - 0.45, ez - 0.1, 2.65, 1.45, 2.85, seg=32, rings=20)))
        parts.append((f"IrisCol{'L' if s < 0 else 'R'}", "iris",
                      ellipsoid(ex, ey - 0.72, ez - 0.15, 2.2, 1.35, 2.4, seg=32, rings=20)))
        parts.append((f"Pupil{'L' if s < 0 else 'R'}", "eye",
                      ellipsoid(ex, ey - 1.0, ez - 0.1, 1.15, 1.15, 1.3, seg=24, rings=16)))
        parts.append((f"CatchBig{'L' if s < 0 else 'R'}", "shine",
                      ellipsoid(ex - s * 0.75, ey - 1.35, ez + 0.85, 0.82, 0.8, 0.88, seg=18, rings=12)))
        parts.append((f"CatchSm{'L' if s < 0 else 'R'}", "shine",
                      ellipsoid(ex + s * 0.7, ey - 1.35, ez - 0.95, 0.45, 0.6, 0.48, seg=14, rings=10)))
        parts.append((f"UpperLash{'L' if s < 0 else 'R'}", "eye",
                      spline_tube([(ex - s * 2.8, ey - 0.6, ez + 1.5),
                                   (ex, ey - 1.05, ez + 3.05),
                                   (ex + s * 3.3, ey - 0.4, ez + 1.1)],
                                  [0.38, 0.68, 0.35], steps_per_seg=6, seg=16)))
        parts.append((f"OvalBrow{'L' if s < 0 else 'R'}", "eye",
                      ellipsoid(s * 4.2, -14.2, HZ + 5.0, 1.3, 0.7, 0.55, seg=18, rings=12, rot_z=s * 0.18)))
        parts.append((f"CheekBlush{'L' if s < 0 else 'R'}", "pink",
                      ellipsoid(s * 9.8, -12.8, HZ - 4.2, 2.6, 1.1, 1.4, seg=24, rings=14)))

    parts.append(("TinyMouth", "pink", capsule((-0.7, -15.65, HZ - 5.2), (0.7, -15.65, HZ - 5.2), 0.32, 0.32)))

    # 6. Seamless Silky Center-Parted Sweeping Bangs + Side Frames + High Voluminous Twin-Tails
    parts.append(("HairBack", "hair", ellipsoid(0, 1.6, HZ + 1.4, 18.2, 15.8, 15.4, seg=72, rings=48)))
    for s in (-1, 1):
        parts.append((f"FrontCurtain{'L' if s < 0 else 'R'}", "hair",
                      spline_tube([(s * 0.4, -10.2, HZ + 13.0),
                                   (s * 5.8, -13.6, HZ + 8.8),
                                   (s * 11.4, -12.2, HZ + 2.5),
                                   (s * 13.0, -9.8, HZ - 5.8)],
                                  [3.8, 4.0, 2.9, 0.7], steps_per_seg=8, seg=24)))
        parts.append((f"SideFrame{'L' if s < 0 else 'R'}", "hair",
                      spline_tube([(s * 12.2, -5.2, HZ + 8.5),
                                   (s * 15.0, -6.5, HZ + 0.5),
                                   (s * 13.0, -7.2, HZ - 8.8)],
                                  [3.0, 2.5, 0.65], steps_per_seg=7, seg=22)))
        parts.append((f"TwinTail{'L' if s < 0 else 'R'}", "hair",
                      spline_tube([(s * 11.5, 2.2, HZ + 11.5),
                                   (s * 17.5, 3.8, HZ + 7.5),
                                   (s * 18.4, 5.0, HZ - 6.5),
                                   (s * 16.5, 5.5, HZ - 23.5)],
                                  [4.0, 5.4, 4.8, 1.1], steps_per_seg=8, seg=26)))

    write_3mf(OUT_DIR / f"ref_nendo_{idx:02d}_{name}.3mf", f"Nendo {name}", colors, parts)


# ---------------------------------------------------------------------------
# Style 3: Sitting Huggable Creature Plushies (Image 3)
# ---------------------------------------------------------------------------

def build_plushie(idx, name, sp, pal):
    """Soft sitting plushie (~46mm tall) resting flat on its chubby plush bottom & V-feet (no pedestal)."""
    colors = {
        "main":  ("PlushMain",  pal[0]),
        "sub":   ("PlushSub",   pal[1]),
        "acc":   ("PlushAcc",   pal[2]),
        "dark":  ("PlushDark",  pal[3]),
        "eye":   ("InkBlack",   "#1D1D1F"),
        "shine": ("PureWhite",  "#FFFFFF"),
        "pink":  ("CheekPink",  "#FF8FAB"),
    }
    parts = []

    # Plump pear-shaped sitting plush body sitting directly at z=0
    parts.append(("PlushBody", "main", ellipsoid(0, 1.0, 12.2, 14.2, 13.2, 12.8, seg=80, rings=52)))

    # Tilted-up V-shaped sitting plush feet in front (iconic plushie sitting pose!)
    for s in (-1, 1):
        foot_ck = "sub" if sp in ("psyduck", "bear", "panda", "bunny", "lop") else "acc"
        parts.append((f"PlushFoot{'L' if s < 0 else 'R'}", foot_ck,
                      ellipsoid(s * 7.6, -10.2, 4.8, 3.8, 5.8, 4.8, seg=36, rings=24, rot_x=-0.55, rot_z=s * 0.35)))

    HZ = 30.5
    HRX, HRY, HRZ = 16.0, 15.0, 14.2
    parts.append(("PlushHead", "main", ellipsoid(0, 0, HZ, HRX, HRY, HRZ, seg=88, rings=56)))

    if sp == "psyduck":
        # Iconic headache-pose yellow duck plush! Arms curved up holding head, wide cream bill, vacant white eyes!
        for s in (-1, 1):
            parts.append((f"HeadacheArm{'L' if s < 0 else 'R'}", "main",
                          tube_curve([(s * 12.8, -1.0, 15.5), (s * 17.5, -2.5, 24.5), (s * 14.8, -2.0, HZ + 4.5)],
                                     [3.8, 3.6, 3.2], seg=24)))
            parts.append((f"VacantEye{'L' if s < 0 else 'R'}", "shine",
                          ellipsoid(s * 5.6, -13.8, HZ + 2.2, 3.2, 1.6, 2.4, seg=28, rings=18, rot_z=s * -0.15)))
            parts.append((f"TinyPupil{'L' if s < 0 else 'R'}", "eye",
                          ellipsoid(s * 5.4, -15.2, HZ + 2.2, 0.65, 0.5, 0.65, seg=14, rings=10)))
        # Wide flat creamy duckbill covering lower face & chest
        parts.append(("DuckBillTop", "sub", ellipsoid(0, -14.8, HZ - 3.2, 8.8, 6.0, 4.2, seg=44, rings=28)))
        parts.append(("DuckBillLow", "sub", ellipsoid(0, -16.2, HZ - 7.5, 8.2, 6.2, 5.5, seg=44, rings=28, rot_x=0.35)))
        for s in (-1, 1):
            parts.append((f"Nostril{s}", "acc", ellipsoid(s * 2.5, -19.8, HZ - 2.2, 0.55, 0.5, 0.7, seg=12, rings=8)))
        # 3 black spiky hair strands on top
        for k, ang in enumerate((-0.45, 0.0, 0.45)):
            parts.append((f"SpikeHair{k}", "eye",
                          capsule((0, 1.0, HZ + 13.5), (math.sin(ang) * 7.2, 1.0, HZ + 19.8), 0.85, 0.55)))
        parts.append(("Tail", "main", rounded_cone(0, 13.5, 7.5, 4.2, 6.5, r_tip=1.2, rot_x=-1.1)))

    elif sp == "piplup":
        # Two-tone penguin plush with dark cap, crown face mask, cape collar, chest buttons & round yellow beak!
        parts.append(("Belly", "main", ellipsoid(0, -6.5, 12.2, 10.5, 7.2, 9.5, seg=48, rings=32)))
        parts.append(("BackCape", "dark", ellipsoid(0, 4.5, 13.8, 13.2, 10.2, 11.5, seg=48, rings=32)))
        parts.append(("CapeCollar", "dark", torus(0, -0.5, 20.5, 11.5, 2.6, seg_u=56, seg_v=20)))
        for s in (-1, 1):
            parts.append((f"ChestDot{s}", "sub", ellipsoid(s * 3.8, -11.5, 15.8, 2.1, 1.2, 2.4, seg=20, rings=14)))
            parts.append((f"Flipper{'L' if s < 0 else 'R'}", "main",
                          capsule((s * 12.5, -1.5, 16.5), (s * 12.0, -7.5, 9.5), 3.6, 3.0, seg=24)))
        # Dark blue head cap + white eye patches + light blue crown bridge
        parts.append(("HeadCap", "dark", ellipsoid(0, 0.8, HZ + 1.2, 16.4, 15.2, 14.2, seg=72, rings=48)))
        for s in (-1, 1):
            parts.append((f"FaceCheek{s}", "sub", ellipsoid(s * 6.5, -5.2, HZ - 1.8, 8.6, 8.8, 9.2, seg=44, rings=28)))
            parts.append((f"OvalEye{s}", "dark", ellipsoid(s * 7.2, -13.6, HZ - 0.5, 2.2, 1.8, 3.3, seg=28, rings=18)))
            parts.append((f"EyeShine{s}", "shine", ellipsoid(s * 6.9, -15.1, HZ + 0.6, 0.85, 0.65, 1.1, seg=16, rings=10)))
        parts.append(("CrownMask", "main", ellipsoid(0, -10.5, HZ - 1.2, 5.5, 5.5, 7.2, seg=36, rings=24)))
        parts.append(("RoundBeak", "acc", ellipsoid(0, -15.8, HZ - 2.2, 3.4, 3.2, 3.2, seg=28, rings=20)))

    else:
        # Standard huggable plush body details + stubby side arms + species-unique features!
        parts.append(("BellyPatch", "sub", ellipsoid(0, -7.2, 11.8, 8.8, 6.2, 8.8, seg=48, rings=32)))
        for s in (-1, 1):
            parts.append((f"PlushArm{'L' if s < 0 else 'R'}", "main",
                          capsule((s * 12.2, -1.5, 16.5), (s * 13.2, -6.5, 10.2), 3.8, 3.3, seg=28)))

        if sp in ("fox", "eevee"):
            # Fluffy cream neck ruff + big pointed ears + bushy cream-tipped tail!
            for i in range(8):
                th = 2.0 * math.pi * i / 8.0
                parts.append((f"Ruff{i}", "sub",
                              ellipsoid(10.2 * math.cos(th), 10.2 * math.sin(th) - 1.0, 20.5, 4.2, 4.2, 3.4, seg=24, rings=16)))
            for s in (-1, 1):
                parts.append((f"BigEar{s}", "main",
                              rounded_cone(s * 10.5, 0.5, HZ + 9.5, 4.8, 12.5, r_tip=1.2, rot_y=s * 0.45)))
                parts.append((f"InEar{s}", "dark",
                              rounded_cone(s * 10.5, -1.5, HZ + 9.3, 2.8, 8.5, r_tip=0.8, rot_y=s * 0.45)))
            parts.append(("BushyTail", "main", capsule((0, 12.5, 8.5), (9.5, 17.5, 15.5), 4.5, 5.2)))
            parts.append(("TailTip", "sub", ellipsoid(11.5, 18.8, 17.5, 4.2, 4.2, 4.2, seg=24, rings=16)))
        elif sp in ("pikachu", "mouse"):
            for s in (-1, 1):
                parts.append((f"LongEar{s}", "main",
                              capsule((s * 9.5, 0.5, HZ + 10.5), (s * 15.5, 0.5, HZ + 21.5), 3.4, 2.0)))
                parts.append((f"EarTip{s}", "eye",
                              rounded_cone(s * 15.2, 0.5, HZ + 21.0, 2.1, 4.5, r_tip=0.6, rot_y=s * 0.5)))
        elif sp in ("owl", "rowlet"):
            parts.append(("FaceDiscL", "sub", ellipsoid(-4.8, -6.8, HZ - 0.5, 7.2, 8.2, 8.2, seg=36, rings=24)))
            parts.append(("FaceDiscR", "sub", ellipsoid(4.8, -6.8, HZ - 0.5, 7.2, 8.2, 8.2, seg=36, rings=24)))
            parts.append(("OwlBeak", "acc", ellipsoid(0, -15.6, HZ - 1.5, 2.2, 2.0, 2.6, seg=24, rings=16)))
            add_bow(parts, 0, -12.8, 19.5, scale=0.85, ck="dark", prefix="LeafBow")
        elif sp in ("bear", "snorlax", "panda"):
            for s in (-1, 1):
                parts.append((f"BearEar{s}", "dark" if sp == "panda" else "main",
                              ellipsoid(s * 12.2, 0.5, HZ + 11.2, 4.6, 3.2, 4.6, seg=32, rings=20)))
            parts.append(("Muzzle", "sub", ellipsoid(0, -14.2, HZ - 2.2, 6.2, 3.8, 4.2, seg=32, rings=20)))
            parts.append(("Nose", "eye", ellipsoid(0, -17.4, HZ - 1.2, 1.8, 1.2, 1.3, seg=18, rings=12)))
        elif sp in ("bunny", "lop"):
            for s in (-1, 1):
                if sp == "bunny":
                    parts.append((f"BunEar{s}", "main",
                                  ellipsoid(s * 7.5, 1.0, HZ + 17.5, 4.2, 3.0, 10.5, seg=36, rings=24, rot_y=s * 0.18)))
                    parts.append((f"BunIn{s}", "pink",
                                  ellipsoid(s * 7.5, -1.0, HZ + 17.2, 2.2, 1.6, 7.2, seg=24, rings=16, rot_y=s * 0.18)))
                else:
                    parts.append((f"LopEar{s}", "main",
                                  capsule((s * 13.5, 0, HZ + 6.5), (s * 17.5, -1.5, HZ - 7.5), 3.6, 4.2)))
        elif sp in ("frog", "bulb"):
            parts.append(("BackBulb", "dark", rounded_cone(0, 9.5, 14.5, 9.5, 12.5, r_tip=3.2, rot_x=-0.55)))
            for s in (-1, 1):
                parts.append((f"FrogBump{s}", "main", ellipsoid(s * 8.5, -4.5, HZ + 10.5, 4.5, 4.2, 4.2, seg=28, rings=18)))
        elif sp in ("axolotl", "mudkip"):
            parts.append(("HeadFin", "acc", ellipsoid(0, 1.0, HZ + 15.5, 2.0, 6.5, 6.5, seg=28, rings=18)))
            for s in (-1, 1):
                for k, dz in enumerate((-2.0, 0.5, 3.0)):
                    parts.append((f"CheekGill{s}_{k}", "dark",
                                  capsule((s * 14.5, -2.5, HZ + dz - 2.0), (s * 19.5, -2.5, HZ + dz - 1.5), 1.4, 0.9)))
        elif sp in ("cat", "shiba"):
            for s in (-1, 1):
                parts.append((f"TriEar{s}", "main",
                              rounded_cone(s * 10.5, 0.5, HZ + 9.8, 4.8, 8.8, r_tip=1.3, rot_y=s * 0.36)))
                parts.append((f"TriIn{s}", "pink",
                              rounded_cone(s * 10.5, -1.6, HZ + 9.6, 2.8, 5.8, r_tip=0.8, rot_y=s * 0.36)))
        elif sp in ("dragon", "dino"):
            parts.append(("HornTop", "acc", rounded_cone(0, -5.5, HZ + 12.5, 2.0, 6.5, r_tip=0.6, rot_x=0.25)))
            for s in (-1, 1):
                parts.append((f"TinyWing{s}", "dark",
                              ellipsoid(s * 11.5, 9.5, 18.5, 5.8, 1.6, 4.2, seg=24, rings=16, rot_y=s * -0.4)))
            parts.append(("PlushTail", "main", tube_curve([(0, 12.0, 7.5), (8.5, 16.5, 9.5)], [4.8, 2.5], seg=22)))
        elif sp in ("sheep", "cloud"):
            for i in range(7):
                th = 2.0 * math.pi * i / 7.0
                parts.append((f"Wool{i}", "sub",
                              ellipsoid(6.5 * math.cos(th), 6.5 * math.sin(th) - 1.5, HZ + 11.5, 4.5, 4.5, 4.0, seg=24, rings=16)))
            for s in (-1, 1):
                parts.append((f"RamHorn{s}", "acc", ellipsoid(s * 15.2, 0.5, HZ + 3.5, 3.2, 3.8, 3.8, seg=24, rings=16)))
        else:  # seal, turtle, chick, otter
            parts.append(("CuteSpot", "acc", ellipsoid(0, -14.8, HZ - 2.0, 2.6, 1.8, 2.0, seg=22, rings=14)))
            for s in (-1, 1):
                parts.append((f"RoundNub{s}", "dark", ellipsoid(s * 12.5, 0.5, HZ + 9.5, 3.2, 2.4, 3.2, seg=22, rings=14)))

        add_chibi_eyes(parts, HRX, HRY, HZ, eye_x=5.8, eye_z_off=0.4, eye_rx=2.3, eye_rz=2.9, eye_ck="eye")
        add_blush(parts, HRX, HRY, HZ, cheek_x=10.0, cheek_z_off=-2.8, ck="pink")

    write_3mf(OUT_DIR / f"ref_plush_{idx:02d}_{name}.3mf", f"Plush {name}", colors, parts)


# ---------------------------------------------------------------------------
# 30 Unique Palettes for Each of the 3 Styles (90 Total)
# ---------------------------------------------------------------------------

SCALE_PALS = [
    ("sky_mint_neko",  ("#B07D56", "#F8FAFC", "#8CE0D2", "#5C6BC0", "#FFB703")),
    ("sakura_idol",    ("#FFAFCC", "#FFFFFF", "#FF758F", "#FFD166", "#E63946")),
    ("midnight_witch", ("#2B2D42", "#F8F9FA", "#9D4EDD", "#48CAE4", "#5E60CE")),
    ("mint_macaron",   ("#8D6E63", "#FFFDF9", "#95D5B2", "#FF8FAB", "#52B788")),
    ("peach_sorbet",   ("#E07A5F", "#FFF8EE", "#FFD6A5", "#FF758F", "#FB5607")),
    ("lavender_star",  ("#CDB4DB", "#FFFFFF", "#A2D2FF", "#7209B7", "#FFB703")),
    ("crimson_ribbon", ("#3D2B1F", "#FFFDF9", "#FF8FAB", "#D62828", "#9E2A2B")),
    ("ocean_breeze",   ("#457B9D", "#FFFFFF", "#90E0EF", "#0077B6", "#FFB703")),
    ("matcha_latte",   ("#6F4E37", "#FFFDF9", "#74C69D", "#2D6A4F", "#DDA15E")),
    ("honey_lemon",    ("#F4A261", "#FFFFFF", "#FFE066", "#FB5607", "#FFB703")),
    ("rose_tea",       ("#B5838D", "#FFF8EE", "#FFC8DD", "#D90429", "#7F5539")),
    ("cyber_cyan",     ("#212529", "#F8F9FA", "#48CAE4", "#FF006E", "#3A86FF")),
    ("autumn_maple",   ("#B5651D", "#FFF5E4", "#F4A261", "#9E2A2B", "#6F4E37")),
    ("berry_cream",    ("#5E60CE", "#FFFFFF", "#FF70A6", "#FFD166", "#7209B7")),
    ("snow_angel",     ("#DCE4EC", "#FFFFFF", "#CAF0F8", "#4CC9F0", "#FFB703")),
    ("coral_reef",     ("#D96B27", "#FFFDF9", "#FF8FAB", "#2A9D8F", "#FB5607")),
    ("grape_soda",     ("#4A2C5A", "#FFFDF9", "#C77DFF", "#06D6A0", "#7209B7")),
    ("butter_toast",   ("#C68B59", "#FFF3B0", "#F4D35E", "#E07A5F", "#8D5524")),
    ("frost_mint",     ("#495057", "#FFFFFF", "#A8DADC", "#1D3557", "#457B9D")),
    ("sunset_glow",    ("#7F5539", "#FFF8EE", "#FF9F1C", "#E63946", "#FFB703")),
    ("lilac_dream",    ("#9D4EDD", "#FFFFFF", "#E2D4F0", "#FF70A6", "#5E60CE")),
    ("caramel_puff",   ("#A47148", "#FFFDF9", "#DDA15E", "#B5651D", "#FFB703")),
    ("emerald_sprite", ("#2D6A4F", "#FFFDF9", "#80ED99", "#FFD166", "#40916C")),
    ("cherry_blossom", ("#6D6875", "#FFE5EC", "#FF8FAB", "#E63946", "#B5838D")),
    ("cobalt_sky",     ("#1D3557", "#FFFFFF", "#4CC9F0", "#FFD166", "#3A86FF")),
    ("apricot_jam",    ("#E59A54", "#FFFDF9", "#FFB5A7", "#FB5607", "#D96B27")),
    ("plum_velvet",    ("#3D2C6D", "#FFF8EE", "#FF758F", "#FFD166", "#7209B7")),
    ("vanilla_bean",   ("#5C3D2E", "#FFFDF9", "#F6E7CB", "#DDA15E", "#B5651D")),
    ("aqua_marine",    ("#2A9D8F", "#FFFFFF", "#90E0EF", "#FFB703", "#0077B6")),
    ("starlight_gold", ("#F9C74F", "#FFFDF9", "#A2D2FF", "#5E60CE", "#FFB703")),
]

NENDO_PALS = [
    ("silver_mage",    ("#ECEFF4", "#FAF3E3", "#A4D4F4", "#59B87A", "#4A2F22")),
    ("sakura_elf",     ("#FFAFCC", "#FFFDF9", "#FF758F", "#4CC9F0", "#7F5539")),
    ("mint_elf",       ("#A8DADC", "#FFFDF9", "#52B788", "#FFB703", "#2B2D42")),
    ("lavender_elf",   ("#CDB4DB", "#FFF8EE", "#7209B7", "#FF70A6", "#3D2C6D")),
    ("autumn_elf",     ("#E07A5F", "#F6E7CB", "#D62828", "#2A9D8F", "#583101")),
    ("sky_elf",        ("#BDE0FE", "#FFFFFF", "#3A86FF", "#FFD166", "#1D3557")),
    ("cocoa_elf",      ("#A47148", "#FFF3B0", "#E63946", "#52B788", "#3D2B1F")),
    ("berry_elf",      ("#FF758F", "#FFE5EC", "#9E2A2B", "#48CAE4", "#2B2D42")),
    ("lemon_elf",      ("#FFE066", "#FFFDF9", "#FB5607", "#3A86FF", "#6F4E37")),
    ("midnight_elf",   ("#2B2D42", "#CED4DA", "#4CC9F0", "#FF006E", "#212529")),
    ("peach_elf",      ("#FFB5A7", "#FFFDF9", "#FF8FAB", "#52B788", "#7F5539")),
    ("emerald_elf",    ("#52B788", "#FFF8EE", "#1B4332", "#FFD166", "#3D2B1F")),
    ("ivory_elf",      ("#FFFDF9", "#E6CCB2", "#B5838D", "#457B9D", "#5C3D2E")),
    ("plum_elf",       ("#7209B7", "#FFE5EC", "#FF70A6", "#4CC9F0", "#2B2D42")),
    ("coral_elf",      ("#FF8FAB", "#FFFDF9", "#2A9D8F", "#FFD166", "#6F4E37")),
    ("cobalt_elf",     ("#3A86FF", "#E9ECEF", "#FFD166", "#FF758F", "#1D2D44")),
    ("honey_elf",      ("#FFB703", "#FFF8EE", "#D96B27", "#2A9D8F", "#583101")),
    ("rose_elf",       ("#FFC8DD", "#FFFDF9", "#E63946", "#52B788", "#495057")),
    ("sage_elf",       ("#95D5B2", "#F6E7CB", "#40916C", "#FF8FAB", "#5C3D2E")),
    ("sunset_elf",     ("#F4A261", "#FFFDF9", "#E76F51", "#3A86FF", "#2B2D42")),
    ("frost_elf",      ("#CAF0F8", "#FFFFFF", "#48CAE4", "#7209B7", "#2B2D42")),
    ("caramel_elf",    ("#C68B59", "#FFF5E4", "#8D5524", "#06D6A0", "#3D2B1F")),
    ("violet_elf",     ("#9D4EDD", "#F8F9FA", "#C77DFF", "#FFD166", "#2B2D42")),
    ("crimson_elf",    ("#D62828", "#FFFDF9", "#FFB703", "#48CAE4", "#212529")),
    ("aqua_elf",       ("#48CAE4", "#FFFDF9", "#0077B6", "#FF70A6", "#1D2D44")),
    ("cream_elf",      ("#FFF3B0", "#FFFFFF", "#FF9F1C", "#52B788", "#6F4E37")),
    ("plum_tea_elf",   ("#B5838D", "#FFF8EE", "#6D6875", "#80ED99", "#3D2B1F")),
    ("azure_elf",      ("#4EA8DE", "#F8F9FA", "#1D3557", "#FFD166", "#212529")),
    ("apricot_elf",    ("#FFD6A5", "#FFFDF9", "#FB5607", "#2A9D8F", "#5C3D2E")),
    ("pearl_elf",      ("#F8F9FA", "#D8E2DC", "#FFAFCC", "#4CC9F0", "#495057")),
]

PLUSH_SPECS = [
    ("headache_duck",   "psyduck",  ("#FFD449", "#FFF4CC", "#E59A54", "#1D1D1F")),
    ("cape_penguin",    "piplup",   ("#8FD3F4", "#FFFFFF", "#FFB703", "#0077B6")),
    ("sakura_duck",     "psyduck",  ("#FFAFCC", "#FFFDF9", "#FF758F", "#2B2D42")),
    ("berry_penguin",   "piplup",   ("#FFC8DD", "#FFFFFF", "#FFB703", "#D90429")),
    ("fluffy_fox",      "eevee",    ("#C68B59", "#FFF5E4", "#DDA15E", "#583101")),
    ("sakura_fox",      "eevee",    ("#FF8FAB", "#FFFDF9", "#FF758F", "#9E2A2B")),
    ("spark_mouse",     "pikachu",  ("#FFE066", "#FFF8EE", "#FF9F1C", "#212529")),
    ("sky_mouse",       "pikachu",  ("#90E0EF", "#FFFFFF", "#FFB703", "#1D3557")),
    ("bowtie_owl",      "rowlet",   ("#D4A373", "#FFFFFF", "#FB5607", "#52B788")),
    ("snow_owl",        "rowlet",   ("#E2ECE9", "#FFFFFF", "#FFB703", "#457B9D")),
    ("sleepy_bear",     "snorlax",  ("#3D5A80", "#F6E7CB", "#DDA15E", "#2B2D42")),
    ("honey_bear",      "bear",     ("#DDA15E", "#FFF5E4", "#B5651D", "#583101")),
    ("classic_panda",   "panda",    ("#FFFFFF", "#FFFDF9", "#FF8FAB", "#212529")),
    ("peach_panda",     "panda",    ("#FFFDF9", "#FFE5EC", "#FFB703", "#B5838D")),
    ("snow_bunny",      "bunny",    ("#FFFDF9", "#FFE5EC", "#FF9EBB", "#E2D4F0")),
    ("lavender_bunny",  "bunny",    ("#E2D4F0", "#FFFDF9", "#FFAFCC", "#7209B7")),
    ("caramel_lop",     "lop",      ("#E09F67", "#FFF5E4", "#FF8FAB", "#7F5539")),
    ("strawberry_lop",  "lop",      ("#FFB3C6", "#FFFDF9", "#FB6F92", "#D90429")),
    ("sprout_frog",     "bulb",     ("#74C69D", "#D8F3DC", "#FFB703", "#2D6A4F")),
    ("sakura_frog",     "bulb",     ("#95D5B2", "#E9F7CA", "#FF758F", "#E63946")),
    ("aqua_fin",        "mudkip",   ("#4EA8DE", "#CAF0F8", "#FF9F1C", "#FB5607")),
    ("pink_axolotl",    "axolotl",  ("#FFAFCC", "#FFE5EC", "#FB6F92", "#D90429")),
    ("cream_kitty",     "cat",      ("#FFF8EE", "#FFFFFF", "#FFB703", "#F4A261")),
    ("leaf_kitty",      "cat",      ("#B7E4C7", "#FFFDF9", "#FF8FAB", "#40916C")),
    ("tan_shiba",       "shiba",    ("#E59A54", "#FFF8EE", "#E63946", "#2A9D8F")),
    ("chubby_dragon",   "dragon",   ("#F4A261", "#FFF3B0", "#FFD166", "#2A9D8F")),
    ("mint_dino",       "dino",     ("#80ED99", "#FFF3B0", "#FF758F", "#40916C")),
    ("fluffy_lamb",     "sheep",    ("#FFE5D4", "#FFFDF9", "#FFD166", "#DDA15E")),
    ("pastel_lamb",     "sheep",    ("#FFE5EC", "#FFC8DD", "#7209B7", "#9D4EDD")),
    ("spotted_seal",    "seal",     ("#A2D2FF", "#FFFDF9", "#FFB703", "#3A86FF")),
]


def main(limit=None):
    for i, (n, p) in enumerate(SCALE_PALS[:limit], 1):
        build_scale_figure(i, n, p, variant=i - 1)
    for i, (n, p) in enumerate(NENDO_PALS[:limit], 1):
        build_nendo_chibi(i, n, p, variant=i - 1)
    for i, (n, sp, p) in enumerate(PLUSH_SPECS[:limit], 1):
        build_plushie(i, n, sp, p)


if __name__ == "__main__":
    import sys
    lim = int(sys.argv[1]) if len(sys.argv) > 1 else None
    main(lim)
