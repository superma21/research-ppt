"""Choose local frame and radius corrections using real PowerPoint exports."""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import shutil

import numpy as np

from shape_detect import snap_edges, read_image
from shape_native import selected, insert, audit, check


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def dump(path,data):
    path.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding="utf-8")


def band(frame, canvas, excluded):
    """Freeze scoring regions at reference coordinates, including all four corners."""
    w,h=canvas
    x,y,r,b=map(round,frame["box"])
    depth=round(frame.get("stroke_px",0))+5
    l,t,u,v=max(0,x-depth),max(0,y-depth),min(w,r+depth),min(h,b+depth)
    use=excluded[t:v,l:u]==0
    yy,xx=np.ogrid[t:v,l:u]
    dx=np.minimum(xx-x,r-1-xx)
    dy=np.minimum(yy-y,b-1-yy)
    radius=frame.get("radius",0)
    extent=max(radius) if isinstance(radius,list) else radius
    use &= (np.minimum(dx,dy)<depth)|((dx<=extent+2)&(dy<=extent+2))
    return np.s_[t:v,l:u],use


def scores(reference,render,bands):
    check(reference.shape==render.shape, "Export size differs from reference")
    difference=np.abs(reference.astype(np.int16)-render)
    return [round(float(difference[sl][use].mean()),8) if use.any() else None for sl,use in bands]


def safe(f):
    return (f.get("fit") is True and not f.get("flags") and not isinstance(f.get("radius"),list)
            and not any(key in f for key in ("path","ellipse","gradient","shadow"))
            and f.get("dash","solid")=="solid" and f.get("opacity",1)==1)


def adjusted(f, source, rendered, operation):
    result=copy.deepcopy(f)
    if not safe(f):
        return result
    if operation in ("edges","half"):
        box=list(map(round,f["box"]))
        first=snap_edges(source,box,reach=6)
        second=snap_edges(rendered,box,reach=6)
        if first and second:
            delta=[a-b for a,b in zip(first,second)]
            factor=.5 if operation=="half" else 1
            proposed=[a+factor*d for a,d in zip(f["box"],delta)]
            x,y,r,b=proposed
            if (max(map(abs,delta))<=2 and 0<=x<r<=source.shape[1] and 0<=y<b<=source.shape[0]
                    and min(r-x,b-y)>f.get("stroke_px",0)+1):
                result["box"]=proposed
    elif operation=="join":
        if not f.get("radius") and f.get("stroke_px") and "join" not in f:
            result["join"]="round"
    elif f.get("radius",0)>1:
        x,y,r,b=f["box"]
        result["radius"]=min(min(r-x,b-y)/2,max(1,f["radius"]+operation))
    return result


def fit(base, draft, manifest, out, plan=None, after=None):
    from win32com.client import DispatchEx
    spec=json.loads(manifest.read_text("utf-8-sig"))
    check(digest(draft)==spec["source_sha256"],"Selected draft changed")
    source=read_image(draft)
    check(spec["canvas"]==list(source.shape[1::-1]),"Draft dimensions changed")
    frames=selected(spec)
    excluded=np.zeros(source.shape[:2],np.uint8)
    if plan:
        obj=json.loads(plan.read_text("utf-8-sig"))
        check(obj["canvas"]==spec["canvas"],"Region plan canvas mismatch")
        for reg in obj["regions"]:
            if reg["kind"] in ("text","slot","figure"):
                l,t,r,b=reg["box"]
                excluded[t:b,l:r]=1
    bands=[band(f,spec["canvas"],excluded) for f in frames]
    out.mkdir(parents=True,exist_ok=False)
    app=DispatchEx("PowerPoint.Application")
    check(app.Name=="Microsoft PowerPoint","PowerPoint required")
    log=[]
    def render(label,version):
        file=out/(label+".pptx")
        img=out/(label+".png")
        insert(base,version,file,after)
        doc=app.Presentations.Open(str(file.resolve()),True,False,False)
        try:
            doc.Slides(1).Export(str(img.resolve()),"PNG",*spec["canvas"])
        finally:
            doc.Close()
        actual=read_image(img)
        local=scores(source,actual,bands)
        global_mae=float(np.abs(source.astype(np.int16)-actual).mean())
        log.append(dict(label=label,mae=global_mae,local=local,
                        params=[(f["box"],f.get("radius"),f.get("join")) for f in selected(version)]))
        dump(out/"trials.json",log)
        return actual,local,global_mae
    first,initial,initial_global=render("initial",spec)
    best=copy.deepcopy(spec)
    best_local=initial.copy()
    for label,operation in (("edges","edges"),("half","half"),("less",-1),("more",1)):
        trial=copy.deepcopy(spec)
        for i,f in enumerate(selected(trial)):
            if initial[i] and safe(f):
                f.update(adjusted(f,source,first,operation))
        if trial==spec:
            continue
        _,local,_=render(label,trial)
        for i,(f,proposal) in enumerate(zip(selected(best),selected(trial))):
            if proposal!=frames[i] and local[i] is not None and local[i]<best_local[i]:
                f.update(proposal)
                best_local[i]=local[i]
    # Compare line joins only on the winning subpixel grid.
    trial=copy.deepcopy(best)
    for f,v in zip(selected(trial),best_local):
        if v:
            f.update(adjusted(f,source,first,"join"))
    if trial!=best:
        _,local,_=render("join",trial)
        for i,(f,proposal) in enumerate(zip(selected(best),selected(trial))):
            if proposal!=f and local[i] is not None and local[i]<best_local[i]:
                f.update(proposal)
                best_local[i]=local[i]
    accepted="initial"
    final=initial
    if best!=spec:
        _,recheck,global_mae=render("combined",best)
        if global_mae<initial_global and all(x is None or x<=y for x,y in zip(recheck,initial)):
            accepted="combined"
            final=recheck
    result=best if accepted=="combined" else spec
    for ext,stem in (("pptx","result"),("png","render")):
        shutil.copyfile(out/f"{accepted}.{ext}",out/f"{stem}.{ext}")
    audit(out/"result.pptx",result)
    dump(out/"panels.json",result)
    report=dict(accepted=accepted,ids=[f["id"] for f in frames],initial=initial,final=final,
                review=[f["id"] for f,v in zip(frames,final) if v is None or v>2 or f.get("flags")])
    dump(out/"report.json",report)
    print(f"{accepted}: {sum(x!=y for x,y in zip(initial,final))} improved, "
          f"{len(report['review'])} flagged. Check report.json and actual images.")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("base","draft","manifest","out"):
        p.add_argument(name,type=Path)
    p.add_argument("--plan",type=Path)
    p.add_argument("--after")
    fit(**vars(p.parse_args()))
