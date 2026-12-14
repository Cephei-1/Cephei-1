import math
import random
import tkinter as tk
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageTk

from config import BG, GRID, TERRAIN_BACKGROUNDS
from geometry import (
    edge_midpoint,
    edge_seed,
    hex_points,
    route_segment,
)
from terrain_foreground import TerrainForegroundCache


class CanvasRenderer:
    def __init__(self, canvas, hex_map, app):
        self.canvas = canvas
        self.hex_map = hex_map
        self.app = app
        self.photo_cache = {}
        self.source_cache = {}
        self.sampling_cache = {}
        self.render_radius = None
        self.foreground_cache = TerrainForegroundCache()
        self.foreground_photo_cache = {}

    def clear_photo_caches(self, radius):
        if radius != self.render_radius:
            self.photo_cache.clear()
            self.sampling_cache.clear()
            self.render_radius = radius

    def terrain_hex_image(
        self,
        biome,
        radius,
        q,
        r,
        grid_alpha=None,
        grid_width=1,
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

        if grid_alpha is not None:
            grid_color = tuple(
                int(GRID[index:index + 2], 16)
                for index in (1, 3, 5)
            ) + (0,)
            grid_layer = Image.new("RGBA", texture.size, grid_color)
            line_alpha = Image.new("L", texture.size, 0)
            points = hex_points(size / 2, size / 2, radius)
            ImageDraw.Draw(line_alpha).line(
                points + [points[0]],
                fill=grid_alpha,
                width=max(1, int(round(grid_width))),
                joint="curve",
            )
            grid_layer.putalpha(ImageChops.multiply(line_alpha, mask))
            texture = Image.alpha_composite(texture, grid_layer)
        return texture

    def draw_terrain_hex(
        self,
        cx,
        cy,
        radius,
        biome,
        q,
        r,
        grid_alpha=None,
        grid_width=1,
    ):
        cache_key = (
            biome,
            int(math.ceil(radius * 2)),
            radius,
            q,
            r,
            grid_alpha,
            grid_width,
        )
        photo = self.photo_cache.get(cache_key)
        if photo is None:
            image = self.terrain_hex_image(
                biome,
                radius,
                q,
                r,
                grid_alpha=grid_alpha,
                grid_width=grid_width,
            )
            photo = ImageTk.PhotoImage(image, master=self.canvas)
            self.photo_cache[cache_key] = photo
        self.canvas.create_image(cx, cy, image=photo)

    def draw_feature(self, cx, cy, radius, feature):
        if feature == "Berge":
            s = radius * 0.48
            self.canvas.create_polygon(
                cx - s, cy + s * 0.35,
                cx, cy - s,
                cx + s, cy + s * 0.35,
                fill="#77736B",
                outline="#37332E",
                width=1.5,
            )
            self.canvas.create_polygon(
                cx - s * 0.22, cy - s * 0.55,
                cx, cy - s,
                cx + s * 0.23, cy - s * 0.55,
                fill="#F2F0E9",
                outline="",
            )
        elif feature == "Burg":
            s = radius * 0.38
            self.canvas.create_rectangle(
                cx - s, cy - s * 0.35, cx + s, cy + s * 0.55,
                fill="#D9D4C7", outline="#4D4A45", width=2,
            )
            self.canvas.create_rectangle(
                cx - s * 1.1, cy - s * 0.7,
                cx - s * 0.48, cy + s * 0.55,
                fill="#B9B3A7", outline="#4D4A45",
            )
            self.canvas.create_rectangle(
                cx + s * 0.48, cy - s * 0.7,
                cx + s * 1.1, cy + s * 0.55,
                fill="#B9B3A7", outline="#4D4A45",
            )
            self.canvas.create_polygon(
                cx - radius * 0.18, cy + s * 0.55,
                cx, cy + s * 0.05,
                cx + radius * 0.18, cy + s * 0.55,
                fill="#463D35",
            )
        elif feature == "Dorf":
            s = radius * 0.24
            for dx, dy in [(-0.35, 0.1), (0.15, -0.2), (0.32, 0.28)]:
                x, y = cx + dx * radius, cy + dy * radius
                self.canvas.create_polygon(
                    x - s, y,
                    x, y - s * 0.8,
                    x + s, y,
                    fill="#8B3F2B",
                    outline="#4B2D22",
                )
                self.canvas.create_rectangle(
                    x - s * 0.8, y,
                    x + s * 0.8, y + s * 0.85,
                    fill="#E0C89A",
                    outline="#4B2D22",
                )
        elif feature == "Poi":
            s = radius * 0.1
            self.canvas.create_oval(
                cx - s, cy - s, cx + s, cy + s,
                fill="#978783",
                outline="#4B2D22",
            )

    def draw_route_stroke(self, points, feature, radius):
        flat = [value for point in points for value in point]
        if feature == "Fluss":
            outer, inner = "#147BAF", "#8EDAF4"
            outer_width = max(4, int(radius * 0.19))
            inner_width = max(2, int(radius * 0.075))
        else:
            outer, inner = "#6F5335", "#D6BD8D"
            outer_width = max(5, int(radius * 0.22))
            inner_width = max(2, int(radius * 0.11))
        for color, width in (
            (outer, outer_width),
            (inner, inner_width),
        ):
            self.canvas.create_line(
                *flat,
                fill=color,
                width=width,
                smooth=True,
                splinesteps=20,
                capstyle=tk.ROUND,
                joinstyle=tk.ROUND,
            )

    def draw_map(self):
        self.canvas.delete("all")
        radius = self.app.hex_size * self.app.zoom
        self.clear_photo_caches(radius)
        line_width = max(1, self.app.zoom)
        max_x = max_y = 0
        centers = {}

        for (q, r), data in self.hex_map.cells.items():
            cx, cy = self.app.cell_center(q, r)
            centers[(q, r)] = (cx, cy)
            grid_alpha = (
                128
                if self.app.show_grid and self.app.half_grid_opacity
                else None
            )
            self.draw_terrain_hex(
                cx,
                cy,
                radius,
                data["biome"],
                q,
                r,
                grid_alpha=grid_alpha,
                grid_width=line_width,
            )
            max_x = max(max_x, cx + radius + 10)
            max_y = max(max_y, cy + radius + 10)

        current_photo_cache = {}
        for plant, left, top in self.foreground_cache.get_placements(
            self.hex_map.cells,
            centers,
            radius,
        ):
            photo_entry = self.foreground_photo_cache.get(id(plant))
            if photo_entry is None or photo_entry[0] is not plant:
                photo = ImageTk.PhotoImage(plant, master=self.canvas)
            else:
                photo = photo_entry[1]
            current_photo_cache[id(plant)] = (plant, photo)
            self.canvas.create_image(
                left,
                top,
                anchor=tk.NW,
                image=photo,
            )
        self.foreground_photo_cache = current_photo_cache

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
                    for point in stroke
                ]
                if len(points) > 1:
                    self.draw_route_stroke(points, feature, radius)

        for (q, r), data in self.hex_map.cells.items():
            cx, cy = self.app.cell_center(q, r)
            feature = data["feature"]
            if feature not in ("Keins", "Fluss", "Straße"):
                self.draw_feature(cx, cy, radius, feature)
            points = hex_points(cx, cy, radius)
            if self.app.show_grid and not self.app.half_grid_opacity:
                self.canvas.create_polygon(
                    points,
                    fill="",
                    outline=GRID,
                    width=line_width,
                )
            if self.app.show_coords and radius >= 12:
                self.canvas.create_text(
                    cx,
                    cy + radius * 0.63,
                    text=f"{q},{r}",
                    fill="#1C2428",
                    font=("TkDefaultFont", max(6, int(7 * self.app.zoom))),
                )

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
