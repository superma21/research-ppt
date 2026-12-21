"""Find draft regions, measure visible ink, and compare registered slide renders."""
import argparse
import json
from pathlib import Path
from statistics import median

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps


def read_image(path):
    with Image.open(path) as raw:
        rgba = ImageOps.exif_transpose(raw).convert("RGBA")
        paper = Image.new("RGBA", rgba.size, "white")
        return np.asarray(Image.alpha_composite(paper, rgba).convert("RGB"))


def candidates(rgb, slots):
    """Group nearby strokes into horizontal runs, leaving semantics to the author."""
    height, width = rgb.shape[:2]
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    edges = cv2.Canny(gray, 35, 100)
    for x, y, right, bottom in slots:
        edges[y:bottom, x:right] = 0
    kernel = np.ones((max(2, height // 300), max(5, width // 90)), np.uint8)
    joined = cv2.morphologyEx(edges, cv2.MORPH_CLOSE, kernel)
    contours, _ = cv2.findContours(joined, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    boxes = list(map(cv2.boundingRect, contours))
    # Closed panels can hide entire text lines from the external contour pass.
    for x, y, w, h in boxes.copy():
        if w < width / 8 or h < height / 10:
            continue
        inside = joined[y+4:y+h-4, x+4:x+w-4]
        nested, _ = cv2.findContours(inside, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        for contour in nested:
            nx, ny, nw, nh = cv2.boundingRect(contour)
            if 0 < nx and 0 < ny and nx+nw < w-8 and ny+nh < h-8:
                boxes.append((x+4+nx, y+4+ny, nw, nh))
    boxes.sort(key=lambda b: (b[1], b[0]))
    regions = [dict(id=f"asset{i}", kind="slot", box=box) for i, box in enumerate(slots, 1)]
    for x, y, w, h in boxes:
        if w < 6 or h < 5 or w * h > width * height * 0.9:
            continue
        bounds = [max(0, x-4), max(0, y-4), min(width, x+w+4), min(height, y+h+4)]
        regions.append(dict(id=f"r{len(regions)+1}", kind="candidate", box=bounds))
    return regions


def measure(rgb, box):
    x, y, right, bottom = box
    if not (0 <= x < right <= rgb.shape[1] and 0 <= y < bottom <= rgb.shape[0]):
        raise ValueError(f"Region outside image: {box}")
    crop = rgb[y:bottom, x:right]
    border = np.concatenate((crop[0], crop[-1], crop[:, 0], crop[:, -1]))
    background = np.median(border, axis=0)
    distance = np.abs(crop.astype(np.float32) - background).max(axis=2)
    threshold, _ = cv2.threshold(distance.astype(np.uint8), 0, 255, cv2.THRESH_OTSU)
    mask = distance > max(14, threshold)
    if mask.sum() < 6:
        return {"review": "empty or low contrast"}
    left, top, w, h = cv2.boundingRect(mask.astype(np.uint8))
    color = np.median(crop[mask], axis=0).astype(int)
    result = dict(ink=[x+left, y+top, w, h], color="#%02X%02X%02X" % tuple(color))
    if left == 0 or top == 0 or left+w == right-x or top+h == bottom-y:
        result["review"] = "ink touches boundary; check crop or background"
    return result


def font_estimate(text, path, ink):
    # Measure the actual string, including punctuation and mixed scripts.
    font = ImageFont.truetype(path, 100)
    x0, y0, x1, y1 = font.getbbox(text)
    if x1 <= x0 or y1 <= y0:
        raise ValueError("Text needs visible glyphs")
    return round(100 * min(ink[2]/(x1-x0), ink[3]/(y1-y0)), 2)


def analyze(regions, source, rendered, font):
    ids = set()
    groups = {}
    results = []
    for region in regions:
        name = region["id"]
        kind = region["kind"]
        if not name or name in ids or kind not in {"candidate", "text", "figure", "shape", "slot"}:
            raise ValueError(f"Check region ID and kind: {name}, {kind}")
        ids.add(name)
        box = region["box"]
        row = dict(id=name, kind=kind, box=box)
        results.append(row)
        if kind == "slot":
            # A real paper figure may intentionally replace a generated placeholder.
            x, y, right, bottom = box
            if not (0 <= x < right <= source.shape[1] and 0 <= y < bottom <= source.shape[0]):
                raise ValueError(f"Bad slot: {box}")
            row["review"] = "verify source asset and frame against layout"
            if rendered is not None and "actual_box" in region:
                ax, ay, ar, ab = region["actual_box"]
                row["move_px"] = [x-ax, y-ay]
                row["size_delta_px"] = [right-x-(ar-ax), bottom-y-(ab-ay)]
            continue
        target = measure(source, box)
        row["target"] = target
        if "review" in target:
            row["review"] = target["review"]
            continue
        ink = target["ink"]
        face = region.get("font", font)
        if kind == "text" and face and region.get("text"):
            row["font_px"] = font_estimate(region["text"], face, ink)
            if region.get("group"):
                groups.setdefault(region["group"], []).append(row)
        if rendered is None or kind == "candidate":
            continue
        actual = measure(rendered, region.get("search", box))
        row["actual"] = actual
        if "review" in actual:
            row["review"] = actual["review"]
            continue
        dx, dy, dw, dh = [a-b for a, b in zip(ink, actual["ink"])]
        row["move_px"] = [dx, dy]
        row["size_delta_px"] = [dw, dh]
        if max(abs(dw)/ink[2], abs(dh)/ink[3]) > 0.15:
            row["review"] = "large size change; check wrapping, neighbors and asset identity"
    for rows in groups.values():
        size = median(r["font_px"] for r in rows)
        for row in rows:
            row["group_font_px"] = size
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("draft")
    parser.add_argument("out", type=Path)
    parser.add_argument("--regions", type=Path)
    parser.add_argument("--render")
    parser.add_argument("--font")
    parser.add_argument("--slot", type=int, nargs=4, action="append", default=[])
    args = parser.parse_args()
    source = read_image(args.draft)
    height, width = source.shape[:2]
    if args.regions:
        if args.slot:
            parser.error("Edit slots in the supplied regions file")
        plan = json.loads(args.regions.read_text(encoding="utf-8-sig"))
        if plan["canvas"] != [width, height]:
            parser.error("Plan canvas differs from draft")
        regions = plan["regions"]
    else:
        regions = candidates(source, args.slot)
        plan = dict(canvas=[width, height], regions=regions)
    rendered = None
    if args.render:
        if not args.regions or not regions or any(r["kind"] == "candidate" for r in regions):
            parser.error("Review and label all regions before comparison")
        rendered = read_image(args.render)
        rh, rw = rendered.shape[:2]
        if abs(rw * height - width * rh) > max(width, height):
            parser.error("Aspect ratios differ; check the slide canvas and padding")
        rendered = cv2.resize(rendered, (width, height), interpolation=cv2.INTER_AREA)
    results = analyze(regions, source, rendered, args.font)
    args.out.mkdir(parents=True, exist_ok=True)
    if not args.regions:
        with (args.out / "candidates.json").open("w", encoding="utf-8") as stream:
            json.dump(plan, stream, indent=2)
    report = dict(canvas=[width, height], measurements=results)
    (args.out / "measurements.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    preview = Image.fromarray(source)
    draw = ImageDraw.Draw(preview)
    for region in regions:
        x, y, right, bottom = region["box"]
        draw.rectangle((x, y, right-1, bottom-1), outline="magenta", width=2)
        draw.text((x, max(0, y-13)), region["id"], fill="black", stroke_fill="white", stroke_width=2)
    preview.save(args.out / "regions.png")
    if rendered is not None:
        Image.fromarray(cv2.absdiff(source, rendered)).save(args.out / "diff.png")
        Image.fromarray(cv2.addWeighted(source, .5, rendered, .5, 0)).save(args.out / "overlay.png")
    print(f"{len(results)} regions, {sum('review' in r for r in results)} flagged. Inspect visually.")


if __name__ == "__main__":
    main()
