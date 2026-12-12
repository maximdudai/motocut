"""Local NanoDet vehicle detection. Sample numbers are half-seconds."""
from pathlib import Path
import subprocess as sp
import sys
import math

def detector():
    sys.path.insert(0,str(Path(__file__).resolve().parent/'extras'))
    try:
        import numpy as np
        import cv2
    except ImportError as e:
        raise ValueError('Para analisar trânsito executa Instalar transito.cmd na pasta da app ou desativa Trânsito.') from e
    cv2.setNumThreads(3)
    if not Path(__file__).with_name('traffic.onnx').is_file():
        raise ValueError('Executa Instalar transito.cmd para obter o modelo NanoDet.')
    net=cv2.dnn.readNetFromONNX((Path(__file__).with_name('traffic.onnx')).read_bytes())
    def detect(data):
        frame=np.frombuffer(data,dtype=np.uint8).reshape(416,416,3)
        normalized=((frame-[103.53,116.28,123.675])/[57.375,57.12,58.395]).astype('f')
        net.setInput(cv2.dnn.blobFromImage(normalized))
        out=net.forward(net.getUnconnectedOutLayersNames())
        boxes=[]; probs=[]; types=[]
        for stride,cls,reg in zip([8,16,32,64],out[::2],out[1::2]):
            cls=cls[0]; ids=cls.argmax(axis=1)
            idx=np.where(np.isin(ids,[2,3,5,7]) & (cls.max(axis=1)>.38))[0]
            if not len(idx):continue
            val=reg[0,idx].reshape(-1,4,8)
            exp=np.exp(val-val.max(axis=2,keepdims=True))
            dist=(exp@np.arange(8))/exp.sum(axis=2)*stride
            for k,(l,t,r,b) in zip(idx,dist):
                y,x=divmod(int(k),416//stride)
                x=(x+.5)*stride-.5;y=(y+.5)*stride-.5
                boxes.append([float(x-l),float(y-t),float(l+r),float(t+b)])
                probs.append(float(cls[k,ids[k]]));types.append(int(ids[k]))
        result=[]
        for k in np.asarray(cv2.dnn.NMSBoxes(boxes,probs,.38,.5)).flatten():
            x,y,w,h=boxes[k]
            if w>=13 and h>=10 and 70<y+h/2<342:
                result.append((types[k],x+w/2,y+h/2,w))
        return result
    return detect

def follow(tracks,boxes):
    live=[]; events={}
    for box in boxes:
        kind,x,y,w=box
        matches=[]
        for k,seq in enumerate(tracks):
            j,u,v,s=seq[-1]
            d=math.hypot(x-u,y-v)
            if j==kind and .54<w/s<1.85 and d<max(39,.95*s):
                matches.append((d+abs(w-s),k))
        seq=tracks.pop(min(matches)[1])[-3:] if matches else []
        seq.append(box);live.append(seq)
        if len(seq)<3:continue
        _,u,v,s=seq[0]
        if kind==3:events['Outra mota']=6
        if w>1.45*s and w>=45 and abs(x-208)<105:
            events['Aproximação possível']=10
        if abs(x-u)>44 and abs(x-208)+26<abs(u-208) and abs(x-208)<86 and w>26:
            events['Movimento lateral possível']=11
    return live,events

def scan(proxy,insv,yaw,duration,status):
    detect=detector()
    src=('crop=iw/2:ih:'+str(int(90<abs(yaw)%360<270))+'*iw/2:0,v360=input=fisheye:ih_fov=190:iv_fov=190' if insv else f'v360=input=equirect:yaw={yaw}')
    vf='fps=2,'+src+':output=flat:w=416:h=416:h_fov=89:v_fov=89,format=bgr24'
    cmd=['ffmpeg','-nostdin','-v','error','-i',proxy,'-an','-vf',vf,'-f','rawvideo','-']
    events={};tracks=[];i=0
    with sp.Popen(cmd,stdout=sp.PIPE,stderr=sp.DEVNULL,creationflags=getattr(sp,'CREATE_NO_WINDOW',0)) as p:
        try:
            while True:
                data=p.stdout.read(416*416*3)
                if len(data)!=416*416*3:break
                if i%20==0:status(f'Trânsito · {int(50*i/duration)}%')
                tracks,found=follow(tracks,detect(data))
                if found:events[i]=found
                i+=1
        finally:
            if p.poll() is None and len(data)==416*416*3:p.kill()
        if p.wait() or i<2*duration-2:raise ValueError('Análise de trânsito incompleta.')
    return events
