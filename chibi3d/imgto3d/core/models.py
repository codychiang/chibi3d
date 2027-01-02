"""
AI 模型清單、快取檢查與預先下載 (在 venv 裡執行, 環境變數由 app_common.worker_env 設定)。

  <venv>\\Scripts\\python.exe models.py            下載預設參數組用到的模型 (混元形狀 + 貼圖 + 去背)
  <venv>\\Scripts\\python.exe models.py --all      連 TripoSR、浮雕深度模型也一起下載

只用標準函式庫就能檢查快取 (hf_cached), img2print.py 用它決定要不要顯示「第一次會下載」。
"""
import os
import sys

# (repo, 子資料夾或 None = 整個 repo): 和 img2print.py / hy3dgen 實際載入的一致
HY_SHAPE = {
    "fast": [("tencent/Hunyuan3D-2mini", "hunyuan3d-dit-v2-mini-turbo")],
    "fine": [("tencent/Hunyuan3D-2mini", "hunyuan3d-dit-v2-mini")],
}
HY_FLASHVDM = [("tencent/Hunyuan3D-2mini", "hunyuan3d-vae-v2-mini-turbo")]
# 超精細: 完整版 Hunyuan3D-2 (1.1B)。這兩個子資料夾放了好幾份同樣的權重 (ckpt / safetensors / fp32 / fp16),
# 只抓實際載入的那一份 (第三個元素 = 只下載這些檔案), 不然會多下載 20 GB
_HY2_FILES = ["config.yaml", "model.fp16.safetensors"]
HY_SHAPE["ultra"] = [("tencent/Hunyuan3D-2", "hunyuan3d-dit-v2-0", _HY2_FILES)]
HY_FLASHVDM_ULTRA = [("tencent/Hunyuan3D-2", "hunyuan3d-vae-v2-0-turbo", _HY2_FILES)]
# 旗艦超精細 v2.1: 最新一代 Hunyuan3D-2.1 MoE 架構 (3.3B 總參數, ckpt 已內建 VAE, 僅約 7.4 GB fp16)
_HY21_FILES = ["config.yaml", "model.fp16.ckpt"]
HY_SHAPE["v21"] = [("tencent/Hunyuan3D-2.1", "hunyuan3d-dit-v2-1", _HY21_FILES)]
HY_SHAPE["d3d"] = []  # Direct3D-V3: 形狀在雲端做, 本機不用下載形狀模型
HY_PAINT = [("tencent/Hunyuan3D-2", "hunyuan3d-delight-v2-0"),
            ("tencent/Hunyuan3D-2", "hunyuan3d-paint-v2-0-turbo")]
TRIPOSR = [("stabilityai/TripoSR", None)]  # 另外會抓 facebook/dino-vitb16 的設定檔 (很小, 轉換時抓就好)
DEPTH = [("depth-anything/Depth-Anything-V2-Small-hf", None)]


def hy_flashvdm(quality="fast"):
    if quality in ("v21", "d3d"):
        return []  # Hunyuan3D-2.1 的 dit ckpt 已內建專用 ShapeVAE 權重, 不用另外下載 turbo VAE
    return HY_FLASHVDM_ULTRA if quality == "ultra" else HY_FLASHVDM


def hy_models(quality="fast", paint=True):
    return HY_SHAPE.get(quality, HY_SHAPE["fast"]) + hy_flashvdm(quality) + (HY_PAINT if paint else [])


def _entry(m):
    """模型清單項目: (repo, 子資料夾) 或 (repo, 子資料夾, [只要這些檔案])"""
    return (m[0], m[1], m[2] if len(m) > 2 else None)


def _hub_dir():
    if os.environ.get("HF_HUB_CACHE"):
        return os.environ["HF_HUB_CACHE"]
    home = os.environ.get("HF_HOME") or os.path.join(os.path.expanduser("~"), ".cache", "huggingface")
    return os.path.join(home, "hub")


def hf_cached(repo, sub=None, files=None):
    """模型 (或 repo 裡的子資料夾 / 指定檔案) 已經在 HuggingFace 快取裡 (只看本機, 不連網)"""
    snaps = os.path.join(_hub_dir(), "models--" + repo.replace("/", "--"), "snapshots")
    try:
        revs = os.listdir(snaps)
    except OSError:
        return False
    for rev in revs:
        d = os.path.join(snaps, rev, sub) if sub else os.path.join(snaps, rev)
        if files:
            if all(os.path.isfile(os.path.join(d, f)) for f in files):
                return True
        elif os.path.isdir(d) and os.listdir(d):
            return True
    return False


def all_cached(models):
    return all(hf_cached(*_entry(m)) for m in models)


def _say(msg):
    print(msg, flush=True)


def _gb(n):
    return f"{n / 1e9:.1f} GB" if n >= 1e8 else f"{n / 1e6:.0f} MB"


def _dir_bytes(path):
    total = 0
    for root, _, files in os.walk(path):
        for f in files:
            try:
                total += os.path.getsize(os.path.join(root, f))
            except OSError:
                pass
    return total


class DownloadWatch:
    """下載期間每 2 秒回報「下載中 x / y GB、速度、剩多久」。
    已下載量: 攔截 tqdm 進度條的 update (HuggingFace / xet / rembg 下載都會更新以位元組為單位的進度條,
    只是印在它自己的終端進度條上, 介面拿不到); 量不到時才退回量資料夾長大多少。"""

    def __init__(self, label, dirs, total=None, report=_say, quiet=False):
        import threading
        self.label, self.dirs, self.total, self.report = label, dirs, total, report
        self.quiet = quiet  # True: 還沒收到資料前不出聲 (可能根本不用下載, 只是在載入)
        self.base = [_dir_bytes(d) for d in dirs]
        self.got = 0
        self.bar_bytes = 0
        self._stop = threading.Event()
        self._t = threading.Thread(target=self._run, daemon=True)
        self._orig_update = None

    def __enter__(self):
        import time
        self.t0 = time.time()
        try:
            from tqdm import std
            orig = std.tqdm.update
            watch = self

            def update(bar, n=1):
                if getattr(bar, "unit", "") == "B" and n:
                    watch.bar_bytes += n
                return orig(bar, n)

            std.tqdm.update = update
            self._orig_update = (std, orig)
        except Exception:
            pass
        # 新版 huggingface_hub 的 xet 下載: 進度由 xet 回呼 XetDownloadProgressReporter.update_progress 回報
        self.xet = {}
        self._orig_xet = None
        try:
            from huggingface_hub.utils import _xet_progress_reporting as xp
            orig_xet = xp.XetDownloadProgressReporter.update_progress
            watch = self

            def update_progress(rep, group_report, *a, **kw):
                try:
                    done = max(getattr(group_report, "total_bytes_completed", 0) or 0,
                               getattr(group_report, "total_transfer_bytes_completed", 0) or 0)
                    watch.xet[id(rep)] = max(watch.xet.get(id(rep), 0), done)
                except Exception:
                    pass
                return orig_xet(rep, group_report, *a, **kw)

            xp.XetDownloadProgressReporter.update_progress = update_progress
            self._orig_xet = (xp, orig_xet)
        except Exception:
            pass
        self._t.start()
        return self

    def __exit__(self, *exc):
        self._stop.set()
        self._t.join(timeout=3)
        if self._orig_update:
            std, orig = self._orig_update
            std.tqdm.update = orig
        if self._orig_xet:
            xp, orig = self._orig_xet
            xp.XetDownloadProgressReporter.update_progress = orig

    def _run(self):
        import time
        while not self._stop.wait(2):
            got = max(self.bar_bytes, sum(self.xet.values()))
            if got <= 0:  # 沒有進度條資訊: 量資料夾 (取長得多的那個, 不重複計算)
                got = max(max(0, _dir_bytes(d) - b) for d, b in zip(self.dirs, self.base))
            self.got = got
            sec = time.time() - self.t0
            if got <= 0:
                if self.quiet:
                    continue
                self.report(f"【下載】{self.label}：連線中、等待資料（已等 {sec:.0f} 秒）")
                continue
            speed = got / max(sec, 1e-6)
            msg = f"【下載】{self.label}：已下載 {_gb(got)}"
            if self.total:
                pct = min(99, int(got * 100 / self.total))
                msg += f" / {_gb(self.total)}（{pct}%）"
                if got > 5e6 and self.total > got:
                    left = (self.total - got) / speed
                    msg += f"，約剩 {left / 60:.0f} 分鐘" if left >= 90 else f"，約剩 {left:.0f} 秒"
            msg += f"，{speed / 1e6:.1f} MB/s"
            self.report(msg)


_INFO = {}


def _wanted(rfilename, sub, files):
    if sub and not rfilename.startswith(sub + "/"):
        return False
    return not files or rfilename.split("/")[-1] in files


def _patterns(sub, files):
    if files:
        return [f"{sub}/{f}" if sub else f for f in files]
    return [f"{sub}/*"] if sub else None


def missing_bytes(repo, sub=None, files=None):
    """連網比對: 這個模型 (子資料夾 / 指定檔案) 還缺多少位元組沒下載。連不上網回傳 None (不知道)"""
    try:
        if repo not in _INFO:
            from huggingface_hub import HfApi
            _INFO[repo] = HfApi().model_info(repo, files_metadata=True)
        info = _INFO[repo]
    except Exception:
        return None
    snap = os.path.join(_hub_dir(), "models--" + repo.replace("/", "--"), "snapshots", info.sha or "")
    need = 0
    for s in info.siblings or []:
        if not _wanted(s.rfilename, sub, files):
            continue
        p = os.path.join(snap, *s.rfilename.split("/"))
        if not (os.path.isfile(p) and (s.size is None or os.path.getsize(p) == s.size)):
            need += s.size or 0
    return need


def ensure(models, what="模型", report=_say):
    """確認模型檔都在本機 (缺的先下載, 下載時回報進度), 之後載入模型就不會再「偷偷」下載。
    回傳 True = 這次有下載。連不上網時不擋, 交給後面載入時處理 (已下載過就照常可用)。"""
    downloaded = False
    for m in models:
        repo, sub, files = _entry(m)
        label = f"{what}（{sub or repo.split('/')[-1]}）"
        need = missing_bytes(repo, sub, files)
        if need == 0 or (need is not None and need < 1e6 and hf_cached(repo, sub, files)):
            continue  # 都在了 (只差說明檔、圖片之類的小檔案也不用下載)
        if need is None and hf_cached(repo, sub, files):
            continue  # 離線但本機已有: 直接用
        report(f"【下載】{label}：準備下載" + (f"，共 {_gb(need)}" if need else "") + "（只有第一次需要）")
        from huggingface_hub import snapshot_download
        repo_dir = os.path.join(_hub_dir(), "models--" + repo.replace("/", "--"))
        xet_dir = os.path.join(os.path.dirname(_hub_dir()), "xet")
        try:
            with DownloadWatch(label, [repo_dir, xet_dir], total=need, report=report):
                snapshot_download(repo_id=repo, allow_patterns=_patterns(sub, files))
            downloaded = True
            report(f"【下載】{label}：下載完成")
        except Exception as e:
            report(f"【下載】{label}：下載失敗（{e}），等一下載入時會再試一次")
    return downloaded


def download_rembg(report=_say):
    """去背模型 (rembg 自己下載, 沒有總大小資訊; 量資料夾大小回報已下載多少)"""
    home = os.environ.get("U2NET_HOME") or os.path.join(os.path.expanduser("~"), ".u2net")
    os.makedirs(home, exist_ok=True)
    try:
        from rembg import new_session
        with DownloadWatch("去背模型", [home], report=report, quiet=True) as w:
            session = new_session()  # 預設模型, 和 img2print.remove_bg 用的一樣; 已下載過就直接載入
        if w.got > 0:
            report("【下載】去背模型：下載完成")
        return session
    except Exception as e:
        report(f"去背模型準備失敗: {e}")
        return None


def main():
    full = "--all" in sys.argv
    print("預先下載 AI 模型 (已下載的會跳過; 混元形狀 + 貼圖第一次約 32 GB)…", flush=True)
    models = HY_SHAPE["fast"] + HY_SHAPE["fine"] + HY_FLASHVDM + HY_PAINT
    if full:
        models += TRIPOSR + DEPTH
    ok = download_rembg() is not None
    ensure(models)
    missing = [f"{m[0]}/{m[1] or ''}" for m in models if missing_bytes(*_entry(m))]
    ok = ok and not missing
    print("模型準備完成" if ok else "部分模型下載失敗 (" + ", ".join(missing) + "), 轉換時會再自動補下載", flush=True)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
