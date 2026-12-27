"""Validate page planning, project only image-safe fields, and bind real reviews."""
import hashlib
import json
import re
from pathlib import Path


LIMITS = dict(content=25, science=20, visual=20, layout=15, distinct=10, prompt=10)
MIN_SCORE = 85
FINISH_LABELS = {
    "material": "材质与边缘",
    "lighting": "光源与投影",
    "hierarchy": "视觉层次",
    "preserve": "受保护的图形关系",
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def strings(data, names, where):
    require(isinstance(data, dict), f"{where}: expected object")
    for name in names:
        require(isinstance(data.get(name), str) and data[name].strip(), f"{where}: missing {name}")


def planned(row):
    require(isinstance(row, dict), "Expected an array of page objects in plans.json")
    return "content" in row or "design" in row


def normalized(value):
    return re.sub(r"\s+", "", value).casefold()


def project_fields(row):
    """The private research record, alternatives and evaluation never enter the prompt."""
    key = row["id"]
    content, design = row.get("content"), row.get("design")
    strings(content, ("kind", "title", "question", "takeaway", "reasoning", "bridge",
                      "relations", "accuracy"), f"{key} content")
    evidence = content.get("evidence")
    require(isinstance(evidence, list) and evidence, f"{key}: missing evidence")
    for n, item in enumerate(evidence, 1):
        strings(item, ("source", "conditions", "finding"), f"{key} evidence {n}")
    copy = content.get("copy")
    require(isinstance(copy, list) and all(isinstance(x, str) and x.strip() for x in copy),
            f"{key}: copy must be an array of exact display strings")
    strings(design, ("scope", "reason", "details", "depth", "type", "placement"), f"{key} design")
    scope = design["scope"]
    require(scope in ("focus", "standard", "simple", "locked"), f"{key}: invalid design scope")
    if scope not in ("simple", "locked"):
        require(copy, f"{key}: missing display copy")
    options = design.get("options")
    require(isinstance(options, list) and options, f"{key}: missing composition options")
    if scope == "focus":
        require(len(options) >= 3, f"{key}: compare three compositions for a focus page")
    paths, layouts = set(), set()
    for n, option in enumerate(options, 1):
        strings(option, ("story", "layout", "hero", "tradeoff"), f"{key} option {n}")
        path, layout = normalized(option["story"]), normalized(option["layout"])
        require(path not in paths and layout not in layouts,
                f"{key} option {n}: repeated reading path or layout")
        paths.add(path)
        layouts.add(layout)
    selected = design.get("selected")
    require(type(selected) is int and 1 <= selected <= len(options),
            f"{key}: selected must be a one-based option number")
    choice = options[selected - 1]
    finish = {}
    if "finish" in design:
        strings(design["finish"], FINISH_LABELS, f"{key} design.finish")
        # Project only public directions. Never serialize a whole design object.
        finish = {k: design["finish"][k] for k in FINISH_LABELS}
    return dict(id=key, claim=" ".join(f"「{s.strip()}」" for s in [content["title"], *copy]),
                relations=content["relations"], accuracy=content["accuracy"],
                **{k: choice[k] for k in ("story", "layout", "hero")},
                **{k: design[k] for k in ("details", "depth", "type", "placement")}, **finish)


def check_baseline(rows, baseline):
    """Match by ID, allowing a subset. Only the camera, finish and shared style may vary on screen."""
    require(isinstance(baseline, list) and baseline, "Expected a non-empty baseline array")
    prior = {}
    for row in baseline:
        require(isinstance(row, dict) and isinstance(row.get("id"), str), "Invalid baseline id")
        key = row["id"]
        require(key not in prior, f"{key}: duplicate baseline id")
        prior[key] = row
    for row in rows:
        key = row["id"]
        require(key in prior, f"{key}: no matching baseline page")
        old = prior[key]
        require(planned(old) and planned(row), f"{key}: baseline comparison requires planned pages")
        before, after = project_fields(old), project_fields(row)
        require(old["content"] == row["content"], f"{key}: baseline content changed")
        for k in ("hero", "story", "layout", "details", "placement", "type"):
            require(before[k] == after[k], f"{key}: baseline {k} changed")


def fingerprint(row, prompt):
    data = json.dumps([row, prompt], ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(data.encode()).hexdigest()


def pending(rows, prompts):
    return {row["id"]: dict(fingerprint=fingerprint(row, prompts[row["id"]]),
                            scores=dict.fromkeys(LIMITS), science_pass=None,
                            decision="pending", observation="")
            for row in rows if planned(row)}


def storyboard(rows):
    """Compact private view for checking narrative and visual progression before generation."""
    def cell(value):
        return value.replace("|", r"\|").replace("\r\n", "\n").replace("\n", "<br>")

    lines = ["# 逐页策划总览（内部审阅）", ""]
    if any(planned(row) and "finish" in row["design"] for row in rows):
        lines.extend(["## 连续翻页检查", "",
                      "| 页 | 第一视点与阅读顺序 | 视角与前后关系 | 视觉层次 | 保护对象 |",
                      "|---|---|---|---|---|"])
        for row in rows:
            if not planned(row):
                lines.append(f"| {row['id']} | {cell(row['story'])} | 沿用原计划 | — | — |")
                continue
            projected = project_fields(row)
            fields = ("id", "story", "depth", "hierarchy", "preserve")
            lines.append("| " + " | ".join(cell(projected.get(k, "—")) for k in fields) + " |")
        lines.append("")
    for row in rows:
        if not planned(row):
            lines.extend([f"## {row['id']} · 沿用原计划", "", row["story"], ""])
            continue
        c, d = row["content"], row["design"]
        lines.extend([f"## {row['id']} · {c['kind']} · {c['title']}", "",
                      f"- **问题**　{c['question']}", f"- **结论**　{c['takeaway']}",
                      f"- **推理**　{c['reasoning']}"])
        for evidence in c["evidence"]:
            lines.append(f"- **依据**　{evidence['finding']}（{evidence['source']}，{evidence['conditions']}）")
        lines.extend([f"- **衔接**　{c['bridge']}", "",
                      "| 方案 | 第一视点与核对顺序 | 主对象与视觉编码 | 主次与留白 | 取舍 |",
                      "|---|---|---|---|---|"])
        for i, option in enumerate(d["options"], 1):
            label = f"**{i}（选中）**" if i == d["selected"] else str(i)
            cells = [cell(option[k]) for k in ("story", "hero", "layout", "tradeoff")]
            lines.append("| " + " | ".join([label, *cells]) + " |")
        lines.extend(["", f"**选案**　{d['selected']}/{len(d['options'])}　{d['reason']}", ""])
        if "finish" in d:
            lines.append(f"- **空间层次**　{d['depth']}")
            lines.extend(f"- **{label}**　{d['finish'][k]}" for k, label in FINISH_LABELS.items())
            lines.append("")
    return "\n".join(lines)


def read_reviews(rows, path):
    if not any(planned(row) for row in rows):
        return None
    require(path and Path(path).is_file(), "Missing preflight.json: run visual_brief.py with --preview, then review")
    return json.loads(Path(path).read_text("utf-8-sig"))


def check_review(row, prompt, reviews):
    key = row["id"]
    review = reviews.get(key) if isinstance(reviews, dict) else None
    require(isinstance(review, dict), f"{key}: missing preflight review")
    require(review.get("fingerprint") == fingerprint(row, prompt),
            f"{key}: stale preflight review, preview and review this page again")
    require(review.get("decision") == "pass", f"{key}: preflight review not passed")
    require(review.get("science_pass") is True, f"{key}: scientific review outstanding")
    strings(review, ("observation",), f"{key} preflight")
    scores = review.get("scores")
    require(isinstance(scores, dict) and scores.keys() == LIMITS.keys(),
            f"{key}: expected six preflight scores")
    for name, limit in LIMITS.items():
        require(type(scores[name]) is int and 0 <= scores[name] <= limit,
                f"{key}: {name} score outside 0..{limit}")
    total = sum(scores.values())
    require(total >= MIN_SCORE, f"{key}: preflight {total}/100 below {MIN_SCORE}, revise and review")
    return total
