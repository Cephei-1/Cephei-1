import math
import unittest

from PIL import Image, ImageDraw

from geometry import hex_points
from terrain_blending import blend_compatible_biome_edges


class TerrainBlendingTests(unittest.TestCase):
    def _image_with_two_hexes(self, second_biome):
        radius = 20
        centers = {
            (0, 0): (40, 40),
            (1, 0): (40 + radius * math.sqrt(3), 40),
        }
        cells = {
            (0, 0): {"biome": "Wald"},
            (1, 0): {"biome": second_biome},
        }
        image = Image.new("RGB", (100, 80), "#000000")
        draw = ImageDraw.Draw(image)
        for position, color in zip(cells, ("#FF0000", "#0000FF")):
            draw.polygon(
                hex_points(*centers[position], radius),
                fill=color,
            )
        return image, cells, centers, radius

    def test_blends_edges_between_biomes_in_same_group(self):
        for biome in ("Dschungel", "Wiese"):
            with self.subTest(biome=biome):
                image, cells, centers, radius = self._image_with_two_hexes(biome)
                result = blend_compatible_biome_edges(
                    image,
                    cells,
                    centers,
                    radius,
                )

                seam_x = int(round(
                    (centers[(0, 0)][0] + centers[(1, 0)][0]) / 2
                ))
                self.assertNotEqual(
                    result.getpixel((seam_x, 40)),
                    image.getpixel((seam_x, 40)),
                )
                transition = [
                    result.getpixel((x, 40))[0]
                    for x in range(seam_x - 6, seam_x + 7)
                ]
                largest_color_step = max(
                    abs(left - right)
                    for left, right in zip(transition, transition[1:])
                )
                self.assertLessEqual(largest_color_step, 50)
                center_before = image.getpixel((40, 40))
                center_after = result.getpixel((40, 40))
                center_difference = max(
                    abs(before - after)
                    for before, after in zip(center_before, center_after)
                )
                self.assertLessEqual(center_difference, 3)
                farther_from_seam = seam_x - 4
                self.assertNotEqual(
                    result.getpixel((farther_from_seam, 40)),
                    image.getpixel((farther_from_seam, 40)),
                )
                for x in (seam_x - 10, seam_x + 10):
                    self.assertEqual(
                        result.getpixel((x, 40)),
                        image.getpixel((x, 40)),
                    )

    def test_does_not_blend_same_biome_edges(self):
        image, cells, centers, radius = self._image_with_two_hexes("Wald")

        result = blend_compatible_biome_edges(
            image,
            cells,
            centers,
            radius,
        )

        self.assertEqual(result, image)

    def test_does_not_blend_edges_outside_group(self):
        image, cells, centers, radius = self._image_with_two_hexes("Wasser")

        result = blend_compatible_biome_edges(
            image,
            cells,
            centers,
            radius,
        )

        self.assertEqual(result, image)

    def test_preserves_transparency_in_canvas_images(self):
        image, cells, centers, radius = self._image_with_two_hexes("Dschungel")
        image = image.convert("RGBA")
        alpha = Image.new("L", image.size, 0)
        draw = ImageDraw.Draw(alpha)
        for center in centers.values():
            draw.polygon(hex_points(*center, radius), fill=255)
        image.putalpha(alpha)

        result = blend_compatible_biome_edges(
            image,
            cells,
            centers,
            radius,
        )

        self.assertEqual(result.getpixel((0, 0))[3], 0)
        self.assertEqual(result.getpixel((57, 40))[3], 255)


if __name__ == "__main__":
    unittest.main()
