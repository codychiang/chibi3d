"""
[img2print] 混元 3D 貼圖模組用的光柵化器, 純 PyTorch 版 (不用編譯 CUDA 擴充套件)。

介面與 Hunyuan3D-2 的 custom_rasterizer_kernel (C++/CUDA) 相同:
    rasterize_image(V, F, D, width, height, occlusion_truncation, use_depth_prior)
        V: (N, 4) clip 座標, F: (M, 3) int 三角形
        回傳 findices (H, W) int32 (1 起算, 0 = 沒有三角形), barycentric (H, W, 3) float32 (透視校正)
演算法照原版 rasterizer.cpp:
    - 頂點換成像素座標 sx = (x/w*0.5+0.5)*(W-1)+0.5, sy = (0.5+0.5*y/w)*(H-1)+0.5, 深度 z/w*0.49999+0.5
    - 每個三角形掃過外框, 取像素中心 (px+0.5, py+0.5) 算重心座標, 三個都在 [0,1] 才算在內
    - 深度最小的面勝出 (同深度取編號小的); use_depth_prior 時比 D 淺的跳過
    - 最後重心座標除以 w 再正規化 (透視校正)
用向量化一次處理一大批 (三角形, 像素) 組合, 在 GPU 或 CPU 上都能跑。
"""
import torch


def _screen(V, width, height):
    w = V[:, 3:4]
    sx = (V[:, 0:1] / w * 0.5 + 0.5) * (width - 1) + 0.5
    sy = (0.5 + 0.5 * V[:, 1:2] / w) * (height - 1) + 0.5
    sz = V[:, 2:3] / w * 0.49999 + 0.5
    return torch.cat([sx, sy, sz], 1)


def _area2(ax, ay, bx, by, cx, cy):
    return (cx - ax) * (by - ay) - (bx - ax) * (cy - ay)


def rasterize_image(V, F, D, width, height, occlusion_truncation=1e-6, use_depth_prior=0, max_pairs=12_000_000):
    dev = V.device
    V = V.float()
    F = F.long()
    S = _screen(V, width, height)
    t0, t1, t2 = S[F[:, 0]], S[F[:, 1]], S[F[:, 2]]
    xmin = torch.minimum(torch.minimum(t0[:, 0], t1[:, 0]), t2[:, 0])
    xmax = torch.maximum(torch.maximum(t0[:, 0], t1[:, 0]), t2[:, 0])
    ymin = torch.minimum(torch.minimum(t0[:, 1], t1[:, 1]), t2[:, 1])
    ymax = torch.maximum(torch.maximum(t0[:, 1], t1[:, 1]), t2[:, 1])
    # 原版: for (int px = x_min; px < x_max + 1; ++px) -> int 截斷
    x0 = xmin.trunc().long().clamp(0, width - 1)
    x1 = (xmax + 1).ceil().long() - 1  # 最後一個 px 滿足 px < x_max + 1
    y0 = ymin.trunc().long().clamp(0, height - 1)
    y1 = (ymax + 1).ceil().long() - 1
    x1 = x1.clamp(max=width - 1)
    y1 = y1.clamp(max=height - 1)
    bw = (x1 - x0 + 1).clamp(min=0)
    bh = (y1 - y0 + 1).clamp(min=0)
    cnt = bw * bh
    valid = (cnt > 0) & (xmax >= 0) & (ymax >= 0) & (xmin < width) & (ymin < height)

    npix = width * height
    BIG = torch.tensor(float("inf"), device=dev)
    zbest = torch.full((npix,), float("inf"), device=dev)
    fbest = torch.full((npix,), -1, dtype=torch.long, device=dev)
    dprior = None
    if use_depth_prior and D is not None and D.numel() == npix:
        dprior = D.reshape(-1).float() * 0.49999 + 0.5 + occlusion_truncation

    faces = torch.nonzero(valid).squeeze(1)
    csum = torch.cumsum(cnt[faces], 0)
    start = 0
    while start < len(faces):
        # 一批三角形, 讓 (三角形, 像素) 組合數不超過 max_pairs
        base = csum[start - 1] if start > 0 else torch.tensor(0, device=dev)
        end = int(torch.searchsorted(csum, base + max_pairs, right=True))
        end = max(end, start + 1)
        fi = faces[start:end]
        c = cnt[fi]
        rep = torch.repeat_interleave(torch.arange(len(fi), device=dev), c)
        off = torch.arange(int(c.sum()), device=dev) - torch.repeat_interleave(torch.cumsum(c, 0) - c, c)
        f = fi[rep]
        px = x0[f] + off % bw[f]
        py = y0[f] + off // bw[f]
        qx, qy = px.float() + 0.5, py.float() + 0.5
        a, b, cc = t0[f], t1[f], t2[f]
        area = _area2(a[:, 0], a[:, 1], b[:, 0], b[:, 1], cc[:, 0], cc[:, 1])
        beta = _area2(a[:, 0], a[:, 1], qx, qy, cc[:, 0], cc[:, 1])
        gamma = _area2(a[:, 0], a[:, 1], b[:, 0], b[:, 1], qx, qy)
        ok = area != 0
        inv = torch.where(ok, 1.0 / torch.where(ok, area, torch.ones_like(area)), torch.zeros_like(area))
        beta, gamma = beta * inv, gamma * inv
        alpha = 1.0 - beta - gamma
        inside = ok & (alpha >= 0) & (alpha <= 1) & (beta >= 0) & (beta <= 1) & (gamma >= 0) & (gamma <= 1)
        depth = alpha * a[:, 2] + beta * b[:, 2] + gamma * cc[:, 2]
        pix = py * width + px
        if dprior is not None:
            inside &= ~(depth < dprior[pix])
        pix, depth, f = pix[inside], depth[inside], f[inside]
        # 原版把深度量化成 depth * 2^18 再比 (同深度取編號小的), 這裡照做
        zq = torch.floor(depth * (2 << 17))
        zcur = torch.full((npix,), float("inf"), device=dev).scatter_reduce(0, pix, zq, "amin")
        win = zq == zcur[pix]
        fcur = torch.full((npix,), 1 << 62, dtype=torch.long, device=dev).scatter_reduce(0, pix[win], f[win], "amin")
        better = (zcur < zbest) | ((zcur == zbest) & (fcur < torch.where(fbest >= 0, fbest, fcur + 1)))
        better &= torch.isfinite(zcur)
        zbest = torch.where(better, zcur, zbest)
        fbest = torch.where(better, fcur, fbest)
        start = end

    findices = (fbest + 1).clamp(min=0).to(torch.int32).reshape(height, width)
    bary = torch.zeros((npix, 3), device=dev)
    hit = torch.nonzero(fbest >= 0).squeeze(1)
    if len(hit):
        f = fbest[hit]
        qx = (hit % width).float() + 0.5
        qy = (hit // width).float() + 0.5
        a, b, cc = S[F[f, 0]], S[F[f, 1]], S[F[f, 2]]
        area = _area2(a[:, 0], a[:, 1], b[:, 0], b[:, 1], cc[:, 0], cc[:, 1])
        beta = _area2(a[:, 0], a[:, 1], qx, qy, cc[:, 0], cc[:, 1]) / area
        gamma = _area2(a[:, 0], a[:, 1], b[:, 0], b[:, 1], qx, qy) / area
        alpha = 1.0 - beta - gamma
        w0, w1, w2 = V[F[f, 0], 3], V[F[f, 1], 3], V[F[f, 2], 3]
        bc = torch.stack([alpha / w0, beta / w1, gamma / w2], 1)
        bc = bc / bc.sum(1, keepdim=True)
        bary[hit] = bc
    return [findices, bary.reshape(height, width, 3)]
