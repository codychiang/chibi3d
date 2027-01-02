"""
Direct3D-V3 雲端 (Hugging Face Space: wushuang98/Direct3D-V3, 作者自己架的) -> 只有形狀的 GLB (沒有顏色)。

- 免費帳號 / 匿名單次能要的 GPU 時間有上限, Space 依參數估時間: 解析度 512、不加強 (enhance)、不上色 = 110 秒可以過;
  解析度 1024 或在雲端上色都會被拒絕 (實測 2026-12)。顏色由本機的混元貼圖畫。
- 不送 HF token: Space 是別人的, 帶 token 等於把帳號交給它。gradio_client 會自動讀 HF_HOME 裡存的 token,
  所以在獨立行程裡呼叫, 環境變數清掉 token、HF_HOME 指到空的暫存資料夾。

Direct3D-V3: MIT License — https://github.com/DreamTechAI/Direct3D-V3
"""
import os
import shutil
import subprocess
import sys
import tempfile
import threading

SPACE = "wushuang98/Direct3D-V3"
PARAMS = dict(enhance=False, resolution=512, seed=2026, simplify=True, target_faces=500000, max_tokens=180000,
              steps_512=10, cfg_512=4.0, steps_1024=10, cfg_1024=4.0, steps_1536=10, cfg_1536=4.0,
              with_texture=False, texture_image=None, texture_size=2048)
KEY = {"model": "Direct3D-V3", "quality": "d3d", "seed": PARAMS["seed"], "res": PARAMS["resolution"],
       "steps": PARAMS["steps_512"]}
TIMEOUT = 600  # 秒: 含排隊 (Space 一次只做一個)


class Direct3DError(RuntimeError):
    """訊息是給使用者看的白話原因"""


def _reason(text):
    low = text.lower()
    if "larger than the maximum" in low:
        return "這個網站要求的 GPU 時間超過免費上限（可能改了規則）"
    if "quota" in low or "exceeded" in low:
        return "今天的免費額度用完了"
    if any(k in low for k in ("connect", "timed out", "timeout", "getaddrinfo", "name resolution", "ssl")):
        return "連不上 Hugging Face"
    if any(k in low for k in ("could not find space", "paused", "sleeping", "building", "runtime_error", "invalid state")):
        return "網站暫停或關閉了"
    return text.strip()[-200:] or "沒有回應"


def generate_glb(image_path, out_glb, report=print, timeout=TIMEOUT):
    """圖片 -> 只有形狀的 GLB (Y 朝上、正面 +Z)。失敗丟 Direct3DError"""
    tmp = tempfile.mkdtemp(prefix="chibi3d_d3d_")
    env = {k: v for k, v in os.environ.items()
           if k not in ("HF_TOKEN", "HUGGING_FACE_HUB_TOKEN", "HF_TOKEN_PATH", "HF_HUB_CACHE")}
    env.update(HF_HOME=tmp, HF_HUB_DISABLE_IMPLICIT_TOKEN="1", GRADIO_TEMP_DIR=tmp, PYTHONIOENCODING="utf-8")
    part = os.path.join(tmp, "out.glb")
    p = subprocess.Popen([sys.executable, "-u", os.path.abspath(__file__), "--worker", os.path.abspath(image_path), part],
                         env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8",
                         errors="replace", creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    late = threading.Event()

    def kill():
        late.set()
        p.kill()

    timer = threading.Timer(timeout, kill)
    timer.start()
    tail = []
    try:
        for line in p.stdout:
            line = line.strip()
            if line.startswith("REPORT "):
                report(line[7:])
            elif line:
                tail = (tail + [line])[-8:]
        p.wait()
        if late.is_set():
            raise Direct3DError(f"超過 {timeout // 60} 分鐘還沒做完（排隊太久）")
        if p.returncode or not os.path.isfile(part):
            raise Direct3DError(_reason("\n".join(tail)))
        shutil.copyfile(part, out_glb)
        return out_glb
    finally:
        timer.cancel()
        if p.poll() is None:
            p.kill()
        shutil.rmtree(tmp, ignore_errors=True)


def _worker(image, out):
    import time
    from gradio_client import Client, handle_file
    from huggingface_hub import get_token
    if get_token():
        raise RuntimeError("不應該讀得到 HF token，停止上傳")

    def say(msg):
        print("REPORT " + msg, flush=True)

    say("形狀【雲端】連線到 Direct3D-V3（匿名，不送出你的 HF token）…")
    client = Client(SPACE, verbose=False)
    say("形狀【雲端】上傳圖片…")
    job = client.submit(image=handle_file(image), **PARAMS, api_name="/generate")
    t0 = time.time()
    while not job.done():
        time.sleep(2)
        st = job.status()
        code, rank = getattr(getattr(st, "code", None), "name", ""), getattr(st, "rank", None)
        if int(time.time() - t0) % 10 < 2:
            say(f"形狀【雲端】排隊中：第 {rank + 1} 位，已等 {time.time() - t0:.0f} 秒" if code == "IN_QUEUE" and rank is not None
                else f"形狀【雲端】Direct3D-V3 運算中…已 {time.time() - t0:.0f} 秒（通常約 90 秒）")
    res = job.result()
    for r in reversed(res if isinstance(res, (list, tuple)) else [res]):
        path = (r.get("path") or r.get("value")) if isinstance(r, dict) else r
        if isinstance(path, str) and path.lower().endswith(".glb") and os.path.isfile(path):
            shutil.copyfile(path, out)
            return
    raise RuntimeError("沒有拿到 GLB 檔")


if __name__ == "__main__":  # python direct3d_cloud.py 圖片.png 輸出.glb
    if sys.argv[1] == "--worker":
        _worker(*sys.argv[2:4])
    else:
        print(generate_glb(*sys.argv[1:3]))
