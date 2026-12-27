"""Read a bounded slice of an OCR, geometry or PowerPoint calibration report."""
import argparse
from collections import Counter
import json
from pathlib import Path


def summarize(data, ids=(), offset=0, limit=8, include_all=False):
    history = None
    if isinstance(data, list):
        rows = data
    elif "history" in data:
        history = [dict(iteration=h["iteration"], accepted=h["accepted"], mae=h["blurred_mae"])
                   for h in data["history"]]
        rows = [dict(id=k, error=v) for k, v in data["verified"].items()]
    else:
        rows = data.get("measurements", data.get("regions"))
    if not isinstance(rows, list):
        raise ValueError("Use plan.json, candidates.json, measurements.json, rows.json or history.json")

    def flag(r):
        if r.get("review"):
            return r["review"]
        if r.get("confidence", 1) < .9:
            return "low confidence"
        if r.get("error", 0) > 0:
            return "residual error"

    counts = Counter(flag(r) for r in rows if flag(r))
    if ids:
        selected = [r for r in rows if r["id"] in ids]
        missing = set(ids) - {r["id"] for r in selected}
        if missing:
            raise ValueError(f"Unknown IDs: {sorted(missing)}")
    elif include_all:
        selected = rows
    else:
        selected = [r for r in rows if flag(r)]
    visible = selected[offset:offset+limit]
    result = dict(total=len(rows), attention=dict(counts), selected=len(selected),
                  remaining=max(0, len(selected)-offset-limit))
    if history:
        result["passes"] = history
    result["rows"] = visible if ids or include_all else [
        dict(id=r["id"], reason=flag(r), **{k: r[k] for k in ("box", "error", "confidence", "move_px") if k in r})
        for r in visible]
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path)
    parser.add_argument("--id", action="append", default=[])
    parser.add_argument("--offset", type=int, default=0)
    parser.add_argument("--limit", type=int, default=8)
    parser.add_argument("--all", action="store_true", help="Page through all rows including unflagged records")
    args = parser.parse_args()
    if args.limit < 1 or args.offset < 0:
        parser.error("Use a positive limit and a non-negative offset")
    data = json.loads(args.file.read_text("utf-8-sig"))
    print(json.dumps(summarize(data, args.id, args.offset, args.limit, args.all), ensure_ascii=False))
