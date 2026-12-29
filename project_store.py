import json
import math

from config import BIOMES, FEATURES, SAVE_VERSION

ROUTE_FEATURES = ("Fluss", "Straße")


class ProjectStore:
    @staticmethod
    def save(path, hex_map, hex_size):
        """Serialize a map, its routes, and the hex size to a JSON file."""
        payload = {
            "version": SAVE_VERSION,
            "cols": hex_map.cols,
            "rows": hex_map.rows,
            "hex_size": hex_size,
            "paths": hex_map.paths,
            "cells": {
                f"{q},{r}": data
                for (q, r), data in hex_map.cells.items()
            },
        }
        with open(path, "w", encoding="utf-8") as file:
            json.dump(payload, file, ensure_ascii=False, indent=2)

    @staticmethod
    def load(path, hex_map):
        """Validate and load a JSON project, returning the saved hex size."""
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
                if feature == "Dorf":
                    feature = "Dorf1"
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

        paths = {feature: [] for feature in ROUTE_FEATURES}
        saved_paths = payload.get("paths", {})
        if not isinstance(saved_paths, dict):
            raise ValueError("Ungültige Linien-Daten.")
        for feature, strokes in saved_paths.items():
            if feature not in ROUTE_FEATURES or not isinstance(strokes, list):
                raise ValueError("Ungültige Linien-Daten.")
            for stroke in strokes:
                if not isinstance(stroke, list) or len(stroke) < 2:
                    raise ValueError("Ungültige Linien-Daten.")
                points = []
                for point in stroke:
                    if (
                        not isinstance(point, (list, tuple))
                        or len(point) != 2
                        or any(
                            isinstance(value, bool)
                            or not isinstance(value, (int, float))
                            for value in point
                        )
                    ):
                        raise ValueError("Ungültige Linien-Daten.")
                    try:
                        normalized_point = (
                            float(point[0]),
                            float(point[1]),
                        )
                    except OverflowError as exc:
                        raise ValueError(
                            "Ungültige Linien-Daten."
                        ) from exc
                    if not all(math.isfinite(value) for value in normalized_point):
                        raise ValueError("Ungültige Linien-Daten.")
                    points.append(normalized_point)
                paths[feature].append(points)

        hex_map.cols = cols
        hex_map.rows = rows
        hex_map.cells = new_cells
        hex_map.paths = paths
        hex_size = max(16, min(48, int(payload.get("hex_size", 27))))
        return hex_size
