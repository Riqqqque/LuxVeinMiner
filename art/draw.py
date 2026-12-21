"""Draw the two original VeinMiner Store images and a local size proof. Requires Pillow."""
from pathlib import Path
from random import Random
import json
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent
N, B, L, S, ST, TM, T, A, M, W = (
    '#090f23', '#121f35', '#193550', '#225268', '#327883',
    '#21aaa3', '#36e2c0', '#8df7d6', '#caffea', '#fff6d1')
D, R, C, G, Y = ('#4b2d35', '#984e39', '#e18748', '#ffb74f', '#ffdf7d')
SILVER, ICE = ('#689bb0', '#acd8df')


def rect(draw, x, y, w, h, color):
    draw.rectangle((x, y, x + w - 1, y + h - 1), fill=color)


def flare(draw, x, y, r, color):
    rect(draw, x - r, y, r * 2 + 1, 1, color)
    rect(draw, x, y - r, 1, r * 2 + 1, color)
    if r > 2:
        rect(draw, x - 1, y - 1, 3, 3, color)


def pick():
    # Steel arc, gold socket, bound wooden grip. Both images use the same sprite.
    im = Image.new('RGBA', (32, 32))
    d = ImageDraw.Draw(im)
    def poly(pts, c):
        d.polygon(pts, c)

    poly([(2, 18), (3, 13), (6, 9), (3, 6), (3, 4), (5, 2),
          (7, 2), (10, 5), (14, 2), (20, 1), (25, 1), (26, 3),
          (20, 5), (15, 8), (14, 10), (29, 25), (29, 27), (27, 29),
          (25, 29), (10, 14), (8, 15), (5, 21), (4, 25), (2, 25)], N)
    poly([(4, 5), (6, 3), (28, 25), (25, 28)], D)
    d.line((5, 5, 26, 26), C, width=2)
    d.line((6, 4, 27, 25), G)
    for i in (15, 19, 23):
        d.line((i, i + 1, i + 2, i - 1), R)
    poly([(3, 22), (3, 16), (5, 12), (12, 5), (16, 3), (23, 2),
          (18, 5), (14, 8), (8, 14), (5, 19)], SILVER)
    poly([(3, 21), (3, 16), (5, 12), (12, 5), (16, 3), (23, 2),
          (16, 5), (6, 15)], ICE)
    d.line([(3, 19), (4, 14), (6, 11), (12, 5), (16, 3), (22, 2)], M)
    poly([(6, 10), (10, 6), (15, 11), (11, 15)], N)
    poly([(7, 10), (10, 7), (14, 11), (11, 14)], R)
    poly([(7, 10), (10, 7), (13, 10), (10, 13)], G)
    d.line((7, 10, 10, 7), W)
    rect(d, 10, 9, 2, 2, D)
    d.line((24, 26, 26, 24), Y, width=2)
    d.line((26, 28, 28, 26), G, width=2)
    return im


def icon():
    im = Image.new('RGB', (32, 32), B)
    d = ImageDraw.Draw(im)
    d.polygon([(0, 9), (10, 0), (31, 0), (31, 16), (18, 27),
               (4, 30), (0, 30)], L)
    d.polygon([(0, 17), (6, 16), (13, 20), (14, 27), (31, 27),
               (31, 31), (0, 31)], N)
    d.polygon([(0, 22), (3, 20), (7, 21), (12, 18), (18, 22),
               (15, 28), (8, 31), (0, 31)], S)
    d.polygon([(0, 28), (4, 25), (8, 26), (12, 21), (15, 23),
               (12, 28), (8, 28), (6, 31), (0, 31)], TM)
    d.line([(0, 28), (4, 24), (8, 25), (12, 20), (16, 22)], T, width=2)
    d.line([(3, 25), (4, 24), (8, 25), (12, 20), (14, 21)], M)
    rect(d, 4, 28, 2, 2, T)
    rect(d, 9, 29, 2, 1, A)
    rect(d, 12, 25, 2, 2, T)
    rect(d, 15, 23, 2, 1, M)
    im.paste(pick(), (1, 0), pick())
    flare(d, 5, 21, 4, G)
    flare(d, 5, 21, 2, W)
    flare(d, 23, 9, 2, A)
    rect(d, 10, 17, 2, 1, Y)
    rect(d, 1, 17, 1, 1, W)
    rect(d, 28, 6, 1, 1, M)
    return im


# Each numeral is a row of five hand-drawn bits.
letters = {
    'V': (17, 17, 17, 17, 27, 14, 4),
    'E': (31, 16, 16, 30, 16, 16, 31),
    'I': (14, 4, 4, 4, 4, 4, 14),
    'N': (17, 25, 25, 21, 19, 19, 17),
    'M': (17, 27, 31, 21, 17, 17, 17),
    'R': (30, 17, 17, 30, 22, 19, 17),
}


def title(d, x, y):
    cells = []
    for index, ch in enumerate('VEINMINER'):
        for row, mask in enumerate(letters[ch]):
            for col in range(5):
                if mask & 16 >> col:
                    cells.append((x + 3 * col, y + 3 * row, row, index))
        x += 15 if ch in 'IM' or index == 1 else 18
    for u, v, _, _ in cells:
        rect(d, u - 2, v - 2, 7, 11, N)
    for u, v, _, i in cells:
        rect(d, u, v + 4, 3, 3, S if i < 4 else D)
        rect(d, u, v + 2, 3, 3, TM if i < 4 else R)
    for u, v, row, i in cells:
        tone = (M, A, T) if i < 4 else (W, W, Y)
        rect(d, u, v, 3, 3, tone[0 if row < 2 else 1 if row < 5 else 2])


def cover():
    rng = Random(181)
    img = Image.new('RGB', (240, 135), N)
    d = ImageDraw.Draw(img)
    # Cavern in silhouette, with turquoise light on the far side of the lake.
    for y, color in [(7, B), (17, L), (29, S), (47, ST), (65, TM),
                     (79, T), (86, A), (91, TM), (95, ST), (104, S), (117, L)]:
        rect(d, 0, y, 240, 135 - y, color)
    for x, y, length in [(76, 23, 46), (108, 11, 43), (118, 8, 28),
                         (134, 12, 33), (180, 17, 48)]:
        d.polygon([(x, y), (x + 8, y), (x - 24, y + length),
                   (x - 40, y + length)], ST)
    for _ in range(95):
        x, y = rng.randrange(240), rng.randrange(14, 91)
        rect(d, x, y, 1, 1, rng.choice([M, T, A]))
    for x, w, h in [(26, 11, 49), (46, 7, 43), (60, 8, 28), (81, 6, 12),
                    (110, 7, 15), (120, 5, 10), (143, 10, 25), (159, 6, 22)]:
        d.polygon([(x - w, 90), (x - 1, 90 - h), (x + 4, 91 - h),
                   (x + w, 90)], ST)
        d.line((x + 4, 91 - h, x + w, 90), A)
    for _ in range(115):
        x, y = rng.randrange(240), rng.randrange(91, 119)
        rect(d, x, y, rng.randrange(1, 13), 1, rng.choice([TM, T, A, ST]) if y < 102 else ST)

    def stone(points, shade, edge=None):
        d.polygon(points, shade)
        if edge:
            d.line(points, edge)

    # Long stalactites and a distant waterfall.
    for _ in range(57):
        x, w, h = rng.randrange(240), rng.randrange(3, 14), rng.randrange(13, 39)
        stone([(x - w, 0), (x - 1, h), (x + 1, h), (x + w, 0)], L)
    stone([(0, 0), (48, 0), (48, 28), (41, 28), (41, 40), (35, 40),
           (35, 76), (45, 76), (45, 81), (61, 81), (61, 88), (75, 88),
           (75, 91), (0, 91)], L)
    for x, y, w in [(32, 33, 4), (37, 40, 2), (40, 51, 1)]:
        rect(d, x, y, w, 91 - y, ST)
        rect(d, x, y + 2, 1, 87 - y, T)
    for _ in range(19):
        rect(d, rng.randrange(25, 44), rng.randrange(88, 94), rng.randrange(1, 5), 1, A)
    # Trestle, rails and a cart with a heap of ore.
    for x in range(50, 159, 17):
        rect(d, x, 95, 3, 21, B)
        d.line((x, 107, x + 14, 95), B, 2)
    rect(d, 41, 94, 130, 3, B)
    rect(d, 41, 93, 130, 1, L)
    for x in range(44, 169, 5):
        rect(d, x, 95, 3, 1, D)
    for x in [93, 103]:
        d.ellipse((x, 90, x + 4, 94), N)
        d.point((x + 2, 92), ST)
    stone([(89, 84), (92, 90), (107, 90), (110, 84)], B)
    stone([(90, 84), (94, 80), (98, 81), (102, 78), (106, 80), (109, 84)], S, L)
    rect(d, 88, 83, 24, 2, N)
    rect(d, 92, 86, 15, 1, S)
    rect(d, 96, 88, 6, 1, L)
    for x, y in [(92, 81), (98, 81), (101, 79), (104, 81)]:
        rect(d, x, y, 3, 1, M)
    # Near ledges frame the view. Their lower left corner sits behind the Store emblem.
    stone([(0, 0), (56, 0), (56, 11), (45, 11), (45, 22), (28, 22),
           (28, 32), (21, 32), (21, 89), (46, 89), (46, 96), (69, 96),
           (69, 101), (79, 101), (79, 110), (99, 110), (99, 120), (155, 120),
           (155, 88), (167, 88), (167, 80), (199, 80), (199, 0), (239, 0),
           (239, 134), (0, 134)], B)
    stone([(0, 0), (240, 0), (240, 19), (183, 19), (183, 14), (158, 14),
           (158, 10), (73, 10), (73, 13), (50, 13), (50, 19), (0, 19)], N)
    stone([(0, 14), (24, 14), (24, 26), (16, 26), (16, 66), (23, 66),
           (23, 87), (35, 87), (35, 95), (58, 95), (58, 107), (68, 107),
           (68, 116), (93, 116), (93, 122), (138, 122), (138, 114),
           (158, 114), (158, 101), (174, 101), (174, 95), (224, 95),
           (224, 77), (235, 77), (235, 7), (240, 7), (240, 135), (0, 135)], N)
    for x, y, h in [(51, 10, 17), (57, 10, 10), (73, 4, 18), (99, 6, 8),
                    (106, 6, 11), (134, 7, 7), (169, 10, 15), (171, 10, 21),
                    (183, 16, 14), (191, 14, 22), (214, 13, 23), (232, 15, 34)]:
        stone([(x - 5, y), (x + 5, y), (x + 1, y + h), (x - 1, y + h)], N)
    # Hanging lamps and reflected light.
    for x, y in [(30, 49), (66, 30), (149, 24)]:
        d.line((x, 1, x, y), N)
        rect(d, x - 3, y - 6, 7, 10, N)
        rect(d, x - 2, y - 4, 5, 6, C)
        rect(d, x - 1, y - 3, 3, 4, Y)
        rect(d, x - 1, y - 2, 2, 3, W)
        rect(d, x - 4, y - 5, 9, 1, B)
        rect(d, x - 4, y + 2, 9, 1, B)
        for dx, dy in [(-6, 0), (4, 7), (-4, 6), (6, -1)]:
            rect(d, x + dx, y + dy, 1, 1, G)
    # Broken rock seams lead up to the impact, with teal crystals and warm sparks.
    for x, y in [(47, 96), (69, 110), (89, 118), (126, 119), (143, 109),
                 (158, 97), (169, 88), (194, 100), (216, 110), (229, 96)]:
        stone([(x - 9, y + 7), (x - 9, y - 2), (x - 5, y - 6),
               (x + 5, y - 6), (x + 10, y - 3), (x + 10, y + 6),
               (x + 2, y + 12)], B, N)
        stone([(x - 9, y - 2), (x - 5, y - 6), (x + 5, y - 6),
               (x + 10, y - 3), (x + 2, y + 1)], L)
        d.line((x - 5, y - 6, x + 3, y - 6), ST)
        for dx, dy in [(-6, -2), (-1, -5), (1, 3), (3, 1), (-5, 5)]:
            rect(d, x + dx, y + dy, 4, 3, TM)
            rect(d, x + dx, y + dy, 3, 2, T)
            rect(d, x + dx, y + dy, 2, 1, M)
    for x, y, h, a in [(53, 99, 13, -5), (57, 100, 18, 1), (60, 101, 10, 5),
                       (140, 110, 21, -6), (146, 110, 16, 2), (152, 107, 11, -1),
                       (209, 119, 13, 8), (227, 99, 21, 3)]:
        stone([(x - 4, y), (x + a - 3, y - h + 4), (x + a, y - h),
               (x + a + 3, y - h + 5), (x + 3, y)], TM, B)
        d.line((x, y - 2, x + a, y - h + 1), T, 2)
        d.line((x + a - 2, y - h + 4, x + a, y - h), M)
    d.line([(119, 122), (127, 122), (131, 118), (137, 118), (145, 110),
            (149, 110), (164, 95), (164, 92), (173, 83)], TM, 2)
    d.line([(162, 96), (162, 93), (171, 84), (174, 84), (177, 81)], A)
    title(d, 16, 44)
    sprite = pick().resize((64, 64), Image.Resampling.NEAREST)
    img.paste(sprite, (170, 34), sprite)
    for x, y, r in [(168, 65, 3), (158, 77, 3), (172, 72, 2), (191, 69, 3),
                    (189, 82, 1), (163, 85, 1), (181, 67, 1)]:
        d.line((x, y, x + (r if x < 177 else -r), y + (r if y < 77 else -r)), G, 2)
        d.point((x, y), W)
    flare(d, 177, 78, 10, G)
    flare(d, 177, 78, 6, Y)
    flare(d, 177, 78, 4, W)
    for x, y, r in [(137, 84, 2), (44, 75, 2), (88, 30, 2), (188, 32, 3),
                    (217, 59, 2), (117, 103, 1), (108, 74, 2), (69, 40, 1)]:
        flare(d, x, y, r, M)
    return img


def store_preview(badge, scene):
    # Listing cards use a 2:1 center crop and a 17%-wide emblem in the lower left.
    output = Image.new('RGB', (960, 696), '#f9f7ef')
    for x, y, w in [(0, 0, 960), (8, 495, 384), (414, 495, 240), (674, 495, 160)]:
        output.paste(scene.crop((0, 60, 1920, 1020)).resize((w, w // 2)), (x, y))
        edge = 2 if w > 260 else 1
        sz = round(w * 0.17)
        back = Image.new('RGB', (sz, sz), '#f9f7ef')
        back.paste(badge.resize((sz - 2 * edge,) * 2), (edge, edge))
        output.paste(back, (x + round(0.03 * w), y + round(0.47 * w) - sz))
    for i, sz in enumerate([64, 32, 24]):
        output.paste(badge.resize((sz, sz)), (866, 495 + 72 * i))
    output.save(ROOT / 'store-preview.png')


def export(name, base, scale, limit):
    assert len(base.getcolors()) <= 17
    path = ROOT / f'{name}.png'
    enlarged = base.resize((base.width * scale, base.height * scale), Image.Resampling.NEAREST)
    enlarged.save(path)
    assert path.stat().st_size <= limit
    with Image.open(path) as saved:
        assert saved.size == ((512, 512) if name == 'icon' else (1920, 1080))
        assert saved.tobytes() == enlarged.tobytes()
    print(name, enlarged.size, len(base.getcolors()), 'colors,', path.stat().st_size, 'bytes')
    return enlarged


if __name__ == '__main__':
    alt = json.loads((ROOT / 'alt.json').read_text(encoding='utf-8'))
    assert set(alt) == {'icon', 'cover'} and all(0 < len(s) <= 200 for s in alt.values())
    store_preview(export('icon', icon(), 16, 2 << 20), export('cover', cover(), 8, 8 << 20))
