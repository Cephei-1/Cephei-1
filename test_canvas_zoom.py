import unittest
from types import SimpleNamespace
from unittest.mock import patch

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
