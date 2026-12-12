"""
Q 版角色的提示詞: 隨機角色產生器 + 把描述包成「Q 版公仔、白底、全身、正面」的提示詞。

只用標準函式庫: 介面 (系統 Python) 用它產生隨機角色, 生圖程式 (venv) 用它組出完整提示詞。
每個詞都是 (中文, 英文) 一組: 隨機產生的角色直接有英文, 不用翻譯模型。
"""
import random
import re

# ---------------------------------------------------------------- 隨機角色的詞庫
SUBJECTS = [
    ("貓咪", "cat"), ("柴犬", "shiba inu dog"), ("兔子", "bunny"), ("熊貓", "panda"), ("小熊", "teddy bear"),
    ("狐狸", "fox"), ("企鵝", "penguin"), ("小恐龍", "baby dinosaur"), ("倉鼠", "hamster"), ("貓頭鷹", "owl"),
    ("小龍", "baby dragon"), ("獨角獸", "unicorn"), ("水獺", "otter"), ("無尾熊", "koala"), ("小豬", "piglet"),
    ("青蛙", "frog"), ("刺蝟", "hedgehog"), ("小獅子", "lion cub"), ("海豹", "seal pup"), ("柯基", "corgi"),
    ("女孩", "girl"), ("男孩", "boy"), ("小巫師", "little wizard"), ("太空人", "astronaut"), ("忍者", "ninja"),
    ("騎士", "knight"), ("海盜", "pirate"), ("廚師", "chef"), ("機器人", "robot"), ("小精靈", "elf"),
    ("吸血鬼", "vampire"), ("美人魚", "mermaid"), ("小天使", "angel"), ("小惡魔", "little devil"),
    ("武士", "samurai"), ("偵探", "detective"), ("消防員", "firefighter"), ("魔法少女", "magical girl"),
]
OUTFITS = [
    ("盔甲", "armor"), ("連帽衣", "hoodie"), ("和服", "kimono"), ("巫師長袍", "wizard robe"),
    ("太空衣", "space suit"), ("廚師服", "chef uniform"), ("水手服", "sailor outfit"), ("吊帶褲", "overalls"),
    ("雨衣", "raincoat"), ("毛衣", "knitted sweater"), ("西裝", "suit and bow tie"), ("洋裝", "frilly dress"),
    ("忍者裝", "ninja outfit"), ("海盜外套", "pirate coat"), ("睡衣", "pajamas"), ("運動服", "tracksuit"),
    ("斗篷", "hooded cape"), ("恐龍裝", "dinosaur onesie"), ("偵探風衣", "trench coat"), ("圍裙", "apron"),
]
COLORS = [
    ("紅色", "red"), ("藍色", "blue"), ("綠色", "green"), ("黃色", "yellow"), ("粉紅色", "pink"),
    ("紫色", "purple"), ("橘色", "orange"), ("白色", "white"), ("黑色", "black"), ("天藍色", "sky blue"),
    ("薄荷綠", "mint green"), ("咖啡色", "brown"),
]
ACCESSORIES = [
    ("拿著小劍", "holding a small sword"), ("抱著蘋果", "holding an apple"), ("拿著魔杖", "holding a magic wand"),
    ("戴著皇冠", "wearing a crown"), ("戴著大眼鏡", "wearing big round glasses"), ("背著背包", "wearing a backpack"),
    ("拿著雨傘", "holding an umbrella"), ("抱著抱枕", "hugging a pillow"), ("戴著巫師帽", "wearing a wizard hat"),
    ("戴著草帽", "wearing a straw hat"), ("拿著冰淇淋", "holding an ice cream cone"), ("戴著圍巾", "wearing a scarf"),
    ("拿著平底鍋", "holding a frying pan"), ("抱著星星", "hugging a star"), ("戴著耳機", "wearing headphones"),
    ("拿著氣球", "holding a balloon"), ("戴著蝴蝶結", "wearing a big bow"), ("拿著書本", "holding a book"),
    ("拿著放大鏡", "holding a magnifying glass"), ("戴著貝雷帽", "wearing a beret"),
]
POSES = [
    ("開心地站著", "standing happily"), ("揮手打招呼", "waving hello"), ("比出勝利手勢", "making a peace sign"),
    ("雙手叉腰", "hands on hips"), ("微笑站好", "standing with a smile"), ("害羞地站著", "standing shyly"),
]

# 風格: (中文名, 加在提示詞裡的英文)
# 避免 "vinyl figure"、"pvc figure" 這類字: Turbo 模型會畫成商品照 (灰背景、底座、盒子上的字)
STYLES = {
    "toy": ("3D 卡通", "3d cartoon character render, smooth glossy shading, soft pastel colors, blender render"),
    "clay": ("黏土", "claymation character, soft clay texture, handmade look"),
    "anime": ("動漫", "anime chibi character, cel shading, clean line art"),
    "plush": ("絨毛娃娃", "plush toy character, soft felt fabric, stitched seams"),
}

# 固定加上的部分: Q 版比例 + 適合轉 3D (全身、正面、單一角色、白底、沒有場景)
CHIBI = ("chibi, super deformed, big head, small body, short stubby limbs, cute, full body, standing, "
         "centered, front view, single character, isolated on pure white background, no text")
QUALITY = "soft even lighting, high quality"
NEGATIVE = ("multiple characters, cropped, cut off, out of frame, text, watermark, logo, signature, scenery, "
            "background objects, pedestal, base, stand, box, floor shadow, frame, border, blurry, lowres, deformed, "
            "extra limbs, extra fingers, bad anatomy, ugly")
# 翻譯模型常翻錯的詞: 原文有、譯文卻沒出現時補在後面
GLOSSARY = SUBJECTS + OUTFITS + [("魔法少女", "magical girl"), ("太空衣", "space suit"), ("盔甲", "armor"),
                                  ("聖誕老人", "santa claus"), ("麋鹿", "reindeer"), ("南瓜", "pumpkin"), ("紅包", "red envelope"),
                                  ("舞獅", "lion dance"), ("旗袍", "qipao dress"), ("唐裝", "tang suit")]


# 主題包: 隨機角色時只從這些詞裡挑 (沒寫的部分用上面的全部詞庫)。節慶主題方便做季節商品
ANIMALS = SUBJECTS[:20]
THEMES = {
    "all": {"name": "全部隨機"},
    "animal": {"name": "可愛動物", "subjects": ANIMALS},
    "job": {"name": "職業", "subjects": [x for x in SUBJECTS if x[0] in (
        "太空人", "騎士", "廚師", "偵探", "消防員", "海盜", "忍者", "武士")],
            "outfits": [x for x in OUTFITS if x[0] in ("盔甲", "太空衣", "廚師服", "偵探風衣", "忍者裝", "海盜外套", "圍裙", "西裝")]},
    "fantasy": {"name": "奇幻", "subjects": [x for x in SUBJECTS if x[0] in (
        "小龍", "獨角獸", "小巫師", "小精靈", "吸血鬼", "美人魚", "小天使", "小惡魔", "魔法少女")],
                "outfits": [x for x in OUTFITS if x[0] in ("巫師長袍", "斗篷", "盔甲", "洋裝")]},
    "xmas": {"name": "聖誕節", "subjects": ANIMALS + [("女孩", "girl"), ("男孩", "boy")],
             "outfits": [("聖誕老人裝", "santa claus outfit"), ("麋鹿裝", "reindeer costume"), ("毛衣", "christmas sweater"),
                         ("聖誕精靈裝", "christmas elf costume")],
             "colors": [("紅色", "red"), ("綠色", "green"), ("白色", "white")],
             "accessories": [("戴著聖誕帽", "wearing a santa hat"), ("抱著禮物盒", "holding a gift box"),
                             ("拿著拐杖糖", "holding a candy cane"), ("戴著圍巾", "wearing a scarf"),
                             ("抱著薑餅人", "holding a gingerbread cookie")]},
    "halloween": {"name": "萬聖節", "subjects": ANIMALS + [("女孩", "girl"), ("吸血鬼", "vampire"), ("小巫師", "little wizard")],
                  "outfits": [("南瓜裝", "pumpkin costume"), ("巫婆斗篷", "witch cloak"), ("幽靈斗篷", "ghost sheet costume"),
                              ("骷髏裝", "skeleton costume"), ("蝙蝠裝", "bat costume")],
                  "colors": [("橘色", "orange"), ("黑色", "black"), ("紫色", "purple")],
                  "accessories": [("提著南瓜燈", "holding a jack-o-lantern"), ("拿著糖果籃", "holding a candy basket"),
                                  ("戴著尖尖巫師帽", "wearing a pointy witch hat"), ("拿著魔杖", "holding a magic wand")]},
    "newyear": {"name": "過年", "subjects": ANIMALS + [("女孩", "girl"), ("男孩", "boy"), ("小龍", "baby dragon")],
                "outfits": [("唐裝", "traditional chinese tang suit"), ("旗袍", "qipao dress"), ("舞獅裝", "lion dance costume")],
                "colors": [("紅色", "red"), ("金色", "gold")],
                "accessories": [("拿著紅包", "holding a red envelope"), ("抱著橘子", "holding a mandarin orange"),
                                ("拿著燈籠", "holding a red lantern"), ("雙手抱拳拜年", "making a new year greeting gesture")]},
}


def random_character(rng=None, theme="all"):
    """回傳 {"zh": 中文描述, "en": 英文描述}; theme: THEMES 的 key"""
    r = rng or random.Random()
    t = THEMES.get(theme) or THEMES["all"]
    sub, out, col, acc, pose = (r.choice(t.get("subjects", SUBJECTS)), r.choice(t.get("outfits", OUTFITS)),
                                r.choice(t.get("colors", COLORS)), r.choice(t.get("accessories", ACCESSORIES)),
                                r.choice(POSES))
    if acc[0][:1] in "拿抱提雙":  # 配件要用手: 姿勢就不要再用手 (不然「拿著劍 + 雙手叉腰」畫不出來)
        pose = r.choice([p for p in POSES if p[0] in ("開心地站著", "微笑站好", "害羞地站著")])
    zh = f"穿著{col[0]}{out[0]}的Q版{sub[0]}，{acc[0]}，{pose[0]}"
    art = "an" if sub[1][0] in "aeiou" else "a"
    en = f"{art} {sub[1]} wearing {col[1]} {out[1]}, {acc[1]}, {pose[1]}"
    return {"zh": zh, "en": en}


def has_cjk(text):
    return bool(re.search(r"[㐀-鿿豈-﫿]", text or ""))


def strip_chibi_words(text):
    """「Q 版」已經寫在固定提示詞裡; 留著翻譯模型會翻成 Q-ray 之類的怪字"""
    return re.sub(r"[QqＱｑ]\s*版(的)?", "", text or "")


def glossary_fix(zh, en):
    """原文有詞庫裡的角色 / 服裝, 譯文卻漏掉 (例如 柴犬 -> wooddog) 時, 把正確的英文補在後面"""
    low = en.lower()
    add = []
    for z, e in GLOSSARY:
        if z in zh and not re.search(r"\b" + re.escape(e) + r"\b", low) and e not in add:  # 整個詞比對 (wooddog 不算 dog)
            add.append(e)
    return en.rstrip(". ") + (", " + ", ".join(add) if add else "")


# 翻譯模型固定會翻錯的詞, 直接換掉 (只用在翻譯出來的句子)
MISTRANSLATE = {"chai dog": "shiba inu dog", "chai dogs": "shiba inu dog", "firewood dog": "shiba inu dog"}
# 本來就是複數形的東西, 不能改單數
_PLURAL_ONLY = {"glasses", "sunglasses", "goggles", "boots", "shoes", "pants", "shorts", "trousers", "gloves",
                "mittens", "overalls", "clothes", "earmuffs", "headphones", "ears", "wings", "whiskers", "paws",
                "cheeks", "eyes", "horns", "antlers", "sneakers", "slippers", "socks", "pajamas", "jeans", "armor",
                "dress", "glass", "grass", "boss", "bus", "octopus", "platypus", "walrus", "cactus", "hibiscus"}
_PREPS = r"in|with|wearing|wears|holding|holds|hold|carrying|riding|on|and|of"


def _singular(word):
    w = word.lower()
    if len(w) < 4 or w in _PLURAL_ONLY or not w.endswith("s") or w.endswith("ss") or w.endswith("us"):
        return None
    if w.endswith("ies"):
        s = word[:-3] + "y"
    elif re.search(r"(ches|shes|xes|sses|oes)$", w):
        s = word[:-2]
    elif w.endswith("ves") and w not in ("gloves",):
        s = word[:-3] + "f"       # wolves -> wolf, scarves -> scarf
    else:
        s = word[:-1]
    return s


def one_character(en):
    """翻譯模型常把「戴草帽的小豬」翻成複數 Pigs in straw hats, 生出來就是一群豬。
    把開頭的角色和介系詞後面的物品改成單數加 a: a pig in a straw hat"""
    low = en.lower()
    for bad, good in MISTRANSLATE.items():
        low_i = low.find(bad)
        if low_i >= 0:
            en = en[:low_i] + good + en[low_i + len(bad):]
            low = en.lower()
    parts = re.split(r"(\s*,\s*|\s+(?:%s)\s+)" % _PREPS, en)   # 保留分隔字
    out = []
    for i, p in enumerate(parts):
        if i % 2 == 1 or not p.strip():
            out.append(p)
            continue
        words = p.split()
        if i == 0 and words[0][1:].islower():          # 句首大寫改小寫 (Pigs -> pigs), 縮寫不動
            words[0] = words[0].lower()
        last = re.sub(r"\W+$", "", words[-1])
        s = _singular(last)
        if s:
            words[-1] = words[-1].replace(last, s)
            if words[0].lower() in ("the", "some", "two", "three", "many", "several"):
                words = words[1:]
            if words[0].lower() not in ("a", "an", "one"):
                words.insert(0, "an" if words[0][0].lower() in "aeiou" else "a")
        elif i == 0 and words[0].lower() == "the":     # The teacher -> a teacher
            words[0] = "a"
        out.append(" ".join(words))
    return "".join(out)


def build_prompt(subject_en, style="toy"):
    """角色描述 (英文) -> 完整提示詞 (正向, 反向)。角色放最前面: Turbo 模型比較重視前面的字"""
    s = STYLES.get(style, STYLES["toy"])[1]
    subject_en = re.sub(r"\s+", " ", (subject_en or "").strip().strip(",.")) or "a cute animal"
    return f"{subject_en}, {CHIBI}, {s}, {QUALITY}", NEGATIVE


def slug(text, n=4):
    """英文描述 -> 檔名用的短名字, 例如 'a cat wearing red armor' -> 'cat_wearing_red_armor'"""
    words = [w for w in re.findall(r"[a-z0-9]+", (text or "").lower()) if w not in ("a", "an", "the")]
    return "_".join(words[:n]) or "chibi"
