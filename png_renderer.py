import math
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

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
    axial_to_pixel,
    edge_midpoint,
    edge_seed,
    hex_points,
    route_segment,
)
from map_icon_utils import clip_map_icon_lower_edges
from route_rendering import make_route_image, smooth_route_points
from terrain_blending import blend_compatible_biome_edges
from terrain_foreground import TerrainForegroundCache


def load_font(size, bold=False):
    candidates = (
        ["DejaVuSans-Bold.ttf", "arialbd.ttf"]
        if bold
        else ["DejaVuSans.ttf", "arial.ttf"]
    )
    for name in candidates:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            pass
    return ImageFont.load_default()


class PngRenderer:
    def __init__(self, hex_map, app):
        self.hex_map = hex_map
        self.app = app
        self.foreground_cache = TerrainForegroundCache()
        self.feature_icon_sources = {}
        self.source_cache = {}
        self.sampling_cache = {}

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

    def draw_feature(self, image, draw, cx, cy, radius, feature):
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
            icon_top = (
                int(round(cy + radius - icon.height))
                if coverage > 1
                else int(round(cy - icon.height / 2))
            )
            icon_top -= int(round(radius * FEATURE_ICON_VERTICAL_OFFSET.get(feature, 0)))
            icon = clip_map_icon_lower_edges(
                icon,
                icon_left,
                icon_top,
                int(round(cx)),
                int(round(cy)),
                radius,
            )
            image.paste(
                icon,
                (
                    icon_left,
                    icon_top,
                ),
                icon,
            )
        elif feature == "Fluss":
            points = [
                (cx - radius * 0.55, cy - radius * 0.1),
                (cx - radius * 0.1, cy + radius * 0.15),
                (cx + radius * 0.12, cy - radius * 0.2),
                (cx + radius * 0.55, cy + radius * 0.08),
            ]
            draw.line(points, fill="#147BAF", width=max(4, int(radius * 0.16)), joint="curve")
            draw.line(points, fill="#8EDAF4", width=max(2, int(radius * 0.06)), joint="curve")
        elif feature == "Straße":
            points = [
                (cx - radius * 0.55, cy + radius * 0.25),
                (cx - radius * 0.05, cy - radius * 0.05),
                (cx + radius * 0.55, cy + radius * 0.2),
            ]
            draw.line(points, fill="#6F5335", width=max(5, int(radius * 0.2)), joint="curve")
            draw.line(points, fill="#D6BD8D", width=max(2, int(radius * 0.1)), joint="curve")
    def render(self, scale=3, align_foundry_grid=False):
        radius = int(self.app.hex_size * scale)
        line_width = max(2, scale)
        if align_foundry_grid:
            margin_x = radius * math.sqrt(3)
            margin_y = radius
            width = math.ceil(radius * math.sqrt(3) * (self.hex_map.cols + 1))
            height = math.ceil(radius * (1.5 * (self.hex_map.rows - 1) + 2))
        else:
            grid_padding = line_width + 1 if self.app.show_grid else 0
            margin_x = radius * math.sqrt(3) / 2 + grid_padding
            margin_y = radius + grid_padding
            width = math.ceil(
                radius * math.sqrt(3) * (self.hex_map.cols + 0.5)
            ) + 2 * grid_padding
            height = math.ceil(
                radius * (1.5 * (self.hex_map.rows - 1) + 2)
            ) + 2 * grid_padding

        image = Image.new("RGB", (width, height), BG)
        draw = ImageDraw.Draw(image)
        coord_font = load_font(max(10, int(10 * scale / 2)))
        centers = {}

        for (q, r), data in self.hex_map.cells.items():
            px, py = axial_to_pixel(q, r, radius)
            cx, cy = px + margin_x, py + margin_y
            centers[(q, r)] = (cx, cy)
            terrain = self.terrain_hex_image(
                data["biome"],
                radius,
                q,
                r,
            )
            left = int(round(cx - terrain.width / 2))
            top = int(round(cy - terrain.height / 2))
            image.paste(terrain, (left, top), terrain)

        image = blend_compatible_biome_edges(
            image,
            self.hex_map.cells,
            centers,
            radius,
            origin=(0, 0),
        )
        if getattr(self.app, "coastal_water_generated", False):
            water_layer = render_coastal_water(
                self.hex_map.cells,
                centers,
                radius,
                image.size,
                frequency=getattr(self.app, "coastal_water_frequency", 100),
                depth=getattr(self.app, "coastal_water_depth", 60),
                irregularity=getattr(
                    self.app,
                    "coastal_water_irregularity",
                    55,
                ),
                branching=getattr(self.app, "coastal_water_branching", 30),
                seed=getattr(self.app, "coastal_water_seed", 17),
            )
            image.paste(water_layer, (0, 0), water_layer)
        draw = ImageDraw.Draw(image)

        for (q, r), data in self.hex_map.cells.items():
            cx, cy = centers[(q, r)]
            for feature in ("Fluss", "Straße"):
                for edge in self.hex_map.get_route_edges(data, feature):
                    ex, ey = edge_midpoint(cx, cy, radius, edge)
                    points = route_segment(
                        cx,
                        cy,
                        ex,
                        ey,
                        edge_seed(q, r, q + edge + 1, r - edge, feature),
                    )
                    route = make_route_image(points, feature, radius)
                    if route is not None:
                        route_image, left, top = route
                        image.paste(route_image, (left, top), route_image)

        for feature in ("Fluss", "Straße"):
            for stroke in self.hex_map.paths.get(feature, []):
                points = [
                    (
                        margin_x + point[0] * radius,
                        margin_y + point[1] * radius,
                    )
                    for point in smooth_route_points(stroke, feature)
                ]
                route = make_route_image(points, feature, radius)
                if route is not None:
                    route_image, left, top = route
                    image.paste(route_image, (left, top), route_image)

        if self.app.show_terrain_foregrounds:
            for plant, left, top in self.foreground_cache.get_placements(
                self.hex_map.cells,
                centers,
                radius,
            ):
                image.paste(plant, (left, top), plant)

        if self.app.show_grid:
            if self.app.half_grid_opacity:
                grid_color = tuple(
                    int(GRID[index:index + 2], 16)
                    for index in (1, 3, 5)
                ) + (128,)
                grid_layer = Image.new("RGBA", image.size, (0, 0, 0, 0))
                grid_draw = ImageDraw.Draw(grid_layer)
                for cx, cy in centers.values():
                    points = hex_points(cx, cy, radius)
                    grid_draw.line(
                        points + [points[0]],
                        fill=grid_color,
                        width=line_width,
                        joint="curve",
                    )
                image = Image.alpha_composite(image.convert("RGBA"), grid_layer)
                image = image.convert("RGB")
                draw = ImageDraw.Draw(image)
            else:
                for cx, cy in centers.values():
                    points = hex_points(cx, cy, radius)
                    draw.line(
                        points + [points[0]],
                        fill=GRID,
                        width=line_width,
                    )

        for (q, r), data in self.hex_map.cells.items():
            cx, cy = centers[(q, r)]
            if (
                data["feature"] not in ("Keins", "Fluss", "Straße")
                and data["feature"] not in FEATURE_ICONS
            ):
                self.draw_feature(
                    image,
                    draw,
                    cx,
                    cy,
                    radius,
                    data["feature"],
                )
            if self.app.show_coords:
                draw.text(
                    (cx, cy + radius * 0.62),
                    f"{q},{r}",
                    fill="#1C2428",
                    font=coord_font,
                    anchor="mm",
                )
        for q, r in sorted(
            self.hex_map.cells,
            key=lambda cell: (centers[cell][1], centers[cell][0]),
        ):
            data = self.hex_map.cells[(q, r)]
            if data["feature"] in FEATURE_ICONS:
                cx, cy = centers[(q, r)]
                self.draw_feature(
                    image,
                    draw,
                    cx,
                    cy,
                    radius,
                    data["feature"],
                )
        return image
