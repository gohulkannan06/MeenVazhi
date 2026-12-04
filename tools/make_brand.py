"""Create the logo SVG and app icons from the Stitch logo set (UI/.../meenvazhi_logo_app_icon_set).

The fish is drawn from the same polygons for the SVG mark and the PNG icons, so they cannot drift apart.
Run: python tools/make_brand.py
"""
from pathlib import Path

from PIL import Image, ImageDraw

STATIC = Path(__file__).resolve().parent.parent / "app" / "static"

# (points, colour) on the designer's 160 x 112 canvas
BODY = [([(14, 30), (48, 56), (34, 56)], "tail_top"), ([(14, 82), (48, 56), (34, 56)], "tail_bottom"),
        ([(62, 34), (94, 10), (86, 38)], "fin"), ([(68, 74), (84, 90), (86, 72)], "belly_fin"),
        ([(40, 56), (84, 22), (146, 56)], "upper"), ([(40, 56), (146, 56), (84, 86)], "lower")]
COLOUR = {"tail_top": "#37A3C7", "tail_bottom": "#074156", "fin": "#E8643C", "belly_fin": "#084C64",
          "upper": "#1485AC", "lower": "#0B5D7A"}
ON_TEAL = {"tail_top": "#7AD3F0", "tail_bottom": "#B8E7F5", "fin": "#E8643C", "belly_fin": "#B8E7F5",
           "upper": "#FFFFFF", "lower": "#D2ECF5"}
WAVE = [((44, 56), (62, 46), (78, 66), (98, 52)), ((98, 52), (112, 42), (128, 50), (140, 56))]


def svg() -> str:
    polys = "".join(f'<path d="M{" L".join(f"{x} {y}" for x, y in pts)}Z" fill="{COLOUR[c]}"/>' for pts, c in BODY)
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="8 4 144 92" fill="none">' + polys +
            '<path d="M44 56C62 46 78 66 98 52C112 42 128 50 140 56" stroke="#E6F2F6" stroke-width="3.5" '
            'stroke-linecap="round"/><circle cx="118" cy="48" r="6" fill="#fff"/>'
            '<circle cx="119" cy="48" r="3.2" fill="#E8643C"/></svg>\n')


def bezier(p0, p1, p2, p3, n=40):
    for i in range(n + 1):
        t = i / n
        yield tuple((1 - t) ** 3 * a + 3 * (1 - t) ** 2 * t * b + 3 * (1 - t) * t ** 2 * c + t ** 3 * d
                    for a, b, c, d in zip(p0, p1, p2, p3))


def icon(size: int, fish_share: float, rounded: bool) -> Image.Image:
    s = size * 4  # supersample for smooth edges
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    if rounded:
        d.rounded_rectangle([0, 0, s - 1, s - 1], radius=int(s * 0.22), fill="#0B5D7A")
    else:
        d.rectangle([0, 0, s, s], fill="#0B5D7A")
    k = s * fish_share / 132  # the fish spans x 14..146, y 10..90
    ox, oy = s / 2 - 80 * k, s / 2 - 50 * k

    def pt(x, y):
        return (ox + x * k, oy + y * k)

    for pts, c in BODY:
        d.polygon([pt(*p) for p in pts], fill=ON_TEAL[c])
    line = [pt(*p) for seg in WAVE for p in bezier(*seg)]
    d.line(line, fill="#0B5D7A", width=max(1, int(3.5 * k)), joint="curve")
    (cx, cy), r = pt(118, 48), 5.5 * k
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill="#E8643C")
    return img.resize((size, size), Image.LANCZOS)


def main() -> None:
    brand = STATIC / "img" / "brand"
    brand.mkdir(parents=True, exist_ok=True)
    (brand / "mark.svg").write_text(svg(), encoding="utf-8")
    icons = STATIC / "icons"
    icon(192, 0.74, True).save(icons / "icon-192.png")
    icon(512, 0.74, True).save(icons / "icon-512.png")
    icon(512, 0.60, False).save(icons / "maskable-512.png")  # extra margin: launchers crop maskable icons
    icon(180, 0.72, False).convert("RGB").save(icons / "apple-touch-icon.png")
    icon(32, 0.90, True).save(icons / "favicon-32.png")
    print("logo and 5 icons written")


if __name__ == "__main__":
    main()
