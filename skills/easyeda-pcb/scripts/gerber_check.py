"""Independent check of the exported Gerber and drill files against the net list of the board dump: shorts, open nets, and nets that hang on
copper narrower than W mm. It knows nothing about the route files, so it also catches mistakes of the other tools.
usage: python -I gerber_check.py <project folder> [W]     (after `epcb.py dump` and `epcb.py gerber`)"""
import glob,re,sys,json,math,os
import numpy as np
from PIL import Image,ImageDraw
from scipy import ndimage as ndi
from collections import defaultdict
ROOT=sys.argv[1] if len(sys.argv)>1 else '.'; W=float(sys.argv[2]) if len(sys.argv)>2 else 0.12; X=os.path.join(ROOT,'build/gerber/x/')
BD=json.load(open(os.path.join(ROOT,'build/board.json'),encoding='utf-8')); PLANE=json.load(open(os.path.join(ROOT,'pcb.json'),encoding='utf-8')).get('rules',{}).get('plane_net','GND')
F=[f for k in ('*.GTL','*.G[0-9]*','*.GBL') for f in sorted(glob.glob(X+k),key=lambda f:int(re.sub(r'\D','',f.rsplit('.',1)[1]) or 0))]
if len(F)!=len(BD['layers']): sys.exit('expected %d copper Gerbers, found %s'%(len(BD['layers']),F))
if max(map(os.path.getmtime,F))<os.path.getmtime(os.path.join(ROOT,'build/board.json'))-600: print('WARNING: the Gerbers are older than the board dump, run `epcb.py gerber`')
def coords(f):
    s=open(f,encoding='utf-8').read(); q=re.search(r'%FS\w*X(\d)(\d)',s); d=10**int(q[2])*(1 if '%MOMM' in s else 1/25.4); return [(int(a)/d,int(b)/d) for a,b in re.findall(r'X(-?\d+)Y(-?\d+)',s)]
pt=[c for f in F for c in coords(f)]; X0,Y0=min(p[0] for p in pt)-1,max(p[1] for p in pt)+1; SX,SY=max(p[0] for p in pt)+1-X0,Y0-min(p[1] for p in pt)+1
G=max(0.02,round(math.sqrt(SX*SY/3e7),3)); NX,NY=int(SX/G)+1,int(SY/G)+1        # 0.02 mm grid up to 120 cm2, coarser above
if W<4*G: print('WARNING: %.3f mm grid is coarse for a %.2f mm neck'%(G,W))
def px(p): return ((p[0]-X0)/G,(Y0-p[1])/G)
def arc(a,b,c,cw):
    r=math.hypot(a[0]-c[0],a[1]-c[1]); t0=math.atan2(a[1]-c[1],a[0]-c[0]); t1=math.atan2(b[1]-c[1],b[0]-c[0])
    d=(t0-t1)%(2*math.pi) if cw else (t1-t0)%(2*math.pi); d=d or 2*math.pi; n=max(2,int(d/0.15)); s=-1 if cw else 1
    return [(c[0]+r*math.cos(t0+s*d*i/n),c[1]+r*math.sin(t0+s*d*i/n)) for i in range(1,n)]+[b]
def layer(fn):
    s=open(fn,encoding='utf-8').read(); q=re.search(r'%FS\w*X(\d)(\d)',s); DV=10**int(q[2])*(1 if '%MOMM' in s else 1/25.4); mac={}; ap={}
    for m in re.finditer(r'%AM(\w+)\*([^%]*)%',s):
        if m[2].startswith('4,'): v=[float(t) for t in m[2].split('*')[0].split(',')[3:-1]]; mac[m[1]]=list(zip(v[0::2],v[1::2]))
    for m in re.finditer(r'%ADD(\d+)([A-Za-z]\w*),?([^*]*)\*%',s): ap[int(m[1])]=(m[2],[float(t) for t in m[3].split('X') if t])
    im=Image.new('1',(NX,NY)); dr=ImageDraw.Draw(im)
    def flash(p,a):
        k,v=a
        if k=='C': r=v[0]/2; dr.ellipse([*px((p[0]-r,p[1]+r)),*px((p[0]+r,p[1]-r))],fill=1)
        elif k=='R': dr.rectangle([*px((p[0]-v[0]/2,p[1]+v[1]/2)),*px((p[0]+v[0]/2,p[1]-v[1]/2))],fill=1)
        elif k=='O':
            w,h=v[:2]; r=min(w,h)/2; line((p[0]-(w/2-r),p[1]-(h/2-r)),(p[0]+(w/2-r),p[1]+(h/2-r)),2*r)
        elif k=='Rect' and len(v)>2: c,z=math.cos(math.radians(v[2])),math.sin(math.radians(v[2])); dr.polygon([px((p[0]+x*c-y*z,p[1]+x*z+y*c)) for x,y in ((-v[0]/2,-v[1]/2),(v[0]/2,-v[1]/2),(v[0]/2,v[1]/2),(-v[0]/2,v[1]/2))],fill=1)      # rotated pad: macro 21,1,w,h,0,0,angle
        elif k in mac: dr.polygon([px((p[0]+x,p[1]+y)) for x,y in mac[k]],fill=1)
        elif k=='RoundRect': r,x1,y1,x2,y2=v[:5]; hx,hy=max(abs(x1),abs(x2))+r,max(abs(y1),abs(y2))+r; dr.rectangle([*px((p[0]-hx,p[1]+hy)),*px((p[0]+hx,p[1]-hy))],fill=1)
        else: raise SystemExit('aperture type %s is not known to this script'%k)
    def line(a,b,w):
        L=math.hypot(b[0]-a[0],b[1]-a[1]); r=w/2
        for q in (a,b): dr.ellipse([*px((q[0]-r,q[1]+r)),*px((q[0]+r,q[1]-r))],fill=1)
        if L: nx,ny=-(b[1]-a[1])/L*r,(b[0]-a[0])/L*r; dr.polygon([px(t) for t in ((a[0]+nx,a[1]+ny),(b[0]+nx,b[1]+ny),(b[0]-nx,b[1]-ny),(a[0]-nx,a[1]-ny))],fill=1)
    cur=(0,0); d=None; reg=False; path=[]; mode='1'
    for t in re.sub(r'%[^%]*%','',s).replace('\n','').replace('\r','').split('*'):
        if t.startswith('G04') or not t: continue
        if t=='G36': reg=True; path=[]; continue
        if t=='G37':
            if len(path)>2: dr.polygon([px(q) for q in path],fill=1)
            reg=False; path=[]; continue
        m=re.match(r'^(?:G54)?D(\d\d+)$',t)
        if m: d=int(m[1]); continue
        m=re.match(r'^(?:G0?([123]))?(?:X(-?\d+))?(?:Y(-?\d+))?(?:I(-?\d+))?(?:J(-?\d+))?(?:D0?([123]))?$',t)
        if not m: continue
        if m[1]: mode=m[1]
        if m[6] is None: continue
        p=(int(m[2])/DV if m[2] else cur[0],int(m[3])/DV if m[3] else cur[1]); pts=[p]
        if mode!='1' and m[6]=='1': pts=arc(cur,p,(cur[0]+int(m[4] or 0)/DV,cur[1]+int(m[5] or 0)/DV),mode=='2')
        if reg:
            if m[6]=='2':
                if len(path)>2: dr.polygon([px(q) for q in path],fill=1)
                path=[p]
            else: path+=pts
        elif m[6]=='1':
            q=cur
            for e in pts: line(q,e,ap[d][1][0]); q=e
        elif m[6]=='3': flash(p,ap[d])
        cur=p
    return np.array(im)
C=[layer(f) for f in F]
hol=[]
for f in [f for f in glob.glob(X+'*.DRL') if 'NPTH' not in f]:
    dt=open(f,encoding='utf-8').read(); ku=1 if 'METRIC' in dt else 25.4
    for m in re.finditer(r'^X(-?[\d.]+)Y(-?[\d.]+)(?:G85X(-?[\d.]+)Y(-?[\d.]+))?',dt,re.M):
        x,y=float(m[1])*ku,float(m[2])*ku
        if m[3]: x,y=(x+float(m[3])*ku)/2,(y+float(m[4])*ku)/2
        hol.append((x-X0,Y0-y))
hol=list({(round(x,3),round(y,3)) for x,y in hol})
pads=[p[:6]+[p[6]-X0,p[7]+Y0,p[8]-X0,p[9]+Y0] for p in BD['pad'] if p[2]]      # the dump is y down: y_gerber = -y
def analyse(w):
    lab=[]; off=0; st=np.ones((3,3))
    for c in C:
        m=c if not w else ndi.distance_transform_edt(np.pad(c,1))[1:-1,1:-1]*G>w/2-G/2
        l,n=ndi.label(m,st); l=np.where(l>0,l+off,0); off+=n; lab.append(l)
    par=list(range(off+1))
    def f(i):
        while par[i]!=i: par[i]=par[par[i]]; i=par[i]
        return i
    hs=set()
    for x,y in hol:
        r=int(0.32/G); i,j=int(x/G),int(y/G); q=set()
        for l in lab:
            u=l[max(0,j-r):j+r+1,max(0,i-r):i+r+1]; yy,xx=np.ogrid[-r:u.shape[0]-r,-r:u.shape[1]-r]; k=u[(xx**2+yy**2)<=(0.2/G)**2]; q|=set(np.unique(k[k>0]).tolist())
        q=sorted(q); 
        for k in q[1:]: par[f(k)]=f(q[0])
        if q: hs.add(q[0])
    R=[]
    for p in pads:
        best=0
        for li in ([len(C)-1] if p[3]==2 else [0] if p[3]==1 else [0,len(C)-1]):
            u=lab[li][int(p[7]/G)+1:max(int(p[9]/G),int(p[7]/G)+2),int(p[6]/G)+1:max(int(p[8]/G),int(p[6]/G)+2)]; k=u[u>0]
            if k.size: v,c=np.unique(k,return_counts=True); best=f(int(v[c.argmax()]))
        R.append(best)
    return R,{f(h) for h in hs}
r0,h0=analyse(0); r1,h1=analyse(W); bad=0
N=defaultdict(list)
for p,a,b in zip(pads,r0,r1): N[p[2]].append((p,a,b))
sh=defaultdict(set)
for p,a in zip(pads,r0): sh[a].add(p[2])
print('shorts:',[sorted(s) for a,s in sh.items() if a and len(s)>1] or 'none')
if any(a and len(s)>1 for a,s in sh.items()): print('  on this %.3f mm grid copper closer than about %.2f mm melts together. Redraw the place with copper.draw at 0.01 mm before you call it a short.'%(G,3*G))
gnd=[(p,b) for p,a,b in N[PLANE]]; g_=[b for _,b in gnd]; main=max(set(g_),key=g_.count) if g_ else 0; lost=sum(b!=main for b in g_)
print(PLANE,'pads',len(gnd),'not reaching the plane through copper >= %.2f mm:'%W,[(p[0]+'.'+str(p[1]),round(p[4],2),round(p[5],2)) for p,b in gnd if b!=main] or 'none')
for n,L in sorted(N.items()):
    if n==PLANE or len(L)<2: continue
    if len({a for _,a,_ in L})>1: bad+=1; print('OPEN',n,[(p[0]+'.'+str(p[1]),a) for p,a,_ in L][:8])
    elif len({b for *_,b in L})>1:
        bad+=1; g=defaultdict(list); [g[b].append(p[0]+'.'+str(p[1])) for p,_,b in L]; print('NECK <%.2f'%W,n,' | '.join(' '.join(v[:5]) for v in g.values()))
short=sum(1 for a,s in sh.items() if a and len(s)>1); print('nets',len(N),'plated holes',len(hol),'problems',bad+short+lost,'(grid %.3f mm)'%G); sys.exit(bool(bad+short+lost))
