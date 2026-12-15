"""Shared high-resolution 3D sculpting primitives, cute detail helpers, and 3MF writer."""

import math
import zipfile
from pathlib import Path


def _rotate_xyz(x, y, z, rx=0.0, ry=0.0, rz=0.0):
    if rx:
        c, s = math.cos(rx), math.sin(rx)
        y, z = y * c - z * s, y * s + z * c
    if ry:
        c, s = math.cos(ry), math.sin(ry)
        x, z = x * c + z * s, -x * s + z * c
    if rz:
        c, s = math.cos(rz), math.sin(rz)
        x, y = x * c - y * s, x * s + y * c
    return x, y, z


def ellipsoid(cx, cy, cz, rx, ry, rz, seg=64, rings=44, rot_x=0.0, rot_y=0.0, rot_z=0.0):
    verts, tris = [], []
    for i in range(rings + 1):
        phi = math.pi * i / rings
        sp, cp = math.sin(phi), math.cos(phi)
        for j in range(seg):
            th = 2.0 * math.pi * j / seg
            x, y, z = _rotate_xyz(rx * sp * math.cos(th), ry * sp * math.sin(th), rz * cp, rot_x, rot_y, rot_z)
            verts.append((cx + x, cy + y, cz + z))
    for i in range(rings):
        for j in range(seg):
            a = i * seg + j
            b = i * seg + (j + 1) % seg
            c = (i + 1) * seg + j
            d = (i + 1) * seg + (j + 1) % seg
            if i != 0:
                tris.append((a, c, b))
            if i != rings - 1:
                tris.append((b, c, d))
    return verts, tris


def capsule(p0, p1, r0, r1=None, seg=36, cap_rings=12):
    if r1 is None:
        r1 = r0
    dx, dy, dz = p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2]
    length = math.sqrt(dx * dx + dy * dy + dz * dz)
    if length < 1e-6:
        return ellipsoid(p0[0], p0[1], p0[2], r0, r0, r0, seg=seg, rings=cap_rings * 2)

    uz = (dx / length, dy / length, dz / length)
    ref = (1.0, 0.0, 0.0) if abs(uz[0]) < 0.9 else (0.0, 1.0, 0.0)
    ux = (ref[1] * uz[2] - ref[2] * uz[1], ref[2] * uz[0] - ref[0] * uz[2], ref[0] * uz[1] - ref[1] * uz[0])
    ux_len = math.sqrt(sum(v * v for v in ux))
    ux = tuple(v / ux_len for v in ux)
    uy = (uz[1] * ux[2] - uz[2] * ux[1], uz[2] * ux[0] - uz[0] * ux[2], uz[0] * ux[1] - uz[1] * ux[0])

    def to_world(lx, ly, lz):
        return (
            p0[0] + ux[0] * lx + uy[0] * ly + uz[0] * lz,
            p0[1] + ux[1] * lx + uy[1] * ly + uz[1] * lz,
            p0[2] + ux[2] * lx + uy[2] * ly + uz[2] * lz,
        )

    profile = []
    for i in range(cap_rings + 1):
        phi = (math.pi * 0.5) * i / cap_rings
        profile.append((r1 * math.sin(phi), length + r1 * math.cos(phi)))
    for i in range(cap_rings + 1):
        phi = math.pi * 0.5 + (math.pi * 0.5) * i / cap_rings
        profile.append((r0 * math.sin(phi), r0 * math.cos(phi)))

    verts, tris = [], []
    rings = len(profile) - 1
    for rad, lz in profile:
        for j in range(seg):
            th = 2.0 * math.pi * j / seg
            verts.append(to_world(rad * math.cos(th), rad * math.sin(th), lz))
    for i in range(rings):
        for j in range(seg):
            a = i * seg + j
            b = i * seg + (j + 1) % seg
            c = (i + 1) * seg + j
            d = (i + 1) * seg + (j + 1) % seg
            if i != 0:
                tris.append((a, c, b))
            if i != rings - 1:
                tris.append((b, c, d))
    return verts, tris


def rounded_cone(cx, cy, cz, r_base, height, r_tip=1.2, seg=44, rot_x=0.0, rot_y=0.0, rot_z=0.0):
    verts, tris = [], []
    tip_rings = 10
    profile = []
    for i in range(tip_rings + 1):
        phi = (math.pi * 0.42) * i / tip_rings
        profile.append((r_tip * math.sin(phi), height - r_tip + r_tip * math.cos(phi)))
    profile.append((r_base, 0.0))

    rings = len(profile) - 1
    for rad, lz in profile:
        for j in range(seg):
            th = 2.0 * math.pi * j / seg
            x, y, z = _rotate_xyz(rad * math.cos(th), rad * math.sin(th), lz, rot_x, rot_y, rot_z)
            verts.append((cx + x, cy + y, cz + z))
    for i in range(rings):
        for j in range(seg):
            a = i * seg + j
            b = i * seg + (j + 1) % seg
            c = (i + 1) * seg + j
            d = (i + 1) * seg + (j + 1) % seg
            if i != 0:
                tris.append((a, c, b))
            tris.append((b, c, d))
    bx, by, bz = _rotate_xyz(0.0, 0.0, 0.0, rot_x, rot_y, rot_z)
    bc = len(verts)
    verts.append((cx + bx, cy + by, cz + bz))
    base_start = rings * seg
    for j in range(seg):
        k = (j + 1) % seg
        tris.append((bc, base_start + k, base_start + j))
    return verts, tris


def torus(cx, cy, cz, major_r, minor_r, seg_u=56, seg_v=24, rot_x=0.0, rot_y=0.0, rot_z=0.0, arc=2.0 * math.pi):
    verts, tris = [], []
    closed = abs(arc - 2.0 * math.pi) < 1e-4
    u_steps = seg_u if closed else seg_u + 1
    for i in range(u_steps):
        u = arc * i / seg_u
        cu, su = math.cos(u), math.sin(u)
        for j in range(seg_v):
            v = 2.0 * math.pi * j / seg_v
            cv, sv = math.cos(v), math.sin(v)
            x, y, z = _rotate_xyz((major_r + minor_r * cv) * cu, (major_r + minor_r * cv) * su, minor_r * sv,
                                  rot_x, rot_y, rot_z)
            verts.append((cx + x, cy + y, cz + z))
    for i in range(seg_u):
        ni = (i + 1) % seg_u if closed else i + 1
        for j in range(seg_v):
            nj = (j + 1) % seg_v
            a = i * seg_v + j
            b = ni * seg_v + j
            c = i * seg_v + nj
            d = ni * seg_v + nj
            tris.append((a, b, c))
            tris.append((b, d, c))
    if not closed:
        c0_x, c0_y, c0_z = _rotate_xyz(major_r, 0.0, 0.0, rot_x, rot_y, rot_z)
        c0 = len(verts)
        verts.append((cx + c0_x, cy + c0_y, cz + c0_z))
        for j in range(seg_v):
            tris.append((c0, (j + 1) % seg_v, j))
        ca, sa = math.cos(arc), math.sin(arc)
        c1_x, c1_y, c1_z = _rotate_xyz(major_r * ca, major_r * sa, 0.0, rot_x, rot_y, rot_z)
        c1 = len(verts)
        verts.append((cx + c1_x, cy + c1_y, cz + c1_z))
        end_off = seg_u * seg_v
        for j in range(seg_v):
            tris.append((c1, end_off + j, end_off + (j + 1) % seg_v))
    return verts, tris


def disc_base(radius=22.0, height=3.2, bevel=1.0, seg=96):
    verts, tris = [], []
    profile = [(radius - bevel, height), (radius, height - bevel), (radius, 0.0)]
    for rad, z in profile:
        for j in range(seg):
            th = 2.0 * math.pi * j / seg
            verts.append((rad * math.cos(th), rad * math.sin(th), z))
    for i in range(len(profile) - 1):
        for j in range(seg):
            nj = (j + 1) % seg
            a, b, c, d = i * seg + j, i * seg + nj, (i + 1) * seg + j, (i + 1) * seg + nj
            tris.append((a, c, b))
            tris.append((b, c, d))
    tc = len(verts)
    verts.append((0.0, 0.0, height))
    bc = len(verts)
    verts.append((0.0, 0.0, 0.0))
    bot_off = (len(profile) - 1) * seg
    for j in range(seg):
        nj = (j + 1) % seg
        tris.append((tc, j, nj))
        tris.append((bc, bot_off + nj, bot_off + j))
    return verts, tris


def tube_curve(points, radii, seg=28):
    parts_v, parts_t = [], []
    for idx in range(len(points) - 1):
        v, t = capsule(points[idx], points[idx + 1], radii[idx], radii[idx + 1], seg=seg, cap_rings=8)
        off = len(parts_v)
        parts_v.extend(v)
        parts_t.extend((a + off, b + off, c + off) for a, b, c in t)
    return parts_v, parts_t


def merge_parts(mesh_list):
    pv, pt = [], []
    for v, t in mesh_list:
        off = len(pv)
        pv.extend(v)
        pt.extend((a + off, b + off, c + off) for a, b, c in t)
    return pv, pt


# ---------------------------------------------------------------------------
# Decorative & Expressive Helpers
# ---------------------------------------------------------------------------

def add_scalloped_base(parts, radius=22.0, height=3.2, rim_ck="accent", base_ck="base", lobes=14):
    parts.append(("Base", base_ck, disc_base(radius, height, 1.0, seg=96)))
    for i in range(lobes):
        th = 2.0 * math.pi * i / lobes
        parts.append((f"BaseScallop{i}", rim_ck,
                      ellipsoid(radius * 0.96 * math.cos(th), radius * 0.96 * math.sin(th), height * 0.55,
                                2.8, 2.8, height * 0.55, seg=24, rings=16)))


def add_chibi_eyes(parts, head_r_x, head_r_y, head_cz, eye_x=6.8, eye_z_off=1.5, eye_rx=2.7, eye_rz=3.6,
                   eye_ck="eye", shine_ck="shine", iris_ck=None, lash_ck=None):
    for s in (-1, 1):
        ex = s * eye_x
        ey = -head_r_y * math.sqrt(max(0.15, 1.0 - (ex / head_r_x) ** 2 - (eye_z_off / head_r_x) ** 2)) + 0.5
        ez = head_cz + eye_z_off
        parts.append((f"Eye{'L' if s < 0 else 'R'}", eye_ck,
                      ellipsoid(ex, ey, ez, eye_rx, 1.8, eye_rz, seg=36, rings=24)))
        if iris_ck:
            parts.append((f"Iris{'L' if s < 0 else 'R'}", iris_ck,
                          ellipsoid(ex, ey - 0.5, ez - eye_rz * 0.18, eye_rx * 0.68, 1.5, eye_rz * 0.55, seg=28, rings=18)))
        parts.append((f"ShineBig{'L' if s < 0 else 'R'}", shine_ck,
                      ellipsoid(ex + 0.7, ey - 1.35, ez + eye_rz * 0.42, eye_rx * 0.38, 0.75, eye_rz * 0.34, seg=22, rings=14)))
        parts.append((f"ShineSmall{'L' if s < 0 else 'R'}", shine_ck,
                      ellipsoid(ex - 0.65, ey - 1.35, ez - eye_rz * 0.32, eye_rx * 0.22, 0.55, eye_rz * 0.2, seg=18, rings=12)))
        if lash_ck:
            parts.append((f"Lash{'L' if s < 0 else 'R'}", lash_ck,
                          capsule((ex + s * eye_rx * 0.7, ey - 0.6, ez + eye_rz * 0.65),
                                  (ex + s * eye_rx * 1.25, ey + 0.2, ez + eye_rz * 0.9), 0.55, 0.3)))


def add_blush(parts, head_r_x, head_r_y, head_cz, cheek_x=11.0, cheek_z_off=-3.2, ck="pink"):
    for s in (-1, 1):
        cx = s * cheek_x
        cy = -head_r_y * math.sqrt(max(0.15, 1.0 - (cx / head_r_x) ** 2 - (cheek_z_off / head_r_x) ** 2)) + 0.7
        parts.append((f"Blush{'L' if s < 0 else 'R'}", ck,
                      ellipsoid(cx, cy, head_cz + cheek_z_off, 3.0, 1.3, 1.8, seg=28, rings=18, rot_z=s * -0.25)))


def add_bow(parts, cx, cy, cz, scale=1.0, ck="red", prefix="Bow", rot_z=0.0):
    for s in (-1, 1):
        x, y, z = _rotate_xyz(s * 3.8 * scale, 0.0, 0.0, rz=rot_z)
        parts.append((f"{prefix}Wing{'L' if s < 0 else 'R'}", ck,
                      rounded_cone(cx + x, cy + y, cz + z, 2.4 * scale, 4.2 * scale, r_tip=0.8 * scale,
                                   seg=28, rot_y=s * -math.pi / 2, rot_z=rot_z)))
    parts.append((f"{prefix}Knot", ck, ellipsoid(cx, cy, cz, 1.5 * scale, 1.4 * scale, 1.5 * scale, seg=24, rings=16)))


def add_flower(parts, cx, cy, cz, petal_ck="pink", center_ck="gold", scale=1.0, prefix="Flower", rot_x=0.0, rot_y=0.0):
    for i in range(5):
        th = 2.0 * math.pi * i / 5.0
        lx, ly, lz = _rotate_xyz(2.6 * scale * math.cos(th), 0.0, 2.6 * scale * math.sin(th), rx=rot_x, ry=rot_y)
        parts.append((f"{prefix}P{i}", petal_ck,
                      ellipsoid(cx + lx, cy + ly, cz + lz, 1.8 * scale, 1.1 * scale, 1.8 * scale,
                                seg=20, rings=14, rot_x=rot_x, rot_y=rot_y)))
    parts.append((f"{prefix}Ctr", center_ck,
                  ellipsoid(cx, cy - 0.5 * scale, cz, 1.5 * scale, 1.1 * scale, 1.5 * scale, seg=20, rings=14)))


def add_crown(parts, cx, cy, cz, r=7.0, h=6.5, ck="gold", gem_ck="pink"):
    parts.append(("CrownRim", ck, torus(cx, cy, cz, r, 1.3, seg_u=48, seg_v=18)))
    for i in range(5):
        th = 2.0 * math.pi * i / 5.0 - math.pi / 2.0
        px = cx + r * math.cos(th)
        py = cy + r * math.sin(th)
        parts.append((f"CrownTip{i}", ck, rounded_cone(px, py, cz + 0.5, 1.8, h, r_tip=0.7, seg=24)))
        parts.append((f"CrownGem{i}", gem_ck, ellipsoid(px, py, cz + h + 0.6, 1.1, 1.1, 1.1, seg=18, rings=12)))


def add_star(parts, cx, cy, cz, r_outer=4.0, r_inner=1.8, thick=1.3, ck="gold", prefix="Star"):
    meshes = []
    for i in range(5):
        th = 2.0 * math.pi * i / 5.0 + math.pi / 2.0
        px = cx + r_outer * math.cos(th)
        pz = cz + r_outer * math.sin(th)
        meshes.append(capsule((cx, cy, cz), (px, cy, pz), r_inner, 0.55, seg=20, cap_rings=8))
    meshes.append(ellipsoid(cx, cy, cz, r_inner * 1.15, thick, r_inner * 1.15, seg=24, rings=16))
    parts.append((prefix, ck, merge_parts(meshes)))


# ---------------------------------------------------------------------------
# 3MF Writer
# ---------------------------------------------------------------------------

def _fmt(f):
    s = f"{f:.4f}".rstrip("0").rstrip(".")
    return "0" if s == "-0" or s == "" else s


def write_3mf(out_path: Path, title: str, colors: dict, parts: list):
    for _, _, (v, _) in parts:
        for i, (x, y, z) in enumerate(v):
            if z < 0.0:
                v[i] = (x, y, 0.0)

    mat_index = {k: i for i, k in enumerate(colors)}
    objs, comps = [], []
    for oid, (name, ck, (v, t)) in enumerate(parts, start=2):
        vx = "".join(f'<vertex x="{_fmt(x)}" y="{_fmt(y)}" z="{_fmt(z)}"/>' for x, y, z in v)
        tx = "".join(f'<triangle v1="{a}" v2="{b}" v3="{c}"/>' for a, b, c in t)
        objs.append(
            f'<object id="{oid}" name="{name}" type="model" pid="1" pindex="{mat_index[ck]}">'
            f"<mesh><vertices>{vx}</vertices><triangles>{tx}</triangles></mesh></object>"
        )
        comps.append(f'<component objectid="{oid}"/>')

    asm_id = len(parts) + 2
    mats = "".join(f'<base name="{n}" displaycolor="{c}"/>' for n, c in colors.values())
    model = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<model unit="millimeter" xml:lang="en-US" '
        'xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">'
        f'<metadata name="Title">{title}</metadata>'
        f'<resources><basematerials id="1">{mats}</basematerials>'
        + "".join(objs)
        + f'<object id="{asm_id}" name="{title}" type="model"><components>{"".join(comps)}</components></object>'
        f'</resources><build><item objectid="{asm_id}" transform="1 0 0 0 1 0 0 0 1 100 100 0"/></build></model>'
    )
    content_types = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>'
        "</Types>"
    )
    rels = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Target="/3D/3dmodel.model" Id="rel0" '
        'Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>'
        "</Relationships>"
    )

    with zipfile.ZipFile(out_path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", content_types)
        z.writestr("_rels/.rels", rels)
        z.writestr("3D/3dmodel.model", model)

    allv = [p for _, _, (v, _) in parts for p in v]
    xs = [p[0] for p in allv]
    ys = [p[1] for p in allv]
    zs = [p[2] for p in allv]
    total_tris = sum(len(t) for _, _, (_, t) in parts)
    print(
        f"[OK] {out_path.name:22s} | {out_path.stat().st_size // 1024:4d} KB | "
        f"{len(parts):2d} parts | {total_tris:6d} tris | "
        f"size {max(xs)-min(xs):.1f} x {max(ys)-min(ys):.1f} x {max(zs)-min(zs):.1f} mm"
    )
