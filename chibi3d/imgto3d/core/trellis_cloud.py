"""
TRELLIS 雲端 (Hugging Face Space: trellis-community/TRELLIS) -> GLB。

TRELLIS 本機要 16 GB 顯存 + Linux, 一般筆電跑不動, 所以呼叫 HF 上的 Space (ZeroGPU):
  /start_session -> /preprocess_image (去背) -> /generate_and_extract_glb -> 下載 GLB
需要網路; 圖片會上傳到 Hugging Face; 免費額度有限 (匿名常被擋, 設 HF token 會用自己的額度)。
HF token: gradio_client 會自動讀 HF_TOKEN 環境變數或 <HF_HOME>/token (Chibi3D 的「環境設定」寫在這裡)。

TRELLIS: Microsoft, MIT License — https://github.com/microsoft/TRELLIS
"""
import os
import shutil
import time

SPACE = "trellis-community/TRELLIS"
SPACE_URL = "https://huggingface.co/spaces/trellis-community/TRELLIS"
# Space 合法範圍: mesh_simplify 0.90~0.98 (0.90 保留最多細節，為預設 0.95 的 2 倍面數), texture_size 512~2048
DEFAULTS = dict(ss_guidance_strength=7.5, ss_sampling_steps=16, slat_guidance_strength=3.0, slat_sampling_steps=16,
                multiimage_algo="stochastic", mesh_simplify=0.90, texture_size=1024)


def _quota_file():
    base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    return os.path.join(base, "img2print", "trellis_quota.json")


def _tok_hash(tok: str) -> str:
    import hashlib
    return hashlib.sha256((tok or "").encode("utf-8")).hexdigest()[:12] if tok else "anon"


def _fmt_cooldown(until_ts: float) -> str:
    rem = max(0, int(until_ts - time.time()))
    h, m = divmod(rem // 60, 60)
    clock = time.strftime("%m/%d %H:%M", time.localtime(until_ts))
    span = f"{h} 小時 {m} 分" if h else f"{max(1, m)} 分鐘"
    return f"約 {span}後（預計 {clock}）恢復"


def _save_quota_cooldown(err_text: str, tok: str):
    import json
    import re
    secs = 3600
    m = re.search(r"try again in\s+(\d+):(\d{2}):(\d{2})", err_text, re.I)
    if m:
        secs = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + int(m.group(3))
    else:
        m2 = re.search(r"try again in\s+(\d+)\s*(hour|hr|min|sec)", err_text, re.I)
        if m2:
            v, u = int(m2.group(1)), m2.group(2).lower()
            secs = v * (3600 if u.startswith("h") else 60 if u.startswith("m") else 1)
    until_ts = time.time() + max(60, secs)
    p = _quota_file()
    try:
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            json.dump({"until": until_ts, "tok": _tok_hash(tok), "raw": err_text[:240]}, f, ensure_ascii=False)
    except OSError:
        pass
    return until_ts


def _load_quota_cooldown(tok: str):
    import json
    p = _quota_file()
    if not os.path.isfile(p):
        return None
    try:
        d = json.load(open(p, encoding="utf-8"))
        if d.get("tok") != _tok_hash(tok):
            return None  # 換了新 Token 就忽略舊帳號的冷卻紀錄
        if float(d.get("until", 0)) > time.time():
            return d
        os.remove(p)
    except Exception:
        pass
    return None


def _clear_quota_cooldown():
    try:
        p = _quota_file()
        if os.path.isfile(p):
            os.remove(p)
    except OSError:
        pass


def check_status(token=None, timeout=8, offline=False):
    """轉 3D 前快速預檢 TRELLIS 雲端是否可用（不消耗 ZeroGPU 額度，約 0.5 秒）：
    0. 檢查本機記錄的 ZeroGPU 額度冷卻倒數（若剛用完會直接擋下並顯示恢復時間）
    1. 檢查是否已設定 Hugging Face Token，並驗證 Token 是否有效（whoami-v2）
    2. 檢查 Hugging Face Space 運行狀態（RUNNING / SLEEPING / BUILDING / RUNTIME_ERROR / PAUSED）
    offline=True: 只看本機就知道的 (有沒有 Token、額度冷卻), 不連網
    回傳 {"ok": bool, "stage": str, "hardware": str, "user": str, "is_pro": bool, "msg": str, "fix": str}"""
    import json
    import urllib.error
    import urllib.request

    tok = (token or os.environ.get("HF_TOKEN") or "").strip()
    if not tok:
        hf_home = os.environ.get("HF_HOME") or ""
        for p in (os.path.join(hf_home, "token") if hf_home else "",
                  os.path.join(os.path.expanduser("~"), ".cache", "huggingface", "token")):
            if p and os.path.isfile(p):
                try:
                    tok = open(p, encoding="utf-8").read().strip()
                    if tok:
                        break
                except OSError:
                    pass

    if not tok:
        return {
            "ok": False, "stage": "NO_TOKEN", "hardware": "", "user": "", "is_pro": False,
            "msg": "尚未設定 Hugging Face Token（匿名額度幾乎一定會被 ZeroGPU 擋下）",
            "fix": "請在右欄展開「🔑 設定雲端 API 金鑰」貼上免費的 hf_... Read Token 後再轉 3D，或改用本機「超精細（混元 3D）」",
        }

    cd = _load_quota_cooldown(tok)
    if cd:
        return {
            "ok": False, "stage": "QUOTA_COOLDOWN", "hardware": "", "user": "", "is_pro": False,
            "msg": f"今日 ZeroGPU 免費額度已用完，{_fmt_cooldown(cd['until'])}",
            "fix": "額度恢復前請先改選「超精細（本機混元 1.1B）」繼續免費轉 3D（若換了新 HF Token 或升級 PRO 會自動解除冷卻）",
        }

    if offline:
        return {"ok": True, "stage": "UNCHECKED", "hardware": "", "user": "", "is_pro": False, "msg": "", "fix": ""}

    headers = {"User-Agent": "Chibi3DStudio/0.5.0", "Authorization": f"Bearer {tok}"}

    # 1. 驗證 HF Token 有效性與帳號類型
    user, is_pro = "", False
    try:
        req_me = urllib.request.Request("https://huggingface.co/api/whoami-v2", headers=headers)
        with urllib.request.urlopen(req_me, timeout=timeout) as r:
            me = json.loads(r.read().decode("utf-8"))
        user = str(me.get("name") or "")
        is_pro = bool(me.get("isPro"))
    except urllib.error.HTTPError as e:
        if e.code in (401, 403):
            return {
                "ok": False, "stage": "BAD_TOKEN", "hardware": "", "user": "", "is_pro": False,
                "msg": "Hugging Face Token 無效或已過期（HTTP 401）",
                "fix": "請到 huggingface.co/settings/tokens 重新建立 Read Token 並貼回儲存",
            }
        return {
            "ok": False, "stage": "NET_ERROR", "hardware": "", "user": "", "is_pro": False,
            "msg": f"Hugging Face 帳號驗證失敗（HTTP {e.code}）",
            "fix": "請稍後再試，或暫時改用本機「超精細（混元 3D）」",
        }
    except Exception as e:
        return {
            "ok": False, "stage": "OFFLINE", "hardware": "", "user": "", "is_pro": False,
            "msg": f"連不上 Hugging Face（{e}）",
            "fix": "請檢查網路連線，或改用本機「超精細（混元 3D）」",
        }

    # 2. 查詢 TRELLIS Space 即時狀態（不消耗 GPU 額度）
    try:
        req_rt = urllib.request.Request(f"https://huggingface.co/api/spaces/{SPACE}/runtime", headers=headers)
        with urllib.request.urlopen(req_rt, timeout=timeout) as r:
            rt = json.loads(r.read().decode("utf-8"))
    except Exception as e:
        return {
            "ok": False, "stage": "SPACE_QUERY_ERROR", "hardware": "", "user": user, "is_pro": is_pro,
            "msg": f"無法取得 TRELLIS 雲端狀態（{e}）",
            "fix": "請稍後再試，或改用本機「超精細（混元 3D）」",
        }

    stage = str(rt.get("stage") or "UNKNOWN").upper()
    hw = str((rt.get("hardware") or {}).get("current") or "")
    tier = "PRO" if is_pro else "免費帳號"

    if stage == "RUNNING":
        return {
            "ok": True, "stage": stage, "hardware": hw, "user": user, "is_pro": is_pro,
            "msg": f"TRELLIS 雲端正常運作中（{user} · {tier}" + (f" · {hw}" if hw else "") + "）",
            "fix": "",
        }
    if stage in ("SLEEPING", "BUILDING", "RUNNING_BUILDING", "APP_STARTING"):
        return {
            "ok": False, "stage": stage, "hardware": hw, "user": user, "is_pro": is_pro,
            "msg": f"TRELLIS 雲端目前處於 {stage}（休眠或啟動中），暫時無法立刻轉換",
            "fix": "可先點上方「TRELLIS 線上版 ↗」喚醒或等 1～2 分鐘後重檢，也可改用本機「超精細（混元 3D）」",
        }
    return {
        "ok": False, "stage": stage, "hardware": hw, "user": user, "is_pro": is_pro,
        "msg": f"TRELLIS 雲端目前不可用（狀態：{stage}）",
        "fix": "Hugging Face 上的 TRELLIS 服務目前暫停或異常，請稍後再試或改用本機「超精細（混元 3D）」",
    }


class TrellisError(RuntimeError):
    """訊息開頭固定是「TRELLIS 雲端：」, errors.py 依此給白話說明"""


def _friendly(e):
    s = str(e)
    low = s.lower()
    if "zerogpu" in low or "quota" in low or "exceeded" in low:
        return TrellisError(f"TRELLIS 雲端：免費額度用完了（{s[:160]}）")
    if any(k in low for k in ("connect", "timed out", "timeout", "name resolution", "getaddrinfo", "ssl")):
        return TrellisError(f"TRELLIS 雲端：連不上 Hugging Face（{s[:160]}）")
    if "sleeping" in low or "building" in low or "runtime_error" in low or "paused" in low:
        return TrellisError(f"TRELLIS 雲端：Space 暫停或啟動中（{s[:160]}）")
    return TrellisError(f"TRELLIS 雲端：{s[:300]}")


def generate_glb(image_path, out_glb, seed=None, report=print, timeout=900):
    """圖片 -> GLB (存到 out_glb)。回傳 out_glb。失敗丟 TrellisError (白話訊息)"""
    try:
        from gradio_client import Client, handle_file
    except ImportError as e:
        raise TrellisError("TRELLIS 雲端：缺少 gradio_client 套件（按「環境設定 → 建立 / 修復」安裝）") from e
    import random
    tok = (os.environ.get("HF_TOKEN") or "").strip()
    if not tok:
        hf_home = os.environ.get("HF_HOME") or ""
        for p in (os.path.join(hf_home, "token") if hf_home else "",
                  os.path.join(os.path.expanduser("~"), ".cache", "huggingface", "token")):
            if p and os.path.isfile(p):
                try:
                    tok = open(p, encoding="utf-8").read().strip()
                    if tok:
                        break
                except OSError:
                    pass
    try:
        report("【雲端】連線到 Hugging Face TRELLIS…")
        client = Client(SPACE, token=tok or None, verbose=False)
        try:
            client.predict(api_name="/start_session")
        except Exception:
            pass  # 舊版 Space 沒有這個端點也沒關係
        report("【雲端】上傳圖片、去背…")
        pre = client.predict(handle_file(image_path), api_name="/preprocess_image")
        pre_path = pre.get("path") if isinstance(pre, dict) else pre
        s = int(seed if seed is not None else random.randint(0, 2_147_483_647))
        report(f"【雲端】TRELLIS 產生 3D（seed {s}，排隊加運算通常 1～3 分鐘）…")
        job = client.submit(handle_file(pre_path), [], s, *DEFAULTS.values(), api_name="/generate_and_extract_glb")
        t0, last = time.time(), 0.0
        while not job.done():
            time.sleep(1)
            if time.time() - last >= 10:
                last = time.time()
                st = job.status()
                code = getattr(getattr(st, "code", None), "name", "") or ""
                rank, qsize = getattr(st, "rank", None), getattr(st, "queue_size", None)
                if code == "IN_QUEUE" and rank is not None:
                    report(f"【雲端】排隊中：第 {rank + 1} 位（共 {qsize} 位），已等 {time.time() - t0:.0f} 秒")
                else:
                    report(f"【雲端】TRELLIS 運算中… 已 {time.time() - t0:.0f} 秒")
            if time.time() - t0 > timeout:
                job.cancel()
                raise TrellisError(f"TRELLIS 雲端：超過 {timeout // 60} 分鐘還沒做完（排隊太久），請稍後再試")
        res = job.result()
    except TrellisError:
        raise
    except Exception as e:
        low = str(e).lower()
        if "zerogpu" in low or "quota" in low or "exceeded" in low:
            until_ts = _save_quota_cooldown(str(e), tok)
            raise TrellisError(f"TRELLIS 雲端：免費額度用完了（{_fmt_cooldown(until_ts)}；{str(e)[:140]}）") from e
        raise _friendly(e) from e
    _clear_quota_cooldown()
    glb = None
    for r in (res if isinstance(res, (list, tuple)) else [res])[::-1]:  # 最後一個是下載用的 GLB
        p = r.get("path") if isinstance(r, dict) else r
        if isinstance(p, str) and p.lower().endswith(".glb") and os.path.isfile(p):
            glb = p
            break
    if not glb:
        raise TrellisError("TRELLIS 雲端：沒有拿到 GLB 檔")
    os.makedirs(os.path.dirname(os.path.abspath(out_glb)), exist_ok=True)
    shutil.copyfile(glb, out_glb)
    report(f"【雲端】拿到 GLB（{os.path.getsize(out_glb) / 1e6:.1f} MB）")
    return out_glb


if __name__ == "__main__":  # 測試: python trellis_cloud.py 圖片.png 輸出.glb
    import sys
    print(generate_glb(sys.argv[1], sys.argv[2]))
