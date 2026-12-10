"""Build content/screens/<app>/*.png: real app screens in a clean phone frame (RGBA), used by slideshow slides.
Run once when new screenshots exist: python3 tools/make_screens.py <home dir holding the app repos>"""
import os, sys
from PIL import Image, ImageDraw

HOME = sys.argv[1] if len(sys.argv) > 1 else os.path.expanduser('~')
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'content', 'screens')
SL = 'stresslessv2/docs/store/screenshots/apple-6.9-design/en/%02d.png'
SRC = os.path.join(OUT, 'src')  # captures sent by Thomas, kept in the repo (private parts already blurred)
AL = 'alternly/mobile/store/screenshots/iphone-6.9/%02d.png'
SOURCES = {
    'stressless': [(SL % 1, 'breathe', (202, 647, 1119, 2757)), (SL % 2, 'checkin', (202, 647, 1119, 2757)),
                   (SL % 3, 'proof', (202, 647, 1119, 2757)), (SL % 4, 'plan', (202, 647, 1119, 2757)),
                   (SL % 5, 'sessions', (202, 647, 1119, 2757)), (SL % 6, 'home', (202, 647, 1119, 2757))],
    'alternly': [(AL % 1, 'accueil', (132, 545, 1164, 2740)), (AL % 2, 'calendrier', (132, 545, 1164, 2740)),
                 (AL % 3, 'echange', (132, 545, 1164, 2740)), (AL % 4, 'depenses', (132, 545, 1164, 2740)),
                 (AL % 5, 'reglages', (132, 545, 1164, 2740))],
    'stopsugar': [('stopsugar/docs/appstore-assets/_captures/home-fr.png', 'accueil-fr', None),
                  ('stopsugar/docs/appstore-assets/_captures/stats-fr.png', 'stats-fr', None),
                  ('stopsugar/docs/appstore-assets/_captures/home-en.png', 'home-en', None)],
    'brutal': [('insultme/screenshot/IMG_4526.PNG', 'quote-dark', None), ('insultme/screenshot/IMG_4527.PNG', 'quote-orange', None)]
              + [(os.path.join(SRC, 'brutal', n + '.jpg'), n, None) for n in
                 ('roast-me', 'feed-goal', 'feed-explore', 'my-words', 'profile', 'notifications', 'widget')],
}


def frame(screen, width=880):
    s = screen.convert('RGB')
    s = s.resize((width, int(s.height * width / s.width)), Image.LANCZOS)
    r, b = int(width * 0.11), int(width * 0.025)
    W, H = width + 2 * b, s.height + 2 * b
    out = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    m = Image.new('L', (W, H), 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, W - 1, H - 1), r + b, fill=255)
    out.paste(Image.new('RGBA', (W, H), (12, 12, 14, 255)), (0, 0), m)
    ms = Image.new('L', s.size, 0)
    ImageDraw.Draw(ms).rounded_rectangle((0, 0, s.width - 1, s.height - 1), r, fill=255)
    out.paste(s, (b, b), ms)
    return out


for app, items in SOURCES.items():
    os.makedirs(os.path.join(OUT, app), exist_ok=True)
    for src, name, box in items:
        im = Image.open(os.path.join(HOME, src))
        if box:
            im = im.crop(box)
        frame(im).save(os.path.join(OUT, app, name + '.png'), optimize=True)
        print(app, name)
