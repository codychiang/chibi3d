"""
產生 Chibi3D Direct 的圖示 (Pillow): 粉紫漸層圓角方塊 + Q 版大頭 (貓耳、瀏海、大眼睛、腮紅)。
輸出:
  web_app/web/favicon.png   網頁分頁圖示 (256)
  web_app/web/icon.png      512
  chibi3d.ico               Windows 捷徑用 (16~256 多尺寸)
用法: python tools/make_icon.py   (系統 Python 或 venv 都可以, 要有 Pillow)
"""
import os

from PIL import Image, ImageDraw, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
S = 1024  # 先畫大張再縮小, 邊緣才平滑


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(len(a)))


def draw():
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    # 背景: 斜向漸層 (粉紅 -> 紫), 圓角方塊
    grad = Image.new("RGBA", (S, S))
    gp = grad.load()
    c1, c2 = (244, 114, 182, 255), (167, 139, 250, 255)
    for y in range(S):
        for x in range(0, S, 4):
            c = lerp(c1, c2, (x + y) / (2 * S))
            for k in range(4):
                gp[x + k, y] = c
    mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(mask).rounded_rectangle([24, 24, S - 24, S - 24], radius=230, fill=255)
    img.paste(grad, (0, 0), mask)

    d = ImageDraw.Draw(img)
    skin, hair, dark = (255, 228, 210), (74, 52, 46), (42, 30, 30)
    cx, cy, r = S // 2, 560, 330

    # 陰影
    sh = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse([cx - r + 10, cy - r + 40, cx + r + 10, cy + r + 40], fill=(60, 20, 80, 90))
    img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(28)))
    d = ImageDraw.Draw(img)

    # 貓耳 (頭髮色) + 內耳
    for s in (-1, 1):
        ex = cx + s * 215
        d.polygon([(ex - 120, cy - 200), (ex + s * 40, cy - r - 120), (ex + 120, cy - 200)], fill=hair)
        d.polygon([(ex - 62, cy - 215), (ex + s * 30, cy - r - 50), (ex + 62, cy - 215)], fill=(248, 160, 190))
    # 頭
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=skin)
    # 頭髮: 上半圓 + 波浪瀏海
    hair_l = Image.new("L", (S, S), 0)
    hd = ImageDraw.Draw(hair_l)
    hd.ellipse([cx - r - 14, cy - r - 18, cx + r + 14, cy + r - 10], fill=255)
    cut = Image.new("L", (S, S), 0)
    cd = ImageDraw.Draw(cut)
    cd.rectangle([0, cy - 110, S, S], fill=255)
    hair_l = Image.composite(Image.new("L", (S, S), 0), hair_l, cut)
    side = ImageDraw.Draw(hair_l)
    for i in range(-2, 3):  # 瀏海: 往下垂的一撮一撮
        bx = cx + i * 120
        side.pieslice([bx - 70, cy - 200, bx + 70, cy - 20], 0, 180, fill=255)
    for s in (-1, 1):  # 兩側鬢角: 從頭頂一路垂到臉頰旁
        x0 = cx + s * (r - 10)
        side.polygon([(x0 - s * 90, cy - 150), (x0 - s * 40, cy - 230), (x0 + s * 8, cy - 130),
                      (x0 + s * 22, cy - 40), (x0 + s * 10, cy + 170),
                      (x0 - s * 40, cy + 170)], fill=255)
        side.ellipse([x0 - s * 40 - 32 if s > 0 else x0 - s * 40 - 32, cy + 140, x0 + 32 - s * 40 + s * 25, cy + 200], fill=255)
    hair_l = Image.composite(hair_l, Image.new("L", (S, S), 0),
                             Image.eval(mask, lambda v: v))  # 不超出背景
    img.paste(Image.new("RGBA", (S, S), hair + (255,)), (0, 0), hair_l)
    d = ImageDraw.Draw(img)
    # 頭髮反光
    d.arc([cx - r + 70, cy - r + 40, cx + r - 70, cy + r - 160], 205, 245, fill=(120, 92, 82), width=22)

    # 眼睛
    for s in (-1, 1):
        ex, ey = cx + s * 130, cy + 70
        d.ellipse([ex - 62, ey - 82, ex + 62, ey + 82], fill=dark)
        d.ellipse([ex - 40, ey + 10, ex + 40, ey + 66], fill=(110, 70, 160))
        d.ellipse([ex - 38 - s * 6, ey - 60, ex + 6 - s * 6, ey - 16], fill=(255, 255, 255))
        d.ellipse([ex + 14, ey + 24, ex + 34, ey + 44], fill=(255, 255, 255))
        # 腮紅
        bx, by = cx + s * 225, cy + 175
        d.ellipse([bx - 58, by - 30, bx + 58, by + 30], fill=(247, 161, 181))
    # 嘴巴 (ω)
    my = cy + 190
    d.arc([cx - 52, my - 30, cx, my + 22], 10, 170, fill=(150, 50, 60), width=14)
    d.arc([cx, my - 30, cx + 52, my + 22], 10, 170, fill=(150, 50, 60), width=14)
    # 「3D」小角標
    d.rounded_rectangle([S - 330, S - 250, S - 70, S - 80], radius=60, fill=(255, 255, 255, 235))
    try:
        from PIL import ImageFont
        font = ImageFont.truetype("seguibl.ttf", 130)
    except Exception:
        font = None
    if font:
        d.text((S - 200, S - 165), "3D", font=font, fill=(150, 70, 200), anchor="mm")
    return img


def main():
    img = draw()
    web = os.path.join(ROOT, "web_app", "web")
    img.resize((512, 512), Image.LANCZOS).save(os.path.join(web, "icon.png"))
    img.resize((256, 256), Image.LANCZOS).save(os.path.join(web, "favicon.png"))
    img.save(os.path.join(ROOT, "chibi3d.ico"), sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    print("ok")


if __name__ == "__main__":
    main()
