"""
文字 -> Q 版角色概念圖 (在 venv 裡執行; 環境變數由 chibi_common.worker_env 設定)。
產生的圖片再交給 imgTo3d 的 img2print.py 轉成 3D 列印模型。

  <venv>\\Scripts\\python.exe chibi_gen.py --desc "穿著紅色盔甲的貓咪騎士" --out D:\\out --count 4
  <venv>\\Scripts\\python.exe chibi_gen.py --prompt "a cat knight in red armor" --model sdxl-turbo --steps 4

進度用 core/worker.py 的函式回報 (主程式用 run_worker 執行本程式, 拿回 report_result 的結果):
  report_step(i, 4, 說明)  1 環境偵測 / 2 準備提示詞 / 3 載入生圖模型 / 4 產生圖片
  report_detail(文字)      正在做的事 (【下載】【載入】【AI 運算】【計算】)
  report_image(資訊)       每張圖完成時: {"path", "seed", "index", "score", "notes", "from"}
  report_result(結果)      全部完成; 心跳 (CPU / GPU) 由 img2print.start_heartbeat 自動送
"""
import argparse
import fnmatch
import json
import os
import sys
import time

os.environ.setdefault("TRANSFORMERS_VERBOSITY", "error")  # 不要把套件的建議 / 載入進度條寫進日誌
os.environ.setdefault("DIFFUSERS_VERBOSITY", "error")

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import chibi_common as cc  # noqa: E402
import prompts  # noqa: E402
from worker import report_detail, report_image, report_result, report_step  # noqa: E402

sys.path.insert(0, cc.IMG_CORE)
import models  # noqa: E402  imgTo3d/core/models.py: DownloadWatch (下載進度)


def say(msg):
    """一般輸出 (寫進執行日誌)"""
    print(msg, flush=True)


detail = report_detail


def step(i, msg):
    report_step(i, 4, msg)


# ---------------------------------------------------------------- 下載 (只下載需要的檔案)
def ensure_repo(repo, allow, ignore=(), label="模型"):
    """確認 repo 裡符合 allow (且不符合 ignore) 的檔案都在本機, 缺的先下載並回報進度。回傳本機資料夾。"""
    from huggingface_hub import HfApi, snapshot_download

    def wanted(name):
        return any(fnmatch.fnmatch(name, p) for p in allow) and not any(fnmatch.fnmatch(name, p) for p in ignore)

    hub = models._hub_dir()
    repo_dir = os.path.join(hub, "models--" + repo.replace("/", "--"))
    # 已完整檢查過一次的模型: 直接用本機那份, 不必每次生圖都先連網查一遍 (省好幾秒)
    import hashlib
    tag = hashlib.md5(repr((sorted(allow), sorted(ignore))).encode("utf-8")).hexdigest()[:10]
    marker = os.path.join(repo_dir, f".chibi3d_ok_{tag}")
    try:
        with open(marker, encoding="utf-8") as f:
            done_path = f.read().strip()
        if done_path and os.path.isdir(done_path):
            return done_path
    except OSError:
        pass

    def _mark(path):
        try:
            with open(marker, "w", encoding="utf-8") as f:
                f.write(path)
        except OSError:
            pass
        return path

    try:
        info = HfApi().model_info(repo, files_metadata=True)
    except Exception:  # 離線: 用本機已有的
        detail(f"【載入】{label}：無法連網，使用本機已下載的版本")
        return snapshot_download(repo, allow_patterns=list(allow), ignore_patterns=list(ignore) or None,
                                 local_files_only=True)
    snap = os.path.join(repo_dir, "snapshots", info.sha or "")
    need = 0
    for s in info.siblings or []:
        if not wanted(s.rfilename):
            continue
        p = os.path.join(snap, *s.rfilename.split("/"))
        if not (os.path.isfile(p) and (s.size is None or os.path.getsize(p) == s.size)):
            need += s.size or 0
    if need:
        detail(f"【下載】{label}：準備下載，共 {models._gb(need)}（只有第一次需要）")
        xet_dir = os.path.join(os.path.dirname(hub), "xet")
        with models.DownloadWatch(label, [repo_dir, xet_dir], total=need, report=detail):
            path = snapshot_download(repo, allow_patterns=list(allow), ignore_patterns=list(ignore) or None)
        detail(f"【下載】{label}：下載完成")
        return _mark(path)
    return _mark(snapshot_download(repo, allow_patterns=list(allow), ignore_patterns=list(ignore) or None,
                                   local_files_only=True))


# ---------------------------------------------------------------- 中文描述 -> 英文
def translate(text):
    """中文描述翻成英文 (Helsinki-NLP/opus-mt-zh-en, 約 300 MB, 在 CPU 上幾秒)。
    整句翻 (分段翻的話「拿著小劍」會變成命令句 Take the little sword); 每行各翻一次。"""
    t = cc.TRANSLATE
    path = ensure_repo(t["repo"], t["allow"], label="翻譯模型")
    detail("【載入】翻譯模型…")
    import torch
    from transformers import MarianMTModel, MarianTokenizer
    tok = MarianTokenizer.from_pretrained(path)
    model = MarianMTModel.from_pretrained(path).eval()
    model.generation_config.max_length = None  # 只用 max_new_tokens
    out = []
    with torch.inference_mode():
        for line in prompts.strip_chibi_words(text).splitlines():
            line = line.strip(" ，,、。")
            if not line:
                continue
            if not prompts.has_cjk(line):
                out.append(line)
                continue
            detail(f"【AI 運算】翻譯：{line}")
            gen = model.generate(**tok([line], return_tensors="pt"), max_new_tokens=120, num_beams=4)
            en = prompts.one_character(tok.decode(gen[0], skip_special_tokens=True).strip())  # Pigs -> a pig
            out.append(prompts.glossary_fix(line, en))
    return ", ".join(out)


# ---------------------------------------------------------------- 生圖
def load_pipe(key, use_cuda, vram_gb):
    import torch
    from diffusers import AutoPipelineForText2Image, AutoencoderKL, DPMSolverMultistepScheduler
    from diffusers.utils import logging as dlog
    from transformers.utils import logging as tlog
    dlog.disable_progress_bar()
    tlog.disable_progress_bar()
    m = cc.T2I[key]
    path = ensure_repo(m["repo"], m["allow"], m["ignore"], label=m["name"])
    extra_paths = [ensure_repo(e["repo"], e["allow"], label="SDXL fp16 VAE") for e in m.get("extra", [])]
    dtype = torch.float16 if use_cuda else torch.float32
    detail(f"【載入】{m['name']}（{'GPU float16' if use_cuda else 'CPU float32'}）…")
    kw = dict(dtype=dtype, variant="fp16", use_safetensors=True)
    if key == "dreamshaper-8":
        kw.update(safety_checker=None, requires_safety_checker=False)
    if key == "sdxl-turbo" and use_cuda and extra_paths:  # 原版 SDXL VAE 在 float16 會算出全黑
        kw["vae"] = AutoencoderKL.from_pretrained(extra_paths[0], dtype=dtype)
    pipe = AutoPipelineForText2Image.from_pretrained(path, **kw)
    if key == "dreamshaper-8":
        pipe.scheduler = DPMSolverMultistepScheduler.from_config(pipe.scheduler.config, use_karras_sigmas=True)
    pipe.set_progress_bar_config(disable=True)
    offload = False
    if use_cuda:
        need = 9.0 if key == "sdxl-turbo" else 3.6  # 整個模型放上 GPU 大約要的顯存 (GB)
        if vram_gb < need:
            detail(f"【載入】顯存 {vram_gb:.1f} GB 不夠整個放進去，改成邊算邊搬（CPU offload）…")
            pipe.enable_model_cpu_offload()
            offload = True
        else:
            pipe.to("cuda")
    else:
        torch.set_num_threads(max(1, os.cpu_count() or 1))
    try:
        pipe.vae.enable_slicing()
    except Exception:
        pass
    return pipe, offload


# ---------------------------------------------------------------- 概念圖適合度 (適不適合轉 3D)
def score_image(img, session):
    """用去背模型找出主體, 依「單一主體、沒被裁切、大小適中、置中、像站立的角色」打分數 (0~100)。
    回傳 (分數, [扣分原因])。一鍵生成時挑分數最高的那張轉 3D。"""
    import numpy as np
    from rembg import remove
    from scipy import ndimage
    a = np.array(remove(img, session=session))[:, :, 3] > 128
    # 背景雜亂 (地上的草、乾草、花紋): 去背時容易把雜物一起切進 3D 模型。
    # 看主體外圍以外的背景有多少比例是明顯的邊緣 (實測: 乾淨背景 < 0.03, 花紋 ~0.2, 草地乾草 0.35~0.6)
    bg = ~ndimage.binary_dilation(a, iterations=12)
    gray = np.asarray(img.convert("L"), dtype=np.float32)
    busy = float(np.mean(np.hypot(ndimage.sobel(gray, 0), ndimage.sobel(gray, 1))[bg] > 40)) if bg.any() else 0.0
    h, w = a.shape
    notes, score = [], 100.0
    if a.sum() < 0.02 * h * w:
        return 0, ["找不到主體"]
    lab, n = ndimage.label(a)
    sizes = np.bincount(lab.ravel())[1:]
    main = sizes.max() / sizes.sum()
    if main < 0.9:
        score -= 35 * (1 - main) / 0.1 if main > 0.8 else 35
        notes.append("有好幾個分開的物體")
    m = lab == (np.argmax(sizes) + 1)
    ys, xs = np.where(m)
    edge = max(2, int(0.01 * min(h, w)))
    cut = [name for name, hit in (("上", ys.min() < edge), ("下", ys.max() >= h - edge),
                                  ("左", xs.min() < edge), ("右", xs.max() >= w - edge)) if hit]
    if cut:
        score -= 20 * len(cut)
        notes.append("主體碰到" + "、".join(cut) + "邊（可能被裁切）")
    area = m.mean()
    if area < 0.12:
        score -= 25
        notes.append("主體太小")
    elif area > 0.65:
        score -= 15
        notes.append("主體太大")
    cx = xs.mean() / w
    if abs(cx - 0.5) > 0.12:
        score -= 10
        notes.append("沒有置中")
    if busy > 0.1:
        score -= min(25, (busy - 0.1) * 60)
        notes.append("背景雜亂（去背時可能切到雜物）")
    ratio = (ys.max() - ys.min() + 1) / (xs.max() - xs.min() + 1)
    if not 0.9 <= ratio <= 2.4:
        score -= 15
        notes.append("不像站立的全身角色")
    return int(max(0, min(100, round(score)))), notes


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--desc", default="", help="角色描述 (中文會先翻成英文)")
    ap.add_argument("--prompt", default="", help="英文角色描述 (有給就不翻譯)")
    ap.add_argument("--style", default="toy", choices=list(prompts.STYLES))
    ap.add_argument("--head", default="auto", choices=list(prompts.HEADS), help="頭型; auto = 依動物種類")
    ap.add_argument("--no-printable", action="store_true", help="不加「列印友善」(粗手腳、姿勢緊湊)")
    ap.add_argument("--animal", default="natural", choices=list(prompts.ANIMAL_STYLES),
                    help="動物的姿態: natural = 真的動物 (四隻腳、斜前方), anthro = 擬人 (兩腳站立)")
    ap.add_argument("--model", default="sd-turbo", choices=list(cc.T2I))
    ap.add_argument("--steps", type=int, default=None)
    ap.add_argument("--size", type=int, default=512)
    ap.add_argument("--count", type=int, default=4)
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--start-index", type=int, default=1, help="圖片編號從幾號開始 (加產生更多張時用)")
    ap.add_argument("--name", default=None, help="檔名前綴")
    ap.add_argument("--out", required=True)
    ap.add_argument("--device", choices=["auto", "gpu", "cpu"], default="auto")
    ap.add_argument("--no-score", action="store_true", help="不評估概念圖適不適合轉 3D")
    ap.add_argument("--init-image", default=None, help="以這張圖為基礎變化 (img2img): 保留角色大致樣子, 改細節")
    ap.add_argument("--strength", type=float, default=0.55, help="變化程度 0.2 (幾乎不變) ~ 0.9 (大改)")
    a = ap.parse_args()
    m = cc.T2I[a.model]
    lo, hi, default = m["steps"]
    steps = max(lo, min(hi, a.steps or default))
    count = max(1, min(8, a.count))
    seed = a.seed if a.seed is not None else int(time.time() * 1000) % 2_000_000_000
    os.makedirs(a.out, exist_ok=True)
    t0 = time.time()

    step(1, "環境偵測")
    import torch
    cuda_ok = torch.cuda.is_available()
    use_cuda = cuda_ok and a.device != "cpu"
    if a.device == "gpu" and not cuda_ok:
        say("  找不到可用的 NVIDIA GPU，改用 CPU")
    vram_gb = torch.cuda.get_device_properties(0).total_memory / 2 ** 30 if use_cuda else 0
    say(f"  torch {torch.__version__} · {'GPU ' + torch.cuda.get_device_name(0) + f' ({vram_gb:.1f} GB)' if use_cuda else 'CPU'}")
    sys.path.insert(0, cc.IMG_CORE)
    from img2print import start_heartbeat
    start_heartbeat(use_cuda)

    step(2, "準備提示詞")
    subject = a.prompt.strip()
    translated = False
    if not subject:
        subject = a.desc.strip()
        if prompts.has_cjk(subject):
            subject = translate(subject)
            translated = True
            say(f"  翻譯：{a.desc} -> {subject}")
    if not subject:
        r = prompts.random_character(animal=a.animal)
        subject = r["en"]
        say(f"  沒有描述，隨機產生：{r['zh']}")
    printable = not a.no_printable
    parts = prompts.prompt_parts(subject, a.style, a.head, printable, a.animal)
    neg = prompts.negative_for(subject, printable, a.animal)
    name = a.name or prompts.slug(subject)

    step(3, f"載入生圖模型 {m['name']} ({'GPU' if use_cuda else 'CPU'})")
    pipe, offload = load_pipe(a.model, use_cuda, vram_gb)
    # CLIP 只讀前 75 個 token: 太長就從最不重要的段落拿掉 (畫質 -> 列印友善 -> 頭型 -> 風格 -> 臉型)
    tok = getattr(pipe, "tokenizer", None)
    limit = (tok.model_max_length - 2) if tok is not None else 75
    ntok = (lambda s: len(tok(s).input_ids) - 2) if tok is not None else (lambda s: 0)
    pos, dropped = prompts.fit_parts(parts, ntok, limit)
    tokens = ntok(pos)
    say(f"  提示詞（{tokens}/{limit} token）：{pos}")
    if dropped:
        say(f"  ⚠ 提示詞太長，省略了：{' / '.join(dropped)}")
    if tokens > limit:
        say("  ⚠ 角色描述本身就超過上限，後面的字會被模型忽略；請把描述寫短一點")
    if m["negative"] and tok is not None and ntok(neg) > limit:  # 反向提示詞: 截掉後面的通用項 (重要的在前面)
        neg = tok.decode(tok(neg).input_ids[1:limit + 1]).rsplit(",", 1)[0]
    init = None
    strength = max(0.2, min(0.9, a.strength))
    if a.init_image:  # img2img: 共用同一組模型, 不用重新載入
        from diffusers import AutoPipelineForImage2Image
        from PIL import Image
        pipe = AutoPipelineForImage2Image.from_pipe(pipe)
        pipe.set_progress_bar_config(disable=True)
        init = Image.open(a.init_image).convert("RGB").resize((a.size, a.size), Image.LANCZOS)
        steps = max(steps, int(1 / strength + 0.999))  # 實際跑的步數 = steps × strength, 至少要 1 步

    session = None
    if not a.no_score:
        detail("【載入】評分用的去背模型…")
        import prep3d  # 評分只要粗略輪廓: 用小型去背模型 (CPU 約 1 秒; 預設的 BRIA 要 45 秒以上)
        session = prep3d.mask_session(report=detail)

    run_steps = max(1, int(steps * strength)) if init is not None else steps
    step(4, f"以 {os.path.basename(a.init_image)} 為基礎變化 {count} 張 (變化程度 {strength:.2f})" if init is not None
         else f"產生 {count} 張概念圖 ({steps} 步, {a.size}×{a.size})")
    images = []
    for i in range(count):
        idx = a.start_index + i
        s = seed + i

        def cb(p, k, t, kw, i=i):
            detail(f"【AI 運算】第 {i + 1}/{count} 張：第 {k + 1}/{run_steps} 步")
            return kw

        kw = dict(prompt=pos, num_inference_steps=steps, guidance_scale=m["guidance"], width=a.size, height=a.size,
                  callback_on_step_end=cb)
        if m["negative"]:
            kw["negative_prompt"] = neg
        if init is not None:
            kw.update(image=init, strength=strength)
            kw.pop("width"), kw.pop("height")
        detail(f"【AI 運算】第 {i + 1}/{count} 張：開始")
        for attempt in range(2):
            try:
                img = pipe(generator=torch.Generator("cpu").manual_seed(s), **kw).images[0]
                break
            except torch.cuda.OutOfMemoryError:
                if attempt or offload:
                    raise
                detail("【載入】顯存不足，改成邊算邊搬（CPU offload）後重試…")
                pipe.to("cpu")
                torch.cuda.empty_cache()
                pipe.enable_model_cpu_offload()
                offload = True
        path = os.path.join(a.out, f"{name}_{idx}.png")
        img.save(path)
        im = {"path": path, "seed": s, "index": idx}
        if a.init_image:
            im["from"] = os.path.basename(a.init_image)
        if session is not None:
            detail(f"【計算】第 {i + 1}/{count} 張：評估適不適合轉 3D…")
            try:
                im["score"], im["notes"] = score_image(img, session)
            except Exception as e:  # 評分失敗不影響出圖
                say(f"  評分失敗：{e}")
        images.append(im)
        report_image(images[-1])

    info = {"desc": a.desc, "subject": subject, "prompt": pos, "negative": neg if m["negative"] else "",
            "model": a.model, "steps": steps, "size": a.size, "style": a.style, "head": a.head, "printable": printable, "animal": a.animal, "seed": seed,
            "tokens": tokens, "token_limit": limit, "dropped": dropped,
            "device": "gpu" if use_cuda else "cpu", "translated": translated, "images": images, "sec": round(time.time() - t0, 1)}
    with open(os.path.join(a.out, f"{name}_prompt_{a.start_index}.json"), "w", encoding="utf-8") as f:
        json.dump(info, f, ensure_ascii=False, indent=1)
    report_result(info)


if __name__ == "__main__":
    main()
