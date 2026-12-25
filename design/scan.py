#!/usr/bin/env python3
"""Measure the design signs of live or local pages in a real browser.

  pip install playwright && playwright install chromium     once
  python3 design/scan.py https://your-site.test/ page.html
  python3 design/scan.py --shots shots/ https://your-site.test/     also saves a full-page picture per width

Each page is opened at 390 and 1366 px. The signs and their limits are described in design/signs.md.
Exit 0 when every page was measured, 3 when --max is given and a page shows more signs than that,
2 bad argument, 1 when a page cannot be opened or Playwright is missing.
"""
import argparse
import json
import os
import pathlib
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
WIDTHS = ((390, 844), (1366, 900))


def sign_names(path=os.path.join(HERE, "signs.md")):
    with open(path, encoding="utf-8") as fh:
        return dict(re.findall(r"^\|\s*(D\d+)\s*\|\s*([^|]+?)\s*\|", fh.read(), re.M))


def address(source):
    if re.match(r"https?://", source, re.I):
        return source
    path = pathlib.Path(source)
    if not path.is_file():
        raise RuntimeError(f"{source}: not a URL and not a file")
    return path.resolve().as_uri()


def shot_name(source, width):
    return re.sub(r"[^A-Za-z0-9]+", "-", re.sub(r"^https?://", "", source)).strip("-")[:80] + f"-{width}.png"


def measure(browser, source, probe, shots=None):
    results = []
    for width, height in WIDTHS:
        page = browser.new_page(viewport={"width": width, "height": height}, bypass_csp=True)
        try:
            answer = page.goto(address(source), wait_until="load", timeout=45000)
            if answer is not None and answer.status >= 400:
                raise RuntimeError(f"{source}: answered {answer.status}")
            page.wait_for_timeout(800)
            page.evaluate("document.fonts.ready.then(() => true)")
            results.append(page.evaluate("() => {" + probe + "\nreturn aiSignsProbe(); }"))
            if shots:
                page.screenshot(path=os.path.join(shots, shot_name(source, width)), full_page=True)
        finally:
            page.close()
    return results


def report(source, results, names, out=print):
    ids = sorted({i for r in results for i in r["seen"]}, key=lambda i: int(i[1:]))
    out(f"{source}: {len(ids)} signs seen")
    for i in ids:
        where = [r for r in results if i in r["seen"]]
        out(f"  {i:4} {names.get(i, '')}  [{', '.join(str(r['width']) for r in where)} px]")
        for line in where[-1]["evidence"][i][:3]:
            out(f"         {line}")
    for r in results:
        if r["sideways_scroll"]:
            out(f"  the page scrolls sideways by {r['sideways_scroll']} px at {r['width']} px")
        if r["contrast_unmeasured"]:
            out(f"  {r['contrast_unmeasured']} texts at {r['width']} px stand on a picture or gradient: check their contrast by eye")
    return len(ids)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Measure the design signs of pages in a real browser.")
    ap.add_argument("source", nargs="+", help="URL or HTML file")
    ap.add_argument("--shots", help="folder for full-page pictures")
    ap.add_argument("--max", type=int, help="exit 3 when a page shows more signs than this")
    ap.add_argument("--json", action="store_true", help="print the full result as JSON")
    args = ap.parse_args(argv)
    try:
        from playwright.sync_api import Error, sync_playwright
    except ImportError:
        print("error: Playwright is missing. Run: pip install playwright && playwright install chromium", file=sys.stderr)
        return 1
    if args.shots:
        os.makedirs(args.shots, exist_ok=True)
    with open(os.path.join(HERE, "probe.js"), encoding="utf-8") as fh:
        probe = fh.read()
    names, worst, everything = sign_names(), 0, []
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            for source in args.source:
                results = measure(browser, source, probe, args.shots)
                everything.append({"source": source, "results": results})
                count = len({i for r in results for i in r["seen"]})
                if not args.json:
                    report(source, results, names)
                worst = max(worst, count)
            browser.close()
    except (Error, RuntimeError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(everything, ensure_ascii=False, indent=2))
    return 3 if args.max is not None and worst > args.max else 0


if __name__ == "__main__":
    sys.exit(main())
