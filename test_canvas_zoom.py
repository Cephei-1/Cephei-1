import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from PIL import Image

from app import FantasyWorldBuilder
from canvas_renderer import CanvasRenderer
from model import HexMap


class FakeRoot:
    def __init__(self):
        self.jobs = []
        self.cancelled_jobs = []

    def after(self, delay, callback):
        job = len(self.jobs) + 1
        self.jobs.append((job, delay, callback))
        return job

    def after_cancel(self, job):
        self.cancelled_jobs.append(job)


class FakeCanvas:
    def __init__(self):
        self.scale_call = None
        self.image_updates = []
        self.images = []
        self.scrollregion = None

    def scale(self, *args):
        self.scale_call = args

    def delete(self, *_args):
        pass

    def create_image(self, *args, **kwargs):
        self.images.append((args, kwargs))
        return len(self.images)

    def itemconfigure(self, item, **kwargs):
        self.image_updates.append((item, kwargs["image"]))

    def configure(self, **kwargs):
        self.scrollregion = kwargs["scrollregion"]


class CanvasZoomTests(unittest.TestCase):
    def test_coastline_generates_only_on_request_and_stales_on_map_change(self):
        hex_map = HexMap(2, 1)
        for cell in hex_map.cells.values():
            cell["biome"] = "Wiese"
        app = SimpleNamespace(
            hex_size=20,
            zoom=1.0,
            offset_x=0,
            offset_y=0,
            show_terrain_foregrounds=False,
            show_grid=True,
            half_grid_opacity=False,
            show_coords=False,
            tool_type=SimpleNamespace(get=lambda: "biome"),
            current_tool=SimpleNamespace(get=lambda: ""),
            route_mode="edit",
            selected_route_points=set(),
            selected_route_point=None,
            route_selection_box=None,
            coastal_water_frequency=100,
            coastal_water_depth=60,
            coastal_water_irregularity=55,
            coastal_water_branching=30,
            coastal_water_seed=17,
            coastal_water_generated=False,
        )
        app.cell_center = lambda q, r: (
            20 * 1.732 * q + 44,
            30 * r + 44,
        )
        renderer = CanvasRenderer(FakeCanvas(), hex_map, app)
        water_layer = Image.new("RGBA", (100, 80))

        with patch(
            "canvas_renderer.ImageTk.PhotoImage",
            return_value="photo",
        ):
            with patch(
                "canvas_renderer.render_coastal_water",
                return_value=water_layer,
            ) as render_water:
                renderer.draw_map()
                render_water.assert_not_called()

                renderer.generate_coastal_water()
                render_water.assert_called_once()
                self.assertTrue(app.coastal_water_generated)

                renderer.draw_map()
                render_water.assert_called_once()

                hex_map.cells[(1, 0)]["biome"] = "Wasser"
                renderer.draw_map()
                render_water.assert_called_once()
                self.assertFalse(app.coastal_water_generated)

    def test_terrain_composite_is_cached_until_biomes_change(self):
        renderer = CanvasRenderer.__new__(CanvasRenderer)
        renderer.canvas = FakeCanvas()
        renderer.hex_map = HexMap(2, 1)
        renderer.hex_map.cells[(0, 0)]["biome"] = "Wiese"
        renderer.hex_map.cells[(1, 0)]["biome"] = "Wiese"
        renderer._terrain_cached_key = None
        renderer._terrain_layer = None
        renderer._terrain_photo = None
        renderer.terrain_hex_image = Mock(
            return_value=Image.new("RGBA", (40, 40))
        )
        centers = {(0, 0): (40, 40), (1, 0): (75, 40)}

        with patch(
            "canvas_renderer.ImageTk.PhotoImage",
            return_value="terrain-photo",
        ) as photo_factory:
            first = renderer._get_terrain_image(centers, 20)
            again = renderer._get_terrain_image(centers, 20)
            self.assertIs(first[0], again[0])
            self.assertEqual(renderer.terrain_hex_image.call_count, 2)
            self.assertEqual(photo_factory.call_count, 1)

            renderer.hex_map.cells[(1, 0)]["biome"] = "Wasser"
            renderer._get_terrain_image(centers, 20)
            self.assertEqual(renderer.terrain_hex_image.call_count, 4)
            self.assertEqual(photo_factory.call_count, 2)

    def test_coastal_overlay_is_cached_until_map_or_settings_change(self):
        renderer = CanvasRenderer.__new__(CanvasRenderer)
        renderer.canvas = FakeCanvas()
        renderer.hex_map = HexMap(2, 1)
        renderer.hex_map.cells[(0, 0)]["biome"] = "Wasser"
        renderer.hex_map.cells[(1, 0)]["biome"] = "Wiese"
        renderer.app = SimpleNamespace(
            coastal_water_frequency=100,
            coastal_water_depth=60,
            coastal_water_irregularity=55,
            coastal_water_branching=30,
            coastal_water_seed=17,
        )
        renderer._coastal_water_cached_key = None
        renderer._coastal_water_layer = None
        renderer.coastal_water_photo = None
        centers = {(0, 0): (40, 40), (1, 0): (75, 40)}
        layer = Image.new("RGBA", (100, 80))

        with patch(
            "canvas_renderer.render_coastal_water",
            return_value=layer,
        ) as render_water:
            with patch(
                "canvas_renderer.ImageTk.PhotoImage",
                return_value="coastal-photo",
            ):
                first = renderer._get_coastal_water_image(
                    centers, 20, (100, 80), (0, 0)
                )
                again = renderer._get_coastal_water_image(
                    centers, 20, (100, 80), (0, 0)
                )
                self.assertIs(first[0], again[0])
                self.assertEqual(render_water.call_count, 1)

                renderer.hex_map.cells[(1, 0)]["biome"] = "Wasser"
                renderer._get_coastal_water_image(
                    centers, 20, (100, 80), (0, 0)
                )
                self.assertEqual(render_water.call_count, 2)

    def test_preview_scales_items_and_resizes_each_unique_image_once(self):
        renderer = CanvasRenderer.__new__(CanvasRenderer)
        renderer.canvas = FakeCanvas()
        renderer.hex_map = HexMap(2, 2)
        renderer.app = SimpleNamespace(
            offset_x=30,
            offset_y=40,
            hex_size=20,
            cell_center=lambda q, r: (100 + q, 120 + r),
        )
        source = Image.new("RGBA", (10, 20))
        renderer._image_item_sources = {1: source, 2: source}
        renderer._image_item_photos = {}
        renderer._preview_photo_cache = {}
        renderer._render_zoom = 1.0
        renderer._displayed_zoom = 1.0

        with patch(
            "canvas_renderer.ImageTk.PhotoImage",
            return_value="preview-photo",
        ) as photo_factory:
            renderer.preview_zoom(1.5)

        self.assertEqual(
            renderer.canvas.scale_call,
            ("all", 54, 64, 1.5, 1.5),
        )
        self.assertEqual(photo_factory.call_count, 1)
        self.assertEqual(
            photo_factory.call_args.args[0].size,
            (15, 30),
        )
        self.assertEqual(
            renderer.canvas.image_updates,
            [(1, "preview-photo"), (2, "preview-photo")],
        )
        self.assertEqual(renderer._displayed_zoom, 1.5)
        self.assertEqual(
            renderer.canvas.scrollregion,
            (0, 0, 161, 181),
        )

    def test_zoom_events_coalesce_to_one_final_redraw(self):
        app = FantasyWorldBuilder.__new__(FantasyWorldBuilder)
        app.zoom = 1.0
        app.zoom_redraw_job = None
        app.root = FakeRoot()
        app.canvas_renderer = SimpleNamespace(
            preview_zoom=lambda _zoom: None,
        )

        app._set_zoom(1.12)
        app._set_zoom(1.25)

        self.assertEqual(app.root.cancelled_jobs, [1])
        self.assertEqual(len(app.root.jobs), 2)
        self.assertEqual(app.root.jobs[-1][1], 180)
        self.assertEqual(app.zoom_redraw_job, 2)

if __name__ == "__main__":
    unittest.main()
