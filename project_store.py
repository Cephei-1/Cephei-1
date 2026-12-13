import json

from config import BIOMES, FEATURES, SAVE_VERSION


class ProjectStore:
    @staticmethod
    def save(path, hex_map, hex_size):
        payload = {
            "version": SAVE_VERSION,
            "cols": hex_map.cols,
            "rows": hex_map.rows,
            "hex_size": hex_size,
            "cells": {
                f"{q},{r}": data
                for (q, r), data in hex_map.cells.items()
            },
        }
        with open(path, "w", encoding="utf-8") as file:
            json.dump(payload, file, ensure_ascii=False, indent=2)

    @staticmethod
    def load(path, hex_map):
        with open(path, "r", encoding="utf-8") as file:
            payload = json.load(file)

        cols = int(payload["cols"])
        rows = int(payload["rows"])
        if not (2 <= cols <= 100 and 2 <= rows <= 100):
            raise ValueError("Ungültige Kartengröße.")

        new_cells = {}
        for r in range(rows):
            for q in range(cols):
                item = payload["cells"].get(f"{q},{r}", {})
                biome = item.get("biome", "Wasser")
                feature = item.get("feature", "Keins")
                if biome not in BIOMES or feature not in FEATURES:
                    raise ValueError("Unbekanntes Biom oder Kartenelement.")
                routes = item.get("routes")
                new_cells[(q, r)] = {
                    "biome": biome,
                    "feature": feature,
                    "routes": routes if isinstance(routes, dict) else {
                        "Fluss": [],
                        "Straße": [],
                    },
                }

        hex_map.cols = cols
        hex_map.rows = rows
        hex_map.cells = new_cells
        hex_size = max(16, min(48, int(payload.get("hex_size", 27))))
        return hex_size
