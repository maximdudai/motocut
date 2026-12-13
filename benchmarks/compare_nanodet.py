"""Local comparison. Pass folders containing the reference and candidate cv2,
followed by raw 416x416 bgr24 streams at 2 fps from traffic.scan's filter.
Run from the repository root with Python 3.12. Example:
python benchmarks/compare_nanodet.py .build/results extras .build/opencv-no-ipp/lib/python3 input.bgr

Use 'disable-ipp' as the candidate for the runtime toggle control only.
This is not equivalent to loading the compiled candidate. Each run uses a
new process. Results include timings, final detections and traffic events.
"""
import hashlib
import json
import math
from pathlib import Path
import statistics
import subprocess
import sys
import time

SIZE=416*416*3

def run(module, stride, inputs, reference):
    disable=module.name=='disable-ipp'
    if disable:module=Path(reference)
    sys.path[:0]=[str(module.resolve()),str(Path.cwd()/'extras'),str(Path.cwd())]
    import cv2
    import numpy as np
    import traffic, install_model
    assert Path(cv2.__file__).resolve().is_relative_to(module.resolve()),cv2.__file__
    if disable:cv2.ipp.setUseIPP(False)
    model=Path(traffic.__file__).with_name('traffic.onnx')
    assert hashlib.sha256(model.read_bytes()).hexdigest()==install_model.DIGEST
    detect=traffic.detector()
    assert cv2.getNumThreads()==3 and cv2.__version__=='4.11.0'
    info=cv2.getBuildInformation()
    ipp='Intel IPP:' in info and cv2.ipp.useIPP()
    if disable:assert not cv2.ipp.useIPP()
    assert np.__version__=='2.2.6'
    print(cv2.__version__,np.__version__,'IPP',ipp,'step',stride,flush=True)
    results=[]
    for src in inputs:
        assert src.stat().st_size>=SIZE and src.stat().st_size%SIZE==0
        data=np.memmap(src,dtype='uint8',mode='r').reshape(-1,SIZE)
        for frame in data[:12]:detect(frame.tobytes())
        durations=[]
        boxes=[]
        events={}
        tracks=[]
        for index in range(0,len(data),stride):
            frame=data[index].tobytes()
            start=time.perf_counter_ns()
            hits=detect(frame)
            durations.append((time.perf_counter_ns()-start)/1e6)
            if stride==1:
                tracks,found=traffic.follow(tracks,hits)
                if found:events[index]=found
                boxes.append(hits)
        if 'Intel IPP:' in info:assert cv2.ipp.useIPP()==ipp
        print(len(durations),round(sum(durations)/1000,3),'s',
              (sum(map(len,boxes)),len(events)) if stride==1 else 'timing only',flush=True)
        results.append(dict(ms=durations,boxes=boxes,events=events))
    return dict(ipp=ipp,opencv=cv2.__version__,numpy=np.__version__,mode='runtime-off' if disable else 'normal',results=results)

def compare(out,ref,candidate,inputs,step):
    out.mkdir(exist_ok=False,parents=True)
    for n,(folder,stride) in enumerate([(ref,1),(candidate,1),(candidate,step),(ref,step)]):
        target=out/f'run{n}.json'
        subprocess.run([sys.executable,'-B',__file__,'worker',target,folder,str(stride),ref,*inputs],check=True)
    a,b,c,d=[json.loads((out/f'run{i}.json').read_text()) for i in range(4)]
    print('comparison:', 'runtime switch' if candidate=='disable-ipp' else 'separate modules')
    assert a['ipp'] and d['ipp'] and not (b['ipp'] or c['ipp'])
    for item in (a,b,c,d):
        ms=[v for r in item['results'] for v in r['ms']]
        print(len(ms), 'total s, median ms, p95 ms, fps',
              [round(v,3) for v in (sum(ms)/1000,statistics.median(ms),(statistics.quantiles(ms,n=100)[94] if len(ms)>1 else ms[0]),1000/statistics.mean(ms))])
    for x,y in zip(a['results'],b['results'],strict=True):
        pairs=list(zip(x['boxes'],y['boxes'],strict=True))
        matched=[(i,j) for i,j in pairs if [k[0] for k in i]==[k[0] for k in j]]
        detections=[(l,r) for i,j in matched for l,r in zip(i,j,strict=True)]
        print('class-aligned frames only: detections, max centre shift px, max width delta px',
              len(detections),max((math.dist(l[1:3],r[1:3]) for l,r in detections),default=0),
              max((abs(l[3]-r[3]) for l,r in detections),default=0))
        print('frames, identical, same class lists, differing event ticks',len(pairs),
              sum(i==j for i,j in pairs),
              sum([k[0] for k in i]==[k[0] for k in j] for i,j in pairs),
              sum(x['events'].get(k)!=y['events'].get(k) for k in x['events'].keys()|y['events'].keys()))

if __name__=='__main__':
    if sys.argv[1]=='worker':
        target,module,stride,reference,*inputs=sys.argv[2:]
        result=run(Path(module),int(stride),list(map(Path,inputs)),reference)
        Path(target).write_text(json.dumps(result,default=float))
    else:
        out,ref,candidate,*inputs=sys.argv[1:]
        assert inputs
        compare(Path(out),ref,candidate,inputs,6)
