"""HyperFrames renderer for the weekly "hero" video (test started 2026-11-30).

usage: python3 tools/hf.py <out_dir> <spec.json> [filter]

Same spec format as gen.py, for entries with "renderer": "hyperframes" (StressLess only for now):
  {"dir", "app": "stressless", "type": "video", "renderer": "hyperframes",
   "beats": [[text, seconds, "line"|"breathe", label?], ...], "stress": [from, to]?}
  - "line": text appears word by word.
  - "breathe": a breathing ring grows over the first half of the beat and shrinks over the second
    (text like "Breathe in…||…and out"; the part after || shows in the second half).
Text markup as gen.py: *word* = italic accent, "title||subtitle".

The video is written as an HTML composition (sky, sun, drifting clouds, rain, Sora, kinetic text)
and rendered by the HyperFrames CLI (headless Chrome + FFmpeg, local, no credits).
Sound = gen.py's synthesised effects (no rights issue). Output: <dir>/video.mp4 + poster.jpg,
previews in /tmp/check_*.png, the project in <dir>/../_hf/<name>/ (deleted unless HF_KEEP=1).
Needs Node >= 22.19, FFmpeg, Chrome. CLI pinned below.
"""
import html, json, os, random, re, shutil, subprocess, sys

HF = ['npx', '-y', 'hyperframes@0.10.0']
HERE = os.path.dirname(os.path.abspath(__file__))
sys.argv, _argv = sys.argv[:1] + ['/tmp/_unused'], sys.argv
import gen  # noqa: E402  (reuses SKIES, sora_img, soundtrack, stress_range)
sys.argv = _argv

W, H, SAFE = gen.W, gen.H, gen.SAFE


def rgb(c):
    return '#%02x%02x%02x' % tuple(int(v) for v in c)


def sky_css(stress):
    p = (min(10, max(1, stress)) - 1) / 9 * 4
    k = min(3, int(p))
    t = p - k
    top, mid, low = [gen.lerpc(gen.SKIES[k][j], gen.SKIES[k + 1][j], t) for j in range(3)]
    return f'linear-gradient(180deg, {rgb(top)} 0%, {rgb(mid)} 55%, {rgb(low)} 100%)'


def clamp(x):
    return max(0.0, min(1.0, x))


def words_html(text, cls):
    out = []
    for i, w in enumerate(text.split()):
        acc = w.startswith('*') and w.rstrip('.,!?…:;').endswith('*')
        w2 = html.escape(w.replace('*', ''))
        out.append(f'<span class="w{" acc" if acc else ""}">{w2}</span>')
    return f'<div class="{cls}">' + ' '.join(out) + '</div>'


def build(post, proj):
    beats = post['beats']
    n = len(beats)
    durs = [float(b[1]) for b in beats]
    starts = [sum(durs[:k]) for k in range(n)]
    total = round(sum(durs), 3)
    sts = gen.stress_range(post, n)
    os.makedirs(os.path.join(proj, 'assets', 'fonts'), exist_ok=True)
    for f in ('BricolageGrotesque_800ExtraBold.ttf', 'BricolageGrotesque_700Bold.ttf',
              'Literata_500Medium.ttf', 'Literata_500Medium_Italic.ttf'):
        shutil.copy(os.path.join(HERE, 'fonts', f), os.path.join(proj, 'assets', 'fonts', f))
    # Sora, pre-composed per beat (expression + cloud size follow the stress)
    for k in range(n):
        gen.sora_img(gen.sl_expr(sts[k], k, n), sts[k], 470).save(os.path.join(proj, 'assets', f'sora{k}.png'))
    shutil.copy(os.path.join(HERE, 'vendor', 'gsap.min.js'), os.path.join(proj, 'assets', 'gsap.min.js'))
    gen.soundtrack(starts, total, os.path.join(proj, 'assets', 'sfx.wav'), soft=True)

    rnd = random.Random(11)
    clouds = []
    for c in range(10):
        cw, ch = rnd.uniform(420, 760), rnd.uniform(150, 260)
        x, y = rnd.uniform(-250, W - 250), rnd.uniform(120, 1050)
        clouds.append((c, x, y, cw, ch, rnd.choice([-1, 1]) * rnd.uniform(60, 160)))
    rain = ''.join(f'<line x1="{x:.0f}" y1="{y:.0f}" x2="{x - l * .22:.0f}" y2="{y + l:.0f}" stroke-opacity="{a:.2f}"/>'
                   for x, y, l, a in ((rnd.uniform(-60, W + 60), rnd.uniform(0, H), rnd.uniform(60, 130), rnd.uniform(.16, .36))
                                      for _ in range(150)))

    el = []
    for k in range(n):
        el.append(f'<div id="sky{k}" class="sky" style="background:{sky_css(sts[k])};opacity:{1 if k == 0 else 0}"></div>')
    el.append('<div id="sun"></div>')
    for c, x, y, cw, ch, _ in clouds:
        el.append(f'<div id="cl{c}" class="cloud" data-layout-ignore style="left:{x:.0f}px;top:{y:.0f}px;width:{cw:.0f}px;height:{ch:.0f}px"></div>')
    el.append('<div id="storm"></div>')
    el.append(f'<div id="rainwrap" data-layout-ignore><svg id="rain" width="{W}" height="{2 * H}" viewBox="0 0 {W} {2 * H}">'
              f'<g stroke="#e1ebfa" stroke-width="3" stroke-linecap="round">{rain}<g transform="translate(0,{H})">{rain}</g></g></svg></div>')
    el.append('<div id="ring" data-layout-ignore></div>')
    el.append('<div id="sora" data-layout-ignore>' + ''.join(
        f'<img id="sora{k}" src="assets/sora{k}.png" style="opacity:{1 if k == 0 else 0}">' for k in range(n)) + '</div>')
    el.append('<div id="brand">StressLess</div><div id="bar"></div>')
    for k, b in enumerate(beats):
        title, sub = (b[0].split('||', 1) + [''])[:2]
        label = b[3] if len(b) > 3 else ''
        dark = sts[k] < 6.5
        inner = ''
        if label:
            inner += f'<div class="pill">{html.escape(label)}</div>'
        inner += words_html(title, 'title' + (' hook' if k == 0 else ''))
        if sub:
            inner += words_html(sub, 'sub')
        end = durs[k] - (0.02 if k == n - 1 else 0)
        el.append(f'<div id="b{k}" class="clip beat {"dark" if dark else "light"}" data-start="{starts[k]:.3f}" '
                  f'data-duration="{end:.3f}" data-track-index="1">{inner}</div>')
    el.append(f'<audio id="sfx" class="clip" src="assets/sfx.wav" data-start="0" data-duration="{total}" '
              f'data-track-index="3" data-volume="1"></audio>')

    js = [f'const tl = gsap.timeline({{ paused: true }});', f'const T = {total};']
    js.append(f'tl.fromTo("#bar", {{scaleX: 0}}, {{scaleX: 1, duration: T, ease: "none"}}, 0);')
    for c, x, y, cw, ch, dx in clouds:
        js.append(f'tl.fromTo("#cl{c}", {{x: 0}}, {{x: {dx:.0f}, duration: T, ease: "none"}}, 0);')
    js.append(f'tl.fromTo("#rain", {{y: -{H}}}, {{y: 0, duration: 0.8, ease: "none", repeat: {int(total / 0.8) + 1}}}, 0);')
    js.append(f'tl.fromTo("#sora", {{scale: 1}}, {{scale: 1.025, duration: 2.5, ease: "sine.inOut", yoyo: true, repeat: {int(total / 2.5) + 1}}}, 0);')

    ring_seen = []

    def look(s):
        return dict(sun=clamp((4.5 - s) / 2.5), rain=clamp((s - 6.5) / 2.5), storm=clamp((s - 4) / 6) * .55,
                    cloud=0.35 + 0.5 * clamp((s - 2) / 8))
    L0 = look(sts[0])
    for sel, key in (('#sun', 'sun'), ('#rainwrap', 'rain'), ('#storm', 'storm'), ('.cloud', 'cloud')):
        js.append(f'tl.fromTo("{sel}", {{opacity: {L0[key]:.2f}}}, {{opacity: {L0[key]:.2f}, duration: 0.01}}, 0);')
    for k in range(1, n):
        s, L = starts[k], look(sts[k])
        js.append(f'tl.fromTo("#sky{k}", {{opacity: 0}}, {{opacity: 1, duration: 0.9, ease: "sine.inOut"}}, {s:.3f});')
        js.append(f'tl.fromTo("#sora{k}", {{opacity: 0}}, {{opacity: 1, duration: 0.5, ease: "sine.inOut"}}, {s:.3f});')
        js.append(f'tl.to("#sora{k - 1}", {{opacity: 0, duration: 0.5, ease: "sine.inOut"}}, {s:.3f});')
        for sel, key in (('#sun', 'sun'), ('#rainwrap', 'rain'), ('#storm', 'storm'), ('.cloud', 'cloud')):
            js.append(f'tl.to("{sel}", {{opacity: {L[key]:.2f}, duration: 0.9, ease: "sine.inOut"}}, {s:.3f});')
    for k, b in enumerate(beats):
        s, d = starts[k], durs[k]
        kind = b[2] if len(b) > 2 else 'line'
        title, sub = (b[0].split('||', 1) + [''])[:2]
        has_sub, has_pill = bool(sub), len(b) > 3 and bool(b[3])
        if k == 0:  # the hook is readable on frame 0
            js.append(f'tl.fromTo("#b0 .title", {{scale: 1.03}}, {{scale: 1, duration: 0.7, ease: "power3.out"}}, 0);')
            if has_sub: js.append(f'tl.fromTo("#b0 .sub .w", {{opacity: 0, y: 30}}, {{opacity: 1, y: 0, duration: 0.4, stagger: 0.06, ease: "power3.out"}}, 0.5);')
        else:
            if has_pill: js.append(f'tl.fromTo("#b{k} .pill", {{opacity: 0, y: 20}}, {{opacity: 1, y: 0, duration: 0.3, ease: "power2.out"}}, {s:.3f});')
            js.append(f'tl.fromTo("#b{k} .title .w", {{opacity: 0, y: 46, filter: "blur(8px)"}}, {{opacity: 1, y: 0, filter: "blur(0px)", '
                      f'duration: 0.42, stagger: 0.07, ease: "power3.out"}}, {s + 0.12:.3f});')
            if kind != 'breathe' and has_sub:
                js.append(f'tl.fromTo("#b{k} .sub .w", {{opacity: 0, y: 30}}, {{opacity: 1, y: 0, duration: 0.4, stagger: 0.05, ease: "power3.out"}}, {s + 0.55:.3f});')
        if kind == 'breathe':
            half = d / 2
            ir = ', immediateRender: false' if ring_seen else ''
            ring_seen.append(k)
            js.append(f'tl.fromTo("#ring", {{opacity: 0, scale: 0.55}}, {{opacity: 1, scale: 1.08{ir}, duration: {half - 0.1:.2f}, ease: "sine.inOut"}}, {s:.3f});')
            js.append(f'tl.to("#ring", {{scale: 0.55, opacity: 0, duration: {half - 0.1:.2f}, ease: "sine.inOut"}}, {s + half:.3f});')
            if has_sub: js.append(f'tl.fromTo("#b{k} .sub .w", {{opacity: 0, y: 30}}, {{opacity: 1, y: 0, duration: 0.4, stagger: 0.05, ease: "power3.out"}}, {s + half:.3f});')
        if k < n - 1:
            js.append(f'tl.to("#b{k} > *", {{opacity: 0, y: -24, duration: 0.22, ease: "power2.in"}}, {s + d - 0.26:.3f});')
    for k in range(n):
        js.append(f'tl.set("#brand", {{color: "{"#14233a" if sts[k] < 6.5 else "#ffffff"}"}}, {starts[k]:.3f});')
    js.append('window.__timelines["main"] = tl;')

    page = f'''<!doctype html>
<html><head><meta charset="utf-8">
<script src="assets/gsap.min.js"></script>
<style>
@font-face {{ font-family: "Bricolage Grotesque"; src: url("assets/fonts/BricolageGrotesque_800ExtraBold.ttf"); font-weight: 800; }}
@font-face {{ font-family: "Bricolage Grotesque"; src: url("assets/fonts/BricolageGrotesque_700Bold.ttf"); font-weight: 700; }}
@font-face {{ font-family: "Literata"; src: url("assets/fonts/Literata_500Medium.ttf"); font-weight: 500; }}
@font-face {{ font-family: "Literata"; src: url("assets/fonts/Literata_500Medium_Italic.ttf"); font-weight: 500; font-style: italic; }}
#root {{ position: relative; width: {W}px; height: {H}px; overflow: hidden; }}
.sky {{ position: absolute; inset: 0; }}
#sun {{ position: absolute; opacity: 0; inset: 0; background: radial-gradient(circle at 78% 16%, rgba(255,242,200,.85) 0, rgba(255,242,200,.35) 14%, rgba(255,242,200,0) 34%); }}
.cloud {{ position: absolute; border-radius: 50%; background: radial-gradient(ellipse at center, rgba(255,255,255,.95) 0, rgba(255,255,255,.6) 45%, rgba(255,255,255,0) 72%); filter: blur(18px); }}
#storm {{ position: absolute; opacity: 0; inset: 0; background: linear-gradient(180deg, rgba(30,34,52,.9) 0%, rgba(30,34,52,.25) 60%, rgba(30,34,52,0) 100%); }}
#rainwrap {{ position: absolute; opacity: 0; inset: 0; overflow: hidden; }}
#rain {{ position: absolute; left: 0; top: 0; }}
#ring {{ position: absolute; left: 190px; top: 940px; width: 700px; height: 700px; border-radius: 50%;
        border: 6px solid rgba(255,255,255,.75); box-shadow: 0 0 60px rgba(255,255,255,.35), inset 0 0 60px rgba(255,255,255,.25); opacity: 0; }}
#sora {{ position: absolute; left: {(W - 470) // 2}px; top: {H - SAFE - 90 - 524}px; width: 470px; height: 524px; transform-origin: 50% 100%; }}
#sora img {{ position: absolute; left: 0; bottom: 0; width: 470px; }}
#brand {{ position: absolute; left: 130px; top: {SAFE + 48}px; font: 700 40px "Bricolage Grotesque"; color: #14233a; }}
#bar {{ position: absolute; left: 60px; top: {SAFE - 22}px; width: {W - 120}px; height: 8px; border-radius: 4px; background: #fff; transform-origin: 0 50%; }}
.beat {{ position: absolute; left: 140px; right: 190px; top: {SAFE + 150}px; height: 560px; display: flex; flex-direction: column;
         align-items: center; justify-content: center; gap: 30px; text-align: center; }}
.beat .w {{ display: inline-block; }}
.title {{ font: 800 86px/1.06 "Bricolage Grotesque"; letter-spacing: -1px; }}
.title.hook {{ font-size: 100px; }}
.sub {{ font: 500 46px/1.3 "Literata"; }}
.acc {{ font-family: "Literata"; font-style: italic; font-weight: 500; }}
.pill {{ font: 700 30px "Bricolage Grotesque"; padding: 10px 28px; border-radius: 40px; }}
.dark {{ color: #14233a; }} .dark .sub {{ color: #2e4260; }}
.dark .pill {{ background: rgba(20,35,58,.1); border: 2px solid rgba(20,35,58,.25); }}
.light {{ color: #fff; text-shadow: 0 2px 24px rgba(10,14,30,.45); }} .light .sub {{ color: #eef2f8; }}
.light .pill {{ background: rgba(255,255,255,.22); border: 2px solid rgba(255,255,255,.5); }}
</style></head>
<body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{total}" data-width="{W}" data-height="{H}">
{chr(10).join(el)}
</div>
<script>
{chr(10).join(js)}
</script>
</body></html>
'''
    with open(os.path.join(proj, 'index.html'), 'w') as f:
        f.write(page)
    return starts, durs, total


def render(post, out_dir):
    d = os.path.join(out_dir, post['dir'])
    os.makedirs(d, exist_ok=True)
    proj = os.path.join(out_dir, '_hf', post['dir'].replace('/', '_'))
    shutil.rmtree(proj, ignore_errors=True)
    os.makedirs(proj)
    starts, durs, total = build(post, proj)
    env = dict(os.environ, HYPERFRAMES_TELEMETRY='0', DO_NOT_TRACK='1')
    chk = subprocess.run(HF + ['check', '--json'], cwd=proj, env=env, capture_output=True, text=True)
    with open(os.path.join(proj, 'check.json'), 'w') as f:
        f.write(chk.stdout)
    raw = os.path.join(proj, 'raw.mp4')
    subprocess.run(HF + ['render', '--quality', 'delivery', '-o', raw], cwd=proj, env=env, check=True)
    out = os.path.join(d, 'video.mp4')  # same encoding as gen.py (size, phone playback)
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', raw, '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20',
                    '-pix_fmt', 'yuv420p', '-af', 'loudnorm=I=-14:TP=-1.5:LRA=11', '-ar', '48000', '-c:a', 'aac', '-b:a', '128k', '-movflags', '+faststart', out], check=True)
    safe = post['dir'].replace('/', '_')
    for j in range(len(durs)):
        m = starts[j] + durs[j] * (0.75 if j else 0.0)
        subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-ss', f'{m:.2f}', '-i', out, '-frames:v', '1',
                        '-vf', 'scale=360:-1', f'/tmp/check_{safe}_{j}.png'])
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-ss', '0', '-i', out, '-frames:v', '1', '-vf', 'scale=540:-1',
                    os.path.join(d, 'poster.jpg')])
    if not os.environ.get('HF_KEEP'):
        shutil.rmtree(proj, ignore_errors=True)
        try:
            os.rmdir(os.path.join(out_dir, '_hf'))
        except OSError:
            pass
    print('ok', post['dir'], f'{total:.1f}s')


if __name__ == '__main__':
    out_dir, spec = sys.argv[1], json.load(open(sys.argv[2]))
    only = sys.argv[3] if len(sys.argv) > 3 else None
    for post in spec:
        if post.get('renderer') == 'hyperframes' and (not only or only in post['dir']):
            render(post, out_dir)
