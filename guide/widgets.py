import math
import time
import threading
from PyQt6 import sip
from PyQt6.QtCore import Qt, QTimer, QPoint, QPointF, QRectF, QRect, pyqtSignal, QObject
from PyQt6.QtGui import QPainter, QPen, QColor, QPixmap, QFont, QPalette, QGuiApplication
from PyQt6.QtWidgets import (QCheckBox,QWidget,QLabel,QPushButton,QHBoxLayout,QVBoxLayout,QApplication,QDialog,
                             QLineEdit,QPlainTextEdit,QComboBox,QListWidget,QListWidgetItem,QFrame)
from .providers import PROVIDERS, cli_status, installed
from .engine import GuideError, shareable, prompt, parse_answer, explain_prompt, parse_explanation

STYLE="""
QWidget {background:#1b1d21;color:#f1f1ee;font-family:".AppleSystemUIFont","PingFang SC";font-size:14px;}
QLabel {background:transparent;}
QLabel#hero {font-weight:650;font-size:22px;letter-spacing:-0.5px;}
QLabel#sub {font-size:13px;color:#b5b8c0;}
QLabel#caption {font-weight:600;font-size:11px;letter-spacing:1.0px;color:#b5b8c0;}
QLabel#accent {font-size:13px;color:#fac590;font-weight:600;}
QLabel#target {font-size:23px;font-weight:600;}
QPushButton, QComboBox {background:#303339;padding:8px 12px;border-radius:8px;color:#f5f4f0;font-size:13px;font-weight:550;min-height:18px;}
QPushButton:hover,QComboBox:hover{background:#41444b;}
QPushButton:pressed{background:#4f535a;}
QPushButton:disabled{background:#2b2d31;color:#777c83;}
QPushButton#primary{background:#ffc17d;color:#291b0c;padding:10px 14px;font-size:14px;font-weight:650;}
QPushButton#primary:hover{background:#ffd09d;}
QPushButton#primary:pressed{background:#eda85b;}
QPushButton#primary:disabled{background:#49392b;color:#bc946c;}
QPushButton#link {background:transparent;color:#c2c6cf;padding:4px 5px;font-size:13px;}
QPushButton#link:hover {color:#ffc889;background:#27292f;}
QLineEdit,QPlainTextEdit,QListWidget {padding:9px 10px;font-size:14px;background:#111316;border:1px solid #373a3f; border-radius:8px;selection-background-color:#87532e;selection-color:white;}
QLineEdit:focus,QPlainTextEdit:focus {border:1px solid #ebb36f;}
QComboBox QAbstractItemView{background:#292b30;color:white;selection-background-color:#4c4e54;}
QListWidget::item{padding:4px;}
QListWidget::item:selected{background:#46494d;}
QToolTip {color:white; background:#282b30;border:1px solid #555;padding:4px;}
"""

def label(text='',name='',wrap=False):
    l=QLabel(text)
    l.setTextFormat(Qt.TextFormat.PlainText)
    l.setObjectName(name)
    l.setWordWrap(wrap)
    return l
def button(text,slot,style=''):
    b=QPushButton(text)
    b.setAutoDefault(False)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    b.setObjectName(style)
    b.clicked.connect(slot)
    return b
def divider():
    d=QFrame()
    d.setFixedHeight(1)
    d.setStyleSheet('background:#393b42;')
    return d

class Dispatcher(QObject):
    ready=pyqtSignal(object,object,object)
    def __init__(self,parent):
        super().__init__(parent)
        self.ready.connect(self.deliver,Qt.ConnectionType.QueuedConnection)
    def deliver(self,cb,value,err):
        cb(value,err)
    def run(self,fn,cb):
        def job():
            try:
                result,err=fn(),None
            except GuideError as e:
                result,err=None,str(e)
            except Exception as e:
                result,err=None,'Couldn’t complete that step ('+type(e).__name__+'). Try again.'
            try:
                self.ready.emit(cb,result,err)
            except RuntimeError:
                pass
        threading.Thread(target=job,daemon=True).start()

class Connections(QDialog):
    def __init__(self,host):
        super().__init__(host)
        self.host=host
        self.setWindowTitle("Connections")
        self.setFixedWidth(395)
        self.setStyleSheet(STYLE)
        v=QVBoxLayout(self)
        v.setContentsMargins(21,20,21,20)
        v.setSpacing(13)
        v.addWidget(label('Connections','hero'))
        v.addWidget(label('Choose who helps match your request to the text. Screenshots stay on this Mac.','sub',True))
        self.options=QComboBox()
        for k,(name,_,_) in PROVIDERS.items():
            self.options.addItem(name,k)
        v.addWidget(self.options)
        self.description=label('','sub',True)
        v.addWidget(self.description)
        self.model=QComboBox()
        self.model.setEditable(True)
        self.model.lineEdit().setPlaceholderText('Model name')
        v.addWidget(self.model)
        self.key=QLineEdit()
        self.key.setEchoMode(QLineEdit.EchoMode.Password)
        self.key.setPlaceholderText("API key for this session")
        v.addWidget(self.key)
        self.task_ai=QCheckBox('Run multi-step AI tasks')
        self.task_ai.setChecked(host.task_ai)
        v.addWidget(self.task_ai)
        self.disclosure=label('For this session, send your task, app name and filtered button labels to this provider after each step. No screenshots. Avoid private windows.','sub',True)
        v.addWidget(self.disclosure)
        self.status=label('','accent',True)
        v.addWidget(self.status)
        v.addWidget(divider())
        row=QHBoxLayout()
        row.addWidget(button('Cancel',self.reject))
        self.save=button('Use connection',self.apply,'primary')
        row.addWidget(self.save)
        v.addLayout(row)
        self.options.setCurrentIndex(self.options.findData(host.service))
        self.options.currentIndexChanged.connect(self.refresh)
        self.refresh()
    def refresh(self):
        service=self.options.currentData()
        self.task_ai.setVisible(service not in ('offline','handoff'))
        self.disclosure.setVisible(service not in ('offline','handoff'))
        self.description.setText(PROVIDERS[service][2])
        self.model.clear()
        model,key=self.host.accounts.get(service,(PROVIDERS[service][1],''))
        self.model.setVisible(service in ['claude','gemini','ollama'])
        self.model.setEditText(model)
        self.key.setVisible(service in ['claude','gemini'])
        self.key.setText(key)
        self.status.setText('')
        if service in ('ollama','codex'):
            self.status.setText('Checking…')
            def done(info,err):
                if sip.isdeleted(self) or not self.isVisible() or self.options.currentData()!=service:
                    return
                if service=='ollama' and not err:
                    self.model.clear()
                    self.model.addItems(list(info))
                    if model in info:
                        self.model.setCurrentText(model)
                    self.status.setText('Available models: '+', '.join(info.values()) if info else 'No models installed.')
                else:
                    self.status.setText(err or info)
            self.host.jobs.run(installed if service=='ollama' else cli_status,done)
        self.adjustSize()
    def apply(self):
        k=self.options.currentData()
        m=self.model.currentText().strip()
        key=self.key.text().strip()
        if k in ('gemini','claude','ollama') and not m:
            self.status.setText('Choose a model.')
            return
        if k in ('gemini','claude') and not key:
            self.host.accounts.pop(k,None)
            self.status.setText("Key cleared. Enter one to use this connection.")
            return
        self.host.accounts[k]=(m,key)
        self.host.task_ai=self.task_ai.isChecked() and k not in ('offline','handoff')
        self.host.service=k
        self.accept()

class Review(QDialog):
    def __init__(self,host,goal,items):
        super().__init__(host)
        self.goal=goal
        self.data=items
        self.selected=[]
        self.setStyleSheet(STYLE)
        self.setWindowTitle('Review shared text')
        self.setFixedSize(436,515)
        v=QVBoxLayout(self)
        v.setContentsMargins(20,17,20,18)
        v.setSpacing(10)
        self.read_only=host.read_only
        self.manual=host.service=='handoff'
        name=PROVIDERS[host.service][0]
        v.addWidget(label('Review before copying' if self.manual else 'Send to '+name+'?','hero'))
        model=host.accounts.get(host.service,('',''))[0]
        prefix=('Model '+model+' · ') if model else ''
        v.addWidget(label(prefix+'Only your request and checked labels will be shared. Remove private text. No screenshot.','sub',True))
        v.addWidget(label(goal[:240],'accent',True))
        self.lst=QListWidget()
        safe=[it for it in items if shareable(it.text)][:120]
        self.data=safe
        for it in safe:
            li=QListWidgetItem(str(it.id)+'     '+it.text)
            li.setCheckState(Qt.CheckState.Checked)
            self.lst.addItem(li)
        v.addWidget(self.lst,1)
        row=QHBoxLayout()
        row.addWidget(button('Select all',lambda:self.select(True),'link'))
        row.addWidget(button('Clear',lambda:self.select(False),'link'))
        row.addStretch()
        v.addLayout(row)
        row=QHBoxLayout()
        row.addWidget(button('Cancel',self.reject))
        row.addWidget(button('Copy prompt' if self.manual else 'Send once',self.done_review,'primary'))
        v.addLayout(row)
    def select(self,checked):
        for i in range(self.lst.count()):
            self.lst.item(i).setCheckState(Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked)
    def done_review(self):
        self.selected=[it for i,it in enumerate(self.data) if self.lst.item(i).checkState()==Qt.CheckState.Checked]
        if not self.selected:
            self.lst.setToolTip("Check at least one label.")
            self.setWindowTitle("Choose at least one label")
            return
        if self.manual:
            QApplication.clipboard().setText((explain_prompt if self.read_only else prompt)(self.goal,self.selected))
        self.accept()

class Handoff(QDialog):
    def __init__(self,host,selected):
        super().__init__(host)
        self.selected=selected
        self.read_only=host.read_only
        self.setWindowTitle('Use another chat')
        self.setStyleSheet(STYLE)
        self.setFixedSize(393,305)
        v=QVBoxLayout(self)
        v.setContentsMargins(18,18,18,18)
        v.addWidget(label('Prompt copied','hero'))
        v.addWidget(label('Paste into your AI chat, then paste its JSON response below.','sub',True))
        self.entry=QPlainTextEdit()
        v.addWidget(self.entry)
        self.error=label('','accent',True)
        v.addWidget(self.error)
        row=QHBoxLayout()
        row.addWidget(button('Cancel',self.reject))
        row.addWidget(button('Show selection',self.check,'primary'))
        v.addLayout(row)
    def check(self):
        try:
            self.plan=parse_explanation(self.entry.toPlainText()) if self.read_only else parse_answer(self.entry.toPlainText(),self.selected)
            self.accept()
        except GuideError as e:
            self.error.setText(str(e))

class Pointer(QWidget):
    """A click-through live cat and an outline around the target rectangle."""
    def __init__(self,cat_path):
        super().__init__(None, Qt.WindowType.FramelessWindowHint|Qt.WindowType.Tool|
                        Qt.WindowType.WindowStaysOnTopHint|Qt.WindowType.WindowTransparentForInput|
                        Qt.WindowType.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_MacAlwaysShowToolWindow)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.cat=QPixmap(str(cat_path))
        self.timer=QTimer(self)
        self.timer.setInterval(16)
        self.timer.timeout.connect(self.animate)
        self.landing=None
        self.squash=0
        self.to=None
        self.position=None
        self.rect_target=QRectF()
    def stop(self):
        self.timer.stop()
        self.landing=None
        self.squash=0
        self.hide()
        self.position=None
        self.to=None
    def point(self,rect,origin):
        self.landing=None
        self.squash=0
        self.rect_target=QRectF(*rect).adjusted(-10,-6,10,6)
        center=self.rect_target.center()
        screen=QGuiApplication.screenAt(center.toPoint()) or QGuiApplication.primaryScreen()
        area=screen.availableGeometry()
        self.side=1 if self.rect_target.right()+108<area.right() else -1
        x=self.rect_target.right()+47 if self.side==1 else self.rect_target.left()-47
        self.to=QPointF(x,max(area.top()+52, min(area.bottom()-51,center.y()-19)))
        self.start=QPointF(self.position if self.position is not None else origin)
        if not area.contains(self.start.toPoint()):
            self.start=QPointF(self.to.x(),self.to.y()-55)
        self.t0=time.monotonic()
        self.time=max(.33,min(.64,(self.start-self.to).manhattanLength()/1200))
        self.position=self.start
        self.progress=0
        self.animate()
        self.show()
        self.raise_()
        self.timer.start()
    def jump(self,on_impact):
        # The only sprite is the original cat. Place its feet on the target.
        self.start=QPointF(self.position)
        self.to=self.rect_target.center()-QPointF(0,29)
        self.landing=on_impact
        self.time=.33
        self.t0=time.monotonic()
        self.timer.start()
        self.animate()
    def animate(self):
        t=min(1,(time.monotonic()-self.t0)/self.time)
        if self.landing:
            # Ballistic arc with a short gathering movement before takeoff.
            u=max(0,(t-.13)/.87)
            self.squash=.14*math.sin(math.pi*t/.13) if t<.13 else 0.
            self.position=self.start*(1-u)+self.to*u-QPointF(0,4*47*u*(1-u))
        else:
            u=1-(1-t)**3
            self.position=self.start*(1-u)+self.to*u+QPointF(0,-39*math.sin(t*math.pi))
        self.progress=t
        body=QRectF(self.position.x()-54,self.position.y()-55,108,110)
        bounds=body.united(self.rect_target.adjusted(-5,-5,5,5)) if t>.58 or self.landing else body
        self.setGeometry(bounds.toAlignedRect())
        if t>=1:
            self.timer.stop()
            if self.landing:
                fn=self.landing
                self.landing=None
                self.squash=.16
                self.repaint()
                fn()
        self.update()
    def paintEvent(self,event):
        p=QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing|QPainter.RenderHint.SmoothPixmapTransform)
        p.translate(-self.x(),-self.y())
        r=self.rect_target
        if self.progress>.58 or self.landing:
            p.setOpacity(1. if self.landing else min(1,(self.progress-.58)*3))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(QColor('#593318'),4))
            p.drawRoundedRect(r,8,8)
            p.setPen(QPen(QColor('#ffb453'),2.5))
            p.drawRoundedRect(r,8,8)
            p.setOpacity(1)
        pt=self.position
        p.translate(pt)
        p.rotate(-self.side*math.sin(self.progress*math.pi)*9)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(0,0,0,33))
        p.drawEllipse(QRectF(-26,29,52,8))
        p.translate(0,30)
        p.scale(1+self.squash*.67,1-self.squash)
        p.translate(0,-30)
        p.drawPixmap(QRectF(-45,-46,90,90),self.cat,QRectF(self.cat.rect()))
