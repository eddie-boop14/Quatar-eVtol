#!/usr/bin/env python3
"""Schematic illustration on every entity page that has no licensed photograph.

Not a rendering and not a photograph: a monoline top-view plate drawn from
the configuration the page itself states (propeller count, seats, lift
layout), labelled as such in the caption, in five locales. The plate id lives
under `illustration.plate` in entities.json; the drawing is parametric
(PLATES below), so every aircraft of one layout looks like one family and the
site never shows an invented photograph. Rotors turn slowly when the reader
allows motion. When `image` is present the plate is removed: the photograph
wins. `check` mode is guard invariant 38. The motion layer (js/evtol-motion.js)
clones a craft plate (`data-craft`) out of the hero and flies it down the
gutter, so the aircraft on the page is always the one the page describes.

    python3 build_illustrations.py          # write
    python3 build_illustrations.py check    # exit 1 if a page disagrees
"""
import json, re, sys, html, math
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SECTION = {'aircraft': 'aircraft', 'operator': 'operators', 'vertiport': 'vertiports',
           'route': 'routes', 'regulator': 'regulators', 'answer': 'explainers'}
LANGS = ('', 'ar', 'fr', 'de', 'zh')
FIG = re.compile(r'[ \t]*<figure class="hero-illo"[^>]*>.*?</figure>\n?', re.S)
HERO_END = re.compile(r'(<section class="hero">.*?)(\n?</section>)', re.S)
CSS_MARK = '/* illo */'
CSS = (CSS_MARK + '.hero-illo{margin:1.5rem 0 0;border-radius:var(--r-lg,14px);overflow:hidden;background:#f4efe3;border:1px solid rgba(10,22,40,.08)}'
       '.hero-illo svg{display:block;width:100%;height:auto;aspect-ratio:2/1;max-height:420px;margin:0 auto}'
       '.hero-illo figcaption{font-family:var(--mono,ui-monospace,monospace);font-size:.72rem;letter-spacing:.02em;color:var(--muted,#5b6472);padding:.55rem .75rem .6rem;border-top:1px solid rgba(10,22,40,.08)}'
       '.hero-illo .rot{transform-box:fill-box;transform-origin:center}'
       '@media(prefers-reduced-motion:no-preference){html.js .hero-illo .rot{animation:illo-spin 3.2s linear infinite}html.js .hero-illo .rot.ccw{animation-direction:reverse}}'
       '@keyframes illo-spin{to{transform:rotate(360deg)}}'
       '@media(max-width:640px){.hero-illo svg{aspect-ratio:16/10}}')

INK = '#0a1628'; ACC = '#c2410c'; PAPER = '#f4efe3'; FAINT = 'rgba(10,22,40,.18)'

# ---------- primitives (top view, y down, canvas 600×300) ----------
def rotor(cx, cy, r, coax=False, ccw=False):
    s = f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{FAINT}" stroke-dasharray="3 4"/>'
    s += f'<g class="rot{" ccw" if ccw else ""}"><rect x="{cx-r}" y="{cy-1.4}" width="{2*r}" height="2.8" rx="1.4" fill="{INK}"/>' \
         f'<rect x="{cx-1.4}" y="{cy-r}" width="2.8" height="{2*r}" rx="1.4" fill="{INK}" opacity=".55"/></g>'
    if coax:
        s += f'<g class="rot ccw" transform="rotate(45 {cx} {cy})"><rect x="{cx-r*.9}" y="{cy-1.2}" width="{1.8*r}" height="2.4" rx="1.2" fill="{INK}" opacity=".5"/></g>'
    s += f'<circle cx="{cx}" cy="{cy}" r="3" fill="{PAPER}" stroke="{INK}" stroke-width="1.6"/>'
    return s

def fuselage(cx, cy, L, W, cabin=True):
    x0, x1 = cx - L/2, cx + L/2
    d = (f'M{x0+L*.08},{cy} C{x0+L*.08},{cy-W*.52} {x0+L*.28},{cy-W/2} {x0+L*.42},{cy-W/2} '
         f'L{x1-L*.1},{cy-W*.22} Q{x1},{cy-W*.12} {x1},{cy} Q{x1},{cy+W*.12} {x1-L*.1},{cy+W*.22} '
         f'L{x0+L*.42},{cy+W/2} C{x0+L*.28},{cy+W/2} {x0+L*.08},{cy+W*.52} {x0+L*.08},{cy} Z')
    s = f'<path d="{d}" fill="{PAPER}" stroke="{INK}" stroke-width="2" stroke-linejoin="round"/>'
    if cabin:
        s += f'<rect x="{x0+L*.2}" y="{cy-W*.28}" width="{L*.22}" height="{W*.56}" rx="{W*.12}" fill="none" stroke="{INK}" stroke-width="1.4" opacity=".7"/>'
    return s

def wing(cx, cy, span, chord, sweep=0, taper=.7):
    hs = span/2; c2 = chord*taper
    d = (f'M{cx-hs},{cy-c2/2+sweep} L{cx-chord*.3},{cy-chord/2} L{cx+chord*.3},{cy-chord/2} L{cx+hs},{cy-c2/2+sweep} '
         f'L{cx+hs},{cy+c2/2+sweep} L{cx+chord*.3},{cy+chord/2} L{cx-chord*.3},{cy+chord/2} L{cx-hs},{cy+c2/2+sweep} Z')
    return f'<path d="{d}" fill="{PAPER}" stroke="{INK}" stroke-width="2" stroke-linejoin="round"/>'

def boom(x, y1, y2, w=5):
    return f'<rect x="{x-w/2}" y="{min(y1,y2)}" width="{w}" height="{abs(y2-y1)}" rx="{w/2}" fill="{PAPER}" stroke="{INK}" stroke-width="1.8"/>'

def vtail(cx, cy, span, h):  # tail plane seen from above
    return wing(cx, cy, span, h*.55, sweep=4, taper=.6)

def duct_row(cx, cy, n, w, h, gap):
    tot = n*w + (n-1)*gap; x = cx - tot/2; s = ''
    for i in range(n):
        s += f'<rect x="{x+i*(w+gap)}" y="{cy-h/2}" width="{w}" height="{h}" rx="{w*.35}" fill="{PAPER}" stroke="{INK}" stroke-width="1.6"/>'
        s += f'<circle cx="{x+i*(w+gap)+w/2}" cy="{cy}" r="{w*.22}" fill="{INK}" opacity=".55"/>'
    return s

def pad(cx, cy, r, letter='V'):
    return (f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{ACC}" stroke-width="3"/>'
            f'<circle cx="{cx}" cy="{cy}" r="{r*.62}" fill="none" stroke="{INK}" stroke-width="1.6" stroke-dasharray="6 5"/>'
            f'<text x="{cx}" y="{cy+r*.26}" text-anchor="middle" font-family="ui-monospace,monospace" font-size="{r*.75}" font-weight="700" fill="{INK}">{letter}</text>')

def dim(x1, x2, y, label):
    return (f'<g class="dim"><g stroke="{ACC}" stroke-width="1.2" fill="none"><line x1="{x1}" y1="{y}" x2="{x2}" y2="{y}"/><line x1="{x1}" y1="{y-6}" x2="{x1}" y2="{y+6}"/><line x1="{x2}" y1="{y-6}" x2="{x2}" y2="{y+6}"/></g>'
            f'<text x="{(x1+x2)/2}" y="{y-8}" text-anchor="middle" font-family="ui-monospace,monospace" font-size="11" letter-spacing=".08em" fill="{ACC}">{html.escape(label)}</text></g>')

# ---------- plates ----------
def plate_tiltprop6():  # 4 wing props + 2 tail props, V-tail (lift+cruise tilt-propeller, 6 props)
    cx, cy = 300, 150; s = wing(cx-30, cy, 440, 70, taper=.75) + fuselage(cx, cy, 330, 60) + vtail(cx+150, cy, 170, 60)
    for x in (cx-220, cx-125, cx+65, cx+160): s += boom(x, cy-45, cy+5)
    for i, x in enumerate((cx-220, cx-125, cx+65, cx+160)): s += rotor(x, cy-42, 42, ccw=i % 2 == 0)
    s += boom(cx+150-72, cy-6, cy+26) + boom(cx+150+72, cy-6, cy+26)
    s += rotor(cx+78, cy+24, 38, ccw=True) + rotor(cx+222, cy+24, 38)
    return s + dim(cx-220, cx+220, 272, '6 TILTING PROPELLERS · 4 ON THE WING, 2 ON THE TAIL')

def plate_tiltprop12():  # 6 booms, 12 props (6 tilt front, 6 lift aft)
    cx, cy = 300, 150; s = wing(cx, cy, 470, 64, taper=.8) + fuselage(cx, cy, 300, 56)
    xs = [cx-205, cx-123, cx-41, cx+41, cx+123, cx+205]
    for x in xs: s += boom(x, cy-70, cy+70)
    for i, x in enumerate(xs): s += rotor(x, cy-68, 36, ccw=i % 2 == 0) + rotor(x, cy+68, 36, ccw=i % 2 == 1)
    return s + dim(cx-235, cx+235, 272, '12 PROPELLERS · 6 TILT FORWARD, 6 LIFT')

def plate_multirotor16():  # 8 arms, coaxial pairs
    cx, cy = 300, 150; s = ''
    for k in range(8):
        a = math.radians(k*45+22.5); x, y = cx+math.cos(a)*118, cy+math.sin(a)*78
        s += f'<line x1="{cx}" y1="{cy}" x2="{x}" y2="{y}" stroke="{INK}" stroke-width="5" stroke-linecap="round"/>'
    for k in range(8):
        a = math.radians(k*45+22.5); x, y = cx+math.cos(a)*118, cy+math.sin(a)*78
        s += rotor(x, y, 30, coax=True, ccw=k % 2 == 0)
    s += f'<ellipse cx="{cx}" cy="{cy}" rx="62" ry="44" fill="{PAPER}" stroke="{INK}" stroke-width="2"/>'
    s += f'<rect x="{cx-30}" y="{cy-22}" width="60" height="44" rx="12" fill="none" stroke="{INK}" stroke-width="1.4" opacity=".7"/>'
    return s + dim(cx-150, cx+150, 272, '16 PROPELLERS · 8 ARMS × 2 COAXIAL')

def plate_multirotor18():  # ring of 18 rotors
    cx, cy = 300, 140; s = f'<ellipse cx="{cx}" cy="{cy-10}" rx="215" ry="92" fill="none" stroke="{INK}" stroke-width="3"/>'
    for k in range(18):
        a = math.radians(k*20); s += f'<line x1="{cx}" y1="{cy}" x2="{cx+math.cos(a)*215}" y2="{cy-10+math.sin(a)*92}" stroke="{INK}" stroke-width="1.2" opacity=".35"/>'
    for k in range(18):
        a = math.radians(k*20); s += rotor(cx+math.cos(a)*215, cy-10+math.sin(a)*92, 22, ccw=k % 2 == 0)
    s += f'<ellipse cx="{cx}" cy="{cy+6}" rx="48" ry="36" fill="{PAPER}" stroke="{INK}" stroke-width="2"/>'
    s += f'<rect x="{cx-22}" y="{cy-12}" width="44" height="36" rx="10" fill="none" stroke="{INK}" stroke-width="1.4" opacity=".7"/>'
    return s + dim(cx-230, cx+230, 272, '18 ROTORS · RING, 2 SEATS')

def plate_ducted():  # canard + main wing with ducted fan rows
    cx, cy = 300, 150; s = wing(cx+40, cy+20, 500, 56, taper=.8) + wing(cx-110, cy-50, 260, 36, taper=.85) + fuselage(cx, cy, 340, 54)
    s += duct_row(cx-115, cy+36, 6, 24, 40, 6) + duct_row(cx+195, cy+36, 6, 24, 40, 6)
    s += duct_row(cx-190, cy-40, 4, 18, 30, 5) + duct_row(cx-30, cy-40, 4, 18, 30, 5)
    return s + dim(cx-210, cx+290, 272, 'DUCTED FANS · CANARD + MAIN WING')

def plate_liftcruise8(pusher=True, label='8 LIFT ROTORS · PUSHER PROPELLER'):
    cx, cy = 300, 150; s = wing(cx, cy, 450, 62, taper=.75) + fuselage(cx, cy, 320, 58)
    xs = [cx-180, cx-100, cx+100, cx+180]
    for x in xs: s += boom(x, cy-72, cy+72)
    for i, x in enumerate(xs): s += rotor(x, cy-70, 34, ccw=i % 2 == 0) + rotor(x, cy+70, 34, ccw=i % 2 == 1)
    if pusher: s += f'<rect x="{cx+158}" y="{cy-28}" width="4" height="56" rx="2" fill="{INK}"/>'
    s += f'<line x1="{cx+120}" y1="{cy-50}" x2="{cx+120}" y2="{cy+50}" stroke="{INK}" stroke-width="2"/>'
    return s + dim(cx-215, cx+215, 272, label)

def plate_liftcruise4():
    cx, cy = 300, 150; s = wing(cx, cy, 500, 60, taper=.7) + fuselage(cx, cy, 300, 56)
    xs = [cx-150, cx+150]
    for x in xs: s += boom(x, cy-70, cy+70)
    for i, x in enumerate(xs): s += rotor(x, cy-68, 40, ccw=i == 0) + rotor(x, cy+68, 40, ccw=i == 1)
    s += f'<rect x="{cx+148}" y="{cy-32}" width="4" height="64" rx="2" fill="{INK}"/>'
    s += f'<line x1="{cx+110}" y1="{cy-52}" x2="{cx+110}" y2="{cy+52}" stroke="{INK}" stroke-width="2"/>'
    return s + dim(cx-250, cx+250, 272, '4 LIFT ROTORS · PUSHER · LONG WING')

def plate_tiltrotor():  # generic tilt-rotor, four nacelles (configuration simplified)
    cx, cy = 300, 150; s = wing(cx-20, cy, 430, 66, taper=.8) + fuselage(cx, cy, 320, 58) + vtail(cx+145, cy, 140, 54)
    xs = [cx-200, cx-100, cx+60, cx+160]
    for x in xs: s += boom(x, cy-40, cy+6)
    for i, x in enumerate(xs): s += rotor(x, cy-40, 44, ccw=i % 2 == 0)
    return s + dim(cx-215, cx+215, 272, 'TILT-ROTOR · SIMPLIFIED')

def plate_wig():  # wing-in-ground seaglider: wide wing, props along leading edge, hull, T-tail
    cx, cy = 300, 150; s = wing(cx, cy, 520, 80, taper=.85) + fuselage(cx, cy, 360, 48, cabin=True)
    s += f'<rect x="{cx+120}" y="{cy-70}" width="8" height="140" rx="4" fill="{PAPER}" stroke="{INK}" stroke-width="2"/>'
    xs = [cx-230+i*(460/7) for i in range(8)]
    for i, x in enumerate(xs): s += rotor(x, cy-46, 24, ccw=i % 2 == 0)
    s += f'<path d="M{cx-160},{cy+40} q40,14 80,0" fill="none" stroke="{INK}" stroke-width="1.6" opacity=".6"/>'
    return s + dim(cx-260, cx+260, 272, 'WING-IN-GROUND-EFFECT · DISTRIBUTED PROPULSION')

def plate_helicopter():
    cx, cy = 300, 150; s = fuselage(cx-20, cy, 260, 64) + f'<rect x="{cx+100}" y="{cy-4}" width="150" height="8" rx="4" fill="{PAPER}" stroke="{INK}" stroke-width="1.8"/>'
    s += f'<circle cx="{cx-20}" cy="{cy}" r="118" fill="none" stroke="{FAINT}" stroke-dasharray="3 4"/>'
    s += f'<g class="rot"><rect x="{cx-138}" y="{cy-2}" width="236" height="4" rx="2" fill="{INK}"/><rect x="{cx-22}" y="{cy-118}" width="4" height="236" rx="2" fill="{INK}" opacity=".55"/></g>'
    s += f'<circle cx="{cx-20}" cy="{cy}" r="5" fill="{PAPER}" stroke="{INK}" stroke-width="1.6"/>' + rotor(cx+250, cy, 22, ccw=True)
    return s + dim(cx-170, cx+130, 272, 'HELICOPTER · MAIN + TAIL ROTOR')

def plate_vertiport():
    s = pad(210, 150, 78, 'V') + f'<rect x="312" y="96" width="200" height="108" rx="10" fill="{PAPER}" stroke="{INK}" stroke-width="2"/>'
    for i in range(3): s += f'<rect x="{332+i*62}" y="118" width="40" height="64" rx="6" fill="none" stroke="{INK}" stroke-width="1.4" opacity=".6"/>'
    s += f'<path d="M100,150 h30 M60,150 h20" stroke="{ACC}" stroke-width="2"/><path d="M210,60 v-20 M210,240 v20" stroke="{ACC}" stroke-width="2"/>'
    s += f'<text x="412" y="232" text-anchor="middle" font-family="ui-monospace,monospace" font-size="11" letter-spacing=".1em" fill="{INK}" opacity=".6">TERMINAL · CHARGING</text>'
    return s + dim(132, 288, 272, 'FATO · TOUCHDOWN AREA')

def plate_route(a='A', b='B'):
    s = pad(90, 190, 42, a) + pad(510, 110, 42, b)
    s += f'<path d="M132,180 Q300,20 468,112" fill="none" stroke="{INK}" stroke-width="2" stroke-dasharray="8 7"/>'
    s += f'<g transform="translate(300,78) rotate(12) scale(.42)"><rect x="-70" y="-6" width="140" height="12" rx="6" fill="{PAPER}" stroke="{INK}" stroke-width="3"/><rect x="-16" y="-40" width="32" height="80" rx="12" fill="{PAPER}" stroke="{INK}" stroke-width="3"/></g>'
    return s + dim(90, 510, 272, 'POINT TO POINT · CORRIDOR')

def plate_airspace():
    s = ''
    for r in (40, 90, 140): s += f'<circle cx="300" cy="150" r="{r}" fill="none" stroke="{INK}" stroke-width="1.2" opacity="{.75-r/300}"/>'
    s += f'<path d="M60,150 H540 M300,20 V280" stroke="{FAINT}" stroke-width="1"/>'
    s += f'<path d="M140,232 L300,150 L470,98" fill="none" stroke="{ACC}" stroke-width="2.4" stroke-dasharray="10 6"/>'
    s += pad(140, 232, 20, '') + pad(470, 98, 20, '')
    s += f'<rect x="216" y="196" width="168" height="34" rx="6" fill="{PAPER}" stroke="{INK}" stroke-width="1.6"/><text x="300" y="218" text-anchor="middle" font-family="ui-monospace,monospace" font-size="11" letter-spacing=".12em" fill="{INK}">CONTROLLED AIRSPACE</text>'
    return s + dim(140, 470, 272, 'CORRIDOR · AUTHORISATION')

def plate_generic():
    return plate_liftcruise8(label='LIFT + CRUISE · SCHEMATIC')

PLATES = {'tiltprop-6': plate_tiltprop6, 'tiltprop-12': plate_tiltprop12, 'multirotor-16': plate_multirotor16, 'multirotor-18': plate_multirotor18,
          'ducted': plate_ducted, 'lift-cruise-8': plate_liftcruise8, 'lift-cruise-4': plate_liftcruise4, 'tiltrotor': plate_tiltrotor,
          'wig': plate_wig, 'helicopter': plate_helicopter, 'vertiport': plate_vertiport, 'route': plate_route, 'airspace': plate_airspace, 'generic': plate_generic}

CAP = {  # {what} = the configuration the page states; kept short
    'en': 'Illustration · schematic of {what} as stated on this page · not to scale, not a photograph',
    'fr': 'Illustration · schéma de {what} tel qu’indiqué sur cette page · sans échelle, pas une photographie',
    'de': 'Illustration · Schema von {what} wie auf dieser Seite angegeben · nicht maßstäblich, kein Foto',
    'ar': 'رسم توضيحي · مخطط لـ{what} كما هو مذكور في هذه الصفحة · ليس بمقياس رسم وليس صورة فوتوغرافية',
    'zh': '示意图 · 依本页所述的{what}绘制 · 非按比例，非照片',
}
WHAT = {
    'aircraft': {'en': 'the aircraft layout', 'fr': 'la configuration de l’appareil', 'de': 'der Luftfahrzeug-Konfiguration', 'ar': 'تكوين الطائرة', 'zh': '飞行器布局'},
    'vertiport': {'en': 'a vertiport layout', 'fr': 'l’agencement d’un vertiport', 'de': 'einer Vertiport-Anlage', 'ar': 'تخطيط مهبط عمودي', 'zh': '垂直起降场布局'},
    'route': {'en': 'the route', 'fr': 'la liaison', 'de': 'der Strecke', 'ar': 'المسار', 'zh': '航线'},
    'airspace': {'en': 'an authorised corridor', 'fr': 'd’un corridor autorisé', 'de': 'eines genehmigten Korridors', 'ar': 'ممر مصرح به', 'zh': '获批空域走廊'},
}
KIND = {'vertiport': 'vertiport', 'route': 'route', 'airspace': 'airspace'}
PLACES = set(KIND)  # plates that are places, not craft: the motion layer does not fly them


def svg(plate, title, lang):
    body = PLATES[plate]()
    rtl = ' style="direction:ltr"'  # the drawing itself never mirrors
    return (f'<svg viewBox="0 0 600 300" role="img" aria-label="{html.escape(title)}" xmlns="http://www.w3.org/2000/svg"{rtl}>'
            f'<rect class="paper" width="600" height="300" fill="{PAPER}"/>'
            f'<g class="grid" stroke="{FAINT}" stroke-width="1">' + ''.join(f'<line x1="{x}" y1="0" x2="{x}" y2="300"/>' for x in range(60, 600, 60)) +
            ''.join(f'<line x1="0" y1="{y}" x2="600" y2="{y}"/>' for y in range(60, 300, 60)) + '</g>' + body + '</svg>')


def figure(e, lang):
    plate = e['illustration']['plate']
    what = WHAT[KIND.get(plate, 'aircraft')][lang]
    cap = CAP[lang].format(what=what)
    craft = '' if plate in PLACES else ' data-craft="1"'
    return f'\n  <figure class="hero-illo" data-plate="{plate}"{craft}>{svg(plate, cap, lang)}<figcaption>{cap}</figcaption></figure>'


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
    if e.get('illustration') and not e.get('image'):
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
        il = e.get('illustration')
        if il and il.get('plate') not in PLATES:
            print(f'  ILLO {e["slug"]}: unknown plate {il.get("plate")}'); bad += 1; continue
        for lang, p in pages_of(e):
            h = p.read_text(encoding='utf-8'); h2 = render(h, e, lang)
            if h2 == h:
                same += 1
            elif check:
                bad += 1; print(f'  ILLO {p.relative_to(ROOT)}: page illustration differs from dataset')
            else:
                p.write_text(h2, encoding='utf-8'); changed += 1
    if check:
        print('illustrations check: ' + ('every page shows exactly the plate its dataset entry names, or its photograph' if not bad else f'{bad} problem(s)'))
        sys.exit(1 if bad else 0)
    print(f'illustrations: {changed} page(s) written, {same} already current' + (f', {bad} problem(s)' if bad else ''))
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == 'plates':  # contact sheet for review
        out = ['<!doctype html><meta charset=utf-8><body style="background:#fff;display:grid;grid-template-columns:repeat(3,1fr);gap:12px;padding:12px;font:12px monospace">']
        for k in PLATES: out.append(f'<div><div>{k}</div>{svg(k, k, "en")}</div>')
        Path(sys.argv[2]).write_text(''.join(out)); print('sheet written')
    else:
        main(check=len(sys.argv) > 1 and sys.argv[1] == 'check')
