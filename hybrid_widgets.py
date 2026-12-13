"""Shared widgets, colours and local background jobs for the desktop shell."""
from pathlib import Path
import logging
from PySide6.QtCore import Qt, QObject, Signal, QRunnable, QThreadPool, QSize, QTimer, QRectF, QPropertyAnimation
from PySide6.QtGui import QIcon, QPixmap, QColor, QPainter, QPainterPath, QPen
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (QWidget, QFrame, QHBoxLayout, QVBoxLayout, QLabel,
    QPushButton, QComboBox, QSpinBox, QScrollArea, QDialog)

ROOT=Path(__file__).resolve().parent
MINT='#76efc4'
MUTED='#becad4'
STYLE="""
QWidget {color:#f5f7fa; font-family:Inter; font-size:14px; background:transparent}
QWidget#root,QDialog{background:#0e1114}
QFrame#card,QFrame#sheet{background:#191e23;border-radius:18px}
QFrame#local{background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 #203a34,stop:1 #19272a);border-radius:14px}
QFrame#line{background:#30363d}
QPushButton, QComboBox, QSpinBox, QDoubleSpinBox, QLineEdit {
 background:#272e35;border:1px solid transparent;border-radius:11px;
 padding:7px 10px; min-height:20px; font-size:13px;font-weight:600}
QPushButton:hover,QComboBox:hover,QSpinBox:hover,QDoubleSpinBox:hover{background:#36424c}
QPushButton:pressed{background:#122e28}
QPushButton#flat{background:transparent;text-align:left}
QPushButton#flat:hover{background:#2b363c}
QPushButton#plain{background:transparent;padding:4px 7px}
QPushButton#plain:hover{background:#34424a}
QPushButton#green{background:#76efc4;color:#09221a;font-size:15px;font-weight:700;border-radius:13px}
QPushButton#green:hover{background:#9df9d9}
QPushButton#green:pressed{background:#49bc97}
QPushButton:checked,QPushButton#flat:checked{background:#183c34;color:#76efc4;border-color:#28594e}
QPushButton:disabled,QPushButton#green:disabled,QSpinBox:disabled,QComboBox:disabled{background:#222a30;color:#87939e}
QPushButton:focus,QComboBox:focus,QSpinBox:focus,QDoubleSpinBox:focus,QLineEdit:focus{border:1px solid #76efc4}
QComboBox::drop-down{border:none;width:24px;subcontrol-origin:padding;subcontrol-position:center right}
QComboBox QAbstractItemView{background:#242d34;selection-background-color:#28594e;selection-color:white;outline:none}
QScrollArea{border:0} QScrollBar:vertical{background:transparent;width:7px}
QScrollBar::handle:vertical{background:#455661;border-radius:3px;min-height:24px}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical{height:0}
QScrollBar::add-page:vertical,QScrollBar::sub-page:vertical{background:none}
QToolTip{background:#22303a;color:white;padding:7px;border:1px solid #435260;border-radius:6px}
QProgressBar{border:0;background:#34424c;border-radius:4px;height:8px}
QProgressBar::chunk{background:#76efc4;border-radius:4px}
QTextBrowser{background:#151c22;border:0;border-radius:12px;padding:12px}
QCheckBox{spacing:10px;padding:8px;font-weight:bold}
QCheckBox::indicator{width:24px;height:18px;border:2px solid #4f626e;border-radius:8px;background:#232f39}
QCheckBox::indicator:checked{background:#76efc4;border:2px solid #76efc4}
QSlider::groove:horizontal{height:5px;border-radius:2px;background:#38444b}
QSlider::sub-page:horizontal{background:#76efc4;border-radius:2px}
QSlider::handle:horizontal{width:15px;margin:-5px 0;background:#76efc4;border-radius:7px}
"""
PATHS={
'logo':'M2 19L8 5H11L5 19Z M8 19L14 5H17L11 19Z M14 19L20 5H23L17 19Z',
'film':'M3 4H21V20H3Z M7 4V20M17 4V20M3 9H7M3 15H7M17 9H21M17 15H21',
'folder':'M3 19V5H10L12 8H21V19Z','arrow':'M3 12H21M14 5L21 12L14 19',
'flag':'M5 21V4Q9 1 13 4T21 4V14Q17 17 13 14T5 14',
'stack':'M12 3L22 8 12 13 2 8Z M2 12L12 17 22 12 M2 16L12 21 22 16',
'cam':'M3 6H15V18H3Z M15 10L21 6V18L15 14',
'sliders':'M3 6H9M13 6H21M3 12H15M19 12H21M3 18H5M9 18H21 M9 4V8M15 10V14M9 16V20',
'help':'M21 12A9 9 0 1 1 3 12A9 9 0 1 1 21 12M9 9C9 5 17 6 14 10L12 12V13M12 16V16.3',
'play':'M7 4L20 12 7 20Z','pause':'M8 5V19M16 5V19',
'rew':'M6 5V19M19 5L9 12L19 19Z','forward':'M18 5V19M5 5L15 12L5 19Z',
'sound':'M3 9H7L12 5V19L7 15H3Z M16 9Q19 12 16 15M19 6Q25 12 19 18',
'mute':'M3 9H7L12 5V19L7 15H3Z M16 9L22 15M16 15L22 9',
'refresh':'M4 5V10H9 M4 10A9 9 0 1 1 4 16','close':'M6 6L18 18M6 18L18 6',
'right':'M9 5L16 12L9 19','down':'M5 9L12 16L19 9'}
def icon(name,color='#e7eef4'):
    path=PATHS[name]
    fill=color if name in ('play','logo') else 'none'
    svg=f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><path d="{path}" fill="{fill}" stroke="{color}" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/></svg>'
    pix=QPixmap(56,56)
    pix.fill(Qt.transparent)
    paint=QPainter(pix)
    QSvgRenderer(svg.encode()).render(paint)
    paint.end()
    return QIcon(pix)

def box(vertical=True,pad=0,gap=10,style=''):
    w=QFrame()
    w.setObjectName(style)
    layout=(QVBoxLayout if vertical else QHBoxLayout)(w)
    layout.setContentsMargins(pad,pad,pad,pad)
    layout.setSpacing(gap)
    return w

def add(parent,*children):
    for item in children:
        if item is None:parent.layout().addStretch()
        elif isinstance(item,tuple):parent.layout().addWidget(*item)
        else:parent.layout().addWidget(item)
    return parent

def row(*items,gap=9):
    return add(box(False,gap=gap),*items)

def label(text,size=14,color='#f5f7fa',bold=False,wrap=False):
    w=QLabel(text)
    w.setTextFormat(Qt.PlainText)
    w.setWordWrap(wrap)
    small=size<=13 and not bold
    family='font-family:"Segoe UI";' if small else ''
    weight=600 if small else (700 if bold else 400)
    w.setStyleSheet(f'{family}color:{color};font-size:{max(12,size)}px;font-weight:{weight}')
    if small:
        font=w.font()
        font.setStyleStrategy(font.StyleStrategy.PreferAntialias | font.StyleStrategy.NoSubpixelAntialias)
        w.setFont(font)
    return w

def button(text,fn,name='',kind='',tip=''):
    b=QPushButton(text)
    b.setObjectName(kind)
    b.setAutoDefault(False)
    b.setCursor(Qt.PointingHandCursor)
    if name:
        b.setIcon(icon(name,'#09221a' if kind=='green' else '#e4ecf1'))
        b.setIconSize(QSize(19,19))
    if tip:b.setToolTip(tip)
    b.setAccessibleName(text or tip)
    b.clicked.connect(lambda checked=False:fn())
    return b

def combo(items,value):
    c=QComboBox()
    c.addItems(items)
    c.setCurrentText(value)
    return c

def number(low,high,value):
    w=QSpinBox()
    w.setButtonSymbols(QSpinBox.NoButtons)
    w.setRange(low,high)
    w.setValue(value)
    w.setAlignment(Qt.AlignCenter)
    return w

def scroll(w):
    s=QScrollArea()
    s.setWidgetResizable(True)
    s.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    s.setWidget(w)
    return s

def clear(panel):
    while panel.layout().count():
        w=panel.layout().takeAt(0).widget()
        if w:w.hide();w.deleteLater()

def motion_enabled():
    import ctypes
    animations=ctypes.c_int(1)
    if hasattr(ctypes,'windll'):
        ctypes.windll.user32.SystemParametersInfoW(0x1042,0,ctypes.byref(animations),0)
    return bool(animations.value)

def sheet(owner,title,width=550,height=490):
    class Sheet(QDialog):
        installing=False
        def reject(self):
            if not self.installing:super().reject()
        def accept(self):
            if not self.installing:super().accept()
    d=Sheet(owner)
    d.setWindowFlags(Qt.Dialog|Qt.FramelessWindowHint)
    d.setAttribute(Qt.WA_TranslucentBackground)
    d.setWindowTitle(title)
    d.resize(min(width,owner.width()-30),min(height,owner.height()-24))
    lay=QVBoxLayout(d)
    lay.setContentsMargins(0,0,0,0)
    frame=box(pad=22,gap=16,style='sheet')
    frame.setStyleSheet('QFrame#sheet{border:1px solid #44515d;background:#191e23;border-radius:20px}')
    lay.addWidget(frame)
    body=box(gap=13)
    foot=row(None)
    add(frame,row(label(title,21,bold=True),None,button('',d.reject,'close',tip='Fechar')),(scroll(body),1),foot)
    body.layout().setAlignment(Qt.AlignTop)
    if motion_enabled():
        d.fade=QPropertyAnimation(d,b'windowOpacity',d)
        d.fade.setDuration(145)
        d.fade.setStartValue(.45)
        d.fade.setEndValue(1.0)
        QTimer.singleShot(0,d.fade.start)
    d.finished.connect(lambda:QTimer.singleShot(0,d.deleteLater))
    return d,body,foot

def stamp(seconds):
    m,s=divmod(max(0,int(seconds)),60)
    return f'{m//60}:{m%60:02}:{s:02}' if m>=60 else f'{m:02}:{s:02}'

class Dispatcher(QObject):
    deliver=Signal(object,object)
    def __init__(self):
        super().__init__()
        self.deliver.connect(self.invoke,Qt.QueuedConnection)
    def invoke(self,callback,value):
        callback(value)

_dispatch=None

def _deliver(callback,value):
    from shiboken6 import isValid
    if callback and isValid(_dispatch):
        try:_dispatch.deliver.emit(callback,value)
        except RuntimeError:
            if isValid(_dispatch):raise

class Job(QRunnable):
    def __init__(self,task,done,failed,progress):
        super().__init__()
        self.task,self.done,self.failed,self.progress=task,done,failed,progress
    def report(self,value):
        if self.progress:_deliver(self.progress,value)
    def run(self):
        try:result=self.task(self.report)
        except Exception as exc:
            logging.exception('Falha na tarefa local')
            if self.failed:_deliver(self.failed,str(exc))
        else:_deliver(self.done,result)

def submit(task,done,failed=None,progress=None,pool=None):
    global _dispatch
    if _dispatch is None:_dispatch=Dispatcher()
    (pool or QThreadPool.globalInstance()).start(Job(task,done,failed,progress))
