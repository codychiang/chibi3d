"""產生 3MF 混色調色盤的圖示 PNG (給網頁、手機主畫面、上傳 app 視窗用)。
形狀跟 web/icon.svg 完全一樣 (同一組座標)；改圖示時兩邊一起改，再執行：
    python app/make_icons.py        (需要 Pillow)
會寫出 web/icon-192.png、web/icon-512.png、web/apple-touch-icon.png。
"""
from pathlib import Path

from PIL import Image, ImageDraw

WEB = Path(__file__).resolve().parent.parent / "web"
BG, Y, C, M = "#17181b", "#ffd23f", "#00b8d9", "#e83e8c"


def draw(size):
    k = 4 * size / 512  # 先畫 4 倍大再縮小 = 平滑的邊
    big = Image.new("RGBA", (4 * size, 4 * size), (0, 0, 0, 0))
    d = ImageDraw.Draw(big)
    P = lambda pts: [(x * k, y * k) for x, y in pts]
    d.rounded_rectangle([0, 0, 512 * k - 1, 512 * k - 1], radius=112 * k, fill=BG)
    d.polygon(P([(256, 104), (394, 184), (256, 264), (118, 184)]), fill=Y)
    d.polygon(P([(118, 184), (256, 264), (256, 424), (118, 344)]), fill=C)
    d.polygon(P([(256, 264), (394, 184), (394, 344), (256, 424)]), fill=M)
    d.polygon(P([(256, 318), (394, 238), (394, 258), (256, 338)]), fill=Y)
    d.polygon(P([(256, 372), (394, 292), (394, 312), (256, 392)]), fill=Y)
    w = round(8 * k)
    d.line(P([(118, 184), (256, 264), (394, 184)]), fill=BG, width=w, joint="curve")
    d.line(P([(256, 264), (256, 424)]), fill=BG, width=w)
    return big.resize((size, size), Image.LANCZOS)


if __name__ == "__main__":
    for size, name in ((192, "icon-192.png"), (512, "icon-512.png"), (180, "apple-touch-icon.png")):
        draw(size).save(WEB / name, optimize=True)
        print("寫出", name)
