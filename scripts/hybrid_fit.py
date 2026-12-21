"""Fit reviewed isolated ink or frame targets in a private copy. Paths relative to cwd."""
from hybrid import *
import win32com.client as win,sys,shutil
from zipfile import ZipFile
def openppt(file):
    with ZipFile(file) as z:
        if any("vbaproject" in n.lower() for n in z.namelist()):raise ValueError("macros")
    app=win.DispatchEx("PowerPoint.Application")
    if app.Name!="Microsoft PowerPoint":raise RuntimeError("PowerPoint required")
    return app.Presentations.Open(str(Path(file).resolve()),False,False,False)
def export(s,p,a):
    s.Export(str(p.resolve()),"PNG",a.shape[1],a.shape[0])
    b=read(p)
    assert a.shape==b.shape
    return b
def ink(a,box):
    l,t,r,b=box
    z=cv2.cvtColor(a[t:b,l:r],cv2.COLOR_RGB2GRAY)
    y,x=np.where(z<124)
    if not len(x):raise ValueError("empty ROI "+str(box))
    return np.array([x.min()+l,y.min()+t,np.ptp(x)+1,np.ptp(y)+1],float)
def run(deck,plan,out,steps=6):
    out.mkdir()
    plans=json.loads(plan.read_text('utf-8-sig'))
    shutil.copyfile(plan,out/'plan.json')
    saved=out/'start.pptx';shutil.copyfile(deck,saved)
    doc=openppt(saved)
    log=[]
    try:
        assert len(plans)==doc.Slides.Count
        for index,p in enumerate(plans,1):
            s=doc.Slides(index);a=read(p['source']);scale=doc.PageSetup.SlideWidth/a.shape[1]
            assert abs(doc.PageSetup.SlideHeight/scale-a.shape[0])<=1
            _,m=masks(a.shape,p)
            keys=list(p['fit']);shapes={o.Name:o for o in s.Shapes if o.Name in keys}
            assert len(keys)==len(shapes)==sum(o.Name in keys for o in s.Shapes)
            folder=out/str(index);folder.mkdir()
            def render(name):return export(s,folder/(str(name)+'.png'),a)
            b=render(0);best=score(a,b,m);history=[dict(step=0,metrics=best,accepted=True)]
            log.append(history)
            def loss(b,box):
                l,t,r,y=box
                return cv2.absdiff(cv2.GaussianBlur(a[t:y,l:r],(9,9),2),cv2.GaussianBlur(b[t:y,l:r],(9,9),2)).mean()
            for step in range(1,steps+1):
                changes={};previous={}
                for name in keys:
                    box=p['fit'][name];o=shapes[name]
                    if name in p.get('frames',{}):
                        target=np.array(p['frames'][name],float);cur=np.array([o.Left,o.Top,o.Width,o.Height])/scale
                    else:target,cur=ink(a,box),ink(b,box)
                    delta=target-cur
                    if max(abs(delta))<1 or max(abs(delta[:2]))>55:continue
                    old={k:getattr(o,k) for k in ['Left','Top']}
                    dx,dy=np.clip(delta[:2]+delta[2:]/2,-7,7)
                    if name in p.get('frames',{}):
                        if o.Type not in (3,6,13,19):raise ValueError(name)
                        if o.Type==3 and max(abs(delta[2:]/cur[2:]))<.05:
                            old.update(Width=o.Width,Height=o.Height)
                            o.Width,o.Height=float(target[2]*scale),float(target[3]*scale)
                            dx,dy=np.clip(delta[:2],-7,7)
                    elif o.Type==17 and not name.startswith('math') and name in p.get('font',[]):
                        f=o.TextFrame.TextRange.Font
                        if f.Size>0 and not o.TextFrame.WordWrap:
                            old['size']=f.Size;f.Size=round(f.Size*float(np.clip(target[2]/cur[2],.965,1.035))*2)/2
                            dx=np.clip(delta[0],-7,7)
                            if o.TextFrame.TextRange.BoundWidth>o.Width+1:f.Size=old['size']
                    o.Left=float(max(0,min(doc.PageSetup.SlideWidth-o.Width,o.Left+dx*scale)))
                    o.Top=float(max(0,min(doc.PageSetup.SlideHeight-o.Height,o.Top+dy*scale)))
                    previous[name]=old
                    changes[name]=dict(before=old,after={k:(getattr(o,k) if k!='size' else o.TextFrame.TextRange.Font.Size) for k in old},target=target.tolist(),actual=cur.tolist())
                if not changes:break
                def undo(n):
                    for k,v in previous[n].items():
                        if k=='size':shapes[n].TextFrame.TextRange.Font.Size=v
                        else:setattr(shapes[n],k,v)
                test=render(f'{step}-trial')
                trial=score(a,test)
                for n,c in changes.items():
                    box=p['fit'][n]
                    c['local_mae']=[float(loss(z,box)) for z in [b,test]]
                    c['kept']=c['local_mae'][1]<c['local_mae'][0]-.001
                    if not c['kept']:undo(n)
                cand=render(step);q=score(a,cand,m)
                ok=q['ssim']>=best['ssim']-1e-5 and q['mae']<=best['mae']+.005 and q['ms_ssim']>best['ms_ssim']
                history.append(dict(step=step,changes=changes,trial=trial,metrics=q,accepted=ok))
                if not ok:
                    for n in changes:undo(n)
                    break
                best=q;b=cand
                doc.SaveCopyAs(str((folder/f'{step}.pptx').resolve()),24)
            doc.SaveCopyAs(str((folder/'best.pptx').resolve()),24)
            (out/'log.json').write_text(json.dumps(log,indent=2))
            print(index,len(history),best['ssim'],flush=True)
        doc.SaveCopyAs(str((out/'best.pptx').resolve()),24)
    finally:doc.Saved=True;doc.Close()
    doc=openppt(out/'best.pptx')
    try:
        for i,p in enumerate(plans,1):
            a=read(p['source']);b=export(doc.Slides(i),out/f'{i}.png',a)
            step=max(r['step'] for r in log[i-1] if r['accepted'])
            if not np.array_equal(b,read(out/str(i)/f'{step}.png')):raise ValueError('reopen drift '+str(i))
        doc.SaveCopyAs(str((out/'best.pdf').resolve()),32)
    finally:doc.Close()
if __name__=='__main__':run(*map(Path,sys.argv[1:4]))
