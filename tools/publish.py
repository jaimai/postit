"""Publish a batch to the GitHub Pages site (branch gh-pages) of jaimai/postit.

usage: python3 tools/publish.py <batch_media_dir> <batch_posts.json>

- batch_media_dir: folder holding media/<app>/<post-dir>/... for the new batch
- batch_posts.json: array of posts (same shape as the site's posts.json)

It fetches the live site, adds the new posts (replacing any with the same id),
drops posts whose suggested day is more than KEEP_DAYS old and their media,
copies site/index.html from main, and force-pushes ONE fresh commit on an
orphan gh-pages branch, so old videos never pile up in git history.
"""
import datetime as dt, json, os, shutil, subprocess, sys, tempfile

KEEP_DAYS = 21
REPO = 'https://github.com/jaimai/postit'
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def run(*a, cwd=None, check=True):
    return subprocess.run(a, cwd=cwd, check=check, capture_output=True, text=True)


def main(media_dir, batch_json):
    new = json.load(open(batch_json))
    # Permanent record on main (text only, a few KB): every post ever made stays referenced
    # in content/archive/ even after its media leaves the site. The caller commits it.
    arch = os.path.join(ROOT, 'content', 'archive')
    os.makedirs(arch, exist_ok=True)
    for batch in sorted({p.get('batch', dt.date.today().isoformat()) for p in new}):
        path = os.path.join(arch, batch + '.json')
        old = json.load(open(path)) if os.path.exists(path) else []
        keep = [p for p in old if p['id'] not in {q['id'] for q in new}]
        json.dump(keep + [p for p in new if p.get('batch', batch) == batch], open(path, 'w'), ensure_ascii=False, indent=1)
    work = tempfile.mkdtemp(prefix='postit-')
    live = os.path.join(work, 'live')
    got = run('git', 'clone', '--depth', '1', '-b', 'gh-pages', REPO, live, check=False).returncode == 0
    site = os.path.join(work, 'site')
    os.makedirs(site)
    posts = []
    if got and os.path.exists(os.path.join(live, 'posts.json')):
        posts = json.load(open(os.path.join(live, 'posts.json')))
        if os.path.isdir(os.path.join(live, 'media')):
            shutil.copytree(os.path.join(live, 'media'), os.path.join(site, 'media'))
    ids = {p['id'] for p in new}
    posts = [p for p in posts if p['id'] not in ids] + new
    cutoff = (dt.date.today() - dt.timedelta(days=KEEP_DAYS)).isoformat()
    kept, dropped = [], []
    for p in posts:
        (kept if p.get('day', '9999') >= cutoff else dropped).append(p)
    for p in dropped:
        for f in p.get('media', []) + ([p['poster']] if p.get('poster') else []):
            d = os.path.dirname(os.path.join(site, f))
            if os.path.isdir(d):
                shutil.rmtree(d, ignore_errors=True)
    # new batch media on top
    src_media = os.path.join(media_dir, 'media') if os.path.isdir(os.path.join(media_dir, 'media')) else media_dir
    shutil.copytree(src_media, os.path.join(site, 'media'), dirs_exist_ok=True)
    # every referenced file must exist
    missing = [f for p in kept for f in p.get('media', []) + ([p['poster']] if p.get('poster') else [])
               if not os.path.exists(os.path.join(site, f))]
    if missing:
        sys.exit('missing files, nothing published: ' + ', '.join(missing[:10]))
    kept.sort(key=lambda p: (p.get('day', ''), p['app'], p['id']))
    json.dump(kept, open(os.path.join(site, 'posts.json'), 'w'), ensure_ascii=False, indent=0)
    shutil.copy(os.path.join(ROOT, 'site', 'index.html'), site)
    open(os.path.join(site, '.nojekyll'), 'w').close()
    run('git', 'init', '-q', '-b', 'gh-pages', cwd=site)
    run('git', 'remote', 'add', 'origin', REPO, cwd=site)
    run('git', 'add', '-A', cwd=site)
    run('git', '-c', 'user.name=Claude', '-c', 'user.email=noreply@anthropic.com', 'commit', '-q', '-m',
        f'Contenu au {dt.date.today().isoformat()} : {len(kept)} posts', cwd=site)
    r = run('git', 'push', '-f', 'origin', 'gh-pages', cwd=site, check=False)
    if r.returncode != 0:
        sys.exit('push failed: ' + r.stderr[-500:])
    size = sum(os.path.getsize(os.path.join(dp, f)) for dp, _, fs in os.walk(os.path.join(site, 'media')) for f in fs)
    print(json.dumps({'published': len(kept), 'added': len(new), 'dropped': len(dropped), 'media_mb': round(size / 1e6, 1),
                      'url': 'https://jaimai.github.io/postit/'}))


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
