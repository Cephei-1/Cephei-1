import math
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from PIL import Image

from config import GRID
from model import HexMap
from png_renderer import PngRenderer


class PngRendererTests(unittest.TestCase):
    def test_png_coastline_is_only_rendered_after_manual_generation(self):
        hex_map = HexMap(cols=1, rows=1)
        app = SimpleNamespace(
            hex_size=20,
            show_terrain_foregrounds=False,
            show_grid=False,
            half_grid_opacity=False,
            show_coords=False,
            coastal_water_generated=False,
        )
        renderer = PngRenderer(hex_map, app)
        with patch(
            "png_renderer.render_coastal_water",
            side_effect=lambda *args, **kwargs: Image.new(
                "RGBA",
                args[3],
            ),
        ) as render_water:
            renderer.render(scale=1)
            render_water.assert_not_called()

            app.coastal_water_generated = True
            renderer.render(scale=1)
            render_water.assert_called_once()

    def test_terrain_texture_sources_and_resizes_are_cached(self):
        renderer = PngRenderer(HexMap(cols=1, rows=1), SimpleNamespace())
        with patch(
            "png_renderer.Image.open",
            wraps=Image.open,
        ) as open_source:
            first = renderer.terrain_hex_image("Wiese", 20, 0, 0)
            repeated = renderer.terrain_hex_image("Wiese", 20, 0, 0)

        self.assertEqual(open_source.call_count, 1)
        self.assertEqual(len(renderer.sampling_cache), 1)
        self.assertEqual(first.tobytes(), repeated.tobytes())

    def test_export_dimensions_fit_hexmap_independent_of_row_count(self):
        sizes = []
        for rows in (2, 12):
            hex_map = HexMap(cols=8, rows=rows)
            app = SimpleNamespace(
                hex_size=20,
                show_terrain_foregrounds=False,
                show_grid=False,
                half_grid_opacity=False,
                show_coords=False,
            )
            renderer = PngRenderer(hex_map, app)
            with patch.object(
                renderer,
                "terrain_hex_image",
                return_value=Image.new("RGBA", (120, 120), (0, 0, 0, 0)),
            ):
                image = renderer.render(scale=1)

            sizes.append(image.size)

        self.assertEqual(
            sizes,
            [
                (
                    math.ceil(20 * math.sqrt(3) * (8 + 0.5)),
                    math.ceil(20 * (1.5 * (rows - 1) + 2)),
                )
                for rows in (2, 12)
            ],
        )
        self.assertEqual(sizes[0][0], sizes[1][0])

    def test_grid_strokes_are_not_clipped_at_map_edges(self):
        radius = 20
        line_width = 2
        padding = line_width + 1
        hex_map = HexMap(cols=2, rows=2)
        hex_map.cells[(0, 0)]["biome"] = "Wald"
        hex_map.cells[(1, 0)]["biome"] = "Wiese"
        app = SimpleNamespace(
            hex_size=radius,
            show_terrain_foregrounds=False,
            show_grid=True,
            half_grid_opacity=False,
            show_coords=False,
        )
        renderer = PngRenderer(hex_map, app)
        with patch.object(
            renderer,
            "terrain_hex_image",
            return_value=Image.new("RGBA", (radius * 2, radius * 2), (0, 0, 0, 0)),
        ):
            image = renderer.render(scale=1)

        grid_color = tuple(int(GRID[index:index + 2], 16) for index in (1, 3, 5))
        self.assertEqual(
            image.getpixel((padding - 2, radius + padding)),
            grid_color,
        )
        self.assertEqual(
            image.getpixel(
                (image.width - padding - 1, int(radius * 2.5 + padding))
            ),
            grid_color,
        )
        self.assertNotEqual(image.getpixel((0, radius + padding)), grid_color)
        self.assertNotEqual(
            image.getpixel((image.width - 1, int(radius * 2.5 + padding))),
            grid_color,
        )


if __name__ == "__main__":
    unittest.main()
