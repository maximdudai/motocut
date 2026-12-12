"""Fetch the optional OpenCV Zoo weights and verify before writing."""
import hashlib
from pathlib import Path
from urllib.request import urlopen

URL = ('https://media.githubusercontent.com/media/opencv/opencv_zoo/main/models/'
       'object_detection_nanodet/object_detection_nanodet_2022nov.onnx')
DIGEST = '4b82da9944b88577175ee23a459dce2e26e6e4be573def65b1055dc2d9720186'

def install():
    target = Path(__file__).with_name('traffic.onnx')
    if target.exists() and hashlib.sha256(target.read_bytes()).hexdigest() == DIGEST:
        return
    with urlopen(URL, timeout=90) as response:
        data = response.read(3_800_955)
    if hashlib.sha256(data).hexdigest() != DIGEST:
        raise ValueError('NanoDet checksum mismatch. No model was installed.')
    temp = target.with_suffix('.download')
    temp.write_bytes(data)
    temp.replace(target)

if __name__ == '__main__':
    install()
