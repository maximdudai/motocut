from guide import topics,processing
import tkinter as tk
from tkinter import filedialog as fd, messagebox as mb, ttk
import threading,queue,os,json,base64,shutil,math
from pathlib import Path
import engine,library
from peaks import GROUPS,DEFAULTS,LEVELS,priorities
import logging
from diagnostics import DEV
from tkinter import font
from platform_ui import work_area, taskbar_identity
bg='#0c1016'; panel='#161d27'; field='#222d3a'; edge='#303e50'
white='#f3f6fa'; muted='#a5b4c8'; mint='#65ebc1'; ink='#092521'
VERSION='0.18'

def main():
    w=tk.Tk()
    w.title(f'MotoCUT - v{VERSION}' + ('   [DEV]' if DEV else ''))
    taskbar_identity(w, f'MotoCUT - v{VERSION}')
    w.configure(bg=bg)
    x,y,width,height=work_area(w)
    ww,hh=min(1030,width-24),min(974,height-48)
    w.geometry(f'{min(1400,width-24)}x{hh}+12+12')
    w.state('zoomed')
    w.minsize(min(1060,width-24),min(620,height-48))
    family='Inter' if 'Inter' in font.families(w) else ('Segoe UI' if os.name=='nt' else 'Open Sans')
    def callback_error(exc, value, tb):
        logging.error('Erro na interface', exc_info=(exc,value,tb))
        mb.showerror('MotoCut','Erro na interface. Consulta o registo local da aplicação.',parent=w)
    w.report_callback_exception=callback_error
    style=ttk.Style(w)
    style.theme_use('clam')
    style.configure('Moto.Horizontal.TProgressbar',background=mint,troughcolor=field,borderwidth=0,lightcolor=mint,darkcolor=mint)

    style.layout('Vertical.TScrollbar',[('Vertical.Scrollbar.trough',{'sticky':'ns','children':[('Vertical.Scrollbar.thumb',{'expand':1,'sticky':'nswe'})]})])
    style.configure('Vertical.TScrollbar',width=8,arrowsize=8,borderwidth=0,background='#486579',troughcolor=panel,lightcolor='#486579',darkcolor='#486579',bordercolor=panel)
    style.map('Vertical.TScrollbar',background=[('active',mint)])
    try:w.iconphoto(True,tk.PhotoImage(file=str(Path(__file__).with_name('mark.png'))))
    except tk.TclError:pass
    initial=str(Path.home()/'Videos'/'MotoCut')
    shelf=library.Library(w,lambda:[initial])
    c=tk.Canvas(w,bg=bg,highlightthickness=0)
    for axis in ['x','y']:
        bar=ttk.Scrollbar(w,orient='horizontal' if axis=='x' else 'vertical',command=getattr(c,axis+'view'))
        def vis(a,b,k=bar,x=axis):
            k.set(a,b)
            if float(b)-float(a)<0.999:
                if not k.winfo_manager():k.pack(side='bottom' if x=='x' else 'right',fill=x,before=c)
            else:k.pack_forget()
        c.configure(**{axis+'scrollcommand':vis})
    foot=tk.Canvas(w,bg=bg,height=98,highlightthickness=0)
    foot.pack(side='bottom',fill='x')
    c.pack(fill='both',expand=True)
    c.bind('<Configure>',lambda e:c.config(scrollregion=(min(0,(1000-e.width)//2),0,max(1000,(1000+e.width)//2),max(873,e.height))))
    c.bind('<MouseWheel>',lambda e:c.yview_scroll(-1 if e.delta>0 else 1,'units'))
    def box(x,y,a,b,color=panel,r=16):
        return c.create_polygon(x+r,y,x+r,y,a-r,y,a-r,y,a,y,a,y+r,a,y+r,a,b-r,a,b-r,a,b,a-r,b,a-r,b,x+r,b,x+r,b,x,b,x,b-r,x,b-r,x,y+r,x,y+r,x,y,fill=color,smooth=True,splinesteps=20)
    titles={}
    def txt(x,y,s,n=14,col=white,b=False,anchor='w'):
        ident=c.create_text(x,y,text=s,fill=col,font=(family,-n,'bold' if b else 'normal'),anchor=anchor)
        titles[s]=ident
        return ident
    def settext(i,s):
        if isinstance(i,tuple):foot.itemconfig(i[0],text=s)
        else:c.itemconfig(i,text=s)
    def hit(x,y,a,b,fn,shape=None,color=field,tooltip=None):
        actions.append((x,y,a,b,fn,shape,color,tooltip))
    def target(e):
        x,y=c.canvasx(e.x),c.canvasy(e.y)
        return next((item for item in reversed(actions) if item[0]<=x<=item[2] and item[1]<=y<=item[3]),None)
    info_shapes=set()
    def click(e,double=False):
        item=target(e)
        if item and item[5] in info_shapes and not double:return
        if item and (not state['busy'] or item[7]):item[4]()
    hovered=None
    tooltip_id=None
    tip=tk.Canvas(w,width=320,height=62,bg=panel,bd=0,highlightthickness=0)
    def pop(item):
        if hovered!=item or overlay:return
        x=max(6,min(item[0]-135-c.canvasx(0),c.winfo_width()-327))
        y=item[3]+7-c.canvasy(0)
        if y+66>c.winfo_height():y=item[1]-69-c.canvasy(0)
        tip.place(x=x+c.winfo_x(),y=max(0,y))
        tip.tk.call('raise',tip._w)
        tip.delete('all')
        rect=tip.create_polygon(12,0,12,0,308,0,320,0,320,12,320,50,320,62,308,62,12,62,0,62,0,50,0,12,0,0,smooth=True,fill=field)
        tip.create_text(14,31,text=item[7],fill=white,width=292,anchor='w',font=(family,-13))
        def fade(step):
            if hovered!=item or not tip.find_withtag(rect):return
            tip.itemconfigure(rect,fill=['#223440','#253e4b','#2d4d5e'][step])
            if step<2:c.after(35,fade,step+1)
        fade(0)
    def hover(e=None):
        nonlocal hovered,tooltip_id
        item=target(e) if e and e.type!=tk.EventType.Leave else None
        if hovered==item:return
        if hovered and hovered[5]:c.itemconfig(hovered[5],fill=hovered[6])
        if tooltip_id:c.after_cancel(tooltip_id);tooltip_id=None
        tip.place_forget()
        hovered=item
        c.config(cursor='hand2' if item else '')
        if item and item[5]:c.itemconfig(item[5],fill='#8cf5d4' if item[6]==mint else '#384c60')
        if item and item[7]:tooltip_id=c.after(400,lambda:pop(item))
    c.bind('<Button-1>',click)
    c.bind('<Double-Button-1>',lambda e:click(e,True))
    c.bind('<Motion>',hover)
    c.bind('<MouseWheel>',lambda e:hover(),add='+')
    c.bind('<Leave>',hover)
    def btn(x,y,width,h,s,fn,primary=False,tooltip=None):
        color=mint if primary else field
        shape=box(x,y,x+width,y+h,color,12)
        i=txt(x+width/2,y+h/2,s,15 if primary else 13,ink if primary else white,True,'center')
        hit(x,y,x+width,y+h,fn,shape,color,tooltip)
        return i
    def entry(x,y,width,value,secret=False):
        box(x,y,x+width,y+38,field,10)
        e=tk.Entry(c,bd=0,highlightthickness=0,bg=field,fg=white,disabledbackground=field,disabledforeground=muted,insertbackground=mint,font=(family,-14),show='*' if secret else '')
        e.insert(0,value)
        c.create_window(x+11,y+19,width=width-22,window=e,anchor='w')
        entries.append(e)
        return e
    actions=[]; entries=[]
    settings=Path(os.environ.get('LOCALAPPDATA',str(Path.home())))/'MotoCut-GSR600.json'
    try:angles=json.loads(settings.read_text())
    except Exception:angles={}
    if not isinstance(angles,dict):angles={}
    levels=priorities(angles.get('priorities'))
    state=dict(zoom=angles.get('zoom','10%'),ollama=True,center_mode='Automática',manual=(0,0),busy=False,src='',profile='Guiador',down=20,dyn=True,flip=False,mix=True,fresh='Variados',traffic=True,rotation='Corte',road='Auto',pref='Equilibrado')
    def segments(x,y,width,k,values):
        parts=[]
        def pick(v):
            state[k]=v
            for a,b,n in parts:
                c.itemconfig(a,fill='#20483f' if n==v else field)
                c.itemconfig(b,fill=mint if n==v else muted)
            if k=='profile':
                state['flip']=angles.get('flip_'+v)

        for i,v in enumerate(values):
            left=x+i*width/len(values); right=left+width/len(values)-5
            parts.append((box(left,y,right,y+36,field,10),txt((left+right)/2,y+18,str(v)+('°' if k=='down' else ''),13,white,True,'center'),v))
            hit(left,y,right,y+36,lambda v=v:pick(v))
        pick(state[k])
        return pick
    def toggle(x,y,s,k):
        caption=txt(x,y,s)
        a=box(x+363,y-11,x+405,y+11,field,11)
        dot=c.create_oval(0,0,0,0,fill=white,outline='')
        def change():
            state[k]=not state[k]
            cx=x+(393 if state[k] else 375)
            c.coords(dot,cx-7,y-7,cx+7,y+7)
            c.itemconfig(a,fill=mint if state[k] else '#475567')
            c.itemconfig(dot,fill=ink if state[k] else white)
        state[k]=not state[k];change()
        hit(x,y-13,x+406,y+13,change)
        return caption
    for x in [30,44,58]:c.create_polygon(x,50,x+11,25,x+21,25,x+10,50,fill=mint)
    txt(92,37,'MotoCut',25,white,True);txt(216,39,f'v{VERSION}',13,muted)
    def reset():
        if not state['src']:browse()
        if state['src'] and mb.askyesno('Limpar seleção','Esquecer os momentos usados nesta gravação? Os vídeos ficam guardados.'):
            try:
                engine.save(engine.history_file(state['src']),[])
                settext(msg,'Histórico desta gravação limpo')
            except Exception as e:mb.showerror('Histórico',str(e))
    def switch(k):
        state[k]=not state[k]
        settext(mixbtn,'Edição · Montagem' if state['mix'] else 'Edição · Contínua')
        reposition()


    btn(264,18,42,39,'?',lambda:help_modal(),tooltip='Guia de utilização')
    mixbtn=btn(335,18,196,39,'Edição · Montagem',lambda:switch('mix'))
    def priority_title():
        return 'Prioridades' if levels==DEFAULTS else 'Prioridades · editadas'
    priority_btn=btn(554,18,196,39,priority_title(),lambda:edit_priorities())
    btn(773,18,197,39,'Limpar seleção',reset)
    box(30,75,970,202,'#152633')
    for col,points in [('#233e4e',[572,202,713,105,782,149,849,94,953,202]),('#315766',[604,202,678,154,718,172,817,114,881,164,920,151,953,202]),('#1b3441',[520,202,688,174,773,185,899,154,955,202])]:
        c.create_polygon(*points,fill=col)
    c.create_line(693,201,708,183,850,173,803,159,772,159,793,149,smooth=True,width=5,fill=mint)
    txt(55,103,'GRAVAÇÃO',12,mint,True)
    title=txt(55,134,'Escolhe a tua volta',23,white,True)
    sub=txt(55,170,'INSV com o respetivo LRV na mesma pasta ou MP4 360°',14,muted)
    def browse():
        p=fd.askopenfilename(filetypes=[('Vídeo','*.insv *.mp4'),('Todos','*')])
        if p:
            if p!=state['src']:
                state['marks']={};state['checks']={}
                settext(mark_button,'Marcar momentos · opcional')
            if state['src'] and state['src']!=p:
                state.update(center_mode='Automática',manual=(0,0))
                settext(centerbtn,'Centragem · Auto')
            state['src']=p
            name=Path(p).name
            settext(title,name if len(name)<34 else name[:17]+'…'+name[-14:])
            settext(sub,'…'+p[-55:] if len(p)>56 else p)
            settext(msg,'Gravação selecionada')
    btn(763,96,182,43,'+   Escolher ficheiro',browse,True)
    box(30,219,490,850);box(506,219,970,850)
    txt(55,249,'EXPORTAÇÃO',12,mint,True)
    txt(463,249,'9:16  ·  1080 × 1920  ·  30 fps',13,muted,False,'e')
    txt(55,307,'Vídeos',14,muted);txt(274,307,'Mín. (s)',14,muted);txt(379,307,'Máx. (s)',14,muted)
    def step(x,v,lo,hi):
        e=entry(x+52,327,85,str(v));e.configure(justify='center')
        def change(delta):
            n=int(e.get()) if e.get().isascii() and e.get().isdigit() and len(e.get())<5 else v
            e.delete(0,'end');e.insert(0,max(lo,min(hi,n+delta)))
        btn(x,327,46,38,'−',lambda:change(-1));btn(x+143,327,46,38,'+',lambda:change(1))
        return e
    count=step(55,4,1,30);length=entry(274,327,83,'12');upper=entry(379,327,84,'30')
    for e in (length,upper):e.configure(justify='center')
    txt(55,405,'Pasta de saída',14,muted)
    folder=entry(55,425,303,angles.get('output',initial))
    shelf.roots=lambda:[folder.get().strip(),initial]
    def remember():
        if folder.get().strip():
            angles['output']=folder.get().strip()
            engine.save(settings,angles)
        shelf.refresh()
    if folder.get()!=initial:shelf.refresh()
    folder.bind('<Return>',lambda e:remember())
    def dest():
        d=fd.askdirectory()
        if d:folder.delete(0,'end');folder.insert(0,d);folder.xview_moveto(1);remember()
    btn(366,425,97,38,'Alterar',dest)
    toggle(55,563,'Ollama · visão local','ollama')
    txt(55,598,'Qwen3-VL 4B   ·   Amostras da volta e interações',13,muted)
    txt(55,620,'Procura indícios de acidentes, polícia e imprevistos.',13,muted)
    c.create_line(55,493,463,493,fill=edge)
    txt(55,520,'ANÁLISE',12,mint,True)
    txt(55,660,'Seleção',14,muted)
    choose_policy=segments(55,680,414,'fresh',['Melhores','Variados','Inéditos'])
    mark_button=btn(55,738,414,34,'Marcar momentos · opcional',lambda:mark_events())
    toggle(55,791,'Trânsito · IA local opcional','traffic')
    txt(531,249,'CÂMARA',12,mint,True)
    txt(531,307,'Montagem',14,muted)
    txt(531,405,'Lente da estrada',14,muted);txt(786,405,'Inclinação',14,muted)
    segments(531,425,247,'road',['Auto','Frontal','Traseira'])
    segments(531,327,419,'profile',['Guiador','Stick invisível','Outra'])
    segments(786,425,164,'down',[8,14,20])
    c.create_line(531,493,944,493,fill=edge)
    txt(531,520,'MOVIMENTO E ENQUADRAMENTO',12,mint,True)
    txt(531,558,'Transição entre lentes',14,muted)
    segments(531,578,419,'rotation',['Corte','0,25 s','0,5 s','1 s'])
    txt(531,660,'Preferência de enquadramento',14,muted)
    segments(531,680,419,'pref',['Só estrada','Estrada','Equilibrado','Condutor'])
    txt(531,750,'Zoom frontal',14,muted)
    segments(653,732,297,'zoom',[f'{z}%' for z in engine.framing.ZOOM_LEVELS])
    centerbtn=btn(531,788,157,40,'Centragem · Auto',lambda:edit_alignment())
    btn(698,788,246,40,'Comparar enquadramentos',lambda:start('preview'))
    # Measure after font choice. The outer stroke starts 6 px after the label.
    labels=['GRAVAÇÃO','Edição · Montagem','Limpar seleção','Zoom frontal','Vídeos','Máx. (s)','Pasta de saída','Ollama · visão local','Seleção','Trânsito · IA local opcional','Montagem','Lente da estrada','Inclinação','Transição entre lentes','Preferência de enquadramento','Comparar enquadramentos','EXPORTAÇÃO']
    def info(label,topic):
        heading,short,body,*_=topic
        ident=titles[label]
        if label in ('Edição · Montagem','Limpar seleção','Comparar enquadramentos'):
            c.move(ident,-13,0)
        x=c.bbox(ident)[2]+15
        y=c.coords(ident)[1]
        ico=c.create_oval(x-8,y-8,x+8,y+8,fill=field,outline='#658094',tags=('info','owner'+str(ident)))
        info_shapes.add(ico)
        letter=txt(x,y,'i',11,mint,True,'center')
        hit(x-10,y-10,x+10,y+10,lambda h=heading:help_modal(h),ico,field,short)
        return ico,letter,len(actions)-1
    icons={label:info(label,topic) for label,topic in zip(labels,topics)}
    info('Mín. (s)',topics[5])
    info('ANÁLISE',topics[8]);info('CÂMARA',topics[10]);info('MOVIMENTO E ENQUADRAMENTO',topics[13])
    def reposition():
        ico,letter,idx=icons['Edição · Montagem']
        delta=c.bbox(mixbtn)[2]+6-c.bbox(ico)[0]
        c.move(ico,delta,0);c.move(letter,delta,0)
        x,y,a,b,*rest=actions[idx]
        actions[idx]=(x+delta,y,a+delta,b,*rest)
    foot.configure(bg=panel)
    def label(x,y,s,color,size=13):
        return (foot.create_text(x,y,text=s,fill=color,font=(family,-size),anchor='w'),)
    # Measure against the full window, so hiding the shelf cannot trigger a resize loop.
    compact=None
    prefer_shelf=True
    def show_shelf(visible):
        shelf.panel.pack_forget()
        shelf.panel.place_forget()
        if visible:
            if compact:
                shelf.panel.place(x=0,y=0,width=326,relheight=1,height=-98)
                shelf.panel.lift()
                if overlay:overlay.lift()
            else:shelf.panel.pack(side='left',fill='y',before=foot)
        drawer.configure(text='‹  Exportações' if visible else '›  Exportações',
                         fg=mint if visible else white)
    def toggle_shelf():
        nonlocal prefer_shelf
        visible=not shelf.panel.winfo_manager()
        if not compact:prefer_shelf=visible
        show_shelf(visible)
    def layout(event):
        nonlocal compact
        if event.widget!=w or event.width<2:return
        small=event.width<1000+326 or event.height<873+98
        if compact!=small:
            compact=small
            show_shelf(not small and prefer_shelf)
    drawer=library.button(foot,'‹  Exportações',toggle_shelf)
    drawer.place(x=18,y=29,width=137,height=40)
    w.bind('<Configure>',layout,add='+')
    w.bind('<Control-b>',lambda e:toggle_shelf() if not overlay else None)
    msg=label(178,28,'À espera de uma gravação',white,15)
    note=label(178,64,'Ctrl + O   ·   Escolher ficheiro',muted)
    progress=ttk.Progressbar(foot,mode='indeterminate',length=320,style='Moto.Horizontal.TProgressbar')
    prog=foot.create_window(178,65,window=progress,anchor='w',height=5,state='hidden')
    action=foot.create_polygon(0,0,1,1,2,2,smooth=True,fill=mint,tags='launch')
    go=(foot.create_text(0,0,text='Gerar vídeos    →',fill=ink,font=(family,-15,'bold'),tags='launch'),)
    def resize_footer(e):
        x=e.width-265
        foot.coords(action,x+12,24,x+12,24,x+218,24,x+230,24,x+230,36,x+230,60,x+230,72,x+218,72,x+12,72,x,72,x,60,x,36,x,24)
        foot.coords(go[0],x+115,48)
        foot.itemconfig(prog,width=max(70,min(320,x-410)))
        foot.coords(timer[0],max(257,min(516,x-220)),65)
        foot.itemconfig(msg[0],width=max(100,x-195))
    foot.bind('<Configure>',resize_footer)
    foot.tag_bind('launch','<Button-1>',lambda e:start('export'))
    foot.tag_bind('launch','<Enter>',lambda e:foot.config(cursor='hand2'))
    foot.tag_bind('launch','<Leave>',lambda e:foot.config(cursor=''))
    import time
    timer=label(388,65,'',muted,12)
    def tick():
        if state['busy']:
            elapsed=int(time.monotonic()-state['since'])
            settext(timer,'Decorrido · '+engine.dashboard.clock(elapsed))
        else:settext(timer,'')
        w.after(1000,tick)
    tick()
    events=queue.Queue()
    def busy(active):
        state['busy']=active
        state['since']=time.monotonic()
        for e in entries:e.configure(state='disabled' if active else 'normal')
        settext(go,'A processar…' if active else 'Gerar vídeos    →')
        foot.itemconfig(prog,state='normal' if active else 'hidden')
        foot.itemconfig(note[0],state='hidden' if active else 'normal')
        if active:
            progress.configure(mode="indeterminate",value=0);progress.start(15)
        else:progress.stop()
    def start(mode,revision=None):
        if state['busy']:return
        if not state['src']:browse()
        if not state['src']:return
        try:
            src=state['src']
            choice=state['road']
            yaw={'Frontal':0,'Traseira':180}.get(choice,angles.get(state['profile'],0))
            if not math.isfinite(yaw):raise ValueError('Direção inválida.')
            if mode=='preview' and not src.lower().endswith('.insv'):raise ValueError('Esta opção usa um INSV com duas lentes.')
            if not all(shutil.which(x) for x in ('ffmpeg','ffprobe')):raise ValueError('Verifica se FFmpeg e FFprobe estão instalados.')
            opts=state.copy()
            if mode!='preview':
                n,l=(1 if mode=='one' else int(count.get()),int(length.get()))
                high=int(upper.get())
                if not 5<=l<=high<=60:raise ValueError('Escolhe entre 5 e 60 s. O máximo deve ser igual ou superior ao mínimo.')
                rotation={'Corte':0,'0,25 s':.25,'0,5 s':.5,'1 s':1}[opts['rotation']]
                path=folder.get().strip()
                if not path:raise ValueError('Escolhe a pasta de saída.')
                angles.update(output=path,zoom=state['zoom'])
                if choice!='Auto':angles[state['profile']]=yaw
                settings.write_text(json.dumps(angles))
        except Exception as e:
            mb.showerror('Verifica os campos',str(e));return
        zoom=int(opts['zoom'][:-1])
        def worker(yaw=yaw):
            try:
                logging.debug('Worker started: %s',mode)
                if choice=='Auto' and src.lower().endswith('.insv'):
                    yaw=engine.road_lens(src,yaw)
                front=int(90<abs(yaw)%360<270)
                if opts['flip'] is None:
                    opts['flip']=src.lower().endswith('.insv') and engine.orientation(src,front)
                if mode=='preview':value=(engine.preview(src,front,opts['flip'],zoom,opts['down'],opts['center_mode'],opts['manual']),opts['flip'],front)
                else:value=engine.make(src,path,n,l,yaw,'',lambda s:events.put(('status',s)),opts['down'],opts['flip'],opts['pref']!='Só estrada',None,opts['mix'],opts['fresh'],revision,high,rotation,opts['pref'],opts['traffic'],opts.get('marks'),levels.copy(),zoom,opts['ollama'],opts['center_mode'],opts['manual'])
                if mode!='preview':
                    thumbs={}
                    for file in sorted(value.glob('Moto-*.mp4')):
                        try:
                            thumbs[file]=engine.ff('-ss','1','-i',file,'-an','-vf','scale=108:192','-frames:v','1','-c:v','png','-f','image2pipe','-')
                        except ValueError:
                            logging.warning('Miniatura indisponível')
                    value=(value,thumbs)
                events.put((mode,value))
            except Exception as e:
                logging.exception('Falha no processamento')
                events.put(('error',str(e)))
        busy(True);settext(msg,'A preparar…')
        threading.Thread(target=worker,daemon=True).start()
    overlay=None

    def modal(title):
        nonlocal overlay
        if overlay:
            return None
        previous=w.focus_get()
        overlay=tk.Frame(w,bg='#0b131e')
        overlay.place(relwidth=1,relheight=1)
        overlay.lift()
        frame=tk.Frame(overlay,bg=panel,padx=22,pady=16,highlightbackground=edge,highlightthickness=1)
        frame.place(relx=.5,rely=.5,anchor='center',width=min(1000,int(w.winfo_width()*.93)),relheight=.9)
        header=tk.Frame(frame,bg=panel)
        header.pack(fill='x',pady=(0,12))
        tk.Label(header,text=title,bg=panel,fg=white,font=(family,-22,'bold')).pack(side='left')
        def close(event=None):
            nonlocal overlay
            w.unbind('<Escape>')
            overlay.grab_release()
            overlay.destroy()
            overlay=None
            if previous and previous.winfo_exists():
                previous.focus_set()
        close_button=tk.Button(header,font=(family,-14,'bold'),activebackground=mint,activeforeground=ink,bd=0,text='Fechar  ×',command=close,bg=field,fg=white,relief='flat',padx=10,pady=5)
        close_button.pack(side='right')
        overlay.grab_set()
        close_button.focus_set()
        w.bind('<Escape>',close)
        return frame,close

    def alignment_text(a):
        if a.get('fallback'):return 'Sem referência segura para centrar · mantido o ângulo original'
        return f"{a['mode']}   ·   Horizontal {a['yaw']:+.1f}°   ·   Nivelamento {a['roll']:+.1f}°"

    def edit_alignment():
        hover()
        result=modal('Centragem frontal')
        if not result:return
        frame,close=result
        mode=tk.StringVar(frame,state['center_mode'])
        library.label(frame,'A centragem automática procura os dois visores vermelhos do painel em cinco momentos.',white,15,True).pack(pady=(15,5))
        library.label(frame,'Sem uma referência estável, mantém o ângulo original. O plano do condutor fica sempre igual.',muted).pack()
        row=tk.Frame(frame,bg=panel)
        row.pack(pady=18)
        sliders=[]
        def update():
            for scale in sliders:scale.configure(state='normal' if mode.get()=='Manual' else 'disabled')
        for name in ('Automática','Manual'):
            tk.Radiobutton(row,text=name,variable=mode,value=name,command=update,indicatoron=False,
                bg=field,fg=white,selectcolor='#176353',activebackground='#176353',activeforeground=white,
                font=(family,-15,'bold'),relief='flat',bd=0,padx=25,pady=9).pack(side='left',padx=4)
        for label,value in zip(('Horizontal   ·   Direção da câmara','Nivelamento   ·   Rotação da imagem'),state['manual']):
            library.label(frame,label).pack(pady=(10,0))
            scale=tk.Scale(frame,from_=-10,to=10,resolution=.5,orient='horizontal',length=460,
                           bg=panel,fg=white,troughcolor=field,activebackground=mint,highlightthickness=0,bd=0)
            scale.set(value)
            scale.pack()
            sliders.append(scale)
        update()
        library.label(frame,'Valores em graus. Para voltar ao ângulo original, escolhe Manual e coloca ambos a zero.',muted).pack(pady=16)
        actions=tk.Frame(frame,bg=panel)
        actions.pack()
        def apply(compare=False):
            state.update(center_mode=mode.get(),manual=tuple(scale.get() for scale in sliders))
            settext(centerbtn,'Centragem · '+('Auto' if mode.get()=='Automática' else 'Manual'))
            close()
            if compare:start('preview')
        library.button(actions,'Aplicar',apply,True).pack(side='left',padx=5)
        if state['src'].lower().endswith('.insv'):
            library.button(actions,'Aplicar e comparar',lambda:apply(True)).pack(side='left',padx=5)

    def edit_priorities():
        nonlocal levels
        hover()
        result=modal('Prioridades de seleção')
        if not result:return
        frame,close=result
        draft=levels.copy()
        buttons={}
        colors=('#c4cedc','#8ecaff','#ffcd81','#ff9998')
        def action(parent,text,command,primary=False):
            return tk.Button(parent,text=text,command=command,relief='flat',bd=0,
                font=(family,-13,'bold'),bg=mint if primary else field,fg=ink if primary else white,
                activebackground='#8cf5d4',activeforeground=ink,cursor='hand2',pady=6,padx=10)
        def select_level(name,index):
            draft[name]=index
            for i,button in enumerate(buttons[name]):
                active=i==index
                button.configure(text=('✓  ' if active else '')+LEVELS[i],
                    bg=colors[i] if active else field,fg=ink if active else muted)
            changed=sum(v!=DEFAULTS[k] for k,v in draft.items())
            summary.configure(text=f'{changed} de {len(draft)} personalizadas' if changed else 'Valores recomendados')
        def reset_levels():
            for name,index in DEFAULTS.items():select_level(name,index)
        def commit():
            nonlocal levels
            try:engine.save(settings,{**angles,'priorities':draft})
            except OSError as exc:
                mb.showerror('Não foi possível guardar',str(exc),parent=frame)
                return
            levels=draft.copy()
            angles['priorities']=levels
            settext(priority_btn,priority_title())
            close()
        footer=tk.Frame(frame,bg=panel)
        footer.pack(side='bottom',fill='x',pady=(12,0))
        action(footer,'Repor recomendadas',reset_levels).pack(side='left')
        action(footer,'Guardar prioridades',commit,True).pack(side='right')
        action(footer,'Cancelar',close).pack(side='right',padx=8)
        summary=tk.Label(footer,bg=panel,fg=muted,font=(family,-12))
        summary.pack(side='left',padx=10)
        intro=tk.Label(frame,text='Escolhe um nível por linha. Eventos com maior prioridade entram primeiro. Baixa mantém o evento como opção.',
            anchor='w',justify='left',fg=white,bg=panel,font=(family,-14))
        intro.pack(fill='x',pady=(0,8))
        intro.bind('<Configure>',lambda e:intro.configure(wraplength=max(200,e.width-4)))
        bar=ttk.Scrollbar(frame)
        bar.pack(side='right',fill='y')
        area=tk.Canvas(frame,bg=panel,highlightthickness=0,yscrollcommand=bar.set,yscrollincrement=18)
        area.pack(fill='both',expand=True)
        bar.configure(command=area.yview)
        rows=tk.Frame(area,bg=panel)
        window=area.create_window(0,0,anchor='nw',window=rows)
        area.bind('<Configure>',lambda e:area.itemconfigure(window,width=e.width))
        rows.bind('<Configure>',lambda e:area.configure(scrollregion=area.bbox('all')))
        def wheel(e):
            area.yview_scroll(-3 if e.delta>0 else 3,'units')
        def reveal(e):
            top=e.widget.master.winfo_y()
            if top<area.canvasy(0) or top+e.widget.master.winfo_height()>area.canvasy(area.winfo_height()):
                area.yview_moveto(max(0,top-50)/max(1,rows.winfo_height()))
        notes=('Em Muito alta, o pico de velocidade tem lugar reservado quando viável.',
               'Acidentes, polícia e imprevistos dependem de marcas ou sugestões do Ollama.',
               'A identificação de cenários marcantes requer o Ollama local.')
        for (group,names),note in zip(GROUPS,notes):
            tk.Label(rows,text=group,fg=mint,bg=panel,font=(family,-15,'bold')).pack(anchor='w',pady=(10,0))
            tk.Label(rows,text=note,fg=muted,bg=panel,font=(family,-12)).pack(anchor='w',pady=(0,5))
            for name in names:
                row=tk.Frame(rows,bg=panel)
                row.pack(fill='x',pady=2)
                row.columnconfigure(0,weight=2,uniform='level')
                tk.Label(row,text=name,fg=white,bg=panel,font=(family,-13),anchor='w').grid(row=0,column=0,sticky='ew')
                buttons[name]=[]
                for i in range(4):
                    row.columnconfigure(i+1,weight=1,uniform='level')
                    b=action(row,'',lambda n=name,j=i:select_level(n,j))
                    b.configure(padx=0,pady=4)
                    b.grid(row=0,column=i+1,sticky='ew',padx=2)
                    b.bind('<FocusIn>',reveal)
                    buttons[name].append(b)
                select_level(name,draft[name])
        def bind_scroll(widget):
            widget.bind('<MouseWheel>',wheel)
            for child in widget.winfo_children():bind_scroll(child)
        bind_scroll(area)

    def mark_events():
        if not state['src']:browse()
        if not state['src']:return
        result=modal('Momentos prioritários')
        if not result:return
        frame,close=result
        def changed():
            count=sum(map(len,state.get('marks',{}).values()))
            settext(mark_button,f'Momentos marcados · {count}' if count else 'Marcar momentos · opcional')
        library.edit_marks(frame,state,changed)

    def help_modal(topic=None):
        hover()
        result=modal('Ajuda da MotoCut')
        if not result:return
        frame,_=result
        tabs=tk.Frame(frame,bg=panel)
        tabs.pack(fill='x',pady=(0,10))
        scroll=ttk.Scrollbar(frame)
        scroll.pack(side='right',fill='y')
        guide=tk.Text(frame,bg=panel,fg=white,bd=0,wrap='word',highlightthickness=0,
                      selectbackground=field,font=(family,-15),padx=6,pady=5,spacing2=3,yscrollcommand=scroll.set)
        guide.pack(fill='both',expand=True)
        scroll.configure(command=guide.yview)
        guide.tag_configure('section',foreground=mint,font=(family,-17,'bold'),spacing1=14,spacing3=5)
        guide.tag_configure('chosen',foreground='#ffe1a3')
        guide.tag_configure('settings',background=field,foreground=white,lmargin1=12,lmargin2=12,
                            spacing1=5,spacing3=5,font=(family,-14))
        guide.tag_configure('intro',foreground=muted,font=(family,-14),spacing3=7)
        buttons=[]
        positions=[None,None]
        current=None
        def page(index):
            nonlocal current
            if current==index:return
            if current is not None:positions[current]=guide.yview()[0]
            current=index
            for i,button in enumerate(buttons):
                button.configure(bg=mint if i==index else field,fg=ink if i==index else white)
            guide.configure(state='normal')
            guide.delete('1.0','end')
            target='1.0'
            if index:
                guide.insert('end','PROCESSAMENTO LOCAL    /    v0.18    /    Python · Tkinter · FFmpeg · OpenCV · Ollama\n','intro')
                guide.insert('end','Definições atuais\n','section')
                lo,hi=length.get().strip(),upper.get().strip()
                duration=f'{lo} s' if lo==hi else f'{lo} a {hi} s'
                videos=count.get().strip()
                mode='Montagem' if state['mix'] else 'Contínua'
                traffic='ativo' if state['traffic'] else 'desligado'
                vision='ativo' if state['ollama'] else 'desligado'
                guide.insert('end',f"{videos} {'vídeo' if videos=='1' else 'vídeos'}   ·   {duration}   ·   {state['fresh']}   ·   {mode}   ·   {state['pref']}   ·   Zoom {state['zoom']}\n",'settings')
                guide.insert('end',f"Trânsito {traffic}   ·   Varrimento Ollama {vision}   ·   Prioridade da velocidade {LEVELS[levels['Velocidade']].lower()}\n",'settings')
            sections=processing if index else [(h,b) for h,_,b,*_ in topics]
            for heading,body in sections:
                chosen=not index and topic==heading
                if chosen:target=guide.index('end-1c')
                guide.insert('end',heading+'\n',('section','chosen') if chosen else 'section')
                guide.insert('end',body+'\n')
            guide.configure(state='disabled')
            def restore():
                if guide.winfo_exists() and current==index:
                    if positions[index] is None:guide.yview(target)
                    else:guide.yview_moveto(positions[index])
            guide.after_idle(restore)
        for i,name in enumerate(('Guia de utilização','Como funciona')):
            tab=library.button(tabs,name,lambda i=i:page(i))
            tab.pack(side='left',padx=(0,8))
            buttons.append(tab)
        page(0)

    def gallery(folder_path, thumbs):
        nonlocal overlay
        if overlay:
            w.unbind('<Escape>')
            overlay.grab_release();overlay.destroy();overlay=None
        result=modal('Vídeos exportados')
        if not result:return
        frame,close=result
        tk.Label(frame,text=folder_path.name,bg=panel,fg=mint,font=(family,-14)).pack(anchor='w',pady=(0,12))
        files=sorted(folder_path.glob('Moto-*.mp4'))
        body=tk.Frame(frame,bg=panel)
        body.pack(fill='both',expand=True)
        preview_label=tk.Label(body,bg=field,fg=muted)
        preview_label.pack(side='right',padx=(12,0))
        scroll=ttk.Scrollbar(body)
        scroll.pack(side='right',fill='y')
        listing=tk.Listbox(body,bg=field,fg=white,selectbackground=mint,selectforeground=ink,bd=0,highlightthickness=0,font=(family,-15),exportselection=False,yscrollcommand=scroll.set)
        listing.pack(side='left',fill='both',expand=True)
        scroll.configure(command=listing.yview)
        project=json.loads((folder_path/'projeto.json').read_text(encoding='utf8'))
        details={item['file']:item for item in project['clips']}
        if project.get('alignment'):library.label(frame,alignment_text(project['alignment']),muted,13).pack()
        if project.get('warnings'):library.label(frame,' · '.join(project['warnings']),'#ffcd81',13).pack()
        if project.get('ollama'):
            ai=project['ollama']
            library.label(frame,f"Ollama · {ai['samples']} amostras · {ai['cache_hits']} em cache · {len(ai['findings'])} para rever",mint).pack()
        if project.get('panel'):
            n=project['valid_samples']
            tk.Label(frame,text=f'Painel · {n} leituras aceites' if n else 'Sem leitura do painel · seleção visual',bg=panel,fg=mint).pack()
        if project.get('traffic') and project.get('traffic_event_samples')==0:
            tk.Label(frame,text='Trânsito · sem eventos detetados nesta volta',bg=panel,fg=muted).pack()
        elif project.get('traffic') and 'traffic_kept_samples' in project:
            library.label(frame,f"Trânsito · {project['traffic_kept_samples']} de {project['traffic_event_samples']} amostras passaram o filtro",muted).pack()
        marks=project.get('marks_s',{})
        if marks:
            included=sum(any(x['start']<=float(t)<x['start']+x['seconds'] for x in details.values()) for t in marks)
            tk.Label(frame,text=f'Momentos marcados incluídos · {included} de {len(marks)}',bg=panel,fg=mint).pack()
        reason_label=tk.Label(frame,bg=panel,fg=mint,font=(family,-14),wraplength=650)
        reason_label.pack(anchor='w',pady=6)
        for file in files:
            t=details.get(file.name,{}).get('peak_source_s',0)
            reason=' · '.join(details[file.name].get('reasons',[])[:2])
            listing.insert('end',f'    {file.name}   {details[file.name]["seconds"]} s   ·     {int(t//60):02d}:{t%60:04.1f}    ·    {reason}')
        def selected():
            selection=listing.curselection()
            return files[selection[0]] if selection else None
        def display(event=None):
            if selected():
                clip=details[selected().name]
                prefix='Prioridade '+clip['priority'].lower()+' · ' if clip.get('priority') else ''
                notes=[]
                for second,row in project.get('ollama',{}).get('findings',{}).items():
                    if clip['start']<=float(second)<clip['start']+clip['seconds']:
                        for hint,confidence in row.items():
                            if confidence in ('likely','clear'):
                                notes.append(hint+' · '+('indícios fortes' if confidence=='clear' else 'provável'))
                reason_label.configure(text=prefix+' · '.join(clip.get('reasons',[]))+('\nOllama · '+' / '.join(dict.fromkeys(notes)) if notes else ''))
            data=thumbs.get(selected())
            preview_label.image=tk.PhotoImage(data=base64.b64encode(data)) if data else None
            preview_label.configure(image=preview_label.image or '',text='' if data else 'Sem miniatura')
        def launch(path):
            if path:
                try:os.startfile(str(path.resolve()))
                except OSError as e:mb.showerror('Abrir',str(e),parent=w)
        def again():
            file=selected()
            if file:
                close()
                choose_policy('Inéditos')
                start('one',file)
        listing.bind('<<ListboxSelect>>',display)
        listing.bind('<Double-Button-1>',lambda e:launch(selected()))
        if files:listing.selection_set(0)
        display()
        footer=tk.Frame(frame,bg=panel)
        footer.pack(fill='x',pady=(15,0))
        for title,fn in [('Reproduzir',lambda:launch(selected())),('Abrir pasta',lambda:launch(folder_path)),('Gerar outra versão',again)]:
            tk.Button(footer,text=title,bg=field,fg=white,command=fn,relief='flat',pady=8,padx=12).pack(side='left',padx=(0,8))
    def poll():
        while not events.empty():
            kind,v=events.get()
            if kind=='status':
                settext(msg,v[:58])
                if v.startswith('Ollama · ') and '/' in v.split()[2]:
                    done,total=map(int,v.split()[2].split('/'))
                    progress.stop()
                    progress.configure(mode='determinate',maximum=total,value=done-1)
                if v.startswith(('Painel · ','Trânsito · ')) and v.split()[2].endswith('%'):
                    progress.stop()
                    progress.configure(mode='determinate',maximum=100,value=int(v.split()[2][:-1]))
                if v.startswith('Clip ') and v.endswith('%'):
                    progress.stop()
                    progress.configure(mode='determinate',maximum=100,value=int(v.split()[-1][:-1]))
                continue
            busy(False)
            if kind=='error':
                settext(msg,'Processamento interrompido');mb.showerror('MotoCut',v)
            elif kind=='preview':
                settext(msg,'Comparação pronta')
                (v,captions,alignment),shown_flip,front=v
                win=tk.Toplevel(w);win.configure(bg=bg);win.title('Comparar enquadramentos · Zoom '+state['zoom']+' · Estrada na lente '+('Traseira' if front else 'Frontal'))
                pic=tk.PhotoImage(data=base64.b64encode(v))
                win.pic=pic.subsample(2) if w.winfo_screenwidth()<pic.width()+44 or w.winfo_screenheight()<660 else pic
                tk.Label(win,image=win.pic,bg=bg).grid(row=0,columnspan=len(captions),padx=12,pady=12)
                def invert():
                    state['flip']=not shown_flip
                    angles['flip_'+state['profile']]=state['flip']
                    settings.write_text(json.dumps(angles))
                    win.destroy()
                    start('preview')
                tk.Button(win,text='Inverter condutor 180°' if not shown_flip else 'Repor orientação do condutor',command=invert,bg=field,fg=white,relief='flat',pady=8).grid(row=3,columnspan=len(captions))
                tk.Label(win,text=alignment_text(alignment),bg=bg,fg=white,pady=8).grid(row=2,columnspan=len(captions))
                for j,s in enumerate(captions):
                    tk.Label(win,text=s,bg=bg,fg=mint,pady=9).grid(row=1,column=j)
            else:
                settext(msg,'Concluído · 100%')
                shelf.refresh()
                gallery(*v)
        w.after(100,poll)
    w.bind('<Control-o>',lambda e:None if state['busy'] or overlay else browse())
    w.bind('<F1>',lambda e:help_modal())
    w.protocol('WM_DELETE_WINDOW',lambda:mb.showinfo('MotoCut','Espera pelo fim do processamento antes de fechar.') if state['busy'] else w.destroy())
    poll();w.mainloop()
