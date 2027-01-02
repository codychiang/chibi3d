"""
主視窗縮小時, 螢幕右下角 (工作列上方) 的小進度條: 永遠在最上層, 顯示目前工作的進度與狀態 (Chibi3D Studio; 移植自 imgTo3d/web_app/mini.py)。

由 main.py 在主視窗縮小時啟動 (系統 Python, 只用標準函式庫):
    pythonw mini.py http://127.0.0.1:<port>
每秒向 /api/mini 取狀態; 沒有工作時自動隱藏, 後端關掉就自己結束。
點一下 = 叫回主視窗; 右上角 – = 縮小到工作列 (工作列按鈕上有進度條、滑鼠停著看得到百分比); × = 先隱藏 (下次縮小再出現)。
"""
import json
import os
import sys
import threading
import tkinter as tk

BASE = sys.argv[1].rstrip("/") if len(sys.argv) > 1 else "http://127.0.0.1:8000"
MAIN_TITLE = "Chibi3D Studio"  # 主視窗 (Edge App 模式) 的標題開頭, 用來找視窗叫回來
POS_FILE = os.path.join(
    (os.path.join(os.environ["CHIBI3D_HOME"], "local") if os.environ.get("CHIBI3D_HOME")
     else os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "chibi3d")),
    "mini_pos.json",
)

BG, PANEL, LINE, TEXT, MUTED = "#0f172a", "#1e293b", "#334155", "#e2e8f0", "#94a3b8"
GREEN, AMBER, RED = "#f472b6", "#fbbf24", "#f87171"
PINK = "#a78bfa"  # 整批佇列進度條 (跟目前工作的進度條分開顏色)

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


def virtual_bounds():
    """所有延伸螢幕合起來的虛擬桌面範圍 (left, top, right, bottom)"""
    if ctypes:
        try:
            u32 = ctypes.windll.user32
            vx, vy = u32.GetSystemMetrics(76), u32.GetSystemMetrics(77)  # SM_XVIRTUALSCREEN / Y
            vw, vh = u32.GetSystemMetrics(78), u32.GetSystemMetrics(79)  # SM_CXVIRTUALSCREEN / CY
            if vw > 0 and vh > 0:
                return vx, vy, vx + vw, vy + vh
        except Exception:
            pass
    wa = work_area()
    return wa if wa else (0, 0, 1920, 1080)


def load_saved_pos():
    try:
        with open(POS_FILE, encoding="utf-8") as f:
            d = json.load(f)
        if isinstance(d, dict) and isinstance(d.get("x"), int) and isinstance(d.get("y"), int):
            return d["x"], d["y"]
    except Exception:
        pass
    return None


def save_pos(x: int, y: int):
    try:
        os.makedirs(os.path.dirname(POS_FILE), exist_ok=True)
        tmp = POS_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"x": int(x), "y": int(y)}, f)
        os.replace(tmp, POS_FILE)
    except OSError:
        pass


def clear_saved_pos():
    try:
        if os.path.isfile(POS_FILE):
            os.remove(POS_FILE)
    except OSError:
        pass


def restore_main():
    """把縮小的主視窗叫回來; 若主視窗已被關閉 (背景續跑模式), 請後端重新開一個新視窗連回進度"""
    found = []
    if ctypes:
        user32 = ctypes.windll.user32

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
    if not found:
        threading.Thread(target=lambda: _try_call("open_window"), daemon=True).start()


# ---------- 主程式的函式 (main.py 裡 @app.expose 的同名函式; 連線細節在 core/webrpc.py)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "core"))
from webrpc import Client  # noqa: E402

_main = Client(BASE, timeout=3)


def _try_call(name, **kw):
    try:
        return _main.call(name, **kw)
    except Exception:
        return None


def get_mini_state():
    """小進度條要顯示的內容"""
    return _main.call("get_mini_state")


def dismiss_mini():
    """使用者按了 ×: 這次縮小期間不再顯示"""
    return _main.call("dismiss_mini")


ICON = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "chibi3d.ico")


class TaskbarProgress:
    """Windows 工作列按鈕上的進度條 (ITaskbarList3, 和下載檔案時的綠色進度一樣); 不支援就什麼都不做"""
    NOPROGRESS, INDETERMINATE, NORMAL, ERROR, PAUSED = 0, 1, 2, 4, 8

    def __init__(self):
        self.ptr = None
        if not ctypes:
            return
        try:
            class GUID(ctypes.Structure):
                _fields_ = [("a", ctypes.c_ulong), ("b", ctypes.c_ushort), ("c", ctypes.c_ushort), ("d", ctypes.c_ubyte * 8)]

            def guid(s):
                g = GUID()
                ctypes.oledll.ole32.CLSIDFromString(s, ctypes.byref(g))
                return g
            ctypes.windll.ole32.CoInitialize(None)
            clsid = guid("{56FDF344-FD6D-11d0-958A-006097C9A090}")  # CLSID_TaskbarList
            iid = guid("{EA1AFB91-9E28-4B86-90E9-9E9F8A5EEFAF}")  # IID_ITaskbarList3
            ptr = ctypes.c_void_p()
            ctypes.oledll.ole32.CoCreateInstance(ctypes.byref(clsid), None, 1, ctypes.byref(iid), ctypes.byref(ptr))
            self.ptr = ptr
            self._call(3, [])  # HrInit
        except Exception:
            self.ptr = None

    def _call(self, index, args, argtypes=()):
        vtbl = ctypes.cast(ctypes.cast(self.ptr, ctypes.POINTER(ctypes.c_void_p))[0], ctypes.POINTER(ctypes.c_void_p))
        fn = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, *argtypes)(vtbl[index])
        return fn(self.ptr, *args)

    def set(self, hwnd, state, value=None):
        """state: NOPROGRESS / INDETERMINATE / NORMAL / ERROR / PAUSED; value 0~100"""
        if not self.ptr or not hwnd:
            return
        try:
            self._call(10, [hwnd, state], (ctypes.c_void_p, ctypes.c_int))  # SetProgressState
            if value is not None and state in (self.NORMAL, self.ERROR, self.PAUSED):
                self._call(9, [hwnd, int(max(0, min(100, value)) * 10), 1000],
                           (ctypes.c_void_p, ctypes.c_ulonglong, ctypes.c_ulonglong))  # SetProgressValue
        except Exception:
            pass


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
        self.w, self.h = int(420 * s), int(96 * s)  # 4 行: 名稱 / 正在做什麼 / 運作中 / 佇列進度
        self.cv = tk.Canvas(self, width=self.w - 2, height=self.h - 2, bg=BG, highlightthickness=0, cursor="hand2")
        self.cv.pack(padx=1, pady=1)  # 外面 1px 的 LINE 色當邊框
        self.cv.bind("<ButtonPress-1>", self.on_press)
        self.cv.bind("<B1-Motion>", self.on_drag)
        self.cv.bind("<ButtonRelease-1>", self.on_release)
        self.cv.bind("<Button-3>", self.on_right_click)
        self.f_title = ("Microsoft JhengHei UI", 10, "bold")
        self.f_small = ("Microsoft JhengHei UI", 9)
        self.fails = 0
        self.shown = False
        self.data = None
        self._drag = None
        self.minimized = False  # 縮小到工作列中 (變成一般視窗, 有工作列按鈕)
        self.tb = TaskbarProgress()
        self.title("Chibi3D 進度")  # 不能用 "Chibi3D Studio" 開頭: restore_main 用那個找主視窗
        try:
            self.iconbitmap(default=ICON)
        except Exception:
            pass
        self.bind("<Map>", self.on_map)
        self.place_window()
        self.poll()

    def _default_corner(self):
        wa = work_area()
        m = int(14 * self.sf)
        if wa:
            return wa[2] - self.w - m, wa[3] - self.h - m
        return self.winfo_screenwidth() - self.w - m, self.winfo_screenheight() - self.h - int(60 * self.sf)

    def _clamp_pos(self, x: int, y: int):
        vx0, vy0, vx1, vy1 = virtual_bounds()
        pad = int(28 * self.sf)
        x = max(vx0 - self.w + pad, min(x, vx1 - pad))
        y = max(vy0, min(y, vy1 - pad))
        return int(x), int(y)

    def place_window(self):
        pos = load_saved_pos()
        if pos is not None:
            x, y = self._clamp_pos(pos[0], pos[1])
        else:
            x, y = self._default_corner()
        self.geometry(f"{self.w}x{self.h}+{x}+{y}")

    def on_press(self, e):
        self._drag = {
            "sx": e.x_root, "sy": e.y_root,
            "wx": self.winfo_x(), "wy": self.winfo_y(),
            "lx": e.x, "ly": e.y, "moved": False,
        }

    def on_drag(self, e):
        if not self._drag:
            return
        dx, dy = e.x_root - self._drag["sx"], e.y_root - self._drag["sy"]
        if not self._drag["moved"] and (abs(dx) > 4 or abs(dy) > 4):
            self._drag["moved"] = True
            self.cv.configure(cursor="fleur")
        if self._drag["moved"]:
            nx, ny = self._clamp_pos(self._drag["wx"] + dx, self._drag["wy"] + dy)
            self.geometry(f"{self.w}x{self.h}+{nx}+{ny}")

    def on_release(self, e):
        d = self._drag
        self._drag = None
        self.cv.configure(cursor="hand2")
        if not d:
            return
        if d["moved"]:
            save_pos(self.winfo_x(), self.winfo_y())
            return
        s = self.sf
        if self.w - 54 * s < d["lx"] <= self.w - 30 * s and d["ly"] < 26 * s:  # 右上角 –: 縮小到工作列
            self.minimize()
            return
        if d["lx"] > self.w - 30 * s and d["ly"] < 26 * s:  # 右上角 ×: 先隱藏
            threading.Thread(target=lambda: self._try(dismiss_mini), daemon=True).start()
            self.withdraw()
            self.shown = False
            return
        restore_main()

    def on_right_click(self, e):
        menu = tk.Menu(self, tearoff=0)
        menu.add_command(label="🗔 回到主視窗", command=restore_main)
        menu.add_command(label="▁ 縮小到工作列（工作列上看得到進度）", command=self.minimize)
        menu.add_command(label="↘ 重設回右下角預設位置", command=lambda: (clear_saved_pos(), self.place_window()))
        menu.add_separator()
        menu.add_command(label="✕ 暫時隱藏小窗", command=lambda: (
            threading.Thread(target=lambda: self._try(dismiss_mini), daemon=True).start(),
            self.withdraw(), setattr(self, "shown", False)
        ))
        try:
            menu.tk_popup(e.x_root, e.y_root)
        finally:
            menu.grab_release()

    # ---------- 縮小到工作列: 沒有標題列的視窗不會有工作列按鈕, 所以暫時變回一般視窗再縮小
    def hwnd(self):
        try:
            return int(self.wm_frame(), 16)
        except Exception:
            return None

    def minimize(self):
        if self.minimized:
            return
        self.minimized = True
        self.withdraw()
        self.overrideredirect(False)
        self.attributes("-topmost", False)
        self.iconify()
        self.after(150, self.update_taskbar)

    def on_map(self, e):
        """在工作列按了它 (視窗被叫回來): 變回沒有標題列的小窗, 放回原本的位置"""
        if e.widget is not self or not self.minimized or self.state() == "iconic":
            return
        self.after(10, self.unminimize)

    def unminimize(self):
        if not self.minimized:
            return
        self.minimized = False
        self.tb.set(self.hwnd(), TaskbarProgress.NOPROGRESS)
        self.withdraw()
        self.overrideredirect(True)
        self.place_window()
        self.deiconify()
        self.attributes("-topmost", True)
        self.shown = True

    def update_taskbar(self, d=None):
        """縮小中: 工作列按鈕的文字 (滑鼠停著看得到) 和進度條"""
        d = d or self.data
        if not self.minimized or not d:
            return
        pct, qpct, state = d.get("pct"), d.get("qpct"), d.get("state")
        head = f"{pct}% · " if pct is not None else ""
        q = d.get("queue") or ""
        tail = f" · {q.split('·')[0].strip()}" if q else ""
        self.title(f"{head}{d.get('title', '')} · {d.get('step', '')}{tail}"[:120])
        v = qpct if qpct is not None else pct
        tbs = (TaskbarProgress.ERROR if state == "error" else TaskbarProgress.NORMAL if v is not None
               else TaskbarProgress.INDETERMINATE if state == "running" else TaskbarProgress.NOPROGRESS)
        self.tb.set(self.hwnd(), tbs, 100 if state == "done" else v)

    @staticmethod
    def _try(fn, *a):
        try:
            return fn(*a)
        except Exception:
            return None

    def poll(self):
        def fetch():
            d = self._try(get_mini_state)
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
        self.data = d
        if not d.get("show"):
            if self.minimized:  # 沒有工作了: 工作列按鈕也收掉, 下次照常顯示小窗
                self.tb.set(self.hwnd(), TaskbarProgress.NOPROGRESS)
                self.minimized = False
                self.withdraw()
                self.overrideredirect(True)
            if self.shown:
                self.withdraw()
                self.shown = False
            return
        if self.minimized:
            self.update_taskbar(d)
            return
        self.draw(d)
        if not self.shown:
            self.place_window()  # 讀取上次記憶的位置 (若解析度變更會自動防出界)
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
                      text=self.fit(f"{d.get('title', '')}  ·  {d.get('step', '')}", w - pad * 2 - 136 * s, self.f_title))
        c.create_text(w - int(56 * s), int(15 * s), anchor="e", fill=color, font=self.f_title, text=right)
        c.create_line(w - int(47 * s), int(15 * s), w - int(35 * s), int(15 * s), fill=MUTED, width=max(2, int(2 * s)))  # – 縮小到工作列
        c.create_text(w - int(12 * s), int(13 * s), anchor="center", fill=MUTED, font=self.f_small, text="×")
        # 進度條
        y0, y1 = int(28 * s), int(34 * s)
        c.create_rectangle(pad, y0, w - pad, y1, fill=PANEL, outline="")
        if pct is not None:
            c.create_rectangle(pad, y0, pad + (w - pad * 2) * max(0, min(100, pct)) / 100, y1, fill=color, outline="")
        # 第 2、3 行: 正在做什麼 / 運作中還是卡住 (提示可拖曳移動)
        c.create_text(pad, int(47 * s), anchor="w", fill=TEXT, font=self.f_small,
                      text=self.fit(d.get("detail") or "", w - pad * 2, self.f_small))
        act_str = d.get("act") or "點一下回到主視窗"
        if "拖曳" not in act_str:
            act_str = f"{act_str}  ·  按住可拖曳移動"
        c.create_text(pad, int(63 * s), anchor="w", fill=AMBER if d.get("warn") else MUTED, font=self.f_small,
                      text=self.fit(act_str, w - pad * 2, self.f_small))
        # 第 4 行: 佇列進度 (這一批做完幾個 / 共幾個、兩條軌各剩幾個) + 整批的細進度條
        q = d.get("queue")
        if q:
            qpct = d.get("qpct")
            c.create_text(pad, int(80 * s), anchor="w", fill=TEXT, font=self.f_small,
                          text=self.fit(q, w - pad * 2 - (70 * s if qpct is not None else 0), self.f_small))
            if qpct is not None:
                bx0, bx1, by0, by1 = w - pad - int(62 * s), w - pad, int(78 * s), int(82 * s)
                c.create_rectangle(bx0, by0, bx1, by1, fill=PANEL, outline="")
                c.create_rectangle(bx0, by0, bx0 + (bx1 - bx0) * max(0, min(100, qpct)) / 100, by1, fill=PINK, outline="")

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
