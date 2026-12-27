"""Extract reviewed straight PDF strokes with nested group opacity and token anchors."""
import argparse
import json
import math
from pathlib import Path
import fitz

def extract(page, box):
    area = fitz.Rect(box)
    if area.is_empty or not page.rect.contains(area) or page.rotation:
        raise ValueError("Use an unrotated page with a valid crop in PDF points")
    groups, lines, excluded = {}, [], []
    for item in page.get_drawings(extended=True):
        level = item['level']
        groups = {k:v for k,v in groups.items() if k < level}
        if item['type'] == 'group':
            groups[level] = item
            continue
        if item['type'] != 's':
            continue
        if not area.contains(item['rect'] + (-.001,-.001,.001,.001)):
            continue
        if len(item['items']) != 1 or item['items'][0][0] != 'l' or any(
                g['blendmode'] != 'Normal' for g in groups.values()):
            excluded.append(item['seqno'])
            continue
        _, a, b = item['items'][0]
        alpha = item['stroke_opacity'] * math.prod(g['opacity'] for g in groups.values())
        lines.append(dict(id='stroke'+str(item['seqno']), start=list(a), end=list(b),
                          alpha=alpha, width=item['width'],
                          color=''.join(f'{round(c*255):02X}' for c in item['color'])))
    tokens = []
    for block in page.get_text('dict',clip=area,flags=0)['blocks']:
        for line in block.get('lines',[]):
            for run in line['spans']:
                tokens.append(dict(text=run['text'],box=run['bbox'],direction=line['dir'],size=run['size']))
    return dict(box=box, strokes=lines, tokens=tokens, unsupported_strokes=excluded)

if __name__ == '__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('pdf')
    cli.add_argument('page',type=int)
    cli.add_argument('out',type=Path)
    cli.add_argument('--box',type=float,nargs=4,required=True)
    a=cli.parse_args()
    with fitz.open(a.pdf) as doc:
        if not 1 <= a.page <= len(doc):
            cli.error('Bad page number')
        data=extract(doc[a.page-1],a.box)
    with a.out.open('x',encoding='utf8') as f:
        json.dump(data,f,indent=2,ensure_ascii=False)
    print(len(data['strokes']), 'strokes,',len(data['tokens']),'runs. Review clips and fills separately.')

