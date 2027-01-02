"""Generate Batches 5-20 (detail_21 through detail_100): 80 unique detailed chibi 3MF models."""

import sys
from pathlib import Path

from detailed_composer import build_detailed_model

SPECS = [
    # Batch 5 (21-25)
    ("detail_21_gelato_cat.3mf",      "Gelato Cat",         ("#FFF8EE", "#FFAFCC", "#F4A261", "#4CC9F0", "#FFE5EC"), "cat",     "apron",    "beret",        "icecream",   "flowers"),
    ("detail_22_rock_shiba.3mf",      "Rockstar Shiba",     ("#E59A54", "#2B2D42", "#E63946", "#FFD166", "#8D99AE"), "shiba",   "hoodie",   "headphones",   "guitar",     "stars"),
    ("detail_23_astro_bunny.3mf",     "Stargazer Bunny",    ("#FFFDF9", "#3D2C6D", "#FFD166", "#48CAE4", "#D8CCFF"), "bunny",   "cape",     "witch",        "telescope",  "stars"),
    ("detail_24_scholar_bear.3mf",    "Scholar Bear",       ("#C68B59", "#1D3557", "#FFD166", "#E63946", "#EDE0D4"), "bear",    "tux",      "tophat",       "books",      "stepped_gold"),
    ("detail_25_florist_fox.3mf",     "Florist Fox",        ("#F77F45", "#52B788", "#FF8FAB", "#FFD166", "#D8F3DC"), "fox",     "overalls", "flower_crown", "bouquet",    "flowers"),
    # Batch 6 (26-30)
    ("detail_26_idol_panda.3mf",      "Pop Idol Panda",     ("#FFFDF9", "#FF70A6", "#FFD166", "#4CC9F0", "#FFE5EC"), "panda",   "dress",    "crown",        "mic",        "stars"),
    ("detail_27_boba_frog.3mf",       "Boba Frog",          ("#7ED957", "#F4A261", "#FF758F", "#FFD166", "#E9F7CA"), "frog",    "overalls", "beanie",       "boba",       "mushrooms"),
    ("detail_28_sailor_duck.3mf",     "Sailor Duck",        ("#FFE066", "#1D3557", "#E63946", "#48CAE4", "#BDE0FE"), "duck",    "tux",      "sailor",       "telescope",  "coins"),
    ("detail_29_paladin_penguin.3mf", "Paladin Penguin",    ("#5B7C99", "#CED4DA", "#FFD166", "#3A86FF", "#D6EEFF"), "penguin", "armor",    "crown",        "sword",      "stepped_gold"),
    ("detail_30_santa_bear.3mf",      "Santa Bear",         ("#C68B59", "#D62828", "#E63946", "#FFD166", "#D8F3DC"), "bear",    "cape",     "santa",        "lollipop",   "stars"),
    # Batch 7 (31-35)
    ("detail_31_shrine_fox.3mf",      "Shrine Fox",         ("#F77F45", "#D62828", "#FFD166", "#FF8FAB", "#FFE1C6"), "fox",     "kimono",   "flower_crown", "lantern",    "flowers"),
    ("detail_32_champ_shiba.3mf",     "Champion Shiba",     ("#E59A54", "#E63946", "#FFD166", "#48CAE4", "#FFE5A3"), "shiba",   "hoodie",   "beanie",       "trophy",     "stars"),
    ("detail_33_candy_bunny.3mf",     "Candy Bunny",        ("#FFFDF9", "#FFAFCC", "#A2D2FF", "#FFD166", "#E9D8FD"), "bunny",   "dress",    "beret",        "lollipop",   "flowers"),
    ("detail_34_sweet_cat.3mf",       "Patissier Cat",      ("#FFF8EE", "#FF8FAB", "#E63946", "#FFD166", "#FFE5EC"), "cat",     "apron",    "chef",         "icecream",   "stepped_gold"),
    ("detail_35_angel_girl.3mf",      "Seraph Chibi",       ("#FFE5D4", "#90E0EF", "#FFD166", "#FF8FAB", "#CAF0F8"), "girl",    "dress",    "halo",         "bouquet",    "stars"),
    # Batch 8 (36-40)
    ("detail_36_hoop_penguin.3mf",    "Basketball Penguin", ("#5B7C99", "#FB5607", "#FF9F1C", "#FFD166", "#BDE0FE"), "penguin", "hoodie",   "beanie",       "basketball", "stars"),
    ("detail_37_meadow_frog.3mf",     "Meadow Frog",        ("#7ED957", "#457B9D", "#F4D35E", "#FF8FAB", "#D8F3DC"), "frog",    "overalls", "straw",        "bouquet",    "mushrooms"),
    ("detail_38_royal_cat.3mf",       "Prince Cat",         ("#FFF8EE", "#3D2C6D", "#FFD166", "#E63946", "#D8CCFF"), "cat",     "cape",     "crown",        "sword",      "stepped_gold"),
    ("detail_39_jazz_bear.3mf",       "Jazz Bear",          ("#C68B59", "#212529", "#FFD166", "#E63946", "#EDE0D4"), "bear",    "tux",      "tophat",       "mic",        "coins"),
    ("detail_40_summer_duck.3mf",     "Summer Duck",        ("#FFE066", "#4CC9F0", "#F4D35E", "#FF758F", "#CAF0F8"), "duck",    "apron",    "straw",        "icecream",   "flowers"),
    # Batch 9 (41-45)
    ("detail_41_moon_bunny.3mf",      "Moonlight Bunny",    ("#FFFDF9", "#5E60CE", "#FFD166", "#48CAE4", "#E2D4F0"), "bunny",   "kimono",   "halo",         "lantern",    "stars"),
    ("detail_42_library_panda.3mf",   "Librarian Panda",    ("#FFFDF9", "#6F4E37", "#FFD166", "#52B788", "#EDE0D4"), "panda",   "apron",    "beret",        "books",      "mushrooms"),
    ("detail_43_dj_fox.3mf",          "Synth Fox",          ("#F77F45", "#2B2D42", "#48CAE4", "#FF70A6", "#3A0CA3"), "fox",     "hoodie",   "headphones",   "mic",        "stars"),
    ("detail_44_knight_shiba.3mf",    "Knight Shiba",       ("#E59A54", "#ADB5BD", "#FFD166", "#E63946", "#B8C0CC"), "shiba",   "armor",    "crown",        "sword",      "stepped_gold"),
    ("detail_45_tea_girl.3mf",        "Matcha Maid",        ("#FFE5D4", "#52B788", "#FFD166", "#FF8FAB", "#D8F3DC"), "girl",    "dress",    "flower_crown", "boba",       "flowers"),
    # Batch 10 (46-50)
    ("detail_46_winter_cat.3mf",      "Winter Cat",         ("#FFF8EE", "#E63946", "#2A9D8F", "#FFD166", "#E2ECE9"), "cat",     "cape",     "beanie",       "boba",       "mushrooms"),
    ("detail_47_rock_panda.3mf",      "Guitar Panda",       ("#FFFDF9", "#212529", "#FF70A6", "#4CC9F0", "#8D99AE"), "panda",   "hoodie",   "headphones",   "guitar",     "stars"),
    ("detail_48_astro_penguin.3mf",   "Astro Penguin",      ("#5B7C99", "#1D2D44", "#FFD166", "#48CAE4", "#B8C0CC"), "penguin", "armor",    "halo",         "telescope",  "stars"),
    ("detail_49_picnic_bear.3mf",     "Picnic Bear",        ("#C68B59", "#457B9D", "#F4D35E", "#FF8FAB", "#D8F3DC"), "bear",    "overalls", "straw",        "bouquet",    "flowers"),
    ("detail_50_magic_frog.3mf",      "Wizard Frog",        ("#7ED957", "#3D2C6D", "#FFD166", "#48CAE4", "#D8CCFF"), "frog",    "cape",     "witch",        "lantern",    "mushrooms"),
    # Batch 11 (51-55)
    ("detail_51_idol_bunny.3mf",      "Stage Bunny",        ("#FFFDF9", "#FF758F", "#FFD166", "#A2D2FF", "#FFE5EC"), "bunny",   "dress",    "crown",        "mic",        "stars"),
    ("detail_52_chef_duck.3mf",       "Bistro Duck",        ("#FFE066", "#E63946", "#FFD166", "#52B788", "#FFF3B0"), "duck",    "apron",    "chef",         "icecream",   "stepped_gold"),
    ("detail_53_pirate_fox.3mf",      "Corsair Fox",        ("#F77F45", "#1D2D44", "#FFD166", "#E63946", "#F4E2B8"), "fox",     "tux",      "tophat",       "sword",      "coins"),
    ("detail_54_gardener_shiba.3mf",  "Botanist Shiba",     ("#E59A54", "#606C38", "#F4D35E", "#FF8FAB", "#D8F3DC"), "shiba",   "overalls", "straw",        "bouquet",    "flowers"),
    ("detail_55_scholar_cat.3mf",     "Professor Cat",      ("#FFF8EE", "#2B2D42", "#FFD166", "#457B9D", "#EDE0D4"), "cat",     "tux",      "beret",        "books",      "stepped_gold"),
    # Batch 12 (56-60)
    ("detail_56_festive_panda.3mf",   "Festive Panda",      ("#FFFDF9", "#D62828", "#FFD166", "#FF8FAB", "#FFE5A3"), "panda",   "kimono",   "santa",        "lantern",    "coins"),
    ("detail_57_sailor_penguin.3mf",  "Captain Penguin",    ("#5B7C99", "#1D3557", "#FFD166", "#48CAE4", "#CAF0F8"), "penguin", "tux",      "sailor",       "trophy",     "coins"),
    ("detail_58_candy_bear.3mf",      "Lollipop Bear",      ("#C68B59", "#FFAFCC", "#FFD166", "#4CC9F0", "#FFE5EC"), "bear",    "overalls", "beanie",       "lollipop",   "stars"),
    ("detail_59_music_girl.3mf",      "Acoustic Girl",      ("#FFE5D4", "#6C5CE7", "#FFD166", "#FF8FAB", "#E9D8FD"), "girl",    "dress",    "beret",        "guitar",     "flowers"),
    ("detail_60_knight_frog.3mf",     "Frog Knight",        ("#7ED957", "#ADB5BD", "#FFD166", "#52B788", "#B8C0CC"), "frog",    "armor",    "crown",        "sword",      "stepped_gold"),
    # Batch 13 (61-65)
    ("detail_61_star_duck.3mf",       "Astronomer Duck",    ("#FFE066", "#3D2C6D", "#FFD166", "#48CAE4", "#D8CCFF"), "duck",    "cape",     "witch",        "telescope",  "stars"),
    ("detail_62_boba_bunny.3mf",      "Boba Bunny",         ("#FFFDF9", "#E6CCB2", "#FF758F", "#FFD166", "#FFE5EC"), "bunny",   "apron",    "beret",        "boba",       "flowers"),
    ("detail_63_gamer_cat.3mf",       "Streamer Cat",       ("#FFF8EE", "#4CC9F0", "#FF70A6", "#FFD166", "#2B2D42"), "cat",     "hoodie",   "headphones",   "trophy",     "stars"),
    ("detail_64_royal_fox.3mf",       "Noble Fox",          ("#F77F45", "#3D2C6D", "#FFD166", "#E63946", "#FFE5A3"), "fox",     "cape",     "crown",        "lantern",    "stepped_gold"),
    ("detail_65_hoop_shiba.3mf",      "Hoops Shiba",        ("#E59A54", "#3A86FF", "#FB5607", "#FFD166", "#BDE0FE"), "shiba",   "hoodie",   "beanie",       "basketball", "stars"),
    # Batch 14 (66-70)
    ("detail_66_tea_bear.3mf",        "Boba Bear",          ("#C68B59", "#52B788", "#FFD166", "#FF8FAB", "#D8F3DC"), "bear",    "apron",    "chef",         "boba",       "mushrooms"),
    ("detail_67_sakura_panda.3mf",    "Sakura Panda",       ("#FFFDF9", "#FF9EBB", "#FFD166", "#52B788", "#FFD6E0"), "panda",   "kimono",   "flower_crown", "bouquet",    "flowers"),
    ("detail_68_winter_penguin.3mf",  "Holiday Penguin",    ("#5B7C99", "#D62828", "#FFD166", "#48CAE4", "#D6EEFF"), "penguin", "cape",     "santa",        "lollipop",   "stars"),
    ("detail_69_witch_girl.3mf",      "Sorceress Chibi",    ("#FFE5D4", "#4A2C5A", "#FFD166", "#48CAE4", "#D8CCFF"), "girl",    "cape",     "witch",        "books",      "stars"),
    ("detail_70_explorer_frog.3mf",   "Scout Frog",         ("#7ED957", "#606C38", "#FFD166", "#FF8FAB", "#A3B18A"), "frog",    "overalls", "sailor",       "telescope",  "mushrooms"),
    # Batch 15 (71-75)
    ("detail_71_jazz_duck.3mf",       "Singer Duck",        ("#FFE066", "#212529", "#FFD166", "#E63946", "#EDE0D4"), "duck",    "tux",      "tophat",       "mic",        "stepped_gold"),
    ("detail_72_gardener_bunny.3mf",  "Spring Bunny",       ("#FFFDF9", "#74C69D", "#F4D35E", "#FF8FAB", "#D8F3DC"), "bunny",   "overalls", "straw",        "bouquet",    "flowers"),
    ("detail_73_ninja_cat.3mf",       "Ronin Cat",          ("#FFF8EE", "#2B2D42", "#E63946", "#FFD166", "#8D99AE"), "cat",     "kimono",   "halo",         "sword",      "stars"),
    ("detail_74_baker_fox.3mf",       "Baker Fox",          ("#F77F45", "#FFF5E4", "#E63946", "#FFD166", "#FFE5EC"), "fox",     "apron",    "chef",         "icecream",   "stepped_gold"),
    ("detail_75_prince_shiba.3mf",    "Prince Shiba",       ("#E59A54", "#1D3557", "#FFD166", "#E63946", "#FFE5A3"), "shiba",   "cape",     "crown",        "trophy",     "coins"),
    # Batch 16 (76-80)
    ("detail_76_rock_bear.3mf",       "Band Bear",          ("#C68B59", "#5E60CE", "#FFD166", "#48CAE4", "#2B2D42"), "bear",    "hoodie",   "headphones",   "guitar",     "stars"),
    ("detail_77_cyber_panda.3mf",     "Cyber Panda",        ("#FFFDF9", "#3A0CA3", "#48CAE4", "#FF70A6", "#2B2D42"), "panda",   "armor",    "headphones",   "telescope",  "stars"),
    ("detail_78_scholar_penguin.3mf", "Dean Penguin",       ("#5B7C99", "#6F4E37", "#FFD166", "#E63946", "#EDE0D4"), "penguin", "tux",      "tophat",       "books",      "stepped_gold"),
    ("detail_79_idol_girl.3mf",       "Idol Chibi",         ("#FFE5D4", "#FF70A6", "#FFD166", "#4CC9F0", "#FFE5EC"), "girl",    "dress",    "crown",        "mic",        "stars"),
    ("detail_80_lantern_frog.3mf",    "Festival Frog",      ("#7ED957", "#D62828", "#FFD166", "#FF8FAB", "#FFE5A3"), "frog",    "kimono",   "flower_crown", "lantern",    "coins"),
    # Batch 17 (81-85)
    ("detail_81_sailor_duck.3mf",     "Admiral Duck",       ("#FFE066", "#1D3557", "#FFD166", "#E63946", "#BDE0FE"), "duck",    "armor",    "sailor",       "sword",      "stepped_gold"),
    ("detail_82_angel_bunny.3mf",     "Angel Bunny",        ("#FFFDF9", "#90E0EF", "#FFD166", "#FF8FAB", "#CAF0F8"), "bunny",   "dress",    "halo",         "bouquet",    "stars"),
    ("detail_83_candy_cat.3mf",       "Sweet Cat",          ("#FFF8EE", "#FFAFCC", "#FFD166", "#4CC9F0", "#FFE5EC"), "cat",     "dress",    "beret",        "lollipop",   "flowers"),
    ("detail_84_artist_fox.3mf",      "Painter Fox",        ("#F77F45", "#457B9D", "#E63946", "#FFD166", "#F1FAEE"), "fox",     "overalls", "beret",        "books",      "mushrooms"),
    ("detail_85_santa_shiba.3mf",     "Holiday Shiba",      ("#E59A54", "#D62828", "#FFD166", "#52B788", "#D8F3DC"), "shiba",   "cape",     "santa",        "lollipop",   "stars"),
    # Batch 18 (86-90)
    ("detail_86_hoop_bear.3mf",       "Allstar Bear",       ("#C68B59", "#E63946", "#FFD166", "#48CAE4", "#BDE0FE"), "bear",    "hoodie",   "beanie",       "basketball", "stars"),
    ("detail_87_boba_panda.3mf",      "Tea Panda",          ("#FFFDF9", "#74C69D", "#FFD166", "#FF8FAB", "#D8F3DC"), "panda",   "apron",    "beanie",       "boba",       "flowers"),
    ("detail_88_guitar_penguin.3mf",  "Folk Penguin",       ("#5B7C99", "#D4A373", "#FFD166", "#E63946", "#EDE0D4"), "penguin", "overalls", "straw",        "guitar",     "mushrooms"),
    ("detail_89_kimono_girl.3mf",     "Matsuri Girl",       ("#FFE5D4", "#E63946", "#FFD166", "#FF8FAB", "#FFE5A3"), "girl",    "kimono",   "flower_crown", "lantern",    "coins"),
    ("detail_90_chef_frog.3mf",       "Chef Frog",          ("#7ED957", "#FFFFFF", "#E63946", "#FFD166", "#E9EDC9"), "frog",    "apron",    "chef",         "icecream",   "stepped_gold"),
    # Batch 19 (91-95)
    ("detail_91_trophy_duck.3mf",     "Winner Duck",        ("#FFE066", "#3A86FF", "#FFD166", "#FB5607", "#FFE5A3"), "duck",    "hoodie",   "crown",        "trophy",     "stars"),
    ("detail_92_knight_bunny.3mf",    "Knight Bunny",       ("#FFFDF9", "#CED4DA", "#FFD166", "#FF758F", "#B8C0CC"), "bunny",   "armor",    "crown",        "sword",      "stepped_gold"),
    ("detail_93_astro_cat.3mf",       "Cosmic Cat",         ("#FFF8EE", "#3D2C6D", "#FFD166", "#48CAE4", "#D8CCFF"), "cat",     "cape",     "witch",        "telescope",  "stars"),
    ("detail_94_jazz_fox.3mf",        "Lounge Fox",         ("#F77F45", "#212529", "#FFD166", "#E63946", "#EDE0D4"), "fox",     "tux",      "tophat",       "mic",        "coins"),
    ("detail_95_boba_shiba.3mf",      "Cafe Shiba",         ("#E59A54", "#6F4E37", "#FFD166", "#FF8FAB", "#EDE0D4"), "shiba",   "apron",    "beret",        "boba",       "flowers"),
    # Batch 20 (96-100)
    ("detail_96_king_bear.3mf",       "Emperor Bear",       ("#C68B59", "#B5172E", "#FFD166", "#48CAE4", "#9E2A2B"), "bear",    "cape",     "crown",        "sword",      "stepped_gold"),
    ("detail_97_witch_panda.3mf",     "Mystic Panda",       ("#FFFDF9", "#4A2C5A", "#FFD166", "#48CAE4", "#D8CCFF"), "panda",   "cape",     "witch",        "lantern",    "stars"),
    ("detail_98_sailor_penguin2.3mf", "Navigator Penguin",  ("#5B7C99", "#1D3557", "#FFD166", "#4CC9F0", "#CAF0F8"), "penguin", "tux",      "sailor",       "telescope",  "coins"),
    ("detail_99_picnic_girl.3mf",     "Garden Girl",        ("#FFE5D4", "#74C69D", "#F4D35E", "#FF8FAB", "#D8F3DC"), "girl",    "overalls", "straw",        "bouquet",    "flowers"),
    ("detail_100_grand_cat.3mf",      "Grand Finale Cat",   ("#FFF8EE", "#5E60CE", "#FFD166", "#FF70A6", "#FFE5A3"), "cat",     "armor",    "crown",        "trophy",     "stepped_gold"),
]


def run_range(start_idx: int, end_idx: int):
    for spec in SPECS[start_idx:end_idx]:
        build_detailed_model(*spec)


if __name__ == "__main__":
    s = int(sys.argv[1]) if len(sys.argv) > 1 else 0
    e = int(sys.argv[2]) if len(sys.argv) > 2 else len(SPECS)
    run_range(s, e)
