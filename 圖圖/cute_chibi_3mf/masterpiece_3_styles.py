"""Generate 3 ultra-refined showcase-grade .3mf sculptures + matching .png studio previews
corresponding to the 3 uploaded reference images:
1. masterpiece_01_anime_scale.3mf   (1/7 Scale Mint-Sky Neko Girl Figurine)
2. masterpiece_02_chibi_frieren.3mf (Soft Nendoroid Chibi Silver-Haired Elf Mage)
3. masterpiece_03_plush_duo.3mf     (Seamless Huggable Sitting Plushie Duo: Headache Duck & Cape Penguin)
"""

import math
import time
from pathlib import Path
import numpy as np

from chibi_lib import (
    add_flower,
    capsule,
    disc_base,
    ellipsoid,
    merge_parts,
    rounded_cone,
    torus,
    write_3mf,
)
from ref_styles import spline_tube
from sculpt_engine import (
    extract_sdf_mesh,
    hair_ribbon_lock,
    lofted_cloth_shell,
    render_showcase_3mf,
    rot_pts,
    sd_capsule,
    sd_ellipsoid,
    sd_polyline,
    sd_round_box,
    sd_sphere,
    sd_torus,
    smax,
    smin,
    ssub,
)

OUT_DIR = Path(__file__).parent / "3mf"
OUT_DIR.mkdir(exist_ok=True)


def front_surface_y(sdf_fn, x: float, z: float, y_min: float = -30.0, y_max: float = 5.0, samples: int = 350) -> float:
    """Find exact frontmost (-Y) surface coordinate on an SDF at (x, z)."""
    ys = np.linspace(y_min, y_max, samples, dtype=np.float32)
    pts = np.stack([np.full_like(ys, x), ys, np.full_like(ys, z)], axis=1)
    d = sdf_fn(pts)
    inside = np.nonzero(d <= 0.0)[0]
    if len(inside) == 0:
        return float(ys[np.argmin(d)])
    idx = int(inside[0])
    if idx == 0:
        return float(ys[0])
    d0, d1 = float(d[idx - 1]), float(d[idx])
    t = d0 / (d0 - d1 + 1e-9)
    return float(ys[idx - 1] + t * (ys[idx] - ys[idx - 1]))


def build_articulated_hand(wrist_pt, dir_vec, up_vec, side_sign: float = 1.0, scale: float = 1.0):
    """Dainty 5-finger outstretched anime hand mesh."""
    wx, wy, wz = wrist_pt
    dx, dy, dz = dir_vec
    dl = math.sqrt(dx * dx + dy * dy + dz * dz) + 1e-9
    F = (dx / dl, dy / dl, dz / dl)  # forward along palm/middle finger

    ux, uy, uz = up_vec
    dot = ux * F[0] + uy * F[1] + uz * F[2]
    ux, uy, uz = ux - dot * F[0], uy - dot * F[1], uz - dot * F[2]
    ul = math.sqrt(ux * ux + uy * uy + uz * uz) + 1e-9
    U = (ux / ul, uy / ul, uz / ul)  # dorsal normal
    S = (
        (F[1] * U[2] - F[2] * U[1]) * side_sign,
        (F[2] * U[0] - F[0] * U[2]) * side_sign,
        (F[0] * U[1] - F[1] * U[0]) * side_sign,
    )  # thumb direction

    def pt(f, s, u):
        return (
            wx + (f * F[0] + s * S[0] + u * U[0]) * scale,
            wy + (f * F[1] + s * S[1] + u * U[1]) * scale,
            wz + (f * F[2] + s * S[2] + u * U[2]) * scale,
        )

    meshes = []
    # Smooth palm cushion
    p_mid = pt(1.25, 0.0, 0.0)
    meshes.append(capsule(pt(0.0, 0.0, 0.0), pt(1.85, 0.0, 0.0), 1.05 * scale, 1.12 * scale, seg=22))
    meshes.append(ellipsoid(p_mid[0], p_mid[1], p_mid[2], 1.18 * scale, 1.18 * scale, 0.75 * scale, seg=22, rings=14))

    # Thumb + 4 gently splayed graceful fingers
    # (base_f, base_s, tip_f, tip_s, tip_u, r0, r1)
    digits = [
        (0.85,  0.88, 2.35,  1.85, -0.25, 0.42, 0.24),  # Thumb
        (1.95,  0.76, 4.15,  1.18, -0.15, 0.36, 0.20),  # Index
        (2.08,  0.25, 4.50,  0.34, -0.05, 0.37, 0.20),  # Middle
        (2.02, -0.26, 4.25, -0.44, -0.12, 0.35, 0.19),  # Ring
        (1.85, -0.74, 3.65, -1.12, -0.22, 0.32, 0.18),  # Pinky
    ]
    for bf, bs, tf, ts, tu, r0, r1 in digits:
        mf = 0.52 * bf + 0.48 * tf
        ms = 0.52 * bs + 0.48 * ts
        mu = 0.35 * tu + 0.08
        meshes.append(spline_tube(
            [pt(bf, bs, 0.0), pt(mf, ms, mu), pt(tf, ts, tu)],
            [r0 * scale, 0.55 * (r0 + r1) * scale, r1 * scale],
            steps_per_seg=5, seg=14,
        ))
    return merge_parts(meshes)


# ===========================================================================
# MASTERPIECE 1: 1/7 Scale Mint-Sky Neko Girl Figurine (Reference Image 1)
# ===========================================================================

def build_masterpiece_01():
    print("\n--- Sculpting Masterpiece 01: 1/7 Scale Mint-Sky Neko Girl Figurine ---")
    t0 = time.time()
    colors = {
        "skin":      ("PorcelainSkin",   "#FFE8DA"),
        "blush":     ("SoftCoralBlush",  "#F79B95"),
        "hair":      ("MilkTeaBrown",    "#9D6B53"),
        "hair_hi":   ("WarmCaramelHair", "#B17D63"),
        "white":     ("PureCrispWhite",  "#F9FBFE"),
        "mint":      ("PastelMintAqua",  "#86DBD4"),
        "mint_dk":   ("MintRibTrim",     "#66C4BE"),
        "ribbon":    ("CornflowerBlue",  "#5576E8"),
        "skirt_sub": ("PeriwinkleTrim",  "#6E74DC"),
        "shoe":      ("HoneyMarigold",   "#F5B73B"),
        "garter":    ("WarmAmberStrap",  "#F0B44C"),
        "eye_dark":  ("EspressoLash",    "#2B1B18"),
        "eye_gold":  ("AmberGoldIris",   "#E09F1F"),
        "eye_hi":    ("LemonGoldGlow",   "#FFE169"),
        "base_sky":  ("TranslucentSky",  "#92D4F7"),
        "base_ice":  ("CloudRippleIce",  "#D4F1FF"),
    }
    parts = []

    # 1. Translucent-Sky Circular Display Pedestal with Water-Ripple & Cloud Relief
    parts.append(("PedestalSky", "base_sky", disc_base(22.0, 2.5, 0.45, seg=120)))
    parts.append(("PedestalIce", "base_ice", disc_base(19.2, 2.68, 0.30, seg=108)))
    for rr in (8.5, 13.8, 17.5):
        parts.append((f"WaterRipple_{rr}", "base_sky", torus(0.8, -0.4, 2.68, rr, 0.24, seg_u=72, seg_v=14)))
    for i, (cx, cy, sc) in enumerate([(-11.5, -7.5, 0.68), (11.8, -8.2, 0.62), (-9.0, 10.5, 0.60), (12.5, 7.5, 0.65)]):
        add_flower(parts, cx, cy, 2.75, petal_ck="white", center_ck="shoe", scale=sc,
                   prefix=f"BasePetal{i}", rot_x=math.pi / 2)

    # 2. Seamless SDF Slender Anime Legs + Hips + Torso + Neck
    def sdf_body_legs(p):
        # Standing viewer-right leg (+X: character's left leg)
        stand = sd_polyline(
            p,
            [(1.8, -1.3, 13.8), (2.1, -0.7, 21.8), (2.3, -1.0, 29.2), (2.7, -0.4, 37.5), (2.9, 0.0, 44.5)],
            [1.75, 2.28, 2.16, 2.95, 3.45],
            k_blend=1.4,
        )
        # Sculpted kneecap accent on standing leg
        stand = smin(stand, sd_ellipsoid(p, (2.3, -2.5, 29.3), (1.35, 0.95, 1.65)), 0.8)

        # Playfully bent viewer-left leg (-X: character's right leg)
        bent_thigh = sd_capsule(p, (-2.8, 0.0, 44.5), (-1.2, -4.4, 30.2), 3.40, 2.25)
        bent_calf = sd_capsule(p, (-1.2, -4.4, 30.2), (-4.9, 0.8, 25.4), 2.20, 1.80)
        bent = smin(bent_thigh, bent_calf, 1.3)
        bent = smin(bent, sd_sphere(p, (-1.2, -4.55, 30.2), 2.22), 0.7)

        # Pelvis, slender waist, ribcage, shoulders & graceful neck
        pelvis = sd_ellipsoid(p, (0.0, 0.0, 45.8), (4.8, 3.6, 3.6))
        torso = sd_polyline(
            p,
            [(0.0, 0.0, 46.0), (0.0, -0.1, 54.0), (0.0, -0.2, 62.5), (0.0, -0.2, 66.8), (0.0, -0.3, 71.2)],
            [4.3, 3.45, 4.15, 2.85, 1.85],
            k_blend=1.8,
        )
        d = smin(smin(stand, bent, 1.2), smin(pelvis, torso, 1.8), 1.6)
        return d

    parts.append(("SculptedBodyAndLegs", "skin",
                  extract_sdf_mesh(sdf_body_legs, (-8.5, -8.5, 12.0), (7.5, 6.5, 73.0), pitch=0.30, smooth_iters=10)))

    # Thigh Garter Strap + Metallic Buckle on viewer-right upper thigh (+X, z ~ 38.8)
    parts.append(("ThighGarter", "garter",
                  torus(2.75, -0.45, 38.8, 2.75, 0.46, seg_u=44, seg_v=16, rot_y=0.06)))
    parts.append(("GarterBuckle", "white",
                  torus(2.55, -3.28, 38.8, 0.62, 0.18, seg_u=24, seg_v=10, rot_x=math.pi / 2)))

    # 3. Slouchy Wrinkled White Socks & Chunky Yellow Platform Mary-Jane Shoes
    # Standing Foot (+X, planted cleanly on pedestal top z = 2.68)
    def sdf_standing_sock(p):
        core = sd_capsule(p, (1.75, -1.45, 5.8), (1.85, -1.25, 14.8), 2.05, 2.08)
        for fz, fr in [(7.6, 2.18), (9.5, 2.24), (11.4, 2.20), (13.3, 2.16)]:
            core = smin(core, sd_torus(p, (1.80, -1.35, fz), fr * 0.76, 0.58, rx=0.08 * math.sin(fz * 2.0)), 0.45)
        return core

    parts.append(("StandingSock", "white",
                  extract_sdf_mesh(sdf_standing_sock, (-1.8, -5.0, 4.5), (5.5, 2.5, 16.2), pitch=0.22, smooth_iters=8)))

    def sdf_standing_shoe_sole(p):
        b1 = sd_capsule(p, (1.75, -0.2, 3.35), (1.70, -3.5, 3.35), 2.55, 2.75)
        flat_top = smax(b1, p[:, 2] - 4.15, 0.25)
        return smax(flat_top, 2.62 - p[:, 2], 0.20)

    def sdf_standing_shoe_upper(p):
        up = sd_capsule(p, (1.75, -0.2, 4.75), (1.70, -3.4, 4.55), 2.42, 2.62)
        up = smax(up, 3.95 - p[:, 2], 0.25)
        # Carve open Mary-Jane instep scoop so white sock peeks cleanly inside!
        scoop = sd_ellipsoid(p, (1.75, -1.85, 6.25), (1.75, 2.35, 1.55))
        up = ssub(up, scoop, 0.35)
        # Add cute ankle/instep strap
        strap = sd_torus(p, (1.75, -1.75, 5.85), 2.08, 0.34, rx=0.32)
        return smin(up, strap, 0.15)

    parts.append(("ShoeStandTread", "shoe",
                  ellipsoid(1.72, -1.9, 2.72, 2.65, 4.35, 0.35, seg=40, rings=16)))
    parts.append(("ShoeStandPlatform", "white",
                  extract_sdf_mesh(sdf_standing_shoe_sole, (-2.0, -7.5, 2.2), (5.5, 3.5, 4.8), pitch=0.20, smooth_iters=8)))
    parts.append(("ShoeStandUpper", "shoe",
                  extract_sdf_mesh(sdf_standing_shoe_upper, (-2.0, -7.5, 3.5), (5.5, 3.5, 7.8), pitch=0.20, smooth_iters=8)))
    parts.append(("ShoeStandBuckle", "white",
                  ellipsoid(3.85, -1.75, 5.9, 0.25, 0.45, 0.45, seg=16, rings=12)))

    # Lifted Bent Foot (-X, tilted playfully downward-forward at (-5.6, 1.5, 23.2))
    def sdf_bent_sock(p):
        core = sd_capsule(p, (-3.4, -1.3, 27.3), (-5.5, 1.4, 24.6), 2.05, 1.98)
        for t_f in (0.25, 0.55, 0.82):
            cx = -3.4 + (-2.1) * t_f
            cy = -1.3 + 2.7 * t_f
            cz = 27.3 - 2.7 * t_f
            core = smin(core, sd_torus(p, (cx, cy, cz), 1.62, 0.52, rx=0.88, ry=0.42), 0.42)
        return core

    parts.append(("BentSock", "white",
                  extract_sdf_mesh(sdf_bent_sock, (-8.8, -4.5, 21.8), (-0.5, 4.8, 30.2), pitch=0.22, smooth_iters=8)))

    # Tilted shoe on lifted left leg: toe pointing downward & slightly toward camera!
    parts.append(("ShoeBentSole", "white",
                  ellipsoid(-6.2, 2.35, 22.8, 2.65, 2.15, 4.15, seg=40, rings=24, rot_x=0.42, rot_z=0.18)))
    parts.append(("ShoeBentUpper", "shoe",
                  ellipsoid(-5.75, 1.55, 22.9, 2.48, 2.15, 3.95, seg=40, rings=24, rot_x=0.42, rot_z=0.18)))
    parts.append(("ShoeBentTongue", "white",
                  ellipsoid(-5.25, 0.75, 23.8, 1.65, 1.45, 2.25, seg=28, rings=18, rot_x=0.42, rot_z=0.18)))
    parts.append(("ShoeBentStrap", "shoe",
                  torus(-5.35, 0.95, 23.8, 2.05, 0.34, seg_u=32, seg_v=12, rot_x=1.25, rot_y=0.2)))

    # 4. Continuous Wavy Box-Pleated Dress Skirt + Ruffled Periwinkle Underskirt + Fitted Belted Bodice
    def underskirt_fn(u, th):
        z = 54.0 - 13.0 * u
        flare = u ** 1.18
        pleat = 0.65 * math.sin(24.0 * th) * (u ** 1.2)
        rx = 4.6 + 9.5 * flare + pleat
        ry = 3.6 + 7.9 * flare + pleat
        wind_x = 0.9 * (u ** 1.6)
        return (wind_x + rx * math.cos(th), 0.1 + ry * math.sin(th), z)

    parts.append(("UnderskirtRuffle", "skirt_sub",
                  lofted_cloth_shell(54.0, 41.0, underskirt_fn, thickness=0.95, n_z=28, n_th=160)))

    def main_skirt_fn(u, th):
        z = 55.6 - 13.1 * u
        flare = u ** 1.15
        # Crisp softened 14-fold anime box pleats!
        box_wave = math.tanh(2.1 * math.cos(14.0 * th))
        pleat = 0.88 * box_wave * (u ** 1.08)
        rx = 4.75 + 9.45 * flare + pleat
        ry = 3.75 + 7.85 * flare + pleat
        wind_x = 0.95 * (u ** 1.55)
        return (wind_x + rx * math.cos(th), 0.1 + ry * math.sin(th), z)

    parts.append(("PleatedWhiteSkirt", "white",
                  lofted_cloth_shell(55.6, 42.5, main_skirt_fn, thickness=1.15, n_z=36, n_th=168)))

    # Matching Periwinkle Hem Stripe Band hugging the exact wavy skirt pleats near u in [0.84, 0.92]
    def hem_stripe_fn(u, th):
        su = 0.83 + 0.085 * u
        x, y, z = main_skirt_fn(su, th)
        # Offset outward by 0.12mm so stripe is crisp and zero z-fighting!
        ang = math.atan2(y - 0.1, x - 0.95 * (su ** 1.55))
        return (x + 0.13 * math.cos(ang), y + 0.13 * math.sin(ang), z)

    parts.append(("SkirtHemStripe", "ribbon",
                  lofted_cloth_shell(44.7, 43.6, hem_stripe_fn, thickness=0.28, n_z=8, n_th=168)))

    # Fitted White Shirt Bodice + Placket + Buttons + Waist Belt + Collar + Double-Loop Blue Bow
    def bodice_fn(u, th):
        # u=0 at collar base z=66.8 -> u=1 at waist z=55.2
        z = 66.8 - 11.6 * u
        bust = math.exp(-((u - 0.36) / 0.26) ** 2) * (1.05 * max(0.0, -math.sin(th)))
        rx = 4.55 - 0.35 * math.sin(math.pi * u) + 0.35 * (1.0 - u)
        ry = 3.55 + 0.35 * math.sin(math.pi * u) + bust
        return (rx * math.cos(th), -0.15 + ry * math.sin(th), z)

    parts.append(("ShirtBodice", "white",
                  lofted_cloth_shell(66.8, 55.2, bodice_fn, thickness=1.1, n_z=24, n_th=96)))

    # Center front vertical placket + tiny pastel blue buttons down bodice & skirt!
    placket_pts = [(0.0, -3.95, 64.5), (0.1, -4.45, 59.8), (0.15, -4.15, 55.4), (0.45, -6.9, 49.2), (0.85, -10.8, 43.2)]
    parts.append(("FrontPlacket", "white", spline_tube(placket_pts, [0.75, 0.72, 0.72, 0.78, 0.80], steps_per_seg=6, seg=16)))
    for bi, bz in enumerate([61.2, 58.2, 52.8, 49.4, 46.0]):
        t_u = max(0.0, (55.6 - bz) / 13.1) if bz < 55.6 else 0.0
        by = -4.55 if bz > 55.6 else -(3.75 + 7.85 * (t_u ** 1.15) + 0.92)
        bx = 0.95 * (t_u ** 1.55)
        parts.append((f"DressBtn{bi}", "mint_dk", ellipsoid(bx, by, bz, 0.38, 0.25, 0.38, seg=16, rings=12)))

    # Crisp White Waist Belt + Open Rectangular Frame Buckle
    parts.append(("WaistBelt", "white", torus(0.0, -0.05, 55.5, 4.45, 0.65, seg_u=64, seg_v=18)))
    parts.append(("BeltScaleY", "white", ellipsoid(0.0, -4.15, 55.5, 1.35, 0.45, 1.05, seg=24, rings=16)))
    parts.append(("BeltBuckle", "skirt_sub", torus(0.0, -4.48, 55.5, 0.72, 0.22, seg_u=28, seg_v=12, rot_x=math.pi / 2)))

    # Sailor / Turn-Down Shirt Collar + Blue Double-Loop Throat Ribbon
    for s in (-1, 1):
        collar_pts = [(0.0, 2.5, 67.6), (s * 3.6, 0.2, 67.2), (s * 3.4, -3.2, 65.8), (s * 0.75, -4.25, 64.5)]
        parts.append((f"ShirtCollar{'L' if s < 0 else 'R'}", "white",
                      hair_ribbon_lock(collar_pts, [1.2, 1.45, 1.55, 0.95], [0.45, 0.48, 0.45, 0.35],
                                       roll_angles=[0.3, s * 0.45, s * 0.35, 0.15], steps_per_seg=8, seg=18)))
    # Cornflower-Blue Double-Loop Collar Ribbon Bow
    parts.append(("BowKnot", "ribbon", ellipsoid(0.0, -4.55, 64.0, 0.85, 0.72, 0.82, seg=22, rings=16)))
    for s in (-1, 1):
        parts.append((f"BowUpperLoop{'L' if s < 0 else 'R'}", "ribbon",
                      torus(s * 1.95, -4.55, 64.35, 1.35, 0.46, seg_u=32, seg_v=14, rot_x=1.42, rot_z=s * -0.22)))
        parts.append((f"BowTail{'L' if s < 0 else 'R'}", "ribbon",
                      hair_ribbon_lock(
                          [(s * 0.4, -4.55, 63.7), (s * 1.45, -4.85, 61.6), (s * 2.35, -4.95, 59.3)],
                          [0.65, 0.85, 0.25], [0.28, 0.26, 0.15], steps_per_seg=6, seg=16
                      )))

    # 5. Open Oversized White Cardigan Jacket Panels + Mint Lining Hem Accents
    # Sweeps from right-front lapel (th = -0.30*pi) around back (+Y, th = +0.5*pi) to left-front lapel (th = +1.30*pi)
    def cardigan_fn(u, th):
        z = 66.6 - 23.8 * u
        # Flared open coat silhouette clearing the skirt cleanly!
        flare = u ** 1.12
        pleat = 0.65 * math.sin(7.0 * (th - 0.5 * math.pi)) * (u ** 1.2)
        rx = 5.6 + 11.2 * flare + pleat
        ry = 4.5 + 9.2 * flare + pleat
        # Front open edges flare stylishly outward like windblown lapels
        edge_boost = 1.6 * (u ** 1.1) * (math.cos(th - 0.5 * math.pi) ** 2)
        wind_x = 1.1 * (u ** 1.4)
        return (wind_x + (rx + edge_boost) * math.cos(th), 0.35 + ry * math.sin(th), z)

    parts.append(("OpenCardiganCoat", "white",
                  lofted_cloth_shell(66.6, 42.8, cardigan_fn, thickness=1.15, n_z=32, n_th=112,
                                     th_start=-0.28 * math.pi, th_end=1.28 * math.pi)))

    # Mint-Aqua Lower Corner Lining Tabs & Lapel Collar Trim on Cardigan
    for s, th_e in [(1, -0.28 * math.pi), (-1, 1.28 * math.pi)]:
        lapel_pts = [cardigan_fn(u, th_e) for u in (0.05, 0.35, 0.70, 0.98)]
        parts.append((f"CardiganLapel{'R' if s > 0 else 'L'}", "white",
                      hair_ribbon_lock(lapel_pts, [1.1, 1.55, 1.85, 1.6], [0.55, 0.55, 0.55, 0.50], steps_per_seg=7, seg=16)))
        c0 = cardigan_fn(0.92, th_e)
        c1 = cardigan_fn(1.02, th_e + s * 0.14)
        parts.append((f"CardiganMintTab{'R' if s > 0 else 'L'}", "mint",
                      hair_ribbon_lock([c0, ((c0[0]+c1[0])*0.5, (c0[1]+c1[1])*0.5, c0[2]-1.6), c1],
                                       [1.4, 1.8, 1.2], [0.5, 0.5, 0.45], steps_per_seg=5, seg=16)))

    # 6. Wide White Upper Sleeves + Giant Quilted Mint-Aqua Lantern Puff Sleeves + Flowers + 5-Finger Hands
    arm_configs = [
        # Viewer-Left Arm (-X: character's right arm, sweeping out & slightly down-forward)
        ("L", -1.0, (-4.8, 0.2, 64.5), (-11.8, -1.0, 62.8), (-18.4, -2.3, 61.4), (-23.2, -3.3, 60.3), (-0.92, -0.20, -0.22)),
        # Viewer-Right Arm (+X: character's left arm, sweeping higher & forward playfully!)
        ("R",  1.0, ( 4.8, 0.2, 64.8), ( 11.2, -1.8, 66.4), ( 17.4, -4.2, 67.6), ( 22.0, -6.2, 68.0), ( 0.84, -0.44,  0.10)),
    ]
    for tag, sgn, p_sh, p_el, p_puff, p_cuff, h_dir in arm_configs:
        # Flared white kimono-style upper sleeve
        parts.append((f"WhiteUpperSleeve{tag}", "white",
                      spline_tube([p_sh, ((p_sh[0]+p_el[0])*0.5, (p_sh[1]+p_el[1])*0.5, (p_sh[2]+p_el[2])*0.5), p_el],
                                  [3.2, 4.4, 5.2], steps_per_seg=8, seg=36)))

        # Giant Quilted Mint-Aqua Lantern Puff Sleeve sculpted via SDF (8 melon ribs + diamond quilt grooves!)
        ax = np.array([p_cuff[0] - p_el[0], p_cuff[1] - p_el[1], p_cuff[2] - p_el[2]], dtype=np.float32)
        ax_len = float(np.linalg.norm(ax))
        ax_u = ax / ax_len
        ref_v = np.array([0.0, 0.0, 1.0], dtype=np.float32)
        perp1 = np.cross(ax_u, ref_v)
        perp1 /= (np.linalg.norm(perp1) + 1e-9)
        perp2 = np.cross(ax_u, perp1)

        def make_puff_sdf(p_start, p_end, u_axis, e1, e2, length):
            p_s = np.asarray(p_start, dtype=np.float32)

            def _sdf(p):
                rel = p - p_s
                t = np.clip((rel @ u_axis) / length, 0.0, 1.0)
                c_line = p_s[None, :] + np.outer(t * length, u_axis)
                rad_vec = p - c_line
                r = np.linalg.norm(rad_vec, axis=1)
                ang = np.arctan2(rad_vec @ e2, rad_vec @ e1)
                # Plump lantern profile peaking at 5.75mm with 8 soft melon puff lobes + diagonal quilt dimples
                prof = 3.1 + 2.75 * np.sin(math.pi * t) ** 0.75
                melon = 0.24 * np.cos(8.0 * ang) * np.sin(math.pi * t)
                quilt = -0.10 * (np.abs(np.sin(4.0 * ang + 3.2 * t)) + np.abs(np.sin(4.0 * ang - 3.2 * t))) * np.sin(math.pi * t)
                d_main = r - (prof + melon + quilt)
                # Cap ends smoothly
                raw_s = (rel @ u_axis)
                d_ends = np.maximum(-raw_s, raw_s - length)
                return smax(d_main, d_ends - 0.8, 0.9)
            return _sdf

        puff_sdf = make_puff_sdf(p_el, p_cuff, ax_u, perp1, perp2, ax_len)
        b_min = np.minimum(p_el, p_cuff) - 7.0
        b_max = np.maximum(p_el, p_cuff) + 7.0
        parts.append((f"LanternPuff{tag}", "mint",
                      extract_sdf_mesh(puff_sdf, b_min, b_max, pitch=0.26, smooth_iters=8)))

        # Gathered ruffled wrist cuff
        parts.append((f"PuffWristCuff{tag}", "mint_dk",
                      torus(p_cuff[0], p_cuff[1], p_cuff[2], 2.15, 0.72, seg_u=36, seg_v=16,
                            rot_y=math.pi / 2 * sgn, rot_z=-0.25 * sgn)))
        parts.append((f"PuffRuffleLip{tag}", "mint",
                      torus(p_cuff[0] + h_dir[0] * 0.85, p_cuff[1] + h_dir[1] * 0.85, p_cuff[2] + h_dir[2] * 0.85,
                            2.35, 0.55, seg_u=36, seg_v=14, rot_y=math.pi / 2 * sgn, rot_z=-0.25 * sgn)))

        # Tiny pastel flower appliqués on the front of the puff sleeve!
        add_flower(parts, p_puff[0] + sgn * 0.5, p_puff[1] - 5.4, p_puff[2] + 0.8,
                   petal_ck="skirt_sub", center_ck="shoe", scale=0.58, prefix=f"SleeveFlwA{tag}")
        add_flower(parts, p_puff[0] - sgn * 2.2, p_puff[1] - 4.7, p_puff[2] - 2.0,
                   petal_ck="shoe", center_ck="white", scale=0.46, prefix=f"SleeveFlwB{tag}")

        # Articulated 5-Finger Anime Hand
        wrist_start = (p_cuff[0] + h_dir[0] * 1.1, p_cuff[1] + h_dir[1] * 1.1, p_cuff[2] + h_dir[2] * 1.1)
        parts.append((f"DaintyHand{tag}", "skin",
                      build_articulated_hand(wrist_start, h_dir, (0.0, -0.35, 0.94), side_sign=-sgn, scale=0.95)))

    # 7. Organic SDF Anime Head (Heart Chin, Soft Cheeks, Nose Tip) + Expressive Wink/Golden Face
    def sdf_anime_head(p):
        q = rot_pts(p, (0.0, -0.4, 75.5), rx=0.04, ry=0.0, rz=-0.06)
        cranium = sd_ellipsoid(q, (0.0, 0.1, 1.1), (6.15, 5.85, 6.05))
        jaw = sd_capsule(q, (0.0, -1.35, -1.0), (0.0, -3.55, -5.35), 4.55, 1.25)
        cheeks = smin(
            sd_ellipsoid(q, (-2.85, -2.75, -2.55), (2.35, 2.20, 2.15)),
            sd_ellipsoid(q, ( 2.85, -2.75, -2.55), (2.35, 2.20, 2.15)),
            1.4,
        )
        nose = sd_ellipsoid(q, (0.0, -5.68, -2.65), (0.46, 0.62, 0.55))
        head = smin(cranium, jaw, 2.2)
        head = smin(head, cheeks, 1.8)
        head = smin(head, nose, 0.55)
        return head

    parts.append(("AnimeHead", "skin",
                  extract_sdf_mesh(sdf_anime_head, (-7.8, -8.0, 68.5), (7.8, 7.5, 83.5), pitch=0.20, smooth_iters=10)))

    # Open Cute Smiling Mouth + Blush Ovals (flush to exact head SDF!)
    my = front_surface_y(sdf_anime_head, 0.1, 71.35)
    parts.append(("CuteSmileMouth", "blush",
                  ellipsoid(0.1, my - 0.08, 71.35, 0.78, 0.35, 0.56, seg=24, rings=16, rot_z=-0.06)))
    for s, bx, bz in [(-1, -3.35, 72.55), (1, 3.45, 72.25)]:
        by = front_surface_y(sdf_anime_head, bx, bz)
        parts.append((f"CheekBlush{'L' if s < 0 else 'R'}", "blush",
                      ellipsoid(bx, by - 0.06, bz, 1.05, 0.28, 0.52, seg=22, rings=14, rot_y=s * 0.35)))

    # Viewer-Left Eye (-X: Cute Winking Eye `>`)
    w_pts = []
    for wx, wz in [(-3.65, 74.05), (-2.45, 74.55), (-1.35, 73.95)]:
        wy = front_surface_y(sdf_anime_head, wx, wz)
        w_pts.append((wx, wy - 0.16, wz))
    parts.append(("WinkLashArch", "eye_dark", spline_tube(w_pts, [0.22, 0.30, 0.20], steps_per_seg=6, seg=14)))
    parts.append(("WinkLashFlick", "eye_dark",
                  spline_tube([w_pts[0], (-4.05, w_pts[0][1] + 0.22, 74.42)], [0.20, 0.10], steps_per_seg=4, seg=12)))

    # Viewer-Right Eye (+X: Multi-Layered Golden Anime Eye!)
    ex, ez = 2.45, 73.85
    ey = front_surface_y(sdf_anime_head, ex, ez)
    parts.append(("RightSclera", "white",
                  ellipsoid(ex, ey + 0.10, ez, 1.48, 0.55, 1.32, seg=32, rings=22, rot_z=-0.06, rot_y=0.26)))
    parts.append(("RightIrisGold", "eye_gold",
                  ellipsoid(ex - 0.06, ey - 0.04, ez - 0.04, 1.04, 0.48, 1.14, seg=30, rings=20, rot_y=0.24)))
    parts.append(("RightIrisGlow", "eye_hi",
                  ellipsoid(ex - 0.06, ey - 0.13, ez - 0.36, 0.78, 0.42, 0.62, seg=24, rings=16, rot_y=0.24)))
    parts.append(("RightPupil", "eye_dark",
                  ellipsoid(ex - 0.06, ey - 0.16, ez + 0.05, 0.52, 0.42, 0.58, seg=22, rings=16, rot_y=0.24)))
    parts.append(("RightCatchlightA", "white",
                  ellipsoid(ex - 0.42, ey - 0.32, ez + 0.44, 0.34, 0.30, 0.34, seg=18, rings=12)))
    parts.append(("RightCatchlightB", "white",
                  ellipsoid(ex + 0.36, ey - 0.30, ez - 0.38, 0.19, 0.24, 0.19, seg=14, rings=10)))

    lash_r_pts = []
    for lx, lz in [(1.18, 74.35), (2.45, 75.02), (3.78, 74.22)]:
        ly = front_surface_y(sdf_anime_head, lx, lz)
        lash_r_pts.append((lx, ly - 0.18, lz))
    parts.append(("RightUpperLash", "eye_dark", spline_tube(lash_r_pts, [0.18, 0.32, 0.22], steps_per_seg=7, seg=16)))

    # Delicate Eyebrows
    for s, b0, b1 in [(-1, (-3.4, 75.8), (-1.6, 75.95)), (1, (1.5, 75.75), (3.5, 75.55))]:
        y0 = front_surface_y(sdf_anime_head, b0[0], b0[1])
        y1 = front_surface_y(sdf_anime_head, b1[0], b1[1])
        parts.append((f"Brow{'L' if s < 0 else 'R'}", "eye_dark",
                      spline_tube([(b0[0], y0 - 0.12, b0[1]), (b1[0], y1 - 0.12, b1[1])], [0.14, 0.16], steps_per_seg=4, seg=10)))

    # 8. Multi-Layered Milk-Tea Brown Hair (Cranial Cap + 9 Sculpted Bangs + X-Clips + Side Locks + 14 Windblown Back Strands)
    parts.append(("HairCap", "hair",
                  ellipsoid(0.0, 0.35, 77.2, 6.75, 6.55, 6.45, seg=56, rings=38, rot_z=-0.06)))

    # 9 Wispy Tapered Ribbon Bangs sweeping across the forehead
    bang_specs = [
        (-4.8, [(-3.6, -2.5, 81.2), (-5.2, -5.2, 78.2), (-5.5, -5.1, 74.2)], [1.1, 1.35, 0.25], "hair"),
        (-3.4, [(-2.4, -3.2, 81.5), (-3.7, -5.9, 78.5), (-3.8, -6.1, 75.0)], [1.2, 1.45, 0.22], "hair_hi"),
        (-1.9, [(-1.2, -3.5, 81.7), (-2.1, -6.3, 78.7), (-2.0, -6.5, 74.8)], [1.25, 1.5, 0.22], "hair"),
        (-0.4, [(-0.2, -3.6, 81.8), (-0.5, -6.5, 78.6), (-0.3, -6.7, 74.5)], [1.2, 1.45, 0.20], "hair_hi"),
        ( 1.1, [( 0.6, -3.5, 81.7), ( 1.1, -6.4, 78.5), ( 1.0, -6.6, 75.1)], [1.25, 1.45, 0.22], "hair"),
        ( 2.5, [( 1.6, -3.3, 81.5), ( 2.5, -6.1, 78.3), ( 2.6, -6.3, 75.3)], [1.2, 1.40, 0.22], "hair_hi"),
        ( 3.9, [( 2.7, -2.8, 81.2), ( 4.0, -5.5, 78.0), ( 4.3, -5.7, 74.5)], [1.15, 1.35, 0.25], "hair"),
    ]
    for bi, (_, bpts, bw, bck) in enumerate(bang_specs):
        parts.append((f"BangRibbon{bi}", bck,
                      hair_ribbon_lock(bpts, bw, [0.55, 0.65, 0.16], steps_per_seg=8, seg=18)))

    # 2 Crisp White X-Cross Hairpins on Viewer-Right Upper Bang (+X, z ~ 78.3)
    for ci, (cx, cy, cz) in enumerate([(2.7, -6.55, 78.6), (3.4, -6.35, 78.0)]):
        parts.append((f"HairClipA{ci}", "white", capsule((cx - 0.45, cy, cz - 0.35), (cx + 0.45, cy, cz + 0.35), 0.16, 0.16, seg=12)))
        parts.append((f"HairClipB{ci}", "white", capsule((cx - 0.45, cy, cz + 0.35), (cx + 0.45, cy, cz - 0.35), 0.16, 0.16, seg=12)))

    # Cheek-Framing Side Hair Locks
    for s in (-1, 1):
        spts = [(s * 4.8, -1.8, 79.5), (s * 6.4, -3.2, 74.5), (s * 6.1, -3.4, 69.2), (s * 5.2, -2.8, 64.5)]
        parts.append((f"SideLock{'L' if s < 0 else 'R'}", "hair",
                      hair_ribbon_lock(spts, [1.4, 1.65, 1.25, 0.25], [0.65, 0.72, 0.55, 0.18],
                                       roll_angles=[s * 0.4, s * 0.5, s * 0.45, s * 0.3], steps_per_seg=9, seg=18)))

    # 14 Lush Windblown Long Back Hair Strands fanning dynamically behind both arms!
    for idx in range(14):
        f = (idx / 13.0) * 2.0 - 1.0  # -1.0 (left) .. +1.0 (right)
        ck = "hair" if idx % 2 == 0 else "hair_hi"
        x0 = f * 5.2
        x1 = f * 9.5 + 1.8
        x2 = f * 15.8 + 3.2
        x3 = f * 21.5 + 4.5 + 2.2 * math.sin(idx * 1.7)
        y0 = 4.2 - 1.2 * abs(f)
        y1 = 5.5 - 0.8 * abs(f)
        y2 = 4.8 + 1.4 * math.cos(idx * 1.3)
        y3 = 3.2 + 2.2 * math.sin(idx * 1.1)
        z3 = 50.5 + 4.5 * abs(f) + 2.0 * (idx % 3)
        h_pts = [(x0, y0, 77.5), (x1, y1, 69.5), (x2, y2, 59.8), (x3, y3, z3)]
        parts.append((f"WindHairStrand{idx:02d}", ck,
                      hair_ribbon_lock(h_pts, [1.8, 2.35, 1.75, 0.22], [0.85, 0.95, 0.72, 0.15],
                                       roll_angles=[f * 0.3, f * 0.5, f * 0.7, f * 0.9], steps_per_seg=10, seg=18)))

    # 9. Slouchy White Cat-Ear Knit Beanie Hat with Curved Mint-Aqua Headband Brim
    def sdf_cat_beanie(p):
        q = rot_pts(p, (0.15, 0.95, 81.4), rx=-0.34, ry=0.0, rz=-0.07)
        crown = sd_ellipsoid(q, (0.0, 0.3, 0.8), (7.15, 7.05, 4.35))
        # Soft folded triangular cat ears integrated seamlessly at top corners!
        ear_l = sd_capsule(q, (-4.6, 0.4, 2.5), (-6.1, 0.6, 6.2), 2.35, 0.55)
        ear_r = sd_capsule(q, ( 4.6, 0.4, 2.5), ( 6.1, 0.6, 6.2), 2.35, 0.55)
        hat = smin(crown, smin(ear_l, ear_r, 1.0), 1.35)
        # Carve soft inner ear hollows on the front of both cat ears
        hollow_l = sd_capsule(q, (-4.9, -1.1, 3.2), (-5.8, -0.5, 5.4), 1.05, 0.35)
        hollow_r = sd_capsule(q, ( 4.9, -1.1, 3.2), ( 5.8, -0.5, 5.4), 1.05, 0.35)
        hat = ssub(hat, smin(hollow_l, hollow_r, 0.2), 0.35)
        # Carve interior head cavity so hat sits authentically around the hair cap
        cavity = sd_ellipsoid(q, (0.0, -0.4, -1.8), (6.45, 6.35, 4.2))
        return ssub(hat, cavity, 0.4)

    parts.append(("CatEarBeanieWhite", "white",
                  extract_sdf_mesh(sdf_cat_beanie, (-9.0, -8.0, 76.0), (9.5, 10.0, 90.0), pitch=0.22, smooth_iters=9)))

    # Curved Mint-Aqua Ribbed Knit Brim Band hugging the front & sides of the beanie
    brim_pts = [
        (-6.8,  1.2, 78.6),
        (-5.6, -3.5, 80.5),
        (-2.8, -5.8, 82.0),
        ( 0.2, -6.4, 82.3),
        ( 3.2, -5.6, 81.7),
        ( 5.9, -3.2, 80.1),
        ( 7.0,  1.4, 78.1),
    ]
    parts.append(("BeanieMintBrim", "mint",
                  hair_ribbon_lock(brim_pts, [1.2, 1.35, 1.40, 1.42, 1.40, 1.35, 1.2],
                                   [0.75, 0.85, 0.88, 0.88, 0.88, 0.85, 0.75],
                                   roll_angles=[1.2, 0.6, 0.2, 0.0, -0.2, -0.6, -1.2], steps_per_seg=8, seg=20)))
    # Cute miniature white ribbon knot on viewer-right side of hat brim!
    parts.append(("HatSideCharm", "white", ellipsoid(6.5, -2.5, 80.2, 1.15, 0.85, 0.95, seg=20, rings=14)))

    # 10. Slender Curving Brown Tail + Miniature White Cat-Head Bead + Multi-Tuft Fluffy Brush Tip!
    tail_pts = [
        ( 0.0, 3.6, 44.2),
        (-3.2, 4.4, 34.5),
        (-0.8, 3.6, 24.5),
        ( 5.8, 2.4, 15.2),
        (12.2, 1.4, 11.2),
        (16.2, 0.8, 13.8),
        (17.2, 0.6, 17.2),
    ]
    parts.append(("SlenderCatTail", "hair",
                  spline_tube(tail_pts, [0.88, 0.82, 0.78, 0.74, 0.72, 0.70, 0.68], steps_per_seg=10, seg=20)))

    # Miniature White Cat-Head Bead threaded at (17.2, 0.5, 16.8)!
    cx_c, cy_c, cz_c = 17.1, 0.4, 16.6
    parts.append(("TailCatCharmHead", "white", ellipsoid(cx_c, cy_c, cz_c, 2.05, 1.75, 1.65, seg=28, rings=20)))
    for s in (-1, 1):
        parts.append((f"TailCatCharmEar{'L' if s < 0 else 'R'}", "white",
                      rounded_cone(cx_c + s * 1.15, cy_c, cz_c + 1.15, 0.75, 1.35, r_tip=0.22, seg=18, rot_y=s * 0.28)))
        parts.append((f"TailCatCharmEye{'L' if s < 0 else 'R'}", "eye_dark",
                      ellipsoid(cx_c + s * 0.72, cy_c - 1.62, cz_c - 0.1, 0.22, 0.18, 0.24, seg=12, rings=10)))

    # Multi-Tuft Flame-Shaped Fluffy Brown Tail Brush blooming above the cat charm!
    brush_tufts = [
        ([(17.2, 0.4, 17.8), (17.5, 0.3, 21.5), (16.6, 0.2, 25.4)], [1.35, 1.65, 0.18], "hair"),
        ([(16.8, 0.3, 17.8), (15.8, 0.1, 20.8), (15.4, 0.1, 23.8)], [1.05, 1.25, 0.16], "hair_hi"),
        ([(17.6, 0.4, 17.8), (18.8, 0.3, 20.6), (18.4, 0.2, 24.0)], [1.10, 1.30, 0.16], "hair_hi"),
        ([(17.2, 0.9, 17.8), (17.8, 1.4, 21.0), (17.1, 1.1, 24.4)], [1.05, 1.20, 0.16], "hair"),
    ]
    for ti, (tpts, tw, tck) in enumerate(brush_tufts):
        parts.append((f"TailBrushTuft{ti}", tck,
                      hair_ribbon_lock(tpts, tw, [0.75, 0.85, 0.14], steps_per_seg=7, seg=16)))

    out_3mf = OUT_DIR / "masterpiece_01_anime_scale.3mf"
    write_3mf(out_3mf, "Masterpiece 01 - 1/7 Scale Mint-Sky Neko Girl", colors, parts)
    render_showcase_3mf(out_3mf, out_3mf.with_suffix(".png"), yaw_deg=-5.0, pitch_deg=7.5, matte=0.11)
    print(f"Masterpiece 01 finished in {time.time() - t0:.1f}s")


# ===========================================================================
# MASTERPIECE 2: Soft Nendoroid Chibi Silver Elf Mage (Reference Image 2)
# ===========================================================================

def build_masterpiece_02():
    print("\n--- Sculpting Masterpiece 02: Soft Nendoroid Chibi Elf Mage ---")
    t0 = time.time()
    colors = {
        "skin":      ("PorcelainChibiSkin", "#FCEBE1"),
        "ear_blush": ("SoftPeachBlush",     "#F4B5A7"),
        "hair":      ("PlatinumSilver",     "#ECEEF2"),
        "hair_sub":  ("CoolSilverShade",    "#DFE3EC"),
        "scarf":     ("BabySkyBlueKnit",    "#A6CEEE"),
        "scarf_rib": ("SoftBlueFold",       "#98C3E6"),
        "coat":      ("WarmCreamWool",      "#F4EFE3"),
        "coat_seam": ("IvoryStitch",        "#E6DEC9"),
        "brass":     ("AntiqueBrassBtn",    "#AD7342"),
        "boot":      ("DarkEspressoBoot",   "#382116"),
        "white":     ("CrispEyeSclera",     "#FFFFFF"),
        "lash":      ("JetInkLash",         "#17181E"),
        "iris_dk":   ("ForestEmerald",      "#1D4D37"),
        "iris_mid":  ("JadeEmerald",        "#4FA370"),
        "iris_hi":   ("LuminousMintJade",   "#9EE6AB"),
    }
    parts = []

    # 1. Tiny Dark-Espresso Chibi Boots sitting flat at z = 0.0!
    def sdf_boots(p):
        q = p.copy()
        q[:, 0] = np.abs(q[:, 0])
        sole = sd_capsule(q, (4.7, 1.2, 1.5), (4.7, -2.4, 1.4), 2.75, 2.85)
        ankle = sd_capsule(q, (4.7, 0.2, 1.6), (4.7, 0.2, 5.2), 2.55, 2.45)
        b = smin(sole, ankle, 0.8)
        return smax(b, -q[:, 2], 0.25)

    parts.append(("ChibiBoots", "boot",
                  extract_sdf_mesh(sdf_boots, (-9.5, -6.5, -0.5), (9.5, 5.5, 6.5), pitch=0.20, smooth_iters=8)))

    # 2. Flared Cream A-Line Double-Breasted Winter Coat with Princess Seams, Cuffed Sleeves & Tiny Hands!
    def sdf_winter_coat(p):
        # Symmetric X for coat & sleeves!
        q = p.copy()
        q[:, 0] = np.abs(q[:, 0])

        # Squat A-line bell torso from z=3.2 to z=23.5
        u = np.clip((23.5 - q[:, 2]) / 20.3, 0.0, 1.0)
        rx = 11.2 + 4.8 * (u ** 0.88)
        ry = 9.8 + 3.8 * (u ** 0.88)
        rad_ell = np.sqrt((q[:, 0] / rx) ** 2 + (q[:, 1] / ry) ** 2)
        d_rad = (rad_ell - 1.0) * np.minimum(rx, ry)
        d_coat = smax(d_rad, np.maximum(3.25 - q[:, 2], q[:, 2] - 23.6), 0.85)

        # Carve two crisp vertical double-breasted princess seam grooves on front (-Y) at x = ±6.3!
        seam_mask = (q[:, 1] < -2.0).astype(np.float32)
        d_seam = np.sqrt((q[:, 0] - 6.35) ** 2 + (q[:, 1] - (-ry + 0.1)) ** 2) - 0.34
        d_coat = np.where(seam_mask > 0, smax(d_coat, -d_seam, 0.18), d_coat)

        # Flared angled chibi coat sleeves (shoulder (11.2, -0.5, 21.0) -> wrist (17.2, -1.2, 10.6))
        sleeve = sd_capsule(q, (10.8, -0.4, 20.8), (17.1, -1.1, 10.7), 3.35, 3.85)
        # Flatten sleeve slightly at wrist cuff plane
        ax_s = np.array([6.3, -0.7, -10.1], dtype=np.float32)
        ax_s /= np.linalg.norm(ax_s)
        proj_w = ((q - np.array([[17.1, -1.1, 10.7]], dtype=np.float32)) @ ax_s)
        sleeve = smax(sleeve, proj_w - 0.45, 0.45)

        # Double-stitched wrist cuff ridge around sleeve end
        cuff_ring = sd_torus(q, (16.4, -1.0, 11.8), 3.35, 0.52, ry=0.56, rx=0.06)
        sleeve = smin(sleeve, cuff_ring, 0.28)
        return smin(d_coat, sleeve, 1.1)

    parts.append(("CreamWinterCoat", "coat",
                  extract_sdf_mesh(sdf_winter_coat, (-22.5, -16.0, 2.5), (22.5, 16.0, 24.8), pitch=0.25, smooth_iters=9)))

    # Tiny Porcelain Chibi Hands peeking from coat cuffs
    for s in (-1, 1):
        parts.append((f"TinyHand{'L' if s < 0 else 'R'}", "skin",
                      ellipsoid(s * 17.3, -1.15, 9.5, 1.85, 1.75, 1.65, seg=24, rings=18, rot_y=s * -0.45)))

    # 2 Columns x 3 Rows = 6 Domed Antique-Brass Buttons flush on the double-breasted front panel!
    for s in (-1, 1):
        for ri, bz in enumerate([7.2, 12.0, 16.8]):
            bx = s * 4.25
            by = front_surface_y(sdf_winter_coat, bx, bz, y_min=-18.0, y_max=0.0)
            parts.append((f"BrassBtn_{'L' if s < 0 else 'R'}{ri}", "brass",
                          ellipsoid(bx, by - 0.18, bz, 0.85, 0.55, 0.85, seg=24, rings=16)))

    # 3. Thick Organically-Wrinkled Baby-Blue Knit Scarf + Plump Side Knot + Ribbed Rectangular Tail!
    def sdf_knit_scarf(p):
        # Plump squat pillowy scarf wrap (z = 20.6 .. 31.4) hugging right under cheeks
        u = np.clip((p[:, 2] - 20.6) / 10.8, 0.0, 1.0)
        rx = 14.2 + 1.25 * np.sin(math.pi * u)
        ry = 12.4 + 1.15 * np.sin(math.pi * u)
        ang = np.arctan2(p[:, 1], p[:, 0])
        # 3 natural sweeping diagonal fabric fold ridges across the front (-Y is ang = -pi/2)!
        diag1 = 0.55 * np.cos((u * 2.4 + 0.35 * np.sin(ang + 1.2)) * math.pi * 2.0)
        diag2 = 0.35 * np.sin(3.0 * ang + 4.5 * u)
        folds = (diag1 + diag2) * np.sin(math.pi * u) ** 0.6

        rad_ell = np.sqrt((p[:, 0] / (rx + folds)) ** 2 + (p[:, 1] / (ry + folds)) ** 2)
        d_outer = (rad_ell - 1.0) * 12.0
        d_wrap = smax(d_outer, np.maximum(20.6 - p[:, 2], p[:, 2] - 31.4), 1.45)

        # Plump vertical folded scarf loop/knot on viewer's right (+X: x ~ +9.6, y ~ -10.6, z ~ 21.4..30.6)
        knot = sd_round_box(p, (9.5, -10.3, 26.0), (2.8, 2.8, 4.7), radius=1.65, rz=0.28, rx=0.08)
        knot_band = sd_round_box(p, (12.4, -8.8, 26.2), (1.9, 2.5, 4.2), radius=1.35, rz=0.45)
        d_scarf = smin(d_wrap, smin(knot, knot_band, 1.1), 1.0)

        # Thick fanning rectangular ribbed knit tail projecting to viewer-right (x = 13.0 .. 18.8, z = 22.0 .. 31.4)
        q_tail = rot_pts(p, (15.6, -6.5, 26.7), rx=0.06, ry=-0.10, rz=0.48)
        # Slightly flare tail vertically as it goes outward (+q_tail[:,0])
        flare_z = 4.4 + 0.22 * q_tail[:, 0]
        box_q = np.abs(q_tail) - np.stack([
            np.full(len(p), 2.5, dtype=np.float32),
            np.full(len(p), 1.35, dtype=np.float32),
            flare_z - 0.85,
        ], axis=1)
        d_tail = np.linalg.norm(np.maximum(box_q, 0.0), axis=1) + np.minimum(np.max(box_q, axis=1), 0.0) - 0.85
        # Carve 5 crisp horizontal knit rib grooves on the outer right half of the scarf tail!
        rib_wave = 0.28 * np.cos(q_tail[:, 2] * 3.5) * np.clip((q_tail[:, 0] + 0.3) / 1.8, 0.0, 1.0)
        d_tail = d_tail + rib_wave
        return smin(d_scarf, d_tail, 0.75)

    parts.append(("BabyBlueKnitScarf", "scarf",
                  extract_sdf_mesh(sdf_knit_scarf, (-17.5, -16.0, 19.5), (20.8, 15.5, 33.0), pitch=0.22, smooth_iters=8)))

    # 4. Porcelain-Smooth Wide Mochi Chibi Head + Horizontal Hollowed Elf Ears!
    def sdf_chibi_head(p):
        q = p.copy()
        q[:, 0] = np.abs(q[:, 0])

        # Wide mochi chibi head with soft full lower cheeks tucking snugly into the scarf!
        main_head = sd_ellipsoid(q, (0.0, -0.4, 41.2), (15.0, 13.4, 12.8))
        cheek_puff = sd_ellipsoid(q, (8.2, -5.8, 35.0), (7.2, 6.2, 5.2))
        nose = sd_ellipsoid(q, (0.0, -13.78, 35.1), (0.65, 0.65, 0.58))
        head = smin(main_head, cheek_puff, 3.2)
        head = smin(head, nose, 0.65)

        # Graceful Horizontal Pointed Elf Ears (x = 13.8 -> 25.8, z = 38.2 -> 39.8)
        ear_main = sd_capsule(q, (13.6, -1.2, 38.4), (25.4, -0.4, 39.7), 3.15, 0.52)
        # Flatten ear slightly front-to-back for authentic anime elf ear silhouette
        ear_flat = sd_round_box(q, (19.5, -0.8, 39.0), (7.5, 1.65, 3.5), radius=0.8, rz=-0.06, ry=-0.11)
        ear = smax(ear_main, ear_flat, 0.65)
        # Carve soft inner ear concha hollow on front (-Y) face of elf ear!
        concha = sd_capsule(q, (15.8, -2.35, 38.3), (22.4, -1.55, 39.2), 1.35, 0.35)
        ear = ssub(ear, concha, 0.45)

        return smin(head, ear, 1.15)

    parts.append(("ChibiHeadAndElfEars", "skin",
                  extract_sdf_mesh(sdf_chibi_head, (-27.0, -16.0, 27.0), (27.0, 15.0, 55.5), pitch=0.25, smooth_iters=10)))

    # Tiny Delicate Mouth Dot & 3 Diagonal Blush Strokes (`///`) under each eye!
    m_y = front_surface_y(sdf_chibi_head, 0.0, 32.3, y_min=-18.0, y_max=0.0)
    parts.append(("TinyMouth", "ear_blush", ellipsoid(0.0, m_y - 0.06, 32.3, 0.55, 0.25, 0.28, seg=18, rings=12)))

    for s in (-1, 1):
        for bi, dx in enumerate([-1.1, 0.0, 1.1]):
            bx = s * 7.2 + dx
            bz = 34.0
            by = front_surface_y(sdf_chibi_head, bx, bz, y_min=-18.0, y_max=0.0)
            parts.append((f"BlushStroke_{'L' if s < 0 else 'R'}{bi}", "ear_blush",
                          capsule((bx - 0.22, by - 0.08, bz - 0.48), (bx + 0.22, by - 0.08, bz + 0.48), 0.19, 0.19, seg=12)))

    # 5. Large Expressive Multi-Layered Emerald-Green Anime Eyes + Oval Silver Bean Eyebrows!
    for s in (-1, 1):
        tag = "L" if s < 0 else "R"
        ex, ez = s * 6.55, 37.6
        ey = front_surface_y(sdf_chibi_head, ex, ez, y_min=-18.0, y_max=0.0)
        ry_tilt = s * 0.27

        # 1. White Sclera Frame
        parts.append((f"EyeSclera{tag}", "white",
                      ellipsoid(ex, ey + 0.35, ez, 3.35, 1.15, 3.05, seg=40, rings=26, rot_y=ry_tilt)))
        # 2. Forest-Emerald Outer Limbal Ring
        parts.append((f"EyeIrisDark{tag}", "iris_dk",
                      ellipsoid(ex - s * 0.12, ey + 0.10, ez - 0.05, 2.38, 1.05, 2.68, seg=36, rings=24, rot_y=ry_tilt)))
        # 3. Mid-Emerald Iris Core
        parts.append((f"EyeIrisMid{tag}", "iris_mid",
                      ellipsoid(ex - s * 0.12, ey - 0.04, ez - 0.18, 1.98, 0.98, 2.22, seg=34, rings=22, rot_y=ry_tilt)))
        # 4. Luminous Jade Lower Iris Crescent
        parts.append((f"EyeIrisGlow{tag}", "iris_hi",
                      ellipsoid(ex - s * 0.12, ey - 0.16, ez - 0.85, 1.52, 0.90, 1.22, seg=28, rings=18, rot_y=ry_tilt)))
        # 5. Deep Black Center Pupil
        parts.append((f"EyePupil{tag}", "lash",
                      ellipsoid(ex - s * 0.12, ey - 0.20, ez + 0.12, 1.05, 0.88, 1.25, seg=26, rings=18, rot_y=ry_tilt)))
        # 6. Dual Crisp White Catchlights (upper-left primary + lower-right tiny spark)
        parts.append((f"EyeShineBig{tag}", "white",
                      ellipsoid(ex - 0.82, ey - 0.58, ez + 0.92, 0.65, 0.52, 0.65, seg=20, rings=14)))
        parts.append((f"EyeShineSmall{tag}", "white",
                      ellipsoid(ex + 0.72, ey - 0.56, ez - 0.82, 0.36, 0.45, 0.36, seg=16, rings=12)))

        # 7. Thick Curved Jet-Black Upper Eyelash Arch with Winged Outer Tip!
        lash_pts = []
        for u_t in np.linspace(-1.0, 1.12, 9):
            lx = ex + s * u_t * 3.25
            # Arch peaks gracefully slightly inward of center and sweeps down to winged outer tip
            lz = ez + 2.85 * math.cos(u_t * 1.15) - 0.35 * (u_t ** 2)
            ly = front_surface_y(sdf_chibi_head, lx, lz, y_min=-18.0, y_max=0.0)
            lash_pts.append((lx, ly - 0.36, lz))
        lash_rads = [0.26, 0.48, 0.68, 0.78, 0.82, 0.76, 0.62, 0.42, 0.18]
        parts.append((f"UpperEyelash{tag}", "lash", spline_tube(lash_pts, lash_rads, steps_per_seg=6, seg=18)))

        # 8. Tiny Pale-Silver Black-Outlined Oval "Bean" Eyebrow above inner eye!
        bx_b, bz_b = s * 4.45, 42.35
        by_b = front_surface_y(sdf_chibi_head, bx_b, bz_b, y_min=-18.0, y_max=0.0)
        parts.append((f"BeanBrowOutline{tag}", "lash",
                      ellipsoid(bx_b, by_b - 0.08, bz_b, 1.08, 0.32, 0.64, seg=22, rings=14,
                                rot_y=s * 0.18, rot_z=s * -0.18)))
        parts.append((f"BeanBrowFill{tag}", "hair",
                      ellipsoid(bx_b, by_b - 0.18, bz_b, 0.84, 0.30, 0.44, seg=20, rings=14,
                                rot_y=s * 0.18, rot_z=s * -0.18)))

    # 6. Lush Multi-Layered Silver-White Hair (Parted Cranial Shell + Sweeping Center-Parted Bangs + Side Locks + Long High Twin-Tails!)
    def sdf_hair_shell(p):
        q = p.copy()
        q[:, 0] = np.abs(q[:, 0])
        dome = sd_ellipsoid(q, (0.0, 0.5, 42.4), (16.4, 14.8, 14.4))
        # Carve open face window in front so face, eyes & bean brows are completely clear!
        face_cut = sd_ellipsoid(q, (0.0, -9.5, 37.0), (13.4, 9.8, 11.2))
        shell = ssub(dome, face_cut, 1.2)
        # Subtle center part groove along top crown (x = 0)
        part_groove = sd_capsule(p, (0.0, -13.0, 51.5), (0.0, 8.0, 56.8), 0.75, 0.65)
        return ssub(shell, part_groove, 0.55)

    parts.append(("SilverHairShell", "hair",
                  extract_sdf_mesh(sdf_hair_shell, (-18.0, -16.0, 27.5), (18.0, 17.0, 58.0), pitch=0.28, smooth_iters=9)))

    # Center-Parted Sweeping Front Bang Curtains + Secondary Temple Locks + Cheek-Framing Side Strands
    for s in (-1, 1):
        tag = "L" if s < 0 else "R"
        # Main inner sweeping bang curtain (parts cleanly at center z=51.8, curves gracefully above bean brow & eye!)
        main_bang = [
            (s * 0.6,  -8.5, 53.6),
            (s * 3.8, -12.6, 50.2),
            (s * 8.6, -12.8, 45.2),
            (s * 12.8, -10.2, 39.8),
            (s * 14.2,  -7.4, 34.8),
        ]
        parts.append((f"MainPartedBang{tag}", "hair",
                      hair_ribbon_lock(main_bang, [2.4, 3.8, 3.6, 2.2, 0.45], [1.2, 1.55, 1.45, 1.0, 0.25],
                                       roll_angles=[s * 0.15, s * 0.28, s * 0.45, s * 0.72, s * 0.85], steps_per_seg=10, seg=22)))

        # Outer overlapping temple bang strand
        outer_bang = [
            (s * 2.2,  -6.5, 54.4),
            (s * 8.2, -11.2, 49.8),
            (s * 13.6,  -9.6, 43.2),
            (s * 15.2,  -6.4, 36.2),
            (s * 14.0,  -5.5, 30.8),
        ]
        parts.append((f"OuterTempleBang{tag}", "hair_sub",
                      hair_ribbon_lock(outer_bang, [2.0, 2.8, 2.6, 1.8, 0.35], [1.0, 1.25, 1.15, 0.85, 0.22],
                                       roll_angles=[s * 0.25, s * 0.45, s * 0.75, s * 0.95, s * 1.0], steps_per_seg=10, seg=20)))

        # Inner cheek-framing side lock (tapers inward right along the round cheek down to the blue scarf!)
        cheek_lock_a = [
            (s * 11.5, -7.8, 46.5),
            (s * 14.4, -7.2, 39.5),
            (s * 14.0, -7.8, 33.2),
            (s * 11.8, -8.8, 28.8),
        ]
        parts.append((f"CheekLockInner{tag}", "hair",
                      hair_ribbon_lock(cheek_lock_a, [1.8, 2.15, 1.65, 0.30], [0.85, 0.95, 0.75, 0.20],
                                       roll_angles=[s * 0.65, s * 0.95, s * 0.95, s * 0.85], steps_per_seg=9, seg=18)))

        # Secondary ear-front side lock (sits just in front of the horizontal elf ear root)
        cheek_lock_b = [
            (s * 13.2, -4.5, 46.2),
            (s * 15.8, -4.4, 39.2),
            (s * 15.4, -5.0, 32.5),
            (s * 13.8, -5.8, 28.2),
        ]
        parts.append((f"CheekLockOuter{tag}", "hair_sub",
                      hair_ribbon_lock(cheek_lock_b, [1.6, 1.85, 1.35, 0.28], [0.8, 0.88, 0.65, 0.18],
                                       roll_angles=[s * 0.85, s * 1.10, s * 1.05, s * 0.95], steps_per_seg=9, seg=18)))

        # Voluminous High-Mounted Long Twin-Tails (arching up at roots z=54.5 behind temples, cascading past sleeves to z=8.0!)
        tt_core = [
            (s * 11.5, 2.5, 51.5),
            (s * 15.8, 3.2, 54.2),
            (s * 18.8, 3.4, 45.5),
            (s * 19.6, 3.0, 31.5),
            (s * 19.0, 2.4, 18.5),
            (s * 17.6, 1.8,  8.5),
        ]
        parts.append((f"TwinTailMain{tag}", "hair",
                      hair_ribbon_lock(tt_core, [3.2, 4.4, 5.2, 4.8, 3.6, 0.55], [2.4, 3.2, 3.8, 3.5, 2.5, 0.40],
                                       roll_angles=[s * 0.4, s * 0.8, s * 1.1, s * 1.15, s * 1.1, s * 1.0], steps_per_seg=10, seg=24)))

        # Layered sculpted strand locks wrapping each twin-tail for rich hair texture & split tips!
        tt_strand_f = [
            (s * 14.5, 1.2, 53.5),
            (s * 18.2, 0.6, 44.0),
            (s * 19.8, 0.2, 30.0),
            (s * 19.6, 0.0, 17.0),
            (s * 18.5, -0.2, 8.2),
        ]
        parts.append((f"TwinTailStrandF{tag}", "hair_sub",
                      hair_ribbon_lock(tt_strand_f, [2.0, 2.6, 2.5, 1.9, 0.30], [1.0, 1.3, 1.2, 0.9, 0.20],
                                       roll_angles=[s * 0.7, s * 1.1, s * 1.2, s * 1.15, s * 1.1], steps_per_seg=9, seg=18)))

        tt_strand_b = [
            (s * 15.0, 4.5, 53.0),
            (s * 19.6, 5.2, 42.5),
            (s * 20.5, 4.8, 28.5),
            (s * 19.4, 4.0, 15.5),
            (s * 17.2, 3.2,  7.8),
        ]
        parts.append((f"TwinTailStrandB{tag}", "hair_sub",
                      hair_ribbon_lock(tt_strand_b, [2.0, 2.8, 2.6, 1.8, 0.30], [1.1, 1.4, 1.3, 0.9, 0.20],
                                       roll_angles=[s * 0.5, s * 0.9, s * 1.0, s * 1.0, s * 0.9], steps_per_seg=9, seg=18)))

    out_3mf = OUT_DIR / "masterpiece_02_chibi_frieren.3mf"
    write_3mf(out_3mf, "Masterpiece 02 - Chibi Silver Elf Winter Mage", colors, parts)
    render_showcase_3mf(out_3mf, out_3mf.with_suffix(".png"), yaw_deg=-2.0, pitch_deg=6.0, matte=0.07)
    print(f"Masterpiece 02 finished in {time.time() - t0:.1f}s")


# ===========================================================================
# MASTERPIECE 3: Seamless Sitting Plushie Duo (Reference Image 3)
# ===========================================================================

def build_masterpiece_03():
    print("\n--- Sculpting Masterpiece 03: Huggable Sitting Plushie Duo ---")
    t0 = time.time()
    colors = {
        "duck_yellow": ("PlushSunnyYellow", "#FCCC48"),
        "duck_bill":   ("PlushCreamIvory",  "#FAF0D4"),
        "duck_foot":   ("PlushWarmCream",   "#F3E6C3"),
        "duck_hair":   ("PlushFeltBlack",   "#1C1D22"),
        "peng_sky":    ("PlushPowderBlue",  "#9BD1E8"),
        "peng_cobalt": ("PlushOceanCobalt", "#0E7CC4"),
        "peng_white":  ("PlushSnowWhite",   "#F8FBFE"),
        "peng_beak":   ("PlushMarigold",    "#F0AC3A"),
        "peng_eye":    ("EmbroideryNavy",   "#153675"),
        "peng_iris":   ("EmbroideryRoyal",  "#2B65BD"),
    }
    parts = []

    # -----------------------------------------------------------------------
    # LEFT PLUSH (cx = -25.0): Chubby Headache Duck Plush
    # -----------------------------------------------------------------------
    dcx = -25.0

    def sdf_duck_body(p):
        q = p.copy()
        q[:, 0] = np.abs(q[:, 0] - dcx)

        # Squat pear-shaped sitting plush belly + wide squishable head
        belly = sd_ellipsoid(q, (0.0, 0.5, 13.8), (14.8, 14.2, 14.2))
        head = sd_ellipsoid(q, (0.0, -0.5, 29.8), (14.2, 13.2, 12.6))
        tail = sd_capsule(q, (0.0, 11.5, 7.5), (0.0, 15.8, 10.5), 3.6, 1.6)
        core = smin(smin(belly, head, 4.2), tail, 2.2)

        # Seamless plump curved arms holding aching head!
        arm_low = sd_capsule(q, (12.4, -0.8, 17.5), (16.8, -2.0, 26.2), 4.0, 3.8)
        arm_up = sd_capsule(q, (16.8, -2.0, 26.2), (12.8, -2.5, 35.8), 3.8, 3.1)
        arms = smin(arm_low, arm_up, 2.2)

        body = smin(core, arms, 2.4)
        # Softly flattened beanbag sitting bottom at z = 0.0!
        return smax(body, -q[:, 2], 1.6)

    parts.append(("DuckPlushBody", "duck_yellow",
                  extract_sdf_mesh(sdf_duck_body, (dcx - 22.5, -17.0, -0.5), (dcx + 22.5, 19.0, 44.5),
                                   pitch=0.28, smooth_iters=10)))

    # Unified Sculpted Wide Saddle-Curved Paddle Duckbill!
    def sdf_duck_bill(p):
        q = p.copy()
        q[:, 0] = np.abs(q[:, 0] - dcx)

        # Upper bill bridge nestled between cheeks (z ~ 25.8, y ~ -13.2)
        upper = sd_round_box(q, (0.0, -13.4, 25.4), (7.6, 3.4, 2.6), radius=2.1, rx=0.22)
        # Wide rounded front paddle cushion flaring gently forward & down (z ~ 19.2, y ~ -16.2)
        lower_pad = sd_ellipsoid(q, (0.0, -15.6, 19.8), (10.6, 5.2, 4.4), rx=0.38)
        mid_bridge = sd_ellipsoid(q, (0.0, -14.8, 22.8), (8.8, 4.4, 3.6), rx=0.30)
        bill = smin(smin(upper, mid_bridge, 2.4), lower_pad, 2.8)
        # Gentle soft concave saddle dimple across the mid-upper bill so it looks genuinely plush!
        saddle = sd_ellipsoid(q, (0.0, -19.2, 24.8), (8.5, 2.6, 2.5))
        return ssub(bill, saddle, 1.2)

    parts.append(("DuckPlushBill", "duck_bill",
                  extract_sdf_mesh(sdf_duck_bill, (dcx - 12.5, -22.5, 13.5), (dcx + 12.5, -8.5, 29.5),
                                   pitch=0.20, smooth_iters=10)))

    # Tiny Nostril Dots on Upper Duckbill
    for s in (-1, 1):
        nx = dcx + s * 2.4
        nz = 26.2
        ny = front_surface_y(sdf_duck_bill, nx, nz, y_min=-23.0, y_max=-10.0)
        parts.append((f"DuckNostril{'L' if s < 0 else 'R'}", "duck_hair",
                      ellipsoid(nx, ny - 0.05, nz, 0.25, 0.20, 0.30, seg=14, rings=10)))

    # Vacant White Oval Plush Eyes + Pinpoint Black Pupils!
    for s in (-1, 1):
        tag = "L" if s < 0 else "R"
        ex = dcx + s * 5.6
        ez = 31.0
        ey = front_surface_y(sdf_duck_body, ex, ez, y_min=-18.0, y_max=0.0)
        parts.append((f"DuckEyeWhite{tag}", "peng_white",
                      ellipsoid(ex, ey + 0.15, ez, 2.95, 0.95, 2.15, seg=32, rings=22,
                                rot_y=s * 0.26, rot_z=s * -0.14)))
        parts.append((f"DuckPupil{tag}", "duck_hair",
                      ellipsoid(ex - s * 0.2, ey - 0.65, ez - 0.05, 0.46, 0.35, 0.48, seg=18, rings=12)))

    # 3 Black Felt Spiky Plush Hair Strands on Crown (`\ | /`)
    hair_fans = [
        ([(dcx - 0.6, -0.5, 41.5), (dcx - 4.4, -0.8, 46.8)], [0.85, 0.55]),
        ([(dcx + 0.0, -0.4, 41.8), (dcx + 0.3, -0.6, 48.5)], [0.88, 0.58]),
        ([(dcx + 0.7, -0.5, 41.5), (dcx + 3.8, -0.7, 46.5)], [0.82, 0.52]),
    ]
    for hi, (hpts, hr) in enumerate(hair_fans):
        parts.append((f"DuckHairTuft{hi}", "duck_hair", spline_tube(hpts, hr, steps_per_seg=6, seg=18)))

    # Tilted V-Sit Webbed Cream Plush Feet!
    def sdf_duck_feet(p):
        q = p.copy()
        q[:, 0] = np.abs(q[:, 0] - dcx)
        # Foot splayed at x ~ 9.6, y ~ -12.4, tilted up ~45° from z = 0.5 to z = 8.6
        f_loc = rot_pts(q, (9.8, -12.2, 4.6), rx=-0.78, ry=0.22, rz=-0.36)
        pad = sd_round_box(f_loc, (0.0, 0.0, 0.0), (3.4, 1.5, 4.4), radius=1.2)
        # 3 cute webbed toe lobes at top edge (+z in f_loc)
        t0 = sd_capsule(f_loc, (-1.8, 0.0, 1.5), (-2.3, 0.0, 4.3), 1.25, 1.05)
        t1 = sd_capsule(f_loc, ( 0.0, 0.0, 1.8), ( 0.0, 0.0, 4.7), 1.30, 1.10)
        t2 = sd_capsule(f_loc, ( 1.8, 0.0, 1.5), ( 2.3, 0.0, 4.3), 1.25, 1.05)
        foot = smin(pad, smin(t0, smin(t1, t2, 0.5), 0.5), 0.7)
        return smax(foot, -q[:, 2], 0.35)

    parts.append(("DuckWebbedFeet", "duck_foot",
                  extract_sdf_mesh(sdf_duck_feet, (dcx - 16.5, -19.5, -0.5), (dcx + 16.5, -5.5, 11.5),
                                   pitch=0.20, smooth_iters=8)))

    # -----------------------------------------------------------------------
    # RIGHT PLUSH (cx = +25.0): Chubby Two-Tone Blue Cape Penguin Plush
    # -----------------------------------------------------------------------
    pcx = 25.0

    # 1. Plump Powder-Blue Sitting Tummy + Side Flippers + Light-Blue Forehead Crown Peak!
    def sdf_penguin_sky_body(p):
        q = p.copy()
        q[:, 0] = np.abs(q[:, 0] - pcx)

        tummy = sd_ellipsoid(q, (0.0, 0.4, 13.2), (14.2, 13.8, 13.8))
        tail = sd_capsule(q, (0.0, 11.2, 6.5), (0.0, 15.2, 8.8), 3.4, 1.6)
        # Cute stubby side flippers hugging the front-sides of the belly!
        flipper = sd_capsule(q, (12.2, -1.2, 19.5), (14.2, -5.2, 9.8), 3.3, 2.3)
        lower = smin(smin(tummy, tail, 2.0), flipper, 1.8)
        lower = smax(lower, -q[:, 2], 1.6)

        # Inner head core + prominent light-blue forehead bridge & upward W-crown peak!
        head_core = sd_ellipsoid(q, (0.0, -0.4, 33.8), (13.3, 12.8, 11.8))
        crown_peak = sd_ellipsoid(q, (0.0, -11.4, 36.6), (4.6, 2.8, 5.2), rx=-0.22)
        upper = smin(head_core, crown_peak, 1.4)
        return smin(lower, upper, 2.5)

    parts.append(("PenguinSkyBody", "peng_sky",
                  extract_sdf_mesh(sdf_penguin_sky_body, (pcx - 19.5, -17.0, -0.5), (pcx + 19.5, 18.0, 47.0),
                                   pitch=0.28, smooth_iters=10)))

    # 2. Deep Ocean-Cobalt Plush Head Hood/Cap (with W-Brow Cutout around Light-Blue Crown Peak!)
    def sdf_penguin_hood(p):
        q = p.copy()
        q[:, 0] = np.abs(q[:, 0] - pcx)

        hood = sd_ellipsoid(q, (0.0, 0.2, 34.6), (14.2, 13.6, 12.5))
        # Carve away lower face below z = 34.5 in front, while keeping dark-blue brow lobes at x ~ ±5.2!
        lower_cut = sd_ellipsoid(q, (0.0, -6.8, 28.5), (16.5, 11.5, 9.5))
        # Carve central triangular/diamond V-notch for the iconic light-blue crown peak at (0, -12, 39)!
        peak_notch = sd_capsule(q, (0.0, -14.0, 33.5), (0.0, -12.0, 40.2), 4.6, 0.65)
        # Carve cheek arches so white round eye patches sit cleanly!
        cheek_arch = sd_ellipsoid(q, (7.6, -8.5, 33.2), (6.4, 7.2, 7.2))

        d = ssub(hood, lower_cut, 0.8)
        d = ssub(d, peak_notch, 0.55)
        d = ssub(d, cheek_arch, 0.65)
        return d

    parts.append(("PenguinCobaltHood", "peng_cobalt",
                  extract_sdf_mesh(sdf_penguin_hood, (pcx - 16.0, -15.5, 22.0), (pcx + 16.0, 15.5, 48.5),
                                   pitch=0.24, smooth_iters=9)))

    # 3. Two Large Soft Snow-White Plush Cheek/Eye Patches meeting under the Beak!
    def sdf_penguin_cheeks(p):
        q = p.copy()
        q[:, 0] = np.abs(q[:, 0] - pcx)

        # Keep snugly bound to outer head contour
        head_shell = sd_ellipsoid(q, (0.0, -0.4, 33.8), (14.15, 13.55, 12.25))
        patch = sd_ellipsoid(q, (7.2, -8.6, 33.2), (6.5, 6.8, 6.9))
        chin_bridge = sd_ellipsoid(q, (0.0, -11.4, 28.2), (8.2, 4.5, 3.6))
        white_zone = smin(patch, chin_bridge, 2.0)
        # Carve central light-blue nose/crown bridge between the eyes!
        nose_bridge = sd_capsule(q, (0.0, -14.0, 32.8), (0.0, -13.0, 40.5), 3.1, 3.8)
        white_zone = ssub(white_zone, nose_bridge, 0.65)
        return smax(head_shell, white_zone, 0.6)

    parts.append(("PenguinWhiteCheeks", "peng_white",
                  extract_sdf_mesh(sdf_penguin_cheeks, (pcx - 15.5, -16.0, 23.0), (pcx + 15.5, -1.0, 42.5),
                                   pitch=0.22, smooth_iters=9)))

    # 4. Plump Round Marigold-Orange Plush Beak!
    by_beak = front_surface_y(sdf_penguin_sky_body, pcx, 31.6, y_min=-18.0, y_max=0.0)
    parts.append(("PenguinPlushBeak", "peng_beak",
                  ellipsoid(pcx, by_beak - 1.25, 31.6, 3.85, 3.65, 3.55, seg=38, rings=26, rot_x=0.12)))

    # 5. Expressive Vertical Oval Dark-Blue Plush Eyes + Royal Lower Iris + White Highlights!
    for s in (-1, 1):
        tag = "L" if s < 0 else "R"
        ex = pcx + s * 7.55
        ez = 34.0
        ey = front_surface_y(sdf_penguin_cheeks, ex, ez, y_min=-18.0, y_max=0.0)
        ry_e = s * 0.46
        parts.append((f"PenguinEyeNavy{tag}", "peng_eye",
                      ellipsoid(ex, ey + 0.18, ez, 1.85, 0.85, 2.95, seg=32, rings=22, rot_y=ry_e)))
        parts.append((f"PenguinEyeRoyal{tag}", "peng_iris",
                      ellipsoid(ex - s * 0.05, ey + 0.04, ez - 0.65, 1.35, 0.78, 1.55, seg=26, rings=18, rot_y=ry_e)))
        parts.append((f"PenguinEyeShine{tag}", "peng_white",
                      ellipsoid(ex - s * 0.22, ey - 0.35, ez + 0.95, 0.72, 0.55, 1.02, seg=22, rings=16, rot_y=ry_e)))

    # 6. Draped Cobalt-Blue Plush Neck Collar + Back/Shoulder Cape + 2 Snow-White Chest Dots!
    def sdf_penguin_cape(p):
        q = p.copy()
        q[:, 0] = np.abs(q[:, 0] - pcx)

        # Two puffy rounded front collar lobes meeting neatly at the center throat (z ~ 24.0)
        collar_lobe = sd_ellipsoid(q, (5.8, -6.5, 24.0), (6.6, 6.2, 2.75), rz=-0.25)
        collar_back = sd_torus(q, (0.0, 0.5, 24.2), 11.2, 2.45)
        collar = smin(collar_lobe, collar_back, 1.4)
        # Small crisp V-indent right at center front throat (x=0, y=-12.5, z=23.2)
        v_notch = sd_sphere(q, (0.0, -13.2, 22.6), 1.65)
        collar = ssub(collar, v_notch, 0.55)

        # Flared royal-blue plush cape draping down the back & peeking around both shoulders (z = 6.5 .. 24.5)!
        u = np.clip((24.5 - q[:, 2]) / 18.0, 0.0, 1.0)
        rx = 12.2 + 4.2 * (u ** 0.9)
        ry = 11.6 + 3.4 * (u ** 0.9)
        ang = np.arctan2(p[:, 1], np.abs(p[:, 0] - pcx))  # ang > -0.22 means back + shoulder sides!
        wave = 0.55 * np.cos(5.0 * ang) * u
        rad = np.sqrt((q[:, 0] / (rx + wave)) ** 2 + (q[:, 1] / (ry + wave)) ** 2)
        d_shell = np.abs((rad - 1.0) * 12.0) - 1.25
        d_cape = smax(d_shell, np.maximum(6.8 - q[:, 2], q[:, 2] - 24.5), 0.85)
        # Keep cape on back & sides (y > -3.8), opening smoothly toward front!
        d_cape = smax(d_cape, -3.6 - p[:, 1] - 2.2 * u, 1.2)

        return smin(collar, d_cape, 1.1)

    parts.append(("PenguinCobaltCape", "peng_cobalt",
                  extract_sdf_mesh(sdf_penguin_cape, (pcx - 18.5, -15.5, 5.5), (pcx + 18.5, 17.5, 28.0),
                                   pitch=0.25, smooth_iters=9)))

    # 2 Cute Snow-White Oval Chest Buttons right below the collar!
    for s in (-1, 1):
        cx_d = pcx + s * 3.55
        cz_d = 19.6
        cy_d = front_surface_y(sdf_penguin_sky_body, cx_d, cz_d, y_min=-18.0, y_max=0.0)
        parts.append((f"PenguinChestDot{'L' if s < 0 else 'R'}", "peng_white",
                      ellipsoid(cx_d, cy_d - 0.15, cz_d, 1.95, 0.75, 2.35, seg=26, rings=18, rot_y=s * 0.22)))

    # 7. Two Upright Oval Marigold-Orange V-Sit Plush Feet!
    for s in (-1, 1):
        parts.append((f"PenguinFoot{'L' if s < 0 else 'R'}", "peng_beak",
                      ellipsoid(pcx + s * 7.8, -12.6, 5.4, 3.25, 2.35, 5.35, seg=34, rings=24,
                                rot_x=-0.38, rot_y=s * 0.22, rot_z=s * -0.18)))

    out_3mf = OUT_DIR / "masterpiece_03_plush_duo.3mf"
    write_3mf(out_3mf, "Masterpiece 03 - Huggable Sitting Plushie Duo", colors, parts)
    render_showcase_3mf(out_3mf, out_3mf.with_suffix(".png"), yaw_deg=-3.0, pitch_deg=8.0, matte=0.05)
    print(f"Masterpiece 03 finished in {time.time() - t0:.1f}s")


if __name__ == "__main__":
    build_masterpiece_01()
    build_masterpiece_02()
    build_masterpiece_03()
