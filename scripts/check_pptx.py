"""Small structural check for a research slide deck; visual QA is separate."""
import argparse
import hashlib
import json
from pathlib import Path
import posixpath
import re
import sys
from zipfile import ZipFile
from xml.etree import ElementTree as ET

P = "http://schemas.openxmlformats.org/presentationml/2006/main"
A = "http://schemas.openxmlformats.org/drawingml/2006/main"
R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
C = "http://schemas.openxmlformats.org/drawingml/2006/chart"
M = "http://schemas.openxmlformats.org/officeDocument/2006/math"
N = dict(p=P, a=A, c=C, m=M)

def part(base, target):
    return target.lstrip("/") if target.startswith("/") else posixpath.normpath(
        posixpath.join(posixpath.dirname(base), target)
    )

def files_in_order(archive, read):
    manifest = read("ppt/presentation.xml")
    rels = read("ppt/_rels/presentation.xml.rels")
    ids = {item.attrib["Id"]: item.attrib["Target"] for item in rels}
    return [part("ppt/presentation.xml", ids[x.attrib[f"{{{R}}}id"]])
            for x in manifest.findall("./p:sldIdLst/p:sldId", N)]

def deck_counts(archive, part_name, read, size):
    tree = read(part_name)
    obj = tree.find("./p:cSld/p:spTree", N)
    if obj is None:
        raise ValueError(f"{part_name}: missing shape tree")
    editable = [x for x in obj.findall(".//p:sp", N)
                if any((t.text or "").strip() for t in x.findall("./p:txBody//a:t", N))]
    images = obj.findall("./p:pic", N)
    full_slide = []
    for picture in images:
        extent = picture.find("./p:spPr/a:xfrm/a:ext", N)
        if extent is not None and all(int(extent.get(k, 0)) >= 0.92 * int(size[k]) for k in ("cx","cy")):
            full_slide.append(picture)
    charts = obj.findall(".//c:chart", N)
    tables = obj.findall(".//a:tbl", N)
    equations = obj.findall(".//m:oMath", N)
    return len(editable), len(charts), len(tables), len(equations), bool(full_slide)

def review_issues(deck, review, count):
    """Validate recorded decisions, not visual quality or render provenance."""
    data = json.loads(review.read_text("utf-8-sig"))
    if data["deck_sha256"] != hashlib.sha256(deck.read_bytes()).hexdigest():
        yield "The deck has changed since comparison. Re-export and compare."
    pages = data["pages"]
    if len(pages) != count:
        yield f"Expected {count} visual reviews, got {len(pages)}"
    seen = set()
    for i, page in enumerate(pages, 1):
        tag = f"P{i:02}"
        for field in ("title", "keep", "observation"):
            if not isinstance(page.get(field), str) or not page[field].strip():
                yield f"{tag} missing {field}"
        if page.get("decision") != "pass":
            yield f"{tag} {page.get('decision', 'pending')}: {page.get('observation', '')}"
        for key in ("draft", "render"):
            asset = page[key]
            path = review.parent / asset["path"]
            actual = hashlib.sha256(path.read_bytes()).hexdigest()
            if actual != asset["sha256"]:
                yield f"{tag} {key} changed since comparison"
            if actual in seen:
                yield f"{tag} repeated draft/render file; check page pairing"
            seen.add(actual)


def prompt_issues(root, count):
    """Compare the saved requests with the active plans and style."""
    from preflight import read_reviews
    from visual_brief import compile_pages

    rows = json.loads((root / "plans.json").read_text("utf-8-sig"))
    style = (root / "style.md").read_text("utf-8-sig")
    prompts = compile_pages(rows, style=style, reviews=read_reviews(rows, root / "preflight.json"))
    if len(prompts) != count:
        yield f"Expected {count} page plans, got {len(prompts)}"
    for key, expected in prompts.items():
        request = root / "requests" / (key + ".txt")
        if not request.is_file():
            yield f"{key} missing saved request"
        elif request.read_text("utf-8-sig").strip() != expected.strip():
            yield f"{key} saved request differs from the compiled page plan and style"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file")
    parser.add_argument("--slides", type=int)
    parser.add_argument("--chart-slide", type=int, action="append", default=[])
    parser.add_argument("--table-slide", type=int, action="append", default=[])
    parser.add_argument("--review", type=Path, help="Check decisions from compare_pages.py --deck")
    parser.add_argument("--briefs", type=Path, help="New deck: directory with plans.json, style.md, requests/")
    parser.add_argument("--report", type=Path, help="Save full counts/issues to a new JSON report, print a short summary")
    args = parser.parse_args()
    issues = []
    counts = []
    with ZipFile(args.file) as archive:
        broken = archive.testzip()
        if broken:
            raise ValueError(f"ZIP data check failed: {broken}")
        if len(set(archive.namelist())) != len(archive.namelist()):
            raise ValueError("Duplicate ZIP member")
        read = lambda member: ET.fromstring(archive.read(member))
        size = read("ppt/presentation.xml").find("p:sldSz", N).attrib
        slides = files_in_order(archive, read)
        if not slides or len(set(slides)) != len(slides):
            issues.append("No slides or repeated slide references")
        if args.slides is not None and len(slides) != args.slides:
            issues.append(f"Expected {args.slides} slides; got {len(slides)}")
        for i in args.chart_slide + args.table_slide:
            if not 1 <= i <= len(slides):
                issues.append(f"Requested exhibit slide {i} is out of range")
        for i, filename in enumerate(slides, 1):
            text, charts, tables, equations, full_slide = deck_counts(archive, filename, read, size)
            counts.append(dict(slide=i, editable_text=text, charts=charts, tables=tables, math=equations))
            if not args.report:
                print(f"P{i:02d} editable text={text} charts={charts} tables={tables} math={equations}")
            if i in args.chart_slide and not charts:
                issues.append(f"P{i:02d} missing native chart")
            if i in args.table_slide and not tables:
                issues.append(f"P{i:02d} missing native table")
            if full_slide and text < 2 and not (charts or tables or equations):
                issues.append(f"P{i:02d} appears flattened; inspect for a legitimate illustration")
    if args.briefs:
        try:
            issues.extend(prompt_issues(args.briefs, len(slides)))
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
            issues.append(f"Cannot verify compiled prompts: {exc}")
    if args.review:
        try:
            issues.extend(review_issues(Path(args.file), args.review, len(slides)))
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
            issues.append(f"Cannot verify visual review: {exc}")
    if args.report:
        with args.report.open("x", encoding="utf-8") as f:
            json.dump(dict(pages=counts, issues=issues, review_checked=bool(args.review),
                           prompts_checked=bool(args.briefs)), f, ensure_ascii=False, indent=2)
        print(f"{len(issues)} issues. Full report: {args.report}")
    if issues:
        print("\n".join(issues[:5] if args.report else issues), file=sys.stderr)
        return 1
    if args.review:
        print(f"Structural checks and recorded visual decisions complete for {len(slides)} slides.")
    else:
        print(f"Structure only: {len(slides)} slides. Visual decisions were not checked.")
    return 0

if __name__ == "__main__":
    sys.exit(main())
