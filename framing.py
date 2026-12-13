import math

ZOOM_LEVELS=tuple(range(0,31,5))

def fov(zoom,base=(89,120)):
    return [round(math.degrees(2*math.atan(math.tan(math.radians(v/2))/(1+zoom/100))),5) for v in base]

def montage(length,preference,speed=False,incident=False,road_first=False):
    if preference=='Só estrada' or length<8 or incident:return [(0,length,False)]
    # Only use rider footage outside the central action. Allow for transition tails.
    pad=3 if speed else 2
    edge=length//2-pad
    if edge<2:return [(0,length,False)]
    target=round(length*{'Estrada':.20,'Equilibrado':.45,'Condutor':.68}[preference])
    first=min(edge,max(2,target if speed or target<6 else (target+1)//2))
    last=0 if speed else min(edge,target-first)
    if last<2:last=0
    if road_first:
        if speed:
            first=min(first,edge-2)
            if first<2:return [(0,length,False)]
        else:
            last=min(edge,max(2,target))
            first=min(edge-2,target-last)
            if first<2:first=0
    start=2 if first and edge-first>=2 else 0
    spans=[(0,start,False),(start,start+first,True),(start+first,length-last,False),(length-last,length,True)]
    return [span for span in spans if span[1]>span[0]]

def path(a,b,n):
    start=180 if a['view']=='condutor' else 0
    end=180 if b['view']=='condutor' else 0
    for i in range(n):
        u=(i+1)/(n+1)
        u=u*u*(3-2*u)
        yield start+(end-start)*u,-a['pitch']*(1-u)-b['pitch']*u

def spin(front,flip,a,b,n,zoom=0):
    rear='hflip,vflip,' if flip else ''
    commands=[]
    for i,(yaw,pitch) in enumerate(path(a,b,n)):
        weight=1-yaw/180
        road=a if a['view']=='estrada' else b
        h,v=fov(zoom*weight)
        yaw+=road.get('yaw',0)*weight
        roll=road.get('roll',0)*weight
        commands.append(f'{max(0,(i-.5)/30):.7f} v360 yaw {yaw:.5f},v360 roll {roll:.5f},v360 pitch {pitch:.5f},v360 h_fov {h},v360 v_fov {v}')
    # FFmpeg dfisheye maps yaw 0 to the right half. Use absolute transforms.
    return (f'[0:v:{front}]scale=1440:1440[a];[0:v:{1-front}]{rear}scale=1440:1440[b];'
            "[b][a]hstack,fps=30,setpts=PTS-STARTPTS,sendcmd=c='"+';'.join(commands)+
            "',v360=input=dfisheye:reset_rot=1:rorder=ypr:ih_fov=190:iv_fov=190:output=flat:w=1080:h=1920:h_fov=89:v_fov=120,setsar=1,format=yuv420p,setpts=N[out]")


def early_start(start,length,windows,blocked,duration):
    # Move the source window, never reorder or repeat frames. Keep the original
    # window if the new ending would touch another selection or history.
    shift=length/2-3
    if shift<=0 or start+length+shift>duration:return start
    for t,l,_ in [*windows,*blocked]:
        if start+length<=t<start+length+shift:return start
    return start+shift
