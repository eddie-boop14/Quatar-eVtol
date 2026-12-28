#!/usr/bin/env python3
"""Wire the scroll-flight motion layer (js/evtol-motion.js) into every page.

One deferred script tag before </body>, data attributes carry the site palette.
The craft flies over the content (gutter route, never across text, pointer-events none).
The script does nothing under prefers-reduced-motion and without JS; content is
never hidden by it (no loader, no heading drops). Idempotent: re-running
replaces the tag so palette or option changes propagate to all pages.
"""
import pathlib, re, sys, collections

ROOT = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else '.')
CATS = {'aircraft', 'operators', 'vertiports', 'routes', 'regulators', 'explainers'}
def tag(f):
    # Entity and explainer pages read in a centred ~860px column: fly in the
    # gutter beside it. Hubs, the homepage and data pages use the 1280px grid:
    # declare that width, so the aircraft only appears on screens wide enough
    # to leave a real margin and never crosses cards.
    content = 860 if (set(f.parts) & CATS and f.name != 'index.html') else 1300
    return ('<script src="/js/evtol-motion.js" defer data-flight '
            f'data-route="gutter" data-content="{content}" data-minwidth="1100" '
            'data-body="#0a1628" data-accent="#c2410c" '
            'data-rotor="rgba(10,22,40,.22)" data-halo="#f4efe3"></script>')
OLD = re.compile(r'<script src="/js/evtol-motion\.js"[^>]*></script>\n?')

st = collections.Counter()
for f in sorted(ROOT.rglob('*.html')):
    if '.git' in f.parts:
        continue
    s = orig = f.read_text(encoding='utf-8')
    if '.reveal.in{' not in s:          # 404 and bare pages: no motion
        st['skipped'] += 1
        continue
    s = OLD.sub('', s)
    assert '</body>' in s, f
    s = s.replace('</body>', tag(f.relative_to(ROOT)) + '\n</body>', 1)
    st['wired'] += 1
    if s != orig:
        f.write_text(s, encoding='utf-8'); st['changed'] += 1
print('motion: ' + ' · '.join(f'{k} {v}' for k, v in sorted(st.items())))
