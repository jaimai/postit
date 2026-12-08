#!/usr/bin/env python3
"""Stop Sugar single-image ads, each in 4:5 (1080x1350, feed) and 9:16 (1080x1920, stories/reels).

Usage: python3 tools/ads_stopsugar_static.py <out_dir> <stopsugar_repo>
Pain-led hooks, real app screens, no medical claims, no invented numbers
(the soda figure is a 12 oz can of cola, ~39 g of sugar on the label).
"""
import os, sys
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(__file__))
import ads_stopsugar as A  # noqa: E402
from ads_stopsugar import F, BLACK, BOLD, INK, PURPLE, PINK, ORANGE, NIGHT, grad, wrap, phone, soda_can  # noqa: E402

W = 1080


def text(img, s, y, size, color, font=BLACK, max_w=920, lh=1.08):
    d = ImageDraw.Draw(img)
    f = F(font, size)
    for ln in wrap(d, s, f, max_w):
        w = d.textlength(ln, font=f)
        d.text(((W - w) / 2, y), ln, font=f, fill=color)
        y += int(size * lh)
    return y


def pill(img, s, y, bg, fg=(255, 255, 255), size=52):
    d = ImageDraw.Draw(img)
    f = F(BLACK, size)
    w = d.textlength(s, font=f)
    d.rounded_rectangle([W / 2 - w / 2 - 40, y, W / 2 + w / 2 + 40, y + size * 1.7], radius=80, fill=bg)
    d.text((W / 2 - w / 2, y + size * 0.28), s, font=f, fill=fg)
    return y + size * 1.7


def footer(img, h, dark):
    d = ImageDraw.Draw(img)
    col = (255, 255, 255) if dark else INK
    f = F(BLACK, 40)
    s = 'Stop Sugar  ·  App Store'
    w = d.textlength(s, font=f)
    d.text(((W - w) / 2, h - 110), s, font=f, fill=col)


def card_crop(shot, top, bottom, width):
    """The useful band of a screenshot (timer + I'M CRAVING button) as a rounded card."""
    c = shot.crop((0, int(shot.height * top), shot.width, int(shot.height * bottom)))
    c = c.resize((width, int(c.height * width / c.width)), Image.LANCZOS).convert('RGBA')
    m = Image.new('L', c.size, 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, c.width - 1, c.height - 1], radius=60, fill=255)
    c.putalpha(m)
    return c


def place_phone(img, ph, y, h):
    """Phone image from y down; cropped by the footer band."""
    room = h - 140 - y
    if room < 200:
        return
    ph = ph.crop((0, 0, ph.width, min(ph.height, room)))
    fade = Image.new('L', ph.size, 255)
    dd = ImageDraw.Draw(fade)
    for i in range(80):
        dd.line([0, ph.height - 1 - i, ph.width, ph.height - 1 - i], fill=int(255 * i / 80))
    a = ph.split()[3]
    from PIL import ImageChops
    ph.putalpha(ImageChops.multiply(a, fade))
    img.alpha_composite(ph, (int((W - ph.width) / 2), int(y)))


def s_justone(h, P):
    img = Image.new('RGBA', (W, h), NIGHT + (255,))
    y = text(img, 'Said "just one."', 150 if h > 1500 else 90, 104, (255, 255, 255))
    y = text(img, 'Ate the whole pack.', y + 10, 104, ORANGE)
    y = text(img, 'Next time, tap one button and ride out the craving.', y + 40, 52, (190, 180, 230), font=BOLD, max_w=860)
    place_phone(img, P['home'], y + 50, h)
    footer(img, h, True)
    return img


def s_3pm(h, P):
    img = grad(W, h, (255, 237, 213), (254, 215, 170)).convert('RGBA')
    y = text(img, '3 PM.', 150 if h > 1500 else 90, 150, INK)
    y = text(img, 'Desk. Snack drawer. Again.', y, 84, INK, max_w=900)
    if h > 1500:
        y = pill(img, "I'M CRAVING!", y + 50, ORANGE, size=64)
    y = text(img, 'Guided breathing and a reality check, right when the craving hits.', y + 40, 50, (90, 70, 60), font=BOLD, max_w=860)
    place_phone(img, P['home'], y + 40, h)
    footer(img, h, False)
    return img


def s_day3(h, P):
    img = Image.new('RGBA', (W, h), NIGHT + (255,))
    y = text(img, 'Day 3', 140 if h > 1500 else 80, 220, ORANGE)
    y = text(img, 'is often the hardest day of quitting sugar.', y + 30, 80, (255, 255, 255), max_w=900)
    y = text(img, "You don't have to white-knuckle it.", y + 40, 54, (190, 180, 230), font=BOLD)
    place_phone(img, P['home'], y + 50, h)
    footer(img, h, True)
    return img


def s_streak(h, P):
    img = grad(W, h, (250, 245, 255), (255, 237, 247)).convert('RGBA')
    y = pill(img, '23 DAY STREAK', 140 if h > 1500 else 80, ORANGE, size=56)
    y = text(img, "I'm not breaking it for a cookie.", y + 40, 96, INK, max_w=920)
    place_phone(img, P['stats'], y + 50, h)
    footer(img, h, False)
    return img


def s_soda(h, P):
    img = grad(W, h, (245, 243, 255), (232, 240, 255)).convert('RGBA')
    y = text(img, 'One can of soda.', 260 if h > 1500 else 80, 104, INK)
    top = y + 30
    ch = 560 if h > 1500 else 410
    can = soda_can(int(ch * .54), ch)
    img.alpha_composite(can, (W // 2 - int(ch * .27), int(top)))
    card_y = top + ch + 40
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([130, card_y, W - 130, card_y + 300], radius=50, fill=(255, 255, 255), outline=PINK, width=6)
    d.text((180, card_y + 30), 'SUGAR', font=F(BLACK, 40), fill=(130, 125, 150))
    d.text((180, card_y + 80), '≈ 39 g', font=F(BLACK, 120), fill=PINK)
    d.text((620, card_y + 135), '≈ 9 tsp', font=F(BLACK, 60), fill=ORANGE)
    y = text(img, "Sugar hides where you don't look. Scan it before you drink it.", card_y + 350, 52, PURPLE, font=BOLD, max_w=860)
    footer(img, h, False)
    return img


STATICS = [('S1-just-one', s_justone), ('S2-3pm', s_3pm), ('S3-day3', s_day3), ('S4-streak', s_streak), ('S5-soda', s_soda)]


def main(out, repo):
    os.makedirs(out, exist_ok=True)
    cap = os.path.join(repo, 'docs/appstore-assets/_captures')
    home = Image.open(os.path.join(cap, 'home-en.png')).convert('RGB')
    P = {'home': card_crop(home, 0.235, 0.70, 820), 'button': card_crop(home, 0.545, 0.695, 820),
         'stats': phone(Image.open(os.path.join(cap, 'stats-en.png')).convert('RGB'), 600)}
    for name, fn in STATICS:
        for tag, h in (('4x5', 1350), ('9x16', 1920)):
            p = os.path.join(out, f'{name}-{tag}.png')
            PP = dict(P, home=P['button']) if tag == '4x5' else P
            fn(h, PP).convert('RGB').save(p, optimize=True)
            print(p)


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
