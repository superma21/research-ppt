"""Measure panel boundaries separately from ink. Only propose, never paint the draft."""
import argparse
import hashlib
import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw

from panel_core import figedit
from panel_core.img2ppt import mode_color, remove_regions
from slide_fit import read_image


def hexcolor(rgb):
    return "#%02X%02X%02X" % tuple(rgb)


def palette(rgb, step, limit):
    """Two quantizations keep near-white panels distinct from the page."""
    sample = rgb[::max(1, rgb.shape[0] // 1000), ::max(1, rgb.shape[1] // 1600)]
    pixels = sample.reshape(-1, 3)
    q = (pixels // step).astype(np.int32)
    n = 256 // step
    keys = (q[:, 0] * n + q[:, 1]) * n + q[:, 2]
    counts = np.bincount(keys)
    return [mode_color(pixels[keys == k]).astype(float)
            for k in np.argsort(-counts)[:limit] if counts[k] >= 24]


def mask_content(rgb, regions):
    h, w = rgb.shape[:2]
    excluded = np.zeros((h, w), np.uint8)
    sample = rgb.copy()
    for region in regions:
        if region["kind"] not in ("slot", "text", "figure"):
            continue
        x, y, r, b = region["box"]
        if not (0 <= x < r <= w and 0 <= y < b <= h):
            raise ValueError("Invalid content bounds: " + region["id"])
        excluded[y:b, x:r] = 1
        if region["kind"] != "text":
            continue
        # Inpaint isolated ink only on a measurement copy. Raw edges remain authoritative.
        margin = 4
        if min(x, y, w-r, h-b) < margin:
            continue
        patch = sample[y-margin:b+margin, x-margin:r+margin]
        mask = np.zeros(patch.shape[:2], np.uint8)
        mask[margin:-margin, margin:-margin] = 255
        rim = patch[mask == 0]
        bg = mode_color(rim)
        if np.percentile(abs(rim.astype(int)-bg).max(axis=1), 90) <= 8:
            patch[:] = remove_regions(patch, mask, ring_kernel=7, inpaint_radius=2)
    return sample, excluded


def radius_from_corners(mask):
    """Fit four outer contours to circular arcs at pixel centers. Ignore isolated notches."""
    h, w = mask.shape
    limit = min(w, h) // 2
    if limit < 2:
        return 0, 0
    # The first occupied row/column for each strip determines the outer arc.
    sides = []
    for oriented in (mask, mask[::-1], mask[:, ::-1], mask[::-1, ::-1]):
        corner = oriented[:limit, :limit]
        for block in (corner, corner.T):
            sides.append(np.where(block.any(axis=0), block.argmax(axis=0), limit))
    boundary = np.median(sides, axis=0)
    z = np.arange(limit, dtype=float) + .5
    def best(radii):
        r = radii[:, None]
        expected = r - np.sqrt(np.maximum(0, r*r - np.maximum(0, r-z)**2))
        residual = np.minimum(abs(np.floor(expected+.5)-boundary), 4).sum(axis=1)
        return int(radii[residual.argmin()])
    stride = max(1, limit // 80)
    guess = best(np.arange(0, limit+1, stride))
    radius = best(np.arange(max(0, guess-stride), min(limit, guess+stride)+1))
    disagreement = float(np.percentile(abs(np.asarray(sides)-boundary), 95))
    return radius, round(disagreement, 2)


def sample_interior(clean, excluded, children):
    """img2ppt-lite two-inset sampling, excluding OCR, exhibits and children."""
    h, w = clean.shape[:2]
    allowed = excluded == 0
    for x, y, r, b in children:
        allowed[max(0,y-2):b+2, max(0,x-2):r+2] = False
    best = None
    for shrink in (.14, .32, .06):
        dx, dy = max(1,round(w*shrink)), max(1,round(h*shrink))
        inner = np.s_[dy:h-dy, dx:w-dx]
        pixels = clean[inner][allowed[inner]]
        if len(pixels) < 32:
            continue
        color = mode_color(pixels)
        distance = abs(pixels.astype(np.int16)-color).max(axis=1)
        support = float((distance <= 6).mean())
        if best is None or support > best[1]:
            best = color, support
        if support >= .9:
            break
    return best if best else (None, 0)


def border_runs(patch, fill):
    """Look for a narrow contrasting band on at least three sides."""
    bands = []
    for a in (patch, patch[::-1], patch.transpose(1,0,2), patch.transpose(1,0,2)[::-1]):
        h, w = a.shape[:2]
        n = min(24, max(3, h//4))
        stripes = np.median(a[:n, w//3:w-w//3], axis=1)
        diff = np.abs(stripes-fill).max(axis=1)
        match = np.flatnonzero(diff <= 8)
        if len(match) and 0 < match[0] < n and diff[0] > 10:
            # An antialiased stroke can span two differently shaded rows.
            bands.append((int(match[0]), stripes[diff[:match[0]].argmax()]))
    if len(bands) < 3:
        return 0, None
    thickness = np.median([v[0] for v in bands])
    colors = np.array([v[1] for v in bands])
    center = np.median(colors, axis=0)
    if (abs(colors-center).max(axis=1) <= 12).sum() < 3:
        return 0, None
    return float(thickness), np.rint(center).astype(np.uint8)


def snap_edges(rgb, box, reach=4):
    """Trace in from a flat exterior. Measure all four sides independently."""
    l,t,r,b=box
    edges=[]
    for plane, pos, a, z, reverse in (
        (rgb.transpose(1,0,2),l,t,b,False), (rgb,t,l,r,False),
        (rgb.transpose(1,0,2),r,t,b,True), (rgb,b,l,r,True)):
        if pos-reach < 0 or pos+reach > plane.shape[0]:
            return None
        inset = (z-a)//3
        strip=plane[pos-reach:pos+reach,a+inset:z-inset]
        if reverse:
            strip=strip[::-1]
        profile=np.median(strip,axis=1)
        diff=abs(profile-profile[0]).max(axis=1)
        hits=np.flatnonzero(diff>=max(4, min(35, .45*diff.max())))
        if not len(hits) or hits[0]<2:
            return None
        edges.append(int(pos+(reach-hits[0] if reverse else hits[0]-reach)))
    return edges


def outlined_candidates(rgb):
    gray=cv2.cvtColor(rgb,cv2.COLOR_RGB2GRAY)
    edges=cv2.Canny(gray,12,32)
    contours,_=cv2.findContours(edges,cv2.RETR_LIST,cv2.CHAIN_APPROX_SIMPLE)
    seen=set()
    for contour in contours:
        x,y,w,h=cv2.boundingRect(contour)
        if min(w,h)<18 or w*h>.75*gray.size or (x,y,w,h) in seen:
            continue
        seen.add((x,y,w,h))
        if cv2.contourArea(contour)<.86*w*h:
            continue
        box=snap_edges(rgb,[x,y,x+w,y+h])
        if box is None:
            continue
        l,t,r,b=box
        yield dict(bbox=[l,t,r-l,b-t],area=(r-l)*(b-t),confidence=.83)


def broken_outlines(rgb):
    """Recover gapped borders from repeated, same-color edge runs on all sides."""
    gray=cv2.cvtColor(rgb,cv2.COLOR_RGB2GRAY)
    edge=cv2.Canny(gray,40,90)
    pad=max(3,min(9,round(gray.shape[1]/256)))
    joined=cv2.dilate(edge,np.ones((2*pad+1,2*pad+1),np.uint8))
    contours,_=cv2.findContours(joined,cv2.RETR_LIST,cv2.CHAIN_APPROX_SIMPLE)
    for contour in contours:
        x,y,w,h=cv2.boundingRect(contour)
        if min(w,h)<60 or cv2.contourArea(contour)<w*h*.80:
            continue
        l,t,r,b=x+pad,y+pad,x+w-pad,y+h-pad
        candidates=[]
        for plane,pos,a,z,reverse in (
            (rgb.transpose(1,0,2),l,t,b,False),(rgb,t,l,r,False),
            (rgb.transpose(1,0,2),r,t,b,True),(rgb,b,l,r,True)):
            if pos<2 or pos+4>plane.shape[0]:
                break
            band=plane[pos-2:pos+3,a+(z-a)//4:z-(z-a)//4]
            if reverse:
                band=band[::-1]
            for k,line in enumerate(band):
                center=mode_color(line)
                far=abs(line.astype(int)-center).max(axis=1)>30
                if .18<far.mean()<.85 and (far[1:]!=far[:-1]).sum()>=4:
                    other=mode_color(line[far])
                    outside=np.median(band[0],axis=0)
                    ink=max((center,other),key=lambda c: abs(c-outside).max())
                    matches=abs(band.astype(int)-ink).max(axis=2)<=12
                    thick=int((matches.mean(axis=1)>.18).sum())
                    candidates.append((pos+3-k if reverse else pos-2+k,ink,thick))
                    break
        if len(candidates)!=4:
            continue
        colors=np.asarray([q[1] for q in candidates])
        common=np.median(colors,axis=0)
        if abs(colors-common).max()>18:
            continue
        l,t,r,b=[q[0] for q in candidates]
        yield dict(bbox=[l,t,r-l,b-t],area=(r-l)*(b-t),confidence=.81,
                   dashed=True,stroke=hexcolor(common.astype(np.uint8)),
                   stroke_width=float(np.median([q[2] for q in candidates])))


def smooth_strip(rgb, box):
    """Avoid returning a quantization band across a smooth gradient as a panel."""
    x,y,w,h=box
    if max(w,h)<5*min(w,h):
        return False
    if h>w:
        rgb=rgb.transpose(1,0,2)
        x,y,w,h=y,x,h,w
    if y==0 or y+h>=len(rgb):
        return False
    profile=np.median(rgb[y-1:y+h+1,x+w//4:x+w-w//4],axis=1)
    return max(abs(profile[1]-profile[0]).max(),abs(profile[-2]-profile[-1]).max())<4


def describe(rgb, clean, excluded, row, rows, regions):
    x, y, w, h = row["bbox"]
    r, b = x+w, y+h
    children = [(a-x, c-y, a-x+u, c-y+v) for item in rows if item["parent"] == row["id"]
                for a, c, u, v in [item["bbox"]]]
    patch = rgb[y:b, x:r]
    fill, support = sample_interior(clean[y:b, x:r], excluded[y:b, x:r], children)
    flags = []
    if fill is None:
        fill = mode_color(patch.reshape(-1,3))
    if support < .82:
        flags.append("nonuniform or obscured fill: inspect gradient, alpha, overlap")
    width, stroke = border_runs(patch, fill)
    if row.get("dashed"):
        flags.append("confirm dash spacing, corner radius, transparency and shadow")
        width=row["stroke_width"]
        stroke=np.frombuffer(bytes.fromhex(row["stroke"][1:]),np.uint8)
    if row.get("stroke") and not width:
        flags.append("outline width uncertain")
    edge = stroke if width else fill
    distance = abs(patch.astype(np.int16)-edge).max(axis=2)
    if min(x,y,rgb.shape[1]-r,rgb.shape[0]-b)>=2:
        exterior=np.concatenate((rgb[y-2,x:r],rgb[b+1,x:r],rgb[y:b,x-2],rgb[y:b,r+1]))
        outside=mode_color(exterior)
        contrast=abs(edge.astype(int)-outside).max()
    else:
        contrast=0
    mask = distance <= (max(2,contrast*.50) if contrast else (10 if width else 5))
    radius, variation = radius_from_corners(mask)
    if width and radius <= width/2+.5:
        radius=0
    if variation > 2:
        flags.append("corners disagree: inspect asymmetric shape or occlusion")
    if not contrast and width==0:
        flags.append("no confirmed contrast with exterior")
    # Assign content only to the smallest containing panel.
    children_boxes = [[u+x, v+y, a+x, c+y] for u,v,a,c in children]
    content, ids = list(children_boxes), []
    for reg in regions:
        if reg["kind"] not in ("text", "slot", "figure"):
            continue
        l,t,u,v = reg["box"]
        if x <= l and y <= t and r >= u and b >= v:
            if not any(l>=p and t>=q and u<=s and v<=z for p,q,s,z in children_boxes):
                ids.append(reg["id"])
                content.append([l,t,u,v])
        elif max(x,l)<min(r,u) and max(y,t)<min(b,v):
            flags.append("crosses "+reg["id"])
    padding = None
    if content:
        a = np.asarray(content)
        padding = [int(a[:,0].min()-x),int(a[:,1].min()-y),int(r-a[:,2].max()),int(b-a[:,3].max())]
    result=dict(id=row["id"], parent=row["parent"], box=[x,y,r,b], radius=radius,
                fill=hexcolor(fill), stroke=hexcolor(stroke) if width else None,
                stroke_px=width, content=ids, padding=padding, support=round(support,3),
                flags=flags, action="review")
    if row.get("dashed"):
        result["dash"]="dash"
        result["radius"]=0  # Intermittent strokes cannot establish continuous corners.
    return result


def detect(rgb, regions=(), hints=()):
    h,w = rgb.shape[:2]
    clean, excluded = mask_content(rgb, regions)
    # Never use the text-removed measurement copy as evidence for a new edge.
    raw = list(outlined_candidates(rgb)) + list(broken_outlines(rgb))
    for step, tol, n in ((4, 5, 14), (16, 22, 10)):
        colors = palette(rgb, step, n)
        segments, blobs = figedit.collect_segments(rgb, colors, tol)
        outlines, _ = figedit.build_rectangles(rgb, segments)
        raw.extend(outlines + blobs)
    valid = []
    for item in raw:
        x,y,u,v = item["bbox"]
        if x<0 or y<0 or x+u>w or y+v>h or smooth_strip(rgb,item["bbox"]):
            continue
        if any(l <= x+1 and t <= y+1 and r >= x+u-1 and b >= y+v-1
               for reg in regions if reg["kind"] in ("text","slot","figure")
               for l,t,r,b in [reg["box"]]):
            continue
        valid.append(item)
    for x,y,r,b in hints:
        if not (0<=x<r<=w and 0<=y<b<=h and min(r-x,b-y)>=8):
            raise ValueError("Bad hint bounds")
        valid.append(dict(bbox=[x,y,r-x,b-y], area=(r-x)*(b-y), confidence=1.0))
    # Prefer the full outline over an inset fill separated by a thin stroke.
    ranked = sorted(figedit.dedupe_fills(valid),key=lambda q: -q["bbox"][2]*q["bbox"][3])
    rows = []
    for item in ranked:
        x,y,u,v = item["bbox"]
        if any(0 <= min(gaps) and max(gaps) <= 6
               for p in rows for l,t,m,n in [p["bbox"]]
               for gaps in [(x-l,y-t,l+m-x-u,t+n-y-v)]):
            continue
        item["id"] = f"panel{len(rows)+1:03d}"
        rows.append(item)
    figedit.nest(rows)
    return [describe(rgb, clean, excluded, row, rows, regions) for row in rows]


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("draft", type=Path)
    cli.add_argument("out", type=Path)
    cli.add_argument("--plan", type=Path, help="Current reviewed OCR / protected regions")
    cli.add_argument("--hint", type=int, nargs=4, action="append", default=[], metavar=("L","T","R","B"))
    args = cli.parse_args()
    rgb = read_image(args.draft)
    canvas = list(rgb.shape[1::-1])
    plan = json.loads(args.plan.read_text("utf-8-sig")) if args.plan else dict(canvas=canvas, regions=[])
    if plan["canvas"] != canvas:
        cli.error("Plan canvas mismatch")
    panels = detect(rgb, plan["regions"], args.hint)
    args.out.mkdir(parents=True, exist_ok=False)
    spec = dict(canvas=canvas, source_sha256=hashlib.sha256(args.draft.read_bytes()).hexdigest(),
                panels=panels)
    (args.out/"candidates.json").write_text(json.dumps(spec,indent=2,ensure_ascii=False),encoding="utf8")
    im = Image.fromarray(rgb)
    draw = ImageDraw.Draw(im)
    for p in panels:
        l,t,r,b=p["box"]
        color = "#E46600" if p["flags"] else "#00A17D"
        draw.rounded_rectangle([l,t,r-1,b-1],p["radius"],outline=color,width=2)
        draw.text((l+2,max(0,t-13)),p["id"]+" r"+str(p["radius"]),fill=color,stroke_width=1,stroke_fill="white")
    im.save(args.out/"overlay.png")
    print(f"{len(panels)} candidates, {sum(bool(p['flags']) for p in panels)} flagged. Review overlay.png and candidates.json.")


if __name__ == "__main__":
    main()
