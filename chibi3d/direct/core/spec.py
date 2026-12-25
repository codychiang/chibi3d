"""
角色規格 (spec): 一個 dict, 決定要捏出什麼樣的 Q 版公仔。只用 Python 標準函式庫
(介面在系統 Python 裡直接用它解析描述、隨機產生; 捏塑程式在 venv 裡用它補齊預設值)。

  parse(text, seed)   中文描述 -> spec (用關鍵字字典比對; 沒提到的部分隨機補上)
  random_spec(seed)   隨機角色
  normalize(spec)     補齊缺少的欄位、修正不合法的值
  describe(spec)      spec -> 中文描述
"""
import random
import re

# ---------------------------------------------------------------- 選項 (值, 中文名稱)
OPTIONS = {
    "kind": [("human", "人物"), ("animal", "動物")],
    "hair.style": [("none", "無"), ("short", "短髮"), ("bob", "鮑伯頭"), ("long", "長髮"),
                   ("twin_tails", "雙馬尾"), ("ponytail", "馬尾"), ("bun", "包包頭"),
                   ("double_bun", "雙丸子頭"), ("spiky", "刺刺頭"), ("mane", "鬃毛")],
    "ears": [("none", "無"), ("cat", "貓耳"), ("bunny", "兔耳"), ("bear", "圓耳"), ("fox", "狐狸耳"),
             ("dog", "垂耳"), ("mouse", "大圓耳"), ("elf", "精靈耳")],
    "tail": [("none", "無"), ("cat", "細長尾巴"), ("fox", "蓬鬆尾巴"), ("puff", "毛球尾巴"),
             ("dino", "恐龍尾巴"), ("devil", "惡魔尾巴")],
    "horn": [("none", "無"), ("devil", "惡魔角"), ("unicorn", "獨角"), ("dragon", "龍角"), ("antenna", "天線")],
    "muzzle": [("none", "無"), ("round", "圓嘴套"), ("snout", "豬鼻"), ("beak", "鳥嘴")],
    "face.eyes": [("round", "圓眼睛"), ("sparkle", "亮晶晶"), ("happy", "笑瞇瞇"), ("closed", "閉眼"),
                  ("wink", "眨眼"), ("sleepy", "想睡"), ("angry", "生氣"), ("cry", "哭哭")],
    "face.mouth": [("smile", "微笑"), ("open", "張嘴笑"), ("cat", "貓嘴"), ("flat", "一字嘴"), ("pout", "嘟嘴")],
    "outfit.type": [("plain", "上衣"), ("dress", "洋裝"), ("robe", "長袍"), ("kimono", "和服"), ("armor", "盔甲"),
                    ("hoodie", "連帽衣"), ("suit", "西裝"), ("overalls", "吊帶褲"), ("sailor", "水手服"),
                    ("onesie", "布偶裝"), ("spacesuit", "太空衣"), ("apron", "圍裙")],
    "outfit.pattern": [("none", "素面"), ("stripes", "條紋"), ("dots", "圓點")],
    "hat.type": [("none", "無"), ("wizard", "巫師帽"), ("crown", "皇冠"), ("straw", "草帽"), ("beret", "貝雷帽"),
                 ("chef", "廚師帽"), ("helmet", "頭盔"), ("cap", "棒球帽"), ("party", "派對帽"), ("beanie", "毛帽"),
                 ("flower_crown", "花圈"), ("pirate", "海盜帽")],
    "hold.type": [("none", "無"), ("sword", "劍"), ("wand", "魔杖"), ("balloon", "氣球"), ("icecream", "冰淇淋"),
                  ("book", "書"), ("star", "星星"), ("pan", "平底鍋"), ("fish", "魚"), ("carrot", "紅蘿蔔"),
                  ("flower", "花"), ("lollipop", "棒棒糖"), ("umbrella", "雨傘"), ("cake", "蛋糕"), ("cup", "杯子"),
                  ("shield", "盾牌"), ("plush", "布偶"), ("staff", "法杖")],
    "extras": [("scarf", "圍巾"), ("glasses", "眼鏡"), ("backpack", "背包"), ("bow", "蝴蝶結"),
               ("wings_angel", "天使翅膀"), ("wings_devil", "惡魔翅膀"), ("cape", "披風"), ("eyepatch", "眼罩")],
    "pose": [("stand", "站好"), ("wave", "揮手"), ("peace", "比耶"), ("hips", "叉腰"), ("cheer", "雙手舉高"),
             ("hug", "抱在胸前")],
    "legs": [("legs", "雙腳"), ("mermaid", "人魚尾巴")],
    "form": [("biped", "站立"), ("sit", "坐姿"), ("quad", "四腳站"), ("bird", "鳥"), ("round", "圓滾滾"),
             ("fish", "魚"), ("snake", "蛇")],
    "build": [("standard", "標準"), ("chubby", "圓胖"), ("slim", "瘦長"), ("tall", "高挑"), ("tiny", "迷你"),
              ("buff", "壯碩")],
    "head_shape": [("round", "圓頭"), ("egg", "蛋形頭"), ("wide", "寬扁頭")],
    "base_shape": [("round", "圓形"), ("square", "方形"), ("heart", "愛心"), ("star", "星星")],
    "base_text_mode": [("emboss", "浮雕（凸字）"), ("engrave", "凹刻")],
}
# 各身形可以戴的配件 (其他身形沒有手、沒有背)
FORM_EXTRAS = {
    "biped": None, "sit": ("scarf", "glasses", "backpack", "bow", "wings_angel", "wings_devil", "eyepatch"),
    "quad": ("scarf", "glasses", "bow", "wings_angel", "wings_devil", "eyepatch"),
    "bird": ("scarf", "glasses", "bow", "eyepatch"), "round": ("glasses", "bow", "eyepatch"),
    "fish": ("glasses", "bow", "eyepatch"), "snake": ("glasses", "bow", "eyepatch"),
}
FLAT_FORMS = ("round", "fish", "snake")
LABEL = {k: dict(v) for k, v in OPTIONS.items()}

# 顏色: (中文, hex)。介面的色票也用這份
COLORS = [
    ("紅", "#E53935"), ("酒紅", "#8E1B2C"), ("粉紅", "#F48FB1"), ("桃紅", "#EC407A"), ("橘", "#FB8C00"),
    ("黃", "#FDD835"), ("金", "#E3B341"), ("綠", "#43A047"), ("薄荷綠", "#8FDDBE"), ("墨綠", "#2E5E3A"),
    ("藍", "#1E88E5"), ("天藍", "#81D4FA"), ("深藍", "#283593"), ("紫", "#8E24AA"), ("淡紫", "#CE93D8"),
    ("白", "#F5F5F5"), ("黑", "#2A2A2A"), ("灰", "#9E9E9E"), ("銀", "#C3C9CF"), ("咖啡", "#6D4C41"),
    ("棕", "#A1714F"), ("米", "#EED9B6"), ("奶油", "#FFF1D0"), ("膚", "#FFE0C8"),
]
_HEX = dict(COLORS)
# 描述裡可以出現的顏色字 (含別名), 長的先比對
COLOR_WORDS = sorted({**{z: h for z, h in COLORS if z != "膚"}, **{
    "紅": "#E53935", "红": "#E53935", "大紅": "#E53935", "深紅": "#8E1B2C", "粉": "#F48FB1", "淺粉": "#F8BBD0",
    "粉红": "#F48FB1", "橙": "#FB8C00", "黄": "#FDD835", "金黃": "#E3B341", "绿": "#43A047", "草綠": "#7CB342", "薄荷": "#8FDDBE", "藍": "#1E88E5", "蓝": "#1E88E5", "水藍": "#81D4FA",
    "淺藍": "#81D4FA", "海軍藍": "#283593", "寶藍": "#1E4FD8", "淺紫": "#CE93D8", "薰衣草": "#CE93D8",
    "銀白": "#E8ECEF", "银": "#C3C9CF", "褐": "#8D6E63", "巧克力": "#5D4037", "奶茶": "#D7B899",
    "淺棕": "#C69C72", "深棕": "#5D4037", "亞麻": "#E6CFA0", "彩虹": "#F48FB1",
}}.items(), key=lambda t: -len(t[0]))

SKIN_TONES = ["#FFE3CF", "#F8D3B5", "#EBC0A0", "#D9A27E"]
HAIR_COLORS = ["#2A2A2A", "#5D4037", "#A1714F", "#E6CFA0", "#F48FB1", "#81D4FA", "#C3C9CF", "#FB8C00", "#CE93D8"]
CLOTH_COLORS = ["#E53935", "#F48FB1", "#FB8C00", "#FDD835", "#43A047", "#8FDDBE", "#1E88E5", "#81D4FA",
                "#283593", "#8E24AA", "#CE93D8", "#F5F5F5", "#2A2A2A", "#A1714F"]
EYE_COLORS = ["#2A2A2A", "#2A2A2A", "#2A2A2A", "#5D4037", "#1E4FD8", "#2E7D32", "#7B1FA2"]

# ---------------------------------------------------------------- 角色 (主題)
# (關鍵字們, 中文名, 檔名用英文, 預設值)。預設值用路徑寫法, 例如 "hat.type"
GIRL_HAIR = ["bob", "long", "twin_tails", "ponytail", "bun", "double_bun"]
BOY_HAIR = ["short", "spiky", "short", "bob"]
H, A = "human", "animal"
SUBJECTS = [
    (("女孩", "小女孩", "少女", "女生", "妹妹"), "女孩", "girl", {"kind": H, "hair.style": GIRL_HAIR}),
    (("男孩", "小男孩", "少年", "男生", "弟弟"), "男孩", "boy", {"kind": H, "hair.style": BOY_HAIR}),
    (("爺爺", "老爺爺", "阿公", "老先生"), "爺爺", "grandpa", {"kind": H, "build": ["tiny", "chubby"], "hair.style": ["short", "none"], "hair.color": "#E8ECEF",
                                                       "extras": ["glasses"], "face.eyes": ["happy", "closed"]}),
    (("奶奶", "老奶奶", "阿嬤", "婆婆"), "奶奶", "grandma", {"kind": H, "build": ["chubby", "tiny"], "hair.style": "bun", "hair.color": "#E8ECEF",
                                                     "extras": ["glasses"], "outfit.type": ["dress", "apron"]}),
    (("公主",), "公主", "princess", {"kind": H, "build": ["slim", "standard", "tall"], "outfit.type": "dress", "hat.type": "crown", "hair.style": ["long", "twin_tails", "bun"]}),
    (("王子",), "王子", "prince", {"kind": H, "outfit.type": "suit", "hat.type": "crown", "hair.style": "short", "extras": ["cape"]}),
    (("小巫師", "巫師", "魔法師"), "小巫師", "wizard", {"kind": H, "outfit.type": "robe", "hat.type": "wizard", "hold.type": "wand"}),
    (("女巫", "魔女"), "小魔女", "witch", {"kind": H, "outfit.type": "dress", "outfit.color": "#2A2A2A", "hat.type": "wizard",
                                     "hat.color": "#2A2A2A", "hold.type": ["wand", "none"], "hair.style": GIRL_HAIR}),
    (("魔法少女",), "魔法少女", "magical_girl", {"kind": H, "outfit.type": "dress", "hold.type": "wand", "extras": ["bow"],
                                          "hair.style": ["twin_tails", "long", "double_bun"]}),
    (("太空人", "宇航員", "太空小子"), "太空人", "astronaut", {"kind": H, "outfit.type": "spacesuit", "hat.type": "helmet",
                                                  "hat.color": "#F5F5F5", "outfit.color": "#F5F5F5", "extras": ["backpack"]}),
    (("忍者",), "忍者", "ninja", {"kind": H, "build": ["slim", "standard"], "outfit.type": "plain", "outfit.color": "#2A2A2A", "extras": ["scarf"], "hold.type": ["sword", "none"]}),
    (("騎士", "勇者"), "騎士", "knight", {"kind": H, "build": ["buff", "standard"], "outfit.type": "armor", "hold.type": "sword", "extras": ["cape"]}),
    (("海盜", "船長"), "海盜", "pirate", {"kind": H, "build": ["buff", "chubby", "standard"], "outfit.type": "plain", "hold.type": "sword", "hat.type": "pirate", "extras": ["eyepatch"],
                                     "hair.style": BOY_HAIR}),
    (("廚師", "主廚", "麵包師"), "廚師", "chef", {"kind": H, "build": ["chubby", "standard"], "outfit.type": "apron", "hat.type": "chef", "hold.type": "pan"}),
    (("機器人",), "機器人", "robot", {"kind": H, "build": ["buff", "standard", "tiny"], "skin": "#C3C9CF", "hair.style": "none", "horn": "antenna",
                                    "outfit.type": "armor", "face.blush": False}),
    (("小精靈", "精靈"), "小精靈", "elf", {"kind": H, "ears": "elf", "outfit.type": "dress", "outfit.color": "#43A047"}),
    (("吸血鬼",), "吸血鬼", "vampire", {"kind": H, "skin": "#F3E6EA", "outfit.type": "suit", "outfit.color": "#2A2A2A",
                                     "extras": ["cape"], "hair.style": "short", "hair.color": "#2A2A2A"}),
    (("美人魚", "人魚"), "美人魚", "mermaid", {"kind": H, "legs": "mermaid", "outfit.type": "plain", "hair.style": "long"}),
    (("小天使", "天使"), "小天使", "angel", {"kind": H, "outfit.type": "robe", "outfit.color": "#F5F5F5", "extras": ["wings_angel"]}),
    (("小惡魔", "惡魔"), "小惡魔", "devil", {"kind": H, "horn": "devil", "tail": "devil", "extras": ["wings_devil"],
                                        "outfit.color": ["#2A2A2A", "#8E1B2C", "#8E24AA"]}),
    (("武士",), "武士", "samurai", {"kind": H, "outfit.type": "kimono", "hold.type": "sword", "hair.style": ["bun", "ponytail"]}),
    (("偵探",), "偵探", "detective", {"kind": H, "build": ["tall", "slim"], "outfit.type": "plain", "outfit.color": "#A1714F", "hat.type": "beret",
                                    "extras": ["glasses"], "hold.type": ["book", "none"]}),
    (("消防員",), "消防員", "firefighter", {"kind": H, "outfit.type": "overalls", "outfit.color": "#E53935",
                                         "hat.type": "helmet", "hat.color": "#E53935"}),
    (("農夫", "農場主"), "農夫", "farmer", {"kind": H, "outfit.type": "overalls", "hat.type": "straw", "hold.type": ["carrot", "flower"]}),
    (("學生",), "學生", "student", {"kind": H, "outfit.type": "sailor", "extras": ["backpack"], "hold.type": ["book", "none"]}),
    # 動物
    (("貓咪", "小貓", "貓"), "貓咪", "cat", {"kind": A, "form": ["sit", "quad", "biped", "round"], "ears": "cat", "tail": "cat", "face.mouth": "cat",
                                          "skin": ["#F5F5F5", "#F2C28B", "#9E9E9E", "#2A2A2A", "#E8A15A"]}),
    (("柴犬",), "柴犬", "shiba", {"kind": A, "form": ["sit", "quad", "biped"], "ears": "fox", "tail": "puff", "skin": "#E8A15A", "muzzle": "round"}),
    (("柯基",), "柯基", "corgi", {"kind": A, "form": ["quad", "sit"], "build": ["chubby", "standard"], "ears": "fox", "tail": "puff", "skin": "#F2B066", "muzzle": "round"}),
    (("小狗", "狗狗", "狗"), "小狗", "dog", {"kind": A, "form": ["sit", "quad", "biped"], "ears": "dog", "tail": "puff", "muzzle": "round",
                                          "skin": ["#F5F5F5", "#E6CFA0", "#A1714F"]}),
    (("兔子", "小兔", "兔"), "兔子", "bunny", {"kind": A, "form": ["sit", "round", "biped"], "ears": "bunny", "tail": "puff", "skin": ["#F5F5F5", "#FFF1D0", "#F8D0DA", "#C69C72"]}),
    (("熊貓",), "熊貓", "panda", {"kind": A, "form": ["sit", "biped", "quad"], "build": ["chubby", "standard"], "ears": "bear", "tail": "puff", "skin": "#F5F5F5", "face.patch": True,
                                 "ears_color": "#2A2A2A", "outfit.color": ["#2A2A2A", "#43A047"]}),
    (("小熊", "熊熊", "熊"), "小熊", "bear", {"kind": A, "form": ["biped", "sit"], "ears": "bear", "tail": "puff", "muzzle": "round",
                                          "skin": ["#A1714F", "#C69C72", "#6D4C41"]}),
    (("狐狸",), "狐狸", "fox", {"kind": A, "form": ["sit", "quad", "biped"], "ears": "fox", "tail": "fox", "skin": "#FB8C00", "muzzle": "round"}),
    (("企鵝",), "企鵝", "penguin", {"kind": A, "form": "bird", "skin": "#2A2A2A", "muzzle": "beak", "belly": True, "face.blush": True}),
    (("恐龍", "小恐龍"), "小恐龍", "dino", {"kind": A, "form": ["biped", "quad"], "tail": "dino", "skin": ["#7CB342", "#8FDDBE", "#81D4FA"], "belly": True}),
    (("倉鼠", "老鼠", "小老鼠"), "倉鼠", "hamster", {"kind": A, "form": ["round", "sit"], "ears": "mouse", "tail": "none", "skin": ["#F2C28B", "#FFF1D0", "#C3C9CF"]}),
    (("貓頭鷹",), "貓頭鷹", "owl", {"kind": A, "form": "bird", "ears": "cat", "muzzle": "beak", "skin": ["#A1714F", "#C69C72"], "belly": True}),
    (("小龍", "龍"), "小龍", "dragon", {"kind": A, "form": ["quad", "biped", "sit"], "horn": "dragon", "tail": "dino", "extras": ["wings_devil"],
                                     "skin": ["#43A047", "#E53935", "#8E24AA", "#1E88E5"], "belly": True}),
    (("獨角獸",), "獨角獸", "unicorn", {"kind": A, "form": "quad", "build": ["tall", "standard"], "horn": "unicorn", "ears": "fox", "skin": "#F5F5F5",
                                     "hair.style": "mane", "hair.color": ["#F48FB1", "#CE93D8", "#81D4FA"]}),
    (("無尾熊",), "無尾熊", "koala", {"kind": A, "form": ["sit", "biped"], "ears": "mouse", "skin": "#9E9E9E", "muzzle": "none"}),
    (("小豬", "豬"), "小豬", "piglet", {"kind": A, "form": ["quad", "sit", "round"], "build": ["chubby", "standard"], "ears": "cat", "tail": "none", "skin": "#F8BBD0", "muzzle": "snout"}),
    (("青蛙",), "青蛙", "frog", {"kind": A, "form": ["sit", "round"], "head_shape": "wide", "skin": "#7CB342", "belly": True, "face.mouth": ["smile", "open"]}),
    (("獅子", "小獅子"), "小獅子", "lion", {"kind": A, "form": ["sit", "quad"], "ears": "bear", "tail": "cat", "skin": "#F2C28B", "muzzle": "round",
                                        "hair.style": "mane", "hair.color": "#A1714F"}),
    (("老虎",), "小老虎", "tiger", {"kind": A, "form": ["quad", "sit", "biped"], "ears": "bear", "tail": "cat", "skin": "#FB8C00", "muzzle": "round"}),
    (("鴨子", "小鴨"), "小鴨", "duck", {"kind": A, "form": "bird", "skin": ["#FDD835", "#F5F5F5"], "muzzle": "beak"}),
    (("小雞", "雞"), "小雞", "chick", {"kind": A, "form": "bird", "skin": "#FDD835", "muzzle": "beak", "ears": "none",
                                    "tail": "none"}),
    (("金魚", "小丑魚", "河豚", "魚兒"), "金魚", "goldfish", {"kind": A, "form": "fish", "muzzle": "none",
                                                        "skin": ["#FB8C00", "#E53935", "#81D4FA", "#F48FB1"],
                                                        "outfit.accent": ["#F5F5F5", "#FDD835"]}),
    (("鯨魚", "小鯨魚"), "鯨魚", "whale", {"kind": A, "form": "fish", "muzzle": "none", "skin": ["#1E88E5", "#283593", "#81D4FA"],
                                      "belly": True}),
    (("海豚",), "海豚", "dolphin", {"kind": A, "form": "fish", "muzzle": "none", "skin": ["#81D4FA", "#9E9E9E"], "belly": True}),
    (("蛇", "小蛇"), "小蛇", "snake", {"kind": A, "form": "snake", "head_shape": "wide", "muzzle": "none", "ears": "none",
                                    "tail": "none", "skin": ["#7CB342", "#43A047", "#8E24AA", "#FDD835", "#81D4FA"]}),
    (("海豹", "海獅"), "海豹", "seal", {"kind": A, "form": "round", "muzzle": "round", "ears": "none", "tail": "none",
                                    "skin": ["#C3C9CF", "#F5F5F5", "#9E9E9E"]}),
    (("烏龜", "小烏龜", "海龜"), "烏龜", "turtle", {"kind": A, "form": "quad", "shell": True, "build": ["chubby", "standard"], "ears": "none", "tail": "none",
                                             "skin": ["#7CB342", "#8FDDBE"], "outfit.color": ["#6D8B3A", "#A1714F", "#6D4C41"]}),
    (("小馬", "馬", "馬兒", "小馬駒"), "小馬", "pony", {"kind": A, "form": "quad", "build": ["tall", "standard"], "ears": "fox",
                                               "tail": "fox", "muzzle": "round", "hair.style": "mane",
                                               "skin": ["#A1714F", "#F5F5F5", "#6D4C41", "#F2C28B"]}),
    (("史萊姆", "果凍"), "史萊姆", "slime", {"kind": A, "form": "round", "ears": "none", "tail": "none", "muzzle": "none",
                                        "skin": ["#81D4FA", "#8FDDBE", "#F48FB1", "#CE93D8"], "belly": False}),
    (("刺蝟",), "刺蝟", "hedgehog", {"kind": A, "form": ["round", "quad"], "ears": "mouse", "skin": "#E6CFA0", "hair.style": "spiky",
                                   "hair.color": "#6D4C41", "muzzle": "round"}),
]

# ---------------------------------------------------------------- 描述裡的關鍵字
# (關鍵字們, 路徑, 值)。路徑 "extras+" 表示加進清單
KEYWORDS = [
    # 服裝
    (("洋裝", "裙子", "連身裙", "蓬蓬裙", "禮服裙", "裙"), "outfit.type", "dress"),
    (("長袍", "法袍", "袍子"), "outfit.type", "robe"),
    (("和服", "浴衣"), "outfit.type", "kimono"),
    (("盔甲", "鎧甲", "鐵甲"), "outfit.type", "armor"),
    (("連帽衣", "連帽外套", "帽T", "帽踢", "雨衣"), "outfit.type", "hoodie"),
    (("西裝", "燕尾服", "禮服"), "outfit.type", "suit"),
    (("吊帶褲", "工作褲"), "outfit.type", "overalls"),
    (("水手服", "制服"), "outfit.type", "sailor"),
    (("布偶裝", "恐龍裝", "連身睡衣", "動物裝"), "outfit.type", "onesie"),
    (("太空衣", "太空服"), "outfit.type", "spacesuit"),
    (("圍裙",), "outfit.type", "apron"),
    (("衣服", "上衣", "T恤", "毛衣", "外套", "睡衣", "運動服", "衛衣", "大衣", "風衣"), "outfit.type", "plain"),
    # 帽子
    (("巫師帽", "魔法帽", "女巫帽", "尖帽"), "hat.type", "wizard"),
    (("皇冠", "王冠", "后冠"), "hat.type", "crown"),
    (("草帽",), "hat.type", "straw"),
    (("貝雷帽", "畫家帽"), "hat.type", "beret"),
    (("廚師帽",), "hat.type", "chef"),
    (("頭盔", "安全帽", "太空頭盔"), "hat.type", "helmet"),
    (("棒球帽", "鴨舌帽", "帽子"), "hat.type", "cap"),
    (("派對帽", "生日帽", "聖誕帽"), "hat.type", "party"),
    (("毛帽", "毛線帽", "針織帽"), "hat.type", "beanie"),
    (("花圈", "花冠"), "hat.type", "flower_crown"),
    (("海盜帽", "船長帽"), "hat.type", "pirate"),
    (("不戴帽", "沒有帽子", "不要帽子"), "hat.type", "none"),
    # 手上拿的
    (("劍", "寶劍", "武士刀", "刀子"), "hold.type", "sword"),
    (("魔杖", "法杖", "魔法棒", "仙女棒"), "hold.type", "wand"),
    (("氣球",), "hold.type", "balloon"),
    (("冰淇淋", "甜筒", "霜淇淋"), "hold.type", "icecream"),
    (("書本", "拿著書", "抱著書", "看書", "一本書", "書"), "hold.type", "book"),
    (("星星",), "hold.type", "star"),
    (("平底鍋", "鍋子", "鍋鏟"), "hold.type", "pan"),
    (("魚", "小魚", "鯛魚燒"), "hold.type", "fish"),
    (("紅蘿蔔", "胡蘿蔔", "蘿蔔"), "hold.type", "carrot"),
    (("花朵", "一朵花", "拿著花", "抱著花", "捧著花", "鮮花", "玫瑰", "向日葵", "花束"), "hold.type", "flower"),
    (("棒棒糖", "糖果"), "hold.type", "lollipop"),
    (("雨傘", "撐傘", "傘"), "hold.type", "umbrella"),
    (("蛋糕", "杯子蛋糕"), "hold.type", "cake"),
    (("杯子", "咖啡", "茶杯", "馬克杯"), "hold.type", "cup"),
    (("盾牌", "盾"), "hold.type", "shield"),
    (("布偶", "玩偶", "娃娃", "小熊布偶", "泰迪熊"), "hold.type", "plush"),
    (("法杖", "權杖", "手杖"), "hold.type", "staff"),
    (("空手", "什麼都沒拿"), "hold.type", "none"),
    # 配件
    (("圍巾", "領巾"), "extras+", "scarf"),
    (("眼鏡", "大眼鏡", "圓眼鏡", "墨鏡"), "extras+", "glasses"),
    (("背包", "書包", "後背包"), "extras+", "backpack"),
    (("蝴蝶結", "緞帶", "髮帶"), "extras+", "bow"),
    (("惡魔翅膀", "蝙蝠翅膀", "龍翅膀", "黑翅膀"), "extras+", "wings_devil"),
    (("天使翅膀", "翅膀", "羽翼"), "extras+", "wings_angel"),
    (("披風", "斗篷"), "extras+", "cape"),
    (("眼罩",), "extras+", "eyepatch"),
    # 髮型
    (("雙馬尾",), "hair.style", "twin_tails"),
    (("馬尾", "單馬尾"), "hair.style", "ponytail"),
    (("短髮", "短頭髮"), "hair.style", "short"),
    (("長髮", "長頭髮", "長直髮", "大波浪"), "hair.style", "long"),
    (("鮑伯頭", "妹妹頭", "短鮑伯", "西瓜皮"), "hair.style", "bob"),
    (("包包頭", "丸子頭", "髮髻"), "hair.style", "bun"),
    (("雙丸子", "雙包包", "雙丸子頭", "雙包頭"), "hair.style", "double_bun"),
    (("刺刺頭", "刺蝟頭", "爆炸頭", "沖天髮"), "hair.style", "spiky"),
    (("鬃毛",), "hair.style", "mane"),
    (("光頭", "沒有頭髮"), "hair.style", "none"),
    # 耳朵 / 尾巴 / 角
    (("貓耳", "貓耳朵"), "ears", "cat"),
    (("兔耳", "兔耳朵"), "ears", "bunny"),
    (("狐狸耳", "狐耳"), "ears", "fox"),
    (("熊耳", "熊耳朵", "圓耳朵"), "ears", "bear"),
    (("狗耳", "垂耳"), "ears", "dog"),
    (("精靈耳", "尖耳朵", "尖耳"), "ears", "elf"),
    (("狐狸尾巴", "大尾巴", "蓬鬆尾巴"), "tail", "fox"),
    (("惡魔尾巴",), "tail", "devil"),
    (("恐龍尾巴",), "tail", "dino"),
    (("尾巴",), "tail", "cat"),
    (("人魚尾", "魚尾"), "legs", "mermaid"),
    (("惡魔角", "小角", "牛角", "長角", "頭上有角"), "horn", "devil"),
    (("獨角",), "horn", "unicorn"),
    (("龍角",), "horn", "dragon"),
    (("天線",), "horn", "antenna"),
    # 姿勢
    (("揮手", "打招呼", "招手"), "pose", "wave"),
    (("比耶", "勝利手勢", "剪刀手", "比YA", "YA"), "pose", "peace"),
    (("叉腰", "雙手叉腰"), "pose", "hips"),
    (("舉手", "歡呼", "萬歲", "雙手舉高", "舉高"), "pose", "cheer"),
    (("站著", "站好", "立正"), "pose", "stand"),
    (("抱著", "懷裡", "捧著"), "pose", "hug"),
    # 表情
    (("星星眼", "亮晶晶", "閃亮", "水汪汪"), "face.eyes", "sparkle"),
    (("笑瞇瞇", "瞇眼", "瞇瞇眼", "開心", "快樂", "幸福"), "face.eyes", "happy"),
    (("閉眼", "閉著眼", "睡覺", "想睡", "睏"), "face.eyes", "closed"),
    (("眨眼", "拋媚眼"), "face.eyes", "wink"),
    (("愛睡", "睡眼", "愛睏", "打瞌睡", "半睡"), "face.eyes", "sleepy"),
    (("生氣", "很兇", "兇巴巴", "憤怒", "氣呼呼"), "face.eyes", "angry"),
    (("哭", "哭哭", "流淚", "難過", "傷心"), "face.eyes", "cry"),
    (("嘟嘴",), "face.mouth", "pout"),
    (("大笑", "張嘴", "驚訝", "哈哈"), "face.mouth", "open"),
    (("微笑", "笑"), "face.mouth", "smile"),
    (("貓嘴",), "face.mouth", "cat"),
    (("面無表情", "無表情", "冷酷", "酷酷"), "face.mouth", "flat"),
    (("害羞", "臉紅", "腮紅"), "face.blush", True),
    (("不要腮紅", "沒有腮紅"), "face.blush", False),
    # 其他
    (("條紋",), "outfit.pattern", "stripes"),
    (("圓點", "點點", "水玉"), "outfit.pattern", "dots"),
    # 身形 / 體型 / 頭形
    (("趴著", "四腳", "四隻腳", "四腳站"), "form", "quad"),
    (("坐著", "坐姿", "蹲坐", "乖乖坐"), "form", "sit"),
    (("圓滾滾", "一團", "糰子", "麻糬", "球狀"), "form", "round"),
    (("兩腳站", "雙腳站立", "擬人"), "form", "biped"),
    (("胖嘟嘟", "胖胖", "圓胖", "肥肥", "肉肉", "胖"), "build", "chubby"),
    (("瘦瘦", "瘦長", "苗條", "纖細", "瘦"), "build", "slim"),
    (("高挑", "長腿", "修長", "高個子", "大長腿"), "build", "tall"),
    (("迷你", "小不點", "矮矮", "矮個子", "嬌小"), "build", "tiny"),
    (("壯碩", "肌肉", "強壯", "魁梧", "壯壯", "壯"), "build", "buff"),
    (("蛋頭", "長臉", "瓜子臉"), "head_shape", "egg"),
    (("大餅臉", "寬臉", "扁臉", "方臉"), "head_shape", "wide"),
    (("圓臉", "圓頭"), "head_shape", "round"),
    (("超大頭",), "head", 1.18),
    (("大頭",), "head", 1.1),
    (("小頭",), "head", 0.92),
    (("不要底座", "沒有底座", "無底座", "不用底座"), "base", False),
    (("愛心底座", "心形底座", "愛心形底座"), "base_shape", "heart"),
    (("星星底座", "星形底座", "星型底座"), "base_shape", "star"),
    (("方形底座", "方底座", "正方形底座", "方型底座"), "base_shape", "square"),
    (("圓形底座", "圓底座"), "base_shape", "round"),
    (("鑰匙圈", "吊飾", "掛環", "鑰匙環"), "keyring", True),
    (("磁鐵", "冰箱貼", "磁吸"), "magnet", True),
    (("底座", "有底座"), "base", True),
]
# 帶顏色的部位: 顏色字緊接在這些字前面 (例如「金色頭髮」「藍眼睛」)
COLOR_TARGETS = [
    (("頭髮", "髮色", "髮", "毛髮", "鬃毛"), "hair.color"),
    (("眼睛", "眼珠", "瞳"), "face.eye_color"),
    (("皮膚", "膚色", "毛色", "身體"), "skin"),
    (("鞋子", "鞋", "靴子"), "shoes"),
]

# 各種帽子 / 手持物的預設顏色 (None = 隨機)
HAT_COLOR = {"crown": "#E3B341", "straw": "#E8C77A", "chef": "#F5F5F5", "helmet": "#C3C9CF", "pirate": "#2A2A2A",
             "flower_crown": "#43A047"}
HOLD_COLOR = {"sword": "#C3C9CF", "wand": "#6D4C41", "balloon": None, "icecream": "#F48FB1", "book": None,
              "star": "#FDD835", "pan": "#2A2A2A", "fish": "#81D4FA", "carrot": "#FB8C00", "flower": "#EC407A",
              "lollipop": "#F48FB1", "umbrella": None, "cake": "#F48FB1", "cup": "#F5F5F5", "shield": "#1E88E5",
              "plush": "#C69C72", "staff": "#7E57C2"}
HUG_ITEMS = ("plush", "cake", "book", "star")  # 這些東西常常是「抱著」的


# ---------------------------------------------------------------- 工具
def _get(d, path, default=None):
    for k in path.split("."):
        if not isinstance(d, dict) or k not in d:
            return default
        d = d[k]
    return d


def _set(d, path, v):
    ks = path.split(".")
    for k in ks[:-1]:
        d = d.setdefault(k, {})
    d[ks[-1]] = v


def hex_ok(s):
    return isinstance(s, str) and re.fullmatch(r"#[0-9A-Fa-f]{6}", s) is not None


def _rgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


def color_name(h):
    """hex -> 最接近的中文顏色名"""
    if not hex_ok(h):
        return ""
    r = _rgb(h)
    return min(COLORS, key=lambda c: sum((a - b) ** 2 for a, b in zip(_rgb(c[1]), r)))[0]


def shade(h, f):
    """變亮 (f > 0) 或變暗 (f < 0)"""
    r = _rgb(h)
    r = [int(c + (255 - c) * f) if f > 0 else int(c * (1 + f)) for c in r]
    return "#%02X%02X%02X" % tuple(max(0, min(255, c)) for c in r)


def subject_by_name(name):
    return next((s for s in SUBJECTS if s[1] == name or name in s[0]), None)


# ---------------------------------------------------------------- 補齊 / 隨機
def _random_fill(spec, fixed, r, sparse=False):
    """把 fixed 以外的欄位隨機補上 (fixed: 使用者或角色預設已經決定的路徑)。
    sparse: 照描述捏的時候, 描述沒提到的帽子 / 手持物 / 配件就不要亂加"""
    def put(path, value):
        if path not in fixed:
            _set(spec, path, value)

    animal = spec.get("kind") == "animal"
    put("skin", r.choice(["#F5F5F5", "#F2C28B", "#A1714F", "#9E9E9E"]) if animal else r.choice(SKIN_TONES))
    put("hair.style", "none" if animal else r.choice(GIRL_HAIR + BOY_HAIR))
    put("hair.color", r.choice(HAIR_COLORS))
    put("ears", "none")
    put("tail", "none")
    put("horn", "none")
    put("muzzle", "none")
    put("belly", animal and r.random() < 0.4)
    put("face.eyes", r.choices(["round", "sparkle", "happy", "closed", "wink", "sleepy", "angry", "cry"],
                               [6, 4, 3, 1, 1, 1, 0.5, 0.3])[0])
    put("face.mouth", r.choices(["smile", "open", "cat", "flat", "pout"], [5, 3, 1 + 3 * animal, 1, 0.5])[0])
    put("face.blush", r.random() < 0.75)
    put("face.eye_color", r.choice(EYE_COLORS))
    put("face.patch", False)
    types = [k for k, _ in OPTIONS["outfit.type"]]
    put("outfit.type", r.choice(["plain", "hoodie", "plain", "overalls", "dress", "apron"] if animal else types))
    put("outfit.color", r.choice(CLOTH_COLORS))
    oc = spec["outfit"]["color"]
    put("outfit.accent", r.choice([c for c in CLOTH_COLORS + ["#F5F5F5"] * 3 if c != oc]))
    put("outfit.pattern", "none" if sparse else r.choices(["none", "stripes", "dots"], [7, 1.5, 1.5])[0])
    put("shoes", r.choice(["#6D4C41", "#2A2A2A", "#F5F5F5", spec["outfit"]["accent"]]))
    put("hat.type", "none" if sparse or r.random() < 0.5 else r.choice([k for k, _ in OPTIONS["hat.type"][1:]]))
    put("hat.color", HAT_COLOR.get(_get(spec, "hat.type")) or r.choice(CLOTH_COLORS))
    put("hold.type", "none" if sparse or r.random() < 0.45 else r.choice([k for k, _ in OPTIONS["hold.type"][1:]]))
    put("hold.color", HOLD_COLOR.get(_get(spec, "hold.type")) or r.choice(CLOTH_COLORS))
    if "extras" not in fixed:
        pool = ["scarf", "glasses", "backpack", "bow", "cape", "eyepatch"]
        spec["extras"] = [] if sparse else r.sample(pool, r.choices([0, 1, 2], [4, 4, 1])[0])
    if _get(spec, "hold.type") in HUG_ITEMS and r.random() < 0.6:
        put("pose", "hug")
    put("pose", r.choice([k for k, _ in OPTIONS["pose"] if k != "hug"]))
    put("legs", "legs")
    put("form", r.choices(["biped", "sit", "quad", "round"], [4, 3, 3, 1])[0] if animal else "biped")
    put("build", r.choices([k for k, _ in OPTIONS["build"]], [4, 2, 1.5, 1, 1.5, 1])[0])
    put("head_shape", r.choices(["round", "egg", "wide"], [5, 2, 2])[0])
    big = spec.get("build") == "tiny"
    put("head", round(r.uniform(1.08, 1.2) if big else r.uniform(0.92, 1.12), 2))
    put("base", True)


def _apply_preset(spec, fixed, preset, r):
    """角色預設: 清單值 = 從中隨機挑一個; extras 是加進清單"""
    for path, v in preset.items():
        if path in fixed:
            continue
        if path == "extras":
            spec["extras"] = list(dict.fromkeys(list(spec.get("extras") or []) + list(v)))
            fixed.add("extras")
            continue
        if path == "ears_color":
            spec["ears_color"] = v
            continue
        _set(spec, path, r.choice(v) if isinstance(v, list) else v)
        fixed.add(path)


SHAPE_TYPES = {"sphere": "球", "box": "方塊", "cylinder": "圓柱", "cone": "圓錐", "capsule": "膠囊", "torus": "甜甜圈",
               "star": "星星", "heart": "愛心", "hemisphere": "半球", "pyramid": "金字塔", "wedge": "三角柱", "diamond": "菱形",
               "drop": "水滴", "moon": "月亮", "text": "文字", "cloud": "雲朵", "flower": "花", "bone": "骨頭", "bow": "蝴蝶結"}


def base_text_from(text):
    """描述裡的底座刻字: 「刻上小美」「底座寫 Happy」「刻字：生日快樂」「刻著『小咪』」 -> 文字 (沒有就空字串)"""
    import re
    m = re.search(r"(?:刻字|刻上|刻著|刻|寫上|寫著|印上|印著)[：:\s]*[「『\"“']?([^」』\"”'，,。；;\n]{1,12})", text or "")
    return m.group(1).strip() if m else ""


def normalize(spec, seed=None, sparse=None):
    """補齊缺少的欄位 (用 seed 隨機), 修正不合法的值。回傳新的 spec。"""
    spec = _deep_copy(spec or {})
    seed = spec.get("seed", seed)
    if not isinstance(seed, int):
        seed = random.randrange(1, 10 ** 6)
    spec["seed"] = seed
    r = random.Random(seed * 7919 + 13)
    fixed = set()

    def walk(d, pre=""):
        for k, v in d.items():
            p = pre + k
            if isinstance(v, dict):
                walk(v, p + ".")
            else:
                fixed.add(p)
    walk(spec)
    fixed.discard("seed")
    if sparse is None:
        sparse = bool(spec.get("from_desc"))
    _random_fill(spec, fixed, r, sparse)
    # 修正: 不合法的選項換回預設值
    for path, opts in OPTIONS.items():
        if path == "extras":
            continue
        vals = [k for k, _ in opts]
        if _get(spec, path) not in vals:
            _set(spec, path, vals[0])
    spec["extras"] = [e for e in dict.fromkeys(spec.get("extras") or []) if e in LABEL["extras"]]
    for path in ("skin", "hair.color", "face.eye_color", "outfit.color", "outfit.accent", "shoes", "hat.color", "hold.color"):
        if not hex_ok(_get(spec, path)):
            _set(spec, path, "#888888")
    try:
        spec["head"] = max(0.85, min(1.25, float(spec.get("head", 1.0))))
    except (TypeError, ValueError):
        spec["head"] = 1.0
    spec["base"] = bool(spec.get("base", True))
    # 底座加工: 形狀、刻字 (最多 12 個字)、磁鐵孔; 頭頂鑰匙圈掛環
    if spec.get("base_shape") not in [k for k, _ in OPTIONS["base_shape"]]:
        spec["base_shape"] = "round"
    if spec.get("base_text_mode") not in ("emboss", "engrave"):
        spec["base_text_mode"] = "emboss"
    spec["base_text"] = str(spec.get("base_text") or "").replace("\n", " ").strip()[:12]
    spec["magnet"] = bool(spec.get("magnet", False))
    # 造型編輯: 部位大小 (0.5~1.8 倍) 與自己加的形狀 (最多 40 個)
    tw = {}
    for k, v in (spec.get("tweak") or {}).items():
        if k in ("ears", "tail", "horn", "hat", "hold", "extras"):
            try:
                tw[k] = round(max(0.5, min(1.8, float(v))), 3)
            except (TypeError, ValueError):
                pass
    spec["tweak"] = tw
    shapes = []
    for sh in (spec.get("shapes") or [])[:40]:
        try:
            if sh.get("type") not in SHAPE_TYPES:
                continue
            pos = [max(-3.0, min(3.0, float(x))) for x in sh["pos"]][:3]
            st = [max(0.2, min(5.0, float(x))) for x in (sh.get("stretch") or (1, 1, 1))][:3]
            rot = [max(-360.0, min(360.0, float(x))) for x in (sh.get("rot") or (0, 0, 0))][:3]
            if len(pos) != 3 or len(st) != 3 or len(rot) != 3:
                continue
            shapes.append({"type": sh["type"], "text": str(sh.get("text") or "Hi")[:12] if sh["type"] == "text" else "",
                           "pos": pos, "size": max(0.01, min(1.0, float(sh.get("size", 0.08)))),
                           "stretch": st, "rot": rot, "color": sh.get("color") if hex_ok(sh.get("color")) else "#F48FB1",
                           "op": "cut" if sh.get("op") == "cut" else "add", "blend": bool(sh.get("blend"))})
        except (TypeError, ValueError, KeyError):
            continue
    spec["shapes"] = shapes
    spec["keyring"] = bool(spec.get("keyring", False))
    spec["belly"] = bool(spec.get("belly", False))
    spec["shell"] = bool(spec.get("shell", False))
    # 身形的限制: 人一定站著; 沒有手的身形不拿東西、不擺姿勢、不穿衣服
    if spec["kind"] != "animal":
        spec["form"] = "biped"
    form = spec["form"]
    if form != "biped":
        spec["hold"]["type"] = "none"
        spec["pose"] = "stand"
        spec["legs"] = "legs"
        ok = FORM_EXTRAS[form]
        spec["extras"] = [e for e in spec["extras"] if e in ok]
    if form in FLAT_FORMS:
        spec["build"] = "standard"
    if form in ("fish", "snake"):
        spec["tail"] = "none"
        spec["hair"]["style"] = "none"
    spec["face"]["blush"] = bool(spec["face"].get("blush"))
    spec["face"]["patch"] = bool(spec["face"].get("patch"))
    if not spec.get("subject"):
        spec["subject"] = "動物" if spec["kind"] == "animal" else "角色"
    if not hex_ok(spec.get("ears_color")):
        spec["ears_color"] = ""
    return spec


def _deep_copy(d):
    if isinstance(d, dict):
        return {k: _deep_copy(v) for k, v in d.items()}
    if isinstance(d, list):
        return [_deep_copy(v) for v in d]
    return d


def random_spec(seed=None):
    seed = seed if isinstance(seed, int) else random.randrange(1, 10 ** 6)
    r = random.Random(seed)
    words, zh, en, preset = r.choice(SUBJECTS)
    spec = {"seed": seed, "subject": zh, "en": en}
    fixed = set()
    _apply_preset(spec, fixed, preset, r)
    # 預設值以外的部分交給 normalize 隨機補
    return normalize(spec)


# ---------------------------------------------------------------- 解析中文描述
_ALL_WORDS = sorted(
    [(w, "subject", s) for s in SUBJECTS for w in s[0]]
    + [(w, path, v) for ws, path, v in KEYWORDS for w in ws]
    + [(w, "color:" + path, None) for ws, path in COLOR_TARGETS for w in ws],
    key=lambda t: -len(t[0]))
_TOKEN_PATHS = ("outfit.type", "hat.type", "hold.type", "hair.style", "extras+", "subject")


def _color_before(text, i):
    """text[i] 前面緊接的顏色字 (中間可以有「色」「的」) -> (hex, 起點) 或 None"""
    j = i
    for pat in ("圓點", "點點", "條紋", "格子", "水玉"):  # 「粉紅色圓點洋裝」: 顏色和衣服之間隔著花紋字
        if text[max(0, j - len(pat)):j] == pat:
            j -= len(pat)
    while j > 0 and text[j - 1] in "色的 ":
        j -= 1
    for w, h in COLOR_WORDS:
        if j >= len(w) and text[j - len(w):j] == w:
            return h, j - len(w)
    return None


def parse_detail(text):
    """用關鍵字字典比對描述。回傳 dict:
       explicit  {路徑: 值}  描述裡明確提到的 (最可靠)
       extras    [配件]
       subj      SUBJECTS 裡的主題 (或 None), subj_color / loose: 主題前的顏色、沒對到部位的顏色
       found     辨識到的詞 (給介面顯示)"""
    t = (text or "").replace("Ｑ", "Q")
    t = re.sub(r"[Qq]\s*版(的)?", "  ", t)
    engraved = base_text_from(t)  # 底座刻字: 先抽出來並遮掉, 免得「刻上小貓」被當成貓
    if engraved:
        m = re.search(r"(?:刻字|刻上|刻著|刻|寫上|寫著|印上|印著)[：:\s]*[「『\"“']?" + re.escape(engraved) + r"[」』\"”']?", t)
        if m:
            t = t[:m.start()] + " " * (m.end() - m.start()) + t[m.end():]
    buf = list(t)
    explicit, found, extras, colors = {}, [], [], {}
    if engraved:
        explicit["base_text"] = engraved
        explicit["base"] = True
        found.append(f"刻字「{engraved}」")
    subj, subj_color = None, None
    all_subj = []

    def blank(a, b):
        for k in range(a, b):
            buf[k] = "\0"

    for w, path, v in _ALL_WORDS:
        s = "".join(buf)
        start = 0
        while True:
            i = s.find(w, start)
            if i < 0:
                break
            start = i + len(w)
            c = _color_before(s, i)
            if path == "subject":
                # 「抱著她的黑貓」: 抱著 / 拿著 後面的動物是手上的東西, 不是角色本身
                clause = re.split(r"[，,。、；;]", t[:i])[-1]  # 看原文 (關鍵字已經被遮掉了)
                held = v[3].get("kind") == "animal" and bool(re.search(r"(抱|拿|牽|捧|揹)著?[^抱拿牽捧揹]*$", clause))
                if v not in [x[0] for x in all_subj]:
                    all_subj.append((v, held, c[0] if c else None))
                if held:
                    if c:
                        explicit.setdefault("hold.color", c[0])
                    found.append(w if not c else s[c[1]:i].replace("\0", "") + w)
                    blank(c[1] if c else i, i + len(w))  # 遮掉, 免得「小狗」裡的「狗」又被認成主角
                    s = "".join(buf)
                    continue
                if subj is not None:
                    continue
                subj = v
                if c:
                    subj_color = c[0]
            elif path.startswith("color:"):
                if not c:
                    continue
                colors[path[6:]] = c[0]
            elif path == "extras+":
                if v not in extras:
                    extras.append(v)
            else:
                explicit[path] = v
                if c and path == "outfit.type":  # 顏色和衣服之間的花紋字
                    span = s[c[1]:i]
                    if any(w2 in span for w2 in ("圓點", "點點", "水玉")):
                        explicit["outfit.pattern"] = "dots"
                    elif any(w2 in span for w2 in ("條紋", "格子")):
                        explicit["outfit.pattern"] = "stripes"
                if c and path in ("outfit.type", "hat.type", "hold.type", "hair.style"):
                    colors[{"outfit.type": "outfit.color", "hat.type": "hat.color", "hold.type": "hold.color",
                            "hair.style": "hair.color"}[path]] = c[0]
            found.append(w if not c else s[c[1]:i].replace("\0", "") + w)
            blank(c[1] if c else i, i + len(w))
            s = "".join(buf)
    s = "".join(buf)
    loose = None  # 沒被用掉的顏色字: 「全身粉紅色」
    for w, h in COLOR_WORDS:
        if w in s:
            loose = h
            found.append(w + "色")
            break
    explicit.update(colors)
    # 「狐狸妹妹」「貓耳女孩」: 人物 + 動物 -> 人物, 加上那種動物的耳朵和尾巴
    generic = ("girl", "boy")  # 「太空人小男孩」: 具體的角色 (太空人) 比 男孩 / 女孩 優先
    held_animals = [(x, hc) for x, h, hc in all_subj if h and x[3].get("kind") == "animal"]
    all_subj = [x for x, h, _ in all_subj if not h]
    # 「拿著魚的貓」: 手上已經拿了別的東西, 又沒有其他主角 -> 這隻動物是主角
    if not all_subj and held_animals and "hold.type" in explicit:
        subj, hc = held_animals.pop(0)
        all_subj = [subj]
        if hc and explicit.get("hold.color") == hc:
            explicit.pop("hold.color")
            subj_color = hc
    # 只說「魚」(沒有拿、抱): 是一條魚, 不是拿著魚
    if not all_subj and explicit.get("hold.type") == "fish" and not re.search("[拿抱握舉捧提叼吃端]", t):
        explicit.pop("hold.type")
        subj = subject_by_name("金魚")
        all_subj = [subj]
    humans = sorted([x for x in all_subj if x[3].get("kind") == "human"], key=lambda x: x[2] in generic)
    if len(humans) > 1 and subj in humans:
        subj = humans[0]
    animals = [x for x in all_subj if x[3].get("kind") == "animal"]
    if humans and animals:
        subj = humans[0]
        for k in ("ears", "tail"):
            v = animals[0][3].get(k)
            if isinstance(v, str) and v != "none" and k not in explicit:
                explicit[k] = v
        subj_color = subj_color if subj_color else None
    if held_animals:  # 抱著的動物 -> 那種動物的布偶 (耳朵跟著那種動物)
        ears = held_animals[0][0][3].get("ears", "bear")
        explicit.setdefault("hold.type", "plush")
        explicit.setdefault("hold.ears", ears if isinstance(ears, str) and ears != "none" else "bear")
        explicit.setdefault("pose", "hug")
    return {"explicit": explicit, "extras": extras, "subj": subj, "subj_color": subj_color, "loose": loose,
            "found": found, "text": text or ""}


def assemble(det, llm=None, seed=None):
    """字典結果 (det) + 語言模型結果 (llm: {路徑: 值}) -> 完整 spec。
    優先順序: 描述裡明確的關鍵字 > 語言模型 > 角色預設 > 隨機。"""
    seed = seed if isinstance(seed, int) else random.randrange(1, 10 ** 6)
    r = random.Random(seed)
    llm = dict(llm or {})
    spec = {"seed": seed}
    fixed = set()

    def put(path, v):
        if path not in fixed and v is not None:
            _set(spec, path, v)
            fixed.add(path)

    subj = det["subj"]
    llm_subject = llm.pop("subject", None)
    if not subj and llm_subject:
        subj = subject_by_name(llm_subject)
        if not subj:  # 語言模型給的名字不在預設裡: 用它的名字, 但找名字裡認得的詞
            subj = next((s for s in SUBJECTS for w in s[0] if w in llm_subject), None)
    llm.pop("extras", None)  # 配件靠字典 (小模型常亂加)
    llm_extras = []
    text = det.get("text", "")
    preset_keys = set(subj[3]) if subj else set()
    kind_guess = (subj[3].get("kind") if subj else None) or llm.get("kind") or "human"
    cues = {"hold.": "拿抱握舉捧撐提煎吃揮端持", "hat.": "帽冠戴盔", "outfit.type": "穿衣裝裙服袍褲"}
    for p in list(llm):
        if p in preset_keys:  # 角色預設比小模型可靠 (耳朵、尾巴、毛色…)
            llm.pop(p)
        elif kind_guess == "human" and p in ("tail", "muzzle", "horn", "ears"):
            llm.pop(p)
        elif kind_guess == "animal" and p == "hair.style":
            llm.pop(p)
        elif p == "hair.style" and llm[p] == "none":
            llm.pop(p)
        else:
            for pre, cs in cues.items():
                if p.startswith(pre) and not any(ch in text for ch in cs):
                    llm.pop(p)
                    break
    # 1. 明確關鍵字
    for p, v in det["explicit"].items():
        put(p, v)
    # 2. 語言模型
    for p, v in llm.items():
        put(p, v)
    # 「抱著她的黑貓」: 抱著東西卻沒提到抱什麼 (在角色預設之前, 不會被預設的魔杖蓋掉) -> 抱一隻布偶 (顏色用描述裡第二個主題前的顏色)
    if _get(spec, "pose") == "hug" and _get(spec, "hold.type") in (None, "none"):
        put("hold.type", "plush")
        m = re.search(r"抱著[^，,。]*?(" + "|".join(w for w, _ in COLOR_WORDS) + r")色?", text)
        if m:
            put("hold.color", dict(COLOR_WORDS)[m.group(1)])
    # 主題前的顏色 (「紫色貓咪」) 是明確指定的, 要在角色預設 (貓咪的毛色) 之前
    if det["subj_color"]:
        kind0 = (subj[3].get("kind") if subj else None) or spec.get("kind") or "human"
        put("skin" if kind0 == "animal" else "outfit.color", det["subj_color"])
    # 要拿東西、擺姿勢、穿衣服 -> 需要手和身體: 站立的身形 (「拿著魚的貓」「穿雨衣的柴犬」)
    if "form" not in fixed and ((_get(spec, "hold.type") not in (None, "none")) or
                                (_get(spec, "pose") not in (None, "stand")) or "outfit.type" in fixed):
        put("form", "biped")
    # 3. 主題預設
    if subj:
        words, zh, en, preset = subj
        spec["subject"], spec["en"] = (llm_subject if llm_subject and not det["subj"] else zh), en
    else:
        kind = spec.get("kind") or ("animal" if any(p in fixed for p in ("ears", "tail")) else "human")
        preset = {"kind": kind}
        spec["subject"] = llm_subject or ("動物" if kind == "animal" else "角色")
        spec["en"] = "animal" if kind == "animal" else "chibi"
    _apply_preset(spec, fixed, preset, r)
    kind = spec.get("kind", "human")
    extras = list(dict.fromkeys(list(spec.get("extras") or []) + det["extras"] + list(llm_extras)))
    if extras:
        spec["extras"] = extras
        fixed.add("extras")
    # 4. 主題前的顏色、沒對到部位的顏色
    if det["subj_color"]:
        put("skin" if kind == "animal" else "outfit.color", det["subj_color"])
    if det["loose"]:
        put("outfit.color" if "outfit.color" not in fixed else "hair.color", det["loose"])
    if "hat.type" in fixed and "hat.color" not in fixed and HAT_COLOR.get(_get(spec, "hat.type")):
        put("hat.color", HAT_COLOR[_get(spec, "hat.type")])
    if "hold.type" in fixed and "hold.color" not in fixed and HOLD_COLOR.get(_get(spec, "hold.type")):
        put("hold.color", HOLD_COLOR[_get(spec, "hold.type")])
    # 只有 fixed 的值保留, 其他交給 normalize 隨機
    keep = {"seed": seed, "subject": spec["subject"], "en": spec["en"], "from_desc": True}
    for p in fixed:
        _set(keep, p, _get(spec, p) if p != "extras" else spec["extras"])
    if spec.get("ears_color"):
        keep["ears_color"] = spec["ears_color"]
    return normalize(keep)


def parse(text, seed=None):
    """中文描述 -> (spec, 辨識到的詞清單)。只用關鍵字字典; 沒提到的部分用 seed 隨機補上。"""
    det = parse_detail(text)
    return assemble(det, None, seed), det["found"]


def merge_llm(text, llm_paths, seed=None):
    """描述 + 語言模型的結果 -> spec"""
    return assemble(parse_detail(text), llm_paths, seed)

# ---------------------------------------------------------------- 描述 / 檔名
def describe(spec):
    s = spec
    parts = []
    head = ""
    if s["hair"]["style"] not in ("none",):
        head = f"{color_name(s['hair']['color'])}色{LABEL['hair.style'][s['hair']['style']]}的"
    parts.append(f"{head}Q版{s.get('subject') or '角色'}")
    form = s.get("form", "biped")
    if s.get("build", "standard") != "standard":
        parts[-1] = LABEL["build"][s["build"]] + "的" + parts[-1]
    if s["kind"] == "animal" and form != "biped":
        parts.append(f"{color_name(s['skin'])}色")
        if form in ("sit", "quad", "round"):
            parts.append({"sit": "乖乖坐著", "quad": "四腳站著", "round": "圓滾滾一團"}[form])
    elif s["kind"] == "animal" and s.get("belly"):
        parts.append(f"{color_name(s['skin'])}色的毛")
    else:
        parts.append(f"穿著{color_name(s['outfit']['color'])}色{LABEL['outfit.type'][s['outfit']['type']]}")
    if s["hat"]["type"] != "none":
        parts.append(f"戴著{color_name(s['hat']['color'])}色{LABEL['hat.type'][s['hat']['type']]}")
    if s["hold"]["type"] != "none":
        parts.append(f"拿著{LABEL['hold.type'][s['hold']['type']]}")
    for e in s.get("extras") or []:
        parts.append(("戴著" if e in ("scarf", "glasses", "bow") else "有") + LABEL["extras"][e])
    ex = s.get("face", {}).get("eyes")
    if ex in ("wink", "sleepy", "angry", "cry", "happy", "sparkle"):
        parts.append({"wink": "眨眼", "sleepy": "睡眼惺忪", "angry": "氣呼呼", "cry": "哭哭", "happy": "笑瞇瞇",
                      "sparkle": "眼睛亮晶晶"}[ex])
    if form == "biped":
        parts.append(LABEL["pose"][s["pose"]])
    if s.get("base") and s.get("base_shape", "round") != "round":
        parts.append(f"{LABEL['base_shape'][s['base_shape']]}底座")
    if s.get("base") and s.get("base_text"):
        parts.append(f"底座{'凹刻' if s.get('base_text_mode') == 'engrave' else '浮雕'}「{s['base_text']}」")
    if s.get("keyring"):
        parts.append("鑰匙圈掛環")
    if s.get("base") and s.get("magnet"):
        parts.append("底座有磁鐵孔")
    return "，".join(parts)


def slug(spec):
    """檔名用的短名字"""
    s = spec
    bits = [s.get("en") or "chibi"]
    if s["hat"]["type"] != "none":
        bits.append(s["hat"]["type"])
    if s["hold"]["type"] != "none":
        bits.append(s["hold"]["type"])
    return re.sub(r"[^a-z0-9_]+", "", "_".join(bits).lower()) or "chibi"


if __name__ == "__main__":  # 簡單測試: python spec.py 描述...
    import json
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    for text in sys.argv[1:] or ["戴巫師帽拿魔杖的紫色貓咪", "粉紅色雙馬尾穿藍色洋裝的女孩，揮手", "金髮騎士"]:
        sp, f = parse(text, seed=1)
        print(text, "->", f)
        print("   ", describe(sp))
    print(json.dumps(random_spec(3), ensure_ascii=False))
