"""Test batch generator: motion videos (1080x1920 MP4) and carousels (1080x1350 PNG)."""
import json, math, os, subprocess, sys
from PIL import Image, ImageDraw, ImageFont

F = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fonts')
OUT = sys.argv[1] if len(sys.argv) > 1 else 'out'
W, H, FPS = 1080, 1920, 30
SAFE_TOP, SAFE_BOTTOM = 250, 250

BRANDS = {
    'stopsugar': {
        'bg': (248, 249, 251), 'fg': (17, 24, 39), 'accent': (126, 34, 206), 'sub': (75, 85, 99),
        'hl_bg': (126, 34, 206), 'hl_fg': (255, 255, 255), 'tag': 'STOP SUGAR',
        'display': f'{F}/Poppins_800ExtraBold.ttf',
        'body': f'{F}/Nunito_700Bold.ttf',
    },
    'brutal': {
        'bg': (12, 12, 12), 'fg': (239, 234, 224), 'accent': (255, 61, 23), 'sub': (176, 170, 160),
        'hl_bg': (255, 61, 23), 'hl_fg': (12, 12, 12), 'tag': 'BRUTAL MOTIVATION',
        'display': f'{F}/Anton-Regular.ttf', 'body': f'{F}/Archivo-Bold.ttf',
    },
}


def font(path, size):
    return ImageFont.truetype(path, size)


def wrap(draw, text, fnt, max_w):
    words, lines, cur = text.split(), [], ''
    for w in words:
        t = (cur + ' ' + w).strip()
        if draw.textlength(t, font=fnt) <= max_w:
            cur = t
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def fit_lines(draw, text, path, max_w, max_h, start, minimum=40, spacing=1.12):
    size = start
    while size >= minimum:
        fnt = font(path, size)
        lines = wrap(draw, text, fnt, max_w)
        h = len(lines) * size * spacing
        if h <= max_h and all(draw.textlength(l, font=fnt) <= max_w for l in lines):
            return fnt, lines, size
        size -= 4
    fnt = font(path, minimum)
    return fnt, wrap(draw, text, fnt, max_w), minimum


def draw_block(img, b, text, kind, top, max_h, alpha=1.0, rise=0, width=None):
    """Draws a text block centred in [top, top+max_h]. kind: hook | line | small."""
    d = ImageDraw.Draw(img)
    max_w = width or (img.width - 160)
    if kind == 'hook':
        fnt, lines, size = fit_lines(d, text.upper() if b is BRANDS['brutal'] else text, b['display'], max_w, max_h, 128)
        color = b['fg']
    elif kind == 'small':
        fnt, lines, size = fit_lines(d, text, b['body'], max_w, max_h, 48, 30, 1.3)
        color = b['sub']
    else:
        fnt, lines, size = fit_lines(d, text.upper() if b is BRANDS['brutal'] else text, b['display'], max_w, max_h, 96)
        color = b['fg']
    lh = size * (1.3 if kind == 'small' else 1.12)
    total = len(lines) * lh
    y = top + (max_h - total) / 2 + rise
    layer = Image.new('RGBA', img.size, (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    a = int(255 * max(0, min(1, alpha)))
    for l in lines:
        x = (img.width - ld.textlength(l, font=fnt)) / 2
        ld.text((x, y), l, font=fnt, fill=color + (a,))
        y += lh
    img.alpha_composite(layer)


def tag(img, b, y):
    d = ImageDraw.Draw(img)
    fnt = font(b['body'], 34)
    t = b['tag']
    tw = d.textlength(t, font=fnt)
    x0 = (img.width - tw) / 2 - 24
    d.rectangle([x0, y, x0 + tw + 48, y + 64], fill=b['hl_bg'])
    d.text((x0 + 24, y + 12), t, font=fnt, fill=b['hl_fg'])


def ease(t):
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def video(brand, beats, out):
    """beats: list of (text, seconds, kind). First beat is the hook, visible from frame 0."""
    b = BRANDS[brand]
    total = sum(s for _, s, _ in beats)
    n = int(total * FPS)
    proc = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24',
                             '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-', '-c:v', 'libx264', '-preset', 'veryfast',
                             '-pix_fmt', 'yuv420p', '-crf', '20', '-movflags', '+faststart', out], stdin=subprocess.PIPE)
    starts, acc = [], 0.0
    for _, s, _ in beats:
        starts.append(acc)
        acc += s
    zone_top, zone_h = SAFE_TOP + 120, H - SAFE_TOP - SAFE_BOTTOM - 240
    for i in range(n):
        t = i / FPS
        k = max(j for j, s in enumerate(starts) if s <= t)
        text, dur, kind = beats[k]
        local = t - starts[k]
        img = Image.new('RGBA', (W, H), b['bg'] + (255,))
        d = ImageDraw.Draw(img)
        # progress bar inside the safe zone
        d.rectangle([80, SAFE_TOP + 20, 80 + (W - 160) * (t / total), SAFE_TOP + 32], fill=b['accent'])
        appear = 1.0 if k == 0 else ease(local / 0.25)
        draw_block(img, b, text, 'hook' if k == 0 else kind, zone_top, zone_h, alpha=appear, rise=int((1 - appear) * 40))
        tag(img, b, H - SAFE_BOTTOM - 100)
        proc.stdin.write(img.convert('RGB').tobytes())
    proc.stdin.close()
    proc.wait()
    wav = out + '.wav'
    soundtrack(starts, total, wav)
    tmp = out + '.tmp.mp4'
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', out, '-i', wav, '-c:v', 'copy', '-c:a', 'aac',
                    '-b:a', '128k', '-shortest', '-movflags', '+faststart', tmp], check=True)
    os.replace(tmp, out)
    os.remove(wav)
    # one still per beat for checking
    return [starts[j] + beats[j][1] / 2 for j in range(len(beats))]


# ---------- Sound design: synthesised, so no rights issue ----------
import random, struct, wave
SR = 48000


def _env(n, attack, release):
    out = []
    for i in range(n):
        t = i / SR
        a = min(1.0, t / attack) if attack > 0 else 1.0
        r = max(0.0, 1.0 - max(0.0, t - attack) / release) if release > 0 else 1.0
        out.append(a * r)
    return out


def whoosh(dur=0.38, gain=0.55):
    """Filtered noise that sweeps up then fades: the sound of text sliding in."""
    n = int(dur * SR)
    rnd = random.Random(7)
    lp = 0.0
    env = _env(n, dur * 0.55, dur * 0.45)
    out = []
    for i in range(n):
        alpha = 0.02 + 0.25 * (i / n)  # brighter as it goes
        lp += alpha * (rnd.uniform(-1, 1) - lp)
        out.append(lp * env[i] * gain * 2.2)
    return out


def pop(freq=520, dur=0.09, gain=0.5):
    n = int(dur * SR)
    out, ph = [], 0.0
    for i in range(n):
        f = freq * (1 - 0.45 * i / n)
        ph += 2 * math.pi * f / SR
        out.append(math.sin(ph) * math.exp(-i / (SR * 0.025)) * gain)
    return out


def thump(dur=0.35, gain=0.8):
    """Low hit under the hook, on frame 0."""
    n = int(dur * SR)
    out, ph = [], 0.0
    for i in range(n):
        f = 95 * math.exp(-i / (SR * 0.08)) + 45
        ph += 2 * math.pi * f / SR
        out.append(math.sin(ph) * math.exp(-i / (SR * 0.09)) * gain)
    return out


def soundtrack(starts, total, out_wav):
    n = int(total * SR) + SR // 4
    buf = [0.0] * n

    def add(sig, at):
        o = max(0, int(at * SR))
        for i, v in enumerate(sig):
            if o + i < n:
                buf[o + i] += v

    add(thump(), 0.0)
    for k, s in enumerate(starts[1:], start=1):
        add(whoosh(), max(0.0, s - 0.12))
        add(pop(460 + 40 * (k % 3), gain=0.25), s + 0.05)
    add(pop(880, 0.12, 0.45), starts[-1] + 0.08)
    peak = max(1e-9, max(abs(v) for v in buf))
    scale = 0.6 / peak
    with wave.open(out_wav, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes(b''.join(struct.pack('<h', int(max(-1, min(1, v * scale)) * 32767)) for v in buf))


def carousel(brand, slides, out_dir):
    b = BRANDS[brand]
    os.makedirs(out_dir, exist_ok=True)
    paths = []
    for i, (title, body) in enumerate(slides):
        img = Image.new('RGBA', (1080, 1350), b['bg'] + (255,))
        d = ImageDraw.Draw(img)
        if i == 0:
            draw_block(img, b, title, 'hook', 180, 820)
            if body:
                draw_block(img, b, body, 'small', 1000, 160)
        else:
            d.text((80, 90), f'{i}/{len(slides) - 1}', font=font(b['body'], 40), fill=b['accent'])
            draw_block(img, b, title, 'line', 220, 560)
            if body:
                draw_block(img, b, body, 'small', 800, 300)
        tag(img, b, 1350 - 150)
        p = os.path.join(out_dir, f'{i + 1:02d}.png')
        img.convert('RGB').save(p, optimize=True)
        paths.append(p)
    return paths


if __name__ == '__main__':
    spec = json.load(open(sys.argv[2]))
    for post in spec:
        d = os.path.join(OUT, post['dir'])
        os.makedirs(d, exist_ok=True)
        if post['type'] == 'video':
            mids = video(post['app'], [tuple(x) for x in post['beats']], os.path.join(d, 'video.mp4'))
            for j, m in enumerate(mids):
                subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-ss', f'{m:.2f}', '-i', os.path.join(d, 'video.mp4'),
                                '-frames:v', '1', '-vf', 'scale=360:-1', f'/tmp/check_{post["dir"].replace("/", "_")}_{j}.png'])
            subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-ss', '0', '-i', os.path.join(d, 'video.mp4'),
                            '-frames:v', '1', '-vf', 'scale=540:-1', os.path.join(d, 'poster.jpg')])
        else:
            carousel(post['app'], [tuple(x) for x in post['slides']], d)
        print('ok', post['dir'])
