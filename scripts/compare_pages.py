"""Build a self-contained comparison from unmodified drafts and native renders."""
from pathlib import Path
import json, argparse, base64, html
import hashlib
import os
from PIL import Image

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def report(manifest, out, deck=None):
    pages=json.loads(manifest.read_text('utf-8-sig'))
    if not pages:
        raise ValueError("Empty page list")
    sections=[]
    records=[]
    review = out.with_suffix(".review.json")
    if deck and review.exists():
        raise FileExistsError(review)
    for i,item in enumerate(pages,1):
        images=[]
        sizes=[]
        record = {"title": item["title"], "keep": item.get("keep", ""),
                  "decision": "pending", "observation": ""}
        for name,caption in [('draft','ImageGen 原始效果图'),('render','PowerPoint 原生渲染'),('initial','纠偏前的 PowerPoint 渲染')]:
            if name not in item and name=='initial':
                continue
            f=manifest.parent/item[name]
            with Image.open(f) as img:
                if img.format!='PNG':
                    raise ValueError('PNG required')
                sizes.append(img.size)
                img.verify()
            raw = f.read_bytes()
            if deck and name != "initial":
                try:
                    relative = os.path.relpath(f.resolve(), review.parent.resolve())
                except ValueError:  # Different Windows drives.
                    relative = str(f.resolve())
                record[name] = {"path": relative, "sha256": hashlib.sha256(raw).hexdigest()}
            data=base64.b64encode(raw).decode()
            caption = html.escape(item.get(name + "_caption", caption))
            images.append(f'<figure class="{name}"><figcaption>{caption}</figcaption><img alt="{caption}" src="data:image/png;base64,{data}"></figure>')
        # Allow different export resolutions and one pixel of aspect rounding.
        w, h = sizes[0]
        for width, height in sizes[1:]:
            if abs(width * h - w * height) > max(w, width):
                raise ValueError(f'Mismatched canvas aspect on page {i}')
        if deck:
            if not str(record['keep']).strip():
                raise ValueError(f'P{i:02} missing visual target (keep)')
            if record['draft']['sha256'] == record['render']['sha256']:
                raise ValueError(f'P{i:02} draft and render are identical files')
            records.append(record)
        title=html.escape(item['title'])
        note=html.escape(item.get('note',''))
        focus = html.escape(item.get('keep', ''))
        target = f'<p><strong>对照重点</strong>　{focus}</p>' if focus else ''
        sections.append(f'<section id="p{i}"><h2>{i:02}　{title}</h2>{target}<div>{"".join(images)}</div><p>{note}</p></section>')
    nav=''.join(f'<a href="#p{i}">{i:02}</a>' for i in range(1,len(pages)+1))
    with out.open('x',encoding='utf8') as f:
        f.write("""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>逐页对比</title>
<style>
body{margin:0;background:#f3f6fa;color:#102a4a;font-family:"Microsoft YaHei",sans-serif}
nav{position:sticky;top:0;background:#0a2547;color:white;padding:14px 3%;z-index:1}
a{color:#8ff4dd;text-decoration:none;padding:0 8px}
button{cursor:pointer;background:white;color:#123353;border:0;padding:7px 12px;margin-left:10px}
section{margin:2% 3% 4%;scroll-margin-top:86px} h2{font-size:23px}
section div{display:grid;grid-template-columns:1fr 1fr;gap:16px}
figure{margin:0}figcaption{padding:0 0 10px;color:#356078}
img{display:block;width:100%;cursor:zoom-in}p{font-size:16px;line-height:1.7}
.initial,.before .draft{display:none}.before .initial{display:block;grid-row:1;grid-column:1}
dialog{padding:0;border:0;max-width:97vw} dialog img{max-height:94vh;object-fit:contain;cursor:zoom-out}
@media(max-width:760px){section div{grid-template-columns:1fr}nav{line-height:2.4}}
</style><nav>逐页对比　"""+nav+"""<button onclick="document.body.classList.toggle('before')">切换左图　原稿 / 纠偏前</button></nav>"""
        +''.join(sections)+"""<dialog onclick="this.close()"><img alt="大图"></dialog><script>
let popup=document.querySelector('dialog')
document.querySelectorAll('figure img').forEach(el=>el.onclick=()=>{popup.firstChild.src=el.src;popup.showModal()})
if(!document.querySelector('.initial'))document.querySelector('button').hidden=true
</script></html>""")

    if deck:
        with review.open('x', encoding='utf8') as stream:
            json.dump({"deck_sha256": digest(deck), "pages": records}, stream,
                      ensure_ascii=False, indent=2)
        print(f"Review each pair and complete {review}")


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('manifest',type=Path)
    cli.add_argument('out',type=Path)
    cli.add_argument('--deck', type=Path, help='Also create a pending visual review for this PPTX')
    args=cli.parse_args()
    report(args.manifest, args.out, args.deck)

