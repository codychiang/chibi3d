from typing import Callable, Optional, Tuple

import numpy as np
import torch
import torch.nn as nn

# [img2print] 原本用 torchmcubes (要自己編譯 CUDA 擴充, Windows / Python 3.14 裝不起來),
# 改用 scikit-image 的 marching cubes。skimage 回傳 (i, j, k) 陣列索引順序, torchmcubes 回傳
# (k, j, i); 這裡先轉成 torchmcubes 的順序, 讓下方原本的 [2, 1, 0] 交換維持不變。
from skimage import measure


def marching_cubes(level: torch.Tensor, threshold: float):
    vol = level.detach().float().cpu().numpy()
    if not (vol.min() < threshold < vol.max()):
        raise RuntimeError("模型沒有產生任何形狀 (密度場沒有跨過門檻)，請換一張主體更清楚的圖片")
    # 外圍補一圈「外部」, 碰到邊界的表面也會被封起來 -> 水密網格 (3D 列印需要)
    vol = np.pad(vol, 1, constant_values=min(float(vol.min()), threshold - 1.0))
    verts, faces, _, _ = measure.marching_cubes(vol, threshold, allow_degenerate=False)
    verts = np.clip(verts - 1.0, 0, level.shape[0] - 1)
    return (torch.from_numpy(verts[:, [2, 1, 0]].copy()).float(),
            torch.from_numpy(faces.astype(np.int64)))


class IsosurfaceHelper(nn.Module):
    points_range: Tuple[float, float] = (0, 1)

    @property
    def grid_vertices(self) -> torch.FloatTensor:
        raise NotImplementedError


class MarchingCubeHelper(IsosurfaceHelper):
    def __init__(self, resolution: int) -> None:
        super().__init__()
        self.resolution = resolution
        self.mc_func: Callable = marching_cubes
        self._grid_vertices: Optional[torch.FloatTensor] = None

    @property
    def grid_vertices(self) -> torch.FloatTensor:
        if self._grid_vertices is None:
            # keep the vertices on CPU so that we can support very large resolution
            x, y, z = (
                torch.linspace(*self.points_range, self.resolution),
                torch.linspace(*self.points_range, self.resolution),
                torch.linspace(*self.points_range, self.resolution),
            )
            x, y, z = torch.meshgrid(x, y, z, indexing="ij")
            verts = torch.cat(
                [x.reshape(-1, 1), y.reshape(-1, 1), z.reshape(-1, 1)], dim=-1
            ).reshape(-1, 3)
            self._grid_vertices = verts
        return self._grid_vertices

    def forward(
        self,
        level: torch.FloatTensor,
    ) -> Tuple[torch.FloatTensor, torch.LongTensor]:
        level = -level.view(self.resolution, self.resolution, self.resolution)
        v_pos, t_pos_idx = self.mc_func(level.detach(), 0.0)
        v_pos = v_pos[..., [2, 1, 0]]
        v_pos = v_pos / (self.resolution - 1.0)
        return v_pos.to(level.device), t_pos_idx.to(level.device)
