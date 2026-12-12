"""
圖片放大檢視視窗 (由 main.py 用 venv 的 Python 開啟, 需要 Pillow)

  滾輪        以游標為中心放大 / 縮小
  左鍵拖曳    平移
  雙擊 / 0    符合視窗大小
  1           原始大小 (100%)
  + / -       放大 / 縮小
  Esc         關閉

用法: pythonw viewer.py <圖片路徑> [視窗標題]
"""
import os
import sys
import tkinter as tk

from PIL import Image, ImageOps, ImageTk

try:  # 高 DPI 螢幕上不要被 Windows 放大成模糊的點陣圖
    import ctypes
    ctypes.windll.shcore.SetProcessDpiAwareness(1)
except Exception:
    pass

BG = "#2b2b2b"
MIN_SCALE, MAX_SCALE = 0.05, 32.0


class Viewer(tk.Tk):
    def __init__(self, path, title=None):
        super().__init__()
        self.title(f"{title or os.path.basename(path)} — 滾輪縮放、拖曳平移、雙擊符合視窗")
        self.configure(bg=BG)
        im = ImageOps.exif_transpose(Image.open(path))
        if im.mode not in ("RGB", "RGBA"):
            im = im.convert("RGBA")
        if im.mode == "RGBA":  # 透明部分墊淺灰, 跟主程式的預覽一致
            bg = Image.new("RGB", im.size, (238, 240, 243))
            bg.paste(im, mask=im.split()[3])
            im = bg
        self.src = im
        self.W, self.H = im.size

        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        w = min(int(sw * 0.8), max(640, self.W + 40))
        h = min(int(sh * 0.8), max(480, self.H + 80))
        self.geometry(f"{w}x{h}+{(sw - w) // 2}+{max(0, (sh - h) // 2 - 30)}")

        self.cv = tk.Canvas(self, bg=BG, highlightthickness=0, cursor="fleur")
        self.cv.pack(fill="both", expand=True)
        self.status = tk.Label(self, bg="#1e1e1e", fg="#ccc", anchor="w", padx=8,
                               font=("Microsoft JhengHei UI", 10))
        self.status.pack(fill="x")

        self.scale = 1.0
        self.ox = self.oy = 0.0
        self._photo = None
        self._drag = None
        self._fitted = False

        self.cv.bind("<Configure>", self._on_resize)
        self.cv.bind("<MouseWheel>", self._on_wheel)  # Windows / macOS
        self.cv.bind("<Button-4>", lambda e: self._zoom_at(1.2, e.x, e.y))  # Linux
        self.cv.bind("<Button-5>", lambda e: self._zoom_at(1 / 1.2, e.x, e.y))
        self.cv.bind("<ButtonPress-1>", self._on_press)
        self.cv.bind("<B1-Motion>", self._on_drag)
        self.cv.bind("<Double-Button-1>", lambda e: self.fit())
        self.bind("<Escape>", lambda e: self.destroy())
        self.bind("0", lambda e: self.fit())
        self.bind("1", lambda e: self._set_scale(1.0))
        for key in ("<plus>", "<equal>", "<KP_Add>"):
            self.bind(key, lambda e: self._zoom_center(1.25))
        for key in ("<minus>", "<KP_Subtract>"):
            self.bind(key, lambda e: self._zoom_center(1 / 1.25))
        self.focus_force()

    # ---------- 縮放 / 平移
    def fit(self):
        cw, ch = max(1, self.cv.winfo_width()), max(1, self.cv.winfo_height())
        self.scale = min(cw / self.W, ch / self.H) * 0.96
        self.ox = (cw - self.W * self.scale) / 2
        self.oy = (ch - self.H * self.scale) / 2
        self.render()

    def _on_resize(self, _e):
        if not self._fitted:
            self._fitted = True
            self.fit()
        else:
            self.render()

    def _zoom_at(self, factor, x, y):
        new = min(MAX_SCALE, max(MIN_SCALE, self.scale * factor))
        factor = new / self.scale
        # 讓游標下的那一點縮放後還在游標下
        self.ox = x - (x - self.ox) * factor
        self.oy = y - (y - self.oy) * factor
        self.scale = new
        self.render()

    def _zoom_center(self, factor):
        self._zoom_at(factor, self.cv.winfo_width() / 2, self.cv.winfo_height() / 2)

    def _set_scale(self, s):
        self._zoom_center(s / self.scale)

    def _on_wheel(self, e):
        steps = e.delta / 120 if abs(e.delta) >= 120 else (1 if e.delta > 0 else -1)
        self._zoom_at(1.2 ** steps, e.x, e.y)

    def _on_press(self, e):
        self._drag = (e.x, e.y, self.ox, self.oy)

    def _on_drag(self, e):
        if self._drag:
            x0, y0, ox, oy = self._drag
            self.ox, self.oy = ox + e.x - x0, oy + e.y - y0
            self.render()

    # ---------- 繪製: 只裁切看得到的範圍再縮放, 放大很多倍也不會吃光記憶體
    def render(self):
        cw, ch = self.cv.winfo_width(), self.cv.winfo_height()
        s = self.scale
        x0, y0 = max(0.0, -self.ox / s), max(0.0, -self.oy / s)
        x1, y1 = min(self.W, (cw - self.ox) / s), min(self.H, (ch - self.oy) / s)
        self.cv.delete("all")
        if x1 > x0 and y1 > y0:
            box = (int(x0), int(y0), min(self.W, int(x1) + 1), min(self.H, int(y1) + 1))
            crop = self.src.crop(box)
            size = (max(1, round((box[2] - box[0]) * s)), max(1, round((box[3] - box[1]) * s)))
            # 縮小用高品質; 放大超過 3 倍用最近鄰, 看得清楚像素 / 網格邊界
            method = Image.LANCZOS if s < 1 else (Image.BILINEAR if s < 3 else Image.NEAREST)
            self._photo = ImageTk.PhotoImage(crop.resize(size, method))
            self.cv.create_image(self.ox + box[0] * s, self.oy + box[1] * s, anchor="nw", image=self._photo)
        self.status.config(text=f"{self.W} × {self.H} px　縮放 {s * 100:.0f}%　"
                                f"（滾輪縮放、拖曳平移、雙擊符合視窗、1 = 原始大小、Esc 關閉）")


if __name__ == "__main__":
    if len(sys.argv) < 2 or not os.path.isfile(sys.argv[1]):
        sys.exit("用法: viewer.py <圖片路徑> [標題]")
    Viewer(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None).mainloop()
