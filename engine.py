import logging
import os, subprocess as sp, json, statistics, tempfile, threading
from pathlib import Path
from selection import measure

def run(*args):
    p=sp.run(args,capture_output=True,stdin=sp.DEVNULL,creationflags=getattr(sp,"CREATE_NO_WINDOW",0))
    if p.returncode: raise ValueError(p.stderr.decode(errors='replace')[-700:])
    return p.stdout

def ff(*args):
    return run('ffmpeg','-nostdin','-v','error','-y',*args)

def choose(*args):
    raise ValueError('Esta versão de teste só permite análise local.')

def projection(yaw,zoom=0):
    h,v=framing.fov(zoom,(75,107))
    return f'v360=input=equirect:output=flat:w=1080:h=1920:yaw={yaw}:h_fov={h}:v_fov={v},setsar=1,fps=30,format=yuv420p'

def view(down=14,rider=False,flip=False,small=False,zoom=0,yaw=0,roll=0):
    if rider:yaw=roll=0
    h,v=framing.fov(0 if rider else zoom)
    size='270:h=480' if small else '1080:h=1920'
    pitch=0 if rider else -down
    turn='hflip,vflip,' if rider and flip else ''
    return turn+f'v360=input=fisheye:output=flat:ih_fov=190:iv_fov=190:w={size}:rorder=ypr:yaw={yaw}:roll={roll}:pitch={pitch}:h_fov={h}:v_fov={v},setsar=1,format=yuv420p'

def lean(b):
    # Estimate roll from near-vertical high-contrast edges on both sides.
    sides=[]
    for xs in (range(6,55,2),range(73,122,2)):
        angles=[]
        for y in range(6,44,2):
            for x in xs:
                i=y*128+x
                dx=b[i+1]-b[i-1]
                dy=b[i+128]-b[i-128]
                if abs(dx)>23 and abs(dy)<0.85*abs(dx): angles.append(dy/dx)
        sides.append(statistics.median(angles) if len(angles)>=10 else 0)
    return sum(sides)/2

def timeline(src,t,length,front):
    raw=ff('-ss',str(t),'-t',str(length),'-i',src,'-map',f'0:v:{front}','-vf',
      'fps=3,v360=input=fisheye:output=flat:ih_fov=190:iv_fov=190:w=128:h=80:h_fov=90:v_fov=64,format=gray','-f','rawvideo','-')
    vals=[lean(raw[i:i+10240]) for i in range(0,len(raw)-10239,10240)]
    if not vals: raise ValueError('Sem imagens da lente da estrada.')
    base=statistics.median(vals)
    peaks=[]
    for s in range(5,length-4):
        window=vals[3*s-4:3*s+5]
        if len(window)==9: peaks.append((abs(statistics.mean(window)-base),s))
    centers=[]
    for strength,s in sorted(peaks,reverse=True):
        if strength<0.075 or len(centers)>=length//14+1: break
        if all(abs(s-x)>=9 for x in centers): centers.append(s)
    boundaries=[0]+[k for s in sorted(centers) for k in (s-2,s+2)]+[length]
    return [(a,b,i%2==1) for i,(a,b) in enumerate(zip(boundaries,boundaries[1:]))]

def preview(src,front,flip,zoom=0,down=20,center_mode='Automática',manual=(0,0)):
    info=json.loads(run('ffprobe','-v','error','-show_streams','-show_format','-of','json',src))
    videos=[v for v in info['streams'] if v['codec_type']=='video']
    if len(videos)<2 or any(abs(v['width']/v['height']-1)>=.06 for v in videos[:2]):
        raise ValueError('A comparação requer duas pistas quadradas.')
    duration=int(float(videos[0].get('duration') or info['format']['duration']))
    alignment=centering.resolve(src,front,duration,down,zoom,center_mode,manual,True,ff,view)
    pitches=[down,down]+[p for p in (8,14,20) if p!=down]+[0]
    captions=[f'Original {down}°',f'Final {down}°']+[f'Estrada {p}°' for p in pitches[2:-1]]+['Condutor']
    filters=[]
    for i,p in enumerate(pitches):
        rider=i==len(pitches)-1
        angle=alignment if i else dict(yaw=0,roll=0)
        filt=view(p,rider,flip,True,zoom,angle['yaw'],angle['roll'])
        filters.append(f'[0:v:{1-front if rider else front}]{filt}[x{i}]')
    filters.append(''.join(f'[x{i}]' for i in range(len(pitches)))+f'hstack=inputs={len(pitches)}')
    image=ff('-ss',str(min(3,duration/2)),'-i',src,'-filter_complex',';'.join(filters),'-frames:v','1','-c:v','png','-f','image2pipe','-')
    return image,captions,alignment

import datetime,random,hashlib
def history_file(src):
    f=Path(src)
    token=hashlib.sha256((f.name.lower()+str(f.stat().st_size)).encode()).hexdigest()
    d=Path(os.environ.get('LOCALAPPDATA',str(Path.home())))/'MotoCut'/'historico'
    d.mkdir(parents=True,exist_ok=True)
    return d/(token+'.json')

def save(path,data):
    tmp=path.with_suffix('.tmp')
    tmp.write_text(json.dumps(data,indent=2),encoding='utf8')
    tmp.replace(path)

def history(src,folder):
    h=history_file(src)
    if h.exists():return json.loads(h.read_text(encoding='utf8'))
    old=[]
    for path in Path(folder).glob('*/projeto.json'):
        try:
            p=json.loads(path.read_text(encoding='utf8'))
            if Path(p['source']).name.lower()!=Path(src).name.lower():continue
            for clip in p['clips']:
                for cut in clip.get('cuts') or [clip]:
                    old.append([float(cut['start']),int(cut['seconds']),cut.get('view','estrada')])
        except (ValueError,TypeError,KeyError,OSError,AttributeError):continue
    return old

from peaks import select,adapt,events_at,HINTS,MARKS,LEVELS,tier,parse_marks,priorities
import framing,time,centering
import dashboard
def encode(args,tmp,done,total,notify):
    nvenc=('h264_nvenc','-b:v','14M')
    attempts=[([],nvenc),([],('libx264','-preset','veryfast','-crf','18'))]
    if Path(args[args.index('-i')+1]).suffix.lower()=='.insv':
        attempts.insert(0,(['-hwaccel','cuda'],nvenc))
    for decode,codec in attempts:
        with tempfile.TemporaryFile() as err:
            with sp.Popen(['ffmpeg','-nostdin','-v','error','-y','-progress','pipe:1','-nostats',*decode,*args,'-c:v',*codec,tmp],
                          stdin=sp.DEVNULL,stderr=err,stdout=sp.PIPE,creationflags=getattr(sp,'CREATE_NO_WINDOW',0)) as p:
                for line in p.stdout:
                    if line.startswith(b'frame='):
                        notify(min(96,int(96*(done*30+int(line[6:]))/(30*total))))
                if p.wait()==0:return
            err.seek(0)
            error=err.read().decode(errors='replace')[-700:]
    raise ValueError(error)

def render(src,out,cuts,length,front,down,flip,dual,vf,audio,notify,rotation,zoom=0):
    with tempfile.TemporaryDirectory(dir=out.parent) as scratch:
        d=Path(scratch);done=0;lines=[]
        n=round(rotation*30) if dual else 0
        for i,cut in enumerate(cuts):
            t,l=cut['start'],cut['seconds']
            before=n-n//2 if i and cuts[i-1]['view']!=cut['view'] else 0
            after=n//2 if i+1<len(cuts) and cuts[i+1]['view']!=cut['view'] else 0
            rider=cut['view']=='condutor'
            filt=view(down,rider,flip,zoom=zoom,yaw=cut.get('yaw',0),roll=cut.get('roll',0))+',fps=30' if dual else vf
            frames=l*30-before-after
            args=['-ss',str(t+before/30),'-i',src,'-map',f'0:v:{1-front if rider else front}','-an','-vf',filt+',tpad=stop_mode=clone:stop=1','-frames:v',str(frames),'-map_metadata','-1']
            encode(args,d/f'{i}.mp4',done,length,notify)
            lines.extend([f'file {i}.mp4',f'duration {frames/30:.9f}'])
            done+=frames/30
            if after:
                args=['-ss',str(t+l-after/30),'-i',src,'-filter_complex',framing.spin(front,flip,cut,cuts[i+1],n,zoom),'-map','[out]','-fps_mode','passthrough','-enc_time_base','1:30','-an','-frames:v',str(n),'-map_metadata','-1']
                encode(args,d/f't{i}.mp4',done,length,notify)
                lines.extend([f'file t{i}.mp4',f'duration {n/30:.9f}'])
                done+=n/30
        listing=d/'cuts.txt';listing.write_text(chr(10).join(lines))
        notify(97)
        args=['-f','concat','-i',listing]
        if audio:
            # Merge consecutive camera switches to keep engine audio continuous.
            runs=[]
            for cut in cuts:
                t,l=cut['start'],cut['seconds']
                if runs and sum(runs[-1])==t:runs[-1][1]+=l
                else:runs.append([t,l])
            for t,l in runs:args+=['-ss',str(t),'-t',str(l),'-i',src]
            filters=[]
            for i,(t,l) in enumerate(runs,1):
                fade=f',afade=t=in:d=0.025,afade=t=out:st={l-.025}:d=0.025' if len(runs)>1 else ''
                filters.append(f'[{i}:a:0]asetpts=PTS-STARTPTS,apad,atrim=duration={l}{fade}[a{i}]')
            filters.append(''.join(f'[a{i+1}]' for i in range(len(runs)))+f'concat=n={len(runs)}:v=0:a=1[a]')
            args+=['-filter_complex',';'.join(filters),'-map','0:v','-map','[a]','-c:a','aac','-b:a','192k']
        if not audio:args+=['-map','0:v']
        ff(*args,'-t',str(length),'-c:v','copy','-map_metadata','-1','-movflags','+faststart',d/'final.mp4')
        notify(99)
        check=json.loads(run('ffprobe','-v','error','-select_streams','v:0','-show_entries','stream=duration','-of','json',d/'final.mp4'))
        if abs(float(check['streams'][0]['duration'])-length)>.025:raise ValueError('Duração incompleta. Verifica a gravação.')
        (d/'final.mp4').rename(out)

def unique(folder,name):
    path=folder/name
    i=1
    while path.exists():
        i+=1;path=folder/f'{name} ({i})'
    return path
def make(src,folder,count,length,yaw,key='',status=print,down=14,flip=False,dynamic=True,fixed=None,mix=True,fresh=False,revision=None,maximum=None,rotation=0,preference='Equilibrado',traffic_enabled=True,marks=None,levels=None,zoom=10,ollama=True,center_mode='Automática',manual=(0,0)):
    if key:raise ValueError("Apenas análise local nesta versão.")
    if zoom not in framing.ZOOM_LEVELS:raise ValueError("Zoom inválido.")
    vision_report={};ai_events={}
    started=time.monotonic()
    logging.debug('Export started | clips=%d | traffic=%s',count,traffic_enabled)
    levels=priorities(levels)
    policy=fresh if isinstance(fresh,str) else ('Inéditos' if fresh else 'Melhores')
    light=set();road_events={};traffic_hit=False
    maximum=length if maximum is None else maximum
    lo=length
    cache_hit=False
    elapsed=0
    if rotation not in (0,.25,.5,1):raise ValueError('Rotação inválida.')
    dual=False
    if not 1<=count<=30 or not 5<=length<=maximum<=60: raise ValueError('Escolhe 1 a 30 vídeos de 5 a 60 s. O máximo deve ser igual ou superior ao mínimo.')
    info=json.loads(run('ffprobe','-v','error','-show_streams','-show_format','-of','json',src))
    v=next(s for s in info['streams'] if s['codec_type']=='video')
    duration=int(float(v.get('duration') or info['format']['duration']))
    source_duration=duration
    if duration<count*length: raise ValueError('Gravação demasiado curta para vídeos sem sobreposição.')
    proxy=Path(src)
    track=0
    vf=projection(yaw,zoom)
    if proxy.suffix.lower()=='.insv':
        import re
        m=re.fullmatch(r'VID_(\d{8}_\d{6})_00_(\d+)\.insv',proxy.name,re.I)
        if not m: raise ValueError('Mantém o nome VID original da câmara.')
        name=f'LRV_{m[1]}_01_{m[2]}.lrv'
        proxy=proxy.with_name(name)
        if not proxy.is_file(): raise ValueError('Coloca junto ao original o ficheiro '+name)
        status('A verificar '+name)
        meta=json.loads(run('ffprobe','-v','error','-show_format','-show_streams','-of','json',proxy))
        d=float(meta['format']['duration'])
        if abs(d-duration)>2: raise ValueError('Durações do LRV e INSV incompatíveis.')
        duration=min(duration,int(d))
        if duration<count*length: raise ValueError('LRV demasiado curto.')
        folder=Path(folder)
        folder.mkdir(parents=True,exist_ok=True)
        report=folder/'pistas.json'
        report.write_text(json.dumps([[{k:v for k,v in x.items() if k in ('index','codec_type','codec_name','width','height','duration','avg_frame_rate')} for x in z['streams']] for z in (info,meta)],indent=2))
        videos=[x for x in info['streams'] if x['codec_type']=='video']
        squares=[i for i,x in enumerate(videos) if abs(x['width']/x['height']-1)<0.06]
        lens=int(abs(yaw)%360>90 and abs(yaw)%360<270)
        crop=''
        if len(squares)>=2:
            track=squares[lens]
            dual=squares[:2]==[0,1]
        elif v['width']==2*v['height']:
            crop=f'crop=iw/2:ih:{lens}*iw/2:0,'
        else: raise ValueError('Disposição de lentes desconhecida. Consulta '+str(report))
        h,v=framing.fov(zoom,(75,107))
        vf=crop+f'v360=input=fisheye:output=flat:ih_fov=190:iv_fov=190:w=1080:h=1920:h_fov={h}:v_fov={v},setsar=1,fps=30,format=yuv420p'
    elif v['width']!=2*v['height']: raise ValueError('MP4 360° deve ser 2:1.')
    warnings=[]
    if dual and center_mode=='Automática':status('A centrar o painel…')
    alignment=centering.resolve(src,track,source_duration,down,zoom,center_mode,manual,dual,ff,view)
    if not dual and center_mode=='Manual':
        if Path(src).suffix.lower()!='.insv':vf=projection(yaw+alignment['yaw'],zoom)
        else:vf=vf.replace('output=flat:',f"output=flat:yaw={alignment['yaw']}:")
        vf=vf.replace('output=flat:',f"output=flat:roll={alignment['roll']}:")
    folder=Path(folder)
    folder.mkdir(parents=True,exist_ok=True)
    old=history(src,folder)
    turns=[];speed={};peaks=[]
    traffic_count=traffic_kept=0
    panel=dual and fixed is None
    if fixed is not None:
        if not dual or fixed+length>duration: raise ValueError('O teste precisa do INSV com duas pistas e pelo menos 100 s.')
        groups=[[(fixed,30,0)]]
    else:
        status('A analisar a gravação…')
        raw=ff('-i',proxy,'-an','-vf','fps=2,scale=128:80:flags=fast_bilinear,format=gray','-f','rawvideo','-')
        scores,turns=measure(raw)
        if len(scores)<duration:raise ValueError('Análise incompleta da gravação.')
        if panel:
            status('A ler painel da GSR600…')
            start=time.monotonic()
            cache=history_file(src).with_suffix(f'.lcd9-{track}-{Path(src).stat().st_mtime_ns}.json')
            if cache.exists():
                try:
                    speed={int(k):v for k,v in json.loads(cache.read_text()).items()}
                    cache_hit=True
                except (ValueError,AttributeError,OSError):pass
            if not cache_hit:
                try:
                    speed=dashboard.scan(src,track,duration,status,view)
                except (ValueError,OSError):
                    status('Painel indisponível · a continuar com análise visual')
                else:
                    if speed:save(cache,speed)
            speed=dashboard.reliable(speed)
            elapsed=round(time.monotonic()-start,2)
        # Detect sustained lighting changes (e.g. entrance to a tunnel).
        for sec in range(2,duration-1):
            def luminance(k):
                start=k*20480
                sample=raw[start:start+20480:37]
                return sum(sample)/max(1,len(sample))
            change=luminance(sec)-luminance(sec-1)
            if abs(change)>35 and abs(luminance(sec+1)-luminance(sec-2))>40:
                scores[sec]+=4
                light.add(sec*2)
        if traffic_enabled:
            try:
                import traffic
                cache=history_file(src).with_suffix(f'.traf16-{yaw}-{proxy.stat().st_mtime_ns}.json')
                if cache.exists():
                    try:
                        road_events={int(k):v for k,v in json.loads(cache.read_text()).items()}
                        traffic_hit=True
                    except (ValueError,OSError,AttributeError):pass
                if not traffic_hit:
                    status('A identificar veículos…')
                    road_events=traffic.scan(proxy,Path(src).suffix.lower()=='.insv',yaw,duration,status)
                    save(cache,road_events)
            except Exception:
                logging.warning('traffic_enabled unavailable',exc_info=True)
                traffic_enabled=False
                warnings.append('Trânsito indisponível')
                status(warnings[-1]+' · a continuar…')
        logging.debug('Analysis %.2fs | LCD samples=%d cache=%s | traffic samples=%d cache=%s',
                      time.monotonic()-started,len(speed),cache_hit,len(road_events),traffic_hit)
        if any(t<0 or t>=duration*2 for t in (marks or {})):
            raise ValueError('Há um momento marcado fora da duração da volta.')
        traffic_count=len(road_events)
        if ollama:
            try:
                import vision
                ai_events,vision_report=vision.scan(src,proxy,yaw,duration,scores,road_events,marks or {},status)
            except Exception:
                logging.warning('ollama unavailable',exc_info=True)
                ollama=False
                warnings.append('Ollama indisponível')
                status(warnings[-1]+' · a continuar…')
        if traffic_enabled:
            road_events=traffic.editorial(road_events,speed,turns)
            traffic_kept=len(road_events)
        if ollama:
            for tick,items in ai_events.items():
                center_tick=max(length,min(tick,2*duration-length))
                road_events.setdefault(center_tick,{}).update(items)
        groups,peaks=select(scores,duration,count,length,old,policy,speed,key,proxy,status,choose,turns,road_events,maximum,marks,levels,light)
        adapt(groups,scores,speed,duration,lo,maximum,old if policy=='Inéditos' else (),{x['source_s']:x['reasons'] for x in peaks if x['selected']})
    labels={x['source_s']:x['reasons'] for x in peaks if x['selected']}
    now=datetime.datetime.now
    dest=unique(folder,now().strftime('%Y-%m-%d %Hh%Mm%Ss - Em curso'))
    dest.mkdir()
    mode='Teste' if fixed is not None else 'Montagem' if mix else 'Contínuo'
    project=dict(alignment=alignment,warnings=warnings,source=str(src),priorities={k:LEVELS[v] for k,v in levels.items()},marks_s={str(t/2):names for t,names in (marks or {}).items()},mode=mode,down=down,front=track,flip=flip,novos=policy=='Inéditos',policy=policy,traffic=traffic_enabled,traffic_cache=traffic_hit,traffic_event_samples=traffic_count,traffic_kept_samples=traffic_kept,zoom=zoom,ollama=vision_report,selection='v0.18',preference=preference,duration_range=[lo,maximum],rotation=rotation,cache_hit=cache_hit,panel_seconds=elapsed,panel=panel,valid_samples=len(speed),estimated_max_kmh=max(speed.values(),default=None),peaks=peaks,clips=[])
    windows=[group[0] for group in groups]
    blocked=list(old) if policy=='Inéditos' else []
    early_used=False
    opening=0
    for j,group in enumerate(groups,1):
        length=group[0][1]
        percent=-1
        def notify(n):
            nonlocal percent
            if n>percent:
                status(f'Clip {j}/{count} - {n}%')
                percent=n
        notify(0)
        cuts=[]
        for t,l,q in group:
            center=t+l/2
            kmh=speed.get(round(center*2))
            reasons=list(labels.get(center,['Teste']))
            early=False
            if (not early_used and 8<=l<=18 and dual and mix and dynamic and fixed is None and
                reasons[0] in ('Aproximação possível','Movimento lateral possível','Aceleração') and
                not any(r in MARKS+HINTS[:3]+('Velocidade',) for r in reasons) and
                not any(2*t<=tick<2*(t+l) for tick in (marks or {})) and
                not any(2*t<=tick<2*(t+l) for tick in ai_events)):
                t=framing.early_start(t,l,windows,blocked,duration)
                early=center-t<l/2
                early_used=early
            for tick,names in (marks or {}).items():
                if 2*t<=tick<2*(t+l):
                    reasons.extend(name for name in names if name not in reasons)
            level=LEVELS[tier(reasons,levels)]
            for tick,items in ai_events.items():
                if 2*t<=tick<2*(t+l):
                    reasons.extend(name for name in items if name not in reasons)
            incident=any(r in MARKS+HINTS[:3] for r in reasons)
            for tick in range(round(2*t)+2,round(2*(t+l))-1):
                if tick==round(center*2):continue
                nearby=events_at(tick,speed,turns,road_events,0,0)
                for name in nearby:
                    if name in ('Desaceleração forte','Aceleração','Outra mota','Aproximação possível','Movimento lateral possível') and name not in reasons:
                        reasons.append(name)
            contextual=any(r in ('Desaceleração forte','Aceleração','Outra mota') or 'possível' in r for r in reasons)
            prev=[name for a,b,name in old if a<t+l and a+b>t]
            spans=[(0,l,False)]
            if fixed is not None and dynamic:spans=[(0,8,False),(8,12,True),(12,30,False)]
            elif dual and dynamic and mix:
                road_first=early or 'Velocidade' in reasons or (opening%2==1 and preference!='Condutor')
                spans=framing.montage(l,preference,'Velocidade' in reasons,incident,road_first)
                if not incident:opening+=1
            elif dual and dynamic:
                spans=timeline(src,t,l,track)
                if kmh is not None or contextual:
                    spans=[(a,b,r and (b<=center-t-2 or a>=center-t+2)) for a,b,r in spans]
            if incident:spans=[(0,l,False)]
            if contextual or 'Velocidade' in reasons:spans=[(a,b,r and (b<=center-t-2 or a>=center-t+2)) for a,b,r in spans]
            if 'Velocidade' in reasons:
                spans=[(a,b,r and not any(speed.get(j,0)>=.9*kmh for j in range(round(2*(t+a)),round(2*(t+b))+1))) for a,b,r in spans]
            merged=[]
            for a,b,r in spans:
                if merged and merged[-1][2]==r:merged[-1]=(merged[-1][0],b,r)
                else:merged.append((a,b,r))
            for a,b,r in merged:cuts.append(dict(start=t+a,seconds=b-a,view='condutor' if r else 'estrada',score=round(q,2),reused=bool(prev)))
        for cut in cuts:
            rider=cut['view']=='condutor'
            cut['yaw'],cut['roll'],cut['pitch']=(0,0,0) if rider else (alignment['yaw'],alignment['roll'],down)
        out=dest/(revision.name if revision else f'Moto-{j:02}.mp4')
        if revision:project['revision_of']=str(revision)
        logging.debug('Clip %d/%d | duration=%ds | cuts=%d',j,count,length,len(cuts))
        render(src,out,cuts,length,track,down,flip,dual,vf,any(x['codec_type']=='audio' for x in info['streams']),notify,rotation,zoom)
        project['clips'].append(dict(file=out.name,priority=level,reasons=reasons,peak_source_s=center,peak_clip_s=center-t,estimated_kmh=kmh,start=cuts[0]['start'],seconds=length,cuts=cuts))
        save(dest/'projeto.json',project)
        old.extend([x['start'],x['seconds'],x['view']] for x in cuts)
        save(history_file(src),old)
        if j<count:notify(100)
    end=now()
    project['finished']=end.isoformat(timespec='seconds')
    save(dest/'projeto.json',project)
    target=unique(folder,end.strftime('%Y-%m-%d %Hh%Mm%Ss')+f' - {mode} - {count} clips - {lo} a {maximum}s')
    dest.rename(target)
    logging.debug("Export finished in %.2fs",time.monotonic()-started)
    notify(100)
    return target

def orientation(src,front):
    # Flip only with a strong bright sky at the lower edge in multiple samples.
    try:
        data=centering.decode(ff,'-t','4','-i',src,'-map',f'0:v:{1-front}','-an','-vf','fps=1,'+view(0,True,False,True)+',scale=32:48,format=gray','-f','rawvideo','-')
        votes=[]
        for i in range(0,len(data)-1535,1536):
            top=statistics.mean(data[i:i+288])
            bottom=statistics.mean(data[i+1248:i+1536])
            votes.append(bottom>120 and bottom-top>65)
        return sum(votes)>=3
    except ValueError:return False

def road_lens(src,fallback):
    # Compare red LCD evidence on both fisheyes. Retain the saved lens if ambiguous.
    scores=[]
    for track in (0,1):
        try:
            frame=centering.decode(ff,'-ss','2','-i',src,'-map',f'0:v:{track}','-an','-vf',view(20,False,False,True)+',scale=136:240,format=rgb24','-frames:v','1','-f','rawvideo','-')
        except ValueError:return fallback
        if len(frame)!=136*240*3:return fallback
        scores.append(sum(1 for y in range(138,196) for x in range(20,117)
                          if (i:=(y*136+x)*3) and frame[i]>90 and frame[i]>1.65*max(frame[i+1],frame[i+2])))
    if max(scores)<45 or max(scores)<2*min(scores):return fallback
    return 180*scores.index(max(scores))
