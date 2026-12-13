"""Playback only. The export path continues to use engine.make."""
import json,re,subprocess,logging
from functools import lru_cache
import numpy as np
from pathlib import Path
from PySide6.QtGui import QImage, QLinearGradient
from PySide6.QtCore import QUrl,QRect,QPointF,QTimer
from PySide6.QtMultimedia import QMediaPlayer,QVideoSink,QAudioOutput
from hybrid_widgets import (Qt, QWidget, QFrame, QVBoxLayout, Signal, QPainter, QPainterPath,
    QRectF, QColor, QPen, MINT, icon, button, row, label, add, stamp, motion_enabled)
import engine,centering

def inspect_source(path):
    src=Path(path)
    insv=src.suffix.lower()=='.insv'
    proxy=src
    if insv:
        m=re.fullmatch(r'VID_(\d{8}_\d{6})_00_(\d+)\.insv',src.name,re.I)
        if not m:raise ValueError('Mantém o nome VID original da câmara.')
        proxy=src.with_name(f'LRV_{m[1]}_01_{m[2]}.lrv')
        if not proxy.is_file():raise ValueError('Coloca junto ao INSV o ficheiro '+proxy.name)
    info=json.loads(engine.run('ffprobe','-v','error','-probesize','131072','-analyzeduration','100000','-show_format','-show_streams','-of','json',src))
    streams=[v for v in info['streams'] if v['codec_type']=='video']
    if not streams:raise ValueError('A gravação não tem vídeo.')
    first=streams[0]
    duration=float(first.get('duration') or info['format']['duration'])
    dual=insv and len(streams)>=2 and all(abs(v['width']/v['height']-1)<.06 for v in streams[:2])
    if not dual and first['width']!=2*first['height']:
        raise ValueError('Usa um INSV compatível ou um MP4 360° de proporção 2:1.')
    return dict(src=str(src),proxy=str(proxy),insv=insv,dual=dual,duration=duration)

def camera(info,opts):
    yaw=opts['yaw']
    if info['insv'] and opts['road']=='Auto':yaw=detect_lens(info['src'],Path(info['src']).stat().st_mtime_ns,yaw)
    front=int(90<abs(yaw)%360<270)
    flip=opts['flip']
    if flip is None:flip=info['insv'] and detect_flip(info['src'],Path(info['src']).stat().st_mtime_ns,front)
    return yaw,front,flip

def preview_filter(info,opts,yaw,front,a,proxy=True):
    if info['insv']:
        rider=opts.get('view')=='Condutor' and info['dual']
        filt=engine.view(opts['down'],rider,opts.get('rider_flip',False),small=True,
                         zoom=opts['zoom'],yaw=a['yaw'],roll=a['roll'])
        if proxy:
            # LRV stores stream zero on the right, the packed INSV on the left.
            side=front if rider else 1-front
            filt=f'crop=iw/2:ih:{side}*iw/2:0,'+filt
        elif not info['dual']:
            filt=f'crop=iw/2:ih:{front}*iw/2:0,'+filt
    else:
        filt=engine.projection(yaw+a['yaw'],opts['zoom']).replace('output=flat:',f"output=flat:roll={a['roll']}:")
        filt=filt.replace('1080:h=1920','270:h=480')
    return filt.split(',setsar')[0]

@lru_cache(maxsize=8)
def lookup(filt,square=False):
    # Project normalised coordinates once and reuse them throughout playback.
    size=1024 if square else 512
    y,x=np.indices((size,1024),dtype=np.uint16)
    data=np.stack((x*64+32,y*(65536//size)+(32768//size),np.zeros_like(x))).tobytes()
    fmt='gbrp16le'
    cmd=['ffmpeg','-v','error','-f','rawvideo','-pix_fmt',fmt,'-s',f'1024x{size}','-i','-',
        '-vf',filt.replace('270:h=480','720:h=1280'),'-frames:v','1','-pix_fmt',fmt,'-f','rawvideo','-']
    raw=subprocess.run(cmd,input=data,capture_output=True,check=True,
        creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0)).stdout
    return np.frombuffer(raw,'<u2').reshape(3,1280,720)[:2].astype(np.uint32)

@lru_cache(maxsize=8)
def detect_lens(src,mtime,fallback):
    return engine.road_lens(src,fallback)

@lru_cache(maxsize=8)
def detect_flip(src,mtime,front):
    return engine.orientation(src,front)

def build_view(info,opts,yaw,a):
    front=int(90<abs(yaw)%360<270)
    rider=opts['view']=='Condutor' and info['dual']
    proxy=opts['quality']=='Leve' and info['insv']
    filt=preview_filter(info,opts,yaw,front,a,proxy)
    coords=lookup(filt,info['dual'] and not proxy)
    track=1-front if rider else front
    return coords,preview_filter(info,opts,yaw,front,a),a,track if info['dual'] and not proxy else 0

def preview_plan(info,opts,report=None):
    yaw=opts['yaw']
    if info['insv'] and opts['road']=='Auto':
        yaw=detect_lens(info['src'],Path(info['src']).stat().st_mtime_ns,yaw)
    front=int(90<abs(yaw)%360<270)
    if opts['view']=='Condutor' and info['dual']:
        flip=opts['flip']
        if flip is None:flip=detect_flip(info['src'],Path(info['src']).stat().st_mtime_ns,front)
        opts['rider_flip']=flip
        a=dict(mode='Condutor',yaw=0,roll=0,flip=flip)
    elif opts['view']=='Original':
        a=dict(mode='Sem correção',yaw=0,roll=0)
    else:
        a=centering.resolve(info['src'],front,int(info['duration']),opts['down'],opts['zoom'],
            opts['center_mode'],opts['manual'],info['dual'],engine.ff,engine.view)
    return build_view(info,opts,yaw,a)

def still(file,t,filt=''):
    vf=(filt+',' if filt else '')+'scale=108:192'
    return engine.ff('-ss',str(t),'-i',str(file),'-an','-vf',vf,'-frames:v','1',
                     '-c:v','png','-f','image2pipe','-')

def rounded(p,rect,r=12):
    path=QPainterPath()
    path.addRoundedRect(QRectF(rect),r,r)
    p.setClipPath(path)

class Stage(QWidget):
    clicked=Signal()
    def __init__(self):
        super().__init__()
        self.image=QImage()
        self.setMinimumSize(180,200)
        self.setCursor(Qt.PointingHandCursor)
        self.playing=False
        self.title='Escolhe a tua volta'
        self.sub='Larga aqui um INSV ou MP4 360°'
        self.badge='9:16'
        self.phase=0
        self.loading=False
        self.shimmer=QTimer(self)
        self.shimmer.timeout.connect(self.animate)
    def animate(self):
        self.phase=(self.phase+.035)%1
        self.update()
    def skeleton(self,on):
        self.loading=on
        if on and motion_enabled():self.shimmer.start(32)
        else:self.shimmer.stop()
        self.update()
    def mouseReleaseEvent(self,e):
        if e.button()==Qt.LeftButton:self.clicked.emit()
    def paintEvent(self,e):
        p=QPainter(self)
        p.setRenderHints(QPainter.Antialiasing|QPainter.SmoothPixmapTransform)
        rounded(p,self.rect(),18)
        bg=QLinearGradient(0,0,self.width(),self.height())
        bg.setColorAt(0,QColor('#22383d'))
        bg.setColorAt(1,QColor('#12191f'))
        p.fillRect(self.rect(),bg)
        if self.loading and self.image.isNull():
            h=self.height()-20
            w=min(self.width()-16,int(h*9/16))
            x=(self.width()-w)//2
            start=x-2*w+self.phase*4*w
            grad=QLinearGradient(start,0,start+2*w,h*.24)
            for k,c in [(0,'#233038'),(.5,'#40535c'),(1,'#233038')]:grad.setColorAt(k,QColor(c))
            p.setBrush(grad);p.setPen(Qt.NoPen)
            p.drawRoundedRect(x,10,w,h,14,14)
            p.setPen(QColor('#edf6f5'))
            p.drawText(self.rect(),Qt.AlignCenter,'A abrir…')
            return
        if self.image.isNull():
            p.setPen(QPen(QColor('#2c454b'),1))
            for i in range(-self.height(),self.width(),30):
                p.drawLine(i,self.height(),i+self.height(),0)
            x,y=self.width()//2,self.height()//2
            icon('film',MINT).paint(p,x-23,y-72,46,46)
            p.setPen(Qt.white)
            font=p.font()
            font.setBold(True);font.setPixelSize(22);p.setFont(font)
            p.drawText(0,y-18,self.width(),36,Qt.AlignCenter,self.title)
            font.setBold(False);font.setPixelSize(13);p.setFont(font)
            p.setPen(QColor('#bed1d7'))
            p.drawText(0,y+18,self.width(),38,Qt.AlignCenter,self.sub)
            return
        size=self.image.size().scaled(self.width()-16,self.height()-16,Qt.KeepAspectRatio)
        rect=QRect(0,0,size.width(),size.height())
        rect.moveCenter(self.rect().center())
        rounded(p,rect)
        p.drawImage(rect,self.image)
        if self.playing:return
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(7,15,20,190))
        badge=QRect(rect.left()+9,rect.top()+9,min(rect.width()-18,125),25)
        p.drawRoundedRect(badge,8,8)
        x,y=rect.center().x(),rect.bottom()-36
        p.drawEllipse(QPointF(x,y),22,22)
        icon('play').paint(p,x-10,y-10,20,20)
        p.setPen(Qt.white)
        font=p.font();font.setPixelSize(11);p.setFont(font)
        p.drawText(badge,Qt.AlignCenter,self.badge)

class Strip(QWidget):
    seek=Signal(int)
    def __init__(self):
        super().__init__()
        self.setFixedHeight(52)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setAccessibleName('Linha temporal')
        self.frames=[]
        self.ms=self.total=0
        self.marks=[]
    def mousePressEvent(self,e):
        self.seek.emit(max(0,min(self.total-1,int(e.position().x()*self.total/self.width()))))
    mouseMoveEvent=mousePressEvent
    def keyPressEvent(self,e):
        if e.key() in (Qt.Key_Left,Qt.Key_Right):
            self.seek.emit(max(0,min(self.total,self.ms+(5000 if e.key()==Qt.Key_Right else -5000))))
        else:super().keyPressEvent(e)
    def paintEvent(self,e):
        p=QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r=self.rect().adjusted(0,3,0,-3)
        rounded(p,r,10)
        p.fillRect(r,QColor('#222c33'))
        n=max(1,len(self.frames))
        for i,im in enumerate(self.frames):
            x=i*self.width()//n
            w=(i+1)*self.width()//n-x
            dest=QRect(x,3,w,r.height())
            if im.isNull():
                p.fillRect(dest.adjusted(2,0,-2,0),QColor('#32404a'))
            else:
                h=min(im.height(),round(im.width()*r.height()/w))
                p.drawImage(dest,im,QRect(0,int((im.height()-h)*.32),im.width(),h))
        x=int(self.width()*self.ms/max(1,self.total))
        p.fillRect(x,0,self.width()-x,self.height(),QColor(6,14,18,70))
        for t in self.marks:p.fillRect(int(self.width()*t*500/max(1,self.total)),0,3,18,QColor('#ffc061'))
        p.setClipping(False)
        p.fillRect(x,0,3,self.height(),QColor(MINT))
        p.fillRect(x-4,0,11,7,QColor(MINT))
        if self.hasFocus():
            p.setBrush(Qt.NoBrush);p.setPen(QPen(QColor(MINT),2));p.drawRoundedRect(r.adjusted(1,1,-1,-1),10,10)

class Player(QFrame):
    def __init__(self,fail):
        super().__init__()
        self.setLayout(QVBoxLayout())
        self.layout().setContentsMargins(0,0,0,0)
        self.layout().setSpacing(8)
        self.media=QMediaPlayer(self)
        self.audio=QAudioOutput(self)
        self.audio.setVolume(.6)
        self.media.setAudioOutput(self.audio)
        self.sink=QVideoSink(self)
        self.media.setVideoSink(self.sink)
        self.stage=Stage()
        self.strip=Strip()
        self.toggle=button('',self.play,'play','green','Reproduzir ou pausar')
        self.toggle.setFixedSize(40,38)
        self.sound=button('',self.mute,'sound','plain','Ativar ou silenciar som')
        self.time=label('00:00 / 00:00',12)
        self.time.setMinimumWidth(118)
        self.transport=row(self.time,None,button('',lambda:self.skip(-5000),'rew','plain','Recuar 5 s'),
            self.toggle,button('',lambda:self.skip(5000),'forward','plain','Avançar 5 s'),None,self.sound)
        add(self,(self.stage,1),self.transport,self.strip)
        self.projector=None
        self.sink.videoFrameChanged.connect(self.frame)
        self.media.positionChanged.connect(self.position)
        self.media.durationChanged.connect(self.duration)
        self.media.mediaStatusChanged.connect(self.restore_position)
        self.media.playbackStateChanged.connect(self.state)
        self.media.errorOccurred.connect(lambda *args:fail('Prévia indisponível · '+self.media.errorString()))
        self.strip.seek.connect(self.media.setPosition)
        self.coords=None
        self.last=None
        self.reset()
    def restore_position(self,status):
        if status==QMediaPlayer.LoadedMedia and self.track:self.switch_track(self.track)
        if self.pending and status==QMediaPlayer.BufferedMedia:
            target=self.pending
            self.pending=0
            token=self.generation
            def seek():
                if token==self.generation:self.media.setPosition(target)
            QTimer.singleShot(0,seek)
    def reset(self):
        self.stage.skeleton(False)
        self.track=0
        self.pending=0
        self.generation=getattr(self,'generation',0)+1
        self.media.stop()
        self.media.setSource(QUrl())
        self.last=None
        self.stage.image=QImage()
        self.stage.update()
        self.coords=self.indices=None
        self.strip.frames=[];self.strip.marks=[]
        self.duration(0)
        self.transport.hide();self.strip.hide()
    def switch_track(self,track):
        self.track=track
        if len(self.media.videoTracks())>track and self.media.activeVideoTrack()!=track:
            pos=self.media.position()
            self.media.setActiveVideoTrack(track)
            self.media.setPosition(pos)
    def load(self,file,coords=None,position=0,track=0):
        self.coords=coords
        self.indices=None
        self.last=None
        self.stage.badge='9:16  ·  Prévia' if coords is not None else '9:16  ·  Exportado'
        self.transport.show();self.strip.show()
        self.track=track
        self.pending=position
        self.media.setSource(QUrl.fromLocalFile(str(Path(file).resolve())))
        self.media.play()
        self.media.pause()
    def frame(self,frame):
        if not frame.isValid():return
        self.last=frame
        self.draw()
    def draw(self):
        if self.last is None:return
        if self.coords is not None and self.projector is not False and self.last.width()>=3000:
            try:
                if self.projector is None:
                    from preview_gpu import Projector
                    self.projector=Projector()
                    logging.info('OpenCL preview: %s',self.projector.name)
                img=self.projector.render(self.last,self.coords)
                if img is not None:
                    self.present(img)
                    return
            except Exception:
                logging.exception('OpenCL preview unavailable')
                self.projector=False
        img=self.last.toImage()
        if img.isNull():return
        if self.coords is not None:
            if img.format() not in (QImage.Format_RGB32,QImage.Format_ARGB32,
                                    QImage.Format_ARGB32_Premultiplied,QImage.Format_RGBA8888,
                                    QImage.Format_RGBA8888_Premultiplied,QImage.Format_RGBX8888):
                img=img.convertToFormat(QImage.Format_RGB32)
            w,h=img.width(),img.height()
            if self.indices is None or self.shape!=(w,h):
                self.shape=(w,h)
                self.indices=(self.coords[1]*h>>16)*w+(self.coords[0]*w>>16)
            pixels=np.frombuffer(img.constBits(),dtype=np.uint32).reshape(h,-1)[:,:w]
            dst=pixels.take(self.indices)
            img=QImage(dst.data,dst.shape[1],dst.shape[0],dst.strides[0],img.format()).copy()
        self.present(img)
    def present(self,img):
        if self.stage.loading:self.stage.skeleton(False)
        self.stage.image=img
        self.stage.update()
    def state(self,*args):
        on=self.media.isPlaying()
        self.toggle.setIcon(icon('pause' if on else 'play','#09221a'))
        self.stage.playing=on
        self.stage.update()
    def position(self,ms):
        self.time.setText(stamp(ms/1000)+' / '+stamp(self.strip.total/1000))
        self.strip.ms=ms
        self.strip.update()
    def duration(self,total):
        self.strip.total=total
        self.position(self.media.position())
    def skip(self,ms):
        self.media.setPosition(max(0,min(self.strip.total,self.media.position()+ms)))
    def play(self):
        if self.media.isPlaying():self.media.pause()
        else:self.media.play()
    def mute(self):
        self.audio.setMuted(not self.audio.isMuted())
        self.sound.setIcon(icon('mute' if self.audio.isMuted() else 'sound'))
