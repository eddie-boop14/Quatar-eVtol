#!/usr/bin/env python3
"""One credited photograph per entity page, from the dataset, in every locale.

A photograph is a fact like any other: it has an author, a licence and a
source page, all stored under `image` in entities.json and picked by a person
on the desk (photos_apply.py writes the pick). This builder renders the
figure under the hero lead on the entity's page in en/fr/de/ar/zh, with the
credit line the licence requires, and removes the figure from any page whose
entity has no `image`. Pages never carry a photograph the dataset does not
name: guard #37 checks that.

    python3 build_photos.py          # write
    python3 build_photos.py check    # exit 1 if any page disagrees

Image files live in img/<slug>-1600.jpg and img/<slug>-800.jpg (written by
photos_apply.py from the original, EXIF stripped). Nothing is hot-linked.
"""
import json, re, sys, html
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SECTION = {'aircraft': 'aircraft', 'operator': 'operators', 'vertiport': 'vertiports',
           'route': 'routes', 'regulator': 'regulators', 'answer': 'explainers'}
LANGS = ('', 'ar', 'fr', 'de', 'zh')
LABEL = {'en': 'Photo', 'fr': 'Photo', 'de': 'Foto', 'ar': 'صورة', 'zh': '图片'}
VIA = {'en': 'via', 'fr': 'via', 'de': 'über', 'ar': 'عبر', 'zh': '来源'}
FIG = re.compile(r'[ \t]*<figure class="hero-photo"[^>]*>.*?</figure>\n?', re.S)
HERO_END = re.compile(r'(<section class="hero">.*?)(\n?</section>)', re.S)
CSS_MARK = '/* photo */'
CSS = (CSS_MARK + '.hero-photo{margin:1.5rem 0 0;border-radius:var(--r-lg,14px);overflow:hidden;background:#e9e2d2}'
       '.hero-photo img{width:100%;height:auto;display:block;aspect-ratio:21/9;object-fit:cover}'
       '.hero-credit{font-family:var(--mono,ui-monospace,monospace);font-size:.72rem;letter-spacing:.02em;color:var(--muted,#5b6472);'
       'padding:.55rem .75rem .6rem;background:#f4efe3}.hero-credit a{color:inherit;text-decoration:underline;text-underline-offset:2px}'
       '@media(max-width:640px){.hero-photo img{aspect-ratio:16/10}}')


def esc(s):
    return html.escape(s or '', quote=True)


def figure(e, lang):
    im = e['image']
    alt = (im.get('alt_i18n') or {}).get(lang) or im.get('alt') or e['name']
    src = im['file']  # e.g. img/slug-1600.jpg
    small = src.replace('-1600.', '-800.')
    author = esc(im.get('author') or '')
    lic = esc(im.get('licence') or '')
    lic_url = im.get('licence_url')
    src_url = im.get('source')
    parts = [f'{LABEL[lang]}: ' + (f'<a href="{esc(im["author_url"])}" target="_blank" rel="noopener">{author}</a>' if im.get('author_url') else author)]
    if src_url:
        host = re.sub(r'^https?://(www\.)?', '', src_url).split('/')[0]
        parts.append(f'{VIA[lang]} <a href="{esc(src_url)}" target="_blank" rel="noopener">{esc(host)}</a>')
    parts.append(f'<a href="{esc(lic_url)}" target="_blank" rel="license noopener">{lic}</a>' if lic_url else lic)
    w, h = im.get('w', 1600), im.get('h', 686)
    return (f'\n  <figure class="hero-photo" data-source="{esc(im.get("source_id",""))}">'
            f'<img src="/{src}" srcset="/{small} 800w, /{src} 1600w" sizes="(max-width: 900px) 100vw, 860px" '
            f'width="{w}" height="{h}" alt="{esc(alt)}" loading="eager" fetchpriority="high" decoding="async">'
            f'<figcaption class="hero-credit">{" · ".join(parts)}</figcaption></figure>')


def pages_of(e):
    sec = SECTION.get(e['entity_type'])
    if not sec:
        return
    for L in LANGS:
        p = (ROOT / L / sec if L else ROOT / sec) / f'{e["slug"]}.html'
        if p.exists():
            yield L or 'en', p


def render(h, e, lang):
    h2 = FIG.sub('', h)
    if e.get('image'):
        m = HERO_END.search(h2)
        if not m:
            raise SystemExit(f'no hero section: {e["slug"]} {lang}')
        h2 = h2[:m.start()] + m.group(1) + figure(e, lang) + m.group(2) + h2[m.end():]
        if CSS_MARK not in h2:
            h2 = h2.replace('</style>', CSS + '\n</style>', 1)
    return h2


def main(check=False):
    d = json.loads((ROOT / 'entities.json').read_text(encoding='utf-8'))
    changed = same = bad = 0
    for e in d['entities']:
        im = e.get('image')
        if im:
            for k in ('file', 'author', 'licence', 'source'):
                if not im.get(k):
                    print(f'  PHOTO {e["slug"]}: image without {k}'); bad += 1
            if not (ROOT / im['file']).exists() or not (ROOT / im['file'].replace('-1600.', '-800.')).exists():
                print(f'  PHOTO {e["slug"]}: {im["file"]} (or its 800px twin) missing'); bad += 1
        for lang, p in pages_of(e):
            h = p.read_text(encoding='utf-8')
            h2 = render(h, e, lang)
            if h2 == h:
                same += 1
            elif check:
                bad += 1; print(f'  PHOTO {p.relative_to(ROOT)}: page figure differs from dataset')
            else:
                p.write_text(h2, encoding='utf-8'); changed += 1
    if check:
        print('photos check: ' + ('every entity page shows exactly the photograph its dataset entry names' if not bad else f'{bad} problem(s)'))
        sys.exit(1 if bad else 0)
    print(f'photos: {changed} page(s) written, {same} already current' + (f', {bad} problem(s)' if bad else ''))
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main(check=len(sys.argv) > 1 and sys.argv[1] == 'check')
