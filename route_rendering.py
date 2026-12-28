import math
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw

from config import TERRAIN_BACKGROUNDS
from geometry import curved_path


@lru_cache(maxsize=1)
def load_river_texture():
    path = (
        Path(__file__).resolve().parent
        / "assets"
        / "terrain"
        / TERRAIN_BACKGROUNDS["Wasser"]
    )
    with Image.open(path) as source:
        return source.convert("RGBA")


def smooth_route_points(points, feature):
    if len(points) < 3:
        if len(points) < 2:
            return points
        seed = 1 if feature == "Fluss" else 2
        for x, y in points:
            seed = (seed * 31 + round(x * 100000)) * 31 + round(y * 100000)
        return curved_path(
            *points[0],
            *points[1],
            seed,
            bend=0.045,
            steps=14,
        )

    smoothed = [points[0]]
    steps = 8
    for index in range(len(points) - 1):
        p0 = points[max(0, index - 1)]
        p1 = points[index]
        p2 = points[index + 1]
        p3 = points[min(len(points) - 1, index + 2)]
        for step in range(1, steps + 1):
            if step == steps:
                smoothed.append(p2)
                continue
            t = step / steps
            t_squared = t * t
            t_cubed = t_squared * t
            smoothed.append(
                tuple(
                    0.5 * (
                        2 * p1[axis]
                        + (-p0[axis] + p2[axis]) * t
                        + (
                            2 * p0[axis]
                            - 5 * p1[axis]
                            + 4 * p2[axis]
                            - p3[axis]
                        ) * t_squared
                        + (
                            -p0[axis]
                            + 3 * p1[axis]
                            - 3 * p2[axis]
                            + p3[axis]
                        ) * t_cubed
                    )
                    for axis in (0, 1)
                )
            )
    return smoothed


def make_route_image(points, feature, radius):
    if len(points) < 2:
        return None

    if feature == "Fluss":
        outer = "#727070"
        outer_width = max(2, int(radius * 0.10))
        inner_width = max(2, int(radius * 0.075))
    else:
        outer = "#6F5335"
        outer_width = max(5, int(radius * 0.22))
        inner_width = max(2, int(radius * 0.11))

    padding = math.ceil(max(outer_width, inner_width) / 2) + 1
    left = math.floor(min(point[0] for point in points) - padding)
    top = math.floor(min(point[1] for point in points) - padding)
    right = math.ceil(max(point[0] for point in points) + padding)
    bottom = math.ceil(max(point[1] for point in points) + padding)
    size = (max(1, right - left + 1), max(1, bottom - top + 1))
    local_points = [(x - left, y - top) for x, y in points]

    image = Image.new("RGBA", size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    draw.line(
        local_points,
        fill=outer,
        width=outer_width,
        joint="curve",
    )

    if feature == "Fluss":
        mask = Image.new("L", size, 0)
        ImageDraw.Draw(mask).line(
            local_points,
            fill=255,
            width=inner_width,
            joint="curve",
        )
        tile_size = max(16, int(round(radius * 2)))
        tile = load_river_texture().resize(
            (tile_size, tile_size),
            Image.LANCZOS,
        )
        texture = Image.new("RGBA", size, (0, 0, 0, 0))
        x_offset = -(left % tile_size)
        y_offset = -(top % tile_size)
        for y in range(y_offset, size[1], tile_size):
            for x in range(x_offset, size[0], tile_size):
                texture.paste(tile, (x, y))
        texture.putalpha(
            ImageChops.multiply(texture.getchannel("A"), mask)
        )
        image = Image.alpha_composite(image, texture)
    else:
        draw.line(
            local_points,
            fill="#D6BD8D",
            width=inner_width,
            joint="curve",
        )

    return image, left, top
