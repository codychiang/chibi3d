"""3MF 混色調色盤：上傳到 claude.ai 的桌面 app（只用 Python 標準函式庫）。

- 列出跟上次上傳比起來改了哪些檔案；內容都一樣就不上傳。
- 按「上傳」確認一次，就在背景用已登入的 Claude Code 發佈，進度與結果顯示在這裡。
- 開啟公開網頁、複製連結、本機預覽。
"""
import os
import subprocess
import sys
import threading
import time
import tkinter as tk
import tkinter.font as tkfont
import webbrowser
from tkinter import messagebox, ttk

import servers
import upload_claude_ai as up

# 不宣告 DPI 感知：由 Windows 依「顯示器縮放」整個放大這個視窗（200% 螢幕上程式看到的是 100% 的座標）。
# 注意不要加 SetProcessDpiAwareness：建好視窗後才宣告的話，Windows 不幫忙放大、Tk 也沒放大，整個只剩一半大。
try:
    import ctypes
    # 給這個程式自己的「應用程式身分」，Windows 工作列才會顯示我們的圖示，而不是 Python 的
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("3mf-color-mixer.uploader")
except (ImportError, AttributeError, OSError):
    ctypes = None

APP = "上傳 3MF 混色調色盤"
TAG = {"new": "新增", "modified": "已修改", "removed": "刪除", "same": "沒變"}
UI_FONT = "Microsoft JhengHei UI"


def work_area():
    """主螢幕工作區 (不含工作列) 的 (left, top, width, height)，Windows 放大前的座標"""
    if ctypes:
        try:
            from ctypes import wintypes
            r = wintypes.RECT()
            if ctypes.windll.user32.SystemParametersInfoW(0x0030, 0, ctypes.byref(r), 0):
                return r.left, r.top, r.right - r.left, r.bottom - r.top
        except Exception:
            pass
    return None


class Uploader(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(APP)
        try:  # 視窗和工作列的圖示 (跟網頁同一個，web/icon-192.png)
            self._icon = tk.PhotoImage(file=str(up.WEB / "icon-192.png"))
            self.iconphoto(True, self._icon)
        except (tk.TclError, OSError):
            pass
        self.sf = sf = max(1.0, self.winfo_fpixels("1i") / 96)  # 由 Windows 放大時這裡是 1
        # 字型以「點」為單位
        for name, size in (("TkDefaultFont", 10), ("TkTextFont", 10), ("TkMenuFont", 10), ("TkHeadingFont", 10)):
            try:
                tkfont.nametofont(name).configure(family=UI_FONT, size=size)
            except tk.TclError:
                pass
        line = tkfont.nametofont("TkDefaultFont").metrics("linespace")
        style = ttk.Style(self)
        style.configure("Treeview", rowheight=int(line * 1.45))  # 列高跟著字型, 不然字會擠在一起
        style.configure("Treeview.Heading", font=(UI_FONT, 10, "bold"))
        style.configure("TButton", padding=(int(10 * sf), int(4 * sf)))
        style.configure("Accent.TButton", font=(UI_FONT, 10, "bold"))
        # 視窗大小：螢幕工作區的約 55% 寬、75% 高 (至少能放下所有內容)，置中
        wa = work_area()
        if wa:
            x0, y0, aw, ah = wa
        else:
            x0, y0, aw, ah = 0, 0, self.winfo_screenwidth(), self.winfo_screenheight() - int(60 * sf)
        w = int(min(aw * 0.9, max(aw * 0.55, 760 * sf)))
        h = int(min(ah * 0.9, max(ah * 0.75, 620 * sf)))
        self.geometry(f"{w}x{h}+{x0 + (aw - w) // 2}+{y0 + (ah - h) // 2}")
        self.minsize(int(560 * sf), int(460 * sf))
        self.busy = False
        self.force = False
        self.ch = None
        self._build()
        self.refresh()

    # ---------- 畫面
    def _build(self):
        s = self.sf
        P = lambda v: int(v * s)  # 間距跟著螢幕縮放
        pad = {"padx": P(14), "pady": P(6)}
        top = ttk.Frame(self)
        top.pack(fill="x", **pad)
        ttk.Label(top, text="公開網頁（3MF 混色調色盤）", font=(UI_FONT, 13, "bold")).pack(anchor="w")
        link = ttk.Label(top, text=up.ARTIFACT_URL, foreground="#2563eb", cursor="hand2")
        link.pack(anchor="w")
        link.bind("<Button-1>", lambda e: webbrowser.open(up.ARTIFACT_URL))
        row = ttk.Frame(top)
        row.pack(fill="x", pady=(P(8), 0))
        ttk.Button(row, text="開啟公開網頁", command=lambda: webbrowser.open(up.ARTIFACT_URL)).pack(side="left")
        ttk.Button(row, text="複製連結", command=self.copy_link).pack(side="left", padx=P(6))
        ttk.Button(row, text="本機預覽", command=self.preview).pack(side="left")
        ttk.Button(row, text="關閉所有本機伺服器", command=self.stop_servers).pack(side="left", padx=P(6))
        self.lbl_last = ttk.Label(top, text="", foreground="#555")
        self.lbl_last.pack(anchor="w", pady=(P(8), 0))

        mid = ttk.LabelFrame(self, text="跟上次上傳比較")
        mid.pack(fill="both", expand=True, **pad)
        self.tree = ttk.Treeview(mid, columns=("state", "size"), show="tree headings", height=10)
        self.tree.heading("#0", text="檔案")
        self.tree.heading("state", text="狀態")
        self.tree.heading("size", text="大小")
        self.tree.column("#0", width=P(360))
        self.tree.column("state", width=P(90), anchor="center", stretch=False)
        self.tree.column("size", width=P(100), anchor="e", stretch=False)
        self.tree.tag_configure("new", foreground="#15803d")
        self.tree.tag_configure("modified", foreground="#b45309")
        self.tree.tag_configure("removed", foreground="#b91c1c")
        self.tree.tag_configure("same", foreground="#888")
        sb = ttk.Scrollbar(mid, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y", pady=P(8), padx=(0, P(8)))
        self.tree.pack(fill="both", expand=True, padx=(P(8), 0), pady=P(8))

        act = ttk.Frame(self)
        act.pack(fill="x", **pad)
        ttk.Button(act, text="重新檢查", command=self.refresh).pack(side="left")
        self.btn_check = ttk.Button(act, text="檢查線上版本", command=self.verify)
        self.btn_check.pack(side="left", padx=(P(6), 0))
        self.var_force = tk.BooleanVar(value=False)
        ttk.Checkbutton(act, text="全部重新上傳（網頁和本機紀錄對不上時用）", variable=self.var_force,
                        command=self.refresh).pack(side="left", padx=P(12))
        self.btn_up = ttk.Button(act, text="上傳", command=self.upload, style="Accent.TButton")
        self.btn_up.pack(side="right")
        self.lbl_sum = ttk.Label(self, text="", font=(UI_FONT, 11, "bold"))
        self.lbl_sum.pack(anchor="w", padx=P(14), pady=(P(2), P(4)))

        lg = ttk.LabelFrame(self, text="記錄")
        lg.pack(fill="both", expand=False, **pad)
        self.log_box = tk.Text(lg, height=5, wrap="word", font=("Consolas", 10), bg="#1e1e1e", fg="#d4d4d4",
                               relief="flat", state="disabled")
        self.log_box.pack(fill="both", expand=True, padx=P(8), pady=P(8))

    def log(self, s):
        def put():
            self.log_box.configure(state="normal")
            self.log_box.insert("end", time.strftime("%H:%M:%S ") + s + "\n")
            self.log_box.see("end")
            self.log_box.configure(state="disabled")
        self.after(0, put)

    # ---------- 檢查變更
    def refresh(self):
        if self.busy:
            return
        self.ch = up.changes(force=self.var_force.get())
        st = self.ch["state"]
        if st.get("time"):
            when = time.strftime("%Y/%m/%d %H:%M", time.localtime(st["time"]))
            self.lbl_last.config(text=f"上次和線上同步：{when}" + (f"　版本 {st['version']}" if st.get("version") else ""))
        else:
            self.lbl_last.config(text="還沒有和線上同步過：第一次會上傳全部檔案")
        self.tree.delete(*self.tree.get_children())
        rows = [(rel, k, p) for rel, p, k in self.ch["changed"]] + [(rel, "removed", None) for rel in self.ch["removed"]]
        rows += [(rel, "same", up.WEB / rel) for rel in self.ch["same"]]
        for rel, k, p in rows:
            size = f"{p.stat().st_size / 1024:.1f} KB" if p is not None and p.exists() else ""
            self.tree.insert("", "end", text=rel, values=(TAG[k], size), tags=(k,))
        n = len(self.ch["changed"]) + len(self.ch["removed"])
        if not up.claude_available():
            self.lbl_sum.config(text="找不到 claude 指令：請先安裝並登入 Claude Code 才能上傳", foreground="#b91c1c")
            self.btn_up.config(state="disabled", text="上傳")
        elif n == 0:
            self.lbl_sum.config(text=f"✓ 內容跟上次上傳的一樣（{len(self.ch['same'])} 個檔案），不用上傳", foreground="#15803d")
            self.btn_up.config(state="disabled", text="不用上傳")
        else:
            parts = []
            for k in ("modified", "new"):
                c = sum(1 for *_, kk in self.ch["changed"] if kk == k)
                if c:
                    parts.append(f"{TAG[k]} {c} 個")
            if self.ch["removed"]:
                parts.append(f"刪除 {len(self.ch['removed'])} 個")
            self.lbl_sum.config(text="要更新：" + "、".join(parts) + "（沒變的檔案不會上傳）", foreground="#b45309")
            self.btn_up.config(state="normal", text=f"上傳 {n} 個變更")

    # ---------- 上傳：開 Claude Code 主控台視窗，發佈時在那裡按「允許」
    # (claude.ai 的發佈只能這樣：背景執行的 Claude Code 沒有人能按允許，試過不行)
    def upload(self):
        ch = up.changes(force=self.var_force.get())  # 按下去的當下再檢查一次
        files = [(rel, p) for rel, p, _ in ch["changed"]]
        if not files and not ch["removed"]:
            self.refresh()
            messagebox.showinfo(APP, "內容跟上次上傳的一樣，不用上傳。")
            return
        lines = "\n".join(up.describe(ch)[:15]) + ("\n  …" if len(up.describe(ch)) > 15 else "")
        if not messagebox.askokcancel(
                APP, f"要更新這個公開網頁嗎？\n{up.ARTIFACT_URL}\n\n所有拿到連結的人都會看到新版本。\n\n"
                     f"這次會更新：\n{lines}\n\n按「確定」會開一個 Claude Code 主控台視窗：查版本、讀檔會自動做，"
                     f"到「發佈」那一步會問你，在那個視窗按「允許」才會上傳。\n上傳結束後那個視窗會自動關閉，這裡會自動檢查線上版本。"):
            return
        proc = up.open_upload_console(files, ch["removed"])
        if not proc:
            messagebox.showerror(APP, "找不到 claude 指令，請先安裝並登入 Claude Code。")
            return
        self.set_busy("請到 Claude Code 視窗，發佈時按「允許」；結束後視窗會自動關閉")
        self.log(f"已開啟 Claude Code 上傳視窗（{len(files)} 個檔案" + (f"、刪除 {len(ch['removed'])} 個" if ch["removed"] else "") + "）")

        def work():
            up.auto_close_console(proc, on_event=self.log)  # Claude 做完就自動關掉視窗
            proc.wait()
            self.log("Claude Code 視窗已關閉，檢查線上版本…")
            self.verify_work(after_upload=True)

        threading.Thread(target=work, daemon=True).start()
    # ---------- 檢查線上版本 (只讀): 跟本機一樣就記成已同步
    def verify(self):
        if self.busy:
            return
        self.set_busy("檢查線上版本中（只讀）…")
        threading.Thread(target=self.verify_work, daemon=True).start()

    def verify_work(self, after_upload=False):
        try:
            res = up.verify_and_record(on_event=self.log)
        except Exception as e:
            res = {"ok": False, "same": False, "message": f"檢查失敗：{e}"}
        self.after(0, self.verified, res, after_upload)

    def set_busy(self, text):
        self.busy = True
        self.btn_up.config(state="disabled")
        self.btn_check.config(state="disabled")
        self.lbl_sum.config(text=text, foreground="#2563eb")

    def verified(self, res, after_upload):
        self.busy = False
        self.btn_check.config(state="normal")
        self.log(("✓ " if res.get("same") else "• ") + res["message"])
        for k, label in (("differ", "內容不同"), ("local_only", "只有本機有"), ("remote_only", "只有線上有")):
            for r in res.get(k) or []:
                self.log(f"    {label}  {r}")
        if res.get("same"):
            self.var_force.set(False)
        self.refresh()
        if not after_upload:
            return
        if res.get("same"):
            if messagebox.askyesno(APP, f"上傳完成：線上版本 {res.get('version')} 已經跟本機一模一樣。\n\n要開啟公開網頁看看嗎？"):
                webbrowser.open(up.ARTIFACT_URL)
        elif res.get("ok"):
            messagebox.showwarning(APP, f"線上版本跟本機還不一樣，可能沒有按「允許」或上傳失敗。\n\n{res['message']}\n\n"
                                        f"可以再按一次「上傳」。詳細看下方記錄。")
        else:
            messagebox.showwarning(APP, f"{res['message']}\n\n上傳可能已經完成，稍後按「檢查線上版本」確認。")
    # ---------- 其他
    def copy_link(self):
        self.clipboard_clear()
        self.clipboard_append(up.ARTIFACT_URL)
        self.log("已複製連結：" + up.ARTIFACT_URL)

    def preview(self):
        """用 main.py 開本機網頁 (另開一個主控台視窗跑伺服器)；已經有伺服器在跑就直接開它，不再多開一個"""
        try:
            run = servers.running()
        except Exception:
            run = []
        if run:
            run.sort(key=lambda s: s["port"] != 8000)  # 優先開 8000 (設定都存在那裡)
            webbrowser.open(run[0]["url"])
            self.log(f"本機預覽已經在跑，直接開啟 {run[0]['url']}" + (f"（共 {len(run)} 個在跑，可以按「關閉所有本機伺服器」）" if len(run) > 1 else ""))
            return
        py = sys.executable
        if py.lower().endswith("pythonw.exe"):
            py = py[:-5] + ".exe"  # pythonw -> python, 才看得到伺服器視窗、能按 Ctrl+C 關掉
        flags = getattr(subprocess, "CREATE_NEW_CONSOLE", 0)
        subprocess.Popen([py, str(up.APP / "main.py")], cwd=up.APP, creationflags=flags)
        self.log("已開啟本機預覽（關掉那個主控台視窗，或按「關閉所有本機伺服器」就會停止）")

    def stop_servers(self):
        """關閉所有本機網頁伺服器 (背景執行，查行程要一點時間)"""
        self.log("正在關閉本機網頁伺服器…")
        def work():
            try:
                msg = servers.shutdown_all()["message"]
            except Exception as e:
                msg = f"關閉時出錯：{e}"
            self.after(0, lambda: self.log(msg))
        threading.Thread(target=work, daemon=True).start()


if __name__ == "__main__":
    os.chdir(up.APP)
    Uploader().mainloop()
