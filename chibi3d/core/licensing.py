"""
授權中心: 每個 AI 模型 / 元件的授權、能不能商用、地區限制、必須附上的標示。只用標準函式庫。

  - 介面「關於 / 授權」顯示這份清單; 開啟「商用模式」時, 不符合條件的模型不能選。
  - 每個作品資料夾寫一份 CREDITS.txt: 這個作品實際用到哪些元件、各自要求的標示 (匯出作品包時一起帶走)。

注意: 這裡是條款重點整理, 方便使用者判斷, 不是法律意見; 正式商用前請閱讀原始授權全文 (url)。
"""
import os
import time

# commercial: yes = 可以商用 / cond = 有條件可以商用 (看 conditions) / no = 不可商用
COMPONENTS = {
    "sd-turbo": {
        "name": "SD Turbo (stabilityai/sd-turbo)", "license": "Stability AI Community License",
        "url": "https://stability.ai/community-license-agreement", "commercial": "cond",
        "conditions": ["個人或公司年營收低於 100 萬美元才可免費商用，超過要買企業授權",
                       "商用前要到 Stability AI 網站登記（免費）",
                       "產品或說明頁要標示「Powered by Stability AI」"],
        "credit": "Powered by Stability AI — SD Turbo, Stability AI Community License",
    },
    "sdxl-turbo": {
        "name": "SDXL Turbo (stabilityai/sdxl-turbo)", "license": "Stability AI Community License",
        "url": "https://stability.ai/community-license-agreement", "commercial": "cond",
        "conditions": ["個人或公司年營收低於 100 萬美元才可免費商用，超過要買企業授權",
                       "商用前要到 Stability AI 網站登記（免費）",
                       "產品或說明頁要標示「Powered by Stability AI」"],
        "credit": "Powered by Stability AI — SDXL Turbo, Stability AI Community License; "
                  "SDXL VAE fp16 fix (madebyollin), MIT License",
    },
    "dreamshaper-8": {
        "name": "DreamShaper 8 (Lykon/dreamshaper-8)", "license": "CreativeML OpenRAIL-M",
        "url": "https://huggingface.co/spaces/CompVis/stable-diffusion-license", "commercial": "yes",
        "conditions": ["可以商用；生成的圖歸使用者",
                       "不得用於授權附件 A 列出的用途（違法、傷害、冒充他人等），並要把這些限制告知你的使用者"],
        "credit": "DreamShaper 8 by Lykon, CreativeML OpenRAIL-M License",
    },
    "translate": {
        "name": "opus-mt-zh-en (Helsinki-NLP)", "license": "CC-BY 4.0",
        "url": "https://creativecommons.org/licenses/by/4.0/", "commercial": "yes",
        "conditions": ["可以商用，要標示來源"],
        "credit": "Translation: Helsinki-NLP opus-mt-zh-en, CC-BY 4.0",
    },
    "hunyuan": {
        "name": "Tencent Hunyuan 3D 2.0 (tencent/Hunyuan3D-2, Hunyuan3D-2mini)",
        "license": "Tencent Hunyuan 3D 2.0 Community License", "url": "https://huggingface.co/tencent/Hunyuan3D-2",
        "commercial": "cond",
        "conditions": ["不適用於歐盟、英國、韓國：在這些地區不能使用，產出的模型也不能在這些地區使用",
                       "產品月活躍用戶超過 100 萬，要另外向騰訊申請授權",
                       "散布時要附上授權全文和聲明「Tencent Hunyuan 3D 2.0 is licensed under the Tencent Hunyuan 3D 2.0 "
                       "Community License Agreement, Copyright © 2025 Tencent. All Rights Reserved.」",
                       "要遵守騰訊的可接受使用政策（AUP）"],
        "credit": "Tencent Hunyuan 3D 2.0 is licensed under the Tencent Hunyuan 3D 2.0 Community License Agreement, "
                  "Copyright © 2025 Tencent. All Rights Reserved.",
        "blocked_regions": ["EU", "UK", "KR"],
    },
    "triposr": {
        "name": "TripoSR (stabilityai/TripoSR)", "license": "MIT", "url": "https://github.com/VAST-AI-Research/TripoSR",
        "commercial": "yes", "conditions": ["可以商用，保留著作權聲明"],
        "credit": "TripoSR, Copyright (c) 2024 Tripo AI & Stability AI, MIT License",
    },
    "direct3d": {
        "name": "Direct3D-V3（雲端形狀，Hugging Face Space：wushuang98/Direct3D-V3）＋混元 3D 貼圖（本機）",
        "license": "MIT（形狀）／Tencent Hunyuan 3D 2.0 Community License（貼圖）",
        "url": "https://github.com/DreamTechAI/Direct3D-V3", "commercial": "cond",
        "conditions": ["形狀在作者架設的 Hugging Face Space 執行：概念圖會匿名上傳，要遵守 Hugging Face 的服務條款",
                       "顏色用混元 3D 貼圖：不適用於歐盟、英國、韓國；其他條件同混元 3D",
                       "網站不能用時，形狀會改由本機的混元 3D 產生"],
        "credit": "Direct3D-V3, MIT License (run on Hugging Face Spaces). Texture (and shape when the Space is unavailable): "
                  "Tencent Hunyuan 3D 2.0 is licensed under the Tencent Hunyuan 3D 2.0 Community License Agreement, "
                  "Copyright © 2025 Tencent. All Rights Reserved.",
        "blocked_regions": ["EU", "UK", "KR"],
    },
    "trellis": {
        "name": "TRELLIS（Microsoft，Hugging Face 雲端 Space：trellis-community/TRELLIS）", "license": "MIT",
        "url": "https://github.com/microsoft/TRELLIS", "commercial": "yes",
        "conditions": ["可以商用，保留著作權聲明",
                       "在 Hugging Face 的雲端執行：概念圖會上傳到 Hugging Face，要遵守 Hugging Face 的服務條款",
                       "免費額度有限；用自己的 HF token 會算在自己的帳號額度"],
        "credit": "TRELLIS, Copyright (c) Microsoft Corporation, MIT License (run on Hugging Face Spaces)",
    },
    "rembg": {
        "name": "rembg + U²-Net（去背）", "license": "MIT / Apache 2.0", "url": "https://github.com/danielgatis/rembg",
        "commercial": "yes", "conditions": ["可以商用，保留著作權聲明"],
        "credit": "Background removal: rembg (MIT), U2-Net (Apache 2.0)",
    },
    "threejs": {
        "name": "Three.js（介面 3D 預覽）", "license": "MIT", "url": "https://threejs.org/",
        "commercial": "yes", "conditions": ["可以商用，保留著作權聲明"], "credit": "Three.js, MIT License",
    },
    "antigravity": {
        "name": "Google Antigravity（內建 Nano Banana 雲端生圖）",
        "license": "Google Antigravity Terms of Service",
        "url": "https://antigravity.google/", "commercial": "yes",
        "conditions": ["透過使用者登入之本機 Antigravity 服務呼叫內建 Nano Banana 產生概念圖",
                       "遵守 Google Antigravity 服務條款與生成式 AI 使用規範"],
        "credit": "Concept image generated via Google Antigravity (Nano Banana)",
    },
    "nano-banana": {
        "name": "Nano Banana — Google Gemini 2.5 Flash Image（雲端生圖）",
        "license": "Google APIs / Gemini API Terms of Service",
        "url": "https://ai.google.dev/gemini-api/terms", "commercial": "yes",
        "conditions": ["透過使用者自己的 Google AI Studio API Key 在 Google 雲端執行，描述與參考圖會傳送至 Google API",
                       "遵守 Google Gemini API 服務條款與生成式 AI 禁止用途政策"],
        "credit": "Concept image generated with Google Gemini 2.5 Flash Image (Nano Banana)",
    },
    "nano-banana-pro": {
        "name": "Nano Banana Pro — Google Gemini 3 Pro Image（雲端生圖）",
        "license": "Google APIs / Gemini API Terms of Service",
        "url": "https://ai.google.dev/gemini-api/terms", "commercial": "yes",
        "conditions": ["透過使用者自己的 Google AI Studio API Key 在 Google 雲端執行，描述與參考圖會傳送至 Google API",
                       "遵守 Google Gemini API 服務條款與生成式 AI 禁止用途政策"],
        "credit": "Concept image generated with Google Gemini 3 Pro Image (Nano Banana Pro)",
    },
    "muse-image-2": {
        "name": "Muse Image 2 — Meta（雲端生圖）",
        "license": "Meta Model API Terms of Service / Acceptable Use Policy",
        "url": "https://dev.meta.ai/legal/terms-of-service", "commercial": "cond",
        "conditions": ["透過使用者自己的 Meta Model API 金鑰在 Meta 雲端執行，描述與參考圖會傳送至 Meta（官方說明為零資料保留）",
                       "遵守 Meta 內容政策：不能產生名人、政治人物、大型片商的知名角色等",
                       "產出圖片的商用權利以 Meta Model API 服務條款為準，販售前請閱讀條款"],
        "credit": "Concept image generated with Meta Muse Image 2",
    },
    "flux-hf": {
        "name": "FLUX.1 [schnell]（Black Forest Labs，Hugging Face 雲端推論）",
        "license": "Apache-2.0", "url": "https://huggingface.co/black-forest-labs/FLUX.1-schnell",
        "commercial": "yes",
        "conditions": ["Apache 2.0 授權，產出圖片可商用",
                       "透過 Hugging Face Inference Router 雲端執行，算在自己的 HF token 額度"],
        "credit": "FLUX.1 [schnell] by Black Forest Labs, Apache-2.0 License",
    },
    "sana-local": {
        "name": "NVIDIA Sana Sprint 1.6B 1024px（本機高解析精繪）",
        "license": "Apache-2.0 / Gemma Terms of Use",
        "url": "https://huggingface.co/Efficient-Large-Model/Sana_Sprint_1.6B_1024px_diffusers",
        "commercial": "yes",
        "conditions": ["Sana Sprint 主模型採 Apache 2.0 授權（100% 本機離線執行，圖片不上傳雲端）",
                       "內建文字編碼器採用 Google Gemma 2，須遵守 Gemma Terms of Use 之禁止有害用途規範"],
        "credit": "Sana Sprint 1.6B by NVIDIA (Apache-2.0 License; text encoder under Gemma Terms of Use)",
    },
}

REGIONS = {"TW": "台灣", "US": "美國", "JP": "日本", "CN": "中國大陸", "HK": "香港", "OTHER": "其他地區",
           "EU": "歐盟", "UK": "英國", "KR": "韓國"}
PRESET_COMPONENT = {"direct3d": "direct3d", "flagship": "hunyuan", "fine": "hunyuan", "ultra": "hunyuan", "standard": "hunyuan", "preview": "hunyuan", "triposr": "triposr", "trellis": "trellis"}
COMMERCIAL_LABEL = {"yes": "可商用", "cond": "有條件可商用", "no": "不可商用"}


def allowed(key, region, commercial_mode):
    """(能不能用, 原因)。地區限制不論是否商用都要遵守; 商用模式下不可商用的元件也不能用"""
    c = COMPONENTS.get(key)
    if not c:
        return True, ""
    if region in c.get("blocked_regions", []):
        return False, f"授權不適用於{REGIONS.get(region, region)}"
    if commercial_mode and c["commercial"] == "no":
        return False, "不可商用"
    return True, ""


def summary(region, commercial_mode):
    """給介面的授權清單"""
    out = []
    for k, c in COMPONENTS.items():
        ok, why = allowed(k, region, commercial_mode)
        out.append({"key": k, "name": c["name"], "license": c["license"], "url": c["url"],
                    "commercial": c["commercial"], "label": COMMERCIAL_LABEL[c["commercial"]],
                    "conditions": c["conditions"], "ok": ok, "why": why})
    return out


def used_components(gen=None, preset3d=None):
    keys = ["threejs"]
    if gen:
        keys.insert(0, gen.get("model") or "sd-turbo")
        if gen.get("translated"):
            keys.insert(1, "translate")
    if preset3d:
        keys[-1:-1] = ["rembg", PRESET_COMPONENT.get(preset3d, "hunyuan")]
    return [k for k in dict.fromkeys(keys) if k in COMPONENTS]


def write_credits(folder, work, app_name, version):
    """作品資料夾裡的 CREDITS.txt: 用到的元件與必須附上的標示"""
    keys = used_components(work.get("gen"), work.get("preset3d"))
    lines = [f"{app_name} {version}", f"作品：{work.get('desc') or work.get('subject') or work.get('name')}",
             f"產生時間：{time.strftime('%Y-%m-%d %H:%M', time.localtime(work.get('created') or time.time()))}", "",
             "本作品使用了下列 AI 模型 / 元件。散布或販售成品前，請確認符合各授權條件：", ""]
    for k in keys:
        c = COMPONENTS[k]
        lines += [f"■ {c['name']}", f"  授權：{c['license']}（{COMMERCIAL_LABEL[c['commercial']]}）  {c['url']}"]
        lines += [f"  - {x}" for x in c["conditions"]]
        lines += [f"  標示：{c['credit']}", ""]
    lines += ["本檔案是條款重點整理，不是法律意見；正式商用前請閱讀各授權全文。"]
    path = os.path.join(folder, "CREDITS.txt")
    try:
        os.makedirs(folder, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
    except OSError:
        return None
    return path
