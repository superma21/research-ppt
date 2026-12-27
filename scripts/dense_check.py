"""Check named scientific objects against independently reviewed JSON."""
import json, sys, posixpath
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile
import unicodedata
from openpyxl import load_workbook
from openpyxl.utils.cell import range_to_tuple
from check_pptx import ET,N,R,M,files_in_order,part
from dense_math import office_math

def require(ok,msg):
    if not ok:
        raise ValueError(msg)

def signature(node):
    # Ignore run splits and typographic properties, retain expression structure.
    out=[]
    for x in node:
        if not x.tag.startswith("{"+M+"}"):
            continue
        tag=x.tag.split("}")[1]
        if tag=="r":
            text="".join(t.text or "" for t in x.findall("m:t",N))
            out.append("".join(unicodedata.normalize("NFKC",c) if c=="ℎ" or unicodedata.name(c,"").startswith("MATHEMATICAL ITALIC ") else c for c in text))
        elif tag.endswith("Pr"):
            for el in x.iter():
                if el.tag.split("}")[-1] in ("chr","begChr","endChr","subHide","supHide","degHide","type"):
                    val=el.get("{"+M+"}val")
                    if el.tag.split("}")[-1] in ("subHide","supHide","degHide"):
                        val={"on":"1","true":"1","off":"0","false":"0"}.get(val,val)
                    out.append((el.tag,val))
        else:
            out.append((tag,signature(x)))
    merged=[]
    for item in out:
        if isinstance(item,str) and merged and isinstance(merged[-1],str):
            merged[-1]+=item
        else:
            merged.append(item)
    return merged

def audit(file,d):
    require(d.get("source") and any(d.get(k) for k in ("edges","math","series","table","nodes","layers")), "Missing evidence or checks")
    with ZipFile(file) as z:
        def read(n):return ET.fromstring(z.read(n))
        def link(n,el):
            folder,base=posixpath.split(n)
            rels=read(posixpath.join(folder,"_rels",base+".rels"))
            rel=next(r for r in rels if r.get("Id")==el.get("{"+R+"}id"))
            require(rel.get("TargetMode")!="External","External chart data")
            return part(n,rel.get("Target"))
        page=d.get("slide",1)
        require(page>=1,"Bad slide")
        n=files_in_order(z,read)[page-1]
        tree=read(n).find("p:cSld/p:spTree",N)
        shapes={}
        ids={}
        tree=list(tree)
        for i,x in enumerate(tree):
            if x.tag.endswith("}AlternateContent"):
                tree[i]=x[0][0]
        for x in tree:
            info=x.find("./*/p:cNvPr",N)
            if info is None:continue
            name=info.get("name")
            shapes.setdefault(name,[]).append(x)
            ids.setdefault(name,[]).append(info.get("id"))
        def obj(name):
            require(len(shapes.get(name,[]))==1,"Missing or duplicate "+name)
            return shapes[name][0]
        def txt(x):return "".join(t.text or "" for t in x.findall(".//a:t",N))
        for name,t in d.get("nodes",{}).items():
            require(txt(obj(name))==t,"Node "+name)
        for name,(a,b) in d.get("edges",{}).items():
            x=obj(name)
            for key,tag in [(a,"stCxn"),(b,"endCxn")]:
                obj(key)
                el=x.find(".//a:"+tag,N)
                require(el is not None and el.get("id")==ids[key][0],"Binding "+name+" "+key)
                if name in d.get("ports",{}):
                    require(int(el.get("idx"))==d["ports"][name][int(tag=="endCxn")],"Port "+name+" "+key)
            for tag,want in [("tailEnd",True),("headEnd",False)]:
                el=x.find(".//a:"+tag,N)
                require((el is not None and el.get("type","none")!="none")==want,"Arrow "+name)
        order=[list(tree).index(obj(k)) for k in d.get("layers",[])]
        require(order==sorted(set(order)),"Layer order")
        for name,contract in d.get("groups",{}).items():
            group=obj(name)
            require(group.tag.endswith("}grpSp"),"Expected native group "+name)
            for tag,count in contract.get("counts",{}).items():
                require(len(group.findall(".//p:"+tag,N))==count,"Group count "+name+" "+tag)
            text=[t.text for t in group.findall(".//a:t",N) if t.text]
            if "tokens" in contract:
                require(text==contract["tokens"],"Group labels "+name)
            if "endpoints" in contract:
                points={}
                for line in group.findall("./p:cxnSp",N):
                    key=line.find("p:nvCxnSpPr/p:cNvPr",N).get("name")
                    tr=line.find("p:spPr/a:xfrm",N)
                    require(tr is not None and not int(tr.get("rot",0)), "Rotated stroke "+key)
                    origin=tr.find("a:off",N)
                    ext=tr.find("a:ext",N)
                    x,y=int(origin.get("x")),int(origin.get("y"))
                    r,b=x+int(ext.get("cx")),y+int(ext.get("cy"))
                    if tr.get("flipH") in ("1","true"):x,r=r,x
                    if tr.get("flipV") in ("1","true"):y,b=b,y
                    require(key not in points,"Duplicate stroke "+key)
                    points[key]=[x,y,r,b]
                require(points.keys()==contract["endpoints"].keys(),"Stroke inventory "+name)
                for key,coords in points.items():
                    expected=contract["endpoints"][key]
                    require(len(expected)==4 and all(abs(a-b)<=2 for a,b in zip(coords,expected)),
                            "Stroke moved or reversed "+key)
            if "strokes" in contract:
                actual={}
                for line in group.findall(".//p:cxnSp",N):
                    key=line.find("./p:nvCxnSpPr/p:cNvPr",N).get("name")
                    color=line.find("./p:spPr/a:ln/a:solidFill/a:srgbClr",N)
                    alpha=color.find("a:alpha",N)
                    actual[key]=[color.get("val"),100000 if alpha is None else int(alpha.get("val"))]
                require(actual==contract["strokes"],"Group stroke colors or opacity "+name)
        if "math" in d:
            actual=obj(d.get("math_id","loss")).findall(".//m:oMath",N)
            expected=office_math(d["math"],20).find(".//m:oMath",N)
            require(len(actual)==1 and signature(actual[0])==signature(expected),"Math structure or symbols")
        if "table" in d:
            rows=obj(d.get("table_id","metrics")).findall(".//a:tbl/a:tr",N)
            require([[txt(c) for c in r.findall("a:tc",N)] for r in rows]==d["table"],"Table mismatch")
        if "series" in d:
            chart=link(n,obj(d.get("chart_id","curve")).find(".//c:chart",N))
            root=read(chart)
            book=load_workbook(BytesIO(z.read(link(chart,root.find("c:externalData",N)))),data_only=True)
            if d.get("visible_axes"):
                axes=root.findall(".//c:catAx",N)+root.findall(".//c:valAx",N)
                require(len(axes)>=2 and all(ax.find("c:delete",N) is not None and ax.find("c:delete",N).get("val") in ("0","false") for ax in axes),"Hidden or implicit axes")
            series=root.findall(".//c:ser",N)
            require(len(series)==len(d["series"]),"Series count")
            for i,(s,row) in enumerate(zip(series,d["series"])):
                require(len(row)==len(d["categories"])+1,"Sample count")
                xy=s.find("c:xVal",N) is not None
                for tag,values in [("tx",row[:1]),("xVal" if xy else "cat",d["categories"]),("yVal" if xy else "val",row[1:])]:
                    field=s.find("c:"+tag,N)
                    pts=field.findall(".//c:pt",N)
                    msg=f"Series {i+1} {tag}"
                    require([int(p.get("idx")) for p in pts]==list(range(len(values))),msg+" indices")
                    ref=field.find(".//c:f",N).text
                    sheet,(l,t,r,b)=range_to_tuple(ref)
                    require((r-l+1)*(b-t+1)==len(values) and (l==r or t==b),msg+" range")
                    cells=[v for line in book[sheet].iter_rows(min_col=l,max_col=r,min_row=t,max_row=b,values_only=True) for v in line]
                    for j,(point,v,w) in enumerate(zip(pts,cells,values)):
                        cast=str if isinstance(w,str) else float
                        require(cast(point.find("c:v",N).text)==cast(w)==cast(v),msg+f" item {j+1}")
            book.close()

if __name__=="__main__":
    audit(sys.argv[1],json.loads(Path(sys.argv[2]).read_text("utf-8-sig")))
    print("Reviewed object checks passed")

