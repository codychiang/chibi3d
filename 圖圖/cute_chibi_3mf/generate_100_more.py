"""Generate 100 additional unique detailed chibi 3MF models (detail_101 through detail_200)."""

from detailed_composer import build_detailed_model

SPECIES = [
    ("cat",     "Cat"),
    ("bunny",   "Bunny"),
    ("bear",    "Bear"),
    ("shiba",   "Shiba"),
    ("fox",     "Fox"),
    ("panda",   "Panda"),
    ("penguin", "Penguin"),
    ("frog",    "Frog"),
    ("duck",    "Duck"),
    ("girl",    "Girl"),
]

# 10 curated themes per batch x 10 species = 100 unique combinations
THEMES = [
    ("stargazer",   "Stargazer",   "cape",     "witch",        "telescope",  "stars",        ("#3D2C6D", "#FFD166", "#48CAE4", "#D8CCFF")),
    ("patissier",   "Patissier",   "apron",    "chef",         "icecream",   "flowers",      ("#FFAFCC", "#E63946", "#FFD166", "#FFE5EC")),
    ("rockstar",    "Rockstar",    "hoodie",   "headphones",   "guitar",     "stars",        ("#2B2D42", "#FF70A6", "#4CC9F0", "#8D99AE")),
    ("botanist",    "Botanist",    "overalls", "straw",        "bouquet",    "mushrooms",    ("#606C38", "#F4D35E", "#FF8FAB", "#D8F3DC")),
    ("champion",    "Champion",    "hoodie",   "crown",        "trophy",     "stepped_gold", ("#1D3557", "#FFD166", "#E63946", "#BDE0FE")),
    ("scholar",     "Scholar",     "tux",      "tophat",       "books",      "stepped_gold", ("#212529", "#FFD166", "#457B9D", "#EDE0D4")),
    ("matsuri",     "Matsuri",     "kimono",   "flower_crown", "lantern",    "coins",        ("#D62828", "#FFD166", "#FF8FAB", "#FFE5A3")),
    ("paladin",     "Paladin",     "armor",    "crown",        "sword",      "stepped_gold", ("#ADB5BD", "#FFD166", "#3A86FF", "#B8C0CC")),
    ("cafe",        "Cafe",        "apron",    "beret",        "boba",       "flowers",      ("#6F4E37", "#FF8FAB", "#FFD166", "#EDE0D4")),
    ("idol",        "Idol",        "dress",    "halo",         "mic",        "stars",        ("#FF758F", "#FFD166", "#4CC9F0", "#FFE5EC")),
]

BODY_COLORS = {
    "cat":     "#FFF8EE",
    "bunny":   "#FFFDF9",
    "bear":    "#C68B59",
    "shiba":   "#E59A54",
    "fox":     "#F77F45",
    "panda":   "#FFFDF9",
    "penguin": "#5B7C99",
    "frog":    "#7ED957",
    "duck":    "#FFE066",
    "girl":    "#FFE5D4",
}


def main():
    idx = 101
    for t_slug, t_title, outfit, hat, prop, base_style, (c_out, c_acc, c_acc2, c_base) in THEMES:
        for sp_key, sp_title in SPECIES:
            fname = f"detail_{idx:03d}_{t_slug}_{sp_key}.3mf"
            title = f"{t_title} {sp_title}"
            palette = (BODY_COLORS[sp_key], c_out, c_acc, c_acc2, c_base)
            build_detailed_model(fname, title, palette, sp_key, outfit, hat, prop, base_style)
            idx += 1


if __name__ == "__main__":
    main()
