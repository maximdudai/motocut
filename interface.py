"""MotoCUT hybrid desktop. All ranking and rendering stay in engine.make."""
from html import escape
import os,sys,json,logging,re,shutil,time
from pathlib import Path
from datetime import datetime
from copy import deepcopy
from functools import lru_cache

VERSION='0.23'
ROOT=Path(__file__).resolve().parent
PACKAGED=(ROOT/'runtime/python312._pth').exists()
if PACKAGED:
    os.environ['PATH']=str(ROOT/'tools/ffmpeg-9.1-essentials_build/bin')+os.pathsep+os.environ.get('PATH','')
sys.path.insert(0,str(ROOT/'.runtime'/'qt'))
from PySide6.QtWidgets import QApplication,QProgressBar,QFileDialog,QMessageBox,QSizePolicy,QAbstractSpinBox
from PySide6.QtGui import QFontDatabase,QShortcut,QIcon,QImage,QDesktopServices,QKeySequence
from PySide6.QtCore import QUrl
from hybrid_widgets import (Qt, QThreadPool, QTimer, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLabel, QPixmap, QPainter, QPainterPath, QRectF, MINT, MUTED, STYLE,
    icon, box, add, row, label, button, number, scroll, clear, stamp, submit)
from hybrid_player import Player,inspect_source,preview_plan,build_view,camera,still
from hybrid_panels import Panels
from diagnostics import DEV
import engine,library,platform_ui,guide
from peaks import priorities,DEFAULTS

@lru_cache(maxsize=100)
def thumbnail(path,mtime):
    return still(path,.5)

def line():
    w=box(style='line');w.setFixedHeight(1)
    return w

def elide(widget,text,limit):
    widget.setText(widget.fontMetrics().elidedText(text,Qt.ElideMiddle,limit))
    widget.setToolTip(text)

class Tip(QPushButton):
    def __init__(self,owner,index):
        super().__init__('i')
        self.setObjectName('plain')
        self.setFixedSize(20,20)
        self.setStyleSheet('QPushButton#plain{min-height:18px;max-height:18px;min-width:18px;max-width:18px;padding:0;border:1px solid #536674;border-radius:9px;font-size:11px;color:#b1c6d3}')
        self.setToolTip(guide.topics[index][1])
        self.setAccessibleName('Ajuda · '+guide.topics[index][0])
        self.show_topic=lambda:owner.help_panel(index)
    def mouseDoubleClickEvent(self,event):self.show_topic()
    def keyPressEvent(self,event):
        if event.key() in (Qt.Key_Return,Qt.Key_Space):self.show_topic()
        else:super().keyPressEvent(event)

class Window(QWidget,Panels):
    def __init__(self):
        super().__init__()
        self.setObjectName('root')
        self.setMinimumSize(820,550)
        self.last_position=0
        self.setWindowTitle(f'MotoCUT - v{VERSION}'+('   [DEV]' if DEV else ''))
        self.setWindowIcon(QIcon(str(ROOT/'MotoCut.ico')))
        self.setAcceptDrops(True)
        self.settings=Path(os.environ.get('LOCALAPPDATA',Path.home()))/'MotoCut-GSR600.json'
        try:self.prefs=json.loads(self.settings.read_text(encoding='utf8'))
        except (OSError,ValueError):self.prefs={}
        if not isinstance(self.prefs,dict):self.prefs={}
        self.levels=priorities(self.prefs.get('priorities'))
        self.default_folder=str(Path.home()/'Videos'/'MotoCut')
        self.folder=self.prefs.get('output') or self.default_folder
        z=self.prefs.get('zoom','10%')
        self.opts=dict(zoom=int(z[:-1]) if z in [f'{x}%' for x in range(0,31,5)] else 10,
            ollama=True,traffic=True,center_mode='Automática',manual=(0,0),profile='Guiador',
            down=20,mix=True,rotation='Corte',road='Auto',pref='Equilibrado')
        if PACKAGED:
            from components import installed
            for key in ('traffic','ollama'):self.opts[key]=installed(key)
        self.marks={};self.checks={}
        self.busy=False;self.info=None;self.review=None
        self.serial=0;self.preview_id=0;self.timeline_id=0;self.lib_id=0
        self.expanded=set();self.sessions=[];self.prefer_library=True
        self.analysis_pool=QThreadPool(self);self.analysis_pool.setMaxThreadCount(1)
        self.thumb_pool=QThreadPool(self);self.thumb_pool.setMaxThreadCount(2)
        self.preview_pool=QThreadPool(self);self.preview_pool.setMaxThreadCount(1)
        self.map_pool=QThreadPool(self);self.map_pool.setMaxThreadCount(1)
        self.rider_flip=False
        self.last_alignment=None
        self.panel_open=False
        self.build()
        self.refresh_text()
        self.refresh_library()
        for key,fn in [('Ctrl+O',self.browse),('Ctrl+B',self.toggle_library),('F1',self.help_panel),
                       ('Ctrl+Return',self.export),('Ctrl+M',self.markers)]:
            QShortcut(QKeySequence(key),self,activated=fn)
        self.timer=QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(1000)

    def build(self):
        layout=QVBoxLayout(self)
        layout.setContentsMargins(23,10,23,18)
        layout.setSpacing(12)
        logo=label('');logo.setPixmap(icon('logo',MINT).pixmap(35,35))
        brand=label('MotoCUT',23,bold=True)
        brand.setStyleSheet('font-size:23px;font-weight:800;font-style:italic;letter-spacing:-1px')
        self.open_file=button('Escolher gravação',self.browse,'folder',tip='Abrir um INSV ou MP4 360° · Ctrl+O')
        self.drawer=button('Biblioteca',self.toggle_library,'stack',tip='Mostrar ou ocultar exportações · Ctrl+B')
        header=row(logo,brand,label('v'+VERSION,11,MUTED),self.drawer,None,
            button('Componentes',self.component_panel,'sliders',tip='Instalar Trânsito e Ollama'),self.open_file,
            button('',self.help_panel,'help',tip='Ajuda · F1'))
        self.library=box(pad=12,style='card')
        self.library.setFixedWidth(258)
        self.entries=box(gap=7)
        self.entries.layout().setAlignment(Qt.AlignTop)
        self.active_title=button('Sem gravação',self.back,'film','flat')
        self.active_title.setCheckable(True)
        add(self.library,row(label('Biblioteca',17,bold=True),None,
            button('',self.refresh_library,'refresh','plain','Atualizar sessões'),
            button('',self.toggle_library,'close','plain','Recolher biblioteca')),
            label('EM EDIÇÃO',11,MUTED,True),self.active_title,line(),
            label('EXPORTAÇÕES',11,MUTED,True),(scroll(self.entries),1))
        self.title=QLabel()
        self.title.setStyleSheet('font-size:32px;font-style:italic;font-weight:800;letter-spacing:-1px')
        self.title.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
        self.subtitle=label('INSV + LRV   ·   MP4 360°',12,MUTED)
        self.frame_button=button('Original',self.toggle_quality,'film',tip='Qualidade da prévia · Alternar entre original e LRV')
        self.player=Player(self.playback_error)
        self.player.stage.clicked.connect(self.stage_click)
        self.status=label('',13,MINT,True)
        self.status.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
        self.status.hide()
        self.elapsed=label('',12,MUTED)
        self.bar=QProgressBar()
        self.bar.setTextVisible(False);self.bar.setFixedHeight(8)
        self.bar.hide()
        self.message_row=row((self.status,1),self.elapsed)
        self.message_row.hide()
        self.center=add(box(gap=9),row((add(box(gap=2),self.title,self.subtitle),1),self.frame_button),
            (self.player,1),self.message_row,self.bar)
        self.right=box(pad=16,gap=8,style='card')
        self.right.setFixedWidth(370)
        self.config=box(gap=14)
        self.count=number(1,30,4)
        self.count.setButtonSymbols(QAbstractSpinBox.NoButtons)
        self.count.setFixedWidth(46)
        self.count.setAccessibleName('Número de clips')
        self.count.valueChanged.connect(self.refresh_text)
        self.low=number(5,60,12);self.high=number(5,60,30)
        self.low.setAccessibleName('Duração mínima em segundos')
        self.high.setAccessibleName('Duração máxima em segundos')
        self.low.setMinimumWidth(61);self.high.setMinimumWidth(61)
        counts=add(box(gap=6),row(label('Clips',13,bold=True),Tip(self,4),None),
            row(button('−',self.count.stepDown,tip='Menos um clip'),self.count,button('+',self.count.stepUp,tip='Mais um clip'),gap=3))
        times=add(box(gap=6),row(label('Duração (s)',13,bold=True),Tip(self,5),None),row(self.low,label('–',13,MUTED),self.high,gap=4))
        self.policies=[]
        self.policy='Variados'
        modes=row(gap=4)
        for text in ['Melhores','Variados','Inéditos']:
            b=button(text,lambda t=text:self.select(t))
            b.setCheckable(True)
            self.policies.append(b);add(modes,(b,1))
        self.explain=label('',12,MUTED,wrap=True)
        self.select('Variados')
        self.actions=box(gap=1)
        def link(title,fn,key):
            b=button(title,fn,key,'flat')
            b.setFixedHeight(40)
            detail=label('',13,'#d7e2eb')
            detail.setAttribute(Qt.WA_TransparentForMouseEvents)
            arrow=label('')
            arrow.setPixmap(icon('right',MUTED).pixmap(16,16))
            arrow.setAttribute(Qt.WA_TransparentForMouseEvents)
            r=QHBoxLayout(b);r.setContentsMargins(0,0,9,0)
            r.addStretch();r.addWidget(detail);r.addWidget(arrow)
            add(self.actions,b)
            return b,detail
        self.mark_button,self.mark_detail=link('Momentos',self.markers,'flag')
        self.adjust_button,self.adjust_detail=link('Ajustes',lambda:self.show_page(2),'sliders')
        self.dest_button,self.dest_detail=link('Destino',self.destination,'folder')
        self.analysis=label('',12,'#c8d8d6')
        self.priority_button=button('Ajustar prioridades   →',self.priorities,kind='flat')
        self.priority_button.setStyleSheet('color:#76efc4;padding:2px 0px;font-size:12px')
        local=add(box(pad=13,gap=5,style='local'),row(label('●   Análise local',14,MINT,True),None,Tip(self,9)),self.analysis,self.priority_button)
        add(self.config,row(label('Montagem',20,bold=True),None,label('9:16  ·  1080p',12,MUTED)),
            row(counts,None,times),row(label('Seleção',13,bold=True),Tip(self,8),None),
            modes,self.explain,line(),self.actions,local,None)
        self.config_scroll=scroll(self.config)
        self.inspector()
        self.go=button('',self.export,'arrow','green')
        self.go.setStyleSheet('QPushButton#green{min-height:32px;max-height:32px}')
        self.go.setLayoutDirection(Qt.RightToLeft)
        self.summary=label('',12,MUTED)
        self.summary.setAlignment(Qt.AlignCenter)
        self.review_panel=box(gap=11)
        self.review_scroll=scroll(self.review_panel);self.review_scroll.hide()
        add(self.right,self.tabs,*[(page,1) for page in self.pages],(self.review_scroll,1),self.go,self.summary)
        self.work=row(self.library,(self.center,1),self.right,gap=20)
        add(self,header,(self.work,1))

    def select(self,name):
        self.policy=name
        for b in self.policies:b.setChecked(b.text()==name)
        self.explain.setText({'Melhores':'Repete os destaques nas mesmas condições.',
            'Variados':'Preserva o melhor destaque e varia os restantes.',
            'Inéditos':'Exclui os excertos já usados nesta gravação.'}[name])

    def resizeEvent(self,event):
        super().resizeEvent(event)
        small=self.height()<775
        self.layout().setContentsMargins(14 if small else 24,8 if small else 15,14 if small else 24,10 if small else 18)
        self.config.layout().setSpacing(4 if self.height()<660 else 7 if small else 15)
        self.right.setFixedWidth(352 if self.width()<1250 else 380)
        self.right.layout().setContentsMargins(*([12 if small else 19]*4))
        self.player.strip.setFixedHeight(38 if small else 55)
        self.actions.layout().setSpacing(1 if small else 5)
        self.library.setFixedWidth(232 if self.width()<1350 else 265)
        self.arrange_library()
    def arrange_library(self):
        compact=self.width()<1120
        if compact and self.work.layout().indexOf(self.library)>=0:
            self.work.layout().removeWidget(self.library)
            self.library.setParent(self)
            self.panel_open=False
        if not compact and self.work.layout().indexOf(self.library)<0:
            self.work.layout().insertWidget(0,self.library)
        if compact:
            self.library.setGeometry(12,65,270,max(300,self.height()-80))
            self.library.raise_()
        visible=self.panel_open if compact else self.prefer_library
        self.library.setVisible(visible)
        self.drawer.setToolTip(('Recolher' if visible else 'Mostrar')+' biblioteca · Ctrl+B')
    def toggle_library(self):
        if self.width()<1120:self.panel_open=not self.panel_open
        else:self.prefer_library=not self.prefer_library
        self.arrange_library()
    def dragEnterEvent(self,event):
        if not self.busy and event.mimeData().hasUrls() and event.mimeData().urls()[0].isLocalFile():event.acceptProposedAction()
    def dropEvent(self,event):
        if not self.busy:self.open_source(event.mimeData().urls()[0].toLocalFile())
    def save(self):
        try:engine.save(self.settings,self.prefs)
        except OSError as exc:self.notice('Não foi possível guardar as preferências. '+str(exc))
    def notice(self,text):
        self.message_row.setVisible(bool(text))
        self.status.setVisible(bool(text))
        self.status.setText(text.replace('\n',' '))
        self.status.setToolTip(text)
    def refresh_text(self):
        if self.busy:return
        src=self.info
        name=Path(src['src']).stem if src else ''
        number=name.split('_')[-1] if name.startswith('VID_') else ''
        title='VOLTA' if number else name[:22] if src else 'NOVA VOLTA'
        self.title.setText(escape(title)+f' <span style="color:{MINT}">{escape(number)}</span>')
        self.active_title.setText(('Volta '+number if number else name[:19]) if src else 'Sem gravação')
        self.active_title.setChecked(bool(src and not self.review))
        self.active_title.setToolTip(name)
        self.open_file.setText('Trocar gravação' if src else 'Escolher gravação')
        self.subtitle.setText((stamp(src['duration'])+'   ·   '+('INSV + LRV' if src['insv'] else 'MP4 360°')) if src else 'INSV + LRV   ·   MP4 360°')
        self.subtitle.setToolTip(name)
        self.frame_button.setVisible(bool(src and src['insv'] and not self.review))
        self.frame_button.setText('Original · HD' if self.quality=='Original' else 'Leve · LRV')
        self.mark_button.setEnabled(bool(src))
        n=sum(map(len,self.marks.values()))
        self.player.strip.marks=[] if self.review else list(self.marks)
        self.player.strip.update()
        self.mark_detail.setText(str(n) if n else 'Adicionar')
        self.adjust_detail.setText(self.opts['pref'] if self.opts['mix'] else 'Contínua')
        elide(self.dest_detail,Path(self.folder).name or self.folder,122)
        self.dest_button.setToolTip(self.folder)
        enabled=[s for k,s in [('ollama','Ollama'),('traffic','Trânsito')] if self.opts[k]]
        self.analysis.setText('Ollama e Trânsito ligados' if len(enabled)==2 else enabled[0]+' ligado' if enabled else 'Análises opcionais desligadas')
        self.priority_button.setText('Ajustar prioridades   →' if self.levels==DEFAULTS else 'Prioridades editadas   →')
        n=self.count.value()
        self.go.setText((f'Gerar {n} clip'+('s' if n!=1 else '') if src else 'Escolher gravação')+'   ')
        self.summary.setText('Exportação  ·  1080 × 1920  ·  30 fps')
        self.go.setAccessibleName(self.go.text().strip())
        self.go.setEnabled(True)
        self.open_file.setVisible(bool(src or self.review))
        if self.review:
            self.title.setText('CLIP   '+self.review.stem.split('-')[-1])
            self.subtitle.setText('MP4   ·   '+self.review.name)
            self.go.setText('Voltar à montagem')
            self.go.setAccessibleName('Voltar à montagem')
            self.summary.setText('Vídeo exportado')
    def destination(self):
        path=QFileDialog.getExistingDirectory(self,'Pasta de saída',self.folder)
        if path:
            self.folder=path;self.prefs['output']=path
            self.save();self.refresh_text();self.refresh_library()
    def reset_history(self):
        if self.info and QMessageBox.question(self,'Permitir repetir excertos','Esquecer os excertos usados nesta gravação? Os vídeos e as caches ficam guardados.')==QMessageBox.Yes:
            try:engine.save(engine.history_file(self.info['src']),[])
            except OSError as exc:return self.notice(str(exc))
            self.notice('Histórico desta gravação limpo.')
    def options(self):
        opts=self.opts.copy()
        opts['flip']=self.prefs.get('flip_'+opts['profile'])
        opts['yaw']={'Frontal':0,'Traseira':180}.get(opts['road'],self.prefs.get(opts['profile'],0))
        return opts
    def browse(self):
        if self.busy:return
        file=QFileDialog.getOpenFileName(self,'Escolher gravação','','Vídeo 360° (*.insv *.mp4)')[0]
        if file:self.open_source(file)
    def keyPressEvent(self,event):
        if event.key()==Qt.Key_Escape and self.panel_open:
            self.panel_open=False;self.arrange_library()
        elif event.key()==Qt.Key_Space and not self.busy and (self.review or self.info):
            self.player.play()
        else:super().keyPressEvent(event)
    def stage_click(self):
        if self.busy:return
        if self.info or self.review:self.player.play()
        else:self.browse()
    def open_source(self,file):
        if self.busy:return
        if Path(file).suffix.lower() not in ('.insv','.mp4'):
            self.notice('Escolhe um INSV ou um MP4 360°.')
            return
        if not all(shutil.which(x) for x in ('ffmpeg','ffprobe')):
            return self.notice('Instala FFmpeg e FFprobe e verifica o PATH.')
        self.serial+=1
        serial=self.serial
        self.player.media.pause()
        self.player.stage.skeleton(True)
        self.notice('A verificar a gravação…')
        def invalid(err):
            if serial!=self.serial:return
            self.player.stage.skeleton(False)
            self.notice(err)
        def ready(info):
            if serial!=self.serial or self.busy:return
            if self.info and self.info['src']!=info['src']:
                self.opts.update(center_mode='Automática',manual=(0,0))
            if not self.info or self.info['src']!=info['src']:
                self.last_position=0
                self.view_mode='Ajustado'
                self.last_alignment=None
                self.marks={};self.checks={}
            self.info=info
            self.back(force=True)
        submit(lambda _:inspect_source(file),ready,invalid)
    def back(self,force=False):
        if self.busy:return
        if not self.review and not force:return
        self.review=None
        self.tabs.show();self.show_page(self.inspector_index);self.review_scroll.hide();self.player.reset()
        self.sync_camera()
        self.preview_id+=1;self.timeline_id+=1
        self.panel_open=False;self.arrange_library()
        self.notice('');self.refresh_text()
        if self.info:self.preview()
        else:
            self.player.stage.title='Escolhe a tua volta'
            self.player.stage.sub='Larga aqui um INSV ou MP4 360°'
    @staticmethod
    def alignment_text(a):
        if a.get('fallback'):return 'Sem referência segura · ângulo original'
        return f"{a['mode']}  ·  Horizontal {a['yaw']:+.1f}°  ·  Nivelamento {a['roll']:+.1f}°"
    def toggle_quality(self):
        if not self.info or self.review or self.busy:return
        self.quality='Leve' if self.quality=='Original' else 'Original'
        self.refresh_text()
        self.preview()

    def playback_error(self,message):
        self.player.stage.skeleton(False)
        if self.info and self.info['insv'] and not self.review and self.quality=='Original' and not self.busy:
            self.quality='Leve'
            self.refresh_text()
            self.schedule_preview()
            self.frame_button.setToolTip('Não foi possível reproduzir o original. A usar o LRV.')
        else:self.notice(message)

    def preview(self):
        self.live_timer.stop()
        self.preview_id+=1
        serial=self.preview_id
        info,opts=self.info,self.options()
        opts.update(view=self.view_mode,quality=self.quality,rider_flip=self.rider_flip)
        original=self.quality=='Original' or not info.get('insv',True)
        path=info['src'] if original else info['proxy']
        stage=self.player.stage
        stage.title='A preparar a prévia…'
        if stage.image.isNull():stage.skeleton(True)
        self.align_note.setText('A atualizar a imagem…')
        self.notice('A centrar em segundo plano…' if opts['center_mode']=='Automática' and self.view_mode=='Ajustado' else 'A atualizar a prévia…')
        self.preview_pool.clear()
        self.map_pool.clear()
        complete=False
        def current():
            return serial==self.preview_id and not self.busy and not self.review
        def apply(plan,final):
            nonlocal complete
            if not current() or complete:return
            complete=final
            coords,filt,a,track=plan
            player=self.player
            if player.media.source()!=QUrl.fromLocalFile(str(Path(path).resolve())):
                pos=player.media.position() if not player.media.source().isEmpty() else self.last_position
                resume=player.media.isPlaying()
                player.load(path,coords,pos,track)
                if resume:player.media.play()
            else:
                player.coords=coords;player.indices=None
                player.switch_track(track)
                player.draw()
            stage.badge=('Original · HD' if original else 'Leve · LRV') if final else 'A ajustar…'
            stage.update()
            if not final:return
            if 'flip' in a:self.rider_flip=a['flip']
            if a['mode']=='Automática':self.last_alignment=a
            self.timeline(info['proxy'],info['duration'],filt)
            text=self.alignment_text(a) if opts['view']=='Ajustado' else 'Só na prévia · '+opts['view']
            self.align_note.setText(text)
            self.notice(text if a.get('fallback') and info['dual'] else '')
        def failed(err):
            if not current():return
            stage.skeleton(False)
            stage.badge='Prévia provisória'
            stage.title='Prévia indisponível'
            stage.sub='Verifica a gravação ou o enquadramento'
            self.align_note.setText('Não foi possível atualizar a prévia.')
            self.notice(err)
        # Render the user's current settings without waiting for lens detection or calibration.
        def immediate(_):
            a=dict(yaw=0,roll=0)
            if opts['view']=='Ajustado':
                if opts['center_mode']=='Manual':a=dict(zip(('yaw','roll'),opts['manual']))
                elif self.last_alignment:a=self.last_alignment
            return build_view(info,opts.copy(),opts['yaw'],a)
        if info.get('insv',True):
            submit(immediate,lambda view:apply(view,False),pool=self.map_pool)
        submit(lambda _:preview_plan(info,opts.copy()),lambda view:apply(view,True),failed,pool=self.preview_pool)

    def timeline(self,path,duration,filt=''):
        self.timeline_id+=1
        token=self.timeline_id
        frames=[QImage() for _ in range(12)]
        self.player.strip.frames=frames
        self.player.strip.update()
        def task(i):
            if self.timeline_id!=token:return None
            return still(path,duration*(i+.5)/len(frames),filt)
        def render(i,data):
            if token==self.timeline_id and data:
                frames[i]=QImage.fromData(data)
                self.player.strip.update()
        for i in range(len(frames)):
            submit(lambda _,i=i:task(i),lambda data,i=i:render(i,data),pool=self.thumb_pool)
    def refresh_library(self):
        self.lib_id+=1
        token=self.lib_id
        roots=[self.folder,self.default_folder]
        def ready(items):
            if token!=self.lib_id:return
            if items and not self.sessions:self.expanded.add(items[0][1])
            self.sessions=items
            self.draw_sessions()
        submit(lambda _:library.exports(roots),ready,self.notice)
    def draw_sessions(self):
        clear(self.entries)
        if not self.sessions:
            add(self.entries,label('As tuas montagens vão aparecer aqui, agrupadas por sessão.',13,MUTED,wrap=True))
        for stamp_s,path,policy,clips in self.sessions:
            def toggle(path=path):
                self.expanded.symmetric_difference_update([path])
                self.draw_sessions()
            opened=path in self.expanded
            title=datetime.fromtimestamp(stamp_s).strftime('%d/%m/%Y   ·   %H:%M')
            h=button(title,toggle,'down' if opened else 'right','flat',str(path))
            h.setStyleSheet('color:#76efc4')
            add(self.entries,h,label(f"   {len(clips)} clip{'s' if len(clips)!=1 else ''}   ·   {policy}",12,MUTED))
            if opened:
                for file,seconds,reason in clips:
                    self.clip_button(self.entries,file,seconds,reason,lambda f=file:self.review_clip(f))
                add(self.entries,button('Abrir pasta',lambda p=path:self.launch(p),'folder'))
            add(self.entries,line())
    def clip_button(self,panel,file,seconds,reason,fn):
        from shiboken6 import isValid
        text=file.stem+f'    ·    {seconds} s'
        b=button('',fn,kind='flat',tip=text+' · '+reason)
        b.setFixedHeight(73)
        b.setStyleSheet('QPushButton#flat{padding:0px;min-height:70px;max-height:70px}')
        layout=QHBoxLayout(b);layout.setContentsMargins(6,5,6,5)
        image=label('')
        image.setFixedSize(40,56)
        image.setStyleSheet('background:#33414a;border-radius:8px')
        details=add(box(gap=5),label(text,12,bold=True),label(reason,11,MUTED))
        details.setAttribute(Qt.WA_TransparentForMouseEvents)
        image.setAttribute(Qt.WA_TransparentForMouseEvents)
        layout.addWidget(image);layout.addWidget(details,1)
        add(panel,b)
        if not file.is_file():
            b.setDisabled(True);details.layout().itemAt(1).widget().setText('Indisponível')
            return b
        def display(data):
            if not isValid(image) or not data:return
            pic=QPixmap();pic.loadFromData(data)
            thumb=QPixmap(80,112);thumb.fill(Qt.transparent)
            p=QPainter(thumb);p.setRenderHints(QPainter.Antialiasing|QPainter.SmoothPixmapTransform)
            path=QPainterPath();path.addRoundedRect(QRectF(thumb.rect()),16,16);p.setClipPath(path)
            p.drawPixmap(QRectF(thumb.rect()),pic,QRectF(0,20,108,151))
            p.end()
            thumb.setDevicePixelRatio(2)
            image.setPixmap(thumb)
        submit(lambda _:thumbnail(str(file),file.stat().st_mtime_ns),display,pool=self.thumb_pool)
        return b

    def launch(self,path):
        if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(path.resolve()))):self.notice('Não foi possível abrir '+str(path))
    def review_clip(self,file):
        if self.busy:return
        try:
            project=json.loads((file.parent/'projeto.json').read_text(encoding='utf-8-sig'))
            clips=[c for c in project['clips'] if re.fullmatch(r'Moto-\d+\.mp4',c['file']) and (file.parent/c['file']).resolve().parent==file.parent.resolve()]
            selected=next(c for c in clips if c['file']==file.name)
            if not file.exists():raise ValueError('Este ficheiro foi movido.')
        except (ValueError,KeyError,OSError,StopIteration,TypeError):
            self.notice('Não foi possível abrir este clip. Atualiza a biblioteca.');return
        self.serial+=1;self.preview_id+=1
        if not self.review:self.last_position=self.player.media.position()
        self.review=file;self.panel_open=False;self.arrange_library()
        self.player.reset()
        self.player.stage.title='A abrir o clip…';self.player.stage.sub=''
        self.player.load(file)
        self.timeline(file,selected['seconds'])
        self.tabs.hide()
        for page in self.pages:page.hide()
        self.review_scroll.show()
        panel=self.review_panel
        clear(panel)
        add(panel,label('Vídeos exportados',20,bold=True),label(file.parent.name,12,MUTED,wrap=True))
        for clip in clips:
            f=file.parent/clip['file']
            item=self.clip_button(panel,f,clip['seconds'],' · '.join(clip.get('reasons',[])[:2]),lambda f=f:self.review_clip(f))
            item.setCheckable(True);item.setChecked(f==file)
        peak=selected.get('peak_clip_s')
        if peak is not None:
            def jump():
                self.player.media.setPosition(int(peak*1000))
                self.player.media.play()
            add(panel,button('Ir ao destaque · '+stamp(peak),jump,'flag'))
        if selected.get('reasons'):
            add(panel,label(' · '.join(selected['reasons']),14,MINT,True,True))
        details=[]
        if 'peak_source_s' in selected:details.append('Na gravação · '+stamp(selected['peak_source_s']))
        if selected.get('priority'):details.append('Prioridade '+selected['priority'].lower())
        if project.get('panel'):details.append(f"Painel · {project['valid_samples']} leituras")
        if project.get('traffic'):details.append(f"Trânsito · {project.get('traffic_kept_samples',0)} amostras mantidas")
        ai=project.get('ollama') or {}
        if ai:
            details.append(f"Ollama · {ai.get('samples',0)} amostras · {ai.get('cache_hits',0)} em cache")
            for t,findings in ai.get('findings',{}).items():
                if selected['start']<=float(t)<selected['start']+selected['seconds']:
                    for hint,value in findings.items():
                        if value in ('likely','clear'):details.append(hint+(' · provável' if value=='likely' else ' · indícios fortes'))
        marks=project.get('marks_s',{})
        if marks:
            used=sum(any(c['start']<=float(t)<c['start']+c['seconds'] for c in clips) for t in marks)
            details.append(f'Momentos marcados incluídos · {used} de {len(marks)}')
        if project.get('alignment'):details.append(self.alignment_text(project['alignment']))
        add(panel,label('\n'.join(details),12,MUTED,wrap=True),
            row(button('Abrir pasta',lambda:self.launch(file.parent),'folder'),button('Leitor externo',lambda:self.launch(file))))
        if self.info and Path(project.get('source','')).resolve()==Path(self.info['src']).resolve():
            add(panel,button('Gerar outra versão',lambda:self.export(file),'refresh'))
        add(panel,None)
        self.notice(' · '.join(project.get('warnings',[])))
        self.refresh_text()
        self.player.media.play()

    def set_busy(self,active):
        self.busy=active
        for w in (self.open_file,self.tabs,*self.pages,self.review_scroll,self.library,self.frame_button,self.go,self.player):
            w.setEnabled(not active)
        self.bar.setVisible(active)
        self.elapsed.setVisible(active)
        if active:
            self.started=time.monotonic();self.tick()
            self.bar.setRange(0,0)
            self.go.setText('A processar…')
            self.player.media.pause()
            self.notice('A preparar a montagem…')
        else:
            self.elapsed.clear()
            self.refresh_text()
    def tick(self):
        if self.busy:self.elapsed.setText(stamp(time.monotonic()-self.started))
    def progress(self,text):
        self.notice(text)
        percent=re.search(r'(\d+)%$',text)
        steps=re.search(r'Ollama · (\d+)/(\d+)',text)
        if percent:
            self.bar.setRange(0,100);self.bar.setValue(int(percent[1]))
        elif steps:
            self.bar.setRange(0,int(steps[2]));self.bar.setValue(int(steps[1])-1)
        else:self.bar.setRange(0,0)
    def export(self,revision=None):
        if self.busy:return
        if self.review and not revision:return self.back()
        if not self.info:return self.browse()
        n,lo,hi=self.count.value(),self.low.value(),self.high.value()
        if lo>hi:return self.notice('O mínimo não pode exceder o máximo. Corrige a duração.')
        opts=self.options();info=self.info
        src=info['src'];dest=self.folder
        policy='Inéditos' if revision else self.policy
        marks=deepcopy(self.marks)
        levels=self.levels.copy()
        rotation={'Corte':0,'0,25 s':.25,'0,5 s':.5,'1 s':1}[opts['rotation']]
        self.prefs.update(output=dest,zoom=str(opts['zoom'])+'%')
        if opts['road']!='Auto':self.prefs[opts['profile']]=opts['yaw']
        self.save()
        self.serial+=1;self.preview_id+=1;self.timeline_id+=1
        self.set_busy(True)
        def task(progress):
            yaw,front,flip=camera(info,opts)
            return engine.make(src,dest,1 if revision else n,lo,yaw,status=progress,
                down=opts['down'],flip=flip,dynamic=opts['pref']!='Só estrada',mix=opts['mix'],
                fresh=policy,revision=revision,maximum=hi,rotation=rotation,preference=opts['pref'],
                traffic_enabled=opts['traffic'],marks=marks,levels=levels,zoom=opts['zoom'],
                ollama=opts['ollama'],center_mode=opts['center_mode'],manual=opts['manual'])
        def done(folder):
            self.set_busy(False)
            self.expanded={folder}
            self.refresh_library()
            self.review_clip(next(folder.glob('Moto-*.mp4')) if revision else folder/'Moto-01.mp4')
        def failed(err):
            self.set_busy(False)
            if not self.review and self.player.media.source().isEmpty():self.preview()
            QMessageBox.warning(self,'Exportação interrompida',err)
        submit(task,done,failed,self.progress,self.analysis_pool)
    def closeEvent(self,event):
        if self.busy:
            event.ignore()
            QMessageBox.information(self,'Montagem em curso','Espera pelo fim da exportação antes de fechar.')
            return
        self.serial+=1;self.timeline_id+=1;self.preview_id+=1
        for pool in (self.thumb_pool,self.preview_pool,self.map_pool,self.analysis_pool):pool.clear()
        self.player.reset()
        event.accept()

def main():
    app=QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName('MotoCUT')
    def callback_error(exc,value,tb):
        logging.error('Erro na interface',exc_info=(exc,value,tb))
        QMessageBox.warning(app.activeWindow(),'MotoCUT','Erro na interface. Consulta o registo local da aplicação.')
    sys.excepthook=callback_error
    app.setStyle('Fusion')
    for file in ROOT.glob('Inter-*.ttf'):QFontDatabase.addApplicationFont(str(file))
    app.setStyleSheet(STYLE)
    w=Window()
    w.showMaximized()
    platform_ui.taskbar_identity(w,f'MotoCUT - v{VERSION}')
    if PACKAGED and not w.prefs.get('components_seen'):
        QTimer.singleShot(200,w.component_panel)
    app.exec()
