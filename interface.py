from guide import topics
import tkinter as tk
from tkinter import filedialog as fd, messagebox as mb, ttk
import threading,queue,os,json,base64,shutil,math
from pathlib import Path
import engine
from peaks import GROUPS,DEFAULTS,LEVELS,priorities
import logging
from diagnostics import DEV
from tkinter import font
from platform_ui import work_area
bg='#0c1016'; panel='#161d27'; field='#222d3a'; edge='#303e50'
white='#f3f6fa'; muted='#a5b4c8'; mint='#65ebc1'; ink='#092521'
def main():
    w=tk.Tk()
    w.title('MotoCut   •   0.15' + ('   [DEV]' if DEV else ''))
    w.configure(bg=bg)
    x,y,width,height=work_area(w)
    ww,hh=min(1030,width-24),min(974,height-48)
    w.geometry(f'{ww}x{hh}+{x+(width-ww)//2}+{y+(height-hh)//2}')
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
        tip.place(x=x,y=max(0,y))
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
    state=dict(busy=False,src='',profile='Guiador',down=20,dyn=True,flip=False,mix=True,fresh='Variados',traffic=False,rotation='Corte',road='Auto',pref='Equilibrado')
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
    txt(92,37,'MotoCut',25,white,True);txt(216,39,'v0.15',13,muted)
    def reset():
        if not state['src']:browse()
        if state['src'] and mb.askyesno('Limpar histórico','Esquecer os momentos usados nesta gravação? Os vídeos ficam guardados.'):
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
    btn(773,18,197,39,'Limpar histórico',reset)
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
                state['marks']={}
                settext(mark_button,'Marcar momentos · opcional')
            state['src']=p
            name=Path(p).name
            settext(title,name if len(name)<34 else name[:17]+'…'+name[-14:])
            settext(sub,'…'+p[-55:] if len(p)>56 else p)
            settext(msg,'Gravação selecionada')
    btn(763,96,182,43,'+   Escolher ficheiro',browse,True)
    box(532,154,960,193,"#152633")
    txt(552,174,'Painel GSR600 · leitura automática',14,mint,True)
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
    folder=entry(55,425,303,str(Path.home()/'Videos'/'MotoCut'))
    def dest():
        d=fd.askdirectory()
        if d:folder.delete(0,'end');folder.insert(0,d);folder.xview_moveto(1)
    btn(366,425,97,38,'Alterar',dest)
    txt(55,558,'Chave OpenAI  ·  opcional',14,muted)
    key=entry(55,578,407,'',True)
    txt(55,634,'Com chave, envia imagens à API paga da OpenAI.',12,muted)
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
    btn(531,771,413,40,'Comparar enquadramentos',lambda:start('preview'))
    # Measure after font choice. The outer stroke starts 6 px after the label.
    labels=['GRAVAÇÃO','Edição · Montagem','Limpar histórico','Painel GSR600 · leitura automática','Vídeos','Máx. (s)','Pasta de saída','Chave OpenAI  ·  opcional','Seleção','Trânsito · IA local opcional','Montagem','Lente da estrada','Inclinação','Transição entre lentes','Preferência de enquadramento','Comparar enquadramentos','EXPORTAÇÃO']
    def info(label,topic):
        heading,short,body,*_=topic
        ident=titles[label]
        if label in ('Edição · Montagem','Limpar histórico','Comparar enquadramentos'):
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
    msg=label(40,28,'À espera de uma gravação',white,15)
    note=label(40,64,'Ctrl + O   ·   Escolher ficheiro',muted)
    progress=ttk.Progressbar(foot,mode='indeterminate',length=320,style='Moto.Horizontal.TProgressbar')
    prog=foot.create_window(40,65,window=progress,anchor='w',height=5,state='hidden')
    action=foot.create_polygon(0,0,1,1,2,2,smooth=True,fill=mint,tags='launch')
    go=(foot.create_text(0,0,text='Gerar vídeos    →',fill=ink,font=(family,-15,'bold'),tags='launch'),)
    def resize_footer(e):
        x=e.width-265
        foot.coords(action,x+12,24,x+12,24,x+218,24,x+230,24,x+230,36,x+230,60,x+230,72,x+218,72,x+12,72,x,72,x,60,x,36,x,24)
        foot.coords(go[0],x+115,48)
        foot.itemconfig(prog,width=max(70,min(320,x-290)))
        foot.coords(timer[0],max(122,min(388,x-226)),65)
        foot.itemconfig(msg[0],width=max(100,x-55))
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
                secret=key.get().strip()
                if choice!='Auto':angles[state['profile']]=yaw
                settings.write_text(json.dumps(angles))
        except Exception as e:
            mb.showerror('Verifica os campos',str(e));return
        def worker(yaw=yaw):
            try:
                logging.debug('Worker started: %s',mode)
                if choice=='Auto' and src.lower().endswith('.insv'):
                    yaw=engine.road_lens(src,yaw)
                front=int(90<abs(yaw)%360<270)
                if opts['flip'] is None:
                    opts['flip']=src.lower().endswith('.insv') and engine.orientation(src,front)
                if mode=='preview':value=(engine.preview(src,front,opts['flip']),opts['flip'],front)
                else:value=engine.make(src,path,n,l,yaw,secret,lambda s:events.put(('status',s)),opts['down'],opts['flip'],opts['pref']!='Só estrada',None,opts['mix'],opts['fresh'],revision,high,rotation,opts['pref'],opts['traffic'],opts.get('marks'),levels.copy())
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
                events.put(('error',str(e).replace(secret,'[redacted]') if mode!='preview' and secret else str(e)))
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
        frame.place(relx=.5,rely=.5,anchor='center',relwidth=.9,relheight=.88)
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
               'Acidentes, polícia e imprevistos dependem de marcas ou sugestões da API.',
               'A identificação de cenários marcantes requer a comparação opcional por API.')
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
        def label(text,color=muted):
            tk.Label(frame,text=text,bg=panel,fg=color,font=(family,-14),justify='left',wraplength=650).pack(anchor='w',pady=6)
        label('Indica os tempos na volta original em minutos e segundos. Separa vários momentos com espaços, por exemplo 06:12  15:40.')
        label('Estas marcas só se aplicam à gravação atual nesta sessão. O modo Inéditos continua a respeitar o histórico.')
        inputs=[]
        for name in engine.MARKS:
            label(name,mint)
            e=tk.Entry(frame,bg=field,fg=white,insertbackground=mint,bd=0,font=(family,-16))
            e.insert(0,'  '.join(f'{t//120:02d}:{t//2%60:02d}' for t,names in sorted(state.get('marks',{}).items()) if name in names))
            e.pack(fill='x',ipady=7)
            inputs.append(e)
        def apply_marks():
            try:marks=engine.parse_marks([e.get() for e in inputs])
            except ValueError as exc:
                mb.showerror('Verifica os tempos',str(exc),parent=frame)
                return
            state['marks']=marks
            settext(mark_button,f'Momentos marcados · {len(marks)}' if marks else 'Marcar momentos · opcional')
            close()
        tk.Button(frame,text='Aplicar',command=apply_marks,bg=mint,fg=ink,font=(family,-15,'bold'),bd=0,padx=22,pady=8).pack(anchor='e',pady=16)
        inputs[0].focus_set()

    def help_modal(topic=None):
        hover()
        result=modal('Guia de utilização')
        if not result:return
        frame,_=result
        scroll=ttk.Scrollbar(frame)
        scroll.pack(side='right',fill='y')
        guide=tk.Text(frame,bg=panel,fg=white,bd=0,wrap='word',highlightthickness=0,selectbackground=field,font=(family,-15),padx=5,pady=5,yscrollcommand=scroll.set)
        guide.pack(fill='both',expand=True)
        scroll.configure(command=guide.yview)
        guide.tag_configure('section',foreground=mint,font=(family,-16,'bold'),spacing1=13,spacing3=5)
        target='1.0'
        for heading,short,body,x,y in topics:
            if heading==topic:target=guide.index('end-1c')
            guide.insert('end',heading+'\n','section')
            guide.insert('end',body+'\n')
        guide.tag_configure('chosen',foreground='#ffe1a3')
        if topic:
            guide.tag_add('chosen',target,target+' lineend')
            guide.after_idle(lambda:guide.yview(target) if guide.winfo_exists() else None)
        guide.configure(state='disabled')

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
        if project.get('panel'):
            n=project['valid_samples']
            tk.Label(frame,text=f'Painel · {n} leituras aceites' if n else 'Sem leitura do painel · seleção visual',bg=panel,fg=mint).pack()
        if project.get('traffic') and project.get('traffic_event_samples')==0:
            tk.Label(frame,text='Trânsito · sem eventos detetados nesta volta',bg=panel,fg=muted).pack()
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
                reason_label.configure(text=prefix+' · '.join(clip.get('reasons',[])))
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
                v,shown_flip,front=v
                win=tk.Toplevel(w);win.configure(bg=bg);win.title('Comparar enquadramentos · Estrada na lente '+('Traseira' if front else 'Frontal'))
                pic=tk.PhotoImage(data=base64.b64encode(v))
                win.pic=pic.subsample(2) if w.winfo_screenwidth()<1140 else pic
                tk.Label(win,image=win.pic,bg=bg).grid(row=0,columnspan=4,padx=12,pady=12)
                def invert():
                    state['flip']=not shown_flip
                    angles['flip_'+state['profile']]=state['flip']
                    settings.write_text(json.dumps(angles))
                    win.destroy()
                    start('preview')
                tk.Button(win,text='Inverter condutor 180°' if not shown_flip else 'Repor orientação do condutor',command=invert,bg=field,fg=white,relief='flat',pady=8).grid(row=2,columnspan=4)
                for j,s in enumerate(['Estrada 8°','Estrada 14°','Estrada 20°','Condutor']):
                    tk.Label(win,text=s,bg=bg,fg=mint,pady=9).grid(row=1,column=j)
            else:
                settext(msg,'Concluído · 100%')
                gallery(*v)
        w.after(100,poll)
    w.bind('<Control-o>',lambda e:None if state['busy'] or overlay else browse())
    w.bind('<F1>',lambda e:help_modal())
    w.protocol('WM_DELETE_WINDOW',lambda:mb.showinfo('MotoCut','Espera pelo fim do processamento antes de fechar.') if state['busy'] else w.destroy())
    poll();w.mainloop()
