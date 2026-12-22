"""Draw the Lux VeinMiner Store icon, cover and a size proof. Requires Pillow.

Set CALCITE_FONTS to a folder with Bricolage Grotesque (OFL), as in Calcite's
site/src/app/fonts.
"""
from math import atan2, degrees, hypot
from pathlib import Path
from random import Random
import json
import os
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
FONTS = Path(os.environ.get('CALCITE_FONTS', ROOT))
INK, DEEP, NAVY, BLUE = '#1838d0', '#102796', '#0b1d78', '#4165e5'
GLAZE, ICE, LIGHT, PAPER = '#6385f2', '#90adff', '#c6d6ff', '#f8f8f5'
GOLD, AMBER = '#ffd35c', '#f2a33a'
BAYER = ((0, 8, 2, 10), (12, 4, 14, 6), (3, 11, 1, 9), (15, 7, 13, 5))


def rect(d, x, y, w, h, c):
    if w > 0 and h > 0:
        d.rectangle((x, y, x + w - 1, y + h - 1), fill=c)


def spark(d, x, y, r, c):
    rect(d, x - r, y, 2 * r + 1, 1, c)
    rect(d, x, y - r, 1, 2 * r + 1, c)
    if r > 2:
        rect(d, x - 1, y - 1, 3, 3, c)


def pine(d, x, y, h, c, shine=None):
    rect(d, x, y - h, 1, h, c)
    for i in range(1, h - 2):
        half = int((i * .205 + (i % 5) * .38) * (.72 if i < 5 else 1))
        rect(d, x - half, y - h + i, 2 * half + 1, 1, c)
        if shine and i % 3 == 0:
            rect(d, x - half, y - h + i, 1, 1, shine)


# A pickaxe on a 17 x 17 grid. H head, h its shade, g handle, s handle shade.
PICK = '''
.....HHHHHH......
...HHHHHHHHHs....
.....hhhhHHHgs...
..........gHHH...
.........gg.HHH..
........gg..hHH..
.......gg....HHH.
......gg.....hHH.
.....gg......hHH.
....gg.......hHH.
...gg........hHH.
..gg.........hH..
.gg..........hH..
gg............H..
'''.split()


def sprite(d, rows, x, y, colors, k=1, flip=False):
    for j, row in enumerate(rows):
        for i, ch in enumerate(row[::-1] if flip else row):
            if ch in colors:
                rect(d, x + i * k, y + j * k, k, k, colors[ch])


def ore(d, x, y, stone, edge, gem, shine):
    # One 10 x 10 block with the same gem clusters every time, so a vein reads as one ore.
    rect(d, x, y, 10, 10, stone)
    rect(d, x, y, 10, 1, edge)
    rect(d, x, y, 1, 10, edge)
    for gx, gy, w, h in ((2, 2, 3, 2), (6, 3, 2, 3), (2, 6, 2, 2), (5, 7, 3, 2)):
        rect(d, x + gx, y + gy, w, h, gem)
        rect(d, x + gx, y + gy, 1, 1, shine)


def cover():
    rng = Random(1222)
    im = Image.new('RGB', (240, 135), INK)
    d = ImageDraw.Draw(im)
    for _ in range(70):
        x, y = rng.randrange(240), rng.randrange(60)
        if y < 14 or y > 52 or x > 186:
            rect(d, x, y, 1, 1, rng.choice((ICE, GLAZE)))
    # Moon, half in dither so it sits behind the type.
    for y in range(-13, 14):
        for x in range(-13, 14):
            r = hypot(x, y)
            if r < 13.3 and (x - y * .5 < 2 or BAYER[y % 4][x % 4] > (x - y * .5) * 1.1):
                rect(d, 212 + x, 26 + y, 1, 1, PAPER)
    for x, y, r in ((190, 13, 2), (187, 43, 1), (231, 45, 2), (176, 7, 1)):
        spark(d, x, y, r, PAPER)
    # Hills and trees above the mine.
    for base, amp, top, dots in ((61, 6, BLUE, GLAZE), (66, 4, DEEP, BLUE)):
        nodes = [(x, base + rng.randrange(-amp, amp)) for x in range(0, 281, 28)]
        for x in range(240):
            (a, b), (c, e) = nodes[x // 28], nodes[x // 28 + 1]
            y = round(b + (e - b) * (x - a) / (c - a))
            rect(d, x, y, 1, 80 - y, top)
            for j in range(y + 2, y + 13, 2):
                if (x + j) % 3 == 0:
                    rect(d, x, j, 1, 1, dots)
    for x, y, h in ((4, 72, 19), (13, 72, 12), (24, 72, 16), (92, 72, 11), (101, 72, 15),
                    (137, 72, 13), (206, 72, 14), (217, 72, 21), (228, 72, 16), (237, 72, 23)):
        pine(d, x, y, h, PAPER, ICE)
    # Solid ground, laid in 10 px blocks.
    rect(d, 0, 71, 240, 64, NAVY)
    for x in range(240):
        rect(d, x, 71 - (rng.randrange(4) == 1), 1, 3 + rng.randrange(3), PAPER)
    for gy in range(77, 135, 10):
        for gx in range(0, 240, 10):
            tone = rng.random()
            if tone < .22:
                rect(d, gx, gy, 10, 10, DEEP)
            for _ in range(5):
                rect(d, gx + rng.randrange(1, 8), gy + rng.randrange(1, 9), rng.randrange(1, 4), 1,
                     BLUE if rng.random() < .55 else DEEP)
    # The chamber: a lantern lights it, fading out in ordered dither.
    room = [(x, y) for x in range(150, 230) for y in range(87, 127)]
    room += [(x, y) for x in range(160, 220) for y in range(82, 87)]
    room = [(x, y) for x, y in room if not (x >= 220 and y < 97)]
    for x, y in room:
        g = 34 - hypot(x - 199, (y - 96) * 1.15)
        t = BAYER[y % 4][x % 4]
        c = DEEP
        if g + 22 > t * 1.6:
            c = INK
        if g > t * 1.5:
            c = BLUE
        if g - 15 > t * 1.1:
            c = AMBER
        rect(d, x, y, 1, 1, c)
    rect(d, 150, 127, 80, 1, ICE)
    for x in range(150, 230):
        rect(d, x, 127, 1, 1 + rng.randrange(2), ICE)
    # Timber frame.
    for x in (161, 216):
        rect(d, x, 84, 4, 43, ICE)
        rect(d, x + 3, 84, 1, 43, GLAZE)
    rect(d, 156, 82, 69, 4, LIGHT)
    rect(d, 156, 85, 69, 1, GLAZE)
    # Lantern.
    rect(d, 199, 86, 1, 4, NAVY)
    rect(d, 196, 90, 7, 1, NAVY)
    rect(d, 196, 91, 7, 8, NAVY)
    rect(d, 197, 92, 5, 6, GOLD)
    rect(d, 198, 93, 3, 4, PAPER)
    # The vein. Cells touch by face, edge and corner, lit from the struck block outward.
    vein = [(140, 107), (130, 107), (130, 97), (120, 117), (120, 87), (110, 87), (110, 117),
            (100, 97), (100, 107), (90, 97), (80, 87), (90, 117), (80, 107), (70, 87), (70, 117), (60, 97)]
    for i, (x, y) in enumerate(vein):
        if i < 7:
            ore(d, x, y, AMBER if i < 3 else DEEP, GOLD, PAPER if i < 3 else GOLD, PAPER)
        else:
            ore(d, x, y, DEEP, BLUE, LIGHT if i < 12 else ICE, PAPER)
    # The miner, a step from the wall, mid-swing.
    mx, my = 170, 127
    rect(d, mx + 1, my - 9, 4, 9, NAVY)
    rect(d, mx + 6, my - 9, 4, 9, NAVY)
    rect(d, mx, my - 2, 5, 2, PAPER)
    rect(d, mx + 5, my - 2, 5, 2, PAPER)
    rect(d, mx + 1, my - 19, 9, 11, PAPER)
    rect(d, mx + 8, my - 19, 2, 11, LIGHT)
    rect(d, mx + 1, my - 11, 9, 1, NAVY)
    rect(d, mx, my - 28, 10, 9, LIGHT)
    rect(d, mx, my - 24, 2, 2, NAVY)
    rect(d, mx + 4, my - 24, 1, 2, NAVY)
    rect(d, mx - 1, my - 30, 12, 4, NAVY)
    rect(d, mx + 1, my - 32, 8, 2, NAVY)
    rect(d, mx - 2, my - 29, 3, 3, GOLD)
    rect(d, mx - 6, my - 18, 8, 3, LIGHT)
    colors = {'H': PAPER, 'h': ICE, 'g': AMBER, 's': AMBER}
    sprite(d, PICK, mx - 19, my - 28, colors, flip=True)
    # Impact.
    spark(d, 150, 112, 4, PAPER)
    for x, y in ((153, 104), (156, 108), (147, 102), (155, 117), (143, 103), (158, 114)):
        rect(d, x, y, 2, 1, GOLD)

    big = im.resize((1920, 1080), Image.Resampling.NEAREST)
    pen = ImageDraw.Draw(big)
    title = ImageFont.truetype(str(FONTS / 'BricolageGrotesque-ExtraBold.ttf'), 196)
    text = ImageFont.truetype(str(FONTS / 'BricolageGrotesque-Regular.woff'), 64)
    x = 94
    for part, color in (('Lux ', GOLD), ('VeinMiner', PAPER)):
        for i, ch in enumerate(part):
            pen.text((x, 276), ch, font=title, fill=color, anchor='ls')
            pair = part[i:i + 2]
            x += title.getlength(pair) - title.getlength(pair[1:]) - 5
    pen.text((104, 376), 'Mine one block. Take the whole vein.', font=text, fill=PAPER, anchor='ls')
    return big


def icon():
    im = Image.new('RGB', (32, 32), INK)
    d = ImageDraw.Draw(im)
    # A curved head that thins toward both points, on a straight 3 px grip.
    for y in range(32):
        for x in range(32):
            a, r = degrees(atan2(27 - y, x - 4)), hypot(x - 4, 27 - y)
            half = 2.7 - abs(a - 45) * .05
            if -4 < a < 94 and abs(r - 20.5) < half:
                rect(d, x, y, 1, 1, PAPER)
    for i in range(17):
        rect(d, 3 + i, 26 - i, 3, 3, PAPER)
    # Three blocks of one vein.
    for x, y in ((13, 24), (18, 24), (18, 19)):
        rect(d, x, y, 4, 4, GOLD)
    return im.resize((512, 512), Image.Resampling.NEAREST)


def proof(badge, scene):
    out = Image.new('RGB', (960, 560), PAPER)
    card = scene.crop((0, 0, 1920, 1080))
    for x, w in ((16, 440), (480, 300), (800, 144)):
        out.paste(card.resize((w, w * 9 // 16), Image.Resampling.LANCZOS), (x, 16))
    out.paste(scene.crop((0, 60, 1920, 1020)).resize((440, 220), Image.Resampling.LANCZOS), (16, 300))
    for x, s in ((480, 160), (660, 64), (740, 40), (796, 24)):
        out.paste(badge.resize((s, s), Image.Resampling.LANCZOS), (x, 300))
    out.save(ROOT / 'store-preview.png')


if __name__ == '__main__':
    alt = json.loads((ROOT / 'alt.json').read_text(encoding='utf-8'))
    assert set(alt) == {'icon', 'cover'} and all(0 < len(s) <= 200 for s in alt.values())
    pair = icon(), cover()
    for name, image in zip(('icon', 'cover'), pair):
        image.save(ROOT / f'{name}.png', optimize=True)
        print(name, image.size, (ROOT / f'{name}.png').stat().st_size, 'bytes')
    proof(*pair)
