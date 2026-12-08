#!/usr/bin/env python3
"""Stop Sugar Meta ad creatives (9:16, 1080x1920, ~16-18 s, synthesised sound only).

Usage: python3 tools/ads_stopsugar.py <out_dir> <stopsugar_repo>

Four video ads built from the campaign plan (stopsugar/docs/meta-ads-campaign-us-ios.md):
  D1 craving-9pm   panic mode / craving  (main angle)
  D2 streak        streak & achievements
  C1 timeline      what often changes after you quit (hedged, no medical promise)
  C2 day3          day 3 reassurance + panic mode
Only real app screens and real app copy are used. No weight / skin / medical claims.
"""
import os, subprocess, sys, math, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

sys.path.insert(0, os.path.dirname(__file__))
from gen import whoosh, pop, thump, chime, SR  # noqa: E402

W, H, FPS = 1080, 1920, 30
FONTS = os.path.join(os.path.dirname(__file__), 'fonts')
BLACK = os.path.join(FONTS, 'Poppins_800ExtraBold.ttf')
BOLD = os.path.join(FONTS, 'Nunito_700Bold.ttf')

INK = (17, 24, 39)
PURPLE = (147, 51, 234)
PINK = (236, 72, 153)
ORANGE = (249, 115, 22)
BLUE = (59, 130, 246)
CREAM = (248, 247, 252)
NIGHT = (14, 12, 28)
SAFE_T, SAFE_B = 250, 1920 - 330   # Meta/TikTok UI overlays


def F(path, size):
    return ImageFont.truetype(path, size)


def ease(t):
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def seg(t, a, b):
    return max(0.0, min(1.0, (t - a) / (b - a)))


def grad(w, h, c1, c2, diag=True):
    x = np.linspace(0, 1, w)[None, :]
    y = np.linspace(0, 1, h)[:, None]
    k = (x * 0.4 + y * 0.6) if diag else y
    arr = np.zeros((h, w, 3))
    for i in range(3):
        arr[..., i] = c1[i] + (c2[i] - c1[i]) * k
    return Image.fromarray(arr.astype('uint8'))


def wrap(d, text, font, max_w):
    words, lines, cur = text.split(), [], ''
    for wd in words:
        t = (cur + ' ' + wd).strip()
        if d.textlength(t, font=font) <= max_w:
            cur = t
        else:
            lines.append(cur); cur = wd
    if cur:
        lines.append(cur)
    return lines


def text_block(img, text, y, size, color, font=BLACK, max_w=900, alpha=1.0, dy=0, lh=1.08, shadow=False):
    """Centered multi-line text; returns bottom y."""
    if alpha <= 0:
        f = F(font, size); d = ImageDraw.Draw(img)
        return y + len(wrap(d, text, f, max_w)) * int(size * lh)
    layer = Image.new('RGBA', img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    f = F(font, size)
    lines = wrap(d, text, f, max_w)
    yy = y + dy
    for ln in lines:
        w = d.textlength(ln, font=f)
        x = (W - w) / 2
        if shadow:
            d.text((x + 4, yy + 5), ln, font=f, fill=(0, 0, 0, int(110 * alpha)))
        d.text((x, yy), ln, font=f, fill=color + (int(255 * alpha),))
        yy += int(size * lh)
    img.alpha_composite(layer)
    return y + len(lines) * int(size * lh)


def pill(img, text, cx, y, bg, fg=(255, 255, 255), size=40, alpha=1.0, pad=(34, 16)):
    layer = Image.new('RGBA', img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    f = F(BLACK, size)
    w = d.textlength(text, font=f)
    x0 = cx - w / 2 - pad[0]
    d.rounded_rectangle([x0, y, cx + w / 2 + pad[0], y + size * 1.35 + pad[1] * 2 - 10], radius=60,
                        fill=bg + (int(255 * alpha),))
    d.text((cx - w / 2, y + pad[1] - 4), text, font=f, fill=fg + (int(255 * alpha),))
    img.alpha_composite(layer)


def phone(shot, width):
    """App screenshot in a rounded phone frame (RGBA)."""
    s = shot.copy()
    h = int(s.height * width / s.width)
    s = s.resize((width, h), Image.LANCZOS).convert('RGBA')
    r = int(width * 0.11)
    mask = Image.new('L', s.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, width - 1, h - 1], radius=r, fill=255)
    bez = 16
    frame = Image.new('RGBA', (width + bez * 2, h + bez * 2), (0, 0, 0, 0))
    ImageDraw.Draw(frame).rounded_rectangle([0, 0, frame.width - 1, frame.height - 1], radius=r + bez, fill=(20, 20, 24, 255))
    frame.paste(s, (bez, bez), mask)
    sh = Image.new('RGBA', (frame.width + 120, frame.height + 120), (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle([60, 80, frame.width + 60, frame.height + 80], radius=r + bez, fill=(0, 0, 0, 90))
    sh = sh.filter(ImageFilter.GaussianBlur(30))
    sh.alpha_composite(frame, (60, 60))
    return sh


def paste_c(img, im, cx, y, alpha=1.0, scale=1.0):
    if scale != 1.0:
        im = im.resize((max(1, int(im.width * scale)), max(1, int(im.height * scale))), Image.LANCZOS)
    if alpha < 1:
        a = im.split()[3].point(lambda v: int(v * alpha))
        im = im.copy(); im.putalpha(a)
    img.alpha_composite(im, (int(cx - im.width / 2), int(y)))


def end_card(img, t, line):
    """Last ~2.2 s: brand + promise + store line."""
    a = ease(seg(t, 0, 0.35))
    bg = grad(W, H, PURPLE, PINK).convert('RGBA')
    bg.putalpha(int(255 * a))
    img.alpha_composite(bg)
    y = text_block(img, 'Stop Sugar', 640, 132, (255, 255, 255), alpha=a, dy=int(30 * (1 - a)))
    y = text_block(img, line, y + 30, 62, (255, 255, 255), font=BOLD, alpha=a, max_w=860)
    pill(img, 'Download on the App Store', W // 2, y + 90, (255, 255, 255), fg=PURPLE, size=44, alpha=a)


# ------------------------------------------------------------------ the four ads

def ad_craving(t, A):
    """D1 — 9 PM craving → panic mode → streak intact. 17 s."""
    img = Image.new('RGBA', (W, H), NIGHT + (255,))
    if t < 2.6:
        m = int(t * 25) % 60
        clock = f"21:0{min(9, int(t * 2))}" if t < 2.6 else '21:05'
        text_block(img, clock, 520, 230, (255, 255, 255), alpha=ease(seg(t, 0, .25)))
        text_block(img, 'The craving hits.', 900, 96, (255, 255, 255), alpha=ease(seg(t, .3, .7)), dy=int(40 * (1 - ease(seg(t, .3, .7)))))
        text_block(img, "Don't fight it alone.", 1080, 64, (190, 180, 230), font=BOLD, alpha=ease(seg(t, 1.2, 1.6)))
        return img
    if t < 6.0:
        k = seg(t, 2.6, 3.4)
        text_block(img, 'Tap one button.', 300, 88, (255, 255, 255), alpha=ease(k))
        ph = A['home_ph']
        paste_c(img, ph, W / 2, 460 + 600 * (1 - ease(k)))
        # pulse ring on the "I'M CRAVING!" button (~57% down the screen)
        if t > 3.6:
            p = (t - 3.6) % 0.8 / 0.8
            layer = Image.new('RGBA', img.size, (0, 0, 0, 0))
            d = ImageDraw.Draw(layer)
            bx0, by0 = W / 2 - ph.width / 2 + 60 + 0.035 * (ph.width - 120), 460 + 60 + 0.555 * (ph.height - 120)
            bw, bh = 0.93 * (ph.width - 120), 0.13 * (ph.height - 120)
            g = 10 + 40 * p
            d.rounded_rectangle([bx0 - g, by0 - g, bx0 + bw + g, by0 + bh + g], radius=50, outline=ORANGE + (int(255 * (1 - p)),), width=10)
            img.alpha_composite(layer)
        return img
    if t < 12.5:
        # Box breathing 4-4-4-4, sped up 2x for the ad (2 s per side)
        k = (t - 6.0)
        text_block(img, 'Panic mode', 300, 96, (255, 255, 255), alpha=ease(seg(k, 0, .3)))
        text_block(img, 'Guided breathing. A reality check. Just enough to ride it out.', 420, 52, (190, 180, 230), font=BOLD, max_w=860, alpha=ease(seg(k, .2, .6)))
        side, cx, cy = 520, W / 2, 1120
        x0, y0 = cx - side / 2, cy - side / 2
        layer = Image.new('RGBA', img.size, (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        d.rounded_rectangle([x0, y0, x0 + side, y0 + side], radius=40, outline=(120, 110, 170, 255), width=8)
        ph = (k % 8) / 2
        sidei, f = int(ph), ph - int(ph)
        pts = [(x0, y0 + side), (x0, y0), (x0 + side, y0), (x0 + side, y0 + side)]
        a, b = pts[sidei], pts[(sidei + 1) % 4]
        px, py = a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f
        breath = [ease(f), 1, 1 - ease(f), 0][sidei]
        r = 120 + 110 * breath
        glow = Image.new('RGBA', img.size, (0, 0, 0, 0))
        ImageDraw.Draw(glow).ellipse([cx - r, cy - r, cx + r, cy + r], fill=PINK + (150,))
        glow = glow.filter(ImageFilter.GaussianBlur(40))
        img.alpha_composite(glow)
        d.ellipse([px - 26, py - 26, px + 26, py + 26], fill=(255, 255, 255, 255))
        img.alpha_composite(layer)
        label = ['Breathe in', 'Hold', 'Breathe out', 'Hold'][sidei]
        text_block(img, label, cy - 45, 70, (255, 255, 255))
        return img
    if t < 14.8:
        k = seg(t, 12.5, 13.0)
        img = grad(W, H, (34, 197, 94), (16, 185, 129)).convert('RGBA')
        text_block(img, 'Craving passed.', 640, 110, (255, 255, 255), alpha=ease(k), dy=int(40 * (1 - ease(k))))
        k2 = seg(t, 13.2, 13.6)
        pill(img, '23 DAY STREAK — intact', W // 2, 900, ORANGE, size=56, alpha=ease(k2))
        return img
    end_card(img, t - 14.8, 'Beat the craving. Keep the streak.')
    return img


def ad_streak(t, A):
    """D2 — streak climbing with real achievement names. 16 s."""
    img = grad(W, H, (250, 245, 255), (255, 237, 247)).convert('RGBA')
    badges = [(1, 'First Day'), (3, '3 Day Warrior'), (7, 'Week Champion'), (14, 'Fortnight Hero'), (23, '')]
    if t < 8.5:
        text_block(img, 'Day', 330, 80, PURPLE, alpha=ease(seg(t, 0, .3)))
        k = ease(seg(t, 0.2, 7.6))
        day = int(round(23 * (k ** 1.4)))
        text_block(img, str(day), 440, 380, INK)
        shown = [b for b in badges[:-1] if day >= b[0]]
        for i, (dd, name) in enumerate(shown[-3:]):
            pill(img, f'🏆 {name}' if False else name, W // 2, 1000 + i * 130, [PURPLE, PINK, ORANGE][i % 3], size=46)
        text_block(img, 'sugar-free', 870, 60, (120, 110, 150), font=BOLD)
        return img
    if t < 13.8:
        k = seg(t, 8.5, 9.1)
        text_block(img, "23 days.", 300, 120, INK, alpha=ease(k))
        text_block(img, "I'm not breaking it for a cookie.", 440, 70, PURPLE, font=BLACK, max_w=900, alpha=ease(seg(t, 9.0, 9.5)))
        paste_c(img, A['stats_ph_small'], W / 2, 700 + 500 * (1 - ease(seg(t, 9.4, 10.2))))
        return img
    end_card(img, t - 13.8, 'Build your streak, one day at a time.')
    return img


TIMELINE = [  # hedged versions of constants/healthTimeline.ts — no skin / weight / medical claims
    ('24 hours', 'Your body starts adjusting.'),
    ('3 days', 'The worst cravings are usually behind you.'),
    ('1 week', 'Fewer energy crashes.'),
    ('1 month', 'Sugar-free starts to feel normal.'),
]


def ad_timeline(t, A):
    """C1 — what often changes after you quit. 18 s."""
    img = grad(W, H, (245, 243, 255), (232, 240, 255)).convert('RGBA')
    if t < 2.4:
        text_block(img, 'You quit sugar today.', 620, 104, INK, alpha=ease(seg(t, 0, .3)), dy=int(40 * (1 - ease(seg(t, 0, .3)))))
        text_block(img, "Here's what often changes.", 900, 64, PURPLE, font=BOLD, alpha=ease(seg(t, .8, 1.2)))
        return img
    if t < 14.6:
        k = t - 2.4
        idx = min(3, int(k / 3.0))
        layer = Image.new('RGBA', img.size, (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        lx = 170
        d.line([lx, 420, lx, 1480], fill=(200, 190, 230, 255), width=10)
        prog = min(1.0, k / 12.0)
        d.line([lx, 420, lx, 420 + 1060 * prog], fill=PURPLE + (255,), width=10)
        img.alpha_composite(layer)
        for i, (when, what) in enumerate(TIMELINE):
            y = 400 + i * 280
            a = ease(seg(k, i * 3.0, i * 3.0 + .5))
            if a <= 0:
                continue
            layer = Image.new('RGBA', img.size, (0, 0, 0, 0))
            d = ImageDraw.Draw(layer)
            col = [BLUE, PURPLE, PINK, ORANGE][i]
            d.ellipse([lx - 34, y + 6, lx + 34, y + 74], fill=col + (int(255 * a),))
            d.text((lx + 80, y - 6 + 30 * (1 - a)), when, font=F(BLACK, 76), fill=col + (int(255 * a),))
            for j, ln in enumerate(wrap(d, what, F(BOLD, 50), 760)):
                d.text((lx + 80, y + 90 + j * 58 + 30 * (1 - a)), ln, font=F(BOLD, 50), fill=INK + (int(255 * a),))
            img.alpha_composite(layer)
        text_block(img, 'Everyone is different. Not medical advice.', SAFE_B - 60, 34, (130, 125, 150), font=BOLD)
        return img
    if t < 15.8:
        text_block(img, 'Track every milestone.', 560, 96, INK, alpha=ease(seg(t, 14.6, 15.0)))
        paste_c(img, A['stats_ph_small'], W / 2, 800 + 300 * (1 - ease(seg(t, 14.7, 15.3))))
        return img
    end_card(img, t - 15.8, 'Start your counter today.')
    return img


def ad_day3(t, A):
    """C2 — day 3 reassurance → panic mode. 16 s."""
    img = Image.new('RGBA', (W, H), NIGHT + (255,))
    if t < 5.2:
        text_block(img, 'Day 3', 470, 240, ORANGE, alpha=ease(seg(t, 0, .25)), dy=int(30 * (1 - ease(seg(t, 0, .25)))))
        text_block(img, 'is often the hardest day of quitting sugar.', 800, 80, (255, 255, 255), max_w=900, alpha=ease(seg(t, .6, 1.0)))
        text_block(img, "Nobody warns you. So here's the warning.", 1180, 56, (190, 180, 230), font=BOLD, max_w=880, alpha=ease(seg(t, 2.4, 2.8)))
        return img
    if t < 10.6:
        k = seg(t, 5.2, 5.9)
        text_block(img, 'When it hits, tap', 260, 80, (255, 255, 255), alpha=ease(k))
        pill(img, "I'M CRAVING!", W // 2, 380, ORANGE, size=72, alpha=ease(seg(t, 5.5, 5.9)))
        paste_c(img, A['home_ph_small'], W / 2, 620 + 400 * (1 - ease(seg(t, 5.8, 6.6))))
        return img
    if t < 13.6:
        k = seg(t, 10.6, 11.1)
        img = grad(W, H, PURPLE, BLUE).convert('RGBA')
        text_block(img, 'Breathe. Read the facts. Let it pass.', 640, 96, (255, 255, 255), max_w=900, alpha=ease(k))
        text_block(img, 'Then day 4 gets easier.', 1080, 70, (230, 225, 255), font=BOLD, alpha=ease(seg(t, 11.8, 12.3)))
        return img
    end_card(img, t - 13.6, 'Get past day 3.')
    return img


def ad_justone(t, A):
    """P1 — pain: 'just one' becomes the whole pack. 17 s."""
    img = Image.new('RGBA', (W, H), NIGHT + (255,))
    if t < 6.2:
        text_block(img, '"Just one."', 330, 120, (255, 255, 255), alpha=ease(seg(t, 0, .25)))
        n = min(8, int(max(0, t - 0.8) / 0.55) + 1) if t > 0.8 else 0
        layer = Image.new('RGBA', img.size, (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        for i in range(n):
            cx, cy = 250 + (i % 4) * 195, 760 + (i // 4) * 220
            d.ellipse([cx - 80, cy - 80, cx + 80, cy + 80], fill=(196, 140, 84, 255))
            for (ox, oy) in ((-30, -20), (25, -35), (10, 25), (-35, 35), (40, 20)):
                d.ellipse([cx + ox - 11, cy + oy - 11, cx + ox + 11, cy + oy + 11], fill=(92, 56, 30, 255))
        img.alpha_composite(layer)
        if t > 4.6:
            text_block(img, 'Then the whole pack.', 1300, 92, ORANGE, alpha=ease(seg(t, 4.6, 5.0)))
        return img
    if t < 10.0:
        k = seg(t, 6.2, 6.7)
        text_block(img, "It's not a willpower problem.", 560, 96, (255, 255, 255), max_w=900, alpha=ease(k))
        text_block(img, 'Cravings come in waves. You just need a way to ride the wave.', 900, 62, (190, 180, 230), font=BOLD, max_w=880, alpha=ease(seg(t, 7.4, 7.9)))
        return img
    if t < 14.8:
        text_block(img, 'Next time, tap', 260, 80, (255, 255, 255), alpha=ease(seg(t, 10.0, 10.4)))
        pill(img, "I'M CRAVING!", W // 2, 380, ORANGE, size=72, alpha=ease(seg(t, 10.2, 10.6)))
        paste_c(img, A['home_ph_small'], W / 2, 620 + 400 * (1 - ease(seg(t, 10.4, 11.2))))
        return img
    end_card(img, t - 14.8, 'Stop at one. For real this time.')
    return img


def soda_can(w, h, label_col=(200, 30, 45)):
    im = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 30, w, h - 30], radius=40, fill=label_col + (255,))
    d.rounded_rectangle([20, 0, w - 20, 60], radius=30, fill=(200, 200, 210, 255))
    d.rounded_rectangle([20, h - 60, w - 20, h], radius=30, fill=(170, 170, 180, 255))
    d.rectangle([0, h * .45, w, h * .55], fill=(255, 255, 255, 230))
    return im


def ad_scanner(t, A):
    """B1 — scanner: the sugar you don't see. 16 s. Value: a 12 oz can of cola has ~39 g of sugar."""
    img = grad(W, H, (245, 243, 255), (232, 240, 255)).convert('RGBA')
    if t < 2.6:
        text_block(img, 'How much sugar is in one can of soda?', 520, 100, INK, max_w=900, alpha=ease(seg(t, 0, .3)))
        text_block(img, 'Guess before it shows.', 980, 60, PURPLE, font=BOLD, alpha=ease(seg(t, 1.0, 1.4)))
        return img
    if t < 8.2:
        k = t - 2.6
        can = soda_can(300, 560)
        paste_c(img, can, W / 2, 620)
        layer = Image.new('RGBA', img.size, (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        fx0, fy0, fx1, fy1 = W / 2 - 280, 560, W / 2 + 280, 1240
        L = 70
        for (x, y, dx, dy) in ((fx0, fy0, 1, 1), (fx1, fy0, -1, 1), (fx0, fy1, 1, -1), (fx1, fy1, -1, -1)):
            d.line([x, y, x + dx * L, y], fill=PINK + (255,), width=12)
            d.line([x, y, x, y + dy * L], fill=PINK + (255,), width=12)
        if k < 2.4:
            yy = fy0 + (fy1 - fy0) * ((k % 1.2) / 1.2)
            d.line([fx0 + 20, yy, fx1 - 20, yy], fill=PINK + (220,), width=8)
        img.alpha_composite(layer)
        text_block(img, 'Scanning…' if k < 2.4 else ' ', 340, 70, PURPLE, font=BOLD)
        if k >= 2.4:
            a = ease(seg(k, 2.4, 2.9))
            card = Image.new('RGBA', (820, 430), (0, 0, 0, 0))
            cd = ImageDraw.Draw(card)
            cd.rounded_rectangle([0, 0, 819, 429], radius=50, fill=(255, 255, 255, 255), outline=PINK + (255,), width=6)
            cd.text((60, 40), 'SUGAR', font=F(BLACK, 44), fill=(130, 125, 150, 255))
            cd.text((60, 100), '≈ 39 g', font=F(BLACK, 150), fill=PINK + (255,))
            cd.text((60, 300), '≈ 9 teaspoons', font=F(BLACK, 72), fill=ORANGE + (255,))
            paste_c(img, card, W / 2, 1270 + 60 * (1 - a), alpha=a)
        return img
    if t < 13.8:
        text_block(img, "Sugar hides where you don't look.", 300, 92, INK, max_w=900, alpha=ease(seg(t, 8.2, 8.6)))
        text_block(img, 'Scan it before you drink it.', 560, 62, PURPLE, font=BOLD, alpha=ease(seg(t, 8.8, 9.2)))
        paste_c(img, A['home_ph_small'], W / 2, 760 + 400 * (1 - ease(seg(t, 9.0, 9.8))))
        return img
    end_card(img, t - 13.8, 'See the sugar. Then decide.')
    return img


ADS = [
    ('D1-craving-9pm', ad_craving, 17.0, [0, 2.6, 6.0, 12.5, 14.8]),
    ('D2-streak', ad_streak, 16.0, [0, 8.5, 13.8]),
    ('C1-timeline', ad_timeline, 18.0, [0, 2.4, 5.4, 8.4, 11.4, 14.6, 15.8]),
    ('C2-day3', ad_day3, 16.0, [0, 5.2, 10.6, 13.6]),
    ('P1-just-one', ad_justone, 17.0, [0, 4.6, 6.2, 10.0, 14.8]),
    ('B1-scanner-soda', ad_scanner, 16.0, [0, 2.6, 5.0, 8.2, 13.8]),
]


def soundtrack(starts, total, path):
    n = int(total * SR) + SR // 4
    buf = np.zeros(n)

    def add(sig, at):
        o = max(0, int(at * SR)); m = min(len(sig), n - o)
        if m > 0:
            buf[o:o + m] += sig[:m]
    add(thump(), 0.0)
    for k, s in enumerate(starts[1:], start=1):
        add(whoosh(), max(0.0, s - 0.12))
        add(pop(460 + 40 * (k % 3), gain=0.25), s + 0.05)
    add(chime(784, 1.4, .35), starts[-1] + 0.1)
    pcm = (np.clip(buf * 0.6 / max(1e-9, np.abs(buf).max()), -1, 1) * 32767).astype('<i2')
    with wave.open(path, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())


def main(out, repo):
    os.makedirs(out, exist_ok=True)
    cap = os.path.join(repo, 'docs/appstore-assets/_captures')
    home = Image.open(os.path.join(cap, 'home-en.png')).convert('RGB')
    stats = Image.open(os.path.join(cap, 'stats-en.png')).convert('RGB')
    A = {'home_ph': phone(home, 620), 'home_ph_small': phone(home, 520), 'stats_ph_small': phone(stats, 560)}
    only = os.environ.get('ONLY')
    for name, fn, dur, starts in ADS:
        if only and only not in name:
            continue
        path = os.path.join(out, f'{name}.mp4')
        wav = path + '.wav'
        soundtrack(starts, dur, wav)
        n = int(dur * FPS)
        p = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}',
                              '-r', str(FPS), '-i', '-', '-i', wav, '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20',
                              '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '128k', '-shortest', '-movflags', '+faststart', path],
                             stdin=subprocess.PIPE)
        for i in range(n):
            t = i / FPS
            fr = fn(t, A).convert('RGB')
            p.stdin.write(fr.tobytes())
            if i in (int(1.5 * FPS), int(4.5 * FPS), int(dur * 0.45 * FPS), int(dur * 0.7 * FPS), n - 15):
                fr.resize((360, 640)).save(f'/tmp/ad_{name}_{i}.png')
        p.stdin.close(); p.wait()
        os.remove(wav)
        print(name, os.path.getsize(path) // 1024, 'KB')


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
