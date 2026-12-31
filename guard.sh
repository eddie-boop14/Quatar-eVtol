#!/usr/bin/env bash
# ---------------------------------------------------------------------------
# guard.sh — build-time invariants for qatarevtol.com
#
# Every check below exists because it already broke once. The comment on each
# says what it cost. This runs as the Netlify build command and in CI on every
# push and pull request; a non-zero exit blocks the deploy.
#
# Rule for adding to this file: only assertions that are deterministic and that
# encode a regression we actually suffered. Lighthouse scores are NOT in here —
# they fluctuate run to run and a flaky gate is worse than no gate. Scores are
# tracked separately, out of the deploy path.
# ---------------------------------------------------------------------------
set -uo pipefail

LIVE_HOST="qatarevtol.com"
DEAD_HOSTS="evtolquatar.com evtolqatar.com"
MIN_PAGES=95

fail=0
say(){ echo "GUARD FAIL: $1"; fail=1; }
pages(){ find . -name '*.html' -not -path './.git/*' -not -name 'google*'; }

# 1 ── Fonts stay self-hosted. Remote Google Fonts = three cross-origin hops
#      on the critical path; cost ~1s of FCP and 9 performance points.
if grep -rqE 'fonts\.(googleapis|gstatic)\.com' --include='*.html' . ; then
  say "remote Google Fonts reference reintroduced"
  grep -rlE 'fonts\.(googleapis|gstatic)\.com' --include='*.html' . | head -5
fi

# 2 ── font-display must be optional. swap reflows the hero: CLS 0.198.
if grep -rqE 'font-display: *swap' --include='*.html' . ; then
  say "font-display:swap found — must be optional (swap caused CLS 0.198)"
  grep -rlE 'font-display: *swap' --include='*.html' . | head -5
fi

# 3 ── The self-hosted font files must exist and be non-trivial.
for f in fonts/newsreader-wght-normal.woff2 \
         fonts/newsreader-wght-italic.woff2 \
         fonts/jetbrains-mono-wght-normal.woff2; do
  [ -s "$f" ] || say "missing or empty font: $f"
done

# 4 ── Every page declares the faces. A normalising HTML pass once stripped the
#      declaration from 77 of 97 pages while index.html still looked fine.
missing=0
for f in $(pages); do grep -q '@font-face' "$f" || { missing=$((missing+1)); }; done
[ "$missing" -eq 0 ] || say "$missing page(s) missing @font-face"

# 5 ── Same failure mode, other half: the preload hint.
missing=0
for f in $(pages); do grep -q 'rel="preload"' "$f" || { missing=$((missing+1)); }; done
[ "$missing" -eq 0 ] || say "$missing page(s) missing the font preload hint"

# 6 ── Resource hints belong in <head>. In <body> they are parsed too late to
#      do anything, which is a silent performance loss, not an error.
#      (tags are split onto their own lines first — these pages are minified,
#      so a line-oriented scan would see </head> and the stray hint as one line
#      and miss it entirely. That bug shipped in the first version of this file.)
late=0
for f in $(pages); do
  tr '>' '\n' < "$f" \
    | awk '/\/head/{h=1;next} h&&/rel="preload"|rel="preconnect"|rel="dns-prefetch"/{x=1;exit} END{exit !x}' \
    && { late=$((late+1)); }
done
[ "$late" -eq 0 ] || say "$late page(s) have a resource hint after </head>"

# 7 ── Dead domains. The original launch shipped 1,916 references to a domain
#      that was never registered. Zero tolerance.
for d in $DEAD_HOSTS; do
  if grep -rqF "$d" --include='*.html' --include='*.xml' --include='*.txt' . ; then
    say "dead domain '$d' reintroduced"
    grep -rlF "$d" --include='*.html' --include='*.xml' --include='*.txt' . | head -5
  fi
done

# 8 ── Every canonical and every sitemap URL points at the live host.
bad=$(grep -rhoE '<link rel="canonical" href="https://[^/"]+' --include='*.html' . \
      | sed 's|.*https://||' | sort -u | grep -v "^${LIVE_HOST}$" || true)
[ -z "$bad" ] || say "canonical points at wrong host(s): $bad"
bad=$(grep -ohE 'https://[^/<]+' sitemap.xml 2>/dev/null \
      | sed 's|https://||' | sort -u | grep -v "^${LIVE_HOST}$" || true)
[ -z "$bad" ] || say "sitemap references wrong host(s): $bad"

# 9 ── Page-count floor. Catches a partial build or an accidental mass delete
#      before it reaches production, which no per-file check can see.
n=$(find . -name '*.html' -not -path './.git/*' | wc -l)
[ "$n" -ge "$MIN_PAGES" ] || say "only $n HTML pages, expected at least $MIN_PAGES"

# 10 ── Measured contrast tokens. Reverting any of these fails WCAG AA and
#       drops Accessibility off 100. Checked on every page that has the ticker,
#       not just index.html — the regression that started this was on a subpage.
for f in $(grep -rl 'ticker-item' --include='*.html' . ); do
  grep -q 'ticker-item{flex-shrink:0;background' "$f" || say "$f: ticker-item lost its opaque background"
  grep -q '#e44c0e'        "$f" || say "$f: --signal-on-dark #e44c0e missing (was 3.50:1 on --ink)"
  grep -q '254,251,243,.48' "$f" || say "$f: .ticker-type alpha below .48 (was 4.37:1)"
done

# 11 ── Translated trees keep their language declaration. Agent passes have
#       twice overwritten a localised page with its English source.
for L in fr de ar; do
  [ -d "$L" ] || continue
  n=$(find "$L" -name '*.html' | wc -l)
  m=$(grep -rlE "<html[^>]*lang=\"$L\"" "$L" --include='*.html' | wc -l)
  [ "$n" -eq "$m" ] || say "$L/: $((n-m)) page(s) not declaring lang=\"$L\""
done
if [ -d zh ]; then
  n=$(find zh -name '*.html' | wc -l)
  m=$(grep -rlE '<html[^>]*lang="zh' zh --include='*.html' | wc -l)
  [ "$n" -eq "$m" ] || say "zh/: $((n-m)) page(s) not declaring a zh lang"
fi
if [ -d ar ]; then
  n=$(find ar -name '*.html' | wc -l)
  m=$(grep -rl 'dir="rtl"' ar --include='*.html' | wc -l)
  [ "$n" -eq "$m" ] || say "ar/: $((n-m)) page(s) missing dir=\"rtl\""
fi

# 13 ── The status filter must be able to reach every card. The homepage JS
#       compares dataset.status to the selected <option value>; when the data
#       drifted into two spellings of one status, 18 of 51 UAE cards and 9 of
#       20 Qatar cards became unreachable by any selection, and two dropdown
#       options matched nothing at all. Pure set comparison, no dependencies.
for f in $(grep -rl 'id="f-status"' --include='*.html' . ); do
  # only the status <select>, not the type/country ones sharing the filter bar
  opts=$(tr '<' '\n' < "$f" \
         | awk '/select .*id="f-status"/{i=1;next} i&&/^\/select/{exit} i' \
         | grep -oE 'value="[^"]+"' | sed 's/value="//;s/"//' | sort -u)
  cards=$(grep -oE 'data-status="[^"]+"' "$f" | sed 's/.*="//;s/"//' | sort -u)
  orphan=$(comm -13 <(echo "$opts") <(echo "$cards"))
  dead=$(comm -23 <(echo "$opts") <(echo "$cards"))
  [ -z "$orphan" ] || say "$f: card status with no filter option: $(echo $orphan)"
  [ -z "$dead" ]   || say "$f: filter option matching no card: $(echo $dead)"
done

# 14 ── A status badge must render a human label, never the raw token. Eight
#       cards on each homepage showed 'trial-only' in five languages instead of
#       Trial-only / Essais seulement / Nur Tests / تجريبي فقط / 仅试运行.
raw=$(grep -rhoE 'class="(hub-)?card-status">[a-z][a-z_-]*<' --include='*.html' . | sort -u)
[ -z "$raw" ] || say "raw status slug rendered as a label: $(echo $raw | tr -d '<')"

# 15 ── Every indexable page declares a canonical that points at ITSELF, and no
#       two pages claim the same one. A canonical pointing somewhere else is a
#       request to de-index the page, so a copy-paste here deletes a page from
#       search silently -- nothing breaks, traffic just never arrives.
#       404.html is excluded: it must NOT have a canonical, and must say noindex.
LIVE="https://${LIVE_HOST}"
canon_tmp=$(mktemp)
for f in $(pages); do
  rel="${f#./}"
  [ "$rel" = "404.html" ] && continue
  case "$rel" in
    index.html)   want="$LIVE/" ;;
    */index.html) want="$LIVE/${rel%index.html}" ;;
    *)            want="$LIVE/$rel" ;;
  esac
  got=$(grep -o '<link[^>]*rel="canonical"[^>]*>' "$f" | head -1 | grep -o 'href="[^"]*"' | sed 's/href="//;s/"//')
  if [ -z "$got" ]; then
    say "$rel: no canonical"
  elif [ "$got" != "$want" ]; then
    say "$rel: canonical is $got, should be $want"
  else
    echo "$got" >> "$canon_tmp"
  fi
  grep -qF "<loc>$want</loc>" sitemap.xml || say "$rel: not in sitemap.xml"
done
dupes=$(sort "$canon_tmp" | uniq -d)
[ -z "$dupes" ] || say "canonical URL claimed by more than one page: $(echo $dupes)"
rm -f "$canon_tmp"

# 16 ── The 404 page must be uncrawlable and unlisted, or it competes with real
#       pages in the index.
if [ -f 404.html ]; then
  grep -q 'noindex' 404.html || say "404.html is missing noindex"
  grep -q '<link[^>]*rel="canonical"' 404.html && say "404.html must not declare a canonical"
  grep -qF "<loc>${LIVE}/404.html</loc>" sitemap.xml && say "404.html must not be in sitemap.xml"
fi

# 17 ── The dataset is a product now, not a build artifact. Google Dataset
#       Search is a separate index from web search and it is the surface this
#       site can actually win on today, so the exports and the markup that
#       declares them are load-bearing.
for f in data.html entities.json entities.csv feed.xml; do
  [ -s "$f" ] || say "missing or empty dataset artifact: $f"
done
if [ -s data.html ]; then
  grep -q '"@type": "Dataset"'                      data.html || say "data.html: schema.org/Dataset markup gone"
  grep -q 'creativecommons.org/licenses/by/4.0'     data.html || say "data.html: CC BY licence declaration gone (attribution IS the citation mechanism)"
  grep -q '"@type": "DataDownload"'                 data.html || say "data.html: no DataDownload distribution declared"
fi

# 18 ── The exports must be regenerated, not stale. A CSV that disagrees with
#       entities.json is worse than no CSV: it is a wrong answer served with
#       confidence.
if [ -s entities.csv ] && [ -s entities.json ]; then
  j=$(grep -c '"slug":' entities.json)
  c=$(( $(wc -l < entities.csv) - 1 ))
  [ "$j" -eq "$c" ] || say "entities.csv has $c rows but entities.json has $j entities — re-run build_data.py"
fi

# 19 ── A citable source needs something to cite. One source once shipped typed
#       'primary' with url: null -- an editorial note counted toward the
#       primary-source tally the whole site's credibility rests on.
badurl=$(grep -n '"url":' entities.json | grep -v '"url": "https\?://' || true)
if [ -n "$badurl" ]; then
  say "entities.json source(s) with a non-citable url (null, empty or not http):"
  echo "$badurl" | head -5
fi

# 20 ── Feed autodiscovery on every page, or the feed is unfindable.
missing=0
for f in $(pages); do grep -q 'application/atom+xml' "$f" || missing=$((missing+1)); done
[ "$missing" -eq 0 ] || say "$missing page(s) missing the Atom feed autodiscovery link"

# 21 ── The reverse of 15. Invariant 15 proves every page is listed; nothing
#       proved every listed URL exists. data.html shipped with a copy-pasted
#       hreflang block advertising /ar/, /de/, /fr/ and /zh/ translations that
#       were never written — four sitemap-declared 404s handed straight to
#       Googlebot, on a domain whose entire problem is index trust.
missing=0
for u in $(grep -ohE 'https://'"$LIVE_HOST"'/[^"<]*' sitemap.xml | sort -u); do
  rel="${u#https://$LIVE_HOST/}"
  case "$rel" in ''|*/) rel="${rel}index.html" ;; esac
  [ -f "$rel" ] || { say "sitemap.xml lists $u but $rel does not exist"; missing=$((missing+1)); }
done
[ "$missing" -eq 0 ] || say "$missing sitemap URL(s) point at nothing"

# 22 ── Every in-page link must actually go somewhere. A source list once
#       rendered <a href="internal"> and <a href=""> for notes that had no URL
#       to cite: five live 404s per language plus a self-link, and Search
#       Console reported the 404 while all 21 invariants passed.
badhref=$(for f in $(pages); do grep -oE 'href="[^"]*"' "$f"; done \
  | sed 's/^href="//; s/"$//' | sed 's/^$/<empty>/' | sort -u \
  | grep -vE '^(https?://|/|#|mailto:|tel:|data:)' \
  | grep -vE '^[A-Za-z0-9._~-]+\.(html|xml|json|csv|txt|png|svg|ico|woff2)$' || true)
if [ -n "$badhref" ]; then
  say "link(s) with no valid target: $(echo $badhref | tr '\n' ' ')"
fi

# 23 ── One page, one URL. Netlify serves every page at BOTH /foo and /foo.html
#       with a 200. Search Console showed Google indexing the extensionless
#       form and earning impressions on it -- 75% of Qatar's page impressions
#       landed on URLs the page's own canonical disowns. _redirects collapses
#       them; it must stay complete or the split silently returns.
if [ ! -s _redirects ]; then
  say "_redirects missing or empty — run build_redirects.py"
else
  want=$(find . -name '*.html' -not -path './.git/*' ! -name 'index.html' ! -name '404.html' | wc -l)
  # page rules end where the hand-listed "# Retired URLs" block begins
  got=$(awk '/^# Retired URLs/{exit} !/^#/ && NF' _redirects | wc -l)
  [ "$want" -eq "$got" ] || say "_redirects has $got rules but $want pages need one — run build_redirects.py"
  bad=0; shadow=0
  while read -r from to code; do
    case "$to" in *:splat) [ -d ".${to%/:splat}" ] || { say "_redirects target dir does not exist: $to"; bad=$((bad+1)); } ;;
      *) [ -f ".${to}" ] || { say "_redirects target does not exist: $to"; bad=$((bad+1)); } ;; esac
    [ "$code" = "301!" ] || { say "_redirects rule not a forced 301: $from $code"; bad=$((bad+1)); }
    [ -f ".${from}/index.html" ] && { say "_redirects rule shadows a directory index: $from"; shadow=$((shadow+1)); }
  done < <(awk '!/^#/ && NF' _redirects)
  dup=$(awk '!/^#/ && NF{print $1}' _redirects | sort | uniq -d)
  [ -z "$dup" ] || say "_redirects has duplicate source path(s): $(echo $dup | head -c 120)"
fi

# 24 ── Content is visible by default; JS opts into hiding it. .reveal{opacity:0}
#       with JS adding .in meant every reveal block was invisible to anything
#       that does not execute JavaScript -- including the nine AI crawlers
#       robots.txt invites by name, most of which do not. The hiding rule must
#       stay scoped to html.js, and the class must be set from an inline head
#       script gated on IntersectionObserver, so the animation only ever arms
#       when it can actually run. 404.html is exempt: it self-reveals with a
#       pure CSS animation and needs no JS at all.
for f in $(pages); do
  [ "${f#./}" = "404.html" ] && continue
  grep -q '\.reveal\.in{' "$f" || continue          # page has no JS-driven reveal
  a=$(grep -o '\.reveal{opacity:0' "$f" | wc -l)
  b=$(grep -o 'html\.js \.reveal{opacity:0' "$f" | wc -l)
  [ "$a" -eq "$b" ] || say "$f: .reveal{opacity:0} not scoped to html.js — hidden without JS"
  grep -q "classList.add('js')" "$f" \
    || say "$f: missing the html.js opt-in script"
  grep -q "'IntersectionObserver' in window" "$f" \
    || say "$f: html.js opt-in not gated on IntersectionObserver"
done

# 12 ── The machine-readable surface. This is the whole point of the site.
for f in llms.txt llms-full.txt robots.txt sitemap.xml; do
  [ -s "$f" ] || say "missing $f"
done

# 24 ── The status a reader sees in the fact grid must be the status in the
#       dataset. The 2026-08-22 sweep found the DXB vertiport's Status row
#       still saying "technical completion" in five locales a month after
#       certification — hand-synced prose drifts; the stamped enum cannot.
if command -v python3 >/dev/null 2>&1 && [ -f build_atoms.py ]; then
  python3 build_atoms.py check || say "fact-grid status drift (see ATOMS FAIL lines above)"
fi

# 25 ── Every canonical page carries a social card. build_og.py once stripped
#       og:title from all 30 hub pages on every second run (its own marker
#       block fooled the "already has OG tags" test) and nothing noticed for
#       five weeks of live traffic.
miss=0
for f in $(grep -rl 'rel="canonical"' --include='*.html' . 2>/dev/null | grep -v '^./.git/'); do
  grep -q 'property="og:title"' "$f" && grep -q 'property="og:image"' "$f" || { miss=$((miss+1)); [ $miss -le 3 ] && echo "  no og:title/og:image: $f"; }
done
[ "$miss" -eq 0 ] || say "$miss canonical page(s) missing og:title or og:image — run build_og.py"


# 26 ── Search snippets. Bing Webmaster (Oct 2026) flagged 15 pages sharing one
#       meta description — the ar/fr/de/zh copies of entity pages all carried
#       the English text — plus short hub descriptions and a 73-char title.
#       build_meta.py fixes all three; this keeps them fixed. Also: the
#       IndexNow key indexnow.py submits with must be served from the root.
command -v python3 >/dev/null 2>&1 && python3 - <<'PY' || say "search-snippet hygiene (see SNIPPET lines above) — run build_meta.py"
import html, pathlib, re, sys
bad = 0; seen = {}
for p in sorted(pathlib.Path(".").rglob("*.html")):
    if p.parts[0] in (".git", "og", "netlify"): continue
    h = p.read_text(encoding="utf-8")
    if 'rel="canonical"' not in h: continue
    t = re.search(r"<title>([^<]+)</title>", h)
    if t and len(html.unescape(t.group(1)).strip()) > 70:
        bad += 1; print(f"  SNIPPET title > 70 chars: {p}")
    m = re.search(r'<meta\b[^>]*\bname="description"[^>]*>', h)
    c = re.search(r'content="([^"]*)"', m.group(0)) if m else None
    if not c or not c.group(1).strip():
        bad += 1; print(f"  SNIPPET no meta description: {p}"); continue
    seen.setdefault(c.group(1), []).append(str(p))
for d, ps in seen.items():
    if len(ps) > 1:
        bad += 1; print(f"  SNIPPET {len(ps)} pages share one description: {ps[:3]}")
sys.exit(1 if bad else 0)
PY
key=$(sed -n 's/^KEY = "\([0-9a-f]*\)"$/\1/p' indexnow.py 2>/dev/null)
if [ -z "$key" ] || [ "$(cat "$key.txt" 2>/dev/null)" != "$key" ]; then
  say "IndexNow key file $key.txt missing or wrong — indexnow.py submissions would be rejected"
fi

# 27 ── One publisher, said the same way everywhere. Every footer carries the
#       imprint (signature, legal notice, officiallink.org sister line) and the
#       legal notice it links to exists. build_data.py / build_changes.py
#       rewrite their pages from templates, so a forgotten build_legal.py run
#       would quietly drop it.
[ -s legal.html ] || say "legal.html missing — run build_legal.py"
noimp=0
for f in $(grep -rl 'rel="canonical"' --include='*.html' . 2>/dev/null | grep -v '^./.git/'); do
  grep -q '</footer>' "$f" || continue
  grep -q '<!-- imprint -->' "$f" || { noimp=$((noimp+1)); [ $noimp -le 3 ] && echo "  no imprint: $f"; }
done
[ "$noimp" -eq 0 ] || say "$noimp page(s) missing the publisher imprint — run build_legal.py"

# 28 ── Navigation stays on this site. The homepage ticker and the "More ..."
#       cards had been copied from the sister site and pointed at it (Nov 2026:
#       Qatar's homepage listed five UAE pages). The sister band above the
#       footer is the one deliberate cross-link. build_nav.py keeps this clean.
cross=$(grep -rhoE 'class="(sibling-card reveal|ticker-item)" href="https?://(www\.)?(evtolemirates|qatarevtol)\.com' --include='*.html' . 2>/dev/null | wc -l)
[ "$cross" -eq 0 ] || say "$cross ticker/'More' link(s) point at the sister site — run build_nav.py"

# 29 ── Every internal link resolves. feed.xml built entity URLs as type + "s"
#       (/aircrafts/, /answers/) and changes.html did the same: Search Console
#       reported the 404s in Nov 2026 while invariant 22 passed, because it only
#       looked at relative hrefs. This follows root-relative hrefs in every page
#       and every own-host link in the feeds and the sitemap to a real file.
command -v python3 >/dev/null 2>&1 && python3 - "$LIVE_HOST" <<'PY' || say "internal link(s) to missing files (see DEAD lines above)"
import pathlib, re, sys
host = sys.argv[1] if len(sys.argv) > 1 else ""
root = pathlib.Path(".")
ALLOW = {"/mcp"}
def exists(path):
    path = path.split("#")[0].split("?")[0]
    if not path or path in ALLOW:
        return True
    f = root / path.lstrip("/")
    if path.endswith("/"):
        return (f / "index.html").exists() or f.is_dir()
    return f.exists()
dead = set()
for p in root.rglob("*.html"):
    if p.parts[0] in (".git", "og", "netlify"):
        continue
    for u in re.findall(r'href="(/[^/"][^"]*|/)"', p.read_text(encoding="utf-8")):
        if not exists(u):
            dead.add((u, str(p)))
for name in ("feed.xml", "changes.xml", "sitemap.xml"):
    f = root / name
    if host and f.exists():
        for u in re.findall(r'https://' + re.escape(host) + r'(/[^"<\s]*)', f.read_text(encoding="utf-8")):
            if not exists(u):
                dead.add((u, name))
for u, where in sorted(dead)[:8]:
    print(f"  DEAD {u}  (in {where})")
sys.exit(1 if dead else 0)
PY

# 30 ── No off-screen positioning hacks. The skip link was hidden with
#       left:-9999px: harmless in LTR, but on the Arabic (RTL) pages it made
#       the document 11,099px wide — blank screenshots, sideways scroll on
#       phones (Nov 2026). Hide with a transform instead.
offs=$(grep -rlE '(left|right): ?-9999px' --include='*.html' . 2>/dev/null | grep -v '^./.git/' | wc -l)
[ "$offs" -eq 0 ] || say "$offs page(s) position something at -9999px (breaks RTL layout)"

# 31 ── The date a reader sees is the date in the dataset. Every entity page's
#       footer said "Last verified" May–July 2026 while entities.json (and the
#       API, CSV, feeds and OG cards built from it) said October: sweeps moved
#       the data, nothing moved the one line a human visitor reads, and a
#       current site looked six months stale (Nov 2026). Same check holds
#       entities.json's own "generated" stamp to the data it describes — it sat
#       at May while the file carried October dates.
if command -v python3 >/dev/null 2>&1 && [ -f build_stamps.py ]; then
  python3 build_stamps.py check || say "page footer dates drifted from entities.json (see STAMPS FAIL lines above) — run build_stamps.py"
fi

# 32 ── A citation must land on its source. "[skyports-2026-07-07]" — the GCAA
#       certification of DXB Vertiport, the most important fact on the UAE
#       site — linked to #src-skyports-2026-07-07 on ten pages whose source
#       list had no such entry: the cite was added in a sweep, the list was
#       not (Nov 2026). Invariant 22 passed because "#…" is a valid href
#       shape. Every in-page anchor must resolve to an id on the same page.
command -v python3 >/dev/null 2>&1 && python3 - <<'PY' || say "in-page link(s) to a missing anchor (see ANCHOR lines above)"
import pathlib, re, sys
bad = 0
for p in sorted(pathlib.Path(".").rglob("*.html")):
    if p.parts[0] in (".git", "og", "netlify"):
        continue
    h = p.read_text(encoding="utf-8")
    ids = set(re.findall(r'\bid="([^"]+)"', h))
    for a in sorted(set(re.findall(r'href="#([^"]+)"', h)) - ids):
        bad += 1
        if bad <= 8:
            print(f"  ANCHOR #{a} has no target in {p}")
sys.exit(1 if bad else 0)
PY

# 33 ── A page's source list is the dataset's source list, in every locale.
#       Sources added to English pages between August and November 2026
#       (Joby's Q3 letter, the GCAA's October visits, the RAK agreement,
#       Qatar's Law No. 10) never reached fr/de/ar/zh: nine entities, four
#       locales, a French reader of the Joby page saw a source list three
#       months behind the English one. Invariants 31 and 32 could not see it
#       because each locale page was internally consistent. The ids under
#       <ol class="src-list"> on every locale of an entity page must equal
#       the ids in entities.json for that entity — no more, no fewer.
command -v python3 >/dev/null 2>&1 && python3 - <<'PY' || say "page source lists drifted from entities.json (see SOURCES lines above)"
import glob, json, os, re, sys
bad = 0
for e in json.load(open("entities.json", encoding="utf-8"))["entities"]:
    want = sorted(s["id"] for s in e.get("sources", []))
    pages = [p for p in glob.glob(f"*/{e['slug']}.html") if p.split("/")[0] not in ("fr", "de", "ar", "zh")]
    if len(pages) != 1:
        continue
    for loc in ("", "fr/", "de/", "ar/", "zh/"):
        p = loc + pages[0]
        if not os.path.exists(p):
            continue
        have = sorted(set(re.findall(r'<li[^>]*\bid="src-([^"]+)"', open(p, encoding="utf-8").read())))
        if have != want:
            bad += 1
            if bad <= 8:
                print(f"  SOURCES {p}: page-only {sorted(set(have)-set(want))} data-only {sorted(set(want)-set(have))}")
sys.exit(1 if bad else 0)
PY

# 34 ── The motion layer is one shared file, wired once per page, never hiding
#       content. js/evtol-motion.js must exist; every page with the JS reveal
#       gate carries exactly one deferred tag for it; no page uses its loader
#       (blocks first paint) or heading drops (hide text without JS).
[ -s js/evtol-motion.js ] || say "js/evtol-motion.js missing — run build_motion.py"
mbad=0
for f in $(find . -name '*.html' -not -path './.git/*'); do
  grep -q '\.reveal\.in{' "$f" || continue
  n=$(grep -o 'src="/js/evtol-motion.js"' "$f" | wc -l)
  [ "$n" -eq 1 ] || { mbad=$((mbad+1)); [ "$mbad" -le 5 ] && echo "  MOTION $f: $n motion tags"; }
  grep -q 'evtol-motion.js"[^>]*\bdefer\b' "$f" || { mbad=$((mbad+1)); echo "  MOTION $f: tag not deferred"; }
  grep -qE 'evtol-motion.js"[^>]*data-(loader|hud)\b|data-evtol-drop' "$f" && { mbad=$((mbad+1)); echo "  MOTION $f: loader/HUD/drop enabled"; }
done
[ "$mbad" -eq 0 ] || say "$mbad motion-layer problem(s) — run build_motion.py"

# 35 ── Structured data tells the same story as the footer and the dataset.
#       Every entity page carries an Article node whose datePublished and
#       dateModified are the entity's published / last_verified. A page whose
#       prose says "verified 20 December" while its JSON-LD says October is
#       the kind of drift search engines punish silently.
if command -v python3 >/dev/null 2>&1 && [ -f build_jsonld.py ]; then
  python3 build_jsonld.py check || say "Article JSON-LD drift (see JSONLD FAIL lines above) — run build_jsonld.py"
fi

# 36 ── No stock imagery. Unsplash "category illustrations" (the same jet on
#       eight cards, skyscrapers for a drone maker) were the loudest tell that
#       nobody chose these pictures. Pages are typographic until a real,
#       rights-cleared photograph of the actual subject exists.
stock=$(grep -l 'images\.unsplash\.com' $(find . -name '*.html' -not -path './.git/*') 2>/dev/null | wc -l)
[ "$stock" -eq 0 ] || say "$stock page(s) still load stock imagery from Unsplash"

# 37 ── A photograph is a fact: author, licence and source live in entities.json
#       and the page shows exactly that one, with its credit, in every locale.
#       The Unsplash era (invariant 36) put the same skyline on a drone maker
#       and a regulator because nobody who chose the picture had read the page.
#       Now nothing goes on a page without a pick on the desk, and no page can
#       carry a photo the dataset does not name. build_photos.py check.
command -v python3 >/dev/null 2>&1 && python3 build_photos.py check >/dev/null 2>&1 || say "a page's photograph or credit differs from entities.json (python3 build_photos.py check)"

# 38 ── An illustration is a stated schematic, never a fake photograph.
#       A page without a licensed photograph shows the plate its dataset
#       entry names, drawn from the configuration the page itself states,
#       captioned "not to scale, not a photograph" in its own language.
#       A page with a photograph shows no plate. build_illustrations.py check.
command -v python3 >/dev/null 2>&1 && python3 build_illustrations.py check >/dev/null 2>&1 || say "a page's illustration differs from entities.json (python3 build_illustrations.py check)"

# 39 ── A card's status is the dataset's status, in every locale, with one label
#       per token per page, and the hub card repeats that label. On 31 Dec 2026
#       the Dubai Marina homepage card still carried data-status="under_construction"
#       under a label that said Certified, in five languages, two sweeps after the
#       vertiport was certified: the token drives the filter, the label drives the
#       eye, and nothing had compared either with entities.json. Now the chain
#       entities.json -> card token -> card label -> hub-card label is one check.
command -v python3 >/dev/null 2>&1 && python3 - <<'PY' || say "card status drifted from entities.json (see CARD lines above)"
import json, re, sys, pathlib
ents = {e["slug"]: e["status"] for e in json.load(open("entities.json"))["entities"]}
A = re.compile(r'<a class="(?:hub-)?card reveal"([^>]*)>(.*?)</a>', re.S)
attr = lambda s, k: (re.search(k + r'="([^"]*)"', s) or [None, None])[1]
bad = 0
for loc in ["", "fr/", "de/", "ar/", "zh/"]:
    home = pathlib.Path(loc + "index.html")
    if not home.exists(): continue
    labels = {}                      # slug -> homepage label
    by_token = {}                    # token -> set(labels)
    for a, body in A.findall(home.read_text(encoding="utf-8")):
        href, tok = attr(a, "href"), attr(a, "data-status")
        if not href or tok is None: continue
        slug = href.rsplit("/", 1)[-1].removesuffix(".html")
        m = re.search(r'class="card-status">([^<]*)<', body)
        label = m.group(1).strip() if m else ""
        if slug in ents and ents[slug] != tok:
            print(f"  CARD {home}: {slug} card says {tok}, entities.json says {ents[slug]}"); bad += 1
        labels[slug] = label; by_token.setdefault(tok, set()).add(label)
    for tok, ls in by_token.items():
        if len(ls) > 1:
            print(f"  CARD {home}: token {tok} rendered with {len(ls)} different labels: {sorted(ls)}"); bad += 1
    for hub in pathlib.Path(loc or ".").glob("*.html"):
        for a, body in A.findall(hub.read_text(encoding="utf-8")):
            href = attr(a, "href")
            m = re.search(r'class="hub-card-status">([^<]*)<', body)
            if not href or not m: continue
            slug = href.rsplit("/", 1)[-1].removesuffix(".html")
            if slug in labels and labels[slug] != m.group(1).strip():
                print(f"  CARD {hub}: {slug} hub label '{m.group(1).strip()}' differs from homepage label '{labels[slug]}'"); bad += 1
sys.exit(1 if bad else 0)
PY

if [ "$fail" -ne 0 ]; then
  echo ""
  echo "Build blocked. Each check above names the regression it prevents."
  exit 1
fi
echo "guard.sh: all invariants hold ($(find . -name '*.html' -not -path './.git/*' | wc -l) pages checked)"
