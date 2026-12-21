"""Separate reviewed illustration slots from a clean background plate."""
import argparse
import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image
from rapidocr_onnxruntime import RapidOCR

from slide_fit import read_image


def matte(pixels, plate, exclude):
    # A soft mask preserves faint shadows and light rays. Decontaminate edges
    # by solving the compositing equation against the supplied clean plate.
    delta = pixels - plate
    distance = np.max(np.abs(delta), axis=2)
    strong = ((distance > 32) & ~exclude).astype(np.uint8)
    contours, _ = cv2.findContours(strong, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    solid = np.zeros_like(strong)
    for contour in contours:
        if cv2.contourArea(contour) > 100:
            cv2.drawContours(solid, [contour], -1, 1, cv2.FILLED)
    smooth = cv2.GaussianBlur(distance, (0,0), 1.6)
    strength = np.maximum(smooth, distance * .72)
    alpha = np.maximum(solid, np.clip((strength-12)/22, 0, 1))
    # Minimum opacity needed for a valid foreground RGB color.
    capacity = np.where(delta > 0, 255-plate, plate)
    floor = np.max(np.abs(delta)/np.maximum(capacity, 1), axis=2)
    alpha = np.maximum(alpha, floor * np.clip((strength-12)/10, 0, 1))
    alpha[exclude] = 0
    fade = np.maximum(solid, np.clip((strength-12)/18, 0, 1))
    rgb = plate + delta * (fade / np.maximum(alpha, 1/255))[:, :, None]
    rgb[alpha == 0] = 0
    return np.dstack((rgb, 255*alpha)).clip(0, 255).round().astype(np.uint8)


def grid_samples(region, image, omitted):
    """Sample cell interiors only. A null cell has no reliable observed color."""
    rows, cols = region["grid"]
    if not (1 <= rows <= 256 and 1 <= cols <= 256):
        raise ValueError("Bad grid size")
    x,y,w,h = cv2.boundingRect(np.array(region["polygon"],np.int32))
    if set(map(tuple,region["polygon"])) != {(x,y),(x+w-1,y),(x+w-1,y+h-1),(x,y+h-1)}:
        raise ValueError("Grid must be axis-aligned")
    values = []
    for j in range(rows):
        line = []
        for i in range(cols):
            roi = np.s_[y+round((j+.18)*h/rows):y+round((j+.82)*h/rows),
                        x+round((i+.18)*w/cols):x+round((i+.82)*w/cols)]
            pixels = image[roi][~omitted[roi]]
            line.append("%02X%02X%02X" % tuple(np.median(pixels,axis=0).astype(int))
                        if len(pixels) >= max(4, omitted[roi].size*.3) else None)
        values.append(line)
    return values


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("source", "plate", "plan", "out"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    plan = json.loads(args.plan.read_text(encoding="utf-8-sig"))
    image = read_image(args.source).astype(np.float32)
    plate = read_image(args.plate).astype(np.float32)
    height, width = image.shape[:2]
    if image.shape != plate.shape or plan["canvas"] != [width, height]:
        parser.error("Register the source, plate and plan to one canvas")
    exclude = np.zeros((height, width), bool)
    assets = []
    for region in plan["regions"]:
        x,y,r,b = region["box"]
        if not (0 <= x < r <= width and 0 <= y < b <= height):
            parser.error("Bad bounds for " + region["id"])
        if region.get("extract"):
            if region["kind"] != "slot":
                parser.error("Only approved illustration slots can be extracted")
            assets.append(region)
        else:
            exclude[y:b, x:r] = True
    if not assets or len({r["id"] for r in assets}) != len(assets):
        parser.error("Supply unique illustration slots marked extract")
    ordered = any("z" in a for a in assets)
    if ordered:
        if any(type(a.get("z")) is not int or "polygon" not in a for a in assets) or len({a["z"] for a in assets}) != len(assets):
            parser.error("Supply distinct integer z and reviewed opaque polygons for every layer")
        assets.sort(key=lambda a: -a["z"])
    args.out.mkdir(parents=True, exist_ok=False)
    engine = RapidOCR(intra_op_num_threads=3, inter_op_num_threads=1)
    lines, _ = engine(str(args.plate))
    report = {"plate_text": [line[1] for line in lines or []], "assets": []}
    composite = Image.fromarray(plate.astype(np.uint8)).convert("RGBA")
    occupied = np.zeros_like(exclude)
    for i, region in enumerate(assets, 1):
        x,y,r,b = region["box"]
        roi = np.s_[y:b, x:r]
        layer = matte(image[roi], plate[roi], exclude[roi])
        if "polygon" in region:
            polygon = np.array(region["polygon"], np.int32) - [x,y]
            if ordered and (len(polygon)<3 or np.any(polygon<0) or np.any(polygon >= [r-x,b-y])):
                raise ValueError("Polygon outside crop: "+region["id"])
            keep = np.zeros(layer.shape[:2], np.uint8)
            cv2.fillPoly(keep, [polygon.astype(np.int32)], 1)
            layer[keep == 0] = 0
        hidden = 0
        if ordered:
            hidden = int(((layer[:,:,3] > 0) & occupied[roi]).sum())
            layer[occupied[roi]] = 0
        opaque = layer[:,:,3] > 127
        if not opaque.any():
            raise ValueError(f"No distinct foreground in {region['id']}")
        filename = f"layer{i:02}.png"
        Image.fromarray(layer).save(args.out / filename)
        border = np.concatenate((opaque[0], opaque[-1], opaque[:,0], opaque[:,-1]))
        report["assets"].append(dict(id=region["id"], box=region["box"], file=filename,
            z=region.get("z"), occluded_px=hidden, overlap_px=int((occupied[roi] & opaque).sum()), edge_px=int(border.sum())))
        if "grid" in region:
            if not ordered or len(region["polygon"]) != 4:
                raise ValueError("Grid requires ordered rectangular polygons")
            report["assets"][-1]["cells"] = grid_samples(region,image,occupied | exclude)
        composite.alpha_composite(Image.fromarray(layer), (x,y))
        occupied[roi] |= (keep > 0) if ordered else opaque
    if ordered:
        composite.save(args.out / "recomposed.png")
        error = np.abs(np.asarray(composite)[:,:,:3]-image).max(axis=2)
        valid = occupied & ~exclude
        report["recomposition"] = dict(pixels=int(valid.sum()), above25=int((valid & (error>25)).sum()),
                                       mae=float(error[valid].mean()))
        report["assets"].reverse()
        report["mode"] = "visible fragments only, back to front"
    (args.out / "layers.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    if report["plate_text"] or any(a["overlap_px"] or a["edge_px"] for a in report["assets"]):
        raise SystemExit("Inspect plate text, overlaps or clipped edges in layers.json")


if __name__ == "__main__":
    main()
