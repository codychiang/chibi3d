"""Render high-quality smooth-shaded 3D preview PNGs for .3mf files."""

import math
import sys
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

import numpy as np
from PIL import Image

OUT_DIR = Path(__file__).parent / "3mf"
OUT_DIR.mkdir(exist_ok=True)
NS = {"m": "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"}


def _hex_to_rgb(h: str):
    h = h.lstrip("#")
    return np.array([int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)], dtype=np.float32) / 255.0


def load_3mf_meshes(path: Path):
    with zipfile.ZipFile(path) as z:
        root = ET.fromstring(z.read("3D/3dmodel.model"))

    colors = []
    for base in root.findall(".//m:basematerials/m:base", NS):
        colors.append(_hex_to_rgb(base.attrib["displaycolor"]))

    meshes = []
    for obj in root.findall(".//m:object", NS):
        mesh = obj.find("m:mesh", NS)
        if mesh is None:
            continue
        pindex = int(obj.attrib.get("pindex", "0"))
        color = colors[pindex] if pindex < len(colors) else np.array([0.8, 0.8, 0.8], dtype=np.float32)

        verts = np.array(
            [(float(v.attrib["x"]), float(v.attrib["y"]), float(v.attrib["z"]))
             for v in mesh.findall("m:vertices/m:vertex", NS)],
            dtype=np.float32,
        )
        tris = np.array(
            [(int(t.attrib["v1"]), int(t.attrib["v2"]), int(t.attrib["v3"]))
             for t in mesh.findall("m:triangles/m:triangle", NS)],
            dtype=np.int32,
        )
        meshes.append((verts, tris, color))
    return meshes


def _compute_vertex_normals(verts: np.ndarray, tris: np.ndarray) -> np.ndarray:
    """Compute area-weighted smooth vertex normals for a mesh."""
    v0 = verts[tris[:, 0]]
    v1 = verts[tris[:, 1]]
    v2 = verts[tris[:, 2]]
    fn = np.cross(v1 - v0, v2 - v0)

    vn = np.zeros_like(verts)
    np.add.at(vn, tris[:, 0], fn)
    np.add.at(vn, tris[:, 1], fn)
    np.add.at(vn, tris[:, 2], fn)

    q = np.round(verts * 1000.0).astype(np.int64)
    _, inv = np.unique(q, axis=0, return_inverse=True)
    merged = np.zeros((inv.max() + 1, 3), dtype=np.float32)
    np.add.at(merged, inv, vn)
    vn = merged[inv]

    lengths = np.linalg.norm(vn, axis=1, keepdims=True) + 1e-8
    return vn / lengths


def render_3mf(path: Path, out_png: Path, size: int = 1024):
    meshes = load_3mf_meshes(path)

    all_v, all_vn, all_t, all_c = [], [], [], []
    v_offset = 0
    for verts, tris, color in meshes:
        vn = _compute_vertex_normals(verts, tris)
        all_v.append(verts)
        all_vn.append(vn)
        all_t.append(tris + v_offset)
        all_c.append(np.tile(color, (len(tris), 1)))
        v_offset += len(verts)

    V = np.vstack(all_v)
    VN = np.vstack(all_vn)
    T = np.vstack(all_t)
    C = np.vstack(all_c)

    vmin, vmax = V.min(axis=0), V.max(axis=0)
    center = (vmin + vmax) * 0.5
    Vc = V - center
    extent = np.linalg.norm(vmax - vmin)

    yaw = math.radians(-22.0)
    pitch = math.radians(18.0)
    cy, sy = math.cos(yaw), math.sin(yaw)
    cp, sp = math.cos(pitch), math.sin(pitch)

    def rot_cam(arr):
        x1 = arr[:, 0] * cy - arr[:, 1] * sy
        y1 = arr[:, 0] * sy + arr[:, 1] * cy
        z1 = arr[:, 2]
        return np.stack([x1, y1 * cp - z1 * sp, y1 * sp + z1 * cp], axis=1)

    V_cam = rot_cam(Vc)
    N_cam = rot_cam(VN)

    cam_dist = extent * 1.95
    z_depth = cam_dist + V_cam[:, 1]
    scale = (size * 0.84) / (extent * 0.72) * cam_dist
    sx = size * 0.5 + (V_cam[:, 0] / z_depth) * scale
    sy_img = size * 0.52 - (V_cam[:, 2] / z_depth) * scale

    p0 = np.stack([sx[T[:, 0]], sy_img[T[:, 0]]], axis=1)
    p1 = np.stack([sx[T[:, 1]], sy_img[T[:, 1]]], axis=1)
    p2 = np.stack([sx[T[:, 2]], sy_img[T[:, 2]]], axis=1)

    d0 = z_depth[T[:, 0]]
    d1 = z_depth[T[:, 1]]
    d2 = z_depth[T[:, 2]]

    n0 = N_cam[T[:, 0]]
    n1 = N_cam[T[:, 1]]
    n2 = N_cam[T[:, 2]]

    area = (p1[:, 0] - p0[:, 0]) * (p2[:, 1] - p0[:, 1]) - (p1[:, 1] - p0[:, 1]) * (p2[:, 0] - p0[:, 0])
    front = area < -1e-4

    p0, p1, p2 = p0[front], p1[front], p2[front]
    d0, d1, d2 = d0[front], d1[front], d2[front]
    n0, n1, n2 = n0[front], n1[front], n2[front]
    area = area[front]
    C = C[front]

    key_dir = np.array([0.45, -0.75, 0.48], dtype=np.float32)
    key_dir /= np.linalg.norm(key_dir)
    fill_dir = np.array([-0.65, -0.55, 0.25], dtype=np.float32)
    fill_dir /= np.linalg.norm(fill_dir)
    rim_dir = np.array([0.0, 0.75, 0.66], dtype=np.float32)
    rim_dir /= np.linalg.norm(rim_dir)
    half_vec = key_dir + np.array([0.0, -1.0, 0.0], dtype=np.float32)
    half_vec /= np.linalg.norm(half_vec)

    yy = np.linspace(0.0, 1.0, size, dtype=np.float32)[:, None]
    top_bg = np.array([0.96, 0.97, 0.99], dtype=np.float32)
    bot_bg = np.array([0.85, 0.88, 0.93], dtype=np.float32)
    bg = top_bg * (1.0 - yy) + bot_bg * yy
    img = np.broadcast_to(bg[:, None, :], (size, size, 3)).copy()
    zbuf = np.full((size, size), np.inf, dtype=np.float32)

    for i in range(len(p0)):
        x0, y0 = p0[i]
        x1t, y1t = p1[i]
        x2, y2 = p2[i]

        minx = max(0, int(math.floor(min(x0, x1t, x2))))
        maxx = min(size - 1, int(math.ceil(max(x0, x1t, x2))))
        miny = max(0, int(math.floor(min(y0, y1t, y2))))
        maxy = min(size - 1, int(math.ceil(max(y0, y1t, y2))))
        if minx > maxx or miny > maxy:
            continue

        xs = np.arange(minx, maxx + 1, dtype=np.float32) + 0.5
        ys = np.arange(miny, maxy + 1, dtype=np.float32) + 0.5
        gx, gy = np.meshgrid(xs, ys)

        w0 = ((x1t - gx) * (y2 - gy) - (y1t - gy) * (x2 - gx)) / area[i]
        w1 = ((x2 - gx) * (y0 - gy) - (y2 - gy) * (x0 - gx)) / area[i]
        w2 = 1.0 - w0 - w1

        inside = (w0 >= 0.0) & (w1 >= 0.0) & (w2 >= 0.0)
        if not np.any(inside):
            continue

        depth = w0 * d0[i] + w1 * d1[i] + w2 * d2[i]
        sub_z = zbuf[miny:maxy + 1, minx:maxx + 1]
        mask = inside & (depth < sub_z)
        if not np.any(mask):
            continue

        sub_z[mask] = depth[mask]
        nx = w0[mask] * n0[i, 0] + w1[mask] * n1[i, 0] + w2[mask] * n2[i, 0]
        ny = w0[mask] * n0[i, 1] + w1[mask] * n1[i, 1] + w2[mask] * n2[i, 1]
        nz = w0[mask] * n0[i, 2] + w1[mask] * n1[i, 2] + w2[mask] * n2[i, 2]
        nlen = np.sqrt(nx * nx + ny * ny + nz * nz) + 1e-8
        nx /= nlen
        ny /= nlen
        nz /= nlen

        dk = np.clip(nx * key_dir[0] + ny * key_dir[1] + nz * key_dir[2], 0.0, 1.0)
        df = np.clip(nx * fill_dir[0] + ny * fill_dir[1] + nz * fill_dir[2], 0.0, 1.0)
        dr = np.clip(nx * rim_dir[0] + ny * rim_dir[1] + nz * rim_dir[2], 0.0, 1.0)
        dh = np.clip(nx * half_vec[0] + ny * half_vec[1] + nz * half_vec[2], 0.0, 1.0)
        spec = (dh ** 36) * 0.24

        shade = (0.35 + 0.56 * dk + 0.22 * df)[:, None]
        px_col = C[i][None, :] * shade + spec[:, None] + (0.10 * dr)[:, None]
        img[miny:maxy + 1, minx:maxx + 1][mask] = np.clip(px_col, 0.0, 1.0)

    out_size = size // 2
    pil_img = Image.fromarray((np.clip(img, 0.0, 1.0) * 255).astype(np.uint8), mode="RGB")
    pil_img = pil_img.resize((out_size, out_size), Image.Resampling.LANCZOS)
    pil_img.save(out_png)
    print(f"[PNG] {out_png.name} ({out_size}x{out_size})")


if __name__ == "__main__":
    targets = [Path(a) for a in sys.argv[1:]] if len(sys.argv) > 1 else sorted(OUT_DIR.glob("*.3mf"))
    for p in targets:
        render_3mf(p, p.with_suffix(".png"), size=1024)
