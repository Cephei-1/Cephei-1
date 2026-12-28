import math
import unittest

from PIL import Image, ImageChops, ImageDraw

from coastal_water import render_coastal_water
from geometry import hex_neighbors, hex_points


class CoastalWaterTests(unittest.TestCase):
    def setUp(self):
        radius = 40
        self.radius = radius
        self.centers = {
            (0, 0): (48, 65),
            (1, 0): (48 + math.sqrt(3) * radius, 65),
        }
        self.cells = {
            (0, 0): {"biome": "Wasser"},
            (1, 0): {"biome": "Wiese"},
        }

    def _render(
        self,
        seed=17,
        cells=None,
        centers=None,
        origin=(0, 0),
        depth=75,
        irregularity=60,
        branching=100,
    ):
        return render_coastal_water(
            self.cells if cells is None else cells,
            self.centers if centers is None else centers,
            self.radius,
            (170, 130),
            origin=origin,
            frequency=100,
            depth=depth,
            irregularity=irregularity,
            branching=branching,
            seed=seed,
        )

    def test_inlet_spans_its_entire_ocean_facing_edge(self):
        alpha = self._render().getchannel("A")
        water_x, water_y = self.centers[(0, 0)]
        land_x, land_y = self.centers[(1, 0)]
        dx, dy = water_x - land_x, water_y - land_y
        distance = math.hypot(dx, dy)
        midpoint = (
            land_x + dx / distance * self.radius * math.sqrt(3) / 2,
            land_y + dy / distance * self.radius * math.sqrt(3) / 2,
        )
        tangent = (-dy / distance, dx / distance)
        inward = (-dx / distance, -dy / distance)
        for step in range(1, 10):
            offset = self.radius * (step / 10 - 0.5)
            point = (
                int(round(midpoint[0] + tangent[0] * offset + inward[0] * 4)),
                int(round(midpoint[1] + tangent[1] * offset + inward[1] * 4)),
            )
            with self.subTest(edge_point=point):
                self.assertGreater(alpha.getpixel(point), 0)

    def test_inlet_does_not_spill_into_a_noncoastal_land_neighbor(self):
        cells = dict(self.cells)
        centers = dict(self.centers)
        cells[(2, 0)] = {"biome": "Wiese"}
        centers[(2, 0)] = (
            centers[(1, 0)][0] + math.sqrt(3) * self.radius,
            centers[(1, 0)][1],
        )
        alpha = self._render(cells=cells, centers=centers).getchannel("A")
        land_mask = Image.new("L", alpha.size, 0)
        ImageDraw.Draw(land_mask).polygon(
            hex_points(*centers[(1, 0)], self.radius),
            fill=255,
        )
        self.assertIsNone(
            ImageChops.multiply(
                alpha,
                ImageChops.invert(land_mask),
            ).getbbox()
        )

    def test_inlet_depth_stays_shallow_at_maximum_controls(self):
        bounds = self._render(
            cells=self.cells,
            depth=100,
            irregularity=100,
            branching=100,
        ).getchannel("A").getbbox()
        self.assertIsNotNone(bounds)
        land_center_x = self.centers[(1, 0)][0]
        self.assertLessEqual(bounds[2], land_center_x + self.radius * 0.4)

    def test_is_reproducible_for_a_fixed_seed(self):
        self.assertEqual(self._render(), self._render())

    def test_canvas_origin_does_not_shift_the_coast_overlay(self):
        offset = (24, 13)
        translated_centers = {
            position: (center[0] + offset[0], center[1] + offset[1])
            for position, center in self.centers.items()
        }
        self.assertEqual(
            self._render(),
            self._render(centers=translated_centers, origin=offset),
        )

    def test_only_draws_connected_water_inside_coastal_land(self):
        layer = self._render()
        alpha = layer.getchannel("A")
        self.assertIsNotNone(alpha.getbbox())
        land_mask = Image.new("L", layer.size, 0)
        ImageDraw.Draw(land_mask).polygon(
            hex_points(*self.centers[(1, 0)], self.radius),
            fill=255,
        )
        self.assertIsNone(
            ImageChops.multiply(
                alpha,
                ImageChops.invert(land_mask),
            ).getbbox()
        )
        self.assertGreater(alpha.getpixel((83, 65)), 0)
        self.assertEqual(alpha.getpixel((48, 65)), 0)

    def test_does_not_change_a_water_only_field(self):
        cells = {
            position: {"biome": "Wasser"}
            for position in self.cells
        }
        layer = self._render(cells=cells)
        self.assertIsNone(layer.getchannel("A").getbbox())

    def test_adjacent_coastal_inlets_share_their_wet_edge(self):
        radius = self.radius
        cells = {
            (q, r): {"biome": "Wasser"}
            for r in range(3)
            for q in range(3)
        }
        for position in ((1, 0), (1, 1), (2, 1), (1, 2), (2, 2)):
            cells[position]["biome"] = "Wiese"
        offset = (100, 50)
        centers = {
            position: (
                offset[0]
                + radius
                * math.sqrt(3)
                * (position[0] + 0.5 * (position[1] % 2)),
                offset[1] + radius * 1.5 * position[1],
            )
            for position in cells
        }
        layer = render_coastal_water(
            cells,
            centers,
            radius,
            (260, 260),
            frequency=100,
            depth=100,
            irregularity=70,
            branching=100,
            seed=17,
        )
        alpha = layer.getchannel("A")
        first = centers[(1, 0)]
        second = centers[(1, 1)]
        dx, dy = second[0] - first[0], second[1] - first[1]
        distance = math.hypot(dx, dy)
        normal = (dx / distance, dy / distance)
        tangent = (-normal[1], normal[0])
        midpoint = ((first[0] + second[0]) / 2, (first[1] + second[1]) / 2)
        shared_samples = []
        for step in range(101):
            offset = -radius / 2 + radius * step / 100
            point = (
                int(round(midpoint[0] + tangent[0] * offset)),
                int(round(midpoint[1] + tangent[1] * offset)),
            )
            first_side = (
                int(round(point[0] + normal[0] * 3)),
                int(round(point[1] + normal[1] * 3)),
            )
            second_side = (
                int(round(point[0] - normal[0] * 3)),
                int(round(point[1] - normal[1] * 3)),
            )
            shared_samples.append(
                alpha.getpixel(first_side) > 0
                and alpha.getpixel(second_side) > 0
            )
        self.assertGreaterEqual(sum(shared_samples), 12)

    def test_every_ocean_facing_edge_gets_a_coastline(self):
        land_position = (2, 2)
        water_positions = hex_neighbors(*land_position)[:3]
        positions = [land_position] + water_positions
        cells = {
            position: {"biome": "Wiese" if position == land_position else "Wasser"}
            for position in positions
        }
        offset = (100, 100)
        centers = {
            position: (
                offset[0]
                + self.radius
                * math.sqrt(3)
                * (position[0] + 0.5 * (position[1] % 2)),
                offset[1] + self.radius * 1.5 * position[1],
            )
            for position in positions
        }
        alpha = render_coastal_water(
            cells,
            centers,
            self.radius,
            (360, 360),
            frequency=100,
            seed=17,
        ).getchannel("A")
        land_center = centers[land_position]
        for water_position in water_positions:
            water_center = centers[water_position]
            dx = water_center[0] - land_center[0]
            dy = water_center[1] - land_center[1]
            distance = math.hypot(dx, dy)
            midpoint = (
                land_center[0] + dx / distance * self.radius * math.sqrt(3) / 2,
                land_center[1] + dy / distance * self.radius * math.sqrt(3) / 2,
            )
            tangent = (-dy / distance, dx / distance)
            inward = (-dx / distance, -dy / distance)
            for fraction in (-0.35, 0, 0.35):
                point = (
                    int(round(
                        midpoint[0]
                        + tangent[0] * self.radius * fraction
                        + inward[0] * 4
                    )),
                    int(round(
                        midpoint[1]
                        + tangent[1] * self.radius * fraction
                        + inward[1] * 4
                    )),
                )
                with self.subTest(water_position=water_position, point=point):
                    self.assertGreater(alpha.getpixel(point), 0)

    def test_isolated_land_hex_gets_a_shallow_coastline_on_every_side(self):
        cells = {
            position: {"biome": "Wiese" if position == (2, 2) else "Wasser"}
            for position in [(2, 2)] + hex_neighbors(2, 2)
        }
        centers = {
            position: (
                100 + self.radius * math.sqrt(3) * (
                    position[0] + 0.5 * (position[1] % 2)
                ),
                100 + self.radius * 1.5 * position[1],
            )
            for position in cells
        }
        layer = render_coastal_water(
            cells,
            centers,
            self.radius,
            (360, 360),
            frequency=100,
        )
        alpha = layer.getchannel("A")
        self.assertIsNotNone(alpha.getbbox())
        land_center = centers[(2, 2)]
        for water_position in hex_neighbors(2, 2):
            water_center = centers[water_position]
            dx = water_center[0] - land_center[0]
            dy = water_center[1] - land_center[1]
            distance = math.hypot(dx, dy)
            point = (
                int(round(
                    land_center[0]
                    + dx / distance * self.radius * math.sqrt(3) / 2
                    - dx / distance * 2
                )),
                int(round(
                    land_center[1]
                    + dy / distance * self.radius * math.sqrt(3) / 2
                    - dy / distance * 2
                )),
            )
            with self.subTest(water_position=water_position):
                self.assertGreater(alpha.getpixel(point), 0)


if __name__ == "__main__":
    unittest.main()
