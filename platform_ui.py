import ctypes
import os
from pathlib import Path


def configure_windows():
    if os.name != 'nt':
        return
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID('MotoCut.Desktop')
    except OSError:
        pass


def taskbar_identity(window, title):
    """Tell Explorer how to label, relaunch and pin this Tk window."""
    if os.name != 'nt':
        return
    from ctypes import wintypes as wt
    import logging, subprocess, sys, uuid
    class PropertyKey(ctypes.Structure):
        _fields_ = [('fmtid', ctypes.c_byte * 16), ('pid', wt.DWORD)]
    class PropVariant(ctypes.Structure):
        _fields_ = [('vt', wt.USHORT), ('reserved', wt.USHORT * 3),
                    ('value', wt.LPCWSTR), ('padding', ctypes.c_void_p)]
    store = ctypes.c_void_p()
    try:
        hwnd = int(window.winId())
        iid = uuid.UUID('886d8eeb-8cf2-4446-8d02-cdba1dbdcf99').bytes_le
        shell = ctypes.OleDLL('shell32')
        shell.SHGetPropertyStoreForWindow(wt.HWND(hwnd), iid, ctypes.byref(store))
        table = ctypes.cast(store, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
        release = ctypes.WINFUNCTYPE(wt.ULONG, ctypes.c_void_p)(table[2])
        set_value = ctypes.WINFUNCTYPE(ctypes.HRESULT, ctypes.c_void_p,
            ctypes.POINTER(PropertyKey), ctypes.POINTER(PropVariant))(table[6])
        root = Path(__file__).resolve().parent
        fmt = (ctypes.c_byte * 16).from_buffer_copy(uuid.UUID('9f4c2855-9f79-4b39-a8d0-e1d42de1d5f3').bytes_le)
        try:
            # Set the relaunch properties before AppUserModel.ID.
            for pid, text in [(2, subprocess.list2cmdline([sys.executable, str(root/'MotoCut.pyw')])),
                              (3, str(root/'MotoCut.ico')+',0'), (4, title), (5, 'MotoCut.Desktop')]:
                set_value(store, ctypes.byref(PropertyKey(fmt, pid)),
                          ctypes.byref(PropVariant(vt=31, value=text)))
        finally:
            release(store)
    except OSError:
        logging.warning('Taskbar properties unavailable', exc_info=True)
