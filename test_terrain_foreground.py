import unittest
from unittest.mock import patch

from terrain_foreground import TerrainForegroundCache, _placements_for_cell


class TerrainForegroundTests(unittest.TestCase):
    def test_feature_icon_cells_have_no_terrain_foregrounds(self):
        cells = {
            (0, 0): {"biome": "Wald", "feature": "Berg"},
        }

        with patch("terrain_foreground._place_plant") as place_plant:
            placements = _placements_for_cell(
                (0, 0),
                cells,
                {(0, 0): (40, 40)},
                20,
            )

        self.assertEqual(placements, [])
        place_plant.assert_not_called()

    def test_river_and_road_features_keep_terrain_foregrounds(self):
        centers = {(0, 0): (40, 40)}
        for feature in ("Fluss", "Straße"):
            with self.subTest(feature=feature):
                cells = {
                    (0, 0): {"biome": "Wald", "feature": feature},
                }

                def place_plant(
                    filename,
                    scale,
                    centers,
                    radius,
                    mask,
                    mask_origin,
                    placements,
                    occupied,
                ):
                    placements.append((filename, 0, 0))
                    return True

                with (
                    patch(
                        "terrain_foreground._cell_biome_mask",
                        return_value=(None, 0, 0),
                    ),
                    patch(
                        "terrain_foreground._place_plant",
                        side_effect=place_plant,
                    ),
                ):
                    placements = _placements_for_cell(
                        (0, 0),
                        cells,
                        centers,
                        20,
                    )

                self.assertTrue(placements)

    def test_feature_change_invalidates_cached_placements(self):
        cells = {
            (0, 0): {"biome": "Wald", "feature": "Straße"},
        }
        centers = {(0, 0): (40, 40)}
        cache = TerrainForegroundCache()

        def place_plant(
            filename,
            scale,
            centers,
            radius,
            mask,
            mask_origin,
            placements,
            occupied,
        ):
            placements.append((filename, 0, 0))
            return True

        with (
            patch(
                "terrain_foreground._cell_biome_mask",
                return_value=(None, 0, 0),
            ),
            patch(
                "terrain_foreground._place_plant",
                side_effect=place_plant,
            ),
        ):
            self.assertTrue(cache.get_placements(cells, centers, 20))
            cells[(0, 0)]["feature"] = "Berg"
            self.assertEqual(cache.get_placements(cells, centers, 20), [])


if __name__ == "__main__":
    unittest.main()
