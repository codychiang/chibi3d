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
# 更多動物 (每種在 ANIMAL_FACES 都有自己的臉型), 插在前 20 個動物後面
_MORE_ANIMALS = [
    ("小鴨", "duckling"), ("小羊", "lamb"), ("小象", "baby elephant"), ("小猴子", "monkey"), ("小鹿", "fawn"),
    ("浣熊", "raccoon"), ("松鼠", "squirrel"), ("樹懶", "sloth"), ("烏龜", "turtle"), ("小雞", "chick"),
    ("小狼", "wolf cub"), ("小老虎", "tiger cub"), ("小牛", "calf"), ("章魚", "octopus"), ("小鯊魚", "little shark"),
]
SUBJECTS[20:20] = _MORE_ANIMALS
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
    "toy": ("3D 卡通", "3d cartoon render, glossy, pastel colors"),
    "clay": ("黏土", "claymation, soft clay texture"),
    "anime": ("動漫", "anime style, cel shading"),
    "plush": ("絨毛娃娃", "plush toy, soft felt fabric"),
}

# 固定加上的部分: Q 版比例 + 適合轉 3D (全身、正面、單一角色、白底、沒有場景)
# 注意: CLIP 文字編碼器只讀前 75 個 token, 後面的字會被直接丟掉。
# 所以固定部分要短 (約 30 token), 把位置留給角色和臉型; 角色放最前面。
CHIBI = "chibi, big head, tiny body, full body, front view, solo, plain white background"
# 動物 (自然姿態): 不要「小身體、站立、正面」, 那會畫成兩腳站的人形 + 尾巴; 斜前方 3/4 視角看得出厚度, 轉 3D 才不會扁
CHIBI_ANIMAL = "chibi, big head, round chubby body, on all fours, full body, three-quarter view, solo, plain white background"
# 沒有四隻腳的 (鳥、海洋生物、海豹): 不要 on all fours
CHIBI_CREATURE = "chibi, big head, round chubby body, full body, three-quarter view, solo, plain white background"
_NO_FOUR_LEGS = r"penguin|owl|duck|duckling|chick|chicken|hen|bird|parrot|shark|whale|dolphin|fish|octopus|squid|seal|walrus"
# 動物姿態: natural = 真的動物 (四隻腳、坐 / 站 / 趴); anthro = 擬人 (兩腳站立、穿衣服、拿東西)
ANIMAL_STYLES = {"natural": ("自然（四隻腳）", ""), "anthro": ("擬人（站立）", "")}
QUALITY = "high quality"
# 反向提示詞: 只有用 guidance 的模型 (DreamShaper) 會讀; Turbo 模型 guidance = 0, 完全不看反向提示詞。
# 同樣只讀前 75 個 token, 所以重要的放前面 (negative_for 會把角色專屬的排除項放在最前面)
NEGATIVE = ("multiple characters, cropped, out of frame, text, watermark, logo, scenery, background objects, "
            "pedestal, floor, grass, frame, blurry, lowres, deformed, extra limbs, bad anatomy")
# 翻譯模型常翻錯的詞: 原文有、譯文卻沒出現時補在後面
GLOSSARY = SUBJECTS + OUTFITS + [("魔法少女", "magical girl"), ("太空衣", "space suit"), ("盔甲", "armor"),
                                  ("聖誕老人", "santa claus"), ("麋鹿", "reindeer"), ("南瓜", "pumpkin"), ("紅包", "red envelope"),
                                  ("舞獅", "lion dance"), ("旗袍", "qipao dress"), ("唐裝", "tang suit")]


# 主題包: 隨機角色時只從這些詞裡挑 (沒寫的部分用上面的全部詞庫)。節慶主題方便做季節商品
ANIMALS = SUBJECTS[:20 + len(_MORE_ANIMALS)]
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
    "ocean": {"name": "海洋", "subjects": [x for x in ANIMALS if x[1] in (
        "penguin", "otter", "seal pup", "turtle", "octopus", "little shark", "duckling")] + [("美人魚", "mermaid")],
              "outfits": [("水手服", "sailor outfit"), ("泳圈", "swim ring"), ("潛水衣", "diving suit"), ("雨衣", "raincoat")],
              "colors": [("天藍色", "sky blue"), ("白色", "white"), ("薄荷綠", "mint green"), ("黃色", "yellow")],
              "accessories": [("抱著貝殼", "hugging a seashell"), ("拿著小魚", "holding a small fish"),
                              ("戴著船長帽", "wearing a captain hat"), ("拿著釣竿", "holding a fishing rod")]},
    "farm": {"name": "農場", "subjects": [x for x in ANIMALS if x[1] in (
        "piglet", "lamb", "chick", "calf", "duckling", "corgi", "bunny", "shiba inu dog")],
             "outfits": [("吊帶褲", "overalls"), ("格子襯衫", "plaid shirt"), ("圍裙", "apron"), ("雨衣", "raincoat")],
             "accessories": [("戴著草帽", "wearing a straw hat"), ("抱著蘿蔔", "hugging a carrot"),
                             ("提著牛奶桶", "holding a milk bucket"), ("抱著向日葵", "hugging a sunflower")]},
}


# 臉部表情: 讓每個角色的臉不一樣 (不然都是同一號微笑)
EXPRESSIONS = [
    ("眨眼", "winking"), ("開心大笑", "laughing with open mouth"), ("瞇眼笑", "smiling with closed eyes"),
    ("嘟嘴", "pouting"), ("驚訝", "surprised face"), ("得意地笑", "confident smirk"), ("吐舌頭", "sticking out tongue"),
    ("閃亮大眼睛", "big sparkly eyes"), ("臉紅", "blushing cheeks"),
]
# 人物的髮型 / 髮色 (戴頭盔、全罩的角色不加)
HAIRSTYLES = [
    ("雙馬尾", "twin tails"), ("馬尾", "ponytail"), ("包包頭", "double hair buns"), ("短髮", "short bob hair"),
    ("長直髮", "long straight hair"), ("捲髮", "curly hair"), ("刺刺頭", "spiky hair"), ("丸子頭", "top bun"),
    ("呆毛", "messy hair with ahoge"),
]
HAIR_COLORS = [("黑色", "black"), ("棕色", "brown"), ("金色", "blonde"), ("粉紅色", "pink"), ("銀色", "silver"),
               ("藍色", "blue"), ("紅色", "red")]
_NO_HAIR = ("astronaut", "knight", "robot", "ninja")
# 常見動物的毛色 (英文角色名 -> [(中文, 英文)])
FUR_COLORS = {
    "cat": [("橘色虎斑", "orange tabby"), ("三花", "calico"), ("黑色", "black"), ("白色", "white"), ("灰色", "grey")],
    "bunny": [("白色", "white"), ("棕色", "brown"), ("灰色", "grey"), ("黑白", "black and white")],
    "hamster": [("金色", "golden"), ("白色", "white"), ("灰白", "grey and white")],
    "teddy bear": [("棕色", "brown"), ("白色", "white"), ("蜂蜜色", "honey colored")],
    "fox": [("橘紅色", "red"), ("雪白", "arctic white")],
    "piglet": [("粉紅色", "pink"), ("黑白花", "black and white spotted")],
    "baby dragon": [("綠色", "green"), ("紫色", "purple"), ("藍色", "blue"), ("紅色", "red")],
    "baby dinosaur": [("綠色", "green"), ("橘色", "orange"), ("藍色", "blue")],
    "frog": [("綠色", "green"), ("黃色", "yellow")],
    "hedgehog": [("棕色", "brown"), ("白色", "white")],
}


# 自然姿態的動物: 動物的姿勢, 和不用手的配件 / 衣物 (拿東西、揮手會讓它變成兩腳站的人形)
ANIMAL_POSES = [("坐著", "sitting"), ("四腳站著", "standing"), ("趴著", "lying down"), ("歪著頭", "tilting its head")]
_HANDS = ("拿", "抱", "提", "雙", "揮", "比", "叉")
ANIMAL_WEAR = [("雨衣", "raincoat"), ("毛衣", "knitted sweater"), ("連帽衣", "hoodie"), ("斗篷", "cape"),
               ("圍兜", "bib")]


def _natural_character(r, t, sub):
    """自然姿態的動物: 「戴著草帽的三花Q版貓咪，坐著，眨眼」"""
    accs = [a for a in t.get("accessories", ACCESSORIES) if not a[0].startswith(_HANDS)] or \
        [a for a in ACCESSORIES if not a[0].startswith(_HANDS)]
    acc, pose, expr, col = r.choice(accs), r.choice(ANIMAL_POSES), r.choice(EXPRESSIONS), r.choice(t.get("colors", COLORS))
    fur = r.choice(FUR_COLORS[sub[1]]) if sub[1] in FUR_COLORS and r.random() < 0.6 else None
    name_zh = f"{fur[0] if fur else ''}Q版{sub[0]}"
    name_en = f"{fur[1] + ' ' if fur else ''}{sub[1]}"
    if r.random() < 0.4:  # 有時候穿一件衣服 (動物也穿得下的)
        wear = r.choice(ANIMAL_WEAR)
        zh = f"穿著{col[0]}{wear[0]}、{acc[0]}的{name_zh}，{pose[0]}，{expr[0]}"
        en_wear = f" wearing a {col[1]} {wear[1]},"
    else:
        zh = f"{acc[0]}的{name_zh}，{pose[0]}，{expr[0]}"
        en_wear = ""
    art = "an" if name_en[0] in "aeiou" else "a"
    en = f"{art} {name_en}{en_wear} {acc[1]}, {pose[1]}, {expr[1]}"
    return {"zh": zh, "en": re.sub(r"\s+", " ", en)}


def random_character(rng=None, theme="all", animal="natural"):
    """回傳 {"zh": 中文描述, "en": 英文描述}; theme: THEMES 的 key; animal: natural / anthro (動物的姿態)"""
    r = rng or random.Random()
    t = THEMES.get(theme) or THEMES["all"]
    sub, out, col, acc, pose = (r.choice(t.get("subjects", SUBJECTS)), r.choice(t.get("outfits", OUTFITS)),
                                r.choice(t.get("colors", COLORS)), r.choice(t.get("accessories", ACCESSORIES)),
                                r.choice(POSES))
    if animal == "natural" and animal_face(sub[1]):
        return _natural_character(r, t, sub)
    if acc[0][:1] in "拿抱提雙":  # 配件要用手: 姿勢就不要再用手 (不然「拿著劍 + 雙手叉腰」畫不出來)
        pose = r.choice([p for p in POSES if p[0] in ("開心地站著", "微笑站好", "害羞地站著")])
    expr = r.choice(EXPRESSIONS)
    # 外觀: 人物加髮型髮色, 常見動物加毛色 (一半機率; 全部都加的話提示詞太長)
    look_zh, look_en = "", ""
    if sub[1] in FUR_COLORS and r.random() < 0.6:
        fur = r.choice(FUR_COLORS[sub[1]])
        look_zh, look_en = fur[0], fur[1] + " "
    elif not animal_face(sub[1]) and sub[1] not in _NO_HAIR and r.random() < 0.7:
        hs, hc = r.choice(HAIRSTYLES), r.choice(HAIR_COLORS)
        look_zh, look_en = f"{hc[0]}{hs[0]}", f" with {hc[1]} {hs[1]}"
    if look_en.endswith(" ") and look_en.strip():  # 毛色放在動物名前面: an orange tabby cat
        name_zh, name_en = f"{look_zh}Q版{sub[0]}", f"{look_en}{sub[1]}"
    elif look_en:
        name_zh, name_en = f"Q版{sub[0]}（{look_zh}）", f"{sub[1]}{look_en}"
    else:
        name_zh, name_en = f"Q版{sub[0]}", sub[1]
    zh = f"穿著{col[0]}{out[0]}的{name_zh}，{acc[0]}，{pose[0]}，{expr[0]}"
    art = "an" if name_en[0] in "aeiou" else "a"
    en = f"{art} {name_en} wearing {col[1]} {out[1]}, {acc[1]}, {pose[1]}, {expr[1]}"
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


# ---------------------------------------------------------------- 動物臉型
# 只寫「Q 版可愛角色」的話, 每種動物都會畫成同一張圓圓的人臉加耳朵。
# 這裡替每種動物寫出牠臉上最有辨識度的特徵 (嘴型、鼻子、耳朵、頭的形狀), 放在角色後面強調。
# (比對用的英文單字 regex, 特徵)。越前面越優先 (shiba inu dog 先比到柴犬, 不會只比到 dog)
ANIMAL_FACES = [
    (r"shiba|corgi", "fox-like dog face with a short pointed muzzle, black button nose, triangular upright ears"),
    (r"puppy|dog|pug|poodle|husky", "dog face with a rounded protruding muzzle, black button nose, floppy dog ears"),
    (r"kitten|cat", "cat face with a tiny pink triangle nose, whiskers, pointed triangular cat ears, wide round cheeks"),
    (r"bunny|rabbit", "rabbit face with a small twitchy nose, buck teeth, very long upright bunny ears"),
    (r"panda", "panda face with black eye patches, round black ears, short white muzzle"),
    (r"koala", "koala face with a big oval black nose, huge fluffy round ears"),
    (r"teddy|bear", "bear face with a rounded short muzzle, small round ears on top of the head"),
    (r"lion", "lion face with a big fluffy mane around the head, wide muzzle, cat nose"),
    (r"tiger", "tiger face with stripes, wide muzzle, round ears"),
    (r"wolf", "wolf face with a long pointed snout, tall pointed ears"),
    (r"fox", "fox face with a long narrow pointed snout, big pointed ears, white cheeks"),
    (r"piglet|pig|hog", "pig face with a big flat round pig snout with two nostrils, floppy triangle ears"),
    (r"hamster|mouse|rat|gerbil", "rodent face with chubby puffed cheeks, tiny pink nose, small round ears"),
    (r"squirrel", "squirrel face with puffy cheeks, small pointed ears, big bushy tail"),
    (r"hedgehog", "hedgehog face with a small pointed snout, spiky quills covering the back of the head"),
    (r"otter|seal|walrus", "seal-like face with a short whiskered muzzle, no visible ears, smooth round head"),
    (r"raccoon", "raccoon face with a black eye mask, pointed snout, ringed tail"),
    (r"penguin", "penguin head with a small pointed beak, no ears, smooth round head"),
    (r"owl", "owl face with a short hooked beak, huge round eyes, feather ear tufts, flat round face"),
    (r"duck|duckling", "duck face with a wide flat orange bill, no ears"),
    (r"chick|chicken|hen|bird|parrot", "bird face with a small pointed beak, no ears, feathered head"),
    (r"frog|toad", "frog face with a very wide mouth, big bulging eyes on top of the head, no ears, no nose"),
    (r"turtle|tortoise", "turtle face with a beak-like mouth, no ears, shell on the back"),
    (r"dinosaur|dino", "dinosaur face with a long rounded snout, no ears, small back spikes"),
    (r"dragon", "dragon face with a long snout, small horns, no fur, scaly skin"),
    (r"unicorn|horse|pony", "horse face with a long muzzle, large nostrils, upright horse ears, mane"),
    (r"deer|fawn|reindeer", "deer face with a narrow muzzle, small antlers, large leaf-shaped ears"),
    (r"sheep|lamb", "sheep face with a short muzzle, fluffy wool on the head, ears sticking out sideways"),
    (r"cow|calf", "cow face with a wide pink muzzle, small horns, ears sticking out sideways"),
    (r"elephant", "elephant face with a long trunk, huge floppy ears"),
    (r"monkey|ape", "monkey face with a heart-shaped face patch, round ears on the sides of the head"),
    (r"giraffe", "giraffe face with a long muzzle, small ossicone horns, spotted pattern"),
    (r"sloth", "sloth face with dark eye patches, gentle smile, no visible ears"),
    (r"shark|whale|dolphin|fish", "sea creature head with no ears, fins on the head"),
    (r"octopus|squid", "octopus head with a big bulbous dome head and tentacles"),
]
# 使用者可以另外指定頭型: (中文名, 英文; 空的 = 不指定)
HEADS = {
    "auto": ("自動", ""),
    "round": ("圓頭", "perfectly round ball-shaped head, short flat muzzle"),
    "snout": ("長嘴", "elongated head with a long protruding snout"),
    "flat": ("扁臉", "flat wide face, squashed tiny nose"),
    "ears": ("大耳朵", "huge oversized ears"),
    "egg": ("蛋形頭", "tall egg-shaped head"),
}
_HUMAN_WORDS = r"girl|boy|man|woman|human|person|wizard|astronaut|ninja|knight|pirate|chef|robot|elf|vampire|" \
               r"mermaid|angel|devil|samurai|detective|firefighter|princess|prince|teacher|doctor|nurse|witch|king|queen"


def animal_face(subject_en):
    """英文角色描述裡有動物 -> 這種動物的臉部特徵 (沒有就回傳空字串)。
    「穿恐龍裝的女孩」這種: 主角是人, 恐龍只是衣服 -> 只看 wearing/in/with 前面的主角"""
    head = re.split(r"\b(?:wearing|wears|in|with|holding|riding|and)\b|,", (subject_en or "").lower())[0]
    if re.search(r"\b(?:%s)s?\b" % _HUMAN_WORDS, head):
        return ""
    for pat, face in ANIMAL_FACES:
        if re.search(r"\b(?:%s)(?:s|es)?\b" % pat, head):
            return face
    return ""


# 列印友善: 細長的腳、尾巴、配件印出來容易斷, 也容易被 3D 模型做成細棒子
PRINTABLE = "thick sturdy legs, chunky limbs, compact pose"
PRINTABLE_ANIMAL = "thick short legs, compact pose"
PRINTABLE_NEG = "thin legs, spindly limbs"


def is_natural_animal(subject_en, animal="natural"):
    """自然姿態的動物: 是動物, 選了 natural, 而且描述沒有要它做人的動作 (拿東西、揮手…)"""
    if animal != "natural" or not animal_face(subject_en):
        return False
    return not re.search(r"\b(holding|holds|hugging|waving|peace sign|hands on hips|riding|carrying)\b",
                         (subject_en or "").lower())


def prompt_parts(subject_en, style="toy", head="auto", printable=True, animal="natural"):
    """提示詞拆成幾段: [(重要度, 文字)], 依出現順序排。重要度越小越重要。
    CLIP 只讀前 75 個 token, 太長時生圖程式會從最不重要的開始拿掉 (fit_parts), 其餘順序不變"""
    subject_en = re.sub(r"\s+", " ", (subject_en or "").strip().strip(",.")) or "a cute animal"
    face = animal_face(subject_en)
    shape = HEADS.get(head, HEADS["auto"])[1]
    natural = is_natural_animal(subject_en, animal)
    style_txt = STYLES.get(style, STYLES["toy"])[1]
    if natural:
        # 自然姿態的動物本來就是動物臉, 臉型描述放最後 (太長時先拿掉); 風格提前: 不然常畫成平面插畫, 轉 3D 會扁
        head_word = re.split(r"\b(?:wearing|wears|in|with|holding)\b|,", subject_en.lower())[0]
        body = CHIBI_CREATURE if re.search(r"\b(?:%s)s?\b" % _NO_FOUR_LEGS, head_word) else CHIBI_ANIMAL
        parts = [(0, subject_en), (1, body), (2, style_txt), (4, shape),
                 (3, PRINTABLE_ANIMAL if printable else ""), (6, face), (5, QUALITY)]
    else:
        parts = [(0, subject_en), (2, face), (4, shape), (1, CHIBI), (5, PRINTABLE if printable else ""),
                 (3, style_txt), (6, QUALITY)]
    return [(p, x) for p, x in parts if x]


def negative_for(subject_en, printable=True, animal="natural"):
    """角色專屬的排除項放前面 (超過 75 token 時被截掉的是後面的通用項)"""
    first = []
    if is_natural_animal(subject_en, animal):
        first.append("anthropomorphic, standing on two legs, human body")
    if animal_face(subject_en):
        first.append("human face, human ears, hair")
    if printable:
        first.append(PRINTABLE_NEG)
    return ", ".join(first + [NEGATIVE])


def join_parts(parts):
    return ", ".join(x for _, x in parts)


def fit_parts(parts, count, limit=75):
    """count(文字) -> token 數。超過 limit 就從最不重要的段落開始拿掉。回傳 (提示詞, 拿掉的段落清單)"""
    keep, dropped = list(parts), []
    while count(join_parts(keep)) > limit and len(keep) > 1:
        worst = max(keep, key=lambda p: p[0])
        if worst[0] == 0:
            break
        keep.remove(worst)
        dropped.append(worst[1])
    return join_parts(keep), dropped


def face_hint(desc="", subject_en=""):
    """介面提示用: 描述裡認得出哪種動物 -> 它的中文名 (會用牠的臉型); 認不出或主角是人 -> 空字串"""
    if subject_en:
        if not animal_face(subject_en):
            return ""
        head = re.split(r"\b(?:wearing|wears|in|with|holding|riding|and)\b|,", subject_en.lower())[0]
        for zh, en in sorted(ANIMALS, key=lambda x: -len(x[1])):
            if re.search(r"\b%s" % re.escape(en), head):
                return zh
        return "這種動物"
    d = strip_chibi_words(desc or "")
    for zh, en in sorted(ANIMALS, key=lambda x: -len(x[0])):  # 長的先比 (小獅子 不要被 獅子 搶走)
        if zh in d:
            # 「抱著小豬的女孩」: 動物是手上的東西, 主角是人
            if any(h in d for h in ("女孩", "男孩", "公主", "王子", "老師", "巫師", "騎士", "人")) and \
                    re.search(r"(拿|抱|提|牽)著?[^，,]*%s" % re.escape(zh), d):
                return ""
            return zh
    return ""


def build_prompt(subject_en, style="toy", head="auto", printable=True, animal="natural"):
    """角色描述 (英文) -> 完整提示詞 (正向, 反向)。角色放最前面: Turbo 模型比較重視前面的字。
    動物角色緊接著加上牠的臉型特徵, 並在反向提示詞排除人臉, 免得每種動物都長同一張臉"""
    return join_parts(prompt_parts(subject_en, style, head, printable, animal)), negative_for(subject_en, printable, animal)


def slug(text, n=4):
    """英文描述 -> 檔名用的短名字, 例如 'a cat wearing red armor' -> 'cat_wearing_red_armor'"""
    words = [w for w in re.findall(r"[a-z0-9]+", (text or "").lower()) if w not in ("a", "an", "the")]
    return "_".join(words[:n]) or "chibi"
