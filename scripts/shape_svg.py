"""Import a local geometry-only SVG layer. Unsupported styles fail explicitly."""
import argparse
import hashlib
import json
from pathlib import Path
import re

from lxml import etree as ET
from PIL import Image

from shape_native import check, number, svg, geometry

NS="{http://www.w3.org/2000/svg}"


def parse(source, canvas):
    root=ET.parse(str(source),ET.XMLParser(resolve_entities=False,no_network=True,remove_comments=True))
    check(not root.docinfo.doctype,"SVG document types are unsupported")
    drawing=root.getroot()
    check(drawing.tag==NS+"svg" and set(drawing.attrib)<= {"width","height","viewBox","version"},
          "Use plain SVG with a draft-sized viewBox")
    check([float(v) for v in drawing.get("viewBox","").replace(","," ").split()]==[0,0,*canvas],
          "viewBox must be 0 0 draft-width draft-height")
    panels=[]
    for i,element in enumerate(drawing,1):
        check(isinstance(element.tag,str) and element.tag.startswith(NS) and not len(element),
              "Only flat SVG geometry is supported")
        tag=element.tag[len(NS):]
        fields={"rect":"x y width height rx ry","ellipse":"cx cy rx ry","circle":"cx cy r",
                "path":"d","polygon":"points"}
        check(tag in fields, f"Unsupported element {tag}")
        common="id fill fill-opacity stroke stroke-width stroke-opacity stroke-linejoin"
        extra=set(element.attrib)-set((common+" "+fields[tag]).split())
        check(not extra, f"Unsupported SVG attributes {extra}")
        def length(k,default=0):
            return number(element.get(k,default))
        def rgb(key,default):
            s=element.get(key,default)
            check(s=="none" or re.fullmatch(r"#[0-9a-fA-F]{6}",s), f"Use #RRGGBB or none for {key}")
            return None if s=="none" else s
        fill,stroke=rgb("fill","#000000"),rgb("stroke","none")
        sw=length("stroke-width",1) if stroke else 0
        p=dict(id=element.get("id",f"vector{i:03d}"),fill=fill,stroke=stroke,stroke_px=sw,
               opacity=number(element.get("fill-opacity",1),0,1),
               stroke_opacity=number(element.get("stroke-opacity",1),0,1),
               action="review",join=element.get("stroke-linejoin","miter"))
        if tag=="rect":
            x,y,w,h=map(length,("x","y","width","height"))
            rx,ry=length("rx",length("ry")),length("ry",length("rx"))
            if rx and ry:
                p["radius"]=[min(w/2,rx)+sw/2,min(h/2,ry)+sw/2]
                if rx==ry and min(w,h)>=2*rx:
                    p["radius"]=rx+sw/2
        elif tag in ("ellipse","circle"):
            rx,ry=(length("rx"),length("ry")) if tag=="ellipse" else (length("r"),)*2
            x,y,w,h=length("cx")-rx,length("cy")-ry,2*rx,2*ry
            p["ellipse"]=True
        else:
            d=element.get("d","")
            if tag=="polygon":
                points=element.get("points","")
                check(re.fullmatch(r"[0-9.,+\-eE \t\r\n]+",points),"Invalid points")
                d="M "+points+" Z"
            cmds=svg.normalize_path_commands(svg.svg_path_to_absolute(svg.parse_svg_path(d)))
            _,x,y,w,h=svg.path_commands_to_drawingml(cmds)
            p["path"]=d
        p["box"]=[x-sw/2,y-sw/2,x+w+sw/2,y+h+sw/2]
        geometry(p)
        panels.append(p)
    check(panels,"No geometry")
    return panels


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("draft","svg_layer","out"):
        parser.add_argument(name,type=Path)
    a=parser.parse_args()
    with Image.open(a.draft) as im:
        canvas=list(im.size)
    spec=dict(canvas=canvas,source_sha256=hashlib.sha256(a.draft.read_bytes()).hexdigest(),
              panels=parse(a.svg_layer,canvas))
    with a.out.open("x",encoding="utf8") as f:
        json.dump(spec,f,ensure_ascii=False,indent=2)
    print(len(spec["panels"]),"vector candidates. Review shapes and z-order before use.")
