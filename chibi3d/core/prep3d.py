"""
轉 3D 之前整理概念圖 (在 venv 裡執行, 幾秒)。

生圖模型常常不聽「白底、單一角色」: 旁邊多一隻小角色、地上有草和乾草、主角偏一邊。
這些雜物去背時常被一起切進 3D 模型。這裡:
  1. 用小型去背模型 (u2netp, 5 MB, CPU 約 1 秒) 找出各個分開的物體, 最大的那塊是主角
  2. 只留主角, 和落在主角範圍內的小塊 (手上拿的東西、分開的耳朵尖等);
     旁邊另外的角色 (超過主角 6%)、範圍外的雜物 -> 用周圍背景補掉 (OpenCV inpaint)
  3. 以主角為中心裁成正方形, 四周留白, 存成 <原檔名>_clean.png
用的還是原圖的像素 (邊緣精細的去背交給後面的 img2print), 所以小模型的粗略輪廓不影響品質。

用法: prep3d.py 概念圖.png [--margin 0.12]
進度用 core/worker.py 回報, 結果: {"path": 整理後的圖, "removed": 拿掉幾塊, "kept": 留下幾塊}
"""
import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import chibi_common as cc  # noqa: E402,F401  (把 imgTo3d/core 加進 sys.path)
from worker import report_detail, report_result, report_step  # noqa: E402

FAST_MASK_MODEL = "u2netp"  # 只要粗略輪廓 (評分、找物體); 預設的 BRIA 模型在 CPU 上一張要 45 秒以上


def mask_session(report=print):
    """小型去背模型 (第一次使用會下載約 5 MB 到 U2NET_HOME)"""
    from rembg import new_session
    home = os.environ.get("U2NET_HOME") or os.path.join(os.path.expanduser("~"), ".u2net")
    if not os.path.isfile(os.path.join(home, "models", FAST_MASK_MODEL, FAST_MASK_MODEL + ".onnx")) \
            and not os.path.isfile(os.path.join(home, FAST_MASK_MODEL + ".onnx")):
        report("【下載】小型去背模型（約 5 MB）…")
    return new_session(FAST_MASK_MODEL)


def clean_path(img_path):
    stem, _ = os.path.splitext(img_path)
    return stem + "_clean.png"


def prepare(img, session, margin=0.12):
    """PIL 圖 -> (整理後的 PIL 圖, 拿掉幾塊, 留下幾塊)"""
    import numpy as np
    from PIL import Image
    from rembg import remove
    from scipy import ndimage

    rgb = img.convert("RGB")
    solid = np.array(remove(rgb, session=session))[:, :, 3] > 128
    h, w = solid.shape
    lab, n = ndimage.label(solid)
    if n == 0:
        raise RuntimeError("找不到主體（去背後是空的）")
    sizes = np.bincount(lab.ravel())[1:]
    main = int(np.argmax(sizes)) + 1
    ys, xs = np.where(lab == main)
    # 主角範圍往外放 10%: 落在裡面的小塊 (手上的東西) 留著
    py, px = 0.10 * (ys.max() - ys.min()), 0.10 * (xs.max() - xs.min())
    y0, y1, x0, x1 = ys.min() - py, ys.max() + py, xs.min() - px, xs.max() + px
    keep = np.zeros(n + 1, bool)
    keep[main] = True
    for i, sl in enumerate(ndimage.find_objects(lab), start=1):
        # 太大的 (超過主角 6%) 通常是另一個角色
        if i == main or sizes[i - 1] > 0.06 * sizes[main - 1]:
            continue
        cy, cx = (sl[0].start + sl[0].stop) / 2, (sl[1].start + sl[1].stop) / 2
        if y0 <= cy <= y1 and x0 <= cx <= x1:
            keep[i] = True
    drop = ~keep
    drop[0] = False
    removed = int((drop[1:] & (sizes >= 0.0005 * h * w)).sum())  # 只算有意義的大小

    a = np.asarray(rgb).copy()
    # 背景色: 圖片外框一圈的中位數 (通常是白色或淡灰色)
    border = np.concatenate([a[0], a[-1], a[:, 0], a[:, -1]])
    bg = np.median(border, axis=0).astype(np.uint8)
    kept_px = keep[lab] & (lab > 0)
    gone = ndimage.binary_dilation(drop[lab], iterations=6) & ~ndimage.binary_dilation(kept_px, iterations=2)
    if gone.any():
        try:  # 用周圍的背景補起來 (塗成單色的話, 那塊色塊可能被 3D 模型當成物體)
            import cv2
            a = cv2.inpaint(a, gone.astype(np.uint8) * 255, 7, cv2.INPAINT_TELEA)
        except ImportError:
            a[gone] = bg

    # 以留下的部分為中心裁成正方形, 四周留白 margin (超出原圖的地方補背景色)
    yy, xx = np.where(kept_px)
    top, bottom, left, right = yy.min(), yy.max() + 1, xx.min(), xx.max() + 1
    side = int(max(bottom - top, right - left) / (1 - 2 * margin))
    cy, cx = (top + bottom) // 2, (left + right) // 2
    canvas = Image.new("RGB", (side, side), tuple(int(v) for v in bg))
    canvas.paste(Image.fromarray(a), (side // 2 - cx, side // 2 - cy))
    size = max(img.width, 512)
    return canvas.resize((size, size), Image.LANCZOS), removed, int(keep[1:].sum())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("image")
    ap.add_argument("--margin", type=float, default=0.12)
    a = ap.parse_args()
    from PIL import Image
    report_step(1, 2, "整理概念圖：載入小型去背模型")
    session = mask_session(report_detail)
    report_step(2, 2, "整理概念圖：只留主角、置中")
    out, removed, kept = prepare(Image.open(a.image), session, a.margin)
    path = clean_path(a.image)
    out.save(path)
    report_detail(f"整理完成：拿掉 {removed} 個多餘的物體" if removed else "整理完成：沒有多餘的物體，只重新置中")
    report_result({"path": path, "removed": removed, "kept": kept})


if __name__ == "__main__":
    main()
