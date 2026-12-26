import math
import random
import tkinter as tk
from pathlib import Path

from PIL import Image, ImageDraw, ImageTk

from config import (
    BG,
    FEATURE_ICON_COVERAGE,
    FEATURE_ICONS,
    FEATURE_ICON_VERTICAL_OFFSET,
    GRID,
    TERRAIN_BACKGROUNDS,
)
from geometry import (
    edge_midpoint,
    edge_seed,
    hex_points,
    route_segment,
)
from map_icon_utils import clip_map_icon_lower_edges
from route_rendering import make_route_image, smooth_route_points
from terrain_blending import blend_compatible_biome_edges
from terrain_foreground import TerrainForegroundCache


class CanvasRenderer:
    def __init__(self, canvas, hex_map, app):
        self.canvas = canvas
        self.hex_map = hex_map
        self.app = app
        self.photo_cache = {}
        self.source_cache = {}
        self.sampling_cache = {}
        self.feature_icon_sources = {}
        self.feature_icon_photo_cache = {}
        self.render_radius = None
        self.foreground_cache = TerrainForegroundCache()
        self.foreground_photo_cache = {}
        self.route_photo_cache = []
        self._image_item_sources = {}
        self._image_item_photos = {}
        self._preview_photo_cache = {}
        self._render_zoom = app.zoom
        self._displayed_zoom = app.zoom

    def clear_photo_caches(self, radius):
        if radius != self.render_radius:
            self.photo_cache.clear()
            self.sampling_cache.clear()
            self.feature_icon_photo_cache.clear()
            self.render_radius = radius

    def terrain_hex_image(
        self,
        biome,
        radius,
        q,
        r,
    ):
        size = max(1, int(math.ceil(radius * 2)))
        if biome not in self.source_cache:
            asset_path = (
                Path(__file__).resolve().parent
                / "assets"
                / "terrain"
                / TERRAIN_BACKGROUNDS[biome]
            )
            with Image.open(asset_path) as source:
                self.source_cache[biome] = source.convert("RGB")

        sampling_size = int(math.ceil(size / 0.7))
        sampling_key = (biome, sampling_size)
        if sampling_key not in self.sampling_cache:
            self.sampling_cache[sampling_key] = (
                self.source_cache[biome].resize(
                    (sampling_size, sampling_size),
                    Image.LANCZOS,
                )
            )

        rng = random.Random(
            q * 73856093 + r * 19349663 + len(biome) * 83492791
        )
        max_offset = sampling_size - size
        left = rng.randint(0, max_offset)
        top = rng.randint(0, max_offset)
        texture = self.sampling_cache[sampling_key].crop(
            (left, top, left + size, top + size)
        ).convert("RGBA")

        mask = Image.new("L", (size, size), 0)
        ImageDraw.Draw(mask).polygon(
            hex_points(size / 2, size / 2, radius),
            fill=255,
        )
        texture.putalpha(mask)

        return texture

    def draw_grid_hex(self, cx, cy, radius, line_width, alpha=None):
        size = max(1, int(math.ceil(radius * 2)))
        cache_key = ("grid", size, radius, line_width, alpha)
        photo = self.photo_cache.get(cache_key)
        if photo is None:
            image = Image.new("RGBA", (size, size), (0, 0, 0, 0))
            points = hex_points(size / 2, size / 2, radius)
            color = tuple(
                int(GRID[index:index + 2], 16)
                for index in (1, 3, 5)
            ) + (255 if alpha is None else alpha,)
            ImageDraw.Draw(image).line(
                points + [points[0]],
                fill=color,
                width=max(1, int(round(line_width))),
                joint="curve",
            )
            photo = ImageTk.PhotoImage(image, master=self.canvas)
            self.photo_cache[cache_key] = (photo, image)
        else:
            photo, image = self.photo_cache[cache_key]
        self._create_image_item(cx, cy, photo, image)

    def draw_feature(self, cx, cy, radius, feature):
        if feature in FEATURE_ICONS:
            icon_source = self.feature_icon_sources.get(feature)
            if icon_source is None:
                asset_path = (
                    Path(__file__).resolve().parent
                    / "assets"
                    / "mapIcons"
                    / FEATURE_ICONS[feature]
                )
                with Image.open(asset_path) as source:
                    icon_source = source.convert("RGBA")
                self.feature_icon_sources[feature] = icon_source

            icon = icon_source.copy()
            coverage = FEATURE_ICON_COVERAGE[feature]
            icon.thumbnail(
                (
                    max(1, int(math.ceil(radius * math.sqrt(3) * coverage))),
                    max(1, int(math.ceil(radius * 2 * coverage))),
                ),
                Image.LANCZOS,
            )
            icon_left = int(round(cx - icon.width / 2))
            icon_top = int(round(
                cy + radius - icon.height
                if coverage > 1
                else cy - icon.height / 2
            ))
            icon_top -= int(round(radius * FEATURE_ICON_VERTICAL_OFFSET.get(feature, 0)))
            rounded_cx, rounded_cy = int(round(cx)), int(round(cy))
            cache_key = (
                feature,
                radius,
                rounded_cx - icon_left,
                rounded_cy - icon_top,
            )
            photo = self.feature_icon_photo_cache.get(cache_key)
            if photo is None:
                icon = clip_map_icon_lower_edges(
                    icon,
                    icon_left,
                    icon_top,
                    rounded_cx,
                    rounded_cy,
                    radius,
                )
                photo = ImageTk.PhotoImage(icon, master=self.canvas)
                self.feature_icon_photo_cache[cache_key] = (photo, icon)
            else:
                photo, icon = photo
            self._create_image_item(
                icon_left + icon.width / 2,
                icon_top + icon.height / 2,
                photo,
                icon,
            )

    def _create_image_item(self, x, y, photo, source, **options):
        item = self.canvas.create_image(x, y, image=photo, **options)
        self._image_item_sources[item] = source
        self._image_item_photos[item] = photo
        return item

    def preview_zoom(self, zoom):
        if zoom == self._displayed_zoom or not self._image_item_sources:
            return

        factor = zoom / self._displayed_zoom
        origin_x = 24 + self.app.offset_x
        origin_y = 24 + self.app.offset_y
        self.canvas.scale("all", origin_x, origin_y, factor, factor)

        image_scale = zoom / self._render_zoom
        photos = {}
        for item, source in self._image_item_sources.items():
            size = (
                max(1, int(round(source.width * image_scale))),
                max(1, int(round(source.height * image_scale))),
            )
            photo_key = (id(source), size)
            photo = photos.get(photo_key)
            if photo is None:
                resized = (
                    source
                    if source.size == size
                    else source.resize(size, Image.LANCZOS)
                )
                photo = ImageTk.PhotoImage(resized, master=self.canvas)
                photos[photo_key] = photo
            self.canvas.itemconfigure(item, image=photo)
            self._image_item_photos[item] = photo

        self._preview_photo_cache = photos
        self._displayed_zoom = zoom

        radius = self.app.hex_size * zoom
        max_x = max_y = 0
        for q, r in self.hex_map.cells:
            cx, cy = self.app.cell_center(q, r)
            max_x = max(max_x, cx + radius + 10)
            max_y = max(max_y, cy + radius + 10)
        self.canvas.configure(
            scrollregion=(0, 0, max_x + 20, max_y + 20)
        )

    def draw_route_stroke(self, points, feature, radius):
        route = make_route_image(points, feature, radius)
        if route is None:
            return
        image, left, top = route
        photo = ImageTk.PhotoImage(image, master=self.canvas)
        self.route_photo_cache.append(photo)
        self._create_image_item(
            left,
            top,
            photo,
            image,
            anchor=tk.NW,
        )

    def draw_map(self):
        self.canvas.delete("all")
        self.route_photo_cache.clear()
        self._image_item_sources.clear()
        self._image_item_photos.clear()
        self._preview_photo_cache.clear()
        radius = self.app.hex_size * self.app.zoom
        self.clear_photo_caches(radius)
        line_width = max(1, self.app.zoom)
        max_x = max_y = 0
        centers = {}
        terrain_tiles = []

        for (q, r), data in self.hex_map.cells.items():
            cx, cy = self.app.cell_center(q, r)
            centers[(q, r)] = (cx, cy)
            terrain = self.terrain_hex_image(
                data["biome"], radius, q, r
            )
            left = int(round(cx - terrain.width / 2))
            top = int(round(cy - terrain.height / 2))
            terrain_tiles.append((terrain, left, top))
            max_x = max(max_x, cx + radius + 10)
            max_y = max(max_y, cy + radius + 10)

        if terrain_tiles:
            origin_x = min(left for _, left, _ in terrain_tiles)
            origin_y = min(top for _, _, top in terrain_tiles)
            right = max(
                left + terrain.width
                for terrain, left, _ in terrain_tiles
            )
            bottom = max(
                top + terrain.height
                for terrain, _, top in terrain_tiles
            )
            terrain_layer = Image.new(
                "RGBA",
                (right - origin_x, bottom - origin_y),
                (0, 0, 0, 0),
            )
            for terrain, left, top in terrain_tiles:
                terrain_layer.alpha_composite(
                    terrain,
                    dest=(left - origin_x, top - origin_y),
                )
            terrain_layer = blend_compatible_biome_edges(
                terrain_layer,
                self.hex_map.cells,
                centers,
                radius,
                origin=(origin_x, origin_y),
            )
            terrain_photo = ImageTk.PhotoImage(
                terrain_layer,
                master=self.canvas,
            )
            self._create_image_item(
                origin_x,
                origin_y,
                terrain_photo,
                terrain_layer,
                anchor=tk.NW,
            )
            self.terrain_photo = terrain_photo

        for (q, r), data in self.hex_map.cells.items():
            cx, cy = self.app.cell_center(q, r)
            for feature in ("Fluss", "Straße"):
                for edge in self.hex_map.get_route_edges(data, feature):
                    ex, ey = edge_midpoint(cx, cy, radius, edge)
                    points = route_segment(
                        cx,
                        cy,
                        ex,
                        ey,
                        edge_seed(
                            q,
                            r,
                            q + edge + 1,
                            r - edge,
                            feature,
                        ),
                    )
                    self.draw_route_stroke(points, feature, radius)

        for feature in ("Fluss", "Straße"):
            for stroke in self.hex_map.paths.get(feature, []):
                points = [
                    (
                        radius + 24 + self.app.offset_x + point[0] * radius,
                        radius + 24 + self.app.offset_y + point[1] * radius,
                    )
                    for point in smooth_route_points(stroke, feature)
                ]
                if len(points) > 1:
                    self.draw_route_stroke(points, feature, radius)

        current_photo_cache = {}
        foreground_placements = (
            self.foreground_cache.get_placements(
                self.hex_map.cells,
                centers,
                radius,
            )
            if self.app.show_terrain_foregrounds
            else ()
        )
        for plant, left, top in foreground_placements:
            photo_entry = self.foreground_photo_cache.get(id(plant))
            if photo_entry is None or photo_entry[0] is not plant:
                photo = ImageTk.PhotoImage(plant, master=self.canvas)
            else:
                photo = photo_entry[1]
            current_photo_cache[id(plant)] = (plant, photo)
            self._create_image_item(
                left,
                top,
                photo,
                plant,
                anchor=tk.NW,
            )
        self.foreground_photo_cache = current_photo_cache

        if self.app.show_grid:
            alpha = 128 if self.app.half_grid_opacity else None
            for cx, cy in centers.values():
                self.draw_grid_hex(cx, cy, radius, line_width, alpha)

        for (q, r), data in self.hex_map.cells.items():
            cx, cy = self.app.cell_center(q, r)
            feature = data["feature"]
            if (
                feature not in ("Keins", "Fluss", "Straße")
                and feature not in FEATURE_ICONS
            ):
                self.draw_feature(cx, cy, radius, feature)
            if self.app.show_coords and radius >= 12:
                self.canvas.create_text(
                    cx,
                    cy + radius * 0.63,
                    text=f"{q},{r}",
                    fill="#1C2428",
                    font=("TkDefaultFont", max(6, int(7 * self.app.zoom))),
                )

        for q, r in sorted(
            self.hex_map.cells,
            key=lambda cell: (centers[cell][1], centers[cell][0]),
        ):
            data = self.hex_map.cells[(q, r)]
            if data["feature"] in FEATURE_ICONS:
                cx, cy = centers[(q, r)]
                self.draw_feature(cx, cy, radius, data["feature"])

        if (
            self.app.tool_type.get() == "feature"
            and self.app.current_tool.get() in ("Fluss", "Straße")
            and self.app.route_mode == "edit"
        ):
            for stroke_index, stroke in enumerate(self.hex_map.paths.get(
                self.app.current_tool.get(),
                [],
            )):
                for point_index, (x, y) in enumerate(stroke):
                    px = (
                        radius + 24 + self.app.offset_x + x * radius
                    )
                    py = (
                        radius + 24 + self.app.offset_y + y * radius
                    )
                    handle_radius = max(4, min(7, radius * 0.12))
                    self.canvas.create_oval(
                        px - handle_radius,
                        py - handle_radius,
                        px + handle_radius,
                        py + handle_radius,
                        fill=(
                            "#F4B942"
                            if (
                                (stroke_index, point_index)
                                in self.app.selected_route_points
                                or self.app.selected_route_point
                                == (stroke_index, point_index)
                            )
                            else "#FFF8D6"
                        ),
                        outline="#333333",
                        width=max(1, self.app.zoom),
                    )

        if self.app.route_selection_box is not None:
            self.canvas.create_rectangle(
                *self.app.route_selection_box,
                fill="#7AA6C2",
                stipple="gray25",
                outline="#426F8B",
                dash=(4, 2),
            )

        self.canvas.configure(
            scrollregion=(0, 0, max_x + 20, max_y + 20)
        )
        self._render_zoom = self.app.zoom
        self._displayed_zoom = self.app.zoom
