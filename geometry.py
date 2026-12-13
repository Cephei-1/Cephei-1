import math
import random


def hex_points(cx, cy, radius):
    return [
        (
            cx + radius * math.cos(math.radians(60 * i - 30)),
            cy + radius * math.sin(math.radians(60 * i - 30)),
        )
        for i in range(6)
    ]


def axial_to_pixel(q, r, radius):
    return (
        radius * math.sqrt(3) * (q + 0.5 * (r % 2)),
        radius * 1.5 * r,
    )


def hex_neighbors(q, r):
    if r % 2 == 0:
        offsets = [(-1, 0), (1, 0), (-1, -1), (0, -1), (-1, 1), (0, 1)]
    else:
        offsets = [(-1, 0), (1, 0), (0, -1), (1, -1), (0, 1), (1, 1)]
    return [(q + dq, r + dr) for dq, dr in offsets]


def curved_path(x1, y1, x2, y2, seed, bend=0.075, steps=14):
    dx, dy = x2 - x1, y2 - y1
    distance = math.hypot(dx, dy)
    if distance == 0:
        return [(x1, y1), (x2, y2)]
    rng = random.Random(seed)
    offset = rng.uniform(-bend, bend) * distance
    mx, my = (x1 + x2) / 2, (y1 + y2) / 2
    cx = mx - (dy / distance) * offset
    cy = my + (dx / distance) * offset
    points = []
    for i in range(steps + 1):
        t = i / steps
        u = 1 - t
        points.append(
            (
                u * u * x1 + 2 * u * t * cx + t * t * x2,
                u * u * y1 + 2 * u * t * cy + t * t * y2,
            )
        )
    return points


def edge_seed(q, r, nq, nr, feature):
    a, b = sorted(((q, r), (nq, nr)))
    return (
        a[0] * 73856093
        + a[1] * 19349663
        + b[0] * 83492791
        + b[1] * 297121507
        + (1 if feature == "Fluss" else 2) * 104729
    )


def edge_index_for_neighbor(q, r, nq, nr):
    dx, dy = axial_to_pixel(nq, nr, 1)
    cx, cy = axial_to_pixel(q, r, 1)
    angle = math.atan2(dy - cy, dx - cx)
    return int(round(angle / (math.pi / 3))) % 6


def edge_midpoint(cx, cy, radius, edge):
    angle = math.radians(edge * 60)
    return (
        cx + radius * math.cos(angle),
        cy + radius * math.sin(angle),
    )


def route_segment(cx, cy, ex, ey, seed, bend=0.045, steps=12):
    dx, dy = ex - cx, ey - cy
    dist = math.hypot(dx, dy) or 1
    rng = random.Random(seed)
    offset = rng.uniform(-bend, bend) * dist
    mx, my = (cx + ex) / 2, (cy + ey) / 2
    ctrl = (mx - dy / dist * offset, my + dx / dist * offset)
    points = []
    for i in range(steps + 1):
        t = i / steps
        u = 1 - t
        points.append(
            (
                u * u * cx + 2 * u * t * ctrl[0] + t * t * ex,
                u * u * cy + 2 * u * t * ctrl[1] + t * t * ey,
            )
        )
    return points
