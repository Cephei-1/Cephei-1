import math
import random
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter

from geometry import edge_seed, hex_neighbors, hex_points


@lru_cache(maxsize=8)
def _water_texture(tile_size):
    source_path = (
        Path(__file__).resolve().parent
        / "assets"
        / "terrain"
        / "water1.png"
    )
    with Image.open(source_path) as source:
        source = source.convert("RGB")
    sampling_size = int(math.ceil(tile_size / 0.7))
    texture_source = source.resize(
        (sampling_size, sampling_size),
        Image.LANCZOS,
    )
    return texture_source, sampling_size - tile_size, tile_size


def _bay_contour(edge_start, edge_end, inward, depth, roughness, rng, branch):
    edge_length = math.hypot(
        edge_end[0] - edge_start[0],
        edge_end[1] - edge_start[1],
    )
    tangent = (
        (edge_end[0] - edge_start[0]) / edge_length,
        (edge_end[1] - edge_start[1]) / edge_length,
    )
    bend = rng.uniform(-0.2, 0.2) * depth
    control_start = (
        edge_end[0] + inward[0] * depth * 1.35 + tangent[0] * bend,
        edge_end[1] + inward[1] * depth * 1.35 + tangent[1] * bend,
    )
    control_end = (
        edge_start[0] + inward[0] * depth * 1.35 - tangent[0] * bend,
        edge_start[1] + inward[1] * depth * 1.35 - tangent[1] * bend,
    )
    phase = rng.uniform(0, math.tau)
    fine_phase = rng.uniform(0, math.tau)
    branch_center = rng.uniform(0.3, 0.7)
    contour = []
    for step in range(41):
        t = step / 40
        u = 1 - t
        x = (
            u**3 * edge_end[0]
            + 3 * u**2 * t * control_start[0]
            + 3 * u * t**2 * control_end[0]
            + t**3 * edge_start[0]
        )
        y = (
            u**3 * edge_end[1]
            + 3 * u**2 * t * control_start[1]
            + 3 * u * t**2 * control_end[1]
            + t**3 * edge_start[1]
        )
        wave = roughness * math.sin(math.pi * t) * (
            0.65 * math.sin(2 * math.tau * t + phase)
            + 0.25 * math.sin(5 * math.tau * t + fine_phase)
            + 0.1 * math.sin(9 * math.tau * t + phase + fine_phase)
        )
        depth_wave = roughness * 0.4 * math.sin(math.pi * t) * (
            0.65 * math.sin(3 * math.pi * t + fine_phase)
            + 0.35 * math.sin(7 * math.pi * t + phase)
        )
        branch_lobe = branch * math.exp(
            -((t - branch_center) / 0.16) ** 2
        )
        contour.append(
            (
                x
                + tangent[0] * wave
                + inward[0] * (depth_wave + branch_lobe),
                y
                + tangent[1] * wave
                + inward[1] * (depth_wave + branch_lobe),
            )
        )
    return contour


def _paste_mask_max(destination, source, left, top):
    dest_left = max(0, left)
    dest_top = max(0, top)
    dest_right = min(destination.width, left + source.width)
    dest_bottom = min(destination.height, top + source.height)
    if dest_left >= dest_right or dest_top >= dest_bottom:
        return
    source_box = (
        dest_left - left,
        dest_top - top,
        dest_right - left,
        dest_bottom - top,
    )
    destination_box = (dest_left, dest_top, dest_right, dest_bottom)
    combined = ImageChops.lighter(
        destination.crop(destination_box),
        source.crop(source_box),
    )
    destination.paste(combined, (dest_left, dest_top))


def _coast_texture_layer(image_size, texture_source, max_offset, tile_size, seed):
    texture = Image.new("RGB", image_size)
    for tile_y, top in enumerate(range(0, image_size[1], tile_size)):
        for tile_x, left in enumerate(range(0, image_size[0], tile_size)):
            rng = random.Random(
                int(seed)
                + tile_x * 73856093
                + tile_y * 19349663
                + len("Wasser") * 83492791
            )
            crop_left = rng.randint(0, max_offset)
            crop_top = rng.randint(0, max_offset)
            tile = texture_source.crop(
                (
                    crop_left,
                    crop_top,
                    crop_left + tile_size,
                    crop_top + tile_size,
                )
            )
            texture.paste(tile, (left, top))
    return texture.convert("RGBA")


def render_coastal_water(
    cells,
    centers,
    radius,
    image_size,
    origin=(0, 0),
    frequency=100,
    depth=60,
    irregularity=55,
    branching=30,
    seed=17,
):
    """Draw shallow, edge-wide inlets clipped to their coastal hexes."""
    layer = Image.new("RGBA", image_size, (0, 0, 0, 0))
    frequency = max(0, min(100, int(frequency)))
    if frequency == 0 or not cells:
        return layer

    tile_size = max(1, int(math.ceil(radius * 2)))
    texture_source, max_offset, texture_tile_size = _water_texture(tile_size)
    inlets = {}
    coastal_cells = {}
    patch_size = max(3, int(math.ceil(radius * 3)))

    for (q, r), data in cells.items():
        if data.get("biome") == "Wasser":
            continue
        water_neighbors = [
            neighbor
            for neighbor in hex_neighbors(q, r)
            if neighbor in cells and cells[neighbor].get("biome") == "Wasser"
        ]
        if not water_neighbors:
            continue

        selected_edges = []
        for water_position in water_neighbors:
            edge_rng = random.Random(
                int(seed)
                + edge_seed(
                    q,
                    r,
                    water_position[0],
                    water_position[1],
                    "coast",
                )
            )
            if edge_rng.random() < frequency / 100:
                selected_edges.append(water_position)
        if selected_edges:
            coastal_cells[(q, r)] = selected_edges

    for (q, r), water_neighbors in coastal_cells.items():
        cx, cy = centers[(q, r)]
        patch_left = int(round(cx - origin[0] - patch_size / 2))
        patch_top = int(round(cy - origin[1] - patch_size / 2))
        land_mask = Image.new("L", (patch_size, patch_size), 0)
        ImageDraw.Draw(land_mask).polygon(
            [
                (x - origin[0] - patch_left, y - origin[1] - patch_top)
                for x, y in hex_points(cx, cy, radius)
            ],
            fill=255,
        )
        mask = Image.new("L", (patch_size, patch_size), 0)
        for edge_water in water_neighbors:
            cx_water, cy_water = centers[edge_water]
            dx, dy = cx_water - cx, cy_water - cy
            distance = math.hypot(dx, dy) or 1
            outward = (dx / distance, dy / distance)
            inward = (-outward[0], -outward[1])
            tangent = (-outward[1], outward[0])
            edge_distance = radius * math.sqrt(3) / 2
            midpoint = (
                cx + outward[0] * edge_distance,
                cy + outward[1] * edge_distance,
            )
            edge_start = (
                midpoint[0] - tangent[0] * radius / 2,
                midpoint[1] - tangent[1] * radius / 2,
            )
            edge_end = (
                midpoint[0] + tangent[0] * radius / 2,
                midpoint[1] + tangent[1] * radius / 2,
            )
            rng = random.Random(
                int(seed)
                + edge_seed(
                    q,
                    r,
                    edge_water[0],
                    edge_water[1],
                    "coast",
                )
            )
            rng.random()
            depth_value = radius * (
                0.04 + 0.18 * max(0, min(100, depth)) / 100
            ) * rng.uniform(0.2, 1)
            roughness = (
                radius
                * max(0, min(100, irregularity))
                / 100
                * 0.3
            )
            branch_depth = (
                radius
                * 0.025
                * max(0, min(100, branching))
                / 100
                if rng.random() < max(0, min(100, branching)) / 100
                else 0
            )
            if len(water_neighbors) >= 5:
                depth_value = min(depth_value, radius * 0.045)
                roughness = min(roughness, radius * 0.08)
                branch_depth = 0
            contour = _bay_contour(
                edge_start,
                edge_end,
                inward,
                depth_value,
                roughness,
                rng,
                branch_depth,
            )
            edge_mask = Image.new("L", (patch_size, patch_size), 0)
            polygon = [edge_start, edge_end] + list(reversed(contour))
            ImageDraw.Draw(edge_mask).polygon(
                [
                    (x - origin[0] - patch_left, y - origin[1] - patch_top)
                    for x, y in polygon
                ],
                fill=255,
            )
            edge_mask = ImageChops.multiply(edge_mask, land_mask)
            mask = ImageChops.lighter(mask, edge_mask)

        inlets[(q, r)] = {
            "mask": mask,
            "left": patch_left,
            "top": patch_top,
        }

    if not inlets:
        return layer

    coastal_land = Image.new("L", image_size, 0)
    land_draw = ImageDraw.Draw(coastal_land)
    for position in inlets:
        cx, cy = centers[position]
        points = hex_points(cx - origin[0], cy - origin[1], radius)
        land_draw.polygon(points, fill=255)

    raw_inlets = Image.new("L", image_size, 0)
    for inlet in inlets.values():
        _paste_mask_max(
            raw_inlets,
            inlet["mask"],
            inlet["left"],
            inlet["top"],
        )
    smoothed_inlets = raw_inlets.filter(
        ImageFilter.GaussianBlur(max(0.7, radius * 0.045))
    )
    coastal_water = ImageChops.multiply(smoothed_inlets, coastal_land)

    texture_layer = _coast_texture_layer(
        image_size,
        texture_source,
        max_offset,
        texture_tile_size,
        seed,
    )
    texture_layer.putalpha(coastal_water)
    layer = texture_layer

    hard_coastline = coastal_water.point(
        lambda pixel: 255 if pixel >= 128 else 0
    )
    outline_width = max(1, int(round(radius * 0.04)))
    outline = ImageChops.subtract(
        hard_coastline.filter(ImageFilter.MaxFilter(outline_width * 2 + 1)),
        hard_coastline,
    )
    outline = ImageChops.multiply(outline, coastal_land)
    outline_layer = Image.new("RGBA", image_size, "#26363B")
    outline_layer.putalpha(outline)
    layer = Image.alpha_composite(layer, outline_layer)
    return layer
