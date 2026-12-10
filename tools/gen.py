"""Batch generator: motion videos (1080x1920 MP4, synthesised sound) and carousels (1080x1350 PNG).

usage: python3 tools/gen.py <out_dir> <spec.json>

Spec entries (see CLAUDE.md):
  video    {"dir", "app", "type": "video", "beats": [[text, seconds, "line", label?], ...], "stress": [from, to]?}
  carousel {"dir", "app", "type": "carousel", "slides": [[title, subtitle, label?], ...], "stress": [from, to]?}
  slideshow {"dir", "app", "type": "slideshow", "slides": [[text, photo?], ...]}
            TikTok photo-mode slideshow, 1080x1920, native look (photo + outlined text, no brand frame).
            photo = path relative to content/photos/ (e.g. "brutal/gym-dawn-01.jpg"); without it the
            app's own background is used. 6 slides by default (up to 9).

Text markup: *word* = italic accent (Alternly, StressLess). In a subtitle, "A|B" = small line A over main line B (Brutal).
Four identities: brutal (warning label), stopsugar (blue / orange cards), stressless (weather sky + Sora),
alternly (pine / terracotta paper). Sound is synthesised (no rights issue).
"""
import json, math, os, random, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
F = os.path.join(HERE, 'fonts')
IMG = os.path.join(HERE, 'img')
OUT = sys.argv[1] if len(sys.argv) > 1 else 'out'
W, H, FPS = 1080, 1920, 30
SAFE = 250  # top and bottom safe zones of the videos

INK, BONE, YEL, RED = (12, 12, 12), (239, 234, 224), (255, 214, 10), (255, 61, 23)
SS_BLUE, SS_ORANGE, SS_BG, SS_INK = (37, 99, 235), (249, 115, 22), (230, 241, 253), (17, 24, 39)
AL_PINE, AL_PAPER, AL_TERRA, AL_INK, AL_SOFT, AL_PEACH = (31, 77, 63), (250, 246, 239), (201, 111, 74), (36, 49, 43), (93, 107, 99), (240, 190, 160)
SKIES = [((0x6F, 0xB3, 0xE8), (0xA9, 0xD5, 0xF3), (0xFF, 0xE7, 0xB3)), ((0x86, 0xB7, 0xDE), (0xB6, 0xD6, 0xEE), (0xF2, 0xDD, 0xB8)),
         ((0x7D, 0x93, 0xAE), (0xA4, 0xB6, 0xC9), (0xC9, 0xD4, 0xDE)), ((0x4C, 0x5A, 0x73), (0x6E, 0x7E, 0x96), (0x93, 0xA2, 0xB4)),
         ((0x2B, 0x2F, 0x45), (0x4A, 0x4E, 0x6B), (0x6B, 0x6D, 0x86))]
SL_INK = (20, 35, 58)


# ---------------------------------------------------------------- fonts & text
_fc = {}


def fnt(name, size, axes=None):
    key = (name, size, axes)
    if key not in _fc:
        f = ImageFont.truetype(os.path.join(F, name), size)
        if axes:
            f.set_variation_by_axes(list(axes))
        _fc[key] = f
    return _fc[key]


def serif(size, italic=False):  # Fraunces (Alternly)
    return fnt('fraunces-latin-opsz-italic.ttf' if italic else 'fraunces-latin-opsz-normal.ttf', size, (72, 600))


FONTS = {
    'brutal_d': lambda s, it=False: fnt('Anton-Regular.ttf', s),
    'brutal_b': lambda s, it=False: fnt('Archivo-ExtraBold.ttf', s),
    'mono': lambda s, it=False: fnt('JetBrainsMono-Bold.ttf', s),
    'ss_d': lambda s, it=False: fnt('Poppins_800ExtraBold.ttf', s),
    'ss_b': lambda s, it=False: fnt('Nunito_700Bold.ttf', s),
    'sl_d': lambda s, it=False: fnt('BricolageGrotesque_800ExtraBold.ttf', s),
    'sl_h': lambda s, it=False: fnt('BricolageGrotesque_700Bold.ttf', s),
    'sl_b': lambda s, it=False: fnt('Literata_500Medium_Italic.ttf' if it else 'Literata_500Medium.ttf', s),
    'al_d': serif,
    'al_b': lambda s, it=False: fnt('instrument-sans-latin-500-normal.ttf', s),
    'al_h': lambda s, it=False: fnt('instrument-sans-latin-600-normal.ttf', s),
}


def tokens(text):
    out, it = [], False
    for seg in text.split('*'):
        out += [(w, it) for w in seg.split()]
        it = not it
    return out


def layout(d, text, fam, size0, size_min, max_w, max_h, spacing=1.12, upper=False):
    """Fit rich text into a box: returns (lines[[(word, italic)]], size, line_height, width_of(line))."""
    if upper:
        text = text.upper()
    toks = tokens(text)
    size = size0
    while True:
        f = FONTS[fam]
        sp = d.textlength(' ', font=f(size))
        lines, cur, cw = [], [], 0
        for w, it in toks:
            ww = d.textlength(w, font=f(size, it))
            if cur and cw + sp + ww > max_w:
                lines.append(cur); cur, cw = [], 0
            cw += (sp if cur else 0) + ww
            cur.append((w, it))
        if cur:
            lines.append(cur)
        widest = max([sum(d.textlength(w, font=f(size, it)) for w, it in l) + sp * (len(l) - 1) for l in lines] or [0])
        if (len(lines) * size * spacing <= max_h and widest <= max_w) or size <= size_min:
            return lines, size, size * spacing
        size -= 4


def draw_lines(d, lines, fam, size, lh, x0, x1, y, color, align='center', italic_color=None):
    f = FONTS[fam]
    sp = d.textlength(' ', font=f(size))
    for l in lines:
        wl = sum(d.textlength(w, font=f(size, it)) for w, it in l) + sp * (len(l) - 1)
        x = x0 if align == 'left' else (x0 + x1 - wl) / 2
        for w, it in l:
            d.text((x, y), w, font=f(size, it), fill=italic_color if (it and italic_color) else color)
            x += d.textlength(w, font=f(size, it)) + sp
        y += lh


def block(d, text, fam, size0, size_min, max_w, max_h, color, spacing=1.12, upper=False, align='center', x0=0, x1=0, italic_color=None):
    lines, size, lh = layout(d, text, fam, size0, size_min, max_w, max_h, spacing, upper)
    h = len(lines) * lh
    return h, (lambda y: draw_lines(d, lines, fam, size, lh, x0, x1, y, color, align, italic_color))


def tracked(d, xy, text, font, fill, track=3):
    x, y = xy
    for ch in text:
        d.text((x, y), ch, font=font, fill=fill)
        x += d.textlength(ch, font=font) + track
    return x


def tracked_w(d, text, font, track=3):
    return sum(d.textlength(c, font=font) + track for c in text)


def arrow(d, x, y, size, color, w=5):
    d.line([x, y, x + size, y], fill=color, width=w)
    d.line([x + size - size * .35, y - size * .3, x + size, y, x + size - size * .35, y + size * .3], fill=color, width=w, joint='curve')


def stack(items, y0, y1, gap=36):
    """items: [(height, draw(y))]; centre the stack vertically in [y0, y1]."""
    total = sum(h for h, _ in items) + gap * (len(items) - 1)
    y = y0 + max(0, (y1 - y0 - total) / 2)
    for h, fn in items:
        fn(y)
        y += h + gap


def ease(t):
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def lerp(a, b, t):
    return a + (b - a) * t


def lerpc(a, b, t):
    return tuple(lerp(x, y, t) for x, y in zip(a, b))


# ---------------------------------------------------------------- brands
# Each brand has bg(i, n, w, h, box, mode) -> RGBA opaque and content(i, n, title, sub, label, w, h, box, mode) -> RGBA
# transparent. box = (x0, y0, x1, y1): the usable area (the whole card for a carousel, the safe zone for a video).

def counter(i, n, mode):
    return f'{i + 1:02d}/{n:02d}' if mode == 'video' else f'{i + 1:02d}/{n:02d}'


# ---- Brutal Motivation: warning label
def brutal_bg(i, n, w, h, box, mode):
    last = i == n - 1
    img = Image.new('RGBA', (w, h), (RED if last else INK) + (255,))
    d = ImageDraw.Draw(img)
    x0, y0, x1, y1 = box
    fg = INK if last else BONE
    fillbg = BONE if last else INK
    d.rectangle([x0 + 24, y0 + 24, x1 - 24, y1 - 24], fill=(INK if last else INK), outline=BONE, width=6)
    d.rectangle([x0 + 24, y0 + 24, x1 - 24, y1 - 24], outline=BONE, width=6)
    d.line([x0 + 24, y0 + 96, x1 - 24, y0 + 96], fill=BONE, width=4)
    d.text((x0 + 56, y0 + 44), 'BRUTAL MOTIVATION', font=FONTS['mono'](26), fill=BONE)
    t = '// NO FILTER'
    d.text((x1 - 56 - d.textlength(t, font=FONTS['mono'](26)), y0 + 44), t, font=FONTS['mono'](26), fill=BONE)
    return img


def brutal_content(i, n, title, sub, label, w, h, box, mode, total_t=None):
    img = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    x0, y0, x1, y1 = box
    last, first = i == n - 1, i == 0
    mw = (x1 - x0) - 2 * 100
    items = []
    lab = label or ('WARNING' if first else None)
    if lab:
        f = FONTS['mono'](34)
        tw = d.textlength(lab.upper(), font=f)
        bgc = YEL if (first or last) else RED
        fgc = INK if (first or last) else BONE
        def chip(y, lab=lab, f=f, tw=tw, bgc=bgc, fgc=fgc):
            cx = (x0 + x1) / 2
            d.rectangle([cx - tw / 2 - 26, y, cx + tw / 2 + 26, y + 66], fill=bgc)
            d.text((cx - tw / 2, y + 12), lab.upper(), font=f, fill=fgc)
        items.append((66, chip))
    tmax = 380 if mode == 'carousel' else 560
    items.append(block(d, title, 'brutal_d', 150 if first else 118, 56, mw, tmax, BONE, 1.08, True, 'center', x0, x1))
    if sub:
        pre, _, main = sub.partition('|') if '|' in sub else ('', '', sub)
        if pre:
            items.append(block(d, pre, 'mono', 30, 24, mw, 50, (176, 170, 160), 1.2, True, 'center', x0, x1))
        if first:
            items.append(block(d, main, 'mono', 30, 24, mw, 230, (176, 170, 160), 1.25, True, 'center', x0, x1))
        else:
            items.append(block(d, main, 'brutal_b', 44, 26, mw, 230, INK if False else (YEL if last else RED), 1.25, False, 'center', x0, x1))
    stack(items, y0 + 130, y1 - 130, 38)
    # footer
    fy = y1 - 24 - 62
    d.line([x0 + 24, fy - 10, x1 - 24, fy - 10], fill=BONE, width=4)
    f = FONTS['mono'](26)
    if mode == 'carousel':
        d.text((x0 + 56, fy + 8), 'SAVE IT. SEND IT.' if last else 'SWIPE >>>', font=f, fill=BONE)
    else:
        d.text((x0 + 56, fy + 8), 'NO FILTER >>>' if not last else 'DO IT NOW.', font=f, fill=BONE)
    t = counter(i, n, mode)
    d.text((x1 - 56 - d.textlength(t, font=f), fy + 8), t, font=f, fill=BONE)
    return img


# ---- Stop Sugar: light blue / orange cards
def ss_bg(i, n, w, h, box, mode):
    first, last = i == 0, i == n - 1
    bg = SS_BLUE if first else (SS_ORANGE if last else SS_BG)
    return Image.new('RGBA', (w, h), bg + (255,))


def ss_content(i, n, title, sub, label, w, h, box, mode):
    img = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    x0, y0, x1, y1 = box
    first, last = i == 0, i == n - 1
    dark = first or last
    mw = (x1 - x0) - 2 * 100
    # header
    f = FONTS['ss_b'](30)
    hc = (255, 255, 255) if dark else SS_BLUE
    tracked(d, (x0 + 64, y0 + 56), 'STOP SUGAR', f, hc, 3)
    t = counter(i, n, mode).replace('0', '', 1) if False else f'{i + 1}/{n}'
    d.text((x1 - 64 - d.textlength(t, font=f), y0 + 56), t, font=f, fill=(255, 255, 255) if dark else SS_INK)
    items = []
    lab = label
    if lab and len(lab) > 24:  # too long for a pill: it becomes a second line of the subtitle
        sub = (sub + ' ' + lab).strip()
        lab = None
    if lab:
        lf = FONTS['ss_d'](34)
        tw = d.textlength(lab, font=lf)
        def pill(y, lab=lab, lf=lf, tw=tw):
            cx = (x0 + x1) / 2
            c = SS_ORANGE if first else ((255, 255, 255) if last else SS_BLUE)
            d.rounded_rectangle([cx - tw / 2 - 30, y, cx + tw / 2 + 30, y + 70], radius=35, fill=c)
            d.text((cx - tw / 2, y + 12), lab, font=lf, fill=(SS_ORANGE if last else (255, 255, 255)))
        items.append((70, pill))
    tmax = 470 if mode == 'carousel' else 620
    if dark:
        items.append(block(d, title, 'ss_d', 112, 52, mw, tmax, (255, 255, 255), 1.12, False, 'center', x0, x1))
        if sub:
            items.append(block(d, sub, 'ss_b', 46, 30, mw, 230, (255, 255, 255), 1.3, False, 'center', x0, x1))
    else:
        cw = mw
        lines, size, lh = layout(d, title, 'ss_d', 84, 44, cw - 100, tmax - 100, 1.15)
        ch = len(lines) * lh + 100
        def card(y, lines=lines, size=size, lh=lh, ch=ch):
            d.rounded_rectangle([x0 + 100, y + 8, x1 - 100, y + ch + 8], radius=44, fill=(200, 218, 245))
            d.rounded_rectangle([x0 + 100, y, x1 - 100, y + ch], radius=44, fill=(255, 255, 255))
            draw_lines(d, lines, 'ss_d', size, lh, x0 + 100, x1 - 100, y + 50 + (lh - size) / 2 - 4, SS_INK)
        items.append((ch + 8, card))
        if sub:
            items.append(block(d, sub, 'ss_b', 46, 30, mw - 20, 260, (75, 85, 99), 1.3, False, 'center', x0, x1))
    stack(items, y0 + 140, y1 - 120, 40)
    if mode == 'carousel' and not last:
        arrow(d, x1 - 150, y1 - 70, 56, (255, 255, 255) if first else SS_BLUE, 6)
    return img


# ---- Alternly: pine / terracotta paper
def al_bg(i, n, w, h, box, mode):
    pine = i == 0 or i == n - 1
    return Image.new('RGBA', (w, h), (AL_PINE if pine else AL_PAPER) + (255,))


def al_content(i, n, title, sub, label, w, h, box, mode):
    img = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    x0, y0, x1, y1 = box
    pine = i == 0 or i == n - 1
    first = i == 0
    ink = AL_PAPER if pine else AL_INK
    soft = (214, 226, 218) if pine else AL_SOFT
    acc = AL_PEACH if pine else AL_TERRA
    L, R = x0 + 100, x1 - 100
    items = []
    if label:
        f = FONTS['al_h'](28)
        items.append((34, lambda y, f=f: tracked(d, (L, y), label.upper(), f, acc, 4)))
    tmax = 520 if mode == 'carousel' else 700
    items.append(block(d, title, 'al_d', 108 if first else 88, 52, R - L, tmax, ink, 1.12, False, 'left', L, R, acc))
    if sub:
        items.append(block(d, sub, 'al_b', 42, 30, R - L - 20, 280, soft, 1.35, False, 'left', L, R))
    stack(items, y0 + 130, y1 - 170, 44)
    # footer: wordmark + counter
    fy = y1 - 110
    f1, f2 = serif(40), serif(40, True)
    d.text((L, fy), 'Altern', font=f1, fill=ink)
    d.text((L + d.textlength('Altern', font=f1), fy), 'ly', font=f2, fill=acc)
    f = FONTS['al_b'](28)
    t = f'{i + 1} / {n}'
    d.text((R - d.textlength(t, font=f), fy + 12), t, font=f, fill=soft)
    if mode == 'carousel' and first:
        f = FONTS['al_h'](28)
        d.text((L, fy - 70), 'Fais défiler', font=f, fill=acc)
        arrow(d, L + d.textlength('Fais défiler', font=f) + 14, fy - 55, 30, acc, 4)
    return img


# ---- StressLess: weather sky + Sora
def sky_gradient(stress, w, h):
    p = (min(10, max(1, stress)) - 1) / 9 * 4
    k = min(3, int(p))
    t = p - k
    top, mid, low = [lerpc(SKIES[k][j], SKIES[k + 1][j], t) for j in range(3)]
    ys = np.linspace(0, 1, h)[:, None]
    col = np.where(ys < .55, np.array(top) + (np.array(mid) - np.array(top)) * (ys / .55),
                   np.array(mid) + (np.array(low) - np.array(mid)) * ((ys - .55) / .45))
    return Image.fromarray(np.repeat(col[:, None, :], w, axis=1).astype('uint8'), 'RGB').convert('RGBA')


_cl = {}


def cloud_layer(stress, w, h):
    key = (round(stress * 2) / 2, w, h)
    if key in _cl:
        return _cl[key]
    amt = max(0, min(1, (key[0] - 2) / 8))
    sw, sh = w // 4, h // 4
    lay = Image.new('RGBA', (sw, sh), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    rnd = random.Random(11)
    col = tuple(int(lerp(255, 70, amt)) for _ in range(3))
    for k in range(int(2 + amt * 7)):
        cx, cy = rnd.uniform(0, sw), rnd.uniform(0, sh * .5)
        rw, rh = rnd.uniform(.25, .5) * sw, rnd.uniform(.05, .09) * sh * (1 + amt)
        d.ellipse([cx - rw, cy - rh, cx + rw, cy + rh], fill=col + (int(60 + 120 * amt),))
    lay = lay.filter(ImageFilter.GaussianBlur(10)).resize((w, h), Image.BILINEAR)
    _cl[key] = lay
    return lay


_rain = {}


def rain_layer(w, h):
    if (w, h) not in _rain:
        lay = Image.new('RGBA', (w, h * 2), (0, 0, 0, 0))
        d = ImageDraw.Draw(lay)
        rnd = random.Random(5)
        for _ in range(170):
            x, y, ln = rnd.uniform(-60, w), rnd.uniform(0, h * 2), rnd.uniform(60, 130)
            d.line([x, y, x - ln * .22, y + ln], fill=(225, 235, 250, rnd.randint(40, 90)), width=3)
        _rain[(w, h)] = lay
    return _rain[(w, h)]


def sun_layer(stress, w, h):
    a = max(0, min(1, (4.5 - stress) / 2.5))
    if a <= 0:
        return None
    yy, xx = np.mgrid[0:h // 4, 0:w // 4]
    dist = np.hypot(xx - .78 * w / 4, yy - .16 * h / 4) / (w / 4)
    alpha = np.clip(1 - dist / .5, 0, 1) ** 1.6 * 200 * a
    arr = np.zeros((h // 4, w // 4, 4), 'uint8')
    arr[..., 0], arr[..., 1], arr[..., 2], arr[..., 3] = 255, 242, 200, alpha.astype('uint8')
    return Image.fromarray(arr, 'RGBA').resize((w, h), Image.BILINEAR)


_sora = {}


def sora_img(expr, stress, width, swell=0.0):
    key = (expr, round(stress * 2) / 2, width, round(swell, 3))
    if key in _sora:
        return _sora[key]
    body = Image.open(os.path.join(IMG, f'body_{expr}.png')).convert('RGBA')
    lj = json.load(open(os.path.join(IMG, 'layers.json')))['cloud']
    bw, bh = body.size
    cloud = max(0, min(1, (key[1] - 2) / 8))
    cw = bw * lj['width_at_full'] * (0.38 + 0.77 * cloud)
    cx, cy = bw * lj['center_x'], bh * lj['center_y']
    for name, op in (('cloud_white', 1.0), ('cloud_grey', min(1.0, cloud * 1.4))):
        if op <= 0:
            continue
        c = Image.open(os.path.join(IMG, name + '.png')).convert('RGBA')
        c = c.resize((int(cw), int(cw * c.height / c.width)), Image.LANCZOS)
        if op < 1:
            a = c.getchannel('A').point(lambda v: int(v * op))
            c.putalpha(a)
        body.alpha_composite(c, (int(cx - c.width / 2), int(cy - c.height / 2)))
    scale = width / bw
    out = body.resize((width, int(bh * scale)), Image.LANCZOS)
    if swell:
        out = out.resize((int(out.width * (1 + swell * .55)), int(out.height * (1 + swell))), Image.BILINEAR)
    _sora[key] = out
    return out


def sl_expr(stress, i, n):
    if i == n - 1:
        return 'e8_joie' if n and stress <= 3 else 'e7_clin_lent'
    return 'e2_tendu' if stress >= 8 else ('e3_leve_les_yeux' if stress >= 6 else 'e1_calme')


def sl_sora_geometry(w, h, box, mode):
    x0, y0, x1, y1 = box
    sw = 380 if mode == 'carousel' else 470
    sh = int(sw * 713 / 640)
    bottom = y1 - (110 if mode == 'carousel' else 90)
    return sw, sh, bottom


def sl_bg(stress, w, h, box, mode, i, n, t=0.0, swell=0.0, rain_on=True):
    img = sky_gradient(stress, w, h)
    sun = sun_layer(stress, w, h)
    if sun:
        img.alpha_composite(sun)
    img.alpha_composite(cloud_layer(stress, w, h))
    if rain_on and stress >= 7:
        a = min(1, (stress - 6.5) / 2.5)
        r = rain_layer(w, h)
        off = int((t * 900) % h)
        crop = r.crop((0, h - off, w, 2 * h - off))
        if a < 1:
            crop.putalpha(crop.getchannel('A').point(lambda v: int(v * a)))
        img.alpha_composite(crop)
    sw, sh, bottom = sl_sora_geometry(w, h, box, mode)
    s = sora_img(sl_expr(stress, i, n), stress, sw, swell)
    img.alpha_composite(s, (int((w - s.width) / 2), int(bottom - s.height)))
    return img


def sl_content(i, n, title, sub, label, w, h, box, mode, stress=5):
    img = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    x0, y0, x1, y1 = box
    dark = stress < 6.5
    ink = SL_INK if dark else (255, 255, 255)
    soft = (46, 66, 96) if dark else (236, 240, 248)
    f = FONTS['sl_h'](32)
    d.text((x0 + 64, y0 + 52), 'StressLess', font=f, fill=ink)
    if mode == 'carousel':
        t = f'{i + 1}/{n}'
        d.text((x1 - 64 - d.textlength(t, font=f), y0 + 52), t, font=f, fill=ink)
    mw = (x1 - x0) - 2 * 90
    items = []
    if label:
        lf = FONTS['sl_h'](28)
        tw = d.textlength(label, font=lf)
        def pill(y, lab=label, lf=lf, tw=tw):
            cx = (x0 + x1) / 2
            d.rounded_rectangle([cx - tw / 2 - 26, y, cx + tw / 2 + 26, y + 58], radius=29, fill=(255, 255, 255, 70) if not dark else (20, 35, 58, 28), outline=(255, 255, 255, 110) if not dark else (20, 35, 58, 50), width=2)
            d.text((cx - tw / 2, y + 12), lab, font=lf, fill=ink)
        items.append((58, pill))
    sw, sh, bottom = sl_sora_geometry(w, h, box, mode)
    area_bottom = bottom - sh + 40
    tmax = max(200, area_bottom - (y0 + 190) - (260 if sub else 40))
    items.append(block(d, title, 'sl_d', 112 if i == 0 else 92, 52, mw, tmax, ink, 1.06, False, 'center', x0, x1))
    if sub:
        items.append(block(d, sub, 'sl_b', 44, 30, mw - 20, 240, soft, 1.3, False, 'center', x0, x1))
    stack(items, y0 + 130, area_bottom, 30)
    return img


def stress_range(post, n):
    a, b = post.get('stress', [9, 2])
    return [lerp(a, b, k / max(1, n - 1)) for k in range(n)]


# ---------------------------------------------------------------- carousels
def carousel(post, out_dir):
    app = post['app']
    slides = post['slides']
    n = len(slides)
    os.makedirs(out_dir, exist_ok=True)
    w, h = 1080, 1350
    box = (0, 0, w, h)
    sts = stress_range(post, n)
    paths = []
    for i, s in enumerate(slides):
        title, sub = s[0], (s[1] if len(s) > 1 else '')
        label = s[2] if len(s) > 2 else None
        if app == 'stressless':
            img = sl_bg(sts[i], w, h, box, 'carousel', i, n, rain_on=False)
            img.alpha_composite(sl_content(i, n, title, sub, label, w, h, box, 'carousel', sts[i]))
        else:
            bg, ct = {'brutal': (brutal_bg, brutal_content), 'stopsugar': (ss_bg, ss_content), 'alternly': (al_bg, al_content)}[app]
            img = bg(i, n, w, h, box, 'carousel')
            img.alpha_composite(ct(i, n, title, sub, label, w, h, box, 'carousel'))
        p = os.path.join(out_dir, f'{i + 1:02d}.png')
        img.convert('RGB').save(p, optimize=True)
        paths.append(p)
    return paths


# ---------------------------------------------------------------- slideshows (TikTok photo mode)
PHOTOS = os.path.join(os.path.dirname(HERE), 'content', 'photos')
SCREENS = os.path.join(os.path.dirname(HERE), 'content', 'screens')  # real app screens in a phone frame (tools/make_screens.py)
SLIDE_FONT = {'brutal': ('Archivo-ExtraBold.ttf', 74), 'stopsugar': ('Poppins_800ExtraBold.ttf', 70),
              'stressless': ('BricolageGrotesque_700Bold.ttf', 70), 'alternly': ('instrument-sans-latin-600-normal.ttf', 66)}


def cover(img, w, h):
    r = max(w / img.width, h / img.height)
    img = img.resize((int(img.width * r) + 1, int(img.height * r) + 1), Image.LANCZOS)
    x, y = (img.width - w) // 2, (img.height - h) // 2
    return img.crop((x, y, x + w, y + h))


def slideshow(post, out_dir):
    """Native-looking slides: full-bleed photo, white outlined text centred in the safe zone."""
    app = post['app']
    slides = post['slides']
    n = len(slides)
    os.makedirs(out_dir, exist_ok=True)
    w, h = 1080, 1920
    fname, size = SLIDE_FONT.get(app, SLIDE_FONT['brutal'])
    paths = []
    for i, sl in enumerate(slides):
        text = sl[0]
        photo = sl[1] if len(sl) > 1 and sl[1] else None
        screen = sl[2] if len(sl) > 2 and sl[2] else None  # "<app>/<name>": the app's real screen, shown under the text
        if screen and not os.path.exists(os.path.join(SCREENS, screen + '.png')):
            raise SystemExit(f'screen not found: {screen} (see content/screens/)')
        if photo and os.path.exists(os.path.join(PHOTOS, photo)):
            img = cover(Image.open(os.path.join(PHOTOS, photo)).convert('RGB'), w, h)
            if screen:
                img = img.filter(ImageFilter.GaussianBlur(18))
            img = img.convert('RGBA')
            shade = Image.new('RGBA', (w, h), (0, 0, 0, 110 if screen else 70))
            img.alpha_composite(shade)
        elif app == 'stressless':
            img = sl_bg(4.0, w, h, (0, SAFE, w, h - SAFE), 'video', i, n)
        else:  # no photo yet: plain deep brand colour, so the white text stays readable
            img = Image.new('RGBA', (w, h), {'brutal': INK, 'stopsugar': SS_INK, 'alternly': AL_PINE}[app] + (255,))
        d = ImageDraw.Draw(img)
        sz = size if i == 0 else int(size * 0.82)
        f = fnt(fname, sz)
        lines = []
        for para in text.split('\n'):  # explicit line breaks in the spec are kept
            cur = ''
            for wd in para.split(' '):  # non-breaking spaces (e.g. '25\u00a0cl') keep numbers with their unit
                if not wd:
                    continue
                t = (cur + ' ' + wd).strip()
                if d.textlength(t, font=f) <= w - 180:
                    cur = t
                else:
                    lines.append(cur); cur = wd
            if cur:
                lines.append(cur)
        lh = int(sz * 1.18)
        if screen:  # text at the top of the safe zone, the phone below it
            y = SAFE + 30
            ph = Image.open(os.path.join(SCREENS, screen + '.png')).convert('RGBA')
            top = y + lh * len(lines) + 50
            avail = h - SAFE + 120 - top  # the phone may run a little into the bottom margin: only the UI chrome goes there
            r = min(avail / ph.height, 760 / ph.width)
            ph = ph.resize((int(ph.width * r), int(ph.height * r)), Image.LANCZOS)
            sh = Image.new('RGBA', (w, h), (0, 0, 0, 0))
            px = (w - ph.width) // 2
            sh.paste((0, 0, 0, 120), (px + 10, top + 24, px + ph.width + 10, top + ph.height + 24), ph.split()[3])
            img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(22)))
            img.alpha_composite(ph, (px, top))
            d = ImageDraw.Draw(img)
        else:
            y = (h - lh * len(lines)) // 2 - (60 if i == 0 else 0)
            y = max(SAFE + 20, y)
        for ln in lines:
            tw = d.textlength(ln, font=f)
            d.text(((w - tw) / 2, y), ln, font=f, fill=(255, 255, 255), stroke_width=max(4, sz // 12), stroke_fill=(0, 0, 0))
            y += lh
        p = os.path.join(out_dir, f'{i + 1:02d}.jpg')
        img.convert('RGB').save(p, quality=90)
        paths.append(p)
    return paths


# ---------------------------------------------------------------- videos
def video(post, out):
    app = post['app']
    beats = post['beats']
    n = len(beats)
    durs = [b[1] for b in beats]
    starts = [sum(durs[:k]) for k in range(n)]
    total = sum(durs)
    box = (0, SAFE, W, H - SAFE)
    sts = stress_range(post, n)
    nframes = int(total * FPS)
    proc = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}',
                             '-r', str(FPS), '-i', '-', '-c:v', 'libx264', '-preset', 'veryfast', '-pix_fmt', 'yuv420p',
                             '-crf', '20', '-movflags', '+faststart', out], stdin=subprocess.PIPE)
    layers = []
    for k, b in enumerate(beats):
        label = b[3] if len(b) > 3 else None
        sub = ''
        title = b[0]
        if '||' in title:  # "title||subtitle"
            title, sub = title.split('||', 1)
        if app == 'stressless':
            ct = sl_content(k, n, title, sub, label, W, H, box, 'video', sts[k])
            layers.append((None, ct))
        else:
            bg, c = {'brutal': (brutal_bg, brutal_content), 'stopsugar': (ss_bg, ss_content), 'alternly': (al_bg, al_content)}[app]
            layers.append((bg(k, n, W, H, box, 'video'), c(k, n, title, sub, label, W, H, box, 'video')))
    cache = {}
    for f in range(nframes):
        t = f / FPS
        k = max(j for j in range(n) if starts[j] <= t)
        local = t - starts[k]
        appear = 1.0 if k == 0 and local >= 0 else ease(local / 0.28)
        if k == 0:
            appear = 1.0
        rise = int((1 - appear) * 46)
        if app == 'stressless':
            # sky drifts through the beat stresses, with a short glide at each change
            if k == 0:
                s = sts[0]
            else:
                s = lerp(sts[k - 1], sts[k], ease(local / 0.9))
            swell = 0.018 * math.sin(2 * math.pi * t / 5.0)
            img = sl_bg(s, W, H, box, 'video', k, n, t=t, swell=swell)
            ct = layers[k][1]
            if appear < 1 or True:
                lay = Image.new('RGBA', (W, H), (0, 0, 0, 0))
                lay.alpha_composite(ct, (0, rise))
                if appear < 1:
                    lay.putalpha(lay.getchannel('A').point(lambda v: int(v * appear)))
                img.alpha_composite(lay)
            frame = img
        else:
            key = (k, round(appear, 2))
            if key in cache:
                frame = cache[key]
            else:
                bg, ct = layers[k]
                frame = bg.copy()
                lay = Image.new('RGBA', (W, H), (0, 0, 0, 0))
                lay.alpha_composite(ct, (0, rise))
                if appear < 1:
                    lay.putalpha(lay.getchannel('A').point(lambda v: int(v * appear)))
                frame.alpha_composite(lay)
                # progress bar in the footer strip of the safe zone
                cache = {kk: vv for kk, vv in cache.items() if kk[0] == k}
                cache[key] = frame
        out_img = frame.copy() if app != 'stressless' else frame
        pd = ImageDraw.Draw(out_img)
        barc = {'brutal': (RED if k < n - 1 else INK), 'stopsugar': (SS_ORANGE if 0 < k < n - 1 else (255, 255, 255)),
                'alternly': (AL_TERRA if 0 < k < n - 1 else AL_PEACH), 'stressless': (255, 255, 255)}[app]
        pd.rectangle([60, SAFE - 22, 60 + (W - 120) * (t / total), SAFE - 14], fill=barc)
        proc.stdin.write(out_img.convert('RGB').tobytes())
    proc.stdin.close()
    proc.wait()
    wav = out + '.wav'
    soundtrack(starts, total, wav, soft=app in ('stressless', 'alternly'))
    tmp = out + '.tmp.mp4'
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', out, '-i', wav, '-c:v', 'copy', '-c:a', 'aac', '-b:a', '128k',
                    '-shortest', '-movflags', '+faststart', tmp], check=True)
    os.replace(tmp, out)
    os.remove(wav)
    return [starts[j] + beats[j][1] / 2 for j in range(n)]


# ---------------------------------------------------------------- sound (synthesised)
SR = 48000


def _t(dur):
    return np.arange(int(dur * SR)) / SR


def whoosh(dur=0.38, gain=0.5, bright=0.25):
    rng = np.random.default_rng(7)
    x = rng.uniform(-1, 1, int(dur * SR))
    out = np.zeros_like(x)
    lp = 0.0
    n = len(x)
    for i in range(n):  # one-pole low-pass, brighter as it goes
        lp += (0.02 + bright * i / n) * (x[i] - lp)
        out[i] = lp
    t = _t(dur)
    env = np.minimum(1, t / (dur * .55)) * np.clip(1 - np.maximum(0, t - dur * .55) / (dur * .45), 0, 1)
    return out * env * gain * 2.2


def pop(freq=520, dur=0.09, gain=0.5):
    t = _t(dur)
    f = freq * (1 - 0.45 * t / dur)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.025) * gain


def thump(dur=0.35, gain=0.8):
    t = _t(dur)
    f = 95 * np.exp(-t / 0.08) + 45
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.09) * gain


def chime(freq=659, dur=1.2, gain=0.35):
    t = _t(dur)
    return (np.sin(2 * np.pi * freq * t) + .4 * np.sin(2 * np.pi * freq * 2.01 * t)) * np.exp(-t / 0.35) * gain * np.minimum(1, t / 0.005)


def soundtrack(starts, total, out_wav, soft=False):
    n = int(total * SR) + SR // 4
    buf = np.zeros(n)

    def add(sig, at):
        o = max(0, int(at * SR))
        m = min(len(sig), n - o)
        if m > 0:
            buf[o:o + m] += sig[:m]

    if soft:
        add(chime(587, 1.4, .45), 0.0)
        add(thump(0.3, 0.35), 0.0)
        for k, s in enumerate(starts[1:], start=1):
            add(whoosh(0.5, 0.3, 0.12), max(0.0, s - 0.15))
            add(chime(523 + 60 * (k % 4), 0.9, .22), s + 0.04)
        add(chime(784, 1.6, .4), starts[-1] + 0.08)
    else:
        add(thump(), 0.0)
        for k, s in enumerate(starts[1:], start=1):
            add(whoosh(), max(0.0, s - 0.12))
            add(pop(460 + 40 * (k % 3), gain=0.25), s + 0.05)
        add(pop(880, 0.12, 0.45), starts[-1] + 0.08)
    peak = max(1e-9, np.abs(buf).max())
    pcm = (np.clip(buf * 0.6 / peak, -1, 1) * 32767).astype('<i2')
    import wave
    with wave.open(out_wav, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes(pcm.tobytes())


# ---------------------------------------------------------------- main
if __name__ == '__main__':
    spec = json.load(open(sys.argv[2]))
    only = sys.argv[3] if len(sys.argv) > 3 else None
    for post in spec:
        if only and only not in post['dir']:
            continue
        d = os.path.join(OUT, post['dir'])
        os.makedirs(d, exist_ok=True)
        safe = post['dir'].replace('/', '_')
        if post['type'] == 'video':
            mids = video(post, os.path.join(d, 'video.mp4'))
            for j, m in enumerate(mids):
                subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-ss', f'{m:.2f}', '-i', os.path.join(d, 'video.mp4'),
                                '-frames:v', '1', '-vf', 'scale=360:-1', f'/tmp/check_{safe}_{j}.png'])
            subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-ss', '0', '-i', os.path.join(d, 'video.mp4'),
                            '-frames:v', '1', '-vf', 'scale=540:-1', os.path.join(d, 'poster.jpg')])
        elif post['type'] == 'slideshow':
            for j, p in enumerate(slideshow(post, d)):
                Image.open(p).resize((360, 640)).save(f'/tmp/check_{safe}_{j}.png')
        else:
            for j, p in enumerate(carousel(post, d)):
                Image.open(p).resize((360, 450)).save(f'/tmp/check_{safe}_{j}.png')
        print('ok', post['dir'])
