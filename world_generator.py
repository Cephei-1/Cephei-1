import math
import random

from config import BIOMES


class WorldGenerator:
    def __init__(self):
        """Initialize a private random number generator."""
        self.rng = random.Random()

    def generate(self, hex_map, mix_percent):
        """Generate randomized biomes, features, and river paths for a map."""
        hex_map.paths = {"Fluss": [], "Straße": []}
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
                        ["Berg", "Dorf1", "Burg", "Monolith"]
                    )

        for _ in range(max(1, hex_map.cols // 12)):
            q = self.rng.randrange(hex_map.cols)
            path = []
            for r in range(hex_map.rows):
                cell = hex_map.cells.get((q, r))
                if cell and cell["biome"] != "Wasser":
                    cell["feature"] = "Keins"
                    path.append(
                        (
                            math.sqrt(3) * (q + 0.5 * (r % 2)),
                            1.5 * r,
                        )
                    )
                elif len(path) > 1:
                    hex_map.paths["Fluss"].append(path)
                    path = []

                if r + 1 < hex_map.rows:
                    if cell and cell["biome"] != "Wasser":
                        next_qs = (
                            (q - 1, q)
                            if r % 2 == 0
                            else (q, q + 1)
                        )
                        land_neighbors = [
                            next_q
                            for next_q in next_qs
                            if (
                                0 <= next_q < hex_map.cols
                                and hex_map.cells[(next_q, r + 1)]["biome"]
                                != "Wasser"
                            )
                        ]
                        if land_neighbors:
                            q = self.rng.choice(land_neighbors)
                            continue

                    if len(path) > 1:
                        hex_map.paths["Fluss"].append(path)
                    path = []
                    land_cells = [
                        next_q
                        for next_q in range(hex_map.cols)
                        if hex_map.cells[(next_q, r + 1)]["biome"] != "Wasser"
                    ]
                    q = (
                        self.rng.choice(land_cells)
                        if land_cells
                        else self.rng.randrange(hex_map.cols)
                    )
            if len(path) > 1:
                hex_map.paths["Fluss"].append(path)
