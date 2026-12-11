"""
產生 Chibi3D Studio 的圖示 (原創: 粉紫漸層圓角方塊 + Q 版大頭 + 熱床格線)。需要 Pillow (venv 裡有)。

  <venv>\\Scripts\\python.exe md\\make_icon.py

輸出:
  web_app/web/icon.png       512×512, 網頁 / Edge App 視窗圖示
  web_app/web/favicon.ico    16~256 多尺寸
  chibi3d.ico                同上, 給桌面捷徑用
改顏色或造型就改這個檔案再執行一次。
"""
import os

from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
S = 1024  # 先畫大圖再縮小 (邊緣比較平滑)


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(len(a)))


def gradient(size, c1, c2):
    """左上 c1 -> 右下 c2 的對角漸層"""
    g = Image.new("RGBA", (size, size))
    px = g.load()
    for y in range(size):
        for x in range(size):
            px[x, y] = lerp(c1, c2, (x + y) / (2 * size - 2))
    return g


def rounded_mask(size, r):
    m = Image.new("L", (size, size), 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, size - 1, size - 1), r, fill=255)
    return m


def radial(size, box, inner, outer):
    """box 範圍內的放射漸層 (球體的立體感)"""
    x0, y0, x1, y1 = box
    w, h = x1 - x0, y1 - y0
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    px = img.load()
    cx, cy = x0 + w * 0.38, y0 + h * 0.32  # 光從左上來
    rmax = (w * w + h * h) ** 0.5 * 0.62
    for y in range(int(y0), int(y1)):
        for x in range(int(x0), int(x1)):
            d = ((x - cx) ** 2 + (y - cy) ** 2) ** 0.5 / rmax
            px[x, y] = lerp(inner, outer, min(1.0, d))
    return img


def draw_icon():
    # 1) 背景: 粉紅 -> 紫 漸層圓角方塊 (和介面的 btn-go 同色)
    bg = gradient(S, (244, 114, 182, 255), (139, 92, 246, 255))
    icon = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    icon.paste(bg, (0, 0), rounded_mask(S, int(S * 0.22)))
    d = ImageDraw.Draw(icon)

    # 2) 底部的熱床格線 (3D 列印的暗示), 只畫在圓角方塊裡
    grid = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    gd = ImageDraw.Draw(grid)
    top, bot = int(S * 0.80), S
    for i in range(-6, 7):  # 往遠處收斂的直線
        gd.line((S / 2 + i * S * 0.05, top, S / 2 + i * S * 0.16, bot), fill=(255, 255, 255, 70), width=6)
    for j, y in enumerate((0.82, 0.86, 0.915, 0.98)):
        gd.line((0, S * y, S, S * y), fill=(255, 255, 255, 60 + 10 * j), width=6)
    grid.putalpha(Image.composite(grid.getchannel("A"), Image.new("L", (S, S), 0), rounded_mask(S, int(S * 0.22))))
    icon.alpha_composite(grid)

    # 3) 身體 (小小的, Q 版比例) + 陰影
    shadow = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).ellipse((S * 0.30, S * 0.80, S * 0.70, S * 0.88), fill=(60, 20, 80, 110))
    icon.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(S * 0.015)))
    body_box = (S * 0.36, S * 0.60, S * 0.64, S * 0.86)
    body = radial(S, body_box, (255, 255, 255, 255), (214, 200, 240, 255))
    bm = Image.new("L", (S, S), 0)
    ImageDraw.Draw(bm).rounded_rectangle(body_box, int(S * 0.09), fill=255)
    icon.paste(body, (0, 0), bm)

    # 4) 大頭: 白色球體 + 兩個小耳朵
    for ex in (0.27, 0.73):  # 耳朵 (先畫, 被頭蓋住一半)
        eb = (S * (ex - 0.085), S * 0.13, S * (ex + 0.085), S * 0.32)
        ear = radial(S, eb, (255, 255, 255, 255), (220, 205, 245, 255))
        em = Image.new("L", (S, S), 0)
        ImageDraw.Draw(em).ellipse(eb, fill=255)
        icon.paste(ear, (0, 0), em)
        ImageDraw.Draw(icon).ellipse((eb[0] + S * 0.04, eb[1] + S * 0.045, eb[2] - S * 0.04, eb[3] - S * 0.03),
                                     fill=(249, 168, 212, 255))
    head_box = (S * 0.17, S * 0.17, S * 0.83, S * 0.72)
    head = radial(S, head_box, (255, 255, 255, 255), (222, 208, 246, 255))
    hm = Image.new("L", (S, S), 0)
    ImageDraw.Draw(hm).ellipse(head_box, fill=255)
    icon.paste(head, (0, 0), hm)

    # 5) 臉: 大眼睛 (含反光)、腮紅、小嘴
    d = ImageDraw.Draw(icon)
    for ex in (0.37, 0.63):
        cx, cy, r = S * ex, S * 0.46, S * 0.062
        d.ellipse((cx - r, cy - r * 1.18, cx + r, cy + r * 1.18), fill=(30, 20, 48, 255))
        d.ellipse((cx - r * 0.55, cy - r * 0.85, cx - r * 0.02, cy - r * 0.25), fill=(255, 255, 255, 255))
        d.ellipse((cx + r * 0.2, cy + r * 0.3, cx + r * 0.5, cy + r * 0.6), fill=(255, 255, 255, 220))
    blush = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    bd = ImageDraw.Draw(blush)
    for ex in (0.27, 0.73):
        bd.ellipse((S * (ex - 0.055), S * 0.54, S * (ex + 0.055), S * 0.59), fill=(244, 114, 182, 170))
    icon.alpha_composite(blush.filter(ImageFilter.GaussianBlur(S * 0.008)))
    d.arc((S * 0.455, S * 0.525, S * 0.545, S * 0.585), 15, 165, fill=(30, 20, 48, 255), width=int(S * 0.014))
    return icon


def draw_small():
    """16~32 px 用的簡化版: 沒有格線和身體, 頭更大、眼睛更大更分開 (縮小後才看得出臉)"""
    bg = gradient(S, (244, 114, 182, 255), (139, 92, 246, 255))
    icon = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    icon.paste(bg, (0, 0), rounded_mask(S, int(S * 0.22)))
    d = ImageDraw.Draw(icon)
    for ex in (0.22, 0.78):  # 耳朵
        d.ellipse((S * (ex - 0.12), S * 0.06, S * (ex + 0.12), S * 0.34), fill=(255, 255, 255, 255))
        d.ellipse((S * (ex - 0.06), S * 0.12, S * (ex + 0.06), S * 0.28), fill=(249, 168, 212, 255))
    d.ellipse((S * 0.08, S * 0.14, S * 0.92, S * 0.94), fill=(255, 255, 255, 255))
    for ex in (0.33, 0.67):  # 大眼睛
        cx, cy, r = S * ex, S * 0.53, S * 0.105
        d.ellipse((cx - r, cy - r * 1.15, cx + r, cy + r * 1.15), fill=(30, 20, 48, 255))
        d.ellipse((cx - r * 0.55, cy - r * 0.8, cx, cy - r * 0.2), fill=(255, 255, 255, 255))
    for ex in (0.2, 0.8):  # 腮紅
        d.ellipse((S * (ex - 0.07), S * 0.68, S * (ex + 0.07), S * 0.76), fill=(244, 114, 182, 255))
    return icon


def main():
    big = draw_icon()
    small = draw_small()
    web = os.path.join(ROOT, "web_app", "web")
    big.resize((512, 512), Image.LANCZOS).save(os.path.join(web, "icon.png"))
    # 每個尺寸各自縮好再存: 32 px 以下用簡化版
    imgs = [(small if n <= 32 else big).resize((n, n), Image.LANCZOS) for n in (256, 128, 64, 48, 32, 24, 16)]
    for path in (os.path.join(web, "favicon.ico"), os.path.join(ROOT, "chibi3d.ico")):
        imgs[0].save(path, format="ICO", sizes=[im.size for im in imgs], append_images=imgs[1:])
    print("icon.png / favicon.ico / chibi3d.ico 已產生")


if __name__ == "__main__":
    main()
