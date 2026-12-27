"""Serial assembly, final export pairing and verification of a private research deck."""
import argparse
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
from time import time_ns
from zipfile import ZipFile

from PIL import Image, ImageChops
from check_pptx import ET, N, deck_counts, files_in_order
from compare_pages import report
from page_flow import (audit_panels, audit_sources, changed, deck_info, digest, encode, hashes, inspect,
                       nonempty, project, read, relative, require, save)


def revision(pages):
    return hashlib.sha256(encode(pages)).hexdigest()


def current(pages):
    state = read("assembly.json")
    if state["revision"] != revision(pages) or changed(state["files"]):
        return "assemble"
    folder = state["folder"]
    review = Path(folder) / "pairs.review.json"
    if not review.is_file():
        return "recreate pairs in a fresh export directory"
    status = "verified" if state.get("verified") == digest(review) else "review/verify"
    return f"{status} {folder}"


def page_files(page, stage):
    return [Path(name) for name in page["records"][stage]["paths"]]


def counts(path):
    with ZipFile(path) as z:
        xml = lambda p: ET.fromstring(z.read(p))
        size = xml("ppt/presentation.xml").find("p:sldSz", N).attrib
        return [deck_counts(z, s, xml, size)[:4] for s in files_in_order(z, xml)]


def assemble(folder, pages):
    """Only for trusted, newly authored, locally calibrated files."""
    from win32com.client import DispatchEx
    folder.mkdir(parents=True, exist_ok=False)
    sources = [page_files(p, "fit")[0] for p in pages]
    sizes = {deck_info(p) for p in sources}
    require(len(sizes) == 1, "Inconsistent slide sizes")
    deck = folder / "deck.pptx"
    scratch = folder / "first-copy.pptx"
    shutil.copyfile(sources[0], scratch)
    app = DispatchEx("PowerPoint.Application")
    require(app.Name == "Microsoft PowerPoint", "PowerPoint required")
    doc = app.Presentations.Open(str(scratch.resolve()), False, False, False)
    try:
        for i, source in enumerate(sources[1:], 1):
            doc.Slides.InsertFromFile(str(source.resolve()), i, 1, 1)
            require(doc.Slides.Count == i+1, f"Failed to insert slide {i+1}")
        doc.SaveCopyAs(str(deck.resolve()), 24)
    finally:
        doc.Saved = True
        doc.Close()
    doc = app.Presentations.Open(str(deck.resolve()), True, False, False)
    try:
        for i, page in enumerate(pages, 1):
            with Image.open(page_files(page, "fit")[1]) as original:
                width, height = original.size
            doc.Slides(i).Export(str((folder / f"{i}.png").resolve()), "PNG", width, height)
        doc.SaveCopyAs(str((folder / "deck.pdf").resolve()), 32)
    finally:
        doc.Close()


def collect(folder, pages, rows):
    """Pair actual exports only. Never copy single-page passes into the final review."""
    deck, pdf = folder / "deck.pptx", folder / "deck.pdf"
    manifest, review = folder / "pages.json", folder / "pairs.review.json"
    require(not manifest.exists() and not review.exists(), "Use a new export folder")
    size = deck_info(deck, len(rows))
    exported = counts(deck)
    files = [deck, pdf, manifest]
    entries, drift = [], []
    for i, (page, row) in enumerate(zip(pages, rows), 1):
        source, baseline = page_files(page, "fit")[:2]
        require(deck_info(source) == size, f"Slide size changed on {i}")
        require(counts(source)[0] == exported[i-1], f"Native object counts changed on {i}")
        audit_sources(row, deck)
        audit_panels(page["records"], deck, i)
        render = folder / f"{i}.png"
        files.append(render)
        with Image.open(render) as img, Image.open(baseline) as before:
            require(img.format == "PNG" and img.size == before.size, f"Check PNG export {i}")
            bbox = ImageChops.difference(img.convert("RGB"), before.convert("RGB")).getbbox()
        draft = page_files(page, "draft")
        entry = dict(title=row["title"], keep=read(draft[0])["keep"], render=render.name)
        if row.get("mode") != "native":
            entry["draft"] = os.path.relpath(draft[1], folder)
        if row.get("mode") == "provided":
            entry["draft_caption"] = "用户提供的原稿"
        entry["render_caption"] = "最终文件渲染"
        if bbox:
            entry["note"] = f"Inspect changed pixels after assembly: {bbox}"
            drift.append(page["id"])
        entries.append(entry)
    require(pdf.is_file() and pdf.stat().st_size, "Missing PDF")
    try:
        import fitz
    except ImportError:
        print("Check PDF pages manually (PyMuPDF unavailable).")
    else:
        with fitz.open(pdf) as preview:
            require(len(preview) == len(rows), "PDF page count mismatch")
    save(manifest, entries)
    if all("draft" in e for e in entries):
        report(manifest, folder / "pairs.html", deck)
    else:
        # Explicitly partial visual coverage. No fake draft or --review claim.
        manual = [dict(**e, decision="pending", observation="") for e in entries]
        save(review, dict(deck_sha256=digest(deck), pages=manual))
        print("Mixed/native deck. Review each available pair and all renders against evidence.")
    save("assembly.json", dict(folder=folder.as_posix(), revision=revision(pages), files=hashes(files)))
    print(f"{len(drift)} changed renders. Inspect {drift[:5]} and all notes in {manifest}")


def verify(folder, pages, rows):
    state = read("assembly.json")
    require(state["folder"] == folder.as_posix() and state["revision"] == revision(pages),
            "Wrong or outdated assembly. Check status.")
    mismatch = changed(state["files"])
    require(not mismatch, f"Export changed: {mismatch}. Re-export and compare.")
    deck = folder / "deck.pptx"
    entries = read(folder / "pages.json")
    review = folder / "pairs.review.json"
    decisions = read(review)
    require(decisions["deck_sha256"] == digest(deck) and len(decisions["pages"]) == len(rows),
            "Review does not match the final deck")
    paired = all("draft" in e for e in entries)
    cmd = [sys.executable, str(Path(__file__).with_name("check_pptx.py")), str(deck),
           "--slides", str(len(rows)), "--report", str(folder / f"structure-{time_ns()}.json")]
    if paired:
        cmd.extend(["--review", str(review)])
    if all(row.get("mode", "generated") == "generated" for row in rows):
        cmd.extend(["--briefs", "."])
    for i, (row, e, review_row) in enumerate(zip(rows, entries, decisions["pages"]), 1):
        audit_sources(row, deck)
        audit_panels(pages[i-1]["records"], deck, i)
        for key in ("title", "keep", "draft", "render"):
            value = review_row.get(key)
            if paired and key in ("draft", "render"):
                value = value["path"]
            require(value == e.get(key), f"Review pairing changed on {i}: {key}")
        nonempty(review_row, "observation")
        require(review_row["decision"] == "pass", f"Review outstanding on {i}")
        for kind in ("chart", "table"):
            if row.get(kind):
                cmd.extend([f"--{kind}-slide", str(i)])
    subprocess.run(cmd, check=True)
    state["verified"] = digest(review)
    save("assembly.json", state)
    print("Recorded final checks verified. Confirm visual, edit and PDF inspection before delivery.")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action", choices=("build", "collect", "verify"))
    cli.add_argument("folder", type=Path)
    args = cli.parse_args()
    folder = relative(args.folder)
    ctx = project()
    rows = ctx[0]["pages"]
    pages = [inspect(ctx, i+1) for i in range(len(rows))]
    for page in pages:
        require(page["next"] == "ready", f"{page['id']}: {page['next']} {page['reason']}")
    if args.action == "verify":
        verify(folder, pages, rows)
    else:
        if args.action == "build":
            assemble(folder, pages)
        collect(folder, pages, rows)


if __name__ == "__main__":
    try:
        main()
    except (OSError, KeyError, ValueError, subprocess.CalledProcessError) as exc:
        raise SystemExit(str(exc))
