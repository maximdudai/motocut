import ctypes
import os
from pathlib import Path


def configure_windows():
    if os.name != 'nt':
        return
    try:
        # System DPI awareness keeps Tk 8.6's layout stable.
        ctypes.windll.user32.SetProcessDPIAware()
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID('MotoCut.Desktop')
        for path in Path(__file__).parent.glob('Inter-*.ttf'):
            ctypes.windll.gdi32.AddFontResourceExW(str(path), 0x10, None)
    except OSError:
        pass


def work_area(window):
    if os.name == 'nt':
        from ctypes import wintypes
        area = wintypes.RECT()
        if ctypes.windll.user32.SystemParametersInfoW(48, 0, ctypes.byref(area), 0):
            return area.left, area.top, area.right-area.left, area.bottom-area.top
    return 0, 0, window.winfo_screenwidth(), window.winfo_screenheight()
