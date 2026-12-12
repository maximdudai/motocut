"""Experimental fixed-mount LCD reader calibrated for the GSR600 at pitch -20."""
import subprocess as sp,time
from statistics import median

# upper left, upper right, lower left, lower right, middle, bottom
patterns={'111101':'0','010100':'1','011011':'2','010111':'3','110110':'4',
          '100111':'5','101111':'6','111111':'8','110111':'9','000000':''}
def read(b):
    def patch(x,y):
        return sum(b[(y+j)*160+x+k] for j in (-1,0,1) for k in (-1,0,1))/9
    if patch(72,10)>110 or patch(90,78)>120:return
    digits=''
    for x,y in [(47,39),(72,40),(98,42)]:
        bg=(patch(x,y-7)+patch(x,y+8))/2
        if bg<55:return
        if x==47:
            upper=patch(56,33)
            lower=patch(54,48)
            middle=min(patch(48,v) for v in (37,39,41))
            if upper<bg*.88 and lower>upper+10 and middle<bg*.92:digits='2'
            elif upper<bg*.91 and lower<bg*.92:digits='1'
            elif min(upper,lower)<bg*.9:return
            continue
        vals=[min(patch(x+u,y+v+k) for k in (-1,1)) for u,v in [(-7,-6),(9,-6),(-9,8),(7,8),(0,1),(-2,16)]]
        cutoff=bg-max(6,(bg-min(vals))*.33)
        bits=''.join('1' if val<cutoff else '0' for val in vals)
        if bits=='111100' and vals[5]<bg*.91:bits='111101'
        digit=patterns.get(bits)
        if digit is None or (not digit and digits):return
        if digit=='1' and patch(x+2,y-11)<bg*.83:digit='7'
        digits+=digit
    if digits and int(digits)<=299:return int(digits)

def validate(values):
    result={}
    for i,v in enumerate(values):
        if v is None:continue
        if i+2<len(values) and values[i+1]!=None and values[i+2]!=None and 0<v-values[i+1]<=14 and abs(v-2*values[i+1]+values[i+2])<=4:result[i]=v
        support=[u for u in values[max(0,i-2):i+3] if u is not None and abs(v-u)<=12]
        if (len(support)>=3 and abs(v-median(support))<=7) or (len(support)==2 and abs(v-median(support))<=2):result[i]=v
    return result

def scan(src,track,duration,status,view,gpu=True):
    filt='fps=2,'+view(20).replace('1080:h=1920','720:h=1280')+',crop=160:90:448:836,format=gbrp,extractplanes=r'
    args=["ffmpeg","-nostdin","-v","error"]+(["-hwaccel","cuda"] if gpu else [])+["-i",src,'-map',f'0:v:{track}','-an','-vf',filt,'-pix_fmt','gray','-f','rawvideo','-']
    values=[]
    since=time.monotonic()
    with sp.Popen(args,stdin=sp.DEVNULL,stdout=sp.PIPE,stderr=sp.DEVNULL,creationflags=getattr(sp,'CREATE_NO_WINDOW',0)) as p:
        while True:
            b=p.stdout.read(14400)
            if len(b)!=14400:break
            if len(values)%20==0:
                pct=min(100,len(values)*50/duration)
                eta=int((time.monotonic()-since)*(100-pct)/pct) if pct else 0
                status(f'Painel · {pct:.0f}%' + (f' · faltam ~{clock(eta)}' if eta else ''))
            values.append(read(b))
        if p.wait() or len(values)<2*duration-2:
            if gpu:return scan(src,track,duration,status,view,False)
            raise ValueError('Falhou a leitura do painel.')
    return validate(values)

def clock(seconds):
    m,s=divmod(int(seconds),60)
    h,m=divmod(m,60)
    return (f'{h} h ' if h else '')+(f'{m} min ' if m or h else '')+f'{s} s'

def reliable(samples):
    # Reject isolated clusters, including two identically misread LCD values.
    clean={}
    for i,v in samples.items():
        around=[(j,samples[j]) for j in range(i-6,i+7) if j in samples and j!=i]
        close=[u for j,u in around if abs(u-v)<=min(33,6+10*abs(j-i))]
        if len(close)<(4 if v>=160 else 2):continue
        if around and abs(v-median(u for j,u in around))>35:continue
        if v>=160 and not any(abs(v-u)<=12 for u in close):continue
        clean[i]=v
    return clean
