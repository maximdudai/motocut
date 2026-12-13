"""Read-only local export discovery."""
import json
from pathlib import Path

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
