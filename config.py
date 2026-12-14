import math


BIOMES = {
    "Wald": "#4D8A45",
    "Wasser": "#397FAE",
    "Eis": "#DCEEF0",
    "Wüste": "#D8B66A",
    "Dschungel": "#276B45",
    "Stadt": "#858585",
    "Sumpf": "#064B06",
    "Wiese": "#A4CE56",
}
TERRAIN_BACKGROUNDS = {
    "Wald": "grassBright2.png",
    "Wasser": "wasser1.png",
    "Eis": "snow1.png",
    "Wüste": "desert2.png",
    "Dschungel": "grass1.png",
    "Stadt": "city1.png",
    "Sumpf": "swamp2.png",
    "Wiese": "grassBright3.png",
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
FEATURES = ["Keins", "Berge", "Fluss", "Straße", "Burg", "Dorf", "Poi"]
FEATURE_COLORS = {
    "Berge": "#77736B",
    "Fluss": "#55BCEB",
    "Straße": "#B99A69",
    "Burg": "#E4E0D5",
    "Dorf": "#A84F35",
    "Poi": "#978783",
}
BG = "#E8E5DC"
GRID = "#5B5C5C"
SAVE_VERSION = 1
