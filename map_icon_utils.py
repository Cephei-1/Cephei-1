from PIL import Image, ImageChops, ImageDraw

from geometry import hex_points


def clip_map_icon_lower_edges(icon, left, top, cx, cy, radius):
    mask = Image.new("L", icon.size, 255)
    cutoff_y = int(round(cy + radius / 2 - top))
    if cutoff_y < icon.height:
        draw = ImageDraw.Draw(mask)
        draw.rectangle((0, max(0, cutoff_y), icon.width, icon.height), fill=0)
        draw.polygon(
            hex_points(cx - left, cy - top, radius),
            fill=255,
        )
    icon.putalpha(ImageChops.multiply(icon.getchannel("A"), mask))
    return icon
