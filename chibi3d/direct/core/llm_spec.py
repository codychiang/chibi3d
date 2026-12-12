"""
用本地小型語言模型 (Qwen2.5-1.5B-Instruct, Apache 2.0, 免費、離線) 把自然語言描述轉成角色規格。
在 venv 裡常駐執行 (模型只載入一次):

  stdin  一行 JSON: {"id": "...", "text": "一個愛睡覺的小女巫，抱著她的黑貓"}
  stdout READY / DETAIL 訊息 / RESULT {"id":..., "llm": {...LLM 給的欄位...}, "raw": "...", "sec": 1.2}

也可以單獨測試: python llm_spec.py --test "描述1" "描述2"
第一次執行會下載模型 (約 3 GB) 到 venv 的 models\\huggingface。
"""
import json
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import spec as SP  # noqa: E402

MODEL = "Qwen/Qwen2.5-1.5B-Instruct"

# 給模型的扁平欄位 -> spec 路徑
FIELDS = {
    "subject": "subject", "kind": "kind", "skin": "skin", "hair_style": "hair.style", "hair_color": "hair.color",
    "ears": "ears", "tail": "tail", "horn": "horn", "muzzle": "muzzle", "eyes": "face.eyes", "mouth": "face.mouth",
    "blush": "face.blush", "eye_color": "face.eye_color", "outfit": "outfit.type", "outfit_color": "outfit.color",
    "accent_color": "outfit.accent", "pattern": "outfit.pattern", "hat": "hat.type", "hat_color": "hat.color",
    "hold": "hold.type", "hold_color": "hold.color", "extras": "extras", "pose": "pose", "legs": "legs",
    "shoes_color": "shoes", "form": "form", "build": "build", "head_shape": "head_shape",
}
COLOR_FIELDS = {"skin", "hair_color", "eye_color", "outfit_color", "accent_color", "hat_color", "hold_color", "shoes_color"}


def system_prompt():
    lines = ["你是 Q 版 3D 公仔設計助理。把使用者的中文描述轉成 JSON，只輸出 JSON，不要解釋。",
             "只填描述裡有提到或可以合理推論的欄位，沒提到的就不要寫。值只能從下面的選項挑（用英文代號）。",
             "subject: 角色名稱（中文，2～4 字，例如 女孩、小魔女、柴犬、海盜）",
             "kind: human（人物）| animal（動物）"]
    for f, path in FIELDS.items():
        if path in SP.OPTIONS and f not in ("kind",):
            opts = " | ".join(f"{k}（{z}）" for k, z in SP.OPTIONS[path])
            lines.append(f"{f}: {opts}" + ("  ← 清單，可以多個" if f == "extras" else ""))
    names = "、".join(z for z, _ in SP.COLORS if z != "膚")
    lines.append(f"顏色欄位（{', '.join(sorted(COLOR_FIELDS))}）用中文顏色名：{names}")
    lines.append("blush: true | false")
    lines.append("提示：抱著東西用 pose=hug；拿著 / 舉著東西填 hold；動物角色 kind=animal 並填 ears / tail；"
                 "動物的身形填 form（坐著=sit、四腳走路=quad、鳥=bird、魚=fish、蛇=snake、一團=round）；"
                 "胖瘦高矮填 build；女巫、巫師戴 wizard 帽；表情要對應 eyes / mouth（愛睡覺=sleepy、生氣=angry、開心=happy、哭=cry）。")
    return "\n".join(lines)


EXAMPLES = [
    ("一個愛睡覺的小女巫，抱著她的黑貓布偶",
     {"subject": "小魔女", "kind": "human", "hair_style": "long", "eyes": "sleepy", "mouth": "smile", "outfit": "dress",
      "outfit_color": "黑", "hat": "wizard", "hat_color": "黑", "hold": "plush", "hold_color": "黑", "pose": "hug"}),
    ("穿黃色雨衣撐著傘的柴犬",
     {"subject": "柴犬", "kind": "animal", "form": "biped", "ears": "fox", "tail": "puff", "muzzle": "round", "skin": "橘",
      "outfit": "hoodie", "outfit_color": "黃", "hold": "umbrella", "pose": "stand"}),
    ("很兇的海盜船長，戴著眼罩，手拿一把劍",
     {"subject": "海盜", "kind": "human", "eyes": "angry", "mouth": "flat", "hat": "pirate", "hat_color": "黑",
      "hold": "sword", "extras": ["eyepatch"], "outfit": "plain", "pose": "hips"}),
    ("喜歡吃甜點的粉紅頭髮小公主，開心地揮手",
     {"subject": "公主", "kind": "human", "hair_style": "twin_tails", "hair_color": "粉紅", "eyes": "happy",
      "mouth": "open", "outfit": "dress", "hat": "crown", "hold": "cake", "pose": "wave", "blush": True}),
    ("戴著耳機、穿藍色條紋連帽衣的酷男孩",
     {"subject": "男孩", "kind": "human", "hair_style": "spiky", "mouth": "flat", "outfit": "hoodie",
      "outfit_color": "藍", "pattern": "stripes", "pose": "hips"}),
    ("一隻胖胖的橘貓乖乖坐著",
     {"subject": "貓咪", "kind": "animal", "form": "sit", "build": "chubby", "ears": "cat", "tail": "cat", "skin": "橘",
      "eyes": "happy"}),
    ("背著小翅膀的天使兔兔，拿著星星魔杖",
     {"subject": "兔子", "kind": "animal", "ears": "bunny", "tail": "puff", "skin": "白", "extras": ["wings_angel"],
      "hold": "wand", "eyes": "sparkle", "pose": "wave"}),
]


# ---------------------------------------------------------------- LLM 輸出 -> spec 欄位
_REV = {path: {z: k for k, z in opts} for path, opts in SP.OPTIONS.items()}


def _color(v):
    if not isinstance(v, str):
        return None
    v = v.strip()
    if SP.hex_ok(v):
        return v.upper()
    v = v.replace("色", "").replace("的", "")
    for w, h in SP.COLOR_WORDS:
        if w == v or v.endswith(w):
            return h
    return None


def _option(path, v):
    if not isinstance(v, str):
        return None
    v = v.strip()
    keys = [k for k, _ in SP.OPTIONS[path]]
    if v in keys:
        return v
    if v in _REV[path]:
        return _REV[path][v]
    low = v.lower().replace(" ", "_").replace("-", "_")
    if low in keys:
        return low
    for z, k in _REV[path].items():  # 中文名的部分比對, 例如「巫師的帽子」
        if z in v or v in z:
            return k
    return None


def to_paths(d):
    """LLM 的扁平 JSON -> {spec 路徑: 值}, 不合法的值丟掉"""
    out = {}
    if not isinstance(d, dict):
        return out
    for f, v in d.items():
        path = FIELDS.get(f)
        if not path or v in (None, "", []):
            continue
        if f in COLOR_FIELDS:
            c = _color(v)
            if c:
                out[path] = c
        elif f == "subject":
            if isinstance(v, str) and 0 < len(v.strip()) <= 8:
                out[path] = v.strip()
        elif f == "blush":
            out[path] = bool(v) if not isinstance(v, str) else v.lower() in ("true", "yes", "是", "有")
        elif f == "extras":
            vs = v if isinstance(v, list) else [v]
            ex = [e for e in (_option("extras", x) for x in vs) if e]
            if ex:
                out[path] = list(dict.fromkeys(ex))
        elif path in SP.OPTIONS:
            o = _option(path, v)
            if o:
                out[path] = o
    return out


def extract_json(text):
    """抓出輸出裡第一個完整的 {...}"""
    s = text.find("{")
    while s >= 0:
        depth = 0
        for i in range(s, len(text)):
            if text[i] == "{":
                depth += 1
            elif text[i] == "}":
                depth -= 1
                if depth == 0:
                    chunk = text[s:i + 1]
                    try:
                        return json.loads(chunk)
                    except ValueError:
                        try:  # 常見的小錯: 單引號、True/False、結尾逗號
                            fixed = re.sub(r",\s*}", "}", chunk.replace("'", '"').replace("True", "true")
                                           .replace("False", "false"))
                            return json.loads(fixed)
                        except ValueError:
                            break
        s = text.find("{", s + 1)
    return None


# ---------------------------------------------------------------- 模型
class LLM:
    def __init__(self, log=print):
        self.log = log
        import torch
        from huggingface_hub import snapshot_download
        from transformers import AutoModelForCausalLM, AutoTokenizer
        try:
            path = snapshot_download(MODEL, local_files_only=True)
        except Exception:
            log(f"DETAIL 第一次使用：下載語言模型 {MODEL}（約 3 GB）…")
            path = snapshot_download(MODEL, allow_patterns=["*.json", "*.safetensors", "*.txt"])
        log("DETAIL 載入語言模型…")
        t0 = time.time()
        self.cuda = torch.cuda.is_available()
        self.tok = AutoTokenizer.from_pretrained(path)
        self.model = AutoModelForCausalLM.from_pretrained(
            path, dtype=torch.float16 if self.cuda else torch.float32).to("cuda" if self.cuda else "cpu").eval()
        self.torch = torch
        self.sys = system_prompt()
        log(f"DETAIL 語言模型就緒（{'GPU' if self.cuda else 'CPU'}，{time.time() - t0:.0f} 秒）")

    def ask(self, text):
        msgs = [{"role": "system", "content": self.sys}]
        for q, a in EXAMPLES:
            msgs += [{"role": "user", "content": q}, {"role": "assistant", "content": json.dumps(a, ensure_ascii=False)}]
        msgs.append({"role": "user", "content": text})
        prompt = self.tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True)
        ids = self.tok(prompt, return_tensors="pt").to(self.model.device)
        with self.torch.no_grad():
            out = self.model.generate(**ids, max_new_tokens=320, do_sample=False, repetition_penalty=1.05,
                                      pad_token_id=self.tok.eos_token_id)
        return self.tok.decode(out[0][ids["input_ids"].shape[1]:], skip_special_tokens=True)


def serve():
    llm = LLM(lambda s: print(s, flush=True))
    print("READY", flush=True)
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
            t0 = time.time()
            raw = llm.ask(req.get("text", ""))
            d = extract_json(raw)
            print("RESULT " + json.dumps({"id": req.get("id"), "llm": to_paths(d), "raw": raw,
                                          "sec": round(time.time() - t0, 2)}, ensure_ascii=False), flush=True)
        except Exception as e:
            print("RESULT " + json.dumps({"id": None, "error": f"{type(e).__name__}: {e}"}, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stdin.reconfigure(encoding="utf-8")
    if len(sys.argv) > 2 and sys.argv[1] == "--test":
        llm = LLM()
        for t in sys.argv[2:]:
            t0 = time.time()
            raw = llm.ask(t)
            paths = to_paths(extract_json(raw))
            spec = SP.merge_llm(t, paths, seed=1)
            print(f"\n{t}  ({time.time() - t0:.1f}s)\n  LLM: {raw.strip()}\n  -> {SP.describe(spec)}")
    else:
        serve()
