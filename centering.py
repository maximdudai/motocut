"""Estimate a single camera correction from two red dashboard displays.
Calibration uses the same v360 projection as the renderer, independent of OCR.
"""
from functools import lru_cache
from pathlib import Path
from statistics import median
import tempfile,math,logging
from concurrent.futures import ThreadPoolExecutor

W,H=270,480
LIMIT=10

def display_pair(rgb):
    """Locate two compact red displays flanking a darker central dial."""
    red=set()
    for i in range(W*int(.51*H),W*H):
        r,g,b=rgb[i*3:i*3+3]
        if r>=75 and r>1.8*max(g,b):
            red.add(i)
    boxes=[]
    while red:
        stack=[red.pop()]
        points=[]
        while stack:
            i=stack.pop()
            points.append(i)
            for k in (i-W,i+W,i-1,i+1):
                if abs(k%W-i%W)>1:continue
                if k in red:
                    red.remove(k)
                    stack.append(k)
        if len(points)<90:continue
        xs=[i%W for i in points]
        left,right=min(xs),max(xs)
        top,bottom=min(points)//W,max(points)//W
        w,h=right-left+1,bottom-top+1
        if not (13<=w<=62 and 8<=h<=56 and .55<=w/h<=3.3):continue
        if len(points)<w*h*.35 or left<2 or right>=W-2 or bottom>=H-2:continue
        boxes.append((left,right,top,bottom,len(points)))
    pairs=[]
    for a in boxes:
        for b in boxes:
            gap=b[0]-a[1]
            if not 30<=gap<=120 or abs(b[2]-a[2])>22:continue
            if not .52<(b[1]-b[0])/(a[1]-a[0])<1.9:continue
            x=(a[1]+b[0])/2
            if abs(x-W/2)>48:continue
            span=(b[0]+b[1]-a[0]-a[1])/2
            if not 1.8<span/((b[1]-b[0]+a[1]-a[0])/2)<5:continue
            slope=math.degrees(math.atan2(b[2]-a[2],span))
            pairs.append((min(a[4],b[4]),x-(W-1)/2,slope,a[0],b[1],max(a[3],b[3])))
    return max(pairs)[1:] if pairs else None

def measure(raw):
    size=W*H*3
    rows=[display_pair(raw[i:i+size]) for i in range(0,len(raw)-size+1,size)]
    rows=[row for row in rows if row]
    if len(rows)<3:return None
    x=median(r[0] for r in rows)
    slope=median(r[1] for r in rows)
    good=[r for r in rows if abs(r[0]-x)<=4 and abs(r[1]-slope)<=3]
    if len(good)<3:return None
    return (median(r[0] for r in good),median(r[1] for r in good),len(good))

def solve(base,horizontal,level):
    # Finite differences capture the effect of yaw on apparent tilt and vice versa.
    x,y=base[:2]
    a,b=(horizontal[0]-x)/5,(level[0]-x)/5
    c,d=(horizontal[1]-y)/5,(level[1]-y)/5
    det=a*d-b*c
    if abs(det)<.5:return None
    yaw=(b*y-d*x)/det
    roll=(c*x-a*y)/det
    if abs(yaw)>15 or abs(roll)>10:return None
    return round(max(-LIMIT,min(LIMIT,yaw)),1),round(max(-6,min(6,roll)),1)

def decode(ff,*args):
    try:
        return ff('-hwaccel','cuda',*args)
    except ValueError:
        logging.debug('NVDEC unavailable for sample, retrying in software')
        return ff(*args)

@lru_cache(maxsize=2)
def reference_frames(src,mtime,track,duration,ff):
    # Keep only five lossless samples per lens in memory across zoom/pitch edits.
    def extract(portion):
        return decode(ff,'-ss',str(duration*portion),'-i',src,'-map',f'0:v:{track}','-an',
                      '-vf','scale=768:768','-frames:v','1','-c:v','png','-f','image2pipe','-')
    with ThreadPoolExecutor(max_workers=2) as pool:
        return tuple(pool.map(extract,(.1,.3,.5,.7,.9)))

def estimate(src,track,duration,down,zoom,ff,view):
    with tempfile.TemporaryDirectory() as temp:
        pattern=Path(temp)/'%d.png'
        frames=reference_frames(str(src),Path(src).stat().st_mtime_ns,track,duration,ff)
        for i,data in enumerate(frames,1):
            (Path(temp)/f'{i}.png').write_bytes(data)
        def sample(yaw,roll,z=0):
            filt=view(down,small=True,zoom=z,yaw=yaw,roll=roll)+',format=rgb24'
            raw=ff('-i',pattern,'-vf',filt,'-f','rawvideo','-')
            return measure(raw)
        base=sample(0,0)
        if not base:return None
        a,b=sample(5,0),sample(0,5)
        if not a or not b:return None
        result=solve(base,a,b)
        if not result:return None
        yaw,roll=result
        check=sample(yaw,roll,zoom)
        if not check or abs(check[0])>5 or abs(check[1])>3:return None
        return dict(yaw=yaw,roll=roll,samples=check[2],before_px=base[0],after_px=check[0])

@lru_cache(maxsize=12)
def cached_estimate(src,mtime,track,duration,down,zoom,ff,view):
    return estimate(src,track,duration,down,zoom,ff,view)

def resolve(src,track,duration,down,zoom,mode,manual,dual,ff,view):
    if mode=='Manual':
        yaw,roll=manual
        if not all(-LIMIT<=v<=LIMIT for v in manual):raise ValueError('Ângulo inválido.')
        return dict(mode=mode,yaw=yaw,roll=roll)
    if mode!='Automática':raise ValueError('Centragem inválida.')
    if dual:
        try:result=cached_estimate(str(src),Path(src).stat().st_mtime_ns,track,duration,down,zoom,ff,view)
        except (ValueError,OSError):result=None
        if result:return dict(mode=mode,**result)
    return dict(mode=mode,yaw=0,roll=0,fallback=True)
