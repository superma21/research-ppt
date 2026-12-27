"""Project-local page packets, resumable checkpoints and bounded work queues.

Run in a private project root. Only the lead runs sync/status. A single worker
owns a page at a time. No model calls, implicit approvals or file execution.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile
from time import time_ns
from zipfile import ZipFile

from check_pptx import ET, N, files_in_order
from preflight import planned, read_reviews
from visual_brief import compile_pages, review_deck

STEPS = ("draft", "layers", "build", "fit", "review")
MODES = ("generated", "provided", "native")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def load(path):
    return Path(path).read_text(encoding="utf-8-sig")


def read(path):
    return json.loads(load(path))


def encode(value):
    return json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True).encode()


def save(path, data):
    path = Path(path)
    content = data if isinstance(data, bytes) else encode(data)
    if path.is_file() and path.read_bytes() == content:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        f.write(content)
    try:
        os.replace(f.name, path)
    finally:
        Path(f.name).unlink(missing_ok=True)


def digest(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def relative(path):
    return Path(path).resolve().relative_to(Path.cwd().resolve())


def hashes(paths):
    result = {}
    for name in paths:
        file = relative(name)
        require(file.is_file() and file.stat().st_size, f"Missing or empty {file}")
        result[file.as_posix()] = digest(file)
    return result


def changed(files):
    for name, expected in files.items():
        path = relative(name)
        if not path.is_file():
            return f"missing file: {name}"
        if digest(path) != expected:
            return f"changed file: {name}"


def nonempty(obj, *fields):
    for field in fields:
        require(isinstance(obj.get(field), str) and obj[field].strip(), f"Missing {field}")


def deck_info(path, count=1):
    require(Path(path).suffix.lower() == ".pptx", f"Expected PPTX: {path}")
    with ZipFile(path) as z:
        require(not any("vbaproject" in p.lower() for p in z.namelist()), "Macro-containing file")
        require(b"macroenabled" not in z.read("[Content_Types].xml").lower(), "Macro-enabled content")
        xml = lambda p: ET.fromstring(z.read(p))
        slides = files_in_order(z, xml)
        require(len(slides) == len(set(slides)) == count, f"{path}: expected {count} unique slides")
        size = xml("ppt/presentation.xml").find("p:sldSz", N)
        return tuple(int(size.get(k)) for k in ("cx", "cy"))


def project():
    cfg = read("project.json")
    nonempty(cfg, "brief", "hardest")
    rows = cfg["pages"]
    ids = [r["id"] for r in rows]
    require(len(ids) == len(set(k.lower() for k in ids)) and cfg["hardest"] in ids,
            "Duplicate page or missing hardest page")
    for row in rows:
        key = row["id"]
        require(re.fullmatch(r"[a-zA-Z0-9_-]{1,60}", key) and not Path(key).is_reserved(),
                f"Invalid page id: {key}")
        nonempty(row, "title")
        require(row.get("brief") and row.get("mode", "generated") in MODES, f"{key}: brief or mode")
    style = load("style.md")
    require(style.strip(), "Empty style.md")
    wanted = [r["id"] for r in rows if r.get("mode", "generated") == "generated"]
    plans = read("plans.json") if wanted else []
    if wanted and cfg.get("planning") == 2:
        require(all(planned(p) for p in plans), "planning=2 requires content and design for every generated page")
    reviews = read_reviews(plans, "preflight.json")
    prompts = compile_pages(plans, style=style, reviews=reviews) if plans else {}
    require(list(prompts) == wanted, "Match plans.json to generated IDs in playback order")
    titles = {r["id"]: r["title"] for r in rows}
    for plan in plans:
        key = plan["id"]
        if planned(plan):
            require(titles[key].strip() == plan["content"]["title"].strip(), f"{key}: project and plan titles differ")
            if key == cfg["hardest"] and cfg.get("planning") == 2:
                require(plan["design"]["scope"] != "standard",
                        f"{key}: use focus for the pilot, or explain simple/locked in design.reason")
    return cfg, style, plans, prompts


def packet(ctx, num):
    cfg, style, plans, prompts = ctx
    row = cfg["pages"][num-1]
    key = row["id"]
    folder = relative(Path("pages") / key)
    mode = row.get("mode", "generated")
    files = {}
    dependencies = hashes(cfg.get("inputs", []) + row.get("inputs", []))
    checks = {}
    for kind in ("dense", "xy"):
        checks[kind] = []
        for i, name in enumerate(row.get(kind, []), 1):
            data = read(relative(name))
            specs = [data] if kind == "dense" else data
            require(specs and all(s["slide"] == num for s in specs), f"Check page number: {name}")
            local = [dict(s, slide=1) for s in specs]
            path = folder / "checks" / f"{kind}-{i}.json"
            files[path] = encode(local[0] if kind == "dense" else local)
            checks[kind].append(path.as_posix())
    info = dict(number=num, total=len(cfg["pages"]), task=cfg["brief"], page=row,
                style=style, mode=mode, dependencies=dependencies, local_checks=checks)
    if mode == "generated":
        files[folder / "prompt.txt"] = prompts[key].encode()
        info["plan"] = next(p for p in plans if p["id"] == key)
    files[folder / "packet.json"] = encode(info)
    return folder, info, files


def sync(ctx):
    # Never overwrite human-authored inputs, requests, drafts or reviews.
    for i in range(1, len(ctx[0]["pages"])+1):
        _, _, files = packet(ctx, i)
        for path, content in files.items():
            save(path, content)
    for warning in review_deck(ctx[2]):
        print("Review:", warning)


def inspect(ctx, num):
    folder, info, files = packet(ctx, num)
    key = info["page"]["id"]
    state = folder / "state.json"
    records = read(state) if state.exists() else {}
    for path, content in files.items():
        require(path.is_file() and path.read_bytes() == content, f"{key}: run sync for {path}")
    stamp = hashlib.sha256(b"".join(files.values())).hexdigest()
    valid, reason = {}, ""
    for stage in STEPS:
        record = records.get(stage)
        if not record:
            break
        if record["packet"] != stamp:
            reason = "page inputs changed"
            break
        mismatch = changed(record["files"])
        if mismatch:
            reason = mismatch
            break
        if record.get("decision") == "revise":
            reason = f"revise: {record['paths'][0]}"
            break
        valid[stage] = record
    step = STEPS[len(valid)] if len(valid) < len(STEPS) else "ready"
    return dict(id=key, number=num, next=step, reason=reason, packet=stamp, records=valid)


def audit_sources(row, deck, local=False):
    for name in row.get("dense", []):
        from dense_check import audit
        spec = read(name)
        audit(deck, dict(spec, slide=1) if local else spec)
    for name in row.get("xy", []):
        from xy_check import audit
        specs = read(name)
        audit(deck, [dict(s, slide=1) for s in specs] if local else specs)


def audit_panels(records, deck, slide=1):
    path = records.get("build", {}).get("panels")
    if path:
        from shape_native import audit
        spec = read(path)
        require(spec.get("source_sha256") == records["draft"]["files"][records["draft"]["paths"][1]],
                "Panel measurements refer to a different draft")
        audit(deck, spec, slide)


def mark(ctx, key, stage, names, panels=None):
    num = [r["id"] for r in ctx[0]["pages"]].index(key)+1
    item = inspect(ctx, num)
    folder, info, _ = packet(ctx, num)
    records = item["records"]
    index = STEPS.index(stage)
    require(index <= len(records), f"{key}: first complete {item['next']} {item['reason']}")
    names = [relative(n).as_posix() for n in names]
    paths = list(names)
    mode = info["mode"]
    required = 2 if stage == "fit" or (stage == "draft" and mode != "native") else 1
    require(len(names) >= required, f"{stage}: expected at least {required} files")
    if stage == "draft" and mode == "generated":
        request = Path("requests") / f"{key}.txt"
        require(load(request).strip() == ctx[3][key].strip(), f"{key}: request differs from prompt")
        paths.append(request)
    if panels:
        require(stage == "build" and mode != "native", "--panels requires build and an original draft")
        panels = relative(panels).as_posix()
        paths.append(panels)
    record = dict(packet=item["packet"], paths=names, files=hashes(paths))
    if panels:
        record["panels"] = panels
    if stage == "draft":
        target = read(names[0])
        nonempty(target, "keep", "reading_path", "preserve")
        if mode == "native":
            nonempty(target, "reason")
    if stage in ("build", "fit"):
        deck_info(names[0])
        audit_sources(info["page"], names[0], local=True)
        audit_panels({**records, stage: record}, names[0])
    if required == 2:
        from PIL import Image
        with Image.open(names[1]) as image:
            require(image.format == "PNG", "PNG required")
            image.verify()
    if stage == "review":
        review = read(names[0])
        nonempty(review, "observation")
        decision = review["decision"]
        require(decision in ("pass", "revise"), "Use pass or revise")
        if decision == "pass":
            nonempty(review, "composition", "material", "depth", "science", "editability", "visual")
            require(review.get("science_pass") is True, "Scientific review outstanding")
        record["decision"] = decision
    path = folder / "state.json"
    if path.exists() and stage in read(path):
        save(folder / "history" / f"{time_ns()}.json", read(path))
    result = {s: records[s] for s in STEPS[:index]}
    result[stage] = record
    save(path, result)
    print(key, stage, record.get("decision", "saved"))


def status(ctx, batch):
    cfg = ctx[0]
    pages = [inspect(ctx, i+1) for i in range(len(cfg["pages"]))]
    pending = [p for p in pages if p["next"] != "ready"]
    pilot = [p for p in pending if p["id"] == cfg["hardest"]]
    work = pilot or pending[:batch]
    summary = [{k: v for k, v in p.items() if k in ("id", "number", "next", "reason")} for p in pages]
    action = "pages" if pending else "assemble"
    if not pending and Path("assembly.json").exists():
        from assemble import current
        action = current(pages)
    save("progress.json", dict(action=action, queue=[p["id"] for p in work], pages=summary))
    print(f"{len(pages)-len(pending)}/{len(pages)} ready | {action}")
    for p in work:
        print(p["id"], p["next"], p["reason"])


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    commands = cli.add_subparsers(dest="command", required=True)
    for name in ["sync", "status"]:
        commands.add_parser(name).add_argument("--batch", type=int, choices=range(1, 6), default=3)
    step = commands.add_parser("mark")
    step.add_argument("id")
    step.add_argument("stage", choices=STEPS)
    step.add_argument("files", nargs="+")
    step.add_argument("--panels", type=Path, help="build: validate and track the accepted native panel specification")
    args = cli.parse_args()
    ctx = project()
    if args.command == "mark":
        mark(ctx, args.id, args.stage, args.files, args.panels)
    else:
        if args.command == "sync":
            sync(ctx)
        status(ctx, args.batch)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError) as exc:
        raise SystemExit(str(exc))
