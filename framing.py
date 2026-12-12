def path(a,b,n):
    start=180 if a['view']=='condutor' else 0
    end=180 if b['view']=='condutor' else 0
    for i in range(n):
        u=(i+1)/(n+1)
        u=u*u*(3-2*u)
        yield start+(end-start)*u,-a['pitch']*(1-u)-b['pitch']*u

def spin(front,flip,a,b,n):
    rear='hflip,vflip,' if flip else ''
    commands=[]
    for i,(yaw,pitch) in enumerate(path(a,b,n)):
        commands.append(f'{max(0,(i-.5)/30):.7f} v360 yaw {yaw:.5f},v360 pitch {pitch:.5f}')
    # FFmpeg dfisheye maps yaw 0 to the right half. Use absolute transforms.
    return (f'[0:v:{front}]scale=1440:1440[a];[0:v:{1-front}]{rear}scale=1440:1440[b];'
            "[b][a]hstack,fps=30,setpts=PTS-STARTPTS,sendcmd=c='"+';'.join(commands)+
            "',v360=input=dfisheye:reset_rot=1:rorder=ypr:ih_fov=190:iv_fov=190:output=flat:w=1080:h=1920:h_fov=89:v_fov=120,setsar=1,format=yuv420p,setpts=N[out]")
