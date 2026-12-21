"""Compile reviewed visual briefs. No rendering or model calls."""
import argparse, json, re
from pathlib import Path
from itertools import combinations

fields = "analysis claim relations story layout hero details depth type placement accuracy".split()
labels = "科研背景 文案 对象关系 叙事 构图 主视觉 局部 空间 色彩字体 图文定位 科研约束".split()
prefix = "Use case: productivity-visual. 生成一张完整的16:9横向科研汇报幻灯片原图，四边满幅，投影可读，真实正文与专业数学排印。仅呈现指定文案、图表和必要标注，勿印指令或字段名。"

def review_deck(rows):
    """Flag possible shortcuts for human review."""
    seen = {}
    for row in rows:
        key = row["id"]
        for field in fields:
            value = row[field].strip()
            if re.search(r"同上|同前页|沿用上页|参照上一页|如前所述|same as (?:above|previous)", value, re.I):
                yield f"{key} {field}: check for missing context"
        for field in ("story", "layout", "hero", "details"):
            signature = field, "".join(row[field].split()).casefold()
            other = seen.setdefault(signature, key)
            if other != key:
                yield f"{key} {field}: identical to {other}, confirm intentional reuse"


def compile_pages(rows, compare=False, style=None):
    header = [prefix]
    if style is not None:
        if not style.strip():
            raise ValueError("Empty style guide")
        header.append("全套视觉规范（不印出说明）｜" + style.strip())
    result = {}
    for row in rows:
        key = row["id"]
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,60}",key) or key.lower() in {s.lower() for s in result}:
            raise ValueError("Invalid or duplicate id " + key)
        for field in fields:
            if not isinstance(row.get(field),str) or not row[field].strip():
                raise ValueError(key + " missing " + field)
        result[key] = "\n".join(header+[name+"｜"+row[f].strip() for name,f in zip(labels,fields)])
    if not rows or (compare and len(rows)<2):
        raise ValueError("Insufficient briefs")
    if compare:
        for a,b in combinations(rows,2):
            if any(a[f].strip()!=b[f].strip() for f in ("analysis","claim","relations","accuracy")):
                raise ValueError("Scientific content changed between variants")
            if any(a[f].strip()==b[f].strip() for f in ("story","layout","hero")):
                raise ValueError("Revisit story, layout and hero for "+a["id"]+" / "+b["id"])
    return result

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("plans",type=Path)
    p.add_argument("out",type=Path)
    p.add_argument("--compare",action="store_true")
    p.add_argument("--style", type=Path, help="Prompt-safe shared visual direction")
    p.add_argument("--audit", action="store_true", help="Report possible shortcuts without blocking output")
    args=p.parse_args()
    rows=json.loads(args.plans.read_text("utf-8-sig"))
    style=args.style.read_text("utf-8-sig") if args.style else None
    prompts=compile_pages(rows, args.compare, style)
    if args.audit:
        for warning in review_deck(rows):
            print("Review:", warning)
    args.out.mkdir(parents=True,exist_ok=False)
    for key,body in prompts.items():
        (args.out/(key+".txt")).write_bytes(body.encode("utf8"))
