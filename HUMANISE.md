# HUMANISE.md — making the site read as edited by people

Friends of the publisher said the site "screams built by AI". That is a fair
reading and the data behind it is honest, so the fix is not to hide the
method. It is to remove the tells that come from templating rather than from
editing, and to show the editing that actually happens.

## What a reader actually notices (Dec 2026 audit)

| Tell | Why it reads as machine-made | Status |
|---|---|---|
| The same four Unsplash skyline photos on every card and hero | A Doha regulator got a Dubai skyline; an aircraft got a sunset. Nobody who chose the pictures had read the page. | **Removed** site-wide (100 pages). Cards use a category gradient; heroes are typographic. Guard 36 blocks a return. |
| Footer dates in two formats on the same line | "Published 19 October 2026 · Last verified 2026-12-20" is what a script writes, not what an editor writes. | **Fixed** in `build_stamps.py`: both dates in words, in the locale's own format. |
| No author, no method | A page with 21 citations and no name reads like a scrape. | **Added**: provenance line in every entity footer (5 locales) and an `Article` node with `author`/`publisher` for search engines. |
| Every entity page has the identical section skeleton | Facts grid → About → Specs → Timeline → FAQ → Sources, always, even when the entity has three facts. | Open. See "Next". |
| Em-dash cadence and "X: Y, Z and W" titles | The house style of language models. | Partly open: new pages (the Doha trial pages) are written in plain sentences; older pages are not re-edited. |
| Card thumbnails as big empty gradient blocks on phones | Space with nothing in it is a template artefact. | **Fixed**: 16/4 strip under 640 px. |

## What was deliberately *not* done

- **No fake photography.** Generated images of "an eVTOL over Dubai" would be
  the loudest possible AI tell and would put an invented object on a page
  whose whole value is that nothing on it is invented.
- **No "written by a human" claim.** The line says *AI-assisted,
  human-verified*, which is true. A false byline would be found out.
- **No cosmetic randomisation** (varying card sizes at random, hand-wobbled
  layouts). Variation that does not come from the content is just a second
  template.

## Next, in order of value per hour

1. **Real photographs with credits.** *Pipeline built, Dec 2026; picks pending.*
   Candidates with a verifiable licence (Wikimedia Commons CC0 / CC BY /
   CC BY-SA, and press kits whose terms allow editorial use with credit)
   are listed per page on the publisher's desk. A tap there is the only way
   a photograph reaches a page: `photos_apply.py` fetches the original,
   strips it, stores author, licence and source under `image` in
   `entities.json`; `build_photos.py` renders the figure with its credit in
   five locales; guard 37 fails the build if a page and the dataset
   disagree. What the research found (25 Dec 2026): no Gulf authority
   publishes reusable photo terms; of the manufacturers only BETA,
   Volocopter and REGENT do, and Joby's kit allows "digital publications and
   non-commercial educational use" with a prescribed credit. Archer, EHang,
   LODD, Skyports, Dubai Media Office and Qatar's MoT need a permission
   email before their pictures can be used. Commons has no eVTOL-in-the-Gulf
   photograph at all, only places. A page without a picked photo stays
   typographic, by design.
   **Until a photo is picked, the page shows a schematic plate** (Dec 2026):
   `build_illustrations.py` draws a monoline top view of the configuration
   the page itself states (16 coaxial propellers for the EH216-S, a FATO, a
   corridor, authorised airspace), captioned "not to scale, not a
   photograph" in five locales, rotors turning when motion is allowed. The
   plate id lives under `illustration.plate` in `entities.json`; a picked
   photograph replaces it. Guard 38. The motion layer flies that same plate
   down the gutter (top view, nose into the direction of travel, rotors
   turning): the script clones the hero drawing, so the craft on a page is
   always the one the page describes and nothing is drawn twice. Why not an AI rendering: an invented
   object on a site whose value is that nothing is invented.
2. **Let the content shape the page.** Hide the spec table when fewer than
   four rows, the timeline when fewer than three items, the FAQ when fewer
   than three questions. Twelve pages that look different because the
   entities *are* different is the honest version of variety.
3. **"What changed" line.** `changes.json` already knows the last edit per
   entity; print it under the badge ("Last change: added RTA's 14 Dec trial
   flight"). It is the one line a returning human reader wants and no
   template writes.
4. **Editor page.** `/about` with who Edmaster & Claudius are, the method
   (sources, verification flags, the sweep), and the corrections log. Link
   the provenance footer to it. Search engines read `author` → page.
5. **Plain-sentence pass over the oldest 10 pages** (by `published`), by
   hand, one per sweep. Target: no em-dashes, no colon-list titles, one claim
   per sentence. Guard cannot check this; a person has to.

## Goal reminder

A little better than the best in the category, then 10x once set up. On
these sites "better" means: nothing a reader sees is hand-synced from the
data, and nothing a reader sees pretends to be something it is not. Every
item above either removes a pretence or adds a real thing.
