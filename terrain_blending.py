import math

from PIL import Image, ImageDraw, ImageFilter

from config import BIOME_BLEND_GROUPS
from geometry import hex_neighbors, hex_points


def blend_compatible_biome_edges(image, cells, centers, radius, origin=(0, 0)):
    mask_blur_radius = 1
    texture_blur_radius = 4
    blend_groups = {
        biome: group
        for group in BIOME_BLEND_GROUPS
        for biome in group
    }
    seam_mask = Image.new("L", image.size, 0)
    draw = ImageDraw.Draw(seam_mask)
    edge_half_angle = math.radians(30)

    for position, data in cells.items():
        biome = data.get("biome")
        group = blend_groups.get(biome)
        if group is None:
            continue

        cx, cy = centers[position]
        for neighbor in hex_neighbors(*position):
            if position >= neighbor or neighbor not in cells:
                continue
            neighbor_biome = cells[neighbor].get("biome")
            if neighbor_biome == biome or neighbor_biome not in group:
                continue

            nx, ny = centers[neighbor]
            angle = math.atan2(ny - cy, nx - cx)
            endpoints = [
                (
                    cx + radius * math.cos(angle + offset) - origin[0],
                    cy + radius * math.sin(angle + offset) - origin[1],
                )
                for offset in (-edge_half_angle, edge_half_angle)
            ]
            draw.line(
                endpoints,
                fill=255,
                width=6,
            )

    if seam_mask.getbbox() is None:
        return image

    seam_mask = seam_mask.filter(
        ImageFilter.GaussianBlur(mask_blur_radius)
    )

    group_mask = Image.new("L", image.size, 0)
    group_draw = ImageDraw.Draw(group_mask)
    for position, data in cells.items():
        if data.get("biome") not in blend_groups:
            continue
        cx, cy = centers[position]
        group_draw.polygon(
            hex_points(cx - origin[0], cy - origin[1], radius),
            fill=255,
        )

    group_layer = image.convert("RGBA")
    group_layer.putalpha(group_mask)
    softened = (
        group_layer.convert("RGBa")
        .filter(ImageFilter.GaussianBlur(texture_blur_radius))
        .convert("RGBA")
    )
    if image.mode == "RGBA":
        softened.putalpha(image.getchannel("A"))
    else:
        softened = softened.convert(image.mode)
    return Image.composite(softened, image, seam_mask)
