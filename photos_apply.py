#!/usr/bin/env python3
"""Apply the desk's photo picks to the dataset and the image folder.

    python3 photos_apply.py picks.jsonl [--site uae]

picks.jsonl is what the desk's `photos` collection holds (one JSON object per
line, as db_query saves it): {id: "uae:<slug>", data: {answer: "pick",
candidate: {...}}}. For every pick for this site whose entity has no image
yet, or a different one: fetch the original from its source, write
img/<slug>-1600.jpg and img/<slug>-800.jpg (re-encoded, EXIF stripped), and
set entity.image = {file, author, author_url, licence, licence_url, source,
origin, alt, w, h, picked}. Then run build_photos.py and build_jsonld.py.
A CC BY-SA original is linked from the credit, which is how share-alike is
honoured for a crop. Answers 'none' remove an existing image; 'url' and
'later' are listed for a person and not applied.
"""
import io, json, re, sys, html, datetime, urllib.request
from pathlib import Path
from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parent
SITE = 'uae'
if '--site' in sys.argv:
    SITE = sys.argv[sys.argv.index('--site') + 1]
UA = 'evtol-photo-desk/1.0 (static site build)'


def fetch(url, origin='press'):
    # Commons asks tools to take a standard thumbnail size rather than the original (w.wiki/GHai).
    if origin == 'commons' and '/wikipedia/commons/' in url and '/thumb/' not in url:
        name = url.rsplit('/', 1)[1]
        url = url.replace('/wikipedia/commons/', '/wikipedia/commons/thumb/') + '/1920px-' + name
        if name.lower().endswith(('.svg', '.tif', '.tiff', '.png')):
            url += '.jpg' if name.lower().endswith(('.tif', '.tiff')) else ('.png' if name.lower().endswith('.svg') else '')
    r = urllib.request.Request(url, headers={'User-Agent': UA})
    return urllib.request.urlopen(r, timeout=60).read()


def write_images(slug, data):
    im = Image.open(io.BytesIO(data)); im = ImageOps.exif_transpose(im).convert('RGB')
    out = {}
    for w in (1600, 800):
        c = im.copy(); c.thumbnail((w, 10000))
        p = ROOT / 'img' / f'{slug}-{w}.jpg'; p.parent.mkdir(exist_ok=True)
        c.save(p, 'JPEG', quality=82, optimize=True, progressive=True)  # no exif passed: stripped
        out[w] = c.size
    return out[1600]


def main():
    picks = [json.loads(l) for l in open(sys.argv[1], encoding='utf-8') if l.strip().startswith('{')]
    d = json.loads((ROOT / 'entities.json').read_text(encoding='utf-8'))
    by = {e['slug']: e for e in d['entities']}
    today = datetime.date.today().isoformat(); applied = removed = 0; manual = []
    for row in picks:
        pid = row.get('id') or row.get('doc_id') or ''; data = row.get('data') or row
        if not pid.startswith(SITE + ':'):
            continue
        slug = pid.split(':', 1)[1]; e = by.get(slug)
        if not e:
            print('  no entity for', pid); continue
        a = data.get('answer')
        if a == 'none':
            if e.pop('image', None) is not None:
                removed += 1
        elif a == 'pick':
            cd = data['candidate']
            if cd.get('status') == 'ask' and not data.get('permission'):
                manual.append((pid, 'permission needed', cd.get('page', ''))); continue
            if e.get('image', {}).get('source') == cd['page']:
                continue
            print('  fetch', slug, cd['file'])
            w, h = write_images(slug, fetch(cd['full'], cd.get('origin', 'commons')))
            e['image'] = {'file': f'img/{slug}-1600.jpg', 'w': w, 'h': h,
                          'author': html.unescape(cd.get('author') or 'Unknown author'),
                          'licence': cd['licence'], 'licence_url': cd.get('licence_url') or '',
                          'source': cd['page'], 'origin': cd.get('origin', 'commons'), 'original': cd['full'],
                          'alt': cd.get('desc') or e['name'], 'picked': today}
            applied += 1
        elif a in ('url', 'later'):
            manual.append((pid, a, data.get('url', '')))
    (ROOT / 'entities.json').write_text(json.dumps(d, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    print(f'photos_apply: {applied} applied, {removed} removed')
    for m in manual:
        print('  for a person:', *m)


if __name__ == '__main__':
    main()
