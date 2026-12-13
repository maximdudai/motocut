"""Configuration, markers and help for the hybrid desktop."""
from html import escape
from shiboken6 import isValid
from pathlib import Path
from PySide6.QtWidgets import QSlider,QTextBrowser
from hybrid_widgets import (Qt, QLabel, QPixmap, QTimer, MUTED, MINT, sheet, add, label,
    row, scroll, button, box, number, clear, stamp, submit)
from hybrid_player import camera
import engine,guide,vision,components
from peaks import MARKS,HINTS,DEFAULTS,GROUPS,LEVELS

class Panels:
    def component_panel(self):
        if self.busy:
            self.notice('Aguarda o fim da exportação para instalar componentes.')
            return
        from threading import Event
        from PySide6.QtWidgets import QProgressBar
        d,body,foot=sheet(self,'Componentes',610,510)
        add(body,label('O editor já está pronto. Escolhe as análises opcionais que queres usar. A instalação precisa de internet. Os vídeos ficam neste computador.',13,MUTED,wrap=True))
        actions={}
        cancel=Event()
        progress=QProgressBar()
        progress.setFixedHeight(8)
        progress.setTextVisible(False)
        progress.setStyleSheet('QProgressBar{background:#37464b;border-radius:4px} QProgressBar::chunk{background:#76efc4;border-radius:4px}')
        progress.hide()
        status=label('',13,MUTED,wrap=True)
        def update(data):
            message,done,total=data
            progress.setRange(0,100 if total else 0)
            if total:
                progress.setValue(round(done*100/total))
                message+=f' · {done/1e6:.0f} de {total/1e6:.0f} MB'
            status.setText('A cancelar…' if cancel.is_set() else message)
        def reset():
            for key,b in actions.items():
                ready=components.installed(key)
                b.setText('Instalado' if ready else 'Instalar')
                b.setEnabled(not ready)
            progress.hide()
            stop.hide()
            close.show()
            d.installing=False
        def start(key):
            cancel.clear()
            for b in actions.values():b.setEnabled(False)
            d.installing=True
            close.hide()
            stop.show()
            progress.show()
            update(('A preparar a transferência…',0,0))
            def finish(ok,error=''):
                reset()
                if error:
                    actions[key].setText('Repetir')
                    actions[key].setEnabled(True)
                status.setText(error or ('Instalação concluída.' if ok else 'Instalação cancelada.'))
                if ok:
                    self.opts[key]=True
                    self.sync_camera()
                self.refresh_text()
            submit(lambda report:components.install(key,report,cancel),finish,lambda error:finish(False,error),update)
        for key,title,size,desc in [
            ('traffic','Trânsito',components.TRAFFIC_SIZE,'NanoDet e OpenCV detetam veículos e aproximações na estrada.'),
            ('ollama','Ollama · Qwen3-VL','≈ 5 GB','Procura indícios de acidentes, polícia e imprevistos. Reserva 10 GB livres para a instalação.')]:
            b=button('Instalar',lambda k=key:start(k),kind='green')
            actions[key]=b
            card=box(pad=14,gap=8,style='card')
            add(card,row(label(title,15,bold=True),label(size,12,MUTED),None,b),label(desc,13,MUTED,wrap=True))
            add(body,card)
        add(body,progress,status)
        stop=button('Cancelar transferência',cancel.set)
        close=button('Continuar',d.accept,kind='green')
        add(foot,stop,close)
        reset()
        d.exec()
        if components.PACKAGED:
            self.prefs['components_seen']=True
            self.save()

    def inspector(self):
        self.inspector_index=0
        self.controls={}
        self.tabs=row(gap=4)
        self.pages=[self.config_scroll]
        self.view_mode='Ajustado'
        self.quality='Original'
        self.live_timer=QTimer(self)
        self.live_timer.setSingleShot(True)
        self.live_timer.timeout.connect(self.live_preview)
        for i,name in enumerate(('Clips','Câmara','Ajustes')):
            b=button(name,lambda i=i:self.show_page(i))
            b.setCheckable(True)
            b.setChecked(i==0)
            add(self.tabs,(b,1))
        def page():
            body=box(gap=9)
            area=scroll(body)
            area.hide()
            self.pages.append(area)
            return body
        def segment(body,key,title,options,initial):
            if title:add(body,label(title,13,bold=True))
            bar=row(gap=4)
            self.controls[key]={}
            for value,caption in options:
                b=button(caption,lambda k=key,v=value:self.edit_option(k,v))
                b.setCheckable(True)
                b.setChecked(initial==value)
                b.setAccessibleName(title+' · '+caption)
                b.setStyleSheet('QPushButton{padding:5px 2px;font-size:12px;border-radius:9px}')
                self.controls[key][value]=b
                add(bar,(b,1))
            add(body,bar)
        def choices(body,key,title,values):
            segment(body,key,title,[(v,v) for v in values],self.opts[key])

        cam=page()
        add(cam,row(label('Enquadramento',18,bold=True),None,
            button('Repor',self.reset_camera,'refresh','plain','Repor os ajustes de câmara')))
        segment(cam,'view','',[('Original','Sem correção'),('Ajustado','Ajustado'),('Condutor','Condutor')],self.view_mode)
        self.align_note=label('Escolhe uma gravação para ver a prévia.',12,MUTED,wrap=True)
        add(cam,self.align_note)
        choices(cam,'profile','Posição da câmara',['Guiador','Stick invisível','Outra'])
        choices(cam,'road','Lente da estrada',['Auto','Frontal','Traseira'])
        segment(cam,'down','Inclinação vertical',[(i,f'{i}°') for i in (8,14,20)],self.opts['down'])
        self.zoom_value=label('',14,MINT,True)
        self.zoom_slider=QSlider(Qt.Horizontal)
        self.zoom_slider.setAccessibleName('Zoom frontal')
        self.zoom_slider.setRange(0,6)
        self.zoom_slider.valueChanged.connect(lambda n:self.edit_option('zoom',n*5))
        add(cam,row(label('Zoom frontal',13,bold=True),None,self.zoom_value),self.zoom_slider)
        segment(cam,'center_mode','Centragem',[('Automática','Automática'),('Manual','Manual')],self.opts['center_mode'])
        self.manual_rows=box(gap=6)
        self.axes=[]
        for i,title in enumerate(('Horizontal','Nivelamento')):
            slider=QSlider(Qt.Horizontal)
            slider.setRange(-20,20)
            slider.setAccessibleName(title)
            number_label=label('',13,MINT,True)
            number_label.setFixedWidth(55)
            self.axes.append((slider,number_label))
            slider.valueChanged.connect(lambda n,i=i:self.change_axis(i,n))
            add(self.manual_rows,row(label(title,12),(slider,1),number_label))
        self.flip_button=button('Inverter condutor 180°',self.invert_rider,'refresh')
        add(cam,self.manual_rows,self.flip_button,None)

        other=page()
        add(other,label('Edição',18,bold=True))
        segment(other,'mix','',[(True,'Montagem'),(False,'Contínua')],True)
        choices(other,'pref','Preferência de planos',['Só estrada','Estrada','Equilibrado','Condutor'])
        choices(other,'rotation','Transição entre lentes',['Corte','0,25 s','0,5 s','1 s'])
        add(other,label('Análise local',17,bold=True))
        for key,title,note in [('ollama','Ollama','Procura indícios de acidentes, polícia e imprevistos. As marcas pedem verificação mesmo com o varrimento desligado.'),
                               ('traffic','Trânsito','Acompanha veículos e estima movimentos relativos.')]:
            segment(other,key,title,[(True,'Ligado'),(False,'Desligado')],True)
            add(other,label(note,12,MUTED,wrap=True))
        self.clear_history=button('Permitir repetir excertos',self.reset_history,'refresh')
        add(other,self.clear_history,None)
        self.sync_camera()

    def show_page(self,index):
        if self.review or self.busy:return
        self.inspector_index=index
        for i,page in enumerate(self.pages):
            page.setVisible(i==index)
            self.tabs.layout().itemAt(i).widget().setChecked(i==index)

    def sync_camera(self):
        dual=bool(self.info and self.info.get('dual',False))
        for key,items in self.controls.items():
            value=self.view_mode if key=='view' else self.opts[key]
            for k,b in items.items():b.setChecked(k==value)
        self.controls['view']['Condutor'].setEnabled(dual)
        self.clear_history.setEnabled(bool(self.info))
        self.flip_button.setVisible(dual and self.view_mode=='Condutor')
        self.manual_rows.setVisible(self.opts['center_mode']=='Manual')
        self.zoom_slider.blockSignals(True)
        self.zoom_slider.setValue(self.opts['zoom']//5)
        self.zoom_slider.blockSignals(False)
        self.zoom_value.setText(str(self.opts['zoom'])+'%')
        for (slider,number_label),v in zip(self.axes,self.opts['manual']):
            slider.blockSignals(True);slider.setValue(round(v*2));slider.blockSignals(False)
            number_label.setText(f'{v:+.1f}°')
        for b in self.controls['pref'].values():b.setStyleSheet('QPushButton{padding:5px 1px;font-size:11px}')

    def change_axis(self,index,n):
        values=list(self.opts['manual'])
        values[index]=n/2
        self.edit_option('manual',tuple(values))

    def edit_option(self,key,value):
        if key in ('ollama','traffic') and value and components.PACKAGED and not components.installed(key):
            self.sync_camera()
            return self.component_panel()
        if key=='view':self.view_mode=value
        else:self.opts[key]=value
        if key in ('profile','road'):self.checks.clear()
        if key in ('center_mode','manual','down','zoom','road','profile'):
            self.view_mode='Ajustado'
        self.sync_camera()
        self.refresh_text()
        if key in ('view','profile','road','down','zoom','manual','center_mode'):
            self.schedule_preview()

    def reset_camera(self):
        self.opts.update(profile='Guiador',road='Auto',down=20,zoom=10,center_mode='Automática',manual=(0,0))
        self.checks.clear()
        self.view_mode='Ajustado'
        self.sync_camera()
        self.schedule_preview()

    def invert_rider(self):
        self.prefs['flip_'+self.opts['profile']]=not self.rider_flip
        self.save()
        self.schedule_preview()

    def schedule_preview(self):
        if self.info and not self.review:
            self.preview_id+=1
            self.live_timer.start(95)

    def live_preview(self):
        if self.info and not self.busy and not self.review:self.preview()

    def priorities(self):
        d,body,foot=sheet(self,'Prioridades de seleção',810,760)
        add(body,label('Quanto mais alta a prioridade, mais peso tem o evento na escolha dos clips.',13,MUTED,wrap=True))
        buttons={}
        draft=self.levels.copy()
        def choose(name,i):
            draft[name]=i
            for n,b in enumerate(buttons[name]):b.setChecked(n==i)
        for group,names in GROUPS:
            add(body,label(group.upper(),12,MINT,True))
            for name in names:
                title=label(name,13)
                title.setMinimumWidth(210)
                line=row(title,gap=5)
                buttons[name]=[]
                for i,text in enumerate(LEVELS):
                    b=button(text,lambda name=name,i=i:choose(name,i))
                    b.setCheckable(True)
                    b.setAccessibleName(name+' · '+text)
                    buttons[name].append(b)
                    add(line,(b,1))
                choose(name,draft[name])
                add(body,line)
        def reset():
            for name in buttons:choose(name,DEFAULTS[name])
        add(foot,button('Repor recomendadas',reset),button('Guardar prioridades',d.accept,kind='green'))
        if d.exec():
            self.levels=draft
            self.prefs['priorities']=draft
            self.save();self.refresh_text()

    def markers(self):
        if self.busy or self.review:return
        if not self.info:return self.browse()
        self.player.media.pause()
        d,body,foot=sheet(self,'Momentos prioritários',710,560)
        t=self.player.media.position()//1000
        kind=row(gap=4)
        chosen=[MARKS[0]]
        def select_mark(name):
            chosen[0]=name
            for i,n in enumerate(MARKS):kind.layout().itemAt(i).widget().setChecked(n==name)
        for name in MARKS:
            item=button(name,lambda n=name:select_mark(n))
            item.setCheckable(True)
            add(kind,(item,1))
        select_mark(MARKS[0])
        minute=number(0,9999,t//60);second=number(0,59,t%60)
        message=label('O tempo parte da posição da prévia. Cada marca é verificada localmente.',13,MUTED,wrap=True)
        rows=box(gap=7)
        info=self.info
        records=self.marks
        def refresh():
            clear(rows)
            if not records:add(rows,label('Ainda não adicionaste momentos.',14,MUTED))
            for tick,names in sorted(records.items()):
                for n in names:
                    jump=button(stamp(tick/2),lambda t=tick:self.player.media.setPosition(t*500))
                    status=self.checks.get((tick,n),'Por verificar')
                    add(rows,row(jump,label(n,13,bold=True),None,label(status,12,MINT),
                        button('Remover',lambda t=tick,n=n:remove(t,n))))
            self.refresh_text()
        def remove(t,n):
            records[t].remove(n)
            self.checks.pop((t,n),None)
            if not records[t]:del records[t]
            refresh()
        def verify():
            if not records:return
            ticks=sorted(records)
            opts=self.options()
            for tick in ticks:
                for n in records[tick]:self.checks[tick,n]='A verificar…'
            refresh()
            def task(progress):
                yaw=camera(info,dict(opts,flip=False))[0]
                return vision.analyse(info['src'],Path(info['proxy']),yaw,ticks,progress)[0]
            def finish(results,error=''):
                if records is not self.marks or opts['road']!=self.opts['road']:return
                for tick in ticks:
                    for n in records.get(tick,[]):
                        value=results.get(tick,{}).get(HINTS[MARKS.index(n)])
                        self.checks[tick,n]={'clear':'Indícios fortes','likely':'Provável','uncertain':'Inconclusivo','absent':'Não detetado'}.get(value,'Sem verificação')
                if isValid(d) and d.isVisible():
                    message.setText(error or 'Verificação concluída. A marca mantém a prioridade escolhida.')
                    refresh()
            submit(task,finish,lambda e:finish({},e),pool=self.analysis_pool)
        def insert():
            tick=(minute.value()*60+second.value())*2
            n=chosen[0]
            if tick>=2*int(info['duration']):
                message.setText('Tempo fora da gravação.');return
            if n in records.get(tick,[]):
                message.setText('Este momento já foi adicionado.');return
            records.setdefault(tick,[]).append(n)
            message.setText('A verificar as imagens com o Ollama…')
            verify()
        add(body,kind,row(minute,label('min'),second,label('s'),button('Aplicar',insert,kind='green')),message,rows)
        add(foot,button('Verificar todos',verify),button('Concluir',d.accept,kind='green'))
        refresh()
        d.exec()

    def help_panel(self,topic=0):
        d,body,foot=sheet(self,'Ajuda da MotoCUT',870,675)
        view=QTextBrowser()
        view.setMinimumHeight(max(220,d.height()-185))
        def page(index):
            lines=guide.processing if index else [(t[0],t[2]) for t in guide.topics]
            html=''
            for i,(title,content) in enumerate(lines):
                text=escape(content).replace('\n','<br>')
                html+=f'<h3 style="color:{MINT}"><a name="t{i}"></a>{escape(title)}</h3><p>{text}</p>'
            view.setHtml(html)
            view.scrollToAnchor('t'+str(0 if index else topic))
        add(body,row(button('Guia de utilização',lambda:page(0)),button('Como funciona',lambda:page(1)),None),view)
        page(0)
        QTimer.singleShot(0,lambda:page(0))
        d.exec()
