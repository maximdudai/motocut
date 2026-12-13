"""Read-only export browser and local, per-recording mark editor."""
import tkinter as tk
from tkinter import messagebox
from pathlib import Path
import base64,json,os,queue,threading
from concurrent.futures import ThreadPoolExecutor
from collections import OrderedDict
import engine,vision
from peaks import MARKS,HINTS


BG='#101720'; CARD='#19232f'; FIELD='#253445'; WHITE='#f3f6fa'; MUTED='#a5b4c8'; MINT='#65ebc1'

def button(parent,text,fn,primary=False):
    return tk.Button(parent,text=text,command=fn,bg=MINT if primary else FIELD,
        fg=BG if primary else WHITE,activebackground='#8cf5d4',activeforeground=BG,
        relief='flat',bd=0,padx=10,pady=7,cursor='hand2',font=('Segoe UI',-13,'bold'))

def label(parent,text,color=WHITE,size=14,bold=False):
    return tk.Label(parent,text=text,bg=parent['bg'],fg=color,anchor='w',justify='left',
        font=('Segoe UI',-size,'bold' if bold else 'normal'))

def scroll(parent):
    box=tk.Frame(parent,bg=parent['bg'])
    box.pack(fill='both',expand=True)
    view=tk.Canvas(box,bg=box['bg'],bd=0,highlightthickness=0,yscrollincrement=14)
    from tkinter import ttk
    bar=ttk.Scrollbar(box,command=view.yview)
    bar.pack(side='right',fill='y')
    view.configure(yscrollcommand=bar.set)
    view.pack(fill='both',expand=True)
    rows=tk.Frame(view,bg=box['bg'])
    window=view.create_window(0,0,window=rows,anchor='nw')
    view.bind('<Configure>',lambda e:view.itemconfigure(window,width=e.width))
    rows.bind('<Configure>',lambda e:view.configure(scrollregion=view.bbox('all')))
    return rows,view

def wheel(widget,view):
    widget.bind('<MouseWheel>',lambda e:view.yview_scroll(-4 if e.delta>0 else 4,'units'))
    for child in widget.winfo_children():wheel(child,view)

def exports(roots):
    result=[]
    seen=set()
    for root in roots:
        if not root:continue
        for path in Path(root).glob('*/projeto.json'):
            try:
                if path in seen or 'Em curso' in path.parent.name:continue
                seen.add(path)
                data=json.loads(path.read_text(encoding='utf-8-sig'))
                if not data.get('finished'):continue
                clips=[]
                for clip in data['clips']:
                    name=clip['file']
                    if not name.startswith('Moto-') or Path(name).name!=name or not name.lower().endswith('.mp4'):continue
                    file=path.parent/name
                    if file.resolve().parent!=path.parent.resolve():continue
                    reason=next(iter(clip.get('reasons',[])),'Destaque')
                    clips.append((file,int(clip['seconds']),str(reason)))
                if clips:result.append((path.stat().st_mtime,path.parent,data.get('policy','Montagem'),clips))
            except (OSError,ValueError,TypeError,KeyError,AttributeError):continue
    return sorted(result,key=lambda x:x[0],reverse=True)

class Library:
    def __init__(self,w,roots):
        self.roots=roots
        self.panel=tk.Frame(w,bg=BG,width=326)
        self.panel.pack(side='left',fill='y')
        self.panel.pack_propagate(False)
        header=tk.Frame(self.panel,bg=BG)
        header.pack(fill='x',padx=14,pady=(20,6))
        label(header,'Exportações',WHITE,21,True).pack(side='left')
        button(header,'Atualizar',self.refresh).pack(side='right')
        self.total=label(self.panel,'',MUTED,13)
        self.total.pack(anchor='w',padx=16,pady=(0,12))
        self.rows,self.view=scroll(self.panel)
        self.jobs=ThreadPoolExecutor(2)
        self.pending=queue.Queue()
        self.photos=OrderedDict()
        self.loading=set()
        self.waiting={}
        self.phase=0
        self.expanded=set()
        self.refresh()
        self.receive()
    def thumbnail(self,file,icon):
        try:
            stat=file.stat()
        except OSError:
            self.paint(icon,None)
            return
        key=(file,stat.st_mtime_ns,stat.st_size)
        if key in self.photos:
            self.photos.move_to_end(key)
            self.paint(icon,self.photos[key])
            return
        icon.create_rectangle(0,0,36,64,fill=FIELD,outline='')
        icon.create_polygon(-20,0,-6,0,-22,64,-36,64,fill='#43596d',tags='shine')
        self.waiting.setdefault(key,[]).append(icon)
        if key not in self.loading:
            self.loading.add(key)
            self.jobs.submit(self.thumb,key)

    @staticmethod
    def paint(icon,photo):
        icon.delete('all')
        if photo:
            icon.photo=photo
            icon.create_image(0,0,image=photo,anchor='nw')
        else:
            icon.create_text(18,32,text='▶',fill=MINT)

    def receive(self):
        while not self.pending.empty():
            key,data=self.pending.get()
            self.loading.discard(key)
            try:photo=tk.PhotoImage(data=base64.b64encode(data)) if data else None
            except tk.TclError:photo=None
            if photo:
                self.photos[key]=photo
                if len(self.photos)>128:self.photos.popitem(last=False)
            for icon in self.waiting.pop(key,[]):
                if icon.winfo_exists():self.paint(icon,photo)
        if self.waiting and self.panel.winfo_ismapped():
            self.phase=(self.phase+5)%80
            x=self.phase-16
            for icons in self.waiting.values():
                for icon in icons:icon.coords('shine',x,0,x+14,0,x-2,64,x-16,64)
        self.panel.after(55 if self.waiting else 150,self.receive)

    def refresh(self):
        self.items=exports(self.roots())
        if self.items:self.expanded.add(self.items[0][1])
        self.draw()
        self.view.yview_moveto(0)
    def thumb(self,key):
        file=key[0]
        data=None
        try:
            data=engine.ff('-ss','1','-i',file,'-an','-vf','scale=36:64','-frames:v','1','-c:v','png','-f','image2pipe','-')
        except (ValueError,OSError):pass
        finally:self.pending.put((key,data))
    def open(self,path):
        try:os.startfile(str(path.resolve()))
        except OSError:messagebox.showwarning('MotoCut','Ficheiro indisponível. Atualiza as exportações.')
    def toggle(self,path):
        self.expanded.symmetric_difference_update([path])
        self.draw()
    def draw(self):
        self.waiting.clear()
        for widget in self.rows.winfo_children():widget.destroy()
        count=sum(len(x[-1]) for x in self.items)
        self.total.configure(text=f'{len(self.items)} sessões  ·  {count} vídeos')
        if not count:label(self.rows,'Escolhe a pasta de saída para ver\nas montagens anteriores.',MUTED).pack(pady=25)
        for stamp,path,policy,clips in self.items:
            from datetime import datetime
            card=tk.Frame(self.rows,bg=CARD)
            card.pack(fill='x',padx=10,pady=5)
            opened=path in self.expanded
            title=('▾   ' if opened else '▸   ')+datetime.fromtimestamp(stamp).strftime('%d/%m/%Y   ·   %H:%M:%S')
            head=button(card,title,lambda p=path:self.toggle(p))
            head.configure(anchor='w',bg=CARD,fg=MINT)
            head.pack(fill='x')
            meta=label(card,f'{len(clips)} vídeos   ·   {policy}',MUTED,13)
            meta.pack(fill='x',padx=12,pady=(0,8))
            meta.bind('<Button-1>',lambda e,p=path:self.toggle(p))
            if not opened:continue
            for file,seconds,reason in clips:
                row=tk.Frame(card,bg=BG)
                row.pack(fill='x',padx=6,pady=2)
                icon=tk.Canvas(row,width=36,height=64,highlightthickness=0,bd=0,bg=CARD)
                icon.pack(side='left',padx=6,pady=4)
                available=file.is_file()
                label(row,f'{file.stem}    ·    {seconds} s',WHITE,14,True).pack(anchor='w',pady=(10,1))
                label(row,reason if available else 'Indisponível',MUTED,12).pack(anchor='w',pady=(0,10))
                if available:
                    self.thumbnail(file,icon)
                    for widget in [row,*row.winfo_children()]:
                        widget.configure(cursor='hand2')
                        widget.bind('<Button-1>',lambda e,p=file:self.open(p))
            button(card,'Abrir pasta',lambda p=path:self.open(p)).pack(fill='x',padx=6,pady=6)
        wheel(self.rows,self.view)

def edit_marks(frame,state,changed):
    records=state.setdefault('marks',{})
    checks=state.setdefault('checks',{})
    label(frame,'Escolhe o acontecimento e indica o tempo na volta original. Aplicar adiciona à lista e verifica as imagens localmente.',MUTED).pack(anchor='w',pady=(0,12))
    category=tk.StringVar(value=MARKS[0])
    options=tk.Frame(frame,bg=frame['bg']);options.pack(fill='x')
    tabs=[]
    def select(name):
        category.set(name)
        for tab in tabs:
            active=tab['text']==name
            tab.configure(bg=MINT if active else FIELD,fg=BG if active else WHITE)
    for name in MARKS:
        tab=button(options,name,lambda n=name:select(n))
        tab.pack(side='left',padx=(0,6));tabs.append(tab)
    select(MARKS[0])
    line=tk.Frame(frame,bg=frame['bg']);line.pack(fill='x',pady=14)
    label(line,'Minutos',MUTED).pack(side='left')
    def entry():
        e=tk.Entry(line,bg=FIELD,fg=WHITE,insertbackground=WHITE,width=6,justify='center',relief='flat',font=('Segoe UI',-16))
        e.pack(side='left',padx=8,ipady=6);e.insert(0,'00')
        e.bind('<FocusIn>',lambda ev:e.select_range(0,'end'))
        return e
    mins=entry()
    label(line,'Segundos',MUTED).pack(side='left')
    secs=entry()
    notice=label(frame,'',MINT,13)
    notice.pack(anchor='w',pady=4)
    label(frame,'A verificação do Ollama é uma estimativa. Uma marca manual continua prioritária até a removeres.',MUTED,13).pack(anchor='w',pady=(0,14))
    rows,view=scroll(frame)
    def draw():
        for child in rows.winfo_children():child.destroy()
        if not records:label(rows,'Ainda não adicionaste momentos.',MUTED).pack(pady=32)
        for t,names in sorted(records.items()):
            for name in names:
                row=tk.Frame(rows,bg=FIELD);row.pack(fill='x',pady=3)
                label(row,f'{t//120:02d}:{t//2%60:02d}',MINT,16,True).pack(side='left',padx=14,pady=14)
                label(row,name,WHITE,14,True).pack(side='left')
                button(row,'Remover',lambda t=t,n=name:remove(t,n)).pack(side='right',padx=6)
                label(row,checks.get((t,name),'Por verificar'),MUTED,13).pack(side='right',padx=10)
        wheel(rows,view)
    def remove(t,n):
        records[t].remove(n)
        if not records[t]:del records[t]
        checks.pop((t,n),None)
        changed();draw()
    def verify():
        if state.get('checking') is records:return
        ticks=list(records)
        if not ticks:return
        src=state['src'];road=state['road']
        state['checking']=records
        results=queue.Queue()
        for t in ticks:
            for n in records[t]:checks[t,n]='A verificar…'
        draw()
        def work():
            try:
                proxy=Path(src)
                yaw={'Frontal':0,'Traseira':180}.get(road,0)
                if proxy.suffix.lower()=='.insv':
                    if road=='Auto':yaw=engine.road_lens(src,0)
                    proxy=proxy.with_name(proxy.stem.replace('VID_','LRV_',1).replace('_00_','_01_')+'.lrv')
                duration=float(json.loads(engine.run('ffprobe','-v','error','-show_format','-of','json',proxy))['format']['duration'])
                valid=[t for t in ticks if t<2*int(duration)]
                data=vision.analyse(src,proxy,yaw,valid,lambda s:None)[0] if valid else {}
                results.put((data,None))
            except Exception as exc:results.put(({},str(exc)))
        def finish():
            data,err=results.get()
            if state.get('checking') is records:state.pop('checking',None)
            for t in ticks:
                for n in records.get(t,[]):
                    if err:checks[t,n]='Sem verificação'
                    elif t not in data:checks[t,n]='Fora da gravação'
                    else:
                        value=data[t][HINTS[MARKS.index(n)]]
                        checks[t,n]={'clear':'Indícios fortes','likely':'Provável','uncertain':'Inconclusivo','absent':'Não detetado'}[value]
            if state.get('marks') is records and frame.winfo_exists():
                notice.configure(text=err[:95] if err else 'Verificação concluída.')
                draw()
                if any((t,n) not in checks for t in records for n in records[t]):verify()
        root=frame.winfo_toplevel()
        # The modal may be closed before inference finishes.
        def poll():
            if results.empty():root.after(250,poll)
            else:finish()
        threading.Thread(target=work,daemon=True).start()
        root.after(250,poll)
    def add():
        m,s=mins.get().strip(),secs.get().strip()
        if not m.isdecimal() or len(m)>5 or not s.isdecimal() or len(s)>2 or int(s)>59:
            notice.configure(text='Indica minutos e segundos válidos, entre 0 e 59 segundos.');return
        t=2*(int(m)*60+int(s));n=category.get()
        if n in records.get(t,[]):notice.configure(text='Este momento já está na lista.');return
        records.setdefault(t,[]).append(n)
        notice.configure(text='Momento adicionado. Podes adicionar outro enquanto o Ollama verifica.')
        changed();draw();verify()
        mins.focus_set();mins.select_range(0,'end')
    button(line,'Aplicar',add,True).pack(side='left',padx=8)
    button(line,'Verificar todos',verify).pack(side='left')
    secs.bind('<Return>',lambda e:add())
    def observe():
        if not frame.winfo_exists():return
        draw()
        if state.get('checking') is records:frame.after(500,observe)
        elif any((t,n) not in checks for t in records for n in records[t]):verify()
    observe()
