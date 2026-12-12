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
# Space 的預設值
DEFAULTS = dict(ss_guidance_strength=7.5, ss_sampling_steps=12, slat_guidance_strength=3.0, slat_sampling_steps=12,
                multiimage_algo="stochastic", mesh_simplify=0.95, texture_size=1024)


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
    try:
        report("【雲端】連線到 Hugging Face TRELLIS…")
        client = Client(SPACE, verbose=False)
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
        raise _friendly(e) from e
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
