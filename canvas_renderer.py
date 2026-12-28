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
from coastal_water import render_coastal_water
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
        self._coastal_water_cached_key = None
        self._coastal_water_layer = None
        self.coastal_water_photo = None
        self._terrain_cached_key = None
        self._terrain_layer = None
        self._terrain_photo = None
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

    def _get_terrain_image(self, centers, radius):
        tile_size = max(1, int(math.ceil(radius * 2)))
        tile_origins = {
            position: (
                int(round(center[0] - tile_size / 2)),
                int(round(center[1] - tile_size / 2)),
            )
            for position, center in centers.items()
        }
        origin_x = min(left for left, _ in tile_origins.values())
        origin_y = min(top for _, top in tile_origins.values())
        right = max(left + tile_size for left, _ in tile_origins.values())
        bottom = max(top + tile_size for _, top in tile_origins.values())
        image_size = (right - origin_x, bottom - origin_y)
        cell_biomes = tuple(
            sorted(
                (position, data["biome"])
                for position, data in self.hex_map.cells.items()
            )
        )
        relative_centers = tuple(
            sorted(
                (
                    position,
                    round(center[0] - origin_x, 5),
                    round(center[1] - origin_y, 5),
                )
                for position, center in centers.items()
            )
        )
        cache_key = (cell_biomes, relative_centers, radius, image_size)
        if cache_key != self._terrain_cached_key:
            terrain_layer = Image.new("RGBA", image_size, (0, 0, 0, 0))
            for position, data in self.hex_map.cells.items():
                terrain = self.terrain_hex_image(
                    data["biome"],
                    radius,
                    *position,
                )
                left, top = tile_origins[position]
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
            self._terrain_layer = terrain_layer
            self._terrain_photo = ImageTk.PhotoImage(
                terrain_layer,
                master=self.canvas,
            )
            self._terrain_cached_key = cache_key
        return (
            self._terrain_layer,
            self._terrain_photo,
            (origin_x, origin_y),
        )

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

    def _make_coastal_water_cache_key(
        self,
        centers,
        radius,
        image_size,
        origin,
    ):
        settings = (
            getattr(self.app, "coastal_water_frequency", 100),
            getattr(self.app, "coastal_water_depth", 60),
            getattr(self.app, "coastal_water_irregularity", 55),
            getattr(self.app, "coastal_water_branching", 30),
            getattr(self.app, "coastal_water_seed", 17),
        )
        cells = tuple(
            sorted(
                (position, data.get("biome") == "Wasser")
                for position, data in self.hex_map.cells.items()
            )
        )
        relative_centers = tuple(
            sorted(
                (
                    position,
                    round(center[0] - origin[0], 5),
                    round(center[1] - origin[1], 5),
                )
                for position, center in centers.items()
            )
        )
        return cells, relative_centers, radius, image_size, settings

    def _get_coastal_water_image(self, centers, radius, image_size, origin):
        cache_key = self._make_coastal_water_cache_key(
            centers,
            radius,
            image_size,
            origin,
        )
        if cache_key != self._coastal_water_cached_key:
            self._coastal_water_layer = render_coastal_water(
                self.hex_map.cells,
                centers,
                radius,
                image_size,
                origin=origin,
                frequency=getattr(
                    self.app,
                    "coastal_water_frequency",
                    100,
                ),
                depth=getattr(self.app, "coastal_water_depth", 60),
                irregularity=getattr(
                    self.app,
                    "coastal_water_irregularity",
                    55,
                ),
                branching=getattr(self.app, "coastal_water_branching", 30),
                seed=getattr(self.app, "coastal_water_seed", 17),
            )
            self.coastal_water_photo = ImageTk.PhotoImage(
                self._coastal_water_layer,
                master=self.canvas,
            )
            self._coastal_water_cached_key = cache_key
        return self._coastal_water_layer, self.coastal_water_photo

    def generate_coastal_water(self):
        centers = {
            position: self.app.cell_center(*position)
            for position in self.hex_map.cells
        }
        if not centers:
            return
        radius = self.app.hex_size * self.app.zoom
        terrain_layer, _, origin = self._get_terrain_image(centers, radius)
        self._get_coastal_water_image(
            centers,
            radius,
            terrain_layer.size,
            origin,
        )
        self.app.coastal_water_generated = True

    def _get_cached_coastal_water_image(
        self,
        centers,
        radius,
        image_size,
        origin,
    ):
        if self._coastal_water_cached_key is None:
            return None
        cache_key = self._make_coastal_water_cache_key(
            centers,
            radius,
            image_size,
            origin,
        )
        if cache_key != self._coastal_water_cached_key:
            self._coastal_water_cached_key = None
            self._coastal_water_layer = None
            self.coastal_water_photo = None
            self.app.coastal_water_generated = False
            return None
        return self._coastal_water_layer, self.coastal_water_photo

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

        for (q, r), data in self.hex_map.cells.items():
            cx, cy = self.app.cell_center(q, r)
            centers[(q, r)] = (cx, cy)
            max_x = max(max_x, cx + radius + 10)
            max_y = max(max_y, cy + radius + 10)

        if centers:
            terrain_layer, terrain_photo, origin = self._get_terrain_image(
                centers,
                radius,
            )
            origin_x, origin_y = origin
            self._create_image_item(
                origin_x,
                origin_y,
                terrain_photo,
                terrain_layer,
                anchor=tk.NW,
            )
            self.terrain_photo = terrain_photo

            cached_coast = (
                self._get_cached_coastal_water_image(
                    centers,
                    radius,
                    terrain_layer.size,
                    (origin_x, origin_y),
                )
                if getattr(self.app, "coastal_water_generated", False)
                else None
            )
            if cached_coast is not None:
                water_layer, water_photo = cached_coast
                self._create_image_item(
                    origin_x,
                    origin_y,
                    water_photo,
                    water_layer,
                    anchor=tk.NW,
                )
                self.coastal_water_photo = water_photo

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
