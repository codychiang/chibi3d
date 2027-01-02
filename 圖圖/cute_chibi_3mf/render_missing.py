"""Render missing PNG previews in parallel using ProcessPoolExecutor."""

import os
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from render_previews import render_3mf

OUT_DIR = Path(__file__).parent / "3mf"


def _worker(mf_path_str: str):
    p = Path(mf_path_str)
    render_3mf(p, p.with_suffix(".png"), size=1024)
    return p.name


if __name__ == "__main__":
    missing = [str(p) for p in sorted(OUT_DIR.glob("*.3mf")) if not p.with_suffix(".png").exists()]
    print(f"Rendering {len(missing)} missing PNG previews...")
    workers = min(8, os.cpu_count() or 4)
    with ProcessPoolExecutor(max_workers=workers) as ex:
        for i, name in enumerate(ex.map(_worker, missing), 1):
            if i % 10 == 0 or i == len(missing):
                print(f"Progress: {i}/{len(missing)} ({name})")
