"""
搬移 / 複製整個作品庫 (main.py 的「📁 儲存位置」用, 只用標準函式庫)。

只搬資料夾不夠, 作品會打不開:
  - 作品清單、*.imgTo3d.json、*_result.json、*_mesh.npz 的 meta 都存了完整路徑 -> Relinker 全部改成新的
  - img2print 的預覽檔名 = 圖片名_md5(圖片完整路徑小寫)[:8]_… -> 路徑變了代碼也要跟著換
順序: 檢查 -> 搬 / 複製 (失敗就還原, 什麼都沒變) -> 改路徑 -> 跨磁碟搬移最後才刪舊檔。
"""
import hashlib
import io
import json
import os
import re
import shutil
import struct
import zipfile

CHUNK = 8 << 20


class MoveError(Exception):
    """不能搬, 訊息直接給使用者看"""


def _same_or_inside(p, parent) -> bool:
    p, parent = os.path.normcase(os.path.abspath(p)), os.path.normcase(os.path.abspath(parent))
    return p == parent or p.startswith(parent.rstrip("\\") + "\\")


def _files(root):
    for a, _, fs in os.walk(root):
        for f in fs:
            yield os.path.join(a, f)


def _volume(p) -> str:
    return os.path.normcase(os.path.splitdrive(os.path.abspath(p))[0])


def summary(root, subs) -> dict:
    """子資料夾裡有幾個項目、多大 => {items, bytes}"""
    n = size = 0
    for s in subs:
        d = os.path.join(root, s)
        if os.path.isdir(d):
            n += len(os.listdir(d))
            for f in _files(d):
                try:
                    size += os.path.getsize(f)
                except OSError:
                    pass
    return {"items": n, "bytes": size}


def plan(old, new, subs, mode) -> list:
    """檢查能不能搬 => [(來源, 目的)]"""
    if _same_or_inside(new, old) and _same_or_inside(old, new):
        raise MoveError("新的位置和現在的一樣")
    for s in subs:
        if _same_or_inside(new, os.path.join(old, s)) or _same_or_inside(old, os.path.join(new, s)):
            raise MoveError("新的位置不能放在作品的子資料夾裡面（或反過來），請換一個資料夾")
    items = [(os.path.join(old, s, n), os.path.join(new, s, n)) for s in subs if os.path.isdir(os.path.join(old, s))
             for n in sorted(os.listdir(os.path.join(old, s)))]
    clash = [os.path.basename(d) for _, d in items if os.path.lexists(d)]
    if clash:
        raise MoveError(f"新的位置已經有 {len(clash)} 個同名的項目（例如 {clash[0]}），為了不蓋掉檔案沒有搬動。\n"
                        "請換一個資料夾，或選「只切換」。")
    if mode == "copy" or _volume(old) != _volume(new):
        need = summary(old, subs)["bytes"]
        free = shutil.disk_usage(new).free
        if free < need * 1.02 + (200 << 20):
            raise MoveError(f"空間不夠：需要 {need / 1e9:.1f} GB，{_volume(new).upper()} 只剩 {free / 1e9:.1f} GB")
    return items


def _copy_file(src, dst, tick):
    with open(src, "rb") as a, open(dst, "wb") as b:
        while buf := a.read(CHUNK):
            b.write(buf)
            tick(len(buf))
    shutil.copystat(src, dst)  # 修改時間要一樣: 續跑紀錄用它認圖片
    if os.path.getsize(src) != os.path.getsize(dst):
        raise OSError(f"複製後大小不一樣：{src}")


def transfer(items, mode, tick=lambda n: None) -> bool:
    """搬或複製。失敗會還原再丟出例外。回傳 True = 來源還在 (複製, 或跨磁碟搬移: 等路徑改好再刪)"""
    rename = mode == "move" and all(_volume(s) == _volume(d) for s, d in items)
    done = []
    try:
        for s, d in items:
            os.makedirs(os.path.dirname(d), exist_ok=True)
            if rename:
                os.rename(s, d)
                done.append((s, d))
                continue
            done.append((s, d))
            if os.path.isdir(s):
                for a, _, fs in os.walk(s):
                    t = d + a[len(s):]
                    os.makedirs(t, exist_ok=True)
                    for f in fs:
                        _copy_file(os.path.join(a, f), os.path.join(t, f), tick)
            else:
                _copy_file(s, d, tick)
    except OSError as e:
        for s, d in reversed(done):
            if rename:
                os.rename(d, s)
            elif os.path.isdir(d):
                shutil.rmtree(d, ignore_errors=True)
            elif os.path.exists(d):
                os.remove(d)
        raise MoveError(f"檔案可能正在使用中（關掉切片軟體、檔案總管再試）。已經還原，什麼都沒變。\n{e}") from None
    return not rename


def remove_sources(items) -> list:
    """跨磁碟搬移的最後一步: 刪掉舊檔 => 刪不掉的"""
    left = []
    for s, _ in items:
        try:
            shutil.rmtree(s) if os.path.isdir(s) else os.remove(s)
        except OSError:
            left.append(s)
    return left


def remove_empty(root, subs) -> None:
    for d in [os.path.join(root, s) for s in subs] + [root]:
        try:
            os.rmdir(d)  # 不是空的就會失敗, 剛好
        except OSError:
            pass


# ---------------------------------------------------------------- 改路徑
def _key(path) -> str:
    """同 img2print: 預覽檔名裡的代碼"""
    return hashlib.md5(os.path.abspath(path).lower().encode()).hexdigest()[:8]


class Relinker:
    """把字串裡的舊路徑、舊預覽代碼換成新的 (檔案已經在新位置)"""

    def __init__(self, old, new, subs, items, preview_dir):
        self.preview_dir = preview_dir
        sep = r"[\\/]+"
        pat = sep.join(re.escape(x) for x in re.split(r"[\\/]+", old.rstrip("\\/")))
        names = "|".join(re.escape(s) for s in subs)
        self.path_re = re.compile(rf"(?<![^\s\"'=(,;]){pat}(?={sep}(?:{names})(?:[\\/]|$))", re.I)
        self.new = new.rstrip("\\/")
        keys = {}
        for s, d in items:
            for f in (_files(d) if os.path.isdir(d) else [d]):
                keys[_key(s + f[len(d):])] = _key(f)
        try:
            names = os.listdir(preview_dir)
        except OSError:
            names = []
        used = {k for n in names for k in re.findall(r"(?<=_)[0-9a-f]{8}(?=_)", n) if k in keys}
        self.keys = {k: keys[k] for k in used}
        self.key_re = re.compile(r"(?<=_)(" + "|".join(sorted(used)) + r")(?=_)") if used else None
        self.previews = [(n, self._keys(n)) for n in names if self._keys(n) != n]

    def _keys(self, s):
        return self.key_re.sub(lambda m: self.keys[m[1]], s) if self.key_re else s

    def text(self, s):
        return self._keys(self.path_re.sub(lambda m: self.new, s))

    def obj(self, o):
        if isinstance(o, dict):
            return {self.text(k) if isinstance(k, str) else k: self.obj(v) for k, v in o.items()}
        if isinstance(o, list):
            return [self.obj(x) for x in o]
        return self.text(o) if isinstance(o, str) else o

    def file(self, p) -> None:
        """改一個 .json / .npz (沒有舊路徑就不動); 保留修改時間"""
        st = os.stat(p)
        if p.endswith(".json"):
            with open(p, encoding="utf-8-sig") as f:
                old = json.load(f)
            new = self.obj(old)
            if new == old:
                return
            with open(p + ".tmp", "w", encoding="utf-8") as f:
                json.dump(new, f, ensure_ascii=False, indent=1)
        elif not self._npz(p):
            return
        os.replace(p + ".tmp", p)
        os.utime(p, ns=(st.st_atime_ns, st.st_mtime_ns))

    def _npz(self, p) -> bool:
        """npz = zip 裡放 .npy; 只換掉 meta.npy (一個字串), 其他陣列照抄"""
        with zipfile.ZipFile(p) as z:
            if "meta.npy" not in z.namelist():
                return False
            old = json.loads(read_npy_str(z.read("meta.npy")))
            new = self.obj(old)
            if new == old:
                return False
            with zipfile.ZipFile(p + ".tmp", "w", zipfile.ZIP_DEFLATED) as out:
                for n in z.namelist():
                    if n == "meta.npy":
                        out.writestr(n, write_npy_str(json.dumps(new, ensure_ascii=False)))
                    else:
                        with z.open(n) as a, out.open(n, "w", force_zip64=True) as b:
                            shutil.copyfileobj(a, b, CHUNK)
        return True

    def run(self, items, extra=()) -> list:
        """改新位置裡的檔案、預覽檔名、extra (作品庫外的設定檔) => 改不了的 [(檔案, 原因)]"""
        bad = []
        for a, b in self.previews:
            try:
                os.replace(os.path.join(self.preview_dir, a), os.path.join(self.preview_dir, b))
            except OSError as e:
                bad.append((a, str(e)))
        for p in [f for _, d in items for f in (_files(d) if os.path.isdir(d) else [d])] + [x for x in extra if os.path.isfile(x)]:
            if p.endswith((".json", ".npz")):
                try:
                    self.file(p)
                except (OSError, ValueError, KeyError, zipfile.BadZipFile) as e:
                    bad.append((p, str(e)))
        return bad


class Relocate(Relinker):
    """只換幾個資料夾前綴 (AppData 的預覽、拖放圖收進作品庫時用); 裡面的圖片換了路徑, 預覽代碼也跟著換"""

    def __init__(self, pairs, preview_dir):
        self.pairs = [(re.compile(r"[\\/]+".join(re.escape(x) for x in re.split(r"[\\/]+", a)) + r"(?=[\\/]|$)", re.I), b)
                      for a, b in pairs]
        self.preview_dir = preview_dir
        self.keys = {_key(a + f[len(b):]): _key(f) for a, b in pairs for f in _files(b)}
        names = os.listdir(preview_dir) if os.path.isdir(preview_dir) else []
        used = {k for n in names for k in re.findall(r"(?<=_)[0-9a-f]{8}(?=_)", n) if k in self.keys}
        self.key_re = re.compile(r"(?<=_)(" + "|".join(sorted(used)) + r")(?=_)") if used else None
        self.previews = [(n, self._keys(n)) for n in names if self._keys(n) != n]

    def text(self, s):
        for r, b in self.pairs:
            s = r.sub(lambda m, b=b: b, s)
        return self._keys(s)


def adopt_legacy(root, subs, data_dir, moves, extra=()) -> list:
    """把以前放在 AppData 的清單、預覽圖、拖放圖收進作品庫 (作品庫已經有那個檔案就不動, 所以只會做一次)。
    moves = [(舊位置, data_dir 裡的名字)] => 改不了的 [(檔案, 原因)]"""
    os.makedirs(data_dir, exist_ok=True)
    pairs, files = [], []
    for old, name in moves:
        new = os.path.join(data_dir, name)
        if not os.path.exists(old) or os.path.exists(new):
            continue
        tmp = new + ".adopting"  # 複製完整了才改成正式名字, 中途斷電下次會重來
        if os.path.isdir(old):
            shutil.rmtree(tmp, ignore_errors=True)
            shutil.copytree(old, tmp)
            pairs.append((old, new))
        else:
            shutil.copy2(old, tmp)
        os.rename(tmp, new)
        files.append((old, new))
    if not files:
        return []
    link = Relocate(pairs, os.path.join(data_dir, "previews"))
    bad = link.run([(None, os.path.join(root, s)) for s in subs if os.path.isdir(os.path.join(root, s))], extra)
    if not bad:  # 全部改好才刪舊的
        remove_sources(files)
    return bad


def read_npy_str(b) -> str:
    """讀 0 維字串的 .npy"""
    if b[:6] != b"\x93NUMPY":
        raise ValueError("不是 npy")
    n, off = (struct.unpack("<H", b[8:10])[0], 10) if b[6] == 1 else (struct.unpack("<I", b[8:12])[0], 12)
    head = b[off:off + n].decode("latin1")
    if not re.search(r"'descr': '<U\d+'", head) or "'shape': ()" not in head:
        raise ValueError("meta 不是單一字串")
    return b[off + n:].decode("utf-32-le").rstrip("\0")


def write_npy_str(s) -> bytes:
    head = f"{{'descr': '<U{len(s)}', 'fortran_order': False, 'shape': (), }}"
    head += " " * (-(len(head) + 11) % 64) + "\n"
    out = io.BytesIO()
    out.write(b"\x93NUMPY\x01\x00" + struct.pack("<H", len(head)) + head.encode("latin1") + s.encode("utf-32-le"))
    return out.getvalue()
