"""Measure RapidOCR anchors and refine named objects on a private PowerPoint copy."""
import argparse
import json
import shutil
import unicodedata
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import cv2
from PIL import Image
from rapidocr_onnxruntime import RapidOCR

from slide_fit import analyze, read_image


def write(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def key(text):
    return "".join(unicodedata.normalize("NFKC", text).split())


def detect(engine, image, slots):
    height, width = image.shape[:2]
    lines, _ = engine(np.ascontiguousarray(image[:, :, ::-1]))
    boxes = []
    for points, text, confidence in lines or []:
        points = np.array(points)
        x, y = points.min(axis=0).astype(int).tolist()
        r, b = points.max(axis=0).astype(int).tolist()
        if any(left <= (x+r)/2 < right and top <= (y+b)/2 < bottom
               for left, top, right, bottom in slots):
            continue
        pad = max(5, round((b-y)*.16))
        box = [max(0,x-pad), max(0,y-pad), min(width,r+pad), min(height,b+pad)]
        boxes.append(dict(id=f"line{len(boxes)+1}", kind="text", text=text,
                          confidence=round(float(confidence), 4), box=box))
    return boxes


def match(region, lines):
    # Repeated strings are deliberately left to the reviewer.
    matches = [line for line in lines if key(line["text"]) == key(region["text"])]
    if len(matches) != 1 or matches[0]["confidence"] < .9 or region.get("confidence", 1) < .9:
        return None
    box = matches[0]["box"]
    x,y,r,b = region["box"]
    if abs(box[0]-x) > max(50, (r-x)*.25) or abs(box[1]-y) > max(40, b-y):
        return None
    return box


def evaluate(engine, slide, draft, regions, slots, folder, scale):
    folder.mkdir()
    height, width = draft.shape[:2]
    path = folder / "render.png"
    slide.Export(str(path.resolve()), "PNG", width, height)
    actual = read_image(path)
    if actual.shape != draft.shape:
        raise ValueError("PowerPoint returned unexpected render dimensions")
    Image.blend(Image.fromarray(draft), Image.fromarray(actual), .5).save(folder / "overlay.png")
    Image.fromarray(np.abs(draft.astype(np.int16)-actual).astype(np.uint8)).save(folder / "diff.png")
    lines = detect(engine, actual, slots) if any(
        r["kind"]=="text" and not r.get("reviewed_search") for r in regions) else []
    shapes = {}
    for shape in slide.Shapes:
        shapes.setdefault(shape.Name, []).append(shape)
    rows = []
    for item in regions:
        region = item.copy()
        name = region["id"]
        objects = shapes.get(name, [])
        if len(objects) != 1 or objects[0].Rotation != 0:
            rows.append(dict(id=name, review="missing, duplicate or rotated"))
            continue
        shape = objects[0]
        if region.get("equation_ink") and region["kind"] == "slot":
            region["kind"] = "figure"
        elif region["kind"] == "slot":
            region["actual_box"] = [round(z/scale) for z in
                (shape.Left, shape.Top, shape.Left+shape.Width, shape.Top+shape.Height)]
        elif region["kind"] == "text":
            search = region.get("reviewed_search") or match(region, lines)
            if (not search or not shape.HasTextFrame or
                    shape.TextFrame.TextRange.Text.strip() != region["text"].strip()):
                rows.append(dict(id=name, review="unmatched OCR or native text"))
                continue
            region["search"] = search
        else:
            rows.append(dict(id=name, review="manual object"))
            continue
        row = analyze([region], draft, actual, None)[0]
        if region.get("adjust") and "move_px" in row:
            if region["kind"] == "slot":
                role = region.get("frame_fit")
                if role:
                    supported = {"node":1, "group":6, "table":19, "chart":3}
                    if role not in supported or shape.Type != supported[role]:
                        row["review"] = "frame type mismatch"
                    elif max(map(abs,row["size_delta_px"])) <= 2:
                        row.pop("review",None)
                    elif role in ("chart","table") and region.get("resize") and all(
                        abs(delta) <= .08*dim for delta,dim in zip(row["size_delta_px"],
                        (shape.Width/scale,shape.Height/scale))):
                        row.pop("review",None)
                        row["resize"] = True
                    else:
                        row["review"] = "check frame dimensions"
                elif shape.Type == 13 and max(map(abs, row["size_delta_px"])) <= 2:
                    row.pop("review", None)
            elif region["kind"] == "text" and (shape.Type != 17 or shape.TextFrame.AutoSize != 0):
                row["review"] = "requires a fixed native text box"
            if max(map(abs, row["move_px"])) > .05*min(width,height):
                row["review"] = "offset exceeds safe range"
            if "review" not in row:
                row["error"] = sum(map(abs, row["move_px"])) + .5*sum(map(abs, row["size_delta_px"]))
        rows.append(row)
    write(folder / "rows.json", rows)
    return rows, shapes


def correct(rows, shapes, regions, scale, page):
    changed = False
    for row in rows:
        if not row.get("error"):
            continue
        name = row["id"]
        obj = shapes[name][0]
        dx, dy = row["move_px"]
        left, top = obj.Left + dx*scale, obj.Top + dy*scale
        w,h = obj.Width,obj.Height
        if row.get("resize"):
            x,y,r,b = row["box"]
            w,h = (r-x)*scale,(b-y)*scale
        if left < -.1 or top < -.1 or left+w > page[0]+.1 or top+h > page[1]+.1:
            continue
        if any(left < r*scale and x*scale < left+w and top < b*scale and y*scale < top+h
               for x,y,r,b in regions[name].get("avoid",[])):
            continue
        if regions[name].get("fit_font") and row["kind"] == "text":
            text = obj.TextFrame.TextRange
            size = text.Font.Size
            ratio = row["target"]["ink"][2] / row["actual"]["ink"][2]
            new = round(size*ratio*2)/2
            if size > 0 and .92 <= ratio <= 1.08 and new != size and obj.TextFrame.WordWrap == 0:
                text.Font.Size = new
                changed = True
        if row.get("resize"):
            obj.Width,obj.Height = w,h
            changed = True
        if dx or dy:
            obj.Left, obj.Top = left, top
            changed = True
    return changed


def run(args, engine, draft, regions, slots):
    from win32com.client import DispatchEx
    if args.deck.suffix.lower() != ".pptx":
        raise ValueError("Use a newly authored .pptx")
    with ZipFile(args.deck) as archive:
        if any("vbaproject" in x.lower() for x in archive.namelist()):
            raise ValueError("Macro-containing deck")
    evidence = []
    for file in args.evidence:
        from dense_check import audit
        spec = json.loads(file.read_text(encoding="utf-8-sig"))
        if spec.get("slide", 1) != args.slide:
            raise ValueError("Evidence slide mismatch")
        audit(args.deck, spec)
        evidence.append(spec)
    guarded = any(r.get("frame_fit") for r in regions)
    if guarded and not evidence:
        raise ValueError("Reviewed frame fitting requires --evidence")
    def visual(folder):
        # Low-pass residual gives less weight to subpixel text antialiasing.
        rendered = read_image(folder / "render.png")
        return round(float(cv2.absdiff(cv2.GaussianBlur(rendered,(15,15),4),
                                       cv2.GaussianBlur(draft,(15,15),4)).mean()),5)
    for region in regions:
        if not region.get("frame_fit"):
            continue
        role=region["frame_fit"]
        key=region["id"]
        def supported(d):
            if role=="node":return key in d.get("nodes",{})
            if role=="group":return key in d.get("groups",{}) or key in d.get("layers",[])
            if role=="table":return ("table" in d and d.get("table_id","metrics")==key) or key in d.get("layers",[])
            if role=="chart":return "series" in d and d.get("chart_id","curve")==key
            return False
        if region["kind"]!="slot" or region.get("equation_ink") or not any(map(supported,evidence)):
            raise ValueError("Missing matching evidence for frame "+key)
    indexed = {r["id"]: r for r in regions}
    if len(indexed) != len(regions) or not indexed:
        raise ValueError("Expected unique, nonempty region list")
    local = args.out / "input.pptx"
    shutil.copyfile(args.deck, local)
    app = DispatchEx("PowerPoint.Application")
    if app.Name != "Microsoft PowerPoint":
        raise RuntimeError("Microsoft PowerPoint required")
    deck = app.Presentations.Open(str(local.resolve()), False, False, False)
    history = []
    try:
        page = deck.PageSetup.SlideWidth, deck.PageSetup.SlideHeight
        scale = page[0] / draft.shape[1]
        if abs(page[1]/scale - draft.shape[0]) > 1:
            raise ValueError("Draft and slide aspect ratios differ")
        slide = deck.Slides(args.slide)
        best = None
        for iteration in range(args.passes+1):
            folder = args.out / f"pass{iteration}"
            rows, shapes = evaluate(engine, slide, draft, regions, slots, folder, scale)
            errors = {r["id"]:r["error"] for r in rows if "error" in r}
            if best is None and not errors:
                raise ValueError("No adjustable matches. Inspect pass0/rows.json and the reviewed plan.")
            accepted = best is None or (errors.keys() == best.keys() and
                sum(errors.values()) < sum(best.values()) and
                all(errors[k] <= best[k]+2 for k in errors))
            score = visual(folder)
            if guarded and best is not None and score > best_visual + .01:
                accepted = False
            history.append(dict(iteration=iteration, errors=errors, accepted=accepted, blurred_mae=score))
            if not accepted:
                break
            best_visual = score
            best = errors
            saved = folder / "deck.pptx"
            deck.SaveCopyAs(str(saved.resolve()), 24)
            if iteration == args.passes or not correct(rows, shapes, indexed, scale, page):
                break
    finally:
        deck.Saved = True
        deck.Close()
    check = app.Presentations.Open(str(saved.resolve()), True, False, False)
    try:
        final, _ = evaluate(engine, check.Slides(args.slide), draft, regions, slots,
                            args.out / "verified", scale)
        if args.plate:
            # Hide objects only in the read-only verification instance, after saving.
            test = check.Slides(args.slide)
            for obj in test.Shapes:
                obj.Visible = False
            path = args.out / "verified" / "background.png"
            test.Export(str(path.resolve()), "PNG", draft.shape[1], draft.shape[0])
            background = read_image(path)
            delta = np.abs(background.astype(np.int16)-read_image(args.plate))
            hits = detect(engine, background, [])
            residue = int((delta.max(axis=2) > 25).sum())
            write(args.out / "verified" / "background.json",
                  dict(mean_delta=float(delta.mean()), changed_pixels=residue, ocr=hits))
            if hits or residue > .001*delta.shape[0]*delta.shape[1]:
                raise ValueError("Check hidden-layer render for residual objects")
    finally:
        check.Saved = True
        check.Close()
    actual = {r["id"]:r["error"] for r in final if "error" in r}
    write(args.out / "history.json", dict(history=history, verified=actual, blurred_mae=visual(args.out / "verified")))
    if actual != best or (guarded and visual(args.out / "verified") > best_visual + .01):
        raise RuntimeError("Reopened deck differs from the accepted render; inspect verified/")
    for spec in evidence:
        audit(saved, spec)
    shutil.copyfile(saved, args.out / "result.pptx")
    print("Verified", len(actual), "adjustable objects.", "Inspect remaining regions and renders.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("draft")
    parser.add_argument("out", type=Path)
    parser.add_argument("--slot", nargs=4, action="append", type=int, default=[])
    parser.add_argument("--plan", type=Path)
    parser.add_argument("--deck", type=Path)
    parser.add_argument("--evidence", type=Path, action="append", default=[])
    parser.add_argument("--plate", type=Path)
    parser.add_argument("--slide", type=int, default=1)
    parser.add_argument("--passes", type=int, choices=range(1, 6), default=3)
    args = parser.parse_args()
    if bool(args.deck) != bool(args.plan) or args.slide < 1 or (args.deck and args.slot):
        parser.error("Use --slot for detection or --deck and --plan for calibration")
    if args.evidence and not args.deck:
        parser.error("--evidence requires --deck and --plan")
    draft = read_image(args.draft)
    canvas = list(draft.shape[1::-1])
    args.out.mkdir(parents=True, exist_ok=False)
    engine = RapidOCR(intra_op_num_threads=3, inter_op_num_threads=1)
    if args.deck:
        plan = json.loads(args.plan.read_text(encoding="utf-8-sig"))
        if plan["canvas"] != canvas:
            parser.error("Plan canvas mismatch")
        regions = plan["regions"]
        slots = [r["box"] for r in regions if r["kind"] == "slot"]
        run(args, engine, draft, regions, slots)
    else:
        regions = detect(engine, draft, args.slot)
        regions.extend(dict(id=f"asset{i}", kind="slot", box=b)
                       for i,b in enumerate(args.slot, 1))
        write(args.out / "plan.json", dict(canvas=canvas, regions=regions))


if __name__ == "__main__":
    main()
