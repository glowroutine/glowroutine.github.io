import os, sys, io, time, urllib.request
from PIL import Image, ImageDraw, ImageOps
lines=[l.split() for l in open('_tmp/wanted.txt') if l.strip()]
os.makedirs('img',exist_ok=True); os.makedirs('_tmp/sheets',exist_ok=True)
def get(pid):
    url=f'https://images.pexels.com/photos/{pid}/pexels-photo-{pid}.jpeg?auto=compress&cs=tinysrgb&w=2000'
    for i in range(4):
        try:
            req=urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0'})
            return Image.open(io.BytesIO(urllib.request.urlopen(req,timeout=60).read())).convert('RGB')
        except Exception as e:
            print('retry',pid,e); time.sleep(3)
    return None
done=set(open('_tmp/done.txt').read().split()) if os.path.exists('_tmp/done.txt') else set()
tiles=[]
for key,pid in lines:
    slug,n=key.split('|')
    if slug=='CAND': os.makedirs('_tmp/cand',exist_ok=True); out=f'_tmp/cand/{n}-{pid}.jpg'; size=(1400,1120)
    elif slug=='HERO': out=f'glow-hero-{n}.jpg'; size=(1400,1120)
    elif n=='0': out=f'{slug}.jpg'; size=(1600,1067)
    else: out=f'img/{slug}-{n}.jpg'; size=(900,600)
    tag=f'{key}={pid}'
    if tag in done and os.path.exists(out): continue
    im=get(pid)
    if im is None: print('FAILED',key,pid); continue
    im=ImageOps.fit(im,size,Image.LANCZOS,centering=(0.5,0.45))
    im.save(out,'JPEG',quality=82,optimize=True,progressive=True)
    done.add(tag); tiles.append((key,pid,out))
open('_tmp/done.txt','w').write('\n'.join(sorted(done)))
# contact sheets of what changed in this run, 12 per sheet
for i in range(0,len(tiles),12):
    W,H=420,280; sheet=Image.new('RGB',(W*4,(H+26)*3),'white'); d=ImageDraw.Draw(sheet)
    for j,(key,pid,out) in enumerate(tiles[i:i+12]):
        t=ImageOps.fit(Image.open(out),(W-6,H-6)); x=(j%4)*W; y=(j//4)*(H+26)
        sheet.paste(t,(x+3,y+3)); d.text((x+6,y+H),f'{key} {pid}',fill='black')
    sheet.save(f'_tmp/sheets/sheet-{i//12:02d}.jpg',quality=70)
print('done',len(tiles))
