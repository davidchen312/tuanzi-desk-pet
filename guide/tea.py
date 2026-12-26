"""An offline practice window. It never places an order or exposes its layout to the planner."""
import random
from PyQt6.QtCore import Qt, QRectF, QPointF, pyqtSignal, QPoint
from PyQt6.QtGui import QPainter, QColor, QPen, QPainterPath, QFont, QPolygonF
from PyQt6.QtWidgets import (QWidget, QLabel, QHBoxLayout, QVBoxLayout, QPushButton, QButtonGroup,
                             QFrame, QSizePolicy)
from .engine import GROUPS, equivalent, GuideError

def line():
    bar=QFrame()
    bar.setFixedHeight(1)
    bar.setStyleSheet('background:#dedbcf;')
    return bar

class Cup(QWidget):
    def __init__(self):
        super().__init__()
        self.flavor='珍珠奶茶'
        self.setFixedSize(124,112)
    def paintEvent(self,event):
        p=QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor('#ded8c5'))
        p.drawEllipse(QRectF(17,94,93,11))
        p.translate(61,55)
        p.rotate(9)
        p.setBrush(QColor('#2a5644'))
        p.drawRoundedRect(QRectF(7,-55,8,62),2,2)
        p.setPen(QPen(QColor('#264939'),2))
        p.setBrush(QColor('#fffcf1'))
        cup=QPolygonF([QPointF(-33,-31),QPointF(33,-31),QPointF(25,41),QPointF(-25,41)])
        p.drawPolygon(cup)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor({'珍珠奶茶':'#d6945d','茉莉绿茶':'#a3be78','柠檬红茶':'#e28839'}[self.flavor]))
        p.drawPolygon(QPolygonF([QPointF(-29,-20),QPointF(29,-20),QPointF(23,38),QPointF(-23,38)]))
        p.setBrush(QColor(255,255,255,105))
        for x,y in [(-23,-23),(-7,-17),(8,-22)]:
            p.drawRoundedRect(QRectF(x,y,14,12),3,3)
        p.setPen(QPen(QColor('#264939'),2))
        p.setBrush(QColor('#f8f3e4'))
        p.drawRoundedRect(QRectF(-36,-35,72,8),3,3)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor('#452f20'))
        if self.flavor=='珍珠奶茶':
            for x,y in [(-18,31),(-9,33),(0,32),(10,33),(18,31),(-14,23),(5,24),(15,22)]:
                p.drawEllipse(QPointF(x,y),4,4)
        if self.flavor=='柠檬红茶':
            p.setPen(QPen(QColor('#fcf6ca'),2))
            p.setBrush(QColor('#ffd359'))
            p.drawEllipse(QPointF(10,20),12,12)
        p.setBrush(QColor('#264939'))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QPointF(0,6),14,14)
        p.setFont(QFont('PingFang SC',15,600))
        p.setPen(QColor('#f9f3dd'))
        p.drawText(QRectF(-14,-8,28,28),Qt.AlignmentFlag.AlignCenter,'南')

class Tea(QWidget):
    picked=pyqtSignal(str)
    changed=pyqtSignal()
    dismissed=pyqtSignal()
    def __init__(self):
        super().__init__()
        self.setWindowTitle("南风茶铺   ·   Practice menu")
        self.setFixedSize(502,564)
        self.setStyleSheet("""
        QWidget { background:#f8f6ec; color:#244737; font-family:"PingFang SC"; }
        QPushButton { background:#fffef9; border:1px solid #d8d8c8; border-radius:9px;
            color:#213b30;font-weight:500;font-size:18px; padding:0 6px; }
        QPushButton:hover {background:#edeedf; border-color:#63876f;}
        QPushButton:checked { background:#20503b; color:white;border-color:#20503b;}
        QPushButton#mix {color:#21523d;background:transparent;font-size:13px;border-radius:6px;}
        QPushButton#mix:hover {background:#ebebde;}
        QLabel#small {color:#6c776b; font-size:13px; font-weight:500; }
        """)
        v=QVBoxLayout(self)
        v.setContentsMargins(26,15,26,21)
        v.setSpacing(0)
        head=QHBoxLayout()
        titles=QVBoxLayout()
        titles.setSpacing(4)
        titles.addStretch()
        eyebrow=QLabel('SHENZHEN    /    南 山')
        eyebrow.setStyleSheet('color:#986033; font:600 11px "Helvetica Neue"; letter-spacing:1px')
        titles.addWidget(eyebrow)
        title=QLabel('南风茶铺')
        title.setStyleSheet('font: 600 32px "Songti SC";')
        titles.addWidget(title)
        small=QLabel('今日茶单    ·    现点现做')
        small.setObjectName('small')
        titles.addWidget(small)
        titles.addStretch()
        head.addLayout(titles)
        head.addStretch()
        self.cup=Cup()
        head.addWidget(self.cup)
        v.addLayout(head)
        v.addSpacing(5)
        v.addWidget(line())
        self.groups=[]
        self.rows=[]
        self.selection={}
        for idx,(group,name) in enumerate(zip(GROUPS,['茶饮','杯型','甜度','冰量','取餐方式'])):
            v.addSpacing(9)
            title=QLabel(name)
            title.setObjectName('small')
            v.addWidget(title)
            v.addSpacing(4)
            row=QHBoxLayout()
            row.setSpacing(10)
            bg=QButtonGroup(self)
            for item in group:
                b=QPushButton(item[0])
                b.setFixedHeight(41)
                b.setSizePolicy(QSizePolicy.Policy.Expanding,QSizePolicy.Policy.Fixed)
                b.setCheckable(True)
                b.clicked.connect(lambda checked,i=idx,btn=b:self.select(i,btn.text()))
                row.addWidget(b)
                bg.addButton(b)
            v.addLayout(row)
            self.groups.append(bg)
            self.rows.append(row)
        v.addStretch()
        v.addWidget(line())
        v.addSpacing(11)
        tail=QHBoxLayout()
        self.summary=QLabel('体验菜单   ·   不会下单')
        self.summary.setObjectName('small')
        tail.addWidget(self.summary)
        tail.addStretch()
        self.mix=QPushButton('打乱  /  Shuffle')
        self.mix.setFixedSize(150,29)
        self.mix.setObjectName('mix')
        self.mix.clicked.connect(self.shuffle)
        tail.addWidget(self.mix)
        v.addLayout(tail)
    def closeEvent(self,event):
        self.dismissed.emit()
        event.accept()
    def select(self,i,text):
        self.selection[i]=text
        if i==0:
            self.cup.flavor=text
            self.cup.update()
        self.summary.setText('  ·  '.join(self.selection[k] for k in sorted(self.selection)))
        self.picked.emit(text)
    def clear_order(self):
        self.selection.clear()
        for bg in self.groups:
            bg.setExclusive(False)
            for b in bg.buttons():
                b.setChecked(False)
            bg.setExclusive(True)
        self.summary.setText('体验菜单   ·   不会下单')
        self.cup.flavor='珍珠奶茶'
        self.cup.update()
    def shuffle(self):
        self.changed.emit()
        self.clear_order()
        for row in self.rows:
            buttons=[row.takeAt(0).widget() for _ in range(row.count())]
            new=buttons[:]
            while new==buttons:
                random.shuffle(new)
            for b in new:
                row.addWidget(b)
        self.layout().activate()
    def controls(self):
        """Read live widget bounds on the GUI thread, including after a shuffle."""
        if not self.isVisible() or self.isMinimized():
            raise GuideError("Open the practice menu first.")
        self.layout().activate()
        labels=[]
        for group in self.groups:
            for b in group.buttons():
                if not b.isVisible() or not b.isEnabled():
                    continue
                center=b.mapTo(self,b.rect().center())
                w=min(b.width(),b.fontMetrics().horizontalAdvance(b.text())+6)
                h=min(b.height(),b.fontMetrics().height())
                labels.append(dict(text=b.text(),confidence=1.0,
                    box=[(center.x()-w/2)/self.width(), (center.y()-h/2)/self.height(),
                         w/self.width(),h/self.height()]))
        return {"labels":labels}
    def at(self,item):
        x,y=item.point((0,0,self.width(),self.height()))
        b=self.childAt(QPoint(round(x),round(y)))
        if not isinstance(b,QPushButton) or b is self.mix or not equivalent(b.text(),item.text):
            raise GuideError("The menu changed. Let’s read it again.")
        return b
