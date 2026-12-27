"""Insert reviewed SVG primitives as editable DrawingML in a trusted one-slide PPTX.

All dimensions are in draft pixels. Boxes describe the outside of the line.
PPT Master presets, path normalization and custom corner geometry are adapted
under MIT (see THIRD_PARTY_NOTICES.md). No SVG resources are loaded.
"""
import argparse
import json
import math
from pathlib import Path
import re
from zipfile import ZipFile

from lxml import etree as ET

from check_pptx import A, P, N, files_in_order
from panel_core import ppt_master as svg

D = "{"+A+"}"
S = "{"+P+"}"


def check(ok, message):
    if not ok:
        raise ValueError(message)


def number(value, low=0, high=1e6):
    n = float(value)
    check(math.isfinite(n) and low <= n <= high, f"Invalid panel parameter {value}")
    return n


def selected(spec):
    frames = spec["panels"]
    ids = set()
    chosen = []
    for frame in frames:
        name = frame["id"]
        check(isinstance(name,str) and name.strip() and name not in ids, f"Invalid or duplicate ID: {name}")
        check(frame.get("action") in ("native","skip","hybrid"), f"{name}: review before use")
        if frame["action"] == "native":
            if frame.get("parent"):
                check(frame["parent"] in ids, f"{name}: place parent before child")
            chosen.append(frame)
        ids.add(name)
    return chosen


def drawing_rect(box, stroke, radius):
    # PowerPoint centers its line on the shape path.
    l,t,r,b = [number(k) for k in box]
    w,h = r-l-stroke, b-t-stroke
    check(min(w,h) > 0, "Line is wider than the shape")
    rx,ry = radius if isinstance(radius,list) else (radius,radius)
    rx,ry = min(w/2,max(0,number(rx)-stroke/2)), min(h/2,max(0,number(ry)-stroke/2))
    return l+stroke/2,t+stroke/2,w,h,rx,ry


def geometry(frame):
    stroke = number(frame.get("stroke_px",0))
    check(not stroke or frame.get("stroke"), f"{frame['id']}: stroke color missing")
    x,y,w,h,rx,ry = drawing_rect(frame["box"], stroke, frame.get("radius",0))
    if "path" in frame:
        # Only SVG d data, normalized into the specified destination box.
        commands = svg.normalize_path_commands(svg.svg_path_to_absolute(svg.parse_svg_path(frame["path"])))
        check(commands and all(c.cmd in ('M','L','C','Z') for c in commands), "Unsupported path")
        inner,_,_,pw,ph = svg.path_commands_to_drawingml(commands)
        check(inner and commands[0].cmd == 'M' and commands[-1].cmd == 'Z', "Closed SVG outline required")
        xml = ('<a:custGeom><a:avLst/><a:gdLst/><a:ahLst/><a:cxnLst/>'
               '<a:rect l="l" t="t" r="r" b="b"/><a:pathLst>'
               f'<a:path w="{svg.px_to_emu(pw)}" h="{svg.px_to_emu(ph)}">{inner}</a:path>'
               '</a:pathLst></a:custGeom>')
    elif frame.get("ellipse"):
        xml = '<a:prstGeom prst="ellipse"><a:avLst/></a:prstGeom>'
    elif rx and ry and abs(rx-ry)<.01:
        adj = min(50000, round(rx/min(w,h)*100000))
        xml = ('<a:prstGeom prst="roundRect"><a:avLst>'
               f'<a:gd name="adj" fmla="val {adj}"/></a:avLst></a:prstGeom>')
    elif rx and ry:
        xml = svg._build_round_rect_custgeom(w,h,rx,ry)
    else:
        xml = '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom>'
    node = ET.fromstring(f'<root xmlns:a="{A}">{xml}</root>'.encode())[0]
    return (x,y,w,h), node


def color(parent, rgb, opacity=1):
    check(isinstance(rgb,str) and re.fullmatch(r"#[0-9A-Fa-f]{6}",rgb), f"Invalid RGB {rgb}")
    item = ET.SubElement(parent, D+"srgbClr", val=rgb[1:].upper())
    alpha = round(100000*number(opacity,0,1))
    if alpha != 100000:
        ET.SubElement(item, D+"alpha", val=str(alpha))


def paint(props, frame, scale):
    if "gradient" in frame:
        g = frame["gradient"]
        grad = ET.SubElement(props, D+"gradFill",rotWithShape="1")
        stops = ET.SubElement(grad,D+"gsLst")
        last = -1
        check(len(g["stops"])>=2,"Expected two or more stops")
        for stop in g["stops"]:
            pos = round(number(stop[0],0,1)*100000)
            check(pos >= last,"Gradient stops out of order")
            last = pos
            color(ET.SubElement(stops,D+"gs",pos=str(pos)),stop[1],
                  (stop[2] if len(stop)>2 else 1)*frame.get("opacity",1))
        angle = round(number(g.get("angle",0),-360,360)*60000) % 21600000
        ET.SubElement(grad,D+"lin",ang=str(angle),scaled="0")
    elif frame.get("fill"):
        color(ET.SubElement(props,D+"solidFill"),frame["fill"],frame.get("opacity",1))
    else:
        ET.SubElement(props,D+"noFill")
    width = number(frame.get("stroke_px",0))
    line = ET.SubElement(props,D+"ln",w=str(round(width*scale)))
    if width:
        color(ET.SubElement(line,D+"solidFill"),frame["stroke"],frame.get("stroke_opacity",1))
        pattern=frame.get("dash","solid")
        check(pattern in ("solid","dash","dot","lgDash","dashDot","sysDash"), "Unsupported dash type")
        ET.SubElement(line,D+"prstDash",val=pattern)
        join=frame.get("join","round" if frame.get("radius") else "miter")
        check(join in ("round","miter","bevel"),"Unsupported join")
        ET.SubElement(line,D+join)
    else:
        ET.SubElement(line,D+"noFill")
    effects=ET.SubElement(props,D+"effectLst")
    if frame.get("shadow"):
        s=frame["shadow"]
        sha=ET.SubElement(effects,D+"outerShdw",blurRad=str(round(number(s["blur"])*scale)),
            dist=str(round(number(s["distance"])*scale)),
            dir=str(round(number(s["angle"],-360,360)*60000)%21600000),rotWithShape="0",algn="ctr")
        color(sha,s["color"],s["opacity"])


def shape(frame, serial, scale):
    sp=ET.Element(S+"sp")
    nv=ET.SubElement(sp,S+"nvSpPr")
    ET.SubElement(nv,S+"cNvPr",id=str(serial),name=frame["id"])
    ET.SubElement(nv,S+"cNvSpPr")
    ET.SubElement(nv,S+"nvPr")
    props=ET.SubElement(sp,S+"spPr")
    rect, geom = geometry(frame)
    x,y,w,h=[str(round(v*scale)) for v in rect]
    xf=ET.SubElement(props,D+"xfrm")
    ET.SubElement(xf,D+"off",x=x,y=y)
    ET.SubElement(xf,D+"ext",cx=w,cy=h)
    props.append(geom)
    paint(props, frame, scale)
    return sp


def context(z, canvas, slide):
    def read(name):
        return ET.fromstring(z.read(name), ET.XMLParser(resolve_entities=False,no_network=True))
    names=files_in_order(z,read)
    check(slide and 1<=slide<=len(names),"Invalid slide")
    size=read("ppt/presentation.xml").find("p:sldSz",N)
    scale=int(size.get("cx"))/canvas[0]
    check(scale>0 and abs(int(size.get("cy"))/scale-canvas[1])<=1,"Canvas aspect mismatch")
    name=names[slide-1]
    root=read(name)
    return names,name,root,root.find("p:cSld/p:spTree",N),scale


def by_name(tree):
    result={}
    for i,sp in enumerate(tree):
        meta=sp.find("./*/p:cNvPr",N)
        if meta is not None:
            result.setdefault(meta.get("name"),[]).append((i,sp))
    return result


def insert(src, spec, output, after=None):
    frames = selected(spec)
    check(frames, "No approved native panels to insert")
    check(src.suffix.lower()==output.suffix.lower()==".pptx","PPTX only")
    check(not output.exists(),"Use a new page version")
    with ZipFile(src) as z:
        check(not any("vbaproject" in f.lower() for f in z.namelist()) and
              b"macroenabled" not in z.read("[Content_Types].xml").lower(), "Macro-enabled deck")
        names,name,root,tree,scale=context(z,spec["canvas"],1)
        check(len(names)==1, "Use a private single-slide builder output")
        serial=max(int(n.get("id")) for n in root.findall(".//p:cNvPr",N))
        existing=by_name(tree)
        pos=tree.index(tree.find("p:grpSpPr",N))+1
        if after:
            check(len(existing.get(after,[]))==1, "Expected one named background object")
            pos=existing[after][0][0]+1
        for i,frame in enumerate(frames,1):
            check(frame["id"] not in existing, f"Duplicate object {frame['id']}")
            tree.insert(pos+i-1,shape(frame,serial+i,scale))
        xml=ET.tostring(root,encoding="UTF-8",xml_declaration=True,standalone=True)
        with ZipFile(output,"x") as out:
            for entry in z.infolist():
                out.writestr(entry,xml if entry.filename==name else z.read(entry))
    audit(output,spec)


def audit(deck,spec,slide=1):
    """Check native geometry, frame, paint and z-order after Office reopens."""
    with ZipFile(deck) as z:
        _,_,_,tree,scale=context(z,spec["canvas"],slide)
        index=by_name(tree)
        last=-1
        for frame in selected(spec):
            name=frame["id"]
            check(len(index.get(name,[]))==1, f"Missing or duplicate panel {name}")
            pos,obj=index[name][0]
            check(pos>last and obj.tag==S+"sp",f"{name}: native panel or z-order changed")
            last=pos
            props=obj.find("p:spPr",N)
            rect,geom=geometry(frame)
            xf=props.find("a:xfrm",N)
            check(xf is not None and not int(xf.get("rot","0")),f"{name}: transform changed")
            off,ext=xf.find(D+"off"),xf.find(D+"ext")
            actual=[int(node.get(k))/scale for node,k in [(off,"x"),(off,"y"),(ext,"cx"),(ext,"cy")]]
            check(max(abs(a-b) for a,b in zip(rect,actual))<=1.0,f"{name}: native box changed")
            found=props.find(geom.tag)
            check(found is not None and found.get("prst")==geom.get("prst"), f"{name}: wrong geometry")
            if geom.get("prst")=="roundRect":
                def adj(n):
                    g=n.find("a:avLst/a:gd",N)
                    return int(g.get("fmla").split()[-1]) if g is not None else 16667
                check(abs(adj(found)-adj(geom))*min(rect[2:])/100000<=1, f"{name}: radius changed")
            if geom.tag==D+"custGeom":
                def path_commands(node):
                    return [n.tag for path in node.findall(".//a:path",N) for n in path]
                check(path_commands(found)==path_commands(geom), f"{name}: native path changed")
            reference=ET.Element(S+"spPr")
            paint(reference,frame,scale)
            def paint_values(node):
                return [(n.get("val","").upper(), int(n.find(D+"alpha").get("val"))
                        if n.find(D+"alpha") is not None else 100000) for n in node.iter(D+"srgbClr")]
            check(paint_values(reference)==paint_values(props),f"{name}: color, opacity or effects changed")
            if "gradient" in frame:
                def stops(node):
                    return [int(n.get("pos")) for n in node.iter(D+"gs")]
                check(stops(props)==stops(reference),f"{name}: gradient stops changed")
            paint_type="gradFill" if "gradient" in frame else "solidFill" if frame.get("fill") else "noFill"
            fill=props.find(D+paint_type)
            check(fill is not None,f"{name}: fill type changed")
            if paint_type=="solidFill":
                c=fill.find(D+"srgbClr")
                check(c is not None and c.get("val").lower()==frame["fill"][1:].lower(), f"{name}: fill changed")
            if frame.get("stroke_px"):
                line=props.find(D+"ln")
                check(line is not None and abs(int(line.get("w",0))/scale-frame["stroke_px"])<=.25
                      and line.find(D+"solidFill") is not None,f"{name}: stroke changed")
                dash=line.find(D+"prstDash")
                check((dash.get("val") if dash is not None else "solid")==frame.get("dash","solid"),
                      f"{name}: dash changed")


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source",type=Path)
    parser.add_argument("panels",type=Path)
    parser.add_argument("output",type=Path)
    parser.add_argument("--after",help="Insert after this named backdrop and before foreground content")
    a=parser.parse_args()
    spec=json.loads(a.panels.read_text("utf-8-sig"))
    insert(a.source,spec,a.output,a.after)
    print(f"{len(selected(spec))} editable objects inserted. Render and inspect {a.output}.")
