"""
Chibi3D 打包工具 (視窗): 按一下就做出 ZIP 和安裝程式。雙擊 chibi3d\\pack.bat 開啟。
真正的打包在 build_release.py; 這裡只有介面, 打包在背景執行緒跑, 用 queue 把訊息送回視窗。
"""
import ctypes
import os
import queue
import subprocess
import sys
import threading
import time
import tkinter as tk
from tkinter import messagebox, ttk

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_release as br  # noqa: E402

WATCH_MS = 3000   # 自動打包: 多久看一次檔案
QUIET_SEC = 10    # 最後一次修改後安靜這麼久才打包, 免得改到一半就包


class Packager:
    def __init__(self, root):
        self.root, self.q, self.busy = root, queue.Queue(), False
        self.built = br.fingerprint()  # 上次打包時的程式修改時間
        root.title("Chibi3D 打包工具")
        root.iconbitmap(os.path.join(br.APP, "chibi3d.ico"))
        s = self.scale = root.winfo_fpixels("1i") / 96
        root.geometry(f"{int(620 * s)}x{int(540 * s)}")
        root.minsize(int(520 * s), int(420 * s))
        root.option_add("*Font", "{Microsoft JhengHei UI} 10")
        st = ttk.Style()
        st.configure(".", font=("Microsoft JhengHei UI", 10))
        st.configure("Go.TButton", font=("Microsoft JhengHei UI", 12, "bold"), padding=8)

        f = ttk.Frame(root, padding=int(14 * s))
        f.pack(fill="both", expand=True)

        row = ttk.Frame(f)
        row.pack(fill="x")
        ttk.Label(row, text="版本").pack(side="left")
        self.ver = tk.StringVar(value=br.get_version())
        self.ver_entry = ttk.Entry(row, textvariable=self.ver, width=10)
        self.ver_entry.pack(side="left", padx=8)
        self.bump = ttk.Button(row, text="＋1", width=4, command=self.bump_version)
        self.bump.pack(side="left")
        ttk.Label(row, text="改了會寫回程式", foreground="#777").pack(side="left", padx=10)

        self.want_setup, self.want_zip, self.auto = tk.BooleanVar(value=True), tk.BooleanVar(value=True), tk.BooleanVar()
        for var, text in ((self.want_setup, "安裝程式 EXE（桌面捷徑、開始選單、可解除安裝）"),
                          (self.want_zip, "免安裝 ZIP（解壓縮後雙擊 Chibi3D.exe）")):
            ttk.Checkbutton(f, text=text, variable=var).pack(anchor="w", pady=(8, 0))
        ttk.Separator(f).pack(fill="x", pady=10)
        ttk.Checkbutton(f, text="程式有修改就自動重新打包（這個視窗要開著）", variable=self.auto,
                        command=self.toggle_auto).pack(anchor="w")

        row = ttk.Frame(f)
        row.pack(fill="x", pady=(12, 8))
        self.go = ttk.Button(row, text="📦 開始打包", style="Go.TButton", command=self.start)
        self.go.pack(side="left", fill="x", expand=True)
        ttk.Button(row, text="開啟資料夾", command=self.open_dist).pack(side="left", padx=(8, 0), fill="y")

        self.bar = ttk.Progressbar(f, maximum=100)
        self.bar.pack(fill="x")
        self.status = ttk.Label(f, text="準備好了")
        self.status.pack(anchor="w", pady=6)
        box = ttk.Frame(f)
        box.pack(fill="both", expand=True)
        self.text = tk.Text(box, height=8, wrap="word", state="disabled", relief="solid", borderwidth=1, padx=8, pady=6)
        sb = ttk.Scrollbar(box, command=self.text.yview)
        self.text.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.text.pack(side="left", fill="both", expand=True)

        root.protocol("WM_DELETE_WINDOW", self.close)
        root.after(100, self.pump)
        root.after(WATCH_MS, self.watch)

    def log(self, msg):
        self.text.configure(state="normal")
        self.text.insert("end", msg + "\n")
        self.text.see("end")
        self.text.configure(state="disabled")

    def bump_version(self):
        a = self.ver.get().strip().split(".")
        if a[-1].isdigit():
            a[-1] = str(int(a[-1]) + 1)
            self.ver.set(".".join(a))

    def toggle_auto(self):
        if self.auto.get():
            self.built = br.fingerprint()
            self.status.configure(text="自動打包已開啟，等待程式修改…")
        else:
            self.status.configure(text="自動打包已關閉")

    def open_dist(self):
        os.makedirs(br.DIST, exist_ok=True)
        files = [os.path.join(br.DIST, n) for n in os.listdir(br.DIST) if n.endswith((".exe", ".zip"))]
        if files:
            subprocess.Popen(f'explorer /select,"{max(files, key=os.path.getmtime)}"')
        else:
            os.startfile(br.DIST)

    def start(self, auto=False):
        if self.busy:
            return
        kinds = [k for k, v in (("zip", self.want_zip), ("setup", self.want_setup)) if v.get()]
        if not kinds:
            if not auto:
                messagebox.showinfo("Chibi3D 打包工具", "請至少勾選一種要打包的檔案。")
            return
        try:
            ver = self.ver.get().strip()
            if ver != br.get_version():
                br.set_version(ver)
        except (br.BuildError, OSError) as e:
            self.auto.set(False)
            messagebox.showerror("Chibi3D 打包工具", str(e))
            return
        self.busy, self.built = True, br.fingerprint()
        for w in (self.go, self.ver_entry, self.bump):
            w.configure(state="disabled")
        self.status.configure(text="打包中…")
        self.bar["value"] = 0
        self.log(f"── {time.strftime('%H:%M:%S')}" + ("（自動）" if auto else ""))
        threading.Thread(target=self.work, args=(kinds,), daemon=True).start()

    def work(self, kinds):
        try:
            br.build(kinds, lambda m: self.q.put(("log", m)), lambda p: self.q.put(("pct", p)))
            self.q.put(("done", None))
        except Exception as e:  # 任何錯誤都要讓使用者看到, 按鈕也要恢復
            self.q.put(("done", str(e) if isinstance(e, br.BuildError) else f"{type(e).__name__}: {e}"))

    def pump(self):
        while not self.q.empty():
            kind, v = self.q.get()
            if kind == "log":
                self.log(v)
            elif kind == "pct":
                self.bar["value"] = v
            else:
                self.busy = False
                for w in (self.go, self.ver_entry, self.bump):
                    w.configure(state="normal")
                if v:
                    self.log("✗ " + v)
                    self.bar["value"] = 0
                self.status.configure(text="✗ 打包失敗，原因看下面" if v else f"✓ 打包完成（{time.strftime('%H:%M:%S')}）")
        self.root.after(100, self.pump)

    def watch(self):
        if self.auto.get() and not self.busy:
            t = br.fingerprint()
            if t > self.built and time.time() - t > QUIET_SEC:
                cur = br.get_version()
                if cur != self.ver.get().strip() and self.root.focus_get() is not self.ver_entry:
                    self.ver.set(cur)  # 版本在別處改過, 不要用舊的蓋回去
                self.start(auto=True)
        self.root.after(WATCH_MS, self.watch)

    def close(self):
        if self.busy and not messagebox.askyesno("Chibi3D 打包工具", "還在打包，確定要關閉嗎？"):
            return
        self.root.destroy()


if __name__ == "__main__":
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except OSError:
        pass
    root = tk.Tk()
    Packager(root)
    root.mainloop()
