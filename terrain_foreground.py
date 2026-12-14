import math
import random
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

from config import TERRAIN_FOREGROUNDS
from geometry import hex_neighbors, hex_points


@lru_cache(maxsize=None)
def load_plant(filename):
    path = Path(__file__).resolve().parent / "assets" / "plants" / filename
    with Image.open(path) as source:
        return source.convert("RGBA")


@lru_cache(maxsize=256)
def resize_plant(filename, width, height):
    return load_plant(filename).resize((width, height), Image.LANCZOS)


def _cell_biome_mask(position, biome, cells, centers, radius):
    local_cells = {position}
    for neighbor in hex_neighbors(*position):
        if cells.get(neighbor, {}).get("biome") == biome:
            local_cells.add(neighbor)

    margin = max(1, int(round(radius * 0.08)))
    padding = margin + 2
    left = max(
        0,
        math.floor(min(centers[cell][0] for cell in local_cells) - radius)
        - padding,
    )
    top = max(
        0,
        math.floor(min(centers[cell][1] for cell in local_cells) - radius)
        - padding,
    )
    right = (
        math.ceil(max(centers[cell][0] for cell in local_cells) + radius)
        + padding
    )
    bottom = (
        math.ceil(max(centers[cell][1] for cell in local_cells) + radius)
        + padding
    )
    mask = Image.new("L", (right - left, bottom - top), 0)
    draw = ImageDraw.Draw(mask)
    for cell in local_cells:
        cx, cy = centers[cell]
        draw.polygon(
            hex_points(cx - left, cy - top, radius),
            fill=255,
        )
    mask = mask.filter(ImageFilter.MinFilter(margin * 2 + 1))
    return mask, left, top


def _fits_interior(image, center, mask, mask_origin):
    alpha_bounds = image.getchannel("A").getbbox()
    if not alpha_bounds:
        return False

    left = int(round(center[0] - image.width / 2)) + alpha_bounds[0]
    top = int(round(center[1] - image.height / 2)) + alpha_bounds[1]
    right = int(round(center[0] - image.width / 2)) + alpha_bounds[2]
    bottom = int(round(center[1] - image.height / 2)) + alpha_bounds[3]
    crop = mask.crop(
        (
            left - mask_origin[0],
            top - mask_origin[1],
            right - mask_origin[0],
            bottom - mask_origin[1],
        )
    )
    return crop.size == (right - left, bottom - top) and crop.getextrema() == (
        255,
        255,
    )


def _place_plant(
    filename,
    scale,
    centers,
    radius,
    mask,
    mask_origin,
    placements,
    occupied,
):
    source = load_plant(filename)
    height = max(1, int(radius * scale))
    width = max(1, int(source.width * height / source.height))
    plant = resize_plant(filename, width, height)
    half_diagonal = math.hypot(width / 2, height / 2)
    best_center = None
    best_score = float("-inf")
    for center in centers:
        if not _fits_interior(plant, center, mask, mask_origin):
            continue
        score = 0
        if occupied:
            score = min(
                math.hypot(center[0] - other_x, center[1] - other_y)
                - half_diagonal
                - other_diagonal
                for other_x, other_y, other_diagonal in occupied
            )
        if score > best_score:
            best_center = center
            best_score = score

    if best_center is None:
        return False

    left = int(round(best_center[0] - width / 2))
    top = int(round(best_center[1] - height / 2))
    placements.append((plant, left, top))
    occupied.append((best_center[0], best_center[1], half_diagonal))
    return True


def _placements_for_cell(position, cells, centers, radius):
    biome = cells[position].get("biome")
    filenames = TERRAIN_FOREGROUNDS.get(biome)
    if not filenames:
        return []

    q, r = position
    rng = random.Random(
        q * 73856093 + r * 19349663 + len(biome) * 83492791
    )
    mask, mask_left, mask_top = _cell_biome_mask(
        position,
        biome,
        cells,
        centers,
        radius,
    )
    cx, cy = centers[position]
    plants = [
        (filename, rng.uniform(0.65, 0.9))
        for filename in filenames
    ]

    # small_plant_filenames = (
    #     ("junglePlant1.webp", "junglePlant2.webp")
    #     if biome == "Dschungel"
    #     else filenames
    # )
    # for filename in small_plant_filenames:
    #     if filename in filenames:
    #         plants.extend(
    #             (filename, rng.uniform(0.3, 0.5))
    #             for _ in range(rng.randint(1, 3))
    #         )

    rng.shuffle(plants)
    placements = []
    occupied = []
    for filename, scale in plants:
        candidates = [
            (
                cx + rng.uniform(-radius * 0.55, radius * 0.55),
                cy + rng.uniform(-radius * 0.55, radius * 0.55),
            )
            for _ in range(24)
        ]
        candidates.append((cx, cy))
        _place_plant(
            filename,
            scale,
            candidates,
            radius,
            mask,
            (mask_left, mask_top),
            placements,
            occupied,
        )

    return placements


class TerrainForegroundCache:
    def __init__(self):
        self._placements = {}
        self._signatures = {}
        self._radius = None

    def get_placements(self, cells, centers, radius):
        if radius != self._radius:
            self._placements.clear()
            self._signatures.clear()
            self._radius = radius

        for position in self._placements.keys() - cells.keys():
            del self._placements[position]
            del self._signatures[position]

        for position, data in cells.items():
            neighbors = tuple(
                (
                    neighbor,
                    cells.get(neighbor, {}).get("biome"),
                    centers.get(neighbor),
                )
                for neighbor in hex_neighbors(*position)
            )
            signature = (
                data.get("biome"),
                neighbors,
                centers[position],
            )
            if self._signatures.get(position) != signature:
                self._placements[position] = _placements_for_cell(
                    position,
                    cells,
                    centers,
                    radius,
                )
                self._signatures[position] = signature

        return [
            placement
            for position in cells
            for placement in self._placements[position]
        ]
