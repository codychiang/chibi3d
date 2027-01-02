"""Generate an original multi-color puffball character as a 3MF file.

Design: light chick-yellow glossy round body, small pointed beak, sprout on top, stubby arms, orange feet,
big oval eyes with highlights. Units: mm. Bottom sits flat on z=0.
"""
import math
import zipfile
from pathlib import Path

OUT = Path(__file__).with_name("puffball.3mf")

COLORS = {
    "body":   ("ChickYellow", "#FFE58A"),
    "feet":   ("Orange", "#F28C38"),
    "beak":   ("BeakOrange", "#FF9F1C"),
    "eye":    ("Black",  "#1A1A1A"),
    "shine":  ("White",  "#FFFFFF"),
    "leaf":   ("Green",  "#2E9E4F"),
}
MAT_INDEX = {k: i for i, k in enumerate(COLORS)}


def ellipsoid(cx, cy, cz, rx, ry, rz, seg=48, rings=32, rot_z=0.0, tilt_x=0.0):
    verts, tris = [], []
    cr, sr = math.cos(rot_z), math.sin(rot_z)
    ct, st = math.cos(tilt_x), math.sin(tilt_x)
    for i in range(rings + 1):
        phi = math.pi * i / rings
        for j in range(seg):
            th = 2 * math.pi * j / seg
            x = rx * math.sin(phi) * math.cos(th)
            y = ry * math.sin(phi) * math.sin(th)
            z = rz * math.cos(phi)
            # tilt around X, then rotate around Z
            y, z = y * ct - z * st, y * st + z * ct
            x, y = x * cr - y * sr, x * sr + y * cr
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


def cone_y(cx, cz, y_base, length, r, seg=32):
    """Cone pointing toward -Y, base at y_base, tip at y_base - length."""
    verts = [(cx + r * math.cos(2 * math.pi * j / seg), y_base,
              cz + r * math.sin(2 * math.pi * j / seg)) for j in range(seg)]
    verts += [(cx, y_base - length, cz), (cx, y_base, cz)]
    tip, bc = seg, seg + 1
    tris = []
    for j in range(seg):
        k = (j + 1) % seg
        tris.append((j, tip, k))
        tris.append((bc, j, k))
    return verts, tris


def cylinder(cx, cy, z0, z1, r, seg=24):
    verts = []
    for z in (z0, z1):
        for j in range(seg):
            th = 2 * math.pi * j / seg
            verts.append((cx + r * math.cos(th), cy + r * math.sin(th), z))
    verts += [(cx, cy, z0), (cx, cy, z1)]
    bc, tc = 2 * seg, 2 * seg + 1
    tris = []
    for j in range(seg):
        k = (j + 1) % seg
        tris += [(j, k, seg + k), (j, seg + k, seg + j)]
        tris.append((bc, k, j))
        tris.append((tc, seg + j, seg + k))
    return verts, tris


R = 22.0          # body radius
BZ = R + 4.0      # body center height (feet lift it a bit)

parts = []  # (name, color_key, (verts, tris))
parts.append(("Body", "body", ellipsoid(0, 0, BZ, R, R, R * 0.97, 128, 96)))

# Feet (front-facing direction = -Y)
for s in (-1, 1):
    parts.append((f"Foot{'L' if s < 0 else 'R'}", "feet",
                  ellipsoid(s * 10, -3, 3.5, 8.5, 11, 6.0, 40, 24, rot_z=s * 0.25)))

# Arms
for s in (-1, 1):
    parts.append((f"Arm{'L' if s < 0 else 'R'}", "body",
                  ellipsoid(s * (R - 1), -2, BZ - 2, 6.5, 5.5, 8.0, 32, 20, tilt_x=0.0)))

# Eyes: tall ovals on the front surface
for s in (-1, 1):
    ex = s * 6.5
    ey = -math.sqrt(R**2 - ex**2 - 4**2) + 0.6
    parts.append((f"Eye{'L' if s < 0 else 'R'}", "eye",
                  ellipsoid(ex, ey, BZ + 4, 2.8, 2.0, 5.2, 32, 20)))
    parts.append((f"Shine{'L' if s < 0 else 'R'}", "shine",
                  ellipsoid(ex + 0.6, ey - 1.6, BZ + 6.2, 1.1, 0.8, 1.6, 20, 12)))

# Small pointed beak, between and just below the eyes
BEAK_Z = BZ - 1.5
beak_y = -math.sqrt(R**2 - (BEAK_Z - BZ) ** 2 / 0.97**2) + 1.2  # sink base into body
parts.append(("Beak", "beak", cone_y(0, BEAK_Z, beak_y, 5.0, 2.6)))

# Sprout on top: stem + two leaves
top = BZ + R * 0.97
parts.append(("Stem", "leaf", cylinder(0, 0, top - 2, top + 7, 1.4)))
for s in (-1, 1):
    parts.append((f"Leaf{'L' if s < 0 else 'R'}", "leaf",
                  ellipsoid(s * 5.0, 0, top + 8, 5.5, 2.6, 1.6, 32, 16)))

# Flatten bottom: clamp everything to z >= 0
for _, _, (v, _) in parts:
    for i, (x, y, z) in enumerate(v):
        if z < 0:
            v[i] = (x, y, 0.0)


def fmt(f):
    return f"{f:.4f}".rstrip("0").rstrip(".")


objs = []
comps = []
for oid, (name, ck, (v, t)) in enumerate(parts, start=2):
    vx = "".join(f'<vertex x="{fmt(x)}" y="{fmt(y)}" z="{fmt(z)}"/>' for x, y, z in v)
    tx = "".join(f'<triangle v1="{a}" v2="{b}" v3="{c}"/>' for a, b, c in t)
    objs.append(
        f'<object id="{oid}" name="{name}" type="model" pid="1" pindex="{MAT_INDEX[ck]}">'
        f"<mesh><vertices>{vx}</vertices><triangles>{tx}</triangles></mesh></object>"
    )
    comps.append(f'<component objectid="{oid}"/>')

asm_id = len(parts) + 2
mats = "".join(f'<base name="{n}" displaycolor="{c}"/>' for n, c in COLORS.values())
model = (
    '<?xml version="1.0" encoding="UTF-8"?>'
    '<model unit="millimeter" xml:lang="en-US" '
    'xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">'
    '<metadata name="Title">Puffball Sprout</metadata>'
    f'<resources><basematerials id="1">{mats}</basematerials>'
    + "".join(objs)
    + f'<object id="{asm_id}" name="Puffball" type="model"><components>{"".join(comps)}</components></object>'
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

with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
    z.writestr("[Content_Types].xml", content_types)
    z.writestr("_rels/.rels", rels)
    z.writestr("3D/3dmodel.model", model)

allv = [p for _, _, (v, _) in parts for p in v]
for i, axis in enumerate("XYZ"):
    lo, hi = min(p[i] for p in allv), max(p[i] for p in allv)
    print(f"{axis}: {lo:.1f} .. {hi:.1f} ({hi - lo:.1f} mm)")
print(f"Wrote {OUT} ({OUT.stat().st_size // 1024} KB, {len(parts)} parts)")
