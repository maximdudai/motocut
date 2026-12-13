"""Create the optional Windows component and trusted manifest for this release."""
import hashlib
import json
from pathlib import Path
import sys
import zipfile

src,build=map(Path,sys.argv[1:3])
binary=build/'lib/python3/cv2.cp312-win_amd64.pyd'
assert 'WITH_IPP:BOOL=OFF' in (build/'CMakeCache.txt').read_text(encoding='utf-8')
data=binary.read_bytes()
if any(token in data.lower() for token in (b'intel ipp',b'ippicv',b'ippiw',b'ippcore')):
    raise ValueError('Unexpected IPP references')
dist=Path('.build/dist')
dist.mkdir(exist_ok=True,parents=True)
package=dist/'MotoCUT-OpenCV.zip'
with zipfile.ZipFile(package,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
    z.write(binary,'cv2.pyd')
    for file in ('LICENSE','COPYRIGHT','3rdparty/protobuf/LICENSE','3rdparty/zlib/LICENSE'):
        z.write(src/file,'licenses/'+file)
    z.writestr('BUILD.txt','OpenCV 4.11.0, Windows x64, CPython 3.12. Built without Intel IPP.\n'
               'https://github.com/opencv/opencv/tree/4.11.0\n'
               'Build recipe in benchmarks/build-no-ipp.ps1 in the MotoCUT source release.\n')
manifest=dict(sha256=hashlib.sha256(package.read_bytes()).hexdigest(),
              binary=hashlib.sha256(data).hexdigest(),size=package.stat().st_size,
              tag=sys.argv[3])
Path('.build/opencv-package.json').write_text(json.dumps(manifest),encoding='utf-8')
print(manifest)
