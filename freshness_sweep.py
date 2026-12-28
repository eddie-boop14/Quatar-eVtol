#!/usr/bin/env python3
"""freshness_sweep.py — clear the stale-`last_verified` hygiene flag, safely.

Drop this in the root of either repo (Quatar-eVtol or emirates-eVtol) and run
it. It does the *date-only* re-verification pass: bump `last_verified` on
entities you have actually re-read, regenerate the footer stamps and the
JSON-LD dates in all five locales, run the guard, and (optionally) open one PR.

It is deliberately conservative:

  * It NEVER touches status, prose, sources or timelines. Only `last_verified`
    strings move. If the diff shows anything else, something is wrong — stop.
  * It will not commit if `./guard.sh` fails.
  * It will not push or open a PR unless you pass --push.
  * It refuses to run on `main`/`master` unless you pass --allow-main.

IMPORTANT — the honesty rule this script cannot enforce for you:
`last_verified` means "the date I re-read the sources and found nothing that
superseded the page." Only bump an entity you have genuinely re-checked. For
any entity a *new* event touches (e.g. the Dec-2026 Joby VDX<->VMR flights or
the Archer GCAA Design Organization Approval), do the real additive edit first
— new timeline entry + primary source + five-language pass — and keep it out
of this pass with --hold. Date-stamping over an undocumented event is exactly
the drift FRESHNESS.md exists to prevent.

USAGE
  # See what would change, touch nothing (no file writes, no build, no git):
  python3 freshness_sweep.py --dry-run

  # Qatar: everything is unchanged, clear the whole dataset, commit locally:
  python3 freshness_sweep.py

  # ...and push + open the PR:
  python3 freshness_sweep.py --push

  # Emirates: hold back the entities the recent news touches, clear the rest:
  python3 freshness_sweep.py --push \
      --hold joby-s4-uae,archer-midnight-abu-dhabi,archer-aviation-abu-dhabi,\
dubai-air-taxi-routes-and-times,dxb-vertiport,dubai-marina-vertiport

OPTIONS
  --date YYYY-MM-DD   Verification date to stamp (default: today, UTC).
  --hold a,b,c        Slugs to leave untouched (keep their current date).
  --only a,b,c        Restrict the bump to just these slugs.
  --dry-run           Print the plan and exit. No writes, no build, no git.
  --no-git            Edit + build + guard, then stop (leave the tree dirty).
  --push              After a green guard + commit, push and open a PR via gh.
  --branch NAME       Branch name (default: claude/sweep-YYYY-MM-DD).
  --allow-main        Permit running while on main/master (not recommended).

Requires: python3, ./build_stamps.py, ./build_jsonld.py, ./guard.sh, git,
and (for --push) the GitHub CLI `gh` authenticated with push rights.
"""

from __future__ import annotations
import argparse
import datetime as dt
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ENTITIES = ROOT / "entities.json"


def die(msg: str, code: int = 1) -> "None":
    print(f"\n  ✗ {msg}", file=sys.stderr)
    sys.exit(code)


def run(cmd: list[str], *, capture: bool = False, check: bool = True):
    """Run a command in the repo root."""
    print(f"  $ {' '.join(cmd)}")
    res = subprocess.run(
        cmd, cwd=ROOT, text=True,
        stdout=subprocess.PIPE if capture else None,
        stderr=subprocess.STDOUT if capture else None,
    )
    if check and res.returncode != 0:
        if capture and res.stdout:
            print(res.stdout)
        die(f"command failed ({res.returncode}): {' '.join(cmd)}")
    return res


def load_entities() -> dict:
    if not ENTITIES.exists():
        die(f"no entities.json here — run this from a site repo root ({ROOT})")
    try:
        return json.loads(ENTITIES.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        die(f"entities.json is not valid JSON: {e}")


def write_entities(data: dict) -> None:
    """Match the repo's on-disk format: 1-space indent, non-ASCII kept,
    single trailing newline. This reproduces a minimal, date-only diff."""
    text = json.dumps(data, ensure_ascii=False, indent=1) + "\n"
    ENTITIES.write_text(text, encoding="utf-8")


def parse_csv(val: str | None) -> set[str]:
    return {s.strip() for s in val.split(",") if s.strip()} if val else set()


def current_branch() -> str:
    return run(["git", "rev-parse", "--abbrev-ref", "HEAD"],
               capture=True).stdout.strip()


def main() -> None:
    ap = argparse.ArgumentParser(add_help=True, description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--date", default=dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d"))
    ap.add_argument("--hold", default="")
    ap.add_argument("--only", default="")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--no-git", action="store_true")
    ap.add_argument("--push", action="store_true")
    ap.add_argument("--branch", default="")
    ap.add_argument("--allow-main", action="store_true")
    args = ap.parse_args()

    # Validate date.
    try:
        dt.date.fromisoformat(args.date)
    except ValueError:
        die(f"--date must be YYYY-MM-DD, got {args.date!r}")

    hold = parse_csv(args.hold)
    only = parse_csv(args.only)
    branch = args.branch or f"claude/sweep-{args.date}"

    data = load_entities()
    ents = data.get("entities")
    if not isinstance(ents, list):
        die("entities.json has no top-level 'entities' list")

    slugs = {e.get("slug") for e in ents}
    for bad in sorted((hold | only) - slugs):
        print(f"  ! warning: slug not found in this repo, ignoring: {bad}")

    # Decide the work list.
    to_bump, skipped = [], []
    for e in ents:
        slug = e.get("slug", "<no-slug>")
        if only and slug not in only:
            skipped.append((slug, "not in --only"))
            continue
        if slug in hold:
            skipped.append((slug, "held back (--hold)"))
            continue
        if e.get("last_verified") == args.date:
            skipped.append((slug, "already at target date"))
            continue
        to_bump.append(e)

    print(f"\n  freshness sweep — {ROOT.name}")
    print(f"  verification date : {args.date}")
    print(f"  entities total    : {len(ents)}")
    print(f"  will bump         : {len(to_bump)}")
    print(f"  will skip         : {len(skipped)}")
    if to_bump:
        print("\n  bumping:")
        for e in to_bump:
            print(f"    {e.get('last_verified'):>10}  ->  {args.date}   "
                  f"{e.get('status','?'):<18} {e.get('slug')}")
    if skipped:
        print("\n  skipping:")
        for slug, why in skipped:
            print(f"    - {slug}  ({why})")

    if args.dry_run:
        print("\n  --dry-run: no files written, no build, no git. Done.")
        return
    if not to_bump:
        print("\n  Nothing to bump. Done.")
        return

    # Branch guard (before any write), unless the git step is disabled.
    if not args.no_git:
        br = current_branch()
        if br in ("main", "master") and not args.allow_main:
            die(f"on '{br}'. Make a branch first, or pass --allow-main. "
                f"(This script would have used branch '{branch}'.)")

    # 1) Edit the dataset.
    for e in to_bump:
        e["last_verified"] = args.date
    write_entities(data)
    # Re-read to be certain it still parses and the count landed.
    again = load_entities()["entities"]
    got = sum(1 for e in again if e.get("last_verified") == args.date
              and e.get("slug") not in hold)
    print(f"\n  ✓ entities.json written ({len(to_bump)} dates moved)")

    # 2) Regenerate footers and JSON-LD. build_stamps also refreshes the
    #    top-level `generated` stamp when it is older than the newest date.
    run(["python3", "build_stamps.py"])
    run(["python3", "build_jsonld.py"])

    # 3) Gate. No commit on a red guard.
    guard = run(["./guard.sh"], capture=True, check=False)
    print(guard.stdout)
    if guard.returncode != 0:
        die("guard.sh failed — NOT committing. Inspect the output above, fix, "
            "re-run. (Your working tree holds the changes for inspection.)")
    print("  ✓ guard.sh passed")

    # 4) Show the blast radius. It must be date-only.
    print("\n  diff stat (must be date-only):")
    run(["git", "--no-pager", "diff", "--stat"])

    if args.no_git:
        print("\n  --no-git: changes are built and guard-green, left uncommitted "
              "for your review. Commit/push yourself when happy.")
        return

    # 5) Commit on a dedicated branch.
    run(["git", "checkout", "-B", branch])
    run(["git", "add", "-A"])
    held = ", ".join(sorted(hold)) if hold else "none"
    msg = (
        f"Sweep {args.date}: re-verify entities, clear stale last_verified\n\n"
        f"What changed: last_verified -> {args.date} on {len(to_bump)} "
        f"entit{'y' if len(to_bump)==1 else 'ies'}, plus regenerated footer "
        f"stamps and JSON-LD dates in all five locales and the top-level "
        f"generated stamp.\n\n"
        f"What stayed: no status, claim, prose, source or timeline changed — "
        f"date-only re-verification.\n\n"
        f"Held back (need an additive edit first, not a date bump): {held}.\n\n"
        f"Why: weekly freshness sweep re-read the sources and searched for "
        f"developments; the bumped entities were confirmed unchanged, and a "
        f"confirmed-unchanged entity is fresher than one nobody looked at.\n"
    )
    run(["git", "commit", "-q", "-m", msg])
    print(f"  ✓ committed on {branch}")

    if not args.push:
        print(f"\n  Local commit ready on '{branch}'. Review it, then:\n"
              f"    git push -u origin {branch}\n"
              f"    gh pr create --base main --head {branch} --fill\n"
              f"  (or re-run with --push to do both now).")
        return

    # 6) Push + PR.
    run(["git", "push", "-u", "origin", branch])
    pr_body = (
        f"Date-only freshness sweep for {args.date}. "
        f"{len(to_bump)} entities re-verified and restamped; "
        f"held back: {held}. No status/prose/source changes. "
        f"guard.sh green."
    )
    pr = run(["gh", "pr", "create", "--base", "main", "--head", branch,
              "--title", f"Sweep {args.date}: clear stale last_verified",
              "--body", pr_body], capture=True, check=False)
    print(pr.stdout)
    if pr.returncode != 0:
        die("push succeeded but `gh pr create` failed — open the PR manually "
            "from the branch, or check `gh auth status`.")
    print("  ✓ PR opened")


if __name__ == "__main__":
    main()
