import random
from statistics import median

LEVELS=('Baixa','Média','Alta','Muito alta')
MARKS=('Acidente','Presença policial','Situação inesperada')
HINTS=('Possível acidente','Possível presença policial','Situação inesperada possível','Cenário marcante')
GROUPS=(
    ('Condução',('Velocidade','Desaceleração forte','Aceleração','Curvas seguidas','Curva')),
    ('Trânsito e incidentes',MARKS+('Aproximação possível','Movimento lateral possível','Outra mota')),
    ('Imagem',('Cenário marcante','Mudança de luz','Variação visual','Movimento')))
ALIASES=dict(zip(HINTS[:3],MARKS))
DEFAULTS={**dict.fromkeys(MARKS+('Velocidade','Desaceleração forte'),3),
          **dict.fromkeys(('Aproximação possível','Movimento lateral possível','Aceleração','Curvas seguidas'),2),
          **dict.fromkeys(('Outra mota','Cenário marcante','Curva'),1),
          **dict.fromkeys(('Mudança de luz','Variação visual','Movimento'),0)}

def priorities(values=None):
    values=values if isinstance(values,dict) else {}
    return {k:v if type(v) is int and 0<=v<=3 else default
            for k,default in DEFAULTS.items() for v in [values.get(k)]}

def tier(names,levels=DEFAULTS):
    return max((levels.get(ALIASES.get(name,name),0) for name in names),default=0)

def parse_marks(values):
    result={}
    for label,text in zip(MARKS,values):
        for token in text.split():
            m,sep,s=token.partition(':')
            if not (sep and m.isdecimal() and len(m)<=5 and len(s)==2 and s.isdecimal() and int(s)<60):
                raise ValueError('Usa minutos e segundos, por exemplo 06:12 ou 10:03.')
            result.setdefault(2*(int(m)*60+int(s)),set()).add(label)
    return {p:sorted(names) for p,names in result.items()}

TRAFFIC_CUES={'Aproximação possível','Movimento lateral possível','Outra mota'}

def traffic_only(names):
    return bool(names) and set(names)<=TRAFFIC_CUES|{'Mudança de luz'} and bool(TRAFFIC_CUES.intersection(names))

def frequent_traffic(p,traffic):
    # At 2 fps, repeated cues throughout a 30 s window often describe one queue.
    ticks=[t for t in range(p-30,p+31) if TRAFFIC_CUES.intersection(traffic.get(t,{}))]
    return len(ticks)>=12 and ticks[-1]-ticks[0]>=20

def events_at(p,speed,turns,traffic,top,visual):
    found={}
    km=speed.get(p)
    if top and km and km>=max(45,top*.82):found['Velocidade']=12*(km/top)**4
    samples=[(j,speed[j]) for j in range(p-2,p+3) if j in speed]
    if len(samples)>=4:
        changes=[(v-u)/(j-i) for (i,u),(j,v) in zip(samples,samples[1:])]
        diff=samples[-1][1]-samples[0][1]
        if diff<=-20 and median(changes)<=-4 and max(changes)<=3:
            # Sparse readings alone often reflect a single misread digit.
            # Do not promote routine approaches to a stop on the LCD alone.
            sustained=samples[0][1]>=65 or diff<=-35
            if sustained and (len(samples)==5 or (diff<=-25 and max(changes)<=0)):
                found['Desaceleração forte']=min(16,-diff*.4)
        if diff>=17 and median(changes)>=3 and min(changes)>=-3:
            found['Aceleração']=min(11,diff*.36)
    s=p//2
    if turns and turns[s]>.15:
        curved=sum(x>.15 for x in turns[max(0,s-4):s+5])
        # Reject isolated weak lateral jitter before promoting a bend.
        if turns[s]>=.25 or max(turns[max(0,s-1)],turns[min(s+1,len(turns)-1)])>.15:
            found['Curvas seguidas' if curved>=4 else 'Curva']=3 if curved>=4 else 2
    for name,value in traffic.get(p,{}).items():
        found[name]=value*(.45 if turns and turns[s]>.15 else 1)
    if not found:found['Variação visual' if visual>2 else 'Movimento']=0
    return found

def select(scores,duration,count,length,old,fresh,speed,key,proxy,status,choose,turns=None,traffic=None,maximum=None,marks=None,levels=None,light=()):
    levels=priorities(levels)
    def rank(names):return tier(names,levels)
    mode=fresh if isinstance(fresh,str) else ('Inéditos' if fresh else 'Melhores')
    traffic=traffic or {}
    # Half-second grid. Each state stores the best exact-size set ending before i.
    width=length*2
    marked={}
    for tick,names in (marks or {}).items():
        if not 0<=tick<duration*2:raise ValueError('Há um momento marcado fora da duração da volta.')
        center=max(length,min(tick,duration*2-length))
        marked.setdefault(center,set()).update(names)
    used=[0]*(duration*2)
    if mode!='Melhores':
        for t,l,_ in old:
            for i in range(max(0,round(t*2)),min(len(used),round((t+l)*2))):used[i]=1
    prefix=[0]
    for v in used:prefix.append(prefix[-1]+v)
    top=max(speed.values(),default=0)
    candidates=[]; reasons=[]; overlaps=[]
    routine=set(); nearby_repeats=set()
    for i in range(len(used)-width+1):
        p=i+length
        s=p//2
        nearby=scores[s-2:s+3]
        visual=.8*scores[s]+.2*sum(nearby)/len(nearby)
        km=speed.get(p)
        found=events_at(p,speed,turns,traffic,top,visual)
        if 'Velocidade' in found and km<max((speed.get(j,0) for j in range(p-2*length,p+2*length+1)),default=0):
            del found['Velocidade']
            if not found:found['Movimento']=0
        if marked.get(p) or p in light:
            found.pop('Movimento',None)
            found.pop('Variação visual',None)
        if p in light:found['Mudança de luz']=0
        for name in sorted(marked.get(p,())):found[name]=40
        reasons.append(sorted(found,key=lambda n:(rank([n]),found[n]),reverse=True))
        weight=visual+sum(found.values())
        if traffic_only(found):
            # A second label on the same vehicle is not independent evidence.
            weight=visual+max(found.values())
            if frequent_traffic(p,traffic):
                routine.add(i)
                weight=visual+.25*max(found.values())
        if top and top>=30 and km==top:weight+=15
        overlaps.append(prefix[i+width]-prefix[i])
        candidates.append(weight)
    if key:
        pool=[]
        for i in sorted(range(len(candidates)),key=lambda i:(rank(reasons[i]),candidates[i]),reverse=True):
            if mode=='Inéditos' and overlaps[i]:continue
            if all(abs(i-j)>=width for j in pool):pool.append(i)
            if len(pool)>=3*count:break
        for n in range(0,len(pool)-1,3):
            status('OpenAI · comparação '+str(n//3+1))
            batch=pool[n:n+3]
            fav,hints=choose(proxy,[i/2 for i in batch],length,key)
            for idx,hint in zip(batch,hints):
                if hint in HINTS:
                    reasons[idx].append(hint)
                    reasons[idx].sort(key=lambda name:-rank([name]))
            candidates[round(fav*2)]+=2
    # Count how many disjoint clips fit on either side of each candidate.
    # Earliest finish is optimal here because every interval has the same size.
    allowed=[mode!='Inéditos' or not n for n in overlaps]
    def capacity(flags):
        sizes=[0]
        for i,ok in enumerate(flags):
            sizes.append(1+sizes[max(0,i+1-width)] if ok else sizes[-1])
        return sizes
    left=capacity(allowed)
    right=capacity(allowed[::-1])
    feasible=[i for i,ok in enumerate(allowed) if ok and
              left[max(0,i+1-width)]+right[max(0,len(allowed)-i-width)]>=count-1]
    priority=max((i for i in feasible if levels['Velocidade']==3 and 'Velocidade' in reasons[i]),
                 key=lambda i:(speed[i+length],candidates[i]),default=None)
    def strength(i):
        value=rank(reasons[i])
        if i in routine and value<3 and all(levels[k]==DEFAULTS[k] for k in reasons[i]):
            return min(value,1)
        return value
    ranking=candidates[:]
    if mode=='Inéditos':
        ranking=[q if not overlaps[i] else float('-inf') for i,q in enumerate(candidates)]
    elif mode=='Variados' and feasible:
        # Keep the strongest feasible anchor and vary the remaining shots.
        anchor=priority if priority is not None else max(feasible,key=lambda i:(strength(i),candidates[i]))
        rng=random.SystemRandom()
        for i,q in enumerate(candidates):
            ranking[i]=q-25*overlaps[i]/width+rng.uniform(-1.6,1.6)
            if reasons[i][0]==reasons[anchor][0]:ranking[i]-=2
            if abs(i-anchor)<width*1.6:ranking[i]-=8
        priority=anchor
    # Keep two distinct highlights per common high-priority action before
    # comparing repeats against the best available medium-priority alternatives.
    # Keep manual marks and top-tier events outside the traffic grouping.
    # Different labels can describe the very same ride behind a vehicle.
    # Keep alternatives eligible for tight timelines and exact counts.
    traffic_leaders=[]
    traffic_candidates=[i for i in feasible if traffic_only(reasons[i]) and strength(i)<3]
    for i in sorted(traffic_candidates,key=lambda i:(i==priority,strength(i),ranking[i]),reverse=True):
        if any(abs(i-j)<180 for j in traffic_leaders):
            nearby_repeats.add(i)
            ranking[i]-=4
        else:
            traffic_leaders.append(i)
    representatives={}
    repeated=set()
    for i in sorted(feasible,key=lambda i:(i==priority,ranking[i]),reverse=True):
        if i in nearby_repeats:continue
        label='traffic' if traffic_only(reasons[i]) else reasons[i][0]
        if label not in representatives:
            representatives[label]=[i]
            ranking[i]+=8
        elif count>=3 and levels==DEFAULTS and strength(i)==2:
            leaders=representatives[label]
            if len(leaders)<2 and all(abs(i-j)>=width for j in leaders):
                leaders.append(i)
            elif all(abs(i-j)>=width for j in leaders):
                repeated.add(i)
    for i in repeated:
        ranking[i]-=12
    # One extra clip in a higher tier outweighs all lower-tier tie breakers.
    # Normalise secondary scores so history and random variation stay within a tier.
    scale=1+max((abs(ranking[i]) for i in feasible),default=0)
    for i in feasible:
        effective=0 if i in nearby_repeats else 1 if i in repeated else strength(i)
        ranking[i]=(count+1)**effective+ranking[i]/(scale*(4*count+1))
    if priority is not None:
        if levels['Velocidade']==3 and 'Velocidade' in reasons[priority]:
            # Keep competing centres far enough away for a full-length highlight
            # when possible. The exact count and history still take precedence.
            for i in feasible:
                gap=abs(i-priority)
                ranking[i]-=max(0,(maximum or length)-gap/2)/(60*(4*count+1))
                if gap<(maximum or length)+length and not marked.get(i+length):
                    ranking[i]-=(count+1)**3
        # Reserve one slot without changing the scores reported in projeto.json.
        ranking[priority]=(2*count+1)*(1+max(abs(q) for q in ranking if q!=float('-inf')))
    # Prefer peaks at least 45 seconds apart within a priority tier. The second
    # path allows adjacent clips when the requested count or priorities need it.
    extra=max(0,90-width)
    best=[0.]*(len(candidates)+width)
    trace=[]
    for k in range(count):
        nxt=[float('-inf')]*len(best)
        take=bytearray(len(candidates))
        for i,q in enumerate(ranking):
            v=best[i]+q
            step=1
            if k and extra:
                v-=.5/count
                if i>=extra and best[i-extra]+q>=v:
                    v=best[i-extra]+q
                    step=2
            if v>nxt[i+width-1]:
                take[i]=step
                nxt[i+width]=v
            else:nxt[i+width]=nxt[i+width-1]
        trace.append(take)
        best=nxt
    i=len(candidates)-1
    if best[-1]==float('-inf'):
        raise ValueError('Não há espaço para tantos vídeos inéditos. Reduz a quantidade ou a duração mínima, ou escolhe Variados.')
    selected=[]
    for take in reversed(trace):
        while not take[i]:i-=1
        selected.append(i)
        i-=width+(extra if take[i]==2 else 0)
    groups=[[(i/2,length,candidates[i])] for i in sorted(selected,key=lambda x:(x!=priority,-rank(reasons[x]),-candidates[x],x))]
    peaks=[dict(source_s=(i+length)/2,score=round(q,3),kmh=speed.get(i+length),reasons=reasons[i],priority=LEVELS[rank(reasons[i])],selected=i in selected,
                frequent_traffic=i in routine,nearby_traffic=i in nearby_repeats)
           for i,q in enumerate(candidates) if i in selected or
           (q> (candidates[i-1] if i else -1e9) and q==max(candidates[max(0,i-4):i+5]))]
    return groups,sorted(peaks,key=lambda x:(-rank(x['reasons']),-x['score']))

def adapt(groups,scores,speed,duration,lo,hi,blocked=(),labels=None):
    centers=sorted(t+lo/2 for [(t,_,_)] in groups)
    reserved={}
    top=max(speed.values(),default=0)
    threshold=sorted(scores)[int(len(scores)*.62)]
    for group in groups:
        t,_,q=group[0]
        c=t+lo/2
        k=centers.index(c)
        cap=int(min(hi,2*c,2*(duration-c)))
        # Give the first speed highlight the slack between adjacent clips.
        # Reserve at least the minimum duration for every remaining centre.
        for other in centers[max(0,k-1):k+2]:
            if other==c:continue
            gap=abs(other-c)
            if other in reserved:limit=2*gap-reserved[other]
            elif not reserved and top>=130 and speed.get(round(c*2))==top:limit=2*gap-lo
            else:limit=gap
            cap=min(cap,int(limit))
        for start,seconds,_ in blocked:
            if start>=c:cap=min(cap,int(2*(start-c)))
            elif start+seconds<=c:cap=min(cap,int(2*(c-start-seconds)))
        peak=speed.get(round(c*2))
        if peak is None:
            nearby=[speed[j] for j in range(round(2*c)-5,round(2*c)+6) if j in speed]
            if len(nearby)>=3:peak=sorted(nearby)[len(nearby)//2]
        length=lo
        # Track each side of the event separately. A gap in OCR isn't a slowdown.
        for sign in (-1,1):
            last=0
            quiet=0
            for step in range(1,cap+1):
                p=round(c*2)+sign*step
                window=scores[max(0,p//2-1):p//2+2]
                moving=sum(window)/len(window)>max(threshold,1)
                readings=[speed[j] for j in range(p-2,p+3) if j in speed]
                fast=peak and peak>=60 and any(v>=.83*peak for v in readings)
                if fast or moving:
                    last=step
                    quiet=0
                else:
                    quiet+=1
                gap=9 if peak and peak>=130 and not readings else 5
                if step>=lo and quiet>=gap:break
            if peak and peak>=130 and last<lo and not any(
                round(c*2)+sign*j in speed for j in range(lo-3,lo+4)):
                last=max(last,lo+4)
            if last:length=max(length,min(cap,last+3))
        if peak and peak>=130 and peak==top:
            # A missing LCD sequence at high speed can hide the entire exit.
            if any(not any(j in speed for j in range(p,p+8))
                   for p in range(round(2*c),round(2*c)+cap-7)):
                length=cap
        reasons=(labels or {}).get(c,[])
        if reasons and not any(r in MARKS+HINTS[:3]+('Velocidade','Desaceleração forte','Curvas seguidas') for r in reasons):
            # Extend a short burst only while adjacent samples still support it.
            active=0
            for sign in (-1,1):
                quiet=0
                for step in range(1,cap+1):
                    tick=round(c*2)+sign*step
                    velocity=[speed[j] for j in range(tick-2,tick+3) if j in speed]
                    motion=scores[min(len(scores)-1,max(0,tick//2))]
                    if motion>max(threshold*1.25,2) or (len(velocity)>=3 and max(velocity)-min(velocity)>=14):
                        active=max(active,step)
                        quiet=0
                    else:quiet+=1
                    if quiet>=4:break
            length=min(length,max(lo,active+4))
        reserved[c]=length
        group[0]=(c-length/2,length,q)
