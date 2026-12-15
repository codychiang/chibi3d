"""
轉換進度狀態檔: 放在圖片旁邊 (<圖片檔名>.imgTo3d.json), 記錄轉換做到哪裡,
下次可以從中斷處繼續 (重用已完成的去背 / 形狀 / AI 貼圖), 或重新開始。

只用標準函式庫: 轉換程式 (venv) 寫入, 兩個介面 (系統 Python) 讀取顯示。
圖片資料夾不能寫入時, 改存在預覽資料夾 (<name_key>_state.json)。
大的中間檔 (去背圖、形狀網格、貼圖模型) 一律放在預覽資料夾, 狀態檔只記路徑。

狀態檔內容:
  image / image_sig: 圖片路徑與大小、修改時間 (圖片換了就作廢)
  status: running / done / failed   (介面看到 running 但沒在跑 = 上次被中斷)
  step, step_msg: 最後做到第幾步 (共 6 步)
  stages: {名稱: {"file": 中間檔, "key": 產生它的參數, "time": 完成時間}}
"""
import hashlib
import json
import os
import time

import datadir

SUFFIX = ".imgTo3d.json"
STAGE_NAMES = {"nobg": "去背", "shape": "形狀", "paint": "AI 貼圖", "trellis": "TRELLIS 雲端模型"}
STAGE_ORDER = ["nobg", "shape", "paint", "trellis"]


def preview_dir():
    import tempfile
    return datadir.path("previews", os.path.join(os.environ.get("LOCALAPPDATA", tempfile.gettempdir()), "img2print", "previews"))


def name_key(image):
    """預覽資料夾裡這張圖的檔名前綴 (規則與 img2print.py 相同)"""
    name = os.path.splitext(os.path.basename(image))[0]
    return f"{name}_{hashlib.md5(os.path.abspath(image).lower().encode()).hexdigest()[:8]}"


def state_paths(image):
    """(圖片旁邊, 預覽資料夾的備用位置)"""
    return (os.path.abspath(image) + SUFFIX,
            os.path.join(preview_dir(), name_key(image) + "_state.json"))


def image_sig(image):
    try:
        st = os.stat(image)
        return {"size": st.st_size, "mtime": int(st.st_mtime)}
    except OSError:
        return None


def load(image):
    """讀狀態檔; 沒有、壞掉或圖片已經換過就回傳 None"""
    for p in state_paths(image):
        try:
            with open(p, encoding="utf-8-sig") as f:
                st = json.load(f)
        except Exception:
            continue
        if isinstance(st, dict) and st.get("image_sig") == image_sig(image):
            st["_path"] = p
            return st
    return None


def usable_stages(st):
    """中間檔還在的已完成階段 (依流程順序)"""
    stages = (st or {}).get("stages") or {}
    return [s for s in STAGE_ORDER if s in stages and os.path.isfile(stages[s].get("file") or "")]


def summary(image, running=False):
    """給介面顯示: None = 沒有紀錄; 否則 {"state": done/interrupted/failed, "label", "resumable", ...}"""
    st = load(image)
    if not st:
        return None
    done = usable_stages(st)
    status = st.get("status")
    if status == "done":
        state = "done"
    elif status == "failed":
        state = "failed"
    else:
        state = "running" if running else "interrupted"
    names = "、".join(STAGE_NAMES[s] for s in done)
    when = time.strftime("%m/%d %H:%M", time.localtime(st.get("updated", 0)))
    if state == "done":
        label = f"{when} 轉換完成" + (f"（已存：{names}，換顏色數、高度可直接重用）" if done else "")
    else:
        what = "上次失敗" if state == "failed" else "上次中斷"
        label = f"{what}（{when}，停在第 {st.get('step', 0)}/6 步：{st.get('step_msg', '')}）"
        label += f"，已完成：{names}" if done else "，還沒有可重用的結果"
    return {"state": state, "label": label, "done_stages": done, "resumable": bool(done) and state != "done",
            "step": st.get("step", 0), "step_msg": st.get("step_msg", ""), "updated": st.get("updated", 0)}


def clear(image):
    """刪掉狀態檔與中間檔 (重新開始)"""
    st = load(image)
    for s in usable_stages(st):
        try:
            os.remove(st["stages"][s]["file"])
        except OSError:
            pass
    for p in state_paths(image):
        try:
            os.remove(p)
        except OSError:
            pass


class Progress:
    """轉換程式用: 記錄進度、存取可重用的中間檔"""

    def __init__(self, image, restart=False):
        self.image = os.path.abspath(image)
        if restart:
            clear(self.image)
            self.st = None
        else:
            self.st = load(self.image)
        if not self.st:
            self.st = {"version": 1, "image": self.image, "image_sig": image_sig(self.image), "stages": {}}
        self.st.pop("_path", None)
        self.st.update(status="running", started=time.time())
        self.ckpt_prefix = os.path.join(preview_dir(), name_key(self.image) + "_ckpt_")
        self.save()

    def file(self, stage, ext):
        return f"{self.ckpt_prefix}{stage}{ext}"

    def get(self, stage, key):
        """這個階段已完成、參數相同、中間檔還在 -> 回傳中間檔路徑, 否則 None"""
        s = self.st["stages"].get(stage)
        if s and s.get("key") == key and os.path.isfile(s.get("file") or ""):
            return s["file"]
        return None

    def put(self, stage, key, path):
        self.st["stages"][stage] = {"file": path, "key": key, "time": time.time()}
        # 前面的階段重做了, 後面依賴它的階段就作廢
        for later in STAGE_ORDER[STAGE_ORDER.index(stage) + 1:]:
            self.st["stages"].pop(later, None)
        self.save()

    def step(self, i, msg):
        self.st.update(step=i, step_msg=msg)
        self.save()

    def finish(self, status, **extra):
        self.st.update(status=status, **extra)
        self.save()

    def save(self):
        self.st["updated"] = time.time()
        data = json.dumps(self.st, ensure_ascii=False, indent=1)
        main, alt = state_paths(self.image)
        for p in (main, alt):
            try:
                os.makedirs(os.path.dirname(p), exist_ok=True)
                tmp = p + ".tmp"
                with open(tmp, "w", encoding="utf-8") as f:
                    f.write(data)
                os.replace(tmp, p)
                if p == main:  # 圖片旁邊寫成功, 清掉舊的備用檔
                    try:
                        os.remove(alt)
                    except OSError:
                        pass
                return
            except OSError:
                continue
