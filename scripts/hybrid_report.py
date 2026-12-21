from hybrid_fit import ink
from hybrid import *
import sys,fitz
def report(plan,folder,out):
 out.mkdir(exist_ok=True)
 doc=fitz.open();html=['<meta charset=utf-8><style>body{font:18px Microsoft YaHei;background:#faf7ee;color:#163e35}img{width:100%}section{margin:4%}a{color:#156451}</style><section><h1>视觉复核 · 原稿 / 上轮 / 本轮</h1><p>下排为绝对差、热力图、叠加。框线为原稿青色和重建红色。SSIM 按亮度、全图原尺寸计算，校正分仅剔除 B 与 D。点击图片放大。</p>']
 allscores=[]
 for i,p in enumerate(json.loads(plan.read_text('utf8')),1):
  n=p.get('id',i);a=read(p['source']);b=read(folder/f'{i}.png');old=read(p['old'])
  ids,m=masks(a.shape,p);base=out/str(n);diffs(a,b,base)
  scores=[]
  for img in (old,b):
   q=score(a,img,m);q['CIEDE2000']=color_error(a,img);scores.append(q)
  print(n,[(round(q['ssim'],5),round(q['regions']['corrected']['ssim'],5),round(q['ms_ssim'],5),round(q['mae'],2)) for q in scores],flush=True)
  frame=b.copy();bounds={}
  for name,box in p['fit'].items():
   if name in p.get('frames',{}):continue
   q,r=[ink(z,box).astype(int) for z in (a,b)]
   bounds[name]=dict(ref=q.tolist(),actual=r.tolist(),delta=(r-q).tolist())
   for v,c in [(q,(0,179,197)),(r,(231,42,40))]:
    x,y,w,h=v;cv2.rectangle(frame,(x,y),(x+w,y+h),c,2)
  allscores.append(dict(page=n,old=scores[0],new=scores[1],ink=bounds))
  save(out/f'{n}-boxes.png',frame)
  tri=np.hstack([a,old,b]);save(out/f'{n}-full.png',tri)
  save(out/f'{n}-trip.jpg',cv2.resize(tri,(2016,378),interpolation=cv2.INTER_AREA))
  title=f"{n:02}    SSIM   {scores[0]['ssim']:.4f}  →  {scores[1]['ssim']:.4f}      MS-SSIM   {scores[0]['ms_ssim']:.4f}  →  {scores[1]['ms_ssim']:.4f}      MAE   {scores[0]['mae']:.2f}  →  {scores[1]['mae']:.2f}"
  html.append(f'<h2>{title}</h2><a href="{n}-full.png"><img src="{n}-trip.jpg"></a>')
  page=doc.new_page(width=1500,height=690)
  page.insert_text((20,29),title.replace('→','to'),fontsize=18)
  for j,s in enumerate(['Original','Previous','COM','Absolute','Heat','Overlay']):
   x=j%3*500;y=66+j//3*313;page.insert_text((x+9,y-9),s)
   if j<3:page.insert_image((x,y,x+499,y+281),stream=cv2.imencode('.png',[a,old,b][j][:,:,::-1])[1].tobytes())
   else:
    f=f'{n}-{["abs","heat","overlay"][j-3]}.png';page.insert_image((x,y,x+499,y+281),filename=str(out/f))
    html.append(f'<a href="{f}"><img style="width:33%" src="{f}"></a>')
  html.append(f'<details><summary>区域指标、墨迹框与颜色误差</summary><img src="{n}-boxes.png"><pre>'+json.dumps(allscores[-1],indent=2)+'</pre></details>')
 doc.save(out/'review.pdf',deflate=True)
 (out/'metrics.json').write_text(json.dumps(allscores,indent=2))
 (out/'review.html').write_text(''.join(html)+'</section>','utf8')
if __name__=='__main__':report(*map(Path,sys.argv[1:4]))
