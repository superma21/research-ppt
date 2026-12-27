"""Preview, review and compile page prompts. No rendering or model calls."""
import argparse, json, re
from difflib import SequenceMatcher
from pathlib import Path
from itertools import combinations
from preflight import (FINISH_LABELS, check_baseline, check_review, normalized, pending,
                       planned, project_fields, read_reviews, storyboard)

fields = "analysis claim relations story layout hero details depth type placement accuracy".split()
labels = "科研背景 文案 对象关系 叙事 构图 主视觉 局部 空间 色彩字体 图文定位 科研约束".split()
prefix = "Use case: productivity-visual. 生成一张完整的16:9横向科研汇报幻灯片原图，四边满幅，投影可读，真实正文与专业数学排印。仅呈现指定文案、图表和必要标注，勿印指令或字段名。"
page_labels = {
    "claim": "上屏文字（首项为标题，只印引号内原文，不印引号）",
    "relations": "对象与关系", "hero": "主视觉", "story": "阅读顺序", "layout": "构图",
    "details": "辅助解释与细节", "placement": "图文对应", "depth": "空间层次",
    **FINISH_LABELS,
    "type": "局部排印", "accuracy": "必须遵守的科学约束",
}


def overlaps(a, b):
    a, b = normalized(a), normalized(b)
    if min(len(a), len(b)) < 12:
        return False
    match = SequenceMatcher(None, a, b, autojunk=False)
    return match.find_longest_match().size >= min(len(a), len(b)) * 0.75 or match.ratio() >= 0.83


def review_deck(rows):
    """Flag possible shortcuts for human review."""
    seen = {}
    previous = None
    for index, plan in enumerate(rows):
        row = project_fields(plan) if planned(plan) else plan
        key = row["id"]
        for field in page_labels if planned(plan) else fields:
            if field not in row:
                continue
            value = row[field].strip()
            if re.search(r"同上|同前页|沿用上页|参照上一页|如前所述|same as (?:above|previous)", value, re.I):
                yield f"{key} {field}: check for missing context"
        for a, b in (("claim", "relations"), ("details", "placement"), ("hero", "story")):
            if overlaps(row[a], row[b]):
                yield f"{key}: redundant {a}/{b}, separate copy, relations and placement"
        if previous and any(overlaps(previous[f], row[f]) for f in ("layout", "hero", "story")):
            yield f"{key}: similar to {previous['id']}, check adjacent reading paths and compositions"
        if planned(plan):
            if index and planned(rows[index - 1]):
                prior = rows[index - 1]["content"]["takeaway"]
                current = plan["content"]["takeaway"]
                if normalized(prior) == normalized(current) or overlaps(prior, current):
                    yield f"{key}: repeated takeaway, identify the new evidence or merge the points"
            for a, b in combinations(plan["design"]["options"], 2):
                if any(overlaps(a[f], b[f]) for f in ("story", "layout")):
                    yield f"{key}: compare near-duplicate composition options"
        for field in ("story", "layout", "hero", "details"):
            signature = field, "".join(row[field].split()).casefold()
            other = seen.setdefault(signature, key)
            if other != key:
                yield f"{key} {field}: identical to {other}, confirm intentional reuse"
        previous = row


def compile_pages(rows, compare=False, style=None, *, reviews=None, preview=False):
    header = [prefix]
    if style is not None:
        if not style.strip():
            raise ValueError("Empty style guide")
        header.append("全套视觉规范（不印出说明）｜" + style.strip())
    result = {}
    projected = []
    for plan in rows:
        if not isinstance(plan, dict) or not isinstance(plan.get("id"), str):
            raise ValueError("Expected a page object with a string id")
        row = project_fields(plan) if planned(plan) else plan
        projected.append(row)
        key = row["id"]
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,60}",key) or Path(key).is_reserved() or key.lower() in {s.lower() for s in result}:
            raise ValueError("Invalid or duplicate id " + key)
        if planned(plan):
            result[key] = "\n".join(header + [name+"｜"+row[f].strip() for f, name in page_labels.items() if f in row])
            if not preview:
                check_review(plan, result[key], reviews)
            continue
        # Preserve legacy prompt bytes and existing page checkpoint hashes.
        for field in fields:
            if not isinstance(row.get(field),str) or not row[field].strip():
                raise ValueError(key + " missing " + field)
        result[key] = "\n".join(header+[name+"｜"+row[f].strip() for name,f in zip(labels,fields)])
    if not rows or (compare and len(rows)<2):
        raise ValueError("Insufficient briefs")
    if compare:
        if any(p.get("content") != rows[0].get("content") for p in rows):
            raise ValueError("Scientific content changed between variants")
        for a,b in combinations(projected,2):
            if any(a.get(f,"").strip()!=b.get(f,"").strip() for f in ("analysis","claim","relations","accuracy")):
                raise ValueError("Scientific content changed between variants")
            if any(a[f].strip()==b[f].strip() for f in ("story","layout","hero")):
                raise ValueError("Revisit story, layout and hero for "+a["id"]+" / "+b["id"])
    return result

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("plans",type=Path)
    p.add_argument("out",type=Path)
    comparison = p.add_mutually_exclusive_group()
    comparison.add_argument("--compare",action="store_true", help="Compare different compositions of one page")
    comparison.add_argument("--baseline", type=Path, help="Check content and selected composition against prior plans by ID")
    p.add_argument("--style", type=Path, help="Prompt-safe shared visual direction")
    p.add_argument("--audit", action="store_true", help="Report possible shortcuts without blocking output")
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--preview", action="store_true", help="Write review-only prompts and a pending preflight.json")
    mode.add_argument("--review", type=Path, help="Completed preflight.json for the current plans and style")
    args=p.parse_args()
    rows=json.loads(args.plans.read_text("utf-8-sig"))
    style=args.style.read_text("utf-8-sig") if args.style else None
    reviews = None if args.preview else read_reviews(rows, args.review or args.plans.parent / "preflight.json")
    prompts=compile_pages(rows, args.compare, style, reviews=reviews, preview=args.preview)
    if args.baseline:
        check_baseline(rows, json.loads(args.baseline.read_text("utf-8-sig")))
    if args.audit or args.preview:
        for warning in review_deck(rows):
            print("Review:", warning)
    args.out.mkdir(parents=True,exist_ok=False)
    for key,body in prompts.items():
        (args.out/(key+".txt")).write_bytes(body.encode("utf8"))
    if args.preview:
        records = pending(rows, prompts)
        (args.out / "storyboard.md").write_text(storyboard(rows), encoding="utf-8")
        (args.out / "preflight.json").write_text(json.dumps(records, indent=2), encoding="utf-8")
        print(f"Review only: {len(records)} planned pages pending. Do not generate from previews.")


if __name__=="__main__":
    try:
        main()
    except (OSError, ValueError, KeyError) as exc:
        raise SystemExit(str(exc))
