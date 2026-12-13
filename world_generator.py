import random

from config import BIOMES


class WorldGenerator:
    def __init__(self):
        self.rng = random.Random()

    def generate(self, hex_map, mix_percent):
        mix = mix_percent / 100
        biome_names = list(BIOMES)
        seeds = [
            (
                self.rng.randrange(hex_map.cols),
                self.rng.randrange(hex_map.rows),
                self.rng.choice(biome_names),
            )
            for _ in range(max(5, int(hex_map.cols * hex_map.rows / 35)))
        ]

        for r in range(hex_map.rows):
            for q in range(hex_map.cols):
                if self.rng.random() < mix * 0.22:
                    biome = self.rng.choice(biome_names)
                else:
                    biome = min(
                        seeds,
                        key=lambda seed: (q - seed[0]) ** 2 + (r - seed[1]) ** 2,
                    )[2]

                hex_map.cells[(q, r)] = {
                    "biome": biome,
                    "feature": "Keins",
                    "routes": {"Fluss": [], "Straße": []},
                }
                if biome != "Wasser" and self.rng.random() < 0.07:
                    hex_map.cells[(q, r)]["feature"] = self.rng.choice(
                        ["Berge", "Dorf"]
                    )

        for _ in range(max(1, hex_map.cols // 12)):
            q = self.rng.randrange(hex_map.cols)
            r = 0
            while r < hex_map.rows:
                cell = hex_map.cells.get((q, r))
                if cell and cell["biome"] != "Wasser":
                    routes = cell.setdefault(
                        "routes", {"Fluss": [], "Straße": []}
                    )
                    routes["Fluss"].append(self.rng.randrange(6))
                    cell["feature"] = "Keins"
                q = max(
                    0,
                    min(
                        hex_map.cols - 1,
                        q + self.rng.choice([-1, 0, 0, 1]),
                    ),
                )
                r += 1
