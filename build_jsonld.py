#!/usr/bin/env python3
"""Article node in every entity page's JSON-LD graph, from the dataset.

Search engines read datePublished / dateModified from structured data far
more reliably than from prose. Those two dates already live in entities.json
(published, last_verified) and in the footer stamp; this puts the same two
values, plus author, publisher, language, the page's entity and its cited
sources, into an Article node with @id <canonical>#article. Idempotent: an
existing node with that @id is replaced. Guard #35 checks every page agrees
with the dataset.
"""
import json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SECTION = {'aircraft': 'aircraft', 'operator': 'operators', 'vertiport': 'vertiports',
           'route': 'routes', 'regulator': 'regulators', 'answer': 'explainers'}
LANGS = ('', 'ar', 'fr', 'de', 'zh')
LD = re.compile(r'(<script type="application/ld\+json">)(.*?)(</script>)', re.S)
TITLE = re.compile(r'<title>(.*?)</title>', re.S)
CANON = re.compile(r'<link (?:rel="canonical" href="([^"]+)"|href="([^"]+)" rel="canonical")')
AUTHOR = {'@type': 'Organization', 'name': 'Edmaster & Claudius', 'url': 'https://officiallink.org/'}


def site(h):
    m = re.search(r'"@type":\s*"WebSite".*?"name":\s*"([^"]+)"', h, re.S)
    return m.group(1) if m else 'Qatar eVTOL'


def pages_of(e):
    sec = SECTION.get(e['entity_type'])
    if not sec:
        return
    for L in LANGS:
        p = (ROOT / L / sec if L else ROOT / sec) / f'{e["slug"]}.html'
        if p.exists():
            yield L or 'en', p


def node(e, lang, url, title, sitename, origin):
    n = {
        '@type': 'Article', '@id': url + '#article',
        'headline': title, 'url': url, 'mainEntityOfPage': url, 'inLanguage': lang,
        'datePublished': e['published'], 'dateModified': e['last_verified'],
        'author': AUTHOR,
        'publisher': {'@type': 'Organization', 'name': sitename, 'url': origin + '/',
                      'logo': {'@type': 'ImageObject', 'url': origin + '/apple-touch-icon.png'}},
        'isPartOf': {'@id': origin + '/#website'},
        'isAccessibleForFree': True,
        'citation': [{'@type': 'CreativeWork', 'name': s['name'], 'url': s['url']} for s in e.get('sources', []) if s.get('url')],
    }
    im = e.get('image')
    if im:  # the credited photograph on the page, with its author and licence
        n['image'] = {'@type': 'ImageObject', 'url': origin + '/' + im['file'], 'width': im.get('w'), 'height': im.get('h'),
                      'creditText': im.get('author'), 'license': im.get('licence_url') or im.get('licence'),
                      'acquireLicensePage': im.get('source'), 'creator': {'@type': 'Person', 'name': im.get('author')}}
    return n


def build(check=False):
    d = json.loads((ROOT / 'entities.json').read_text(encoding='utf-8'))
    changed = same = bad = 0
    for e in d['entities']:
        if e['entity_type'] not in SECTION:
            continue
        for lang, p in pages_of(e):
            h = p.read_text(encoding='utf-8')
            m = LD.search(h); c = CANON.search(h); t = TITLE.search(h)
            if not (m and c and t):
                print(f'JSONLD FAIL: {p.relative_to(ROOT)}: missing ld+json, canonical or title'); bad += 1; continue
            j = json.loads(m.group(2))
            if '@graph' not in j:
                print(f'JSONLD FAIL: {p.relative_to(ROOT)}: no @graph'); bad += 1; continue
            url = c.group(1) or c.group(2); origin = url.split('/', 3)[0] + '//' + url.split('/', 3)[2]
            want = node(e, lang, url, re.sub(r'\s+', ' ', t.group(1)).strip(), site(m.group(2)), origin)
            ent = next((g['@id'] for g in j['@graph'] if str(g.get('@id', '')).endswith('#entity')), None)
            if ent:
                want['about'] = {'@id': ent}
            have = next((g for g in j['@graph'] if g.get('@id') == want['@id']), None)
            if check:
                if have != want:
                    print(f'JSONLD FAIL: {p.relative_to(ROOT)}: Article node missing or stale '
                          f'(page {have and have.get("dateModified")!r}, data {e["last_verified"]!r})'); bad += 1
                continue
            if have == want:
                same += 1; continue
            j['@graph'] = [g for g in j['@graph'] if g.get('@id') != want['@id']] + [want]
            out = h[:m.start()] + m.group(1) + '\n' + json.dumps(j, ensure_ascii=False, indent=2) + '\n' + m.group(3) + h[m.end():]
            p.write_text(out, encoding='utf-8'); changed += 1
    if check:
        print('jsonld check: ' + ('every entity page carries an Article node whose dates equal the dataset' if not bad else f'{bad} failure(s) — run build_jsonld.py'))
        return 1 if bad else 0
    print(f'jsonld: Article node written on {changed} page(s), {same} already current' + (f', {bad} skipped' if bad else ''))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(build(check=len(sys.argv) > 1 and sys.argv[1] == 'check'))
