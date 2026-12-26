import math


BIOMES = {
    "Wald": "#4D8A45",
    "Wasser": "#397FAE",
    "Eis": "#DCEEF0",
    "Wüste": "#D8B66A",
    "Dschungel": "#276B45",
    "Stadt": "#858585",
    "Sumpf": "#4D3202",
    "Wiese": "#A4CE56",
    "Strand": "#F2E3C6",
}
BIOME_BLEND_GROUPS = (
    frozenset(("Dschungel", "Wald", "Wiese")),
)
TERRAIN_BACKGROUNDS = {
    "Wald": "forest1.png",
    "Wasser": "water3.png",
    "Eis": "snow1.png",
    "Wüste": "desert1.png",
    "Dschungel": "jungle1.png",
    "Stadt": "city1.png",
    "Sumpf": "swamp2.png",
    "Wiese": "grass2.png",
    "Strand": "sand1.png",
}
TERRAIN_FOREGROUNDS = {
    "Dschungel": (
        "bushGreen.webp",
        "junglePlant1.webp",
        "junglePlant2.webp",
        "jungle-treetops2_150dpi.webp",
        "jungle-treetops3_150dpi.webp",
    ),
        "Wald": (
        "treetop1.webp",
        "treetop2.webp",
        "treetop3.webp",
        "treeline02-canopy.webp",
    ),
}
FEATURES = [
    "Keins",
    "Berg",
    "Insel",
    "Fluss",
    "Straße",
    "Burg",
    "See",
    "Haus1",
    "Haus2",
    "Oase1",
    "Dorf1",
    "Monolith",
    "Höhle",
]
FEATURE_ICONS = {
    "Berg": "mountain1.png",
    "Insel": "island1.png",
    "Burg": "castle1.png",
    "See": "lake1.png",
    "Haus1": "house1.png",
    "Haus2": "house2.png",
    "Oase1": "oasis1.png",
    "Dorf1": "village1.png",
    "Monolith": "monolith1.png",
    "Höhle": "cave1.png",
}
FEATURE_ICON_COVERAGE = {
    "Berg": 1.2,
    "Insel": 1,
    "Burg": 1.2,
    "See": 1,
    "Haus1": 1.1,
    "Haus2": 1,
    "Oase1": 1.5,
    "Dorf1": 1.2,
    "Monolith": 1.0,
    "Höhle": 1,
}
FEATURE_ICON_VERTICAL_OFFSET = {
    "Monolith": 0.15,
}
FEATURE_COLORS = {
    "Berg": "#77736B",
    "Fluss": "#55BCEB",
    "Straße": "#B99A69",
    "Burg": "#E4E0D5",
    "Monolith": "#978783",
}
BG = "#E8E5DC"
GRID = "#5B5C5C"
SAVE_VERSION = 1
