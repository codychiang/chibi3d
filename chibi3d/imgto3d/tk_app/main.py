"""
平面圖 -> 3D 列印 (STL / 3MF) 視窗程式

只用 Python 標準函式庫 (tkinter), 用系統 Python 直接執行即可。
實際轉換由 img2print.py 在使用者選擇的 venv 裡執行;
venv 不存在會自動建立, 缺少的套件會自動安裝。
"""
import json
import os
import queue
import shutil
import subprocess
import sys
import threading
import time
import tkinter as tk
from tkinter import colorchooser, filedialog, messagebox, ttk


APP = "平面圖轉 3D 列印"
HERE = os.path.dirname(os.path.abspath(__file__))
CORE = os.path.normpath(os.path.join(HERE, "..", "core"))  # 共用核心 (轉換程式 + 共用函式)
VIEWER = os.path.join(HERE, "viewer.py")
sys.path.insert(0, CORE)
from app_common import *  # noqa: E402,F401,F403  設定 / 環境 / 預估時間等共用函式
from app_common import WORKER  # noqa: E402
import progress_state  # noqa: E402  圖片旁邊的轉換進度狀態檔


# ---------------------------------------------------------------- GUI
class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(APP)
        # 依 DPI 縮放與螢幕大小決定視窗尺寸 (高 DPI 時字變大, 固定像素會被切掉)
        try:
            self.sf = max(1.0, float(self.tk.call("tk", "scaling")) / (96 / 72))
        except (tk.TclError, ValueError):
            self.sf = 1.0
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        taskbar = int(56 * self.sf)
        # 還原 (縮小) 時: 螢幕工作區的 4/5, 置中
        g = restored_geometry(0.8)
        if g:
            x, y, self.win_w, self.win_h = g
        else:
            self.win_w, self.win_h = int(sw * 0.8), int((sh - taskbar) * 0.8)
            x, y = (sw - self.win_w) // 2, (sh - taskbar - self.win_h) // 2
        self.geometry(f"{self.win_w}x{self.win_h}+{x}+{y}")
        self.minsize(min(int(900 * self.sf), sw - 20), min(int(560 * self.sf), sh - taskbar - 40))
        try:  # 啟動時放到最大 (還原時用上面算好的大小)
            self.state("zoomed")
        except tk.TclError:
            pass
        self.left_w = int(360 * self.sf)
        # 預覽圖邊長: 三張要能並排放進右欄, 也不能吃掉太多高度
        avail_w = self.win_w - self.left_w - int(70 * self.sf)
        self.thumb = int(max(140, min(360 * self.sf, avail_w / 4 - 10 * self.sf, self.win_h * 0.36)))
        self.cfg = load_cfg()
        self.q = queue.Queue()
        self.busy = False
        self.job = None  # "convert" / "install": 只有這兩種工作在跑時, 關閉視窗才需要確認
        self.stopped = False
        self.env_ok = False
        self.proc = None
        self.images = []
        self._photos = {}
        self.results = load_results()  # result_key(圖片) -> 該圖最後一次的轉換結果
        self._orig_cache = {}  # 圖片路徑 -> 原圖縮圖 png
        self._orig_want = None
        self._shown_result = None  # 目前預覽區顯示的轉換結果 (點圖放大用)
        self._build()
        self.after(100, self._pump)
        self.after(200, self._startup)

    # ---------- 版面
    def _build(self):
        style = ttk.Style(self)
        try:
            style.theme_use("vista")
        except tk.TclError:
            pass
        style.configure("Big.TButton", font=("Microsoft JhengHei UI", 11, "bold"), padding=8)
        font = ("Microsoft JhengHei UI", 10)
        self.option_add("*Font", font)

        # --- 環境列
        top = ttk.LabelFrame(self, text="Python 環境 (venv)", padding=8)
        top.pack(fill="x", padx=10, pady=(10, 5))
        self.var_venv = tk.StringVar(value=self.cfg.get("venv", ""))
        ttk.Entry(top, textvariable=self.var_venv, state="readonly").pack(side="left", fill="x", expand=True)
        ttk.Button(top, text="選擇 / 變更…", command=self.choose_venv).pack(side="left", padx=(6, 0))
        self.btn_install = ttk.Button(top, text="安裝 / 修復套件", command=self.install_deps)
        self.btn_install.pack(side="left", padx=(6, 0))
        self.lbl_env = ttk.Label(top, text="尚未檢查", width=34, anchor="w")
        self.lbl_env.pack(side="left", padx=(10, 0))

        body = ttk.Frame(self)
        body.pack(fill="both", expand=True, padx=10, pady=5)

        # --- 左: 圖片清單 + 參數
        left = ttk.Frame(body, width=self.left_w)
        left.pack(side="left", fill="y")
        left.pack_propagate(False)

        lf = ttk.LabelFrame(left, text="圖片", padding=6)
        self.lst = tk.Listbox(lf, selectmode="extended", activestyle="none", exportselection=False, height=3)
        self.lst.pack(fill="both", expand=True)
        self.lst.bind("<<ListboxSelect>>", self._on_select)
        bf = ttk.Frame(lf)
        bf.pack(fill="x", pady=(6, 0))
        ttk.Button(bf, text="加入圖片／模型…", command=self.add_images).pack(side="left")
        ttk.Button(bf, text="移除", command=self.remove_images).pack(side="left", padx=4)
        ttk.Button(bf, text="清空", command=self.clear_images).pack(side="left")

        pf = ttk.LabelFrame(left, text="參數", padding=8)
        p = self.cfg.get("params", {})
        self.var_h = tk.DoubleVar(value=p.get("height", 80.0))
        self.var_relief = tk.DoubleVar(value=p.get("relief", 0.35))
        # 舊設定檔記的 "ai" (TripoSR) 改成新的預設 "hy" (混元 3D, 形狀好很多); 使用者之後自己選的會記住
        mode0 = p.get("mode", "hy")
        if mode0 == "ai" and not p.get("mode_v2"):
            mode0 = "hy"
        self.var_mode = tk.StringVar(value=mode0)
        self.var_colors = tk.IntVar(value=p.get("colors", 4))
        # 舊版設定檔沒有 mode, 它的 res 是浮雕用的 220, 不沿用
        self.var_res = tk.IntVar(value=p.get("res", 256) if "mode" in p else 256)
        self.var_cpu = tk.BooleanVar(value=p.get("cpu", False))
        self.var_hyq = tk.StringVar(value=p.get("hy_quality", "fast"))
        self.var_paint = tk.BooleanVar(value=p.get("hy_paint", True))
        self.var_out = tk.StringVar(value=self.cfg.get("out", ""))

        self.var_preset = tk.StringVar(value=p.get("preset", "fine"))

        def row(parent, r, label, widget, hint=""):
            lb = ttk.Label(parent, text=label)
            lb.grid(row=r, column=0, sticky="w", pady=2)
            widget.grid(row=r, column=1, sticky="we", pady=2)
            if hint:
                ttk.Label(parent, text=hint, foreground="#777").grid(row=r, column=2, sticky="w", padx=(6, 0))
            return lb

        pf.columnconfigure(1, weight=1)
        # --- 參數組: 選一個就好, 旁邊寫用途和預估時間
        gf = ttk.Frame(pf)
        gf.grid(row=0, column=0, columnspan=3, sticky="we", pady=(0, 4))
        for key, (name, desc) in PRESETS.items():
            t = f"{name}　{desc}" + (f"（約 {fmt_min(preset_seconds(key))}）" if key != "custom" else "")
            ttk.Radiobutton(gf, text=t, value=key, variable=self.var_preset,
                            command=self._preset_changed).pack(anchor="w")
        row(pf, 1, "成品高度 (mm)", ttk.Spinbox(pf, from_=10, to=400, increment=5, textvariable=self.var_h, width=8))
        row(pf, 2, "印材顏色數", ttk.Spinbox(pf, from_=1, to=8, increment=1, textvariable=self.var_colors, width=8),
            "看印表機有幾色；人物建議 6")
        ttk.Label(pf, text="輸出資料夾").grid(row=3, column=0, sticky="w", pady=2)
        of = ttk.Frame(pf)
        of.grid(row=3, column=1, columnspan=2, sticky="we")
        ttk.Entry(of, textvariable=self.var_out).pack(side="left", fill="x", expand=True)
        ttk.Button(of, text="…", width=3, command=self.choose_out).pack(side="left", padx=(4, 0))
        ttk.Label(pf, text="空白 = 存在圖片所在的資料夾", foreground="#777").grid(
            row=4, column=1, columnspan=2, sticky="w")
        self.lbl_est = ttk.Label(pf, text="", foreground="#1f4e8c", font=("Microsoft JhengHei UI", 10, "bold"))
        self.lbl_est.grid(row=5, column=0, columnspan=3, sticky="w", pady=(4, 0))

        # --- 進階設定: 只有選「自訂」時才顯示
        adv = self.adv = ttk.LabelFrame(pf, text="進階設定", padding=6)
        adv.columnconfigure(1, weight=1)
        mf = ttk.Frame(adv)
        mf.grid(row=0, column=0, columnspan=3, sticky="w")
        for val, txt in (("hy", "混元 3D"), ("ai", "TripoSR"), ("relief", "浮雕")):
            ttk.Radiobutton(mf, text=txt, value=val, variable=self.var_mode,
                            command=self._mode_changed).pack(side="left", padx=(0, 8))
        ttk.Label(adv, text="混元形狀").grid(row=1, column=0, sticky="w", pady=2)
        qf = ttk.Frame(adv)
        qf.grid(row=1, column=1, columnspan=2, sticky="w")
        self.rb_fast = ttk.Radiobutton(qf, text=HY_SHAPE_TIME["fast"], value="fast",
                                       variable=self.var_hyq, command=self._update_estimate)
        self.rb_fast.pack(side="left")
        self.rb_fine = ttk.Radiobutton(qf, text=HY_SHAPE_TIME["fine"], value="fine",
                                       variable=self.var_hyq, command=self._update_estimate)
        self.rb_fine.pack(side="left", padx=(8, 0))
        self.cb_paint = ttk.Checkbutton(adv, text=f"AI 360 度貼圖（{HY_PAINT_TIME}；關掉改用照片投影）",
                                        variable=self.var_paint, command=self._update_estimate)
        self.cb_paint.grid(row=2, column=0, columnspan=3, sticky="w", pady=2)
        row(adv, 3, "細緻度", ttk.Spinbox(adv, from_=96, to=400, increment=32, textvariable=self.var_res, width=6),
            "越大越細、越慢")
        self.sp_relief = ttk.Spinbox(adv, from_=0.05, to=1.5, increment=0.05, textvariable=self.var_relief, width=6)
        self.lb_relief = row(adv, 4, "浮雕厚度", self.sp_relief, "只用於浮雕")
        ttk.Checkbutton(adv, text="強制使用 CPU（會慢很多）", variable=self.var_cpu,
                        command=self._update_estimate).grid(row=5, column=0, columnspan=3, sticky="w", pady=2)
        self._preset_changed(init=True)

        af = ttk.Frame(left)
        self.btn_run = ttk.Button(af, text="開始轉換（自動輸出 STL + 3MF）", style="Big.TButton",
                                  command=self.run_convert)
        self.btn_run.pack(fill="x")
        af2 = ttk.Frame(left)
        af2.columnconfigure(0, weight=1, uniform="b")
        af2.columnconfigure(1, weight=1, uniform="b")
        self.btn_stop = ttk.Button(af2, text="停止", command=self.stop, state="disabled")
        self.btn_stop.grid(row=0, column=0, sticky="we", padx=(0, 3))
        ttk.Button(af2, text="開啟輸出資料夾", command=self.open_out).grid(row=0, column=1, sticky="we", padx=(3, 0))
        # 由下往上排: 按鈕、參數先佔好位置, 圖片清單拿剩下的空間 (進階設定展開時清單自己縮小, 按鈕不會被擠出去)
        af2.pack(side="bottom", fill="x", pady=(6, 0))
        af.pack(side="bottom", fill="x", pady=(8, 0))
        pf.pack(side="bottom", fill="x", pady=(8, 0))
        lf.pack(side="top", fill="both", expand=True)

        # --- 右: 預覽 + 記錄
        right = ttk.Frame(body)
        right.pack(side="left", fill="both", expand=True, padx=(10, 0))
        pv = ttk.LabelFrame(right, text="預覽（點圖可另開視窗放大，滾輪縮放）", padding=6)
        pv.pack(fill="x")
        self.pv_labels = {}
        self._blank = tk.PhotoImage(width=self.thumb, height=self.thumb)
        self.pv_titles = {}
        for i, (key, title) in enumerate([("orig", "原圖"), ("nobg", "去背"), ("mid", "上色（分色前）"),
                                          ("preview", "3D 模型（分色後）")]):
            fr = ttk.Frame(pv)
            fr.grid(row=0, column=i, padx=4)
            self.pv_titles[key] = ttk.Label(fr, text=title)
            self.pv_titles[key].pack()
            lb = tk.Label(fr, image=self._blank, bg="#eef0f3", relief="flat", bd=0, cursor="hand2")
            lb.pack()
            lb.bind("<Button-1>", lambda e, k=key: self.open_viewer(k))
            self.pv_labels[key] = lb
        wrap = 4 * self.thumb + int(32 * self.sf)
        self.lbl_info = ttk.Label(pv, text="", foreground="#335", wraplength=wrap)
        self.lbl_info.grid(row=1, column=0, columnspan=4, sticky="w", pady=(6, 0))
        self.lbl_files = ttk.Label(pv, text="", foreground="#1a7f37", wraplength=wrap)
        self.lbl_files.grid(row=2, column=0, columnspan=4, sticky="w")
        self.pal_frame = ttk.Frame(pv)
        self.pal_frame.grid(row=3, column=0, columnspan=4, sticky="w", pady=(4, 0))

        self.prog = ttk.Progressbar(right, mode="determinate", maximum=100)
        self.prog.pack(fill="x", pady=(8, 2))
        self.lbl_status = ttk.Label(right, text="就緒")
        self.lbl_status.pack(anchor="w")

        lg = ttk.LabelFrame(right, text="記錄", padding=4)
        lg.pack(fill="both", expand=True, pady=(4, 0))
        self.txt = tk.Text(lg, height=10, wrap="word", font=("Consolas", 9), bg="#1e1e1e", fg="#d4d4d4",
                           insertbackground="#d4d4d4")
        sb = ttk.Scrollbar(lg, command=self.txt.yview)
        self.txt.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.txt.pack(fill="both", expand=True)

        self.protocol("WM_DELETE_WINDOW", self.on_close)

    # ---------- 工具
    def log(self, s):
        self.q.put(("log", s))

    def _pump(self):
        try:
            while True:
                kind, val = self.q.get_nowait()
                if kind == "log":
                    self.txt.insert("end", val.rstrip("\n") + "\n")
                    self.txt.see("end")
                elif kind == "status":
                    self.lbl_status.config(text=val)
                elif kind == "prog":
                    self.prog.config(mode="determinate")
                    self.prog.stop()
                    self.prog["value"] = val
                elif kind == "indet":
                    self.prog.config(mode="indeterminate")
                    self.prog.start(12)
                elif kind == "env":
                    self._set_env_label(*val)
                elif kind == "result":
                    key = result_key(val["src"])
                    self.results.pop(key, None)  # 移到最後 = 最新
                    self.results[key] = val
                    try:
                        save_results(self.results)
                    except OSError as e:
                        self.log(f"(無法儲存轉換紀錄: {e})")
                    self.show_result(val)
                elif kind == "orig":
                    self._set_orig(*val)
                elif kind == "select":
                    self._select_path(val)
                elif kind == "done":
                    self._set_busy(False)
                    if val:
                        # 延後執行, 確保佇列裡後續的 done 不會把新工作的忙碌狀態蓋掉
                        self.after(150, val)
        except queue.Empty:
            pass
        self.after(100, self._pump)

    def _set_env_label(self, ok, text):
        self.env_ok = ok
        self.lbl_env.config(text=text, foreground="#1a7f37" if ok else "#b35900")

    def _set_busy(self, b):
        self.busy = b
        st = "disabled" if b else "normal"
        self.btn_run.config(state=st)
        self.btn_install.config(state=st)
        self.btn_stop.config(state="normal" if b else "disabled")
        if not b and str(self.prog.cget("mode")) == "indeterminate":
            # 只停止跑動畫的不確定模式; 確定模式的 stop() 會把完成的 100% 歸零
            self.prog.stop()
            self.prog.config(mode="determinate", value=0)

    def save(self):
        self.cfg["venv"] = self.var_venv.get()
        self.cfg["out"] = self.var_out.get()
        # 圖片清單與目前選取的那張, 下次開啟時還原
        self.cfg["images"] = list(self.images)
        self.cfg["selected"] = self._orig_want if self._orig_want in self.images else None
        try:
            self.cfg["params"] = {"height": float(self.var_h.get()), "relief": float(self.var_relief.get()),
                                  "res": int(self.var_res.get()), "cpu": bool(self.var_cpu.get()),
                                  "mode": self.var_mode.get(), "colors": int(self.var_colors.get()),
                                  "mode_v2": True, "preset": self.var_preset.get(),
                                  "hy_quality": self.var_hyq.get(), "hy_paint": bool(self.var_paint.get())}
        except (tk.TclError, ValueError):
            pass
        save_cfg(self.cfg)
        self._update_estimate()  # 圖片清單變動時都會經過這裡

    def run_stream(self, cmd, env=None, on_line=None):
        """執行子程序, 輸出逐行寫入記錄; 回傳 exit code"""
        self.log("> " + " ".join(f'"{c}"' if " " in c else c for c in cmd))
        self.proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env,
                                     creationflags=NO_WINDOW, text=True, encoding="utf-8", errors="replace",
                                     bufsize=1)
        for line in self.proc.stdout:
            line = line.rstrip("\r\n")
            if not line:
                continue
            if on_line and on_line(line):
                continue
            self.log(line)
        code = self.proc.wait()
        self.proc = None
        return code

    def bg(self, fn, *a):
        self._set_busy(True)
        threading.Thread(target=fn, args=a, daemon=True).start()

    # ---------- 啟動流程
    def _startup(self):
        gpu = detect_nvidia()
        self.gpu = gpu
        self.log(f"系統 Python : {base_python()}  ({sys.version.split()[0]})")
        self.log(f"NVIDIA GPU  : {gpu or '未偵測到 (將使用 CPU)'}")
        self.log(f"設定檔      : {CFG_FILE}")
        self._restore_images()
        venv = self.cfg.get("venv")
        if not venv:
            messagebox.showinfo(APP, "第一次使用：請選擇 Python venv 的資料夾。\n"
                                     "可以選現有的 venv，或選一個空資料夾 (或新建資料夾)，\n"
                                     "程式會在裡面建立 venv 並自動安裝需要的套件。")
            self.choose_venv()
        elif not is_venv(venv):
            self._set_env_label(False, "找不到 venv")
            messagebox.showwarning(APP, f"找不到之前使用的 venv：\n{venv}\n\n請重新選擇。")
            self.choose_venv()
        else:
            self.bg(self._ensure_env, venv, False)

    def choose_venv(self):
        if self.busy:
            return
        cur = self.var_venv.get()
        init = os.path.dirname(cur) if cur and os.path.isdir(os.path.dirname(cur)) else (
            r"D:\pyvenv" if os.path.isdir(r"D:\pyvenv") else None)
        d = filedialog.askdirectory(title="選擇 venv 資料夾 (選空資料夾會自動建立 venv)", initialdir=init)
        if not d:
            if not is_venv(cur):
                self._set_env_label(False, "未選擇 venv")
            return
        venv = os.path.normpath(d)
        state = venv_dir_state(venv)
        if state == "other" and not messagebox.askyesno(
                APP, f"這個資料夾不是空的，也不是 venv：\n{venv}\n\n要在這裡建立 venv 嗎？"):
            return
        self.var_venv.set(venv)
        self.save()
        self.bg(self._ensure_env, venv, True)

    def _check(self, venv):
        py = venv_python(venv)
        try:
            out = subprocess.run([py, "-c", CHECK_SCRIPT % list(REQUIRED)], capture_output=True, text=True,
                                 timeout=180, creationflags=NO_WINDOW, env=worker_env(venv),
                                 encoding="utf-8", errors="replace")
        except Exception as e:
            self.log(f"檢查失敗: {e}")
            return None
        for line in out.stdout.splitlines():
            if line.startswith("CHECK "):
                return json.loads(line[6:])
        self.log(out.stdout + out.stderr)
        return None

    def _ensure_env(self, venv, auto_install):
        """確認 venv 存在 (不存在就建立) + 檢查套件 (缺少就安裝)"""
        try:
            if not is_venv(venv):
                self.q.put(("status", "建立 venv 中…"))
                self.q.put(("indet", None))
                self.log(f"在 {venv} 建立 venv")
                os.makedirs(venv, exist_ok=True)
                self.job = "install"
                try:
                    code = self.run_stream([base_python(), "-m", "venv", venv])
                    if code != 0 or not is_venv(venv):
                        self.q.put(("env", (False, "venv 建立失敗")))
                        return
                    self.run_stream([venv_python(venv), "-m", "pip", "install", "-q", "--upgrade", "pip"] + PIP_NET)
                finally:
                    self.job = None
                auto_install = True
            self.q.put(("status", "檢查套件中…"))
            self.q.put(("indet", None))
            info = self._check(venv)
            if info is None:
                self.q.put(("env", (False, "無法執行 venv 的 Python")))
                return
            if info["missing"]:
                self.log("缺少套件: " + ", ".join(info["missing"]))
                if not auto_install:
                    self.q.put(("done", lambda: self._ask_install(info["missing"])))
                    return
                self._install(venv, info)
                info = self._check(venv)
                if info is None or info["missing"]:
                    miss = ", ".join(info["missing"]) if info else "?"
                    self.q.put(("env", (False, f"仍缺少: {miss}")))
                    self.log("套件安裝未完成。網路不穩時可按「安裝 / 修復套件」重試 (會接續下載)。")
                    return
            dev = "GPU (CUDA)" if info.get("cuda") else "CPU"
            self.q.put(("env", (True, f"就緒  torch {info.get('torch')}  {dev}")))
            self.log(f"環境就緒: torch {info.get('torch')}, 運算裝置 {dev}")
            if self.gpu and not info.get("cuda"):
                self.log("提示: 偵測到 NVIDIA GPU 但 torch 是 CPU 版。可按「安裝 / 修復套件」改裝 CUDA 版。")
        finally:
            self.q.put(("status", "就緒"))
            self.q.put(("done", None))

    def _ask_install(self, missing):
        if messagebox.askyesno(APP, "這個 venv 缺少以下套件：\n\n  " + ", ".join(missing) +
                                    "\n\n要現在自動安裝嗎？（PyTorch 約 2~3 GB，需要一些時間）"):
            self.install_deps()
        else:
            self._set_env_label(False, "缺少套件")

    def install_deps(self):
        venv = self.var_venv.get()
        if not venv:
            self.choose_venv()
            return
        self.bg(self._install_flow, venv)

    def _install_flow(self, venv):
        if not is_venv(venv):
            self._ensure_env(venv, True)
            return
        try:
            info = self._check(venv) or {"missing": list(REQUIRED), "torch": None, "cuda": False}
            self._install(venv, info, force_torch_check=True)
        finally:
            self.q.put(("done", lambda: self.bg(self._ensure_env, venv, False)))

    def _install(self, venv, info, force_torch_check=False):
        self.job = "install"
        try:
            self._install_impl(venv, info, force_torch_check)
        finally:
            self.job = None

    def _install_impl(self, venv, info, force_torch_check=False):
        py = venv_python(venv)
        self.q.put(("indet", None))
        need_torch = "torch" in info["missing"] or (force_torch_check and self.gpu and not info.get("cuda"))
        if need_torch:
            if self.gpu:
                idx = "https://download.pytorch.org/whl/cu126"
                self.log(f"安裝 PyTorch (CUDA 版, 給 {self.gpu})，檔案約 2.6 GB，請耐心等候…")
            else:
                idx = "https://download.pytorch.org/whl/cpu"
                self.log("安裝 PyTorch (CPU 版)…")
            self.q.put(("status", "安裝 PyTorch 中 (檔案很大，可能要數分鐘~數十分鐘)…"))
            args = [py, "-m", "pip", "install", "torch", "torchvision", "--index-url", idx] + PIP_NET
            if force_torch_check and info.get("torch") and self.gpu and not info.get("cuda"):
                args.append("--force-reinstall")
            if self.run_stream(args) != 0:
                self.log("PyTorch 安裝失敗 (常見原因: 網路中斷)。可再按一次「安裝 / 修復套件」重試。")
        pkgs = [p for m, p in REQUIRED.items() if p and m in info["missing"]]
        if pkgs:
            self.q.put(("status", "安裝其他套件中…"))
            self.log("安裝: " + " ".join(pkgs))
            if self.run_stream([py, "-m", "pip", "install"] + pkgs + PIP_NET) != 0:
                self.log("部分套件安裝失敗，可再按一次「安裝 / 修復套件」重試。")
        # 套件裝好後順便把 AI 模型先下載好 (第一次轉換才不用等; 已下載的會跳過)
        check = self._check(venv)
        if check and not check["missing"]:
            self.q.put(("status", "下載 AI 模型中 (第一次約 32 GB)…"))
            self.run_stream([py, MODELS_SCRIPT], env=worker_env(venv))

    # ---------- 圖片
    def add_images(self):
        files = filedialog.askopenfilenames(
            title="選擇圖片", initialdir=self.cfg.get("last_img_dir"),
            filetypes=[("圖片或 3D 模型", "*.jpg *.jpeg *.png *.bmp *.webp *.tif *.tiff "
                                         + " ".join("*" + e for e in MODEL_EXTS)),
                       ("圖片", "*.jpg *.jpeg *.png *.bmp *.webp *.tif *.tiff"),
                       ("3D 模型 (Tripo / Meshy / 混元 3D 等匯出的 GLB、OBJ…)", " ".join("*" + e for e in MODEL_EXTS)),
                       ("所有檔案", "*.*")])
        for f in files:
            f = os.path.normpath(f)
            if f not in self.images:
                self.images.append(f)
                self.lst.insert("end", os.path.basename(f))
        if files:
            self.cfg["last_img_dir"] = os.path.dirname(files[0])
            self._select_path(os.path.normpath(files[-1]))
            self.save()

    def remove_images(self):
        for i in reversed(self.lst.curselection()):
            self.lst.delete(i)
            del self.images[i]
        if self.images:
            self._select_path(self.images[0])
        else:
            self._clear_previews()
        self.save()

    def clear_images(self):
        self.lst.delete(0, "end")
        self.images.clear()
        self._clear_previews()
        self.save()

    def _restore_images(self):
        """還原上次開的圖片清單; 已經不存在的檔案略過"""
        saved = [os.path.normpath(p) for p in self.cfg.get("images") or [] if isinstance(p, str)]
        missing = [p for p in saved if not os.path.isfile(p)]
        for p in saved:
            if os.path.isfile(p) and p not in self.images:
                self.images.append(p)
                self.lst.insert("end", os.path.basename(p))
        if missing:
            self.log(f"上次的圖片有 {len(missing)} 張已不存在，已略過：" + "、".join(os.path.basename(p) for p in missing))
        if self.images:
            sel = self.cfg.get("selected")
            sel = os.path.normpath(sel) if isinstance(sel, str) else None
            self._select_path(sel if sel in self.images else self.images[-1])
            self.log(f"已載入上次的 {len(self.images)} 張圖片")
        self._update_estimate()

    # ---------- 預覽
    def _select_path(self, path):
        if path not in self.images:
            return
        i = self.images.index(path)
        self.lst.selection_clear(0, "end")
        self.lst.selection_set(i)
        self.lst.see(i)
        self._show_image(path)

    def _on_select(self, _evt=None):
        sel = self.lst.curselection()
        if sel:
            self._show_image(self.images[sel[-1]])
            self.save()

    def _show_image(self, path):
        """顯示原圖; 這張圖轉換過的話一併顯示它的結果, 否則清空結果區"""
        r = sidecar_result(path)
        if not result_usable(r):
            r = self.results.get(result_key(path))
        if result_usable(r):
            self.show_result(r)
            try:
                if os.path.getmtime(path) > os.path.getmtime(r["stl"]):
                    self.lbl_files.config(text=self.lbl_files.cget("text") + "　⚠ 圖片在上次轉換後有修改過",
                                          foreground="#b35900")
            except OSError:
                pass
        else:
            self._clear_previews(keep_orig=True)
        self._orig_want = path
        if path in self._orig_cache:
            self._set_orig(path, self._orig_cache[path])
        else:
            self.pv_labels["orig"].config(image=self._blank)
            threading.Thread(target=self._make_orig_thumb, args=(path,), daemon=True).start()

    def _make_orig_thumb(self, path):
        """tkinter 讀不了 JPG: 用 venv 的 Pillow 做縮圖; venv 還沒好時, PNG/GIF 直接讀"""
        import hashlib
        import tempfile
        out_dir = os.path.join(tempfile.gettempdir(), "img2print_preview")
        os.makedirs(out_dir, exist_ok=True)
        key = hashlib.md5(f"{path}|{os.path.getmtime(path)}|{self.thumb}".encode()).hexdigest()[:12]
        out = os.path.join(out_dir, f"orig_{key}.png")
        if not os.path.isfile(out):
            py = venv_python(self.var_venv.get()) if self.var_venv.get() else ""
            if is_model_file(path):  # 3D 模型: 用 img2print.model_thumb 畫正面
                script = (f"import sys\nsys.path.insert(0, {CORE!r})\nimport img2print\n"
                          "img2print.model_thumb(sys.argv[1], sys.argv[2], int(sys.argv[3]))\n")
            else:
                script = (
                    "import sys\nfrom PIL import Image, ImageOps\n"
                    "src, dst, n = sys.argv[1], sys.argv[2], int(sys.argv[3])\n"
                    "im = ImageOps.exif_transpose(Image.open(src)).convert('RGBA')\n"
                    "im.thumbnail((n, n))\n"
                    "bg = Image.new('RGB', (n, n), (238, 240, 243))\n"
                    "bg.paste(im, ((n - im.width) // 2, (n - im.height) // 2), im)\n"
                    "bg.save(dst)\n")
            ok = False
            if py and os.path.isfile(py):
                try:
                    ok = subprocess.run([py, "-c", script, path, out, str(self.thumb)], timeout=180,
                                        creationflags=NO_WINDOW, capture_output=True).returncode == 0
                except Exception:
                    ok = False
            if not ok:
                out = path if path.lower().endswith((".png", ".gif")) else None
        self.q.put(("orig", (path, out)))

    def _set_orig(self, path, png):
        if png:
            self._orig_cache[path] = png
        if path != self._orig_want:
            return  # 使用者已經切到別張
        lb = self.pv_labels["orig"]
        if not png:
            lb.config(image=self._blank)
            self.pv_titles["orig"].config(text="原圖（環境就緒後可預覽）")
            return
        try:
            ph = tk.PhotoImage(file=png)
            f = max(1, -(-max(ph.width(), ph.height()) // self.thumb))  # 直接讀的大圖用整數倍縮小
            if f > 1:
                ph = ph.subsample(f, f)
            self._photos["orig"] = ph
            lb.config(image=ph)
            self.pv_titles["orig"].config(text=f"原圖：{os.path.basename(path)}")
        except tk.TclError:
            lb.config(image=self._blank)

    def open_viewer(self, key):
        """另開放大視窗 (viewer.py, 用 venv 的 Python 跑, 才有 Pillow 可平滑縮放、讀 JPG)"""
        titles = {"orig": "原圖", "nobg": "去背", "mid": self.pv_titles["mid"].cget("text"),
                  "preview": "3D 模型（分色後）"}
        if key == "orig":
            path = self._orig_want
        else:
            r = self._shown_result or {}
            path = r.get(f"{key}_big") if os.path.isfile(r.get(f"{key}_big") or "") else r.get(key)
        if not path or not os.path.isfile(path):
            return  # 這格還沒有圖
        venv = self.var_venv.get()
        pyw = os.path.join(venv, "Scripts", "pythonw.exe") if venv else ""
        if not os.path.isfile(pyw):
            pyw = venv_python(venv) if venv else ""
        if not (pyw and os.path.isfile(pyw)) or not os.path.isfile(VIEWER):
            messagebox.showinfo(APP, "放大檢視需要 Python 環境就緒（venv 裡的 Pillow）。")
            return
        name = os.path.basename(self._orig_want or path)
        subprocess.Popen([pyw, VIEWER, path, f"{titles[key]} - {name}"], creationflags=NO_WINDOW)

    def _clear_previews(self, keep_orig=False):
        self._shown_result = None
        for key, lb in self.pv_labels.items():
            if keep_orig and key == "orig":
                continue
            lb.config(image=self._blank)
        if not keep_orig:
            self._orig_want = None
            self.pv_titles["orig"].config(text="原圖")
        self.lbl_info.config(text="")
        self.lbl_files.config(text="")
        for w in self.pal_frame.winfo_children():
            w.destroy()

    def choose_out(self):
        d = filedialog.askdirectory(title="選擇輸出資料夾",
                                    initialdir=self.var_out.get() or self.cfg.get("last_img_dir"))
        if d:
            self.var_out.set(os.path.normpath(d))
            self.save()

    def open_out(self):
        d = self.var_out.get().strip()
        if not d:
            if not self.images:
                messagebox.showinfo(APP, "輸出資料夾為空白 (= 圖片所在的資料夾)，請先加入圖片。")
                return
            d = os.path.dirname(self.images[0])
        os.makedirs(d, exist_ok=True)
        os.startfile(d)

    # ---------- 轉換
    def run_convert(self):
        if not self.images:
            messagebox.showwarning(APP, "請先加入圖片。")
            return
        if not self.env_ok:
            if messagebox.askyesno(APP, "Python 環境還沒準備好。要先檢查 / 安裝嗎？"):
                self.install_deps()
            return
        if not os.path.isfile(WORKER):
            messagebox.showerror(APP, f"找不到轉換程式：\n{WORKER}\n請把 img2print.py 放在同一個資料夾。")
            return
        try:
            params = (float(self.var_h.get()), float(self.var_relief.get()), int(self.var_res.get()),
                      self.var_mode.get(), max(1, min(8, int(self.var_colors.get()))))
        except (tk.TclError, ValueError):
            messagebox.showwarning(APP, "參數格式不正確。")
            return
        # 上次沒轉完 (狀態檔裡有可重用的去背 / 形狀 / 貼圖): 問要繼續還是從頭開始
        restart = False
        partial = [(p, s) for p in self.images for s in [progress_state.summary(p)] if s and s["resumable"]]
        if partial:
            lines = "\n".join(f"• {os.path.basename(p)}：{s['label']}" for p, s in partial[:6])
            more = f"\n…另外還有 {len(partial) - 6} 張" if len(partial) > 6 else ""
            ans = messagebox.askyesnocancel(
                APP, f"有 {len(partial)} 張圖上次沒有轉換完：\n\n{lines}{more}\n\n"
                     "要從中斷處繼續嗎？\n\n是 = 繼續（重用已完成的部分，比較快）\n否 = 從頭開始（全部重跑）")
            if ans is None:
                return
            restart = not ans
        self.save()
        self.stopped = False
        self.bg(self._convert_all, list(self.images), params, bool(self.var_cpu.get()), self.var_out.get().strip(),
                restart)

    def _convert_all(self, images, params, cpu, out, restart=False):
        self.job = "convert"
        try:
            self._convert_all_impl(images, params, cpu, out, restart)
        finally:
            self.job = None

    def _convert_all_impl(self, images, params, cpu, out, restart=False):
        venv = self.var_venv.get()
        h, relief, res, mode, colors = params
        n = len(images)
        ok = 0
        out_dirs = []
        after = None
        try:
            for k, img in enumerate(images):
                if self.stopped:
                    break
                self.log(f"\n===== [{k + 1}/{n}] {os.path.basename(img)} =====")
                self.q.put(("select", img))  # 預覽切到正在處理的這張
                img_out = out or os.path.dirname(img)
                cmd = [venv_python(venv), "-u", WORKER, img, "--out", img_out, "--height", str(h),
                       "--relief", str(relief), "--res", str(res), "--thumb", str(self.thumb),
                       "--mode", mode, "--colors", str(colors), "--hy-quality", self.var_hyq.get()]
                if not self.var_paint.get():
                    cmd.append("--no-paint")
                if cpu:
                    cmd.append("--cpu")
                if restart:
                    cmd.append("--restart")

                cur = {"step": "啟動中…", "upd": time.time()}

                def on_line(line, k=k, cur=cur):
                    if line.startswith("PROGRESS "):
                        _, i, tot, msg = line.split(" ", 3)
                        pct = (k + int(i) / int(tot)) / n * 100
                        cur.update(step=msg, detail="", upd=time.time())
                        self.q.put(("prog", pct))
                        self.q.put(("status", f"[{k + 1}/{n}] {msg}"))
                        self.log(f"[{i}/{tot}] {msg}")
                        return True
                    if line.startswith("DETAIL "):  # 目前步驟裡正在做的事
                        cur.update(detail=line[7:], upd=time.time())
                        self.q.put(("status", f"[{k + 1}/{n}] {cur['step']}  —  {line[7:]}"))
                        self.log("  · " + line[7:])
                        return True
                    if line.startswith("ACTIVITY "):  # 心跳: 顯示 CPU/GPU, 判斷運作中還是卡住
                        try:
                            a = json.loads(line[9:])
                        except ValueError:
                            return True
                        busy = a.get("cores", 0) >= 0.05 or a.get("gpu", 0) >= 5
                        idle_for = time.time() - cur.get("upd", time.time())
                        if not busy and idle_for > 90:
                            act = f"⚠ {idle_for:.0f} 秒沒有新進度，CPU/GPU 都閒置，可能卡住了"
                        else:
                            act = f"{'運作中' if busy else '等待中'} CPU {a.get('cpu', 0):.0f}%"
                            if "gpu" in a:
                                act += f" GPU {a['gpu']:.0f}% 顯存 {a['vram'] / 1024:.1f}/{a['vram_total'] / 1024:.1f}GB"
                        self.q.put(("status", f"[{k + 1}/{n}] {cur['step']}  —  {cur.get('detail', '')}   [{act}]"))
                        return True
                    if line.startswith("RESULT "):
                        r = json.loads(line[7:])
                        r["src"] = img
                        self.q.put(("result", r))
                        self.log(f"✔ 已輸出 STL：{r['stl']}")
                        self.log(f"✔ 已輸出 3MF（分色後，多色列印）：{r['3mf']}")
                        if r.get("3mf_raw"):
                            self.log(f"✔ 已輸出 3MF（分色前，全彩）：{r['3mf_raw']}")
                        return True
                    return False

                code = self.run_stream(cmd, env=worker_env(venv), on_line=on_line)
                if code == 0:
                    ok += 1
                    if img_out not in out_dirs:
                        out_dirs.append(img_out)
                elif not self.stopped:
                    self.log(f"!! 轉換失敗 (exit {code})")
            self.q.put(("prog", 100))
            msg = "已停止" if self.stopped else f"完成 {ok}/{n}"
            self.q.put(("status", msg + ("，每張都已輸出 STL 與分色前／分色後兩個 3MF" if ok else "")))
            self.log(f"\n{msg}，輸出在 {out or '各圖片所在的資料夾'}")
            if ok and not self.stopped:
                def after(ok=ok, n=n, dirs=out_dirs):
                    where = "\n".join(dirs)
                    if messagebox.askyesno(APP, f"完成 {ok}/{n} 張，每張都已輸出 STL、分色前（全彩）與"
                                                f"分色後（多色）兩個 3MF：\n\n{where}"
                                                f"\n\n要開啟輸出資料夾嗎？"):
                        for d in dirs:
                            os.startfile(d)
        finally:
            self.q.put(("done", after))

    def show_result(self, r):
        self._shown_result = r
        mode = r.get("mode")
        self.pv_titles["nobg"].config(text="匯入模型（正面）" if mode == "import" else "去背")
        self.pv_titles["mid"].config(text="深度圖" if mode == "relief" else "上色（分色前）")
        for key in ("nobg", "mid", "preview"):
            p = r.get(key)
            if p and os.path.isfile(p):
                try:
                    ph = tk.PhotoImage(file=p)
                    # 舊紀錄的預覽可能是別的視窗大小產生的: 比格子大就整數倍縮小
                    f = max(1, -(-max(ph.width(), ph.height()) // self.thumb))
                    if f > 1:
                        ph = ph.subsample(f, f)
                    self._photos[key] = ph
                    self.pv_labels[key].config(image=ph)
                except tk.TclError:
                    self.pv_labels[key].config(image=self._blank)
            else:
                self.pv_labels[key].config(image=self._blank)
        w, d, h = r["size_mm"]
        self.lbl_info.config(text=f"{r['name']}：寬 {w} × 厚 {d} × 高 {h} mm，{r['faces']:,} 面，"
                                  f"{'水密，可直接切片列印' if r['watertight'] else '⚠ 非水密，切片軟體可能需要修復'}")
        raw = f"、{os.path.basename(r['3mf_raw'])}（全彩）" if r.get("3mf_raw") else ""
        self.lbl_files.config(text=f"✔ 已輸出：{os.path.basename(r['stl'])}（單色）{raw}、"
                                   f"{os.path.basename(r['3mf'])}（多色）（位於 {os.path.dirname(r['stl'])}）",
                              foreground="#1a7f37")
        # 印材色塊: 在切片軟體裡把印材 N 設成接近這個顏色的線材
        for w in self.pal_frame.winfo_children():
            w.destroy()
        pal = r.get("palette") or []
        if len(pal) > 1:
            ttk.Label(self.pal_frame, text="印材（點色塊改顏色）：").pack(side="left")
            for i, (c, s) in enumerate(zip(pal, r.get("share", []))):
                sw = tk.Label(self.pal_frame, text=f" {i + 1} ", bg=c, relief="solid", bd=1, cursor="hand2",
                              fg="#000" if self._is_light(c) else "#fff")
                sw.pack(side="left", padx=(4, 1))
                sw.bind("<Button-1>", lambda e, i=i: self.edit_palette(i))
                ttk.Label(self.pal_frame, text=f"{c} {s * 100:.0f}%").pack(side="left", padx=(0, 6))

    def edit_palette(self, i):
        """改第 i 個印材的顏色; 改成和別的印材同色 = 合併。只重新輸出分色後 3MF, 不重跑 AI。"""
        r = self._shown_result
        src = self._orig_want
        if self.busy or not r or not src:
            return
        pal = list(r.get("palette") or [])
        c = colorchooser.askcolor(initialcolor=pal[i], parent=self,
                                  title=f"印材 {i + 1} 的顏色（設成和其他印材相同 = 合併）")
        if not c or not c[1]:
            return
        new = c[1].upper()
        if new == pal[i].upper():
            return
        pal[i] = new
        venv = self.var_venv.get()
        cmd = [venv_python(venv), "-u", WORKER, src, "--recolor", "--palette", ",".join(pal),
               "--thumb", str(self.thumb)]

        def run():
            self.job = "convert"
            try:
                self.q.put(("indet", None))
                self.q.put(("status", "重新指定印材顏色…"))

                def on_line(line):
                    if line.startswith("RESULT "):
                        res = json.loads(line[7:])
                        res["src"] = src
                        self.q.put(("result", res))
                        return True
                    return line.startswith("PROGRESS ")

                code = self.run_stream(cmd, env=worker_env(venv), on_line=on_line)
                self.q.put(("status", "已更新印材顏色" if code == 0 else "更新印材顏色失敗"))
            finally:
                self.job = None
                self.q.put(("done", None))

        self.bg(run)

    @staticmethod
    def _is_light(hexcol):
        r, g, b = (int(hexcol[i:i + 2], 16) for i in (1, 3, 5))
        return 0.299 * r + 0.587 * g + 0.114 * b > 140

    def _preset_changed(self, init=False):
        key = self.var_preset.get()
        if key in PRESET_VALUES:
            mode, q, paint, res = PRESET_VALUES[key]
            self.var_mode.set(mode)
            self.var_hyq.set(q)
            self.var_paint.set(paint)
            self.var_res.set(res)
            self.var_cpu.set(False)
            self.adv.grid_remove()
        else:  # 自訂: 顯示進階設定
            self.adv.grid(row=6, column=0, columnspan=3, sticky="we", pady=(6, 0))
        self._mode_changed(init=True)
        if not init:
            self.save()

    def _mode_changed(self, init=False):
        mode = self.var_mode.get()
        relief = mode == "relief"
        self.sp_relief.config(state="normal" if relief else "disabled")
        hy = "normal" if mode == "hy" else "disabled"
        for w in (self.rb_fast, self.rb_fine, self.cb_paint):
            w.config(state=hy)
        if not init:
            # 兩種模式的細緻度預設值不同
            self.var_res.set(220 if relief else 256)
        self._update_estimate()

    def _estimate_seconds(self, path):
        """一張的預估秒數 (這台電腦用 GPU 實測; 已下載好模型的情況)"""
        if is_model_file(path):
            return EST_SEC["import"]
        mode = self.var_mode.get()
        if mode == "hy":
            sec = EST_SEC["hy_base"] + EST_SEC["hy_shape_" + self.var_hyq.get()]
            sec += EST_SEC["hy_paint"] if self.var_paint.get() else EST_SEC["hy_project"]
        else:
            sec = EST_SEC[mode]
        return sec

    def _update_estimate(self):
        if not hasattr(self, "lbl_est"):
            return
        imgs = self.images or ["x.jpg"]
        per = [self._estimate_seconds(p) for p in imgs]
        if self.images and len(self.images) > 1:
            txt = f"預估：{len(per)} 張共約 {fmt_min(sum(per))}"
        else:
            txt = f"預估：約 {fmt_min(per[0])}"
        if self.var_cpu.get() or not getattr(self, "gpu", True):
            txt += "（用 CPU 會慢很多，可能數倍以上）"
        self.lbl_est.config(text=txt)

    def stop(self):
        self.stopped = True
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            self.log("已要求停止…")

    def on_close(self):
        # 啟動時的環境檢查之類的短工作直接關; 轉換 / 安裝到一半才確認
        msg = {"convert": "轉換還在進行中，確定要關閉嗎？\n（目前這張圖的轉換會中斷）",
               "install": "套件還在安裝中，確定要關閉嗎？\n（下次開啟可以按「安裝 / 修復套件」接著裝）"}.get(self.job)
        if msg and not messagebox.askyesno(APP, msg):
            return
        self.stop()
        self.save()
        self.destroy()


if __name__ == "__main__":
    App().mainloop()
