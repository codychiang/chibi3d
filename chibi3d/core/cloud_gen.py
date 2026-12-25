"""
雲端超精緻 3D 渲染圖產生器 (Nano Banana / Gemini Image API 與 Hugging Face FLUX.1 Schnell)。

支援兩種模式:
  1. 文字描述 (+ 可選參考圖) -> 超精緻 3D 公仔 / 黏土人 / 絨毛玩偶 / 潮玩商業攝影級渲染圖
  2. 平面圖片立體化重繪 (--restyle2d + --ref-image) -> 保留原圖角色特徵，重繪成純白背景、全身立體 3D 公仔圖（最適合接著轉 3D 列印）

純標準函式庫呼叫 HTTPS API (urllib.request); 在 venv 執行時自動載入 PIL 轉存標準 PNG 並用 chibi_gen.score_image 評分。
金鑰從環境變數或設定檔讀取，絕不放在命令列參數或寫進日誌。
"""
import argparse
import base64
import io
import json
import mimetypes
import os
import random
import sys
import time
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import chibi_common as cc  # noqa: E402
from worker import report_detail, report_image, report_result, report_step  # noqa: E402


# 超精緻 3D 商品攝影提示詞導演樣板 (與三款代表作同源)
STYLE_DIRECTORS = {
    "scale": {
        "name": "1/7 日系精緻比例公仔",
        "lead": (
            "Ultra-detailed 1/7 scale collectible painted PVC anime figurine studio product photograph. "
            "Graceful anime proportions, hyper-detailed Good Smile Company and Alter scale figure sculpt craftsmanship, "
            "soft matte PVC skin with gentle subsurface scattering, finely sculpted multi-layered hair strands, "
            "crisp clothing pleats and fabric textures, studio softbox global illumination, sharp 8k macro focus."
        ),
        "bg_print": (
            "Full body from head to toe completely visible in frame, single centered figure standing on a simple compact "
            "round disc base or flat feet on a pure seamless plain white studio background (#FFFFFF) with soft ground contact shadow, "
            "clean unobstructed silhouette ideal for 3D model reconstruction."
        ),
        "bg_Photo": (
            "Full body from head to toe completely visible on a translucent pastel acrylic circular display pedestal "
            "against a soft pastel studio gradient backdrop, clean commercial figurine photography."
        ),
    },
    "nendo": {
        "name": "Q 版霧面軟膠黏土人",
        "lead": (
            "Ultra-detailed studio product photograph of an adorable 2-heads-tall squat chibi matte-vinyl collectible figure. "
            "Wide mochi-soft porcelain-smooth chibi face, large expressive multi-layered glossy anime eyes with crisp white catchlights, "
            "sculpted voluminous hair locks, tactile knit and fabric clothing details, Nendoroid-inspired soft-touch matte vinyl finish, "
            "gentle studio diffused global illumination, crisp 8k macro photography."
        ),
        "bg_print": (
            "Full body standing directly on flat feet on a pure seamless plain white studio background (#FFFFFF) "
            "with a soft diffused ground contact shadow (no pedestal, no props), single centered character, clean silhouette."
        ),
        "bg_Photo": (
            "Full body standing directly on a clean bright studio backdrop with soft natural contact shadow (no pedestal), "
            "commercial designer vinyl figure product shot."
        ),
    },
    "plush": {
        "name": "超柔軟短絨毛坐姿玩偶",
        "lead": (
            "Ultra-detailed commercial toy studio photograph of an adorable chubby sitting soft plush toy. "
            "Plump huggable plushie proportions, hyper-realistic ultra-soft fluffy minky fleece fabric pile texture, "
            "delicate stitched plush seams, cute embroidered eyes with crisp highlights, plump limbs and upturned sitting feet, "
            "soft diffused studio lighting, sharp 8k macro fiber detail."
        ),
        "bg_print": (
            "Full plush body sitting flat on a pure seamless plain white studio background (#FFFFFF) "
            "with gentle ground contact shadow (no pedestal), single centered plushie, clean compact printable silhouette."
        ),
        "bg_Photo": (
            "Full plush body sitting on a clean bright white studio surface with soft natural contact shadow, "
            "official flagship plush merchandise photography."
        ),
    },
    "arttoy": {
        "name": "設計師盲盒潮玩公仔",
        "lead": (
            "Ultra-detailed POP MART style designer art toy collectible figurine studio product photograph. "
            "Stylized charming designer toy proportions, smooth satin-matte vinyl and resin textures with subtle glossy accents "
            "on eyes and accessories, crisp miniature sculptural craftsmanship, softbox studio lighting, 8k macro clarity."
        ),
        "bg_print": (
            "Full body from head to feet centered on a pure seamless plain white studio background (#FFFFFF) "
            "with soft ground shadow (no background props), single character, clean silhouette for 3D printing."
        ),
        "bg_Photo": (
            "Full body centered on a clean minimalist pastel-white studio stage with soft global illumination, "
            "collector edition designer toy photography."
        ),
    },
}


class CloudGenError(RuntimeError):
    """開頭固定為「雲端生圖：」，讓 errors.py 對照出清楚的白話原因與建議"""


def build_studio_prompt(desc: str, style_key: str, for_3d: bool, restyle_2d: bool, has_ref: bool) -> str:
    st = STYLE_DIRECTORS.get(style_key) or STYLE_DIRECTORS["nendo"]
    bg = st["bg_print"] if for_3d else st["bg_Photo"]
    strict_clean = (
        "Strictly NO text, NO watermark, NO logo, NO packaging box, NO multiple views, NO split screen, "
        "NO cropped limbs, NO busy background."
    )
    desc = (desc or "").strip()
    if restyle_2d and has_ref:
        extra = f" Additional user instructions: {desc}." if desc else ""
        return (
            "Transform the character/subject shown in the provided 2D reference image into an ultra-refined 3D physical "
            f"collectible render in this exact material & style: {st['lead']} "
            "Faithfully preserve the character's identity, face, hairstyle, hair color, outfit, accessories, and color palette, "
            f"while converting flat 2D lines/shading into true volumetric 3D sculpted geometry and tactile surfaces.{extra} "
            f"{bg} {strict_clean}"
        )
    if has_ref:
        subj = f"Create an ultra-refined 3D character render inspired by the style/reference image and matching this description: {desc}." if desc else \
               "Create an ultra-refined 3D render faithfully modeling the subject in the reference image."
        return f"{subj} {st['lead']} {bg} {strict_clean}"
    return f"Subject description: {desc}. {st['lead']} {bg} {strict_clean}"


def _read_gemini_key() -> str:
    if os.path.isfile(cc.GEMINI_KEY_FILE):
        try:
            with open(cc.GEMINI_KEY_FILE, encoding="utf-8") as f:
                k = f.read().strip()
            if k:
                return k
        except OSError:
            pass
    for env_k in ("GEMINI_API_KEY", "GOOGLE_API_KEY"):
        v = (os.environ.get(env_k) or "").strip()
        if v:
            return v
    return ""


def _read_meta_key() -> str:
    if os.path.isfile(cc.META_KEY_FILE):
        try:
            with open(cc.META_KEY_FILE, encoding="utf-8") as f:
                k = f.read().strip()
            if k:
                return k
        except OSError:
            pass
    return (os.environ.get("META_MODEL_API_KEY") or os.environ.get("MODEL_API_KEY") or "").strip()


def _call_muse_image(model_id: str, prompt: str, api_key: str, ref_image: str = None) -> bytes:
    """Meta Model API (OpenAI Images 相容): 有參考圖走 /images/edits (data URL), 沒有走 /images/generations。
    回傳 PNG bytes。官方文件: https://dev.meta.ai/docs/muse-image"""
    if not api_key:
        raise CloudGenError("雲端生圖：尚未設定 Meta Model API 金鑰（右欄「🔑 設定雲端 API 金鑰」貼上 LLM_ 開頭的金鑰）")
    body = {"model": model_id, "prompt": prompt, "size": "1024x1024", "n": 1, "output_format": "png"}
    path = "generations"
    if ref_image and os.path.isfile(ref_image):
        mime, b64 = _encode_ref_image(ref_image)
        body["images"] = [{"image_url": f"data:{mime};base64,{b64}"}]
        body["prompt"] = "Use @Image1 as the reference. " + prompt
        path = "edits"
    last = ""
    for attempt in range(4):  # 429: 指數退避 (官方建議從 0.5 秒開始, 照 Retry-After)
        req = urllib.request.Request(
            f"https://api.meta.ai/v1/images/{path}", data=json.dumps(body).encode("utf-8"), method="POST",
            headers={"Content-Type": "application/json", "Authorization": f"Bearer {api_key}",
                     "User-Agent": f"Chibi3DStudio/{cc.VERSION}"})
        try:
            with urllib.request.urlopen(req, timeout=180) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            txt = ""
            try:
                txt = e.read().decode("utf-8", errors="replace")[:400]
            except Exception:
                pass
            low = txt.lower()
            if e.code in (401, 403):
                raise CloudGenError("雲端生圖：Meta 金鑰無效或沒有權限，請到 dev.meta.ai 的 API keys 重新建立一把") from e
            if e.code == 429 and attempt < 3:
                wait = float(e.headers.get("Retry-After") or 0) or 0.5 * (2 ** attempt) + random.random() * 0.3
                time.sleep(min(wait, 20))
                continue
            if e.code == 429:
                raise CloudGenError("雲端生圖：Meta 每分鐘請求次數達上限，請等一下再試") from e
            if "content_policy" in low:
                raise CloudGenError("雲端生圖：Meta 內容政策擋下了這段描述（名人、知名角色等不能畫），請換個原創角色描述") from e
            if e.code == 402 or "billing" in low or "insufficient" in low:
                raise CloudGenError("雲端生圖：Meta 帳號餘額不足或還沒設定付款，請到 dev.meta.ai 儲值") from e
            last = f"HTTP {e.code}: {txt[:220]}"
            raise CloudGenError(f"雲端生圖（Muse Image 2）：{last}") from e
        except CloudGenError:
            raise
        except Exception as e:
            raise CloudGenError(f"雲端生圖：網路連線失敗（{e}）") from e
        for item in data.get("data") or []:
            if item.get("b64_json"):
                return base64.b64decode(item["b64_json"])
        last = "Meta 沒有回傳圖片"
        break
    raise CloudGenError(f"雲端生圖：{last or '沒有收到圖片'}")


def _read_hf_token() -> str:
    hf_home = os.environ.get("HF_HOME") or ""
    candidates = [
        os.path.join(hf_home, "token") if hf_home else "",
        os.path.join(os.path.expanduser("~"), ".cache", "huggingface", "token"),
    ]
    for p in candidates:
        if p and os.path.isfile(p):
            try:
                with open(p, encoding="utf-8") as f:
                    t = f.read().strip()
                if t:
                    return t
            except OSError:
                pass
    return (os.environ.get("HF_TOKEN") or "").strip()


def _encode_ref_image(path: str):
    mime = mimetypes.guess_type(path)[0] or "image/png"
    try:
        from PIL import Image
        im = Image.open(path)
        im.thumbnail((1536, 1536))
        buf = io.BytesIO()
        im.save(buf, format="PNG")
        return "image/png", base64.b64encode(buf.getvalue()).decode("ascii")
    except Exception:
        with open(path, "rb") as f:
            return mime, base64.b64encode(f.read()).decode("ascii")


def _save_as_png(raw_bytes: bytes, out_path: str):
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    try:
        from PIL import Image
        im = Image.open(io.BytesIO(raw_bytes))
        im.save(out_path, format="PNG")
    except ImportError:
        with open(out_path, "wb") as f:
            f.write(raw_bytes)


def _call_gemini_image(model_id: str, prompt: str, api_key: str, ref_image: str = None) -> bytes:
    """呼叫 Google Gemini (Nano Banana) 原生生圖 REST API，回傳影像 bytes。"""
    if not api_key:
        raise CloudGenError("雲端生圖：尚未設定 Gemini API Key（請在右欄點「設定 Gemini 金鑰」貼上 AIza 開頭的金鑰）")

    # 依序嘗試指定模型與相容別名，確保帳號權限或版本切換時自動相容
    fallbacks = [model_id]
    for alt in ("gemini-2.5-flash-image", "gemini-3.1-flash-image", "gemini-3.1-flash-lite-image"):
        if alt not in fallbacks:
            fallbacks.append(alt)

    parts = []
    if ref_image and os.path.isfile(ref_image):
        mime, b64 = _encode_ref_image(ref_image)
        parts.append({"inlineData": {"mimeType": mime, "data": b64}})
    parts.append({"text": prompt})

    last_err = None
    for mid in fallbacks:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{mid}:generateContent"
        payload = json.dumps({
            "contents": [{"parts": parts}],
            "generationConfig": {"responseModalities": ["TEXT", "IMAGE"]},
        }).encode("utf-8")
        req = urllib.request.Request(
            url, data=payload, method="POST",
            headers={"Content-Type": "application/json", "x-goog-api-key": api_key,
                     "User-Agent": f"Chibi3DStudio/{cc.VERSION}"},
        )
        try:
            with urllib.request.urlopen(req, timeout=120) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            body = ""
            try:
                body = e.read().decode("utf-8", errors="replace")[:400]
            except Exception:
                pass
            low = body.lower()
            if e.code in (401, 403) or "api_key_invalid" in low or "api key not valid" in low:
                raise CloudGenError("雲端生圖：API Key 無效或沒有權限，請確認已貼上正確的 Google AI Studio 金鑰") from e
            if e.code == 429 or "quota" in low or "resource_exhausted" in low:
                raise CloudGenError("雲端生圖：額度或每分鐘請求次數達上限（HTTP 429），請稍候幾十秒再試或檢查 Google AI Studio 額度") from e
            if e.code == 404 and mid != fallbacks[-1]:
                last_err = f"{mid} 404"
                continue
            last_err = f"HTTP {e.code}: {body[:220]}"
            if mid != fallbacks[-1]:
                continue
            raise CloudGenError(f"雲端生圖：{last_err}") from e
        except Exception as e:
            raise CloudGenError(f"雲端生圖：網路連線失敗（{e}）") from e

        for cand in data.get("candidates") or []:
            reason = str(cand.get("finishReason") or "")
            if "SAFETY" in reason:
                raise CloudGenError("雲端生圖：安全過濾攔截了這段描述，請換個較單純的可愛角色描述再試")
            for part in (cand.get("content") or {}).get("parts") or []:
                inline = part.get("inlineData") or part.get("inline_data")
                if inline and inline.get("data"):
                    return base64.b64decode(inline["data"])

        last_err = f"模型 {mid} 未回傳影像內容"
    raise CloudGenError(f"雲端生圖：{last_err or '沒有收到圖片'}")


def _call_antigravity_image(prompt: str, out_path: str, ref_image: str = None, timeout: int = 210) -> str:
    """透過官方本機 Antigravity ConversationService 呼叫內建 Nano Banana 生圖並存到 out_path。"""
    addr = (os.environ.get("ANTIGRAVITY_LS_ADDRESS") or "").strip()
    csrf = (os.environ.get("ANTIGRAVITY_CSRF_TOKEN") or "").strip()
    proj = (os.environ.get("ANTIGRAVITY_PROJECT_ID") or "").strip()
    if not addr or not csrf:
        raise CloudGenError("雲端生圖：Antigravity 尚未連線（請在 Antigravity 裡啟動 Chibi3D，或改用複製 Prompt 模式）")

    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    abs_out = os.path.abspath(out_path)
    if os.path.exists(abs_out):
        try:
            os.remove(abs_out)
        except OSError:
            pass

    ref_note = (f"\nReference image to inspect/preserve faithfully: {os.path.abspath(ref_image)}\n"
                if ref_image and os.path.isfile(ref_image) else "")
    ag_prompt = (
        "Invoke the `image-generator` subagent to generate ONE ultra-refined high-resolution 3D studio render image "
        "matching the brief below. Do not ask clarifying questions.\n"
        f"{ref_note}"
        f"After `image-generator` returns the saved file path, copy or convert that image to PNG at this exact path:\n"
        f"{abs_out}\n"
        "Then reply with DONE.\n\n"
        f"Brief:\n{prompt}"
    )

    headers = {
        "Content-Type": "application/json",
        "Connect-Protocol-Version": "1",
        "x-antigravity-csrf-token": csrf,
    }

    def _post(method: str, body: dict) -> dict:
        req = urllib.request.Request(
            f"http://{addr}/product.v1.ConversationService/{method}",
            data=json.dumps(body).encode("utf-8"),
            method="POST", headers=headers,
        )
        with urllib.request.urlopen(req, timeout=20) as resp:
            return json.loads(resp.read().decode("utf-8"))

    body = {
        "title": f"Chibi3D 超精緻生圖 ({os.path.basename(abs_out)})",
        "model": "flash",
        "tags": ["chibi3d-auto"],
        "prompt": [{"text": ag_prompt}],
    }
    if proj:
        body["projectId"] = proj

    try:
        created = _post("CreateConversation", body)
    except Exception as e:
        raise CloudGenError(f"雲端生圖：Antigravity 連線失敗（{e}）") from e

    cid = (created.get("conversation") or {}).get("id") or created.get("id") or ""
    if not cid:
        raise CloudGenError("雲端生圖：Antigravity 未回傳工作對話 ID")

    t0 = time.time()
    last_log = 0.0
    idle_streak = 0
    bdir = os.path.join(os.path.expanduser("~"), ".gemini", "antigravity", "brain", cid)
    tlog = os.path.join(bdir, ".system_generated", "logs", "transcript.jsonl")

    def _find_brain_img():
        if not os.path.isdir(bdir):
            return None
        for f in os.listdir(bdir):
            if f.lower().endswith((".jpg", ".jpeg", ".png", ".webp")):
                p = os.path.join(bdir, f)
                if os.path.isfile(p) and os.path.getsize(p) > 4096:
                    return p
        return None

    def _archive_conv():
        try:
            _post("UpdateConversation", {"conversationId": cid, "annotations": {"archived": True}})
        except Exception:
            pass

    while time.time() - t0 < timeout:
        ready_src = abs_out if (os.path.isfile(abs_out) and os.path.getsize(abs_out) > 4096) else _find_brain_img()
        if ready_src:
            time.sleep(0.6)
            try:
                from PIL import Image
                with open(ready_src, "rb") as f:
                    raw = f.read()
                Image.open(io.BytesIO(raw)).convert("RGB").save(abs_out, format="PNG")
            except Exception:
                if ready_src != abs_out:
                    import shutil
                    shutil.copyfile(ready_src, abs_out)
            _archive_conv()
            return abs_out

        time.sleep(2.0)
        elapsed = int(time.time() - t0)
        if time.time() - last_log >= 6.0:
            last_log = time.time()
            report_detail(f"【Antigravity 雲端】Nano Banana 正在繪製並存檔中… 已 {elapsed} 秒")
            # 檢查是否有明確的伺服器滿載 503 訊息
            if os.path.isfile(tlog):
                try:
                    with open(tlog, encoding="utf-8", errors="replace") as f:
                        tail = f.read()[-4000:]
                    if "No capacity available" in tail or "code 503" in tail:
                        _archive_conv()
                        raise CloudGenError("雲端生圖：Antigravity 雲端生圖伺服器暫時滿載（HTTP 503），請過 15～30 秒再按一次即可")
                except CloudGenError:
                    raise
                except Exception:
                    pass
            try:
                st = _post("GetConversation", {"conversationId": cid})
                rstate = ((st.get("conversation") or st).get("state") or {}).get("runState", "")
                if rstate == "RUN_STATE_IDLE" and elapsed >= 25:
                    idle_streak += 1
                    if idle_streak >= 3:
                        _archive_conv()
                        raise CloudGenError("雲端生圖：Antigravity 已結束工作但未產生目標圖檔，請重試")
                else:
                    idle_streak = 0
            except CloudGenError:
                raise
            except Exception:
                pass

    _archive_conv()
    raise CloudGenError(f"雲端生圖：Antigravity 等待超過 {timeout} 秒仍未完成，請稍後再試")


def _call_hf_flux(prompt: str, hf_token: str, seed: int) -> bytes:
    """呼叫 Hugging Face Inference Router 的 FLUX.1-schnell 雲端模型（共用現有 HF Token）。"""
    if not hf_token:
        raise CloudGenError("雲端生圖：尚未設定 Hugging Face token（請在環境設定或雲端引擎欄位貼上 hf_ 開頭的 token）")
    url = "https://router.huggingface.co/hf-inference/models/black-forest-labs/FLUX.1-schnell"
    payload = json.dumps({
        "inputs": prompt,
        "parameters": {"num_inference_steps": 4, "width": 1024, "height": 1024, "seed": int(seed % 2147483647)},
    }).encode("utf-8")
    req = urllib.request.Request(
        url, data=payload, method="POST",
        headers={"Authorization": f"Bearer {hf_token}", "Content-Type": "application/json",
                 "Accept": "image/png", "User-Agent": f"Chibi3DStudio/{cc.VERSION}"},
    )
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            return resp.read()
    except urllib.error.HTTPError as e:
        body = ""
        try:
            body = e.read().decode("utf-8", errors="replace")[:320]
        except Exception:
            pass
        low = body.lower()
        if e.code in (401, 403):
            raise CloudGenError("雲端生圖：Hugging Face token 無效或權限不足（請確認 token 有效並開啟 Inference 權限）") from e
        if e.code in (402, 429) or "quota" in low or "credits" in low:
            raise CloudGenError("雲端生圖：額度或頻率達上限（Hugging Face 免費推論額度已滿），請稍後再試或改用 Nano Banana") from e
        raise CloudGenError(f"雲端生圖：Hugging Face HTTP {e.code}（{body[:200]}）") from e
    except Exception as e:
        raise CloudGenError(f"雲端生圖：網路連線失敗（{e}）") from e


def _load_local_sana_pipe(repo_id: str):
    """載入本機 NVIDIA Sana Sprint 1.6B 1024px (BFloat16 + VAE Tiling)，4 GB 顯卡即可穩定產生 1024×1024 超精緻渲染圖。
    回傳 (pipe, use_cuda, staged): staged=True 表示顯存不夠整套放進去, 改用 _sana_staged 分階段跑
    (舊做法 enable_model_cpu_offload 在 4 GB 卡上顯存峰值近 5 GB, 會溢出到系統記憶體, GPU 大半時間在等搬資料)"""
    try:
        import torch
        from diffusers import SanaSprintPipeline
        from diffusers.utils import logging as dlog
        from transformers.utils import logging as tlog
        dlog.disable_progress_bar()
        tlog.disable_progress_bar()
    except Exception as e:
        raise CloudGenError(f"雲端生圖：缺少本機精繪需要的 PyTorch / Diffusers 套件（{e}）") from e

    import chibi_gen
    sys.path.insert(0, cc.IMG_CORE)
    from img2print import start_heartbeat

    use_cuda = torch.cuda.is_available()
    start_heartbeat(use_cuda)

    allow = [
        "model_index.json", "*/*.json", "*/*.txt", "tokenizer/*", "scheduler/*",
        "text_encoder/*.safetensors", "transformer/*.safetensors", "vae/*.safetensors",
    ]
    local_dir = chibi_gen.ensure_repo(repo_id, allow, label="NVIDIA Sana Sprint 1.6B (1024px 本機精繪)")

    if use_cuda:
        bf16_ok = torch.cuda.is_bf16_supported()
        dtype = torch.bfloat16 if bf16_ok else torch.float16
        vram_gb = torch.cuda.get_device_properties(0).total_memory / (1024 ** 3)
        report_detail(f"【載入】NVIDIA Sana Sprint 1.6B 1024px（GPU {'bfloat16' if bf16_ok else 'float16'}，顯存 {vram_gb:.1f} GB 分流模式）…")
        pipe = SanaSprintPipeline.from_pretrained(local_dir, torch_dtype=dtype)
        pipe.set_progress_bar_config(disable=True)
        staged = vram_gb < 11.0
        if not staged:
            pipe.to("cuda")
    else:
        report_detail("【載入】NVIDIA Sana Sprint 1.6B 1024px（CPU float32 模式，會比較慢）…")
        pipe = SanaSprintPipeline.from_pretrained(local_dir, torch_dtype=torch.float32)
        pipe.set_progress_bar_config(disable=True)
        staged = False

    for fn_name in ("enable_slicing", "enable_tiling"):
        fn = getattr(getattr(pipe, "vae", None), fn_name, None)
        if callable(fn):
            try:
                fn()
            except Exception:
                pass
    return pipe, use_cuda, staged


SANA_KW = dict(height=1024, width=1024, num_inference_steps=2, guidance_scale=4.5, max_sequence_length=300)


def _sana_staged(pipe, prompts_list, seeds):
    """小顯存 GPU 分階段生圖 (每個階段 GPU 都滿載, 不再邊算邊搬):
    ① Gemma2 文字編碼器逐層上 GPU, 一次編完所有提示詞後丟掉 (省 4.9 GB)
    ② Transformer (3 GB) 常駐 GPU 連續畫完全部 latent
    ③ Transformer 下 GPU, VAE 上 GPU 逐張解碼。實測 RTX 3050 Ti 4GB: 2 張 25 秒 → 15 秒。逐張 yield PIL 圖"""
    import gc
    import torch
    from accelerate import cpu_offload

    n = len(prompts_list)
    report_detail(f"【AI 運算】① 文字理解：一次編碼 {n} 段提示詞（Gemma2，逐層上 GPU）…")
    cpu_offload(pipe.text_encoder, execution_device=torch.device("cuda"))
    with torch.inference_mode():
        embs = [pipe.encode_prompt(p, device="cuda", max_sequence_length=SANA_KW["max_sequence_length"])
                for p in prompts_list]
    te = pipe.text_encoder
    pipe.text_encoder = None
    del te
    gc.collect()
    torch.cuda.empty_cache()

    report_detail("【載入】② Transformer 上 GPU（常駐顯存，連續作畫）…")
    pipe.transformer.to("cuda")
    lats = []
    with torch.inference_mode():
        for i, (pe, pm) in enumerate(embs):
            report_detail(f"【AI 運算】② 本機 GPU 作畫第 {i + 1}/{n} 張（2 步極速精繪）…")
            g = torch.Generator(device="cpu").manual_seed(int(seeds[i]))
            lats.append(pipe(prompt_embeds=pe, prompt_attention_mask=pm, output_type="latent",
                             generator=g, **SANA_KW).images)
    del embs
    pipe.transformer.to("cpu")
    torch.cuda.empty_cache()

    pipe.vae.to("cuda")
    vae = pipe.vae
    if hasattr(vae, "disable_tiling"):
        vae.disable_tiling()  # GPU 上只剩 VAE: 整張一次解碼 (峰值約 2.2 GB) 比切塊快一倍
    with torch.inference_mode():
        for i, lt in enumerate(lats):
            report_detail(f"【AI 運算】③ 解碼成 1024px 圖片第 {i + 1}/{n} 張…")
            z = lt.to(vae.dtype) / vae.config.scaling_factor
            try:
                img = vae.decode(z, return_dict=False)[0]
            except torch.OutOfMemoryError:
                torch.cuda.empty_cache()
                vae.enable_tiling()
                img = vae.decode(z, return_dict=False)[0]
            yield pipe.image_processor.postprocess(img, output_type="pil")[0]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--desc", default="")
    ap.add_argument("--style", default="scale", choices=list(STYLE_DIRECTORS))
    ap.add_argument("--engine", default="nano-banana", choices=list(cc.CLOUD_ENGINES))
    ap.add_argument("--count", type=int, default=1)
    ap.add_argument("--out", required=True)
    ap.add_argument("--name", default="ultra3d")
    ap.add_argument("--start-index", type=int, default=1)
    ap.add_argument("--for-3d", action="store_true", default=True)
    ap.add_argument("--photo-bg", action="store_true")
    ap.add_argument("--ref-image", default="")
    ap.add_argument("--restyle2d", action="store_true")
    ap.add_argument("--no-score", action="store_true")
    a = ap.parse_args()

    t0 = time.time()
    for_3d = not a.photo_bg
    eng = cc.CLOUD_ENGINES[a.engine]
    st_info = STYLE_DIRECTORS[a.style]

    report_step(1, 4, f"準備精繪引擎（{eng['name']}）")
    has_ref = bool(a.ref_image and os.path.isfile(a.ref_image))
    if not eng.get("supports_ref", True) and has_ref:
        report_detail(f"【提示】{eng['name']} 僅使用文字描述（要搭配參考圖立體化重繪請選 Antigravity Nano Banana）")
        has_ref = False

    desc_for_prompt = (a.desc or "").strip()
    translated = False
    # FLUX 與本機 Sana Sprint 對英文理解最精準: 若有中文描述，自動用本機離線翻譯轉成英文
    if a.engine in ("flux-hf", "sana-local") and any("\u4e00" <= ch <= "\u9fff" for ch in desc_for_prompt):
        try:
            import chibi_gen
            report_detail("【AI 運算】將中文描述翻成精準英文提示詞…")
            desc_for_prompt = chibi_gen.translate(desc_for_prompt)
            translated = True
        except Exception:
            pass

    report_step(2, 4, f"組裝超精緻 3D 攝影提示詞（{st_info['name']}）")
    full_prompt = build_studio_prompt(desc_for_prompt, a.style, for_3d=for_3d,
                                      restyle_2d=bool(a.restyle2d), has_ref=has_ref)
    report_detail(f"【提示詞】風格：{st_info['name']} · {'純白無遮擋（適合轉 3D）' if for_3d else '商業展示台背景'}")

    # 若在 venv 且沒關評分，準備 u2netp 輕量去背評分 session
    score_fn, session = None, None
    if not a.no_score:
        try:
            import chibi_gen
            sys.path.insert(0, cc.IMG_CORE)
            import models
            session = models.download_rembg(report=report_detail, name="u2netp")
            score_fn = chibi_gen.score_image
        except Exception:
            score_fn = None

    api_key = (_read_gemini_key() if eng["provider"] == "gemini"
               else _read_meta_key() if eng["provider"] == "meta" else "")
    hf_token = _read_hf_token() if eng["provider"] == "hf" else ""
    local_pipe, local_cuda, local_staged = (None, False, False)
    if eng["provider"] == "local":
        local_pipe, local_cuda, local_staged = _load_local_sana_pipe(eng["model_id"])

    os.makedirs(a.out, exist_ok=True)
    count = max(1, min(12, int(a.count)))
    mode_tag = "本機 GPU" if eng["provider"] == "local" else "雲端 AI"
    report_step(3, 4, f"{mode_tag} 繪製超精緻 3D 渲染圖（共 {count} 張）")

    out_images = []
    base_seed = random.randint(100000, 999999999)
    seeds = [base_seed + i * 7919 for i in range(count)]
    prompts_all = [full_prompt if i == 0 else f"{full_prompt} (Variation #{i + 1}, subtle pose/detail variation)"
                   for i in range(count)]
    staged_iter = _sana_staged(local_pipe, prompts_all, seeds) if local_staged else None
    for i in range(count):
        idx = a.start_index + i
        seed = seeds[i]
        p_now = prompts_all[i]
        img_path = os.path.join(a.out, f"{a.name}_{idx}.png")
        if staged_iter is not None:
            next(staged_iter).save(img_path, format="PNG")
        elif eng["provider"] == "local":
            import torch
            report_detail(f"【AI 運算】本機 Sana Sprint 1024px 正在繪製第 {i + 1}/{count} 張（2 步極速精繪）…")
            gen = torch.Generator(device="cpu").manual_seed(int(seed))
            with torch.inference_mode():
                im = local_pipe(prompt=p_now, generator=gen, **SANA_KW).images[0]
            im.save(img_path, format="PNG")
        elif eng["provider"] == "antigravity":
            report_detail(f"【雲端運算】正在繪製第 {i + 1}/{count} 張超精緻 3D 圖（{eng['name']}，通常 5～15 秒）…")
            _call_antigravity_image(p_now, img_path, ref_image=a.ref_image if has_ref else None)
        elif eng["provider"] == "gemini":
            report_detail(f"【雲端運算】正在繪製第 {i + 1}/{count} 張超精緻 3D 圖（{eng['name']}，通常 5～15 秒）…")
            raw = _call_gemini_image(eng["model_id"], p_now, api_key, ref_image=a.ref_image if has_ref else None)
            _save_as_png(raw, img_path)
        elif eng["provider"] == "meta":
            report_detail(f"【雲端運算】正在繪製第 {i + 1}/{count} 張超精緻 3D 圖（Muse Image 2，通常 5～20 秒）…")
            raw = _call_muse_image(eng["model_id"], p_now, api_key, ref_image=a.ref_image if has_ref else None)
            _save_as_png(raw, img_path)
        else:
            report_detail(f"【雲端運算】正在繪製第 {i + 1}/{count} 張超精緻 3D 圖（{eng['name']}，通常 5～15 秒）…")
            raw = _call_hf_flux(p_now, hf_token, seed=seed)
            _save_as_png(raw, img_path)

        # 儲存提示詞紀錄，讓作品匯出 zip 完整保留
        meta_path = os.path.join(a.out, f"{a.name}_prompt_{idx}.json")
        with open(meta_path, "w", encoding="utf-8") as f:
            json.dump({"desc": a.desc, "prompt": p_now, "style": a.style, "engine": a.engine,
                       "model_id": eng["model_id"], "for_3d": for_3d, "restyle2d": bool(a.restyle2d)},
                      f, ensure_ascii=False, indent=2)

        im_info = {"path": img_path, "seed": seed, "index": idx}
        if has_ref:
            im_info["from"] = a.ref_image
        if score_fn is not None:
            try:
                from PIL import Image
                report_detail(f"【計算】評估第 {i + 1} 張圖轉 3D 的適合度…")
                sc, notes = score_fn(Image.open(img_path).convert("RGB"), session)
                im_info.update(score=sc, notes=notes)
            except Exception:
                pass
        out_images.append(im_info)
        report_image(im_info)

    if local_pipe is not None:
        import torch
        del local_pipe
        if local_cuda:
            torch.cuda.empty_cache()

    report_step(4, 4, "超精緻 3D 圖繪製完成")
    sec = round(time.time() - t0, 2)
    report_result({
        "prompt": full_prompt,
        "negative": "",
        "model": a.engine,
        "steps": 2 if eng["provider"] == "local" else 1,
        "size": 1024,
        "seed": base_seed,
        "device": ("gpu" if local_cuda else "cpu") if eng["provider"] == "local" else "cloud",
        "sec": sec,
        "translated": translated,
        "images": out_images,
    })


if __name__ == "__main__":
    try:
        main()
    except CloudGenError as e:
        print(str(e), file=sys.stderr, flush=True)
        sys.exit(1)
