"""Run with the installed embedded interpreter, outside the source tree."""
from pathlib import Path
import shutil
import subprocess
import sys
import interface as ui
import components
import preview_gpu
from PySide6.QtCore import QTimer

root=Path(sys.executable).resolve().parent.parent
assert ui.ROOT.resolve()==root and ui.PACKAGED and not ui.DEV
assert (root/'runtime/MotoCUT.exe').is_file()
for tool in ('ffmpeg','ffprobe'):
    exe=Path(shutil.which(tool))
    assert exe.is_relative_to(root)
    subprocess.run([exe,'-version'],check=True,capture_output=True)
app=ui.QApplication([])
app.setStyleSheet(ui.STYLE)
window=ui.Window()
window.show()
assert not window.opts['traffic'] and not window.opts['ollama']
QTimer.singleShot(500,lambda:app.activeModalWidget().accept())
window.component_panel()
assert window.prefs['components_seen']
window.close()

# Exercise the exact optional package before the download URL is public.
from threading import Event
components.CV_URL=Path(sys.argv[1]).resolve().as_uri()
assert components.install('traffic',lambda progress:None,Event())
assert components.installed('traffic')
import cv2
assert 'Intel IPP:' not in cv2.getBuildInformation()
print('NanoDet inference passed with OpenCV',cv2.__version__,'without IPP')
