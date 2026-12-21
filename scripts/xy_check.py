"""Audit XY series with independent x coordinates and saved worksheet caches.
Usage: python xy_check.py deck.pptx expected.json
JSON list of {slide, name, series:[[[x,y],...],...]}. name is the slide object's name.
"""
import json,sys,math
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile
from openpyxl import load_workbook
from openpyxl.utils.cell import range_to_tuple
from check_pptx import N,R,ET,files_in_order,part
import posixpath

def require(ok,msg):
    if not ok:raise ValueError(msg)

def audit(deck,specs):
    require(specs,"No charts")
    with ZipFile(deck) as z:
        def read(n):return ET.fromstring(z.read(n))
        def target(n,node):
            d,b=posixpath.split(n)
            rel=next(x for x in read(posixpath.join(d,"_rels",b+".rels")) if x.get("Id")==node.get("{"+R+"}id"))
            require(rel.get("TargetMode")!="External","External relation")
            return part(n,rel.get("Target"))
        slides=files_in_order(z,read)
        for spec in specs:
            num=spec["slide"]
            require(1<=num<=len(slides),"Bad page")
            n=slides[num-1]
            label=spec["name"]
            frames=[f for f in read(n).findall(".//p:graphicFrame",N) if f.find(".//p:cNvPr",N).get("name")==label]
            require(len(frames)==1,"Missing or duplicate "+label)
            path=target(n,frames[0].find(".//c:chart",N))
            tree=read(path)
            book=load_workbook(BytesIO(z.read(target(path,tree.find("c:externalData",N)))),data_only=True)
            series=tree.findall(".//c:scatterChart/c:ser",N)
            require(series and len(series)==len(spec["series"]),label+" series")
            for i,(s,pts) in enumerate(zip(series,spec["series"])):
                require(pts and all(len(p)==2 for p in pts),label+" pairs")
                for j,axis in enumerate(["xVal","yVal"]):
                    info=f"P{num} {label} series {i} {axis}"
                    ref=s.find("c:"+axis+"/c:numRef",N)
                    sheet,(l,t,r,b)=range_to_tuple(ref.find("c:f",N).text)
                    require((r==l or t==b) and (r-l+1)*(b-t+1)==len(pts),info+" range")
                    cells=[v for row in book[sheet].iter_rows(min_row=t,max_row=b,min_col=l,max_col=r,values_only=True) for v in row]
                    cache=ref.findall("c:numCache/c:pt",N)
                    require([int(p.get("idx")) for p in cache]==list(range(len(pts))),info+" indices")
                    for k,(v,pair,p) in enumerate(zip(cells,pts,cache)):
                        require(all(math.isfinite(x) and math.isclose(x,pair[j],abs_tol=1e-13,rel_tol=1e-13) for x in (v,float(p.find("c:v",N).text))),info+" point "+str(k))
            book.close()
if __name__=="__main__":
    audit(sys.argv[1],json.loads(Path(sys.argv[2]).read_text("utf-8-sig")))
    print("XY data and workbook checks passed")
