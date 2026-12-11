"""
主視窗縮小時, 螢幕右下角 (工作列上方) 的小進度條: 永遠在最上層, 顯示目前工作的進度與狀態 (Chibi3D Studio; 移植自 imgTo3d/web_app/mini.py)。

由 main.py 在主視窗縮小時啟動 (系統 Python, 只用標準函式庫):
    pythonw mini.py http://127.0.0.1:<port>
每秒向 /api/mini 取狀態; 沒有工作時自動隱藏, 後端關掉就自己結束。
點一下 = 叫回主視窗; 右上角 × = 先隱藏 (下次縮小再出現)。
"""
import json
import sys
import threading
import tkinter as tk
import urllib.request

BASE = sys.argv[1].rstrip("/") if len(sys.argv) > 1 else "http://127.0.0.1:8000"
MAIN_TITLE = "Chibi3D Studio"  # 主視窗 (Edge App 模式) 的標題開頭, 用來找視窗叫回來

BG, PANEL, LINE, TEXT, MUTED = "#0f172a", "#1e293b", "#334155", "#e2e8f0", "#94a3b8"
GREEN, AMBER, RED = "#f472b6", "#fbbf24", "#f87171"

try:  # 宣告 DPI 感知: 高 DPI 螢幕上字才不會糊
    import ctypes
    from ctypes import wintypes
    ctypes.windll.shcore.SetProcessDpiAwareness(1)
except Exception:
    ctypes = None


def work_area():
    """主螢幕工作區 (不含工作列) 的 (left, top, right, bottom), 實際像素"""
    if ctypes:
        try:
            r = wintypes.RECT()
            if ctypes.windll.user32.SystemParametersInfoW(0x0030, 0, ctypes.byref(r), 0):
                return r.left, r.top, r.right, r.bottom
        except Exception:
            pass
    return None


def restore_main():
    """把縮小的主視窗叫回來 (找標題開頭是 MAIN_TITLE 的視窗)"""
    if not ctypes:
        return
    user32 = ctypes.windll.user32
    found = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def cb(hwnd, _):
        n = user32.GetWindowTextLengthW(hwnd)
        if n:
            buf = ctypes.create_unicode_buffer(n + 1)
            user32.GetWindowTextW(hwnd, buf, n + 1)
            if buf.value.startswith(MAIN_TITLE) and user32.IsWindowVisible(hwnd):
                found.append(hwnd)
        return True

    user32.EnumWindows(cb, 0)
    for h in found:
        user32.ShowWindow(h, 9)  # SW_RESTORE
        user32.SetForegroundWindow(h)


def api(path, body=None):
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(BASE + path, data=data, method="POST" if data else "GET",
                                 headers={"Content-Type": "application/json"} if data else {})
    with urllib.request.urlopen(req, timeout=3) as r:
        return json.loads(r.read() or b"{}")


def clock(s):
    s = max(0, int(s or 0))
    return f"{s // 60}:{s % 60:02d}"


class Mini(tk.Tk):
    def __init__(self):
        super().__init__()
        self.withdraw()
        self.overrideredirect(True)  # 沒有標題列、不佔工作列
        self.attributes("-topmost", True)
        self.configure(bg=LINE)
        self.sf = max(1.0, self.winfo_fpixels("1i") / 96)
        s = self.sf
        self.w, self.h = int(420 * s), int(74 * s)
        self.cv = tk.Canvas(self, width=self.w - 2, height=self.h - 2, bg=BG, highlightthickness=0, cursor="hand2")
        self.cv.pack(padx=1, pady=1)  # 外面 1px 的 LINE 色當邊框
        self.cv.bind("<Button-1>", self.on_click)
        self.f_title = ("Microsoft JhengHei UI", 10, "bold")
        self.f_small = ("Microsoft JhengHei UI", 9)
        self.fails = 0
        self.shown = False
        self.data = None
        self.place_corner()
        self.poll()

    def place_corner(self):
        wa = work_area()
        m = int(14 * self.sf)
        if wa:
            x, y = wa[2] - self.w - m, wa[3] - self.h - m
        else:
            x, y = self.winfo_screenwidth() - self.w - m, self.winfo_screenheight() - self.h - int(60 * self.sf)
        self.geometry(f"{self.w}x{self.h}+{x}+{y}")

    def on_click(self, e):
        s = self.sf
        if e.x > self.w - 30 * s and e.y < 26 * s:  # 右上角 ×: 先隱藏
            threading.Thread(target=lambda: self._try(api, "/api/mini_dismiss", {}), daemon=True).start()
            self.withdraw()
            self.shown = False
            return
        restore_main()

    @staticmethod
    def _try(fn, *a):
        try:
            return fn(*a)
        except Exception:
            return None

    def poll(self):
        def fetch():
            d = self._try(api, "/api/mini")
            self.after(0, self.apply, d)

        threading.Thread(target=fetch, daemon=True).start()
        self.after(1000, self.poll)

    def apply(self, d):
        if d is None:
            self.fails += 1
            if self.fails >= 5:  # 後端關掉了: 跟著結束
                self.destroy()
            return
        self.fails = 0
        if not d.get("show"):
            if self.shown:
                self.withdraw()
                self.shown = False
            return
        self.draw(d)
        if not self.shown:
            self.place_corner()  # 解析度 / 工作列位置可能變了
            self.deiconify()
            self.attributes("-topmost", True)
            self.shown = True

    def draw(self, d):
        c, s, w = self.cv, self.sf, self.w - 2
        c.delete("all")
        pad = int(12 * s)
        state = d.get("state")
        color = {"done": GREEN, "error": RED}.get(state, AMBER if d.get("warn") else GREEN)
        # 第 1 行: 名稱 + 步驟 / 百分比
        pct = d.get("pct")
        right = f"{pct}%" if pct is not None else ""
        if state == "running" and d.get("elapsed") is not None:
            right = f"{right}  {clock(d['elapsed'])}"
        c.create_text(pad, int(15 * s), anchor="w", fill=TEXT, font=self.f_title,
                      text=self.fit(f"{d.get('title', '')}  ·  {d.get('step', '')}", w - pad * 2 - 110 * s, self.f_title))
        c.create_text(w - int(30 * s), int(15 * s), anchor="e", fill=color, font=self.f_title, text=right)
        c.create_text(w - int(12 * s), int(13 * s), anchor="center", fill=MUTED, font=self.f_small, text="×")
        # 進度條
        y0, y1 = int(28 * s), int(34 * s)
        c.create_rectangle(pad, y0, w - pad, y1, fill=PANEL, outline="")
        if pct is not None:
            c.create_rectangle(pad, y0, pad + (w - pad * 2) * max(0, min(100, pct)) / 100, y1, fill=color, outline="")
        # 第 2、3 行: 正在做什麼 / 運作中還是卡住
        c.create_text(pad, int(47 * s), anchor="w", fill=TEXT, font=self.f_small,
                      text=self.fit(d.get("detail") or "", w - pad * 2, self.f_small))
        c.create_text(pad, int(63 * s), anchor="w", fill=AMBER if d.get("warn") else MUTED, font=self.f_small,
                      text=self.fit(d.get("act") or "點一下回到主視窗", w - pad * 2, self.f_small))

    def fit(self, text, width, font):
        """太長就截斷加「…」"""
        import tkinter.font as tkfont
        f = tkfont.Font(font=font)
        if f.measure(text) <= width:
            return text
        while text and f.measure(text + "…") > width:
            text = text[:-1]
        return text + "…"


if __name__ == "__main__":
    Mini().mainloop()
