"""On-demand downloads for the two optional local analysers."""
import hashlib
import http.client
import json
from pathlib import Path
import shutil
import tempfile
import zipfile
from urllib.request import urlopen
import install_model
import vision

ROOT=Path(__file__).resolve().parent
PACKAGED=(ROOT/'runtime/python312._pth').exists()
CV_URL=('https://files.pythonhosted.org/packages/86/8a/69176a64335aed183529207ba8bc3d329c2999d852b4f3818027203f50e6/'
        'opencv_python_headless-4.11.0.86-cp37-abi3-win_amd64.whl')
CV_SHA='6c304df9caa7a6a5710b91709dd4786bf20a74d57672b3c31f7033cc638174ca'
CV_DIR=ROOT/'extras/no-ipp'
if PACKAGED:
    CV_META=json.loads((ROOT/'opencv-package.json').read_text(encoding='utf-8'))
    CV_URL=f"https://github.com/maximdudai/motocut/releases/download/{CV_META['tag']}/MotoCUT-OpenCV.zip"
    CV_SHA=CV_META['sha256']
TRAFFIC_SIZE=f"≈ {round(CV_META['size']/1e6+3.8)} MB" if PACKAGED else '≈ 45 MB'
AI_URL='https://github.com/ollama/ollama/releases/download/v0.40.22/ollama-windows-amd64.zip'
AI_SHA='8c07d3b7cdc20d8d5a5e129b44f2001e1bd55a06623c448ddcfa91673103f0a8'

def installed(key):
    if key=='traffic':
        if PACKAGED:
            marker=CV_DIR/'verified'
            return ((ROOT/'traffic.onnx').is_file() and (CV_DIR/'cv2.pyd').is_file()
                    and marker.is_file() and marker.read_bytes()==CV_SHA.encode())
        return (ROOT/'traffic.onnx').is_file() and (ROOT/'extras/cv2/cv2.pyd').is_file()
    manifest=vision.HOME/'models/manifests/registry.ollama.ai/library/qwen3-vl/4b'
    return (vision.HOME/'ollama.exe').is_file() and manifest.is_file()

def download(url,digest,target,report,cancel):
    checksum=hashlib.sha256()
    with urlopen(url,timeout=60) as response,target.open('wb') as out:
        total=int(response.headers.get('Content-Length',0))
        while chunk:=response.read(1024*1024):
            if cancel.is_set():raise InterruptedError
            out.write(chunk)
            checksum.update(chunk)
            report(('A transferir',out.tell(),total))
    if checksum.hexdigest()!=digest:
        raise ValueError('A verificação de integridade falhou. Repete a transferência.')

def unpack(archive,folder,cancel):
    with zipfile.ZipFile(archive) as z:
        for entry in z.infolist():
            if cancel.is_set():raise InterruptedError
            name=Path(entry.filename)
            if name.anchor or '..' in name.parts:raise ValueError('Pacote inválido.')
            z.extract(entry,folder)

def pull(report,cancel):
    vision.server()
    client=http.client.HTTPConnection('127.0.0.1',vision.PORT,timeout=120)
    try:
        client.request('POST','/api/pull',json.dumps({'model':vision.MODEL,'stream':True}),
                       {'Content-Type':'application/json'})
        response=client.getresponse()
        if response.status==200:
            for line in response:
                if cancel.is_set():raise InterruptedError
                data=json.loads(line)
                if data.get('status')=='success':
                    vision.ready()
                    return
                report(('A instalar o modelo',data.get('completed',0),data.get('total',0)))
        raise ValueError('O modelo não ficou instalado. Verifica a ligação e tenta novamente.')
    finally:client.close()

def install(key,report,cancel):
    traffic=key=='traffic'
    home=ROOT/'extras' if traffic else vision.HOME
    if shutil.disk_usage(home.parent).free < (300_000_000 if traffic else 10_000_000_000):
        raise ValueError('Espaço insuficiente. Liberta espaço no disco para continuar.')
    try:
        with tempfile.TemporaryDirectory(dir=home.parent) as tmp:
            archive=Path(tmp)/'download.zip'
            stage=Path(tmp)/'package'
            if traffic:
                if PACKAGED:
                    download(CV_URL,CV_SHA,archive,report,cancel)
                    report(('A verificar o OpenCV sem IPP',0,0))
                    unpack(archive,stage,cancel)
                    if hashlib.sha256((stage/'cv2.pyd').read_bytes()).hexdigest()!=CV_META['binary']:
                        raise ValueError('O módulo OpenCV não corresponde à versão esperada.')
                    CV_DIR.mkdir(parents=True,exist_ok=True)
                    shutil.copytree(stage/'licenses',CV_DIR/'licenses',dirs_exist_ok=True)
                    (stage/'BUILD.txt').replace(CV_DIR/'BUILD.txt')
                    (stage/'cv2.pyd').replace(CV_DIR/'cv2.pyd')
                elif not (home/'cv2/cv2.pyd').is_file():
                    download(CV_URL,CV_SHA,archive,report,cancel)
                    report(('A preparar o OpenCV',0,0))
                    unpack(archive,stage,cancel)
                    home.mkdir(exist_ok=True)
                    for item in stage.iterdir():
                        if not (home/item.name).exists():item.rename(home/item.name)
                report(('A verificar o NanoDet',0,0))
                install_model.install()
                from traffic import detector
                detect=detector()
                if PACKAGED:
                    detect(bytes(416*416*3))
                    (CV_DIR/'verified').write_bytes(CV_SHA.encode())
            elif not (home/'ollama.exe').is_file():
                download(AI_URL,AI_SHA,archive,report,cancel)
                report(('A preparar o Ollama',0,0))
                unpack(archive,stage,cancel)
                if not (stage/'ollama.exe').is_file():raise ValueError('Pacote do Ollama inválido.')
                if home.exists() and any(home.iterdir()):
                    raise ValueError('A pasta OllamaLocal já contém ficheiros. Verifica a instalação anterior.')
                if home.exists():home.rmdir()
                stage.rename(home)
        if not traffic:
            if cancel.is_set():raise InterruptedError
            with vision.LOCK:pull(report,cancel)
            if not installed('ollama'):
                raise ValueError('Fecha outras instâncias do Ollama da MotoCUT e repete a instalação.')
        return True
    except InterruptedError:return False
    except (OSError,http.client.HTTPException,ImportError,zipfile.BadZipFile) as exc:
        raise ValueError('Não foi possível instalar. Verifica a ligação, o espaço e as permissões.') from exc
