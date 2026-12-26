"""Tuanzi Guide. Direct exact commands and reviewed suggestions."""
from pathlib import Path
import sys, time, math, subprocess
from . import commands, tasks
from .runner import Run
import threading
from PyQt6.QtCore import Qt,QRectF,QPoint,QPointF,QTimer,QEvent,QUrl
from PyQt6.QtGui import QPixmap,QGuiApplication,QShortcut,QKeySequence,QDesktopServices
from PyQt6.QtWidgets import (QApplication,QWidget,QVBoxLayout,QHBoxLayout,QComboBox,QDialog,
                             QLineEdit,QPlainTextEdit,QStackedWidget,QCheckBox,QMessageBox,QSizePolicy)
from .engine import (norm,GuideError,labels,native,offline,pressable,prompt,parse_answer,recheck,
                     equivalent,SENSITIVE,describe_local,explain_prompt,parse_explanation)
from .tea import Tea
from .widgets import (STYLE,Dispatcher,Pointer,Connections,Review,Handoff,divider,label,button)
from .providers import PROVIDERS,generate

ASSETS=(Path(sys._MEIPASS) if getattr(sys,'frozen',False) else Path(__file__).resolve().parents[1])/'assets'
EXAMPLE='Milk tea, no sugar, less ice'
class WindowPicker(QDialog):
    def __init__(self,parent):
        super().__init__(parent)
        self.setWindowTitle('Choose a window')
        self.setStyleSheet(STYLE)
        self.setFixedWidth(425)
        v=QVBoxLayout(self)
        v.setSpacing(14)
        v.setContentsMargins(22,18,22,18)
        v.addWidget(label('One window at a time','hero'))
        v.addWidget(label('Accessibility finds named buttons and lets you approve one click. Screen Recording adds text recognition. Avoid private windows.','sub',True))
        self.windows=QComboBox()
        v.addWidget(self.windows)
        self.access={}
        for key,title in [('control','Accessibility · 辅助功能'),('screen','Screen Recording · 屏幕录制')]:
            row=QHBoxLayout()
            status=label(title,'sub')
            row.addWidget(status,1)
            enable=button('Allow',lambda checked=False,k=key:self.allow(k))
            settings=button('Settings',lambda checked=False,k=key:self.settings(k),'link')
            row.addWidget(enable)
            row.addWidget(settings)
            self.access[key]=(status,title,enable,settings)
            v.addLayout(row)
        self.tip=label('','sub',True)
        v.addWidget(self.tip)
        row=QHBoxLayout()
        row.addWidget(button('Refresh',self.refresh))
        row.addWidget(button('Cancel',self.reject))
        self.use=button('Use window',self.accept,'primary')
        row.addWidget(self.use)
        v.addLayout(row)
        self.refresh()
    def event(self,event):
        result=super().event(event)
        if event.type()==QEvent.Type.WindowActivate and hasattr(self,'use'):
            self.refresh()
        return result
    def settings(self,key):
        pane='Privacy_Accessibility' if key=='control' else 'Privacy_ScreenCapture'
        if not QDesktopServices.openUrl(QUrl('x-apple.systempreferences:com.apple.preference.security?'+pane)):
            self.tip.setText('Open System Settings → Privacy & Security and select '+self.access[key][1]+'.')
    def allow(self,key):
        try:
            native('requestControl' if key=='control' else 'requestScreen')
            self.refresh()
        except GuideError as e:
            self.tip.setText(str(e))
    def refresh(self):
        chosen=self.windows.currentData() or {}
        self.windows.clear()
        self.use.setEnabled(False)
        self.windows.hide()
        try:
            perms=native('permissions')
            for key,(status,title,enable,settings) in self.access.items():
                status.setText(title+('   ✓' if perms[key] else ''))
                enable.setVisible(not perms[key])
                settings.setVisible(not perms[key])
            if perms['screen'] or perms['control']:
                for w in native('windows')['windows']:
                    frame=w['bounds']
                    fallback=f"Window {w['id']}  ({int(frame[2])} × {int(frame[3])})"
                    self.windows.addItem((w['owner']+'   ·   '+(w['title'] or fallback))[:53],w)
                    if all(chosen.get(k)==w[k] for k in ('id','pid','bundle')):
                        self.windows.setCurrentIndex(self.windows.count()-1)
        except GuideError as e:
            self.tip.setText(str(e))
            self.adjustSize()
            return
        self.windows.setVisible(self.windows.count()>0)
        self.use.setEnabled(self.windows.count()>0)
        if not all(perms.values()):
            mode=('Button access only. ' if perms['control'] else 'Pointing only. ' if perms['screen'] else '')
            self.tip.setText(mode+'Choose Allow, then enable Tuanzi Guide in Settings. If prompted, quit and reopen the app. Practice needs neither permission.')
        elif not self.windows.count():
            self.tip.setText("Open a normal app window and refresh.")
        else:
            self.tip.setText('Ready. Choose a window, then enter a visible button name and press Find on screen.')
        self.adjustSize()

class Guide(QWidget):
    def __init__(self,pet,open_original,quit_app):
        super().__init__(None, Qt.WindowType.Window|Qt.WindowType.WindowStaysOnTopHint|
                         Qt.WindowType.WindowCloseButtonHint|Qt.WindowType.WindowTitleHint|
                         Qt.WindowType.CustomizeWindowHint)
        self.setWindowTitle("Tuanzi Guide 0.4   ·   团子")
        self.setAttribute(Qt.WidgetAttribute.WA_MacAlwaysShowToolWindow)
        self.setStyleSheet(STYLE)
        self.setFixedSize(376,495)
        self.pet=pet
        self.jobs=Dispatcher(self)
        self.service='offline'
        self.accounts={}
        self.task_ai=False
        self.task=None
        self.direct=True
        self.window=None
        self.goal_cache={True:EXAMPLE,False:''}
        self.tea=Tea()
        self.tea.changed.connect(lambda:self.reset('Menu shuffled. Scan again to find the new positions.'))
        self.tea.picked.connect(self.picked)
        self.tea.dismissed.connect(self.on_menu_close)
        self.pointer=Pointer(ASSETS/'cat.png')
        self.cancel=threading.Event()
        self.plan=[]
        self.index=0
        self.step=0
        self.scanning=False
        self.session=False
        self.automatic=False
        self.spec=None
        self.watch=QTimer(self)
        self.watch.setInterval(260)
        self.watch.timeout.connect(self.monitor)
        self.hide_pet=False
        self.performing=False
        self._active=False
        v=QVBoxLayout(self)
        v.setContentsMargins(21,16,21,12)
        v.setSpacing(0)
        top=QHBoxLayout()
        cat=label()
        cat.setPixmap(QPixmap(str(ASSETS/'cat.png')).scaled(46,46,Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation))
        top.addWidget(cat)
        title=QVBoxLayout()
        title.setSpacing(0)
        title.addWidget(label('Tuanzi Guide','hero'))
        title.addWidget(label('团子带路','sub'))
        top.addLayout(title)
        top.addStretch()
        self.connect_btn=button('Connections',self.connections,'link')
        top.addWidget(self.connect_btn)
        v.addLayout(top)
        v.addSpacing(13)
        v.addWidget(divider())
        v.addSpacing(13)
        row=QHBoxLayout()
        self.mode=button('Tea shop',lambda:self.select_source(None) if self.direct else self.direct_mode(),'link')
        row.addWidget(self.mode)
        row.addStretch()
        self.source=button('Choose window…',self.toggle_source,'link')
        row.addWidget(self.source)
        v.addLayout(row)
        self.source_name=label('Tea shop   /   Practice menu')
        self.source_name.setFixedHeight(23)
        selection=QHBoxLayout()
        selection.addWidget(self.source_name,1)
        self.describe=button("Explain",lambda:self.start(describe=True),"link")
        self.describe.setToolTip("Read labels or ask the selected AI. No clicks.")
        selection.addWidget(self.describe)
        v.addLayout(selection)
        v.addSpacing(14)
        v.addWidget(label('WHAT DO YOU NEED?','caption'))
        v.addSpacing(7)
        self.entry=QPlainTextEdit()
        self.entry.setFixedHeight(66)
        self.entry.setTabChangesFocus(True)
        self.entry.setPlaceholderText('Find a button or describe a goal…')
        self.entry.setPlainText(EXAMPLE)
        self.entry.installEventFilter(self)
        self.entry.textChanged.connect(self.edited)
        v.addWidget(self.entry)
        v.addSpacing(6)
        self.provider=button('On this Mac  ▾',self.connections,'link')
        sourceRow=QHBoxLayout()
        sourceRow.addWidget(self.provider)
        sourceRow.addStretch()
        self.privacy=label('Offline','accent')
        sourceRow.addWidget(self.privacy)
        v.addLayout(sourceRow)
        v.addSpacing(10)
        v.addWidget(divider())
        v.addSpacing(13)
        self.stage=label('PRACTICE','caption')
        v.addWidget(self.stage)
        self.heading=label('Follow the cat','target')
        self.heading.setFixedHeight(34)
        v.addWidget(self.heading)
        self.detail=label('','sub',True)
        self.detail.setFixedHeight(48)
        self.detail.setAlignment(Qt.AlignmentFlag.AlignTop|Qt.AlignmentFlag.AlignLeft)
        v.addWidget(self.detail)
        v.addStretch()
        actions=QHBoxLayout()
        actions.setSpacing(9)
        self.main=button('Show me',self.primary,'primary')
        self.second=button('Do it for me',self.secondary)
        actions.addWidget(self.main,1)
        actions.addWidget(self.second,1)
        v.addLayout(actions)
        v.addSpacing(8)
        bottom=QHBoxLayout()
        self.reset_btn=button('Reset',self.fresh,'link')
        bottom.addWidget(self.reset_btn)
        self.timer_clock=QTimer(self)
        self.timer_clock.timeout.connect(self.timer_tick)
        self.timer_button=button('',self.cancel_timer,'link')
        self.timer_button.setToolTip('Cancel timer')
        self.timer_button.hide()
        bottom.addWidget(self.timer_button)
        bottom.addStretch()
        self.pet_menu=button('Pet menu',lambda:self.old_menu(open_original),'link')
        bottom.addWidget(self.pet_menu)
        bottom.addWidget(button('Quit',quit_app,'link'))
        v.addLayout(bottom)
        self.escape=QShortcut(QKeySequence('Escape'),self)
        self.escape.setContext(Qt.ShortcutContext.ApplicationShortcut)
        self.escape.activated.connect(lambda:self.reset('Stopped.'))
        self.direct_mode()
    def direct_mode(self):
        self.direct=True
        self.window=None
        self.tea.hide()
        self.source.setText('Choose window…')
        self.source_name.setText('Automatic   /   Active app')
        self.source_name.setToolTip('Name an open app or use the front window.')
        self.entry.setPlaceholderText('Open Clock then click Stopwatch\nStart a timer for 3 mins')
        self.entry.clear()
        self.reset()
        self.position_pair()
        self.entry.setFocus()

    def countdown(self,seconds):
        if self.timer_clock.isActive():
            raise GuideError('A timer is running. Cancel it before starting another.')
        self.deadline=time.monotonic()+seconds
        self.timer_clock.start(200)
        self.timer_tick()
        self.pet.core.jump()
        self.explain('TIMER RUNNING','Timer started','I’ll alert you when time is up. Keep Tuanzi running.')
        self.entry.selectAll()

    def timer_tick(self):
        left=max(0,math.ceil(self.deadline-time.monotonic()))
        self.timer_button.setText('%d:%02d  ×'%divmod(left,60))
        self.timer_button.show()
        if not left:
            self.cancel_timer()
            QApplication.beep()
            self.alert=QMessageBox(QMessageBox.Icon.Information,'Tuanzi Guide','Time’s up!')
            self.alert.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint,True)
            self.alert.show()
            self.alert.raise_()
            self.pet.core.jump()

    def cancel_timer(self):
        self.timer_clock.stop()
        self.timer_button.hide()
        if not self.session and not self.scanning:
            self.reset('Timer stopped.')

    def run_command(self,describe):
        goal=self.goal
        if not describe:
            if norm(goal) in ('stop timer','cancel timer','stop the timer','cancel the timer') and self.timer_clock.isActive():
                self.cancel_timer()
                return
            if not any(x in goal.lower() for x in (' then ',' and ','click ','press ','type ','open ','search ','play ','watch ')):
                seconds=commands.duration(goal)
                if seconds:
                    self.countdown(seconds)
                    return
            apps=tasks.applications()
            plan=tasks.local_plan(goal,apps)
            if plan or (self.task_ai and self.service not in ('offline','handoff')):
                Run(self,apps,plan).start()
                return
        self.busy('Looking for the app','Checking local controls.')
        access=native('permissions')
        if not any(access.values()):
            raise GuideError('Use Choose window… to enable Accessibility or Screen Recording once.')
        windows=native('windows')['windows']
        w,text=commands.target(goal,windows)
        self.set_source(w)
        self.read_only=describe
        self.direct_label=text
        native('front',**w)
        token=self.cancel
        def scan():
            if token.is_set(): return
            def worker():
                if not describe and access['control']:
                    try:
                        result=native('scan',controlsOnly=True,**w)
                        if any(i.text.casefold()==text for i in labels(result)):
                            return result
                    except GuideError:
                        pass
                return native('scan',**w)
            self.job(worker,self.scanned)
        QTimer.singleShot(340,scan)
    def on_menu_close(self):
        self.reset('Practice menu closed. Press Show me to reopen it.')
    def old_menu(self,fn):
        self.close()
        fn()
    def eventFilter(self,obj,event):
        if (obj is self.entry and event.type()==QEvent.Type.KeyPress and
            event.key() in (Qt.Key.Key_Enter,Qt.Key.Key_Return) and
            not event.modifiers() & Qt.KeyboardModifier.ShiftModifier):
            if self.main.isEnabled() and not self.session and not self.scanning:
                self.primary()
            return True
        return super().eventFilter(obj,event)
    def connections(self):
        self.reset()
        dlg=Connections(self)
        if dlg.exec():
            self.provider.setText(PROVIDERS[self.service][0]+'  ▾')
            self.privacy.setText('Offline' if self.service=='offline' else 'AI tasks on' if self.task_ai else 'Review first')
            self.reset()
        dlg.key.clear()
        dlg.deleteLater()
    def toggle_source(self):
        if self.window:
            self.select_source(None)
        else:
            self.choose()
    def choose(self):
        self.reset()
        dlg=WindowPicker(self)
        if dlg.exec():
            self.select_source(dlg.windows.currentData())
        dlg.deleteLater()
    def select_source(self,win):
        if not self.direct:
            self.goal_cache[self.window is None]=self.entry.toPlainText()
        self.direct=False
        self.mode.setText('Auto')
        self.entry.setPlaceholderText('Find a button or describe a goal…')
        self.window=win
        self.entry.setPlainText(self.goal_cache[win is None])
        if win:
            self.tea.hide()
            self.source.setText('Practice menu')
            self.set_source(win)

        else:
            self.source.setText('Choose window…')
            self.source_name.setText('Tea shop   /   Practice menu')
            self.tea.show()
        self.position_pair()
        self.reset()
    def set_source(self,win):
        text=win['owner']+'   /   '+(win['title'] or 'Window '+str(win['id']))
        self.source_name.setText(self.elide(text,246,self.source_name))
        self.source_name.setToolTip(text)
    def elide(self,text,width,widget):
        return widget.fontMetrics().elidedText(text,Qt.TextElideMode.ElideRight,width)
    def activate(self):
        if self.isVisible():
            self.raise_()
            self.activateWindow()
            return
        self._active=True
        if not self.window and not self.direct:
            self.tea.show()
        self.show()
        self.position_pair()
        self.raise_()
        self.activateWindow()
        self.restore_pet()
        self.entry.setFocus()
        self.entry.moveCursor(self.entry.textCursor().MoveOperation.End)
    def position_pair(self):
        geo=(self.screen() or QGuiApplication.primaryScreen()).availableGeometry()
        y=geo.y()+max(36,(geo.height()-self.tea.height())//2)
        if self.window or self.direct:
            self.move(geo.right()-self.width()-20,geo.y()+46)
        else:
            total=self.width()+self.tea.width()+24
            x=geo.x()+max(2,(geo.width()-total)//2)
            self.tea.move(x,y)
            self.move(min(geo.right()-self.width(),x+self.tea.width()+24),y+26)
    def closeEvent(self,event):
        self._active=False
        self.reset()
        self.tea.hide()
        self.restore_pet()
        event.accept()
    def restore_pet(self):
        if self.hide_pet:
            self.hide_pet=False
            self.pet.show()
            self.pet._sync_timer(force=True)
    def edited(self):
        self.reset()
    def fresh(self):
        if self.direct:
            self.direct_mode()
            return
        if self.spec and self.session and not self.scanning:
            self.start(False)
            return
        self.reset()
        if not self.window:
            self.tea.clear_order()
            self.tea.show()
            self.entry.selectAll()
        else:
            self.entry.clear()
        self.entry.setFocus()
    def explain(self,stage,title,detail):
        self.stage.setText(stage)
        self.heading.setText(self.elide(title,330,self.heading))
        self.heading.setToolTip(title)
        self.detail.setToolTip(detail)
        self.detail.setText(detail if len(detail)<=120 else detail[:115]+'…')
    def action(self,primary,secondary,enabled=True):
        self.main.setText(primary)
        self.main.setEnabled(enabled)
        self.second.setText(secondary)
        self.second.setVisible(bool(secondary))
    def reset(self,note=''):
        self.cancel.set()
        self.task=None
        self.cancel=threading.Event()
        self.step+=1
        self.watch.stop()
        self.pointer.stop()
        self.session=False
        self.scanning=False
        self.automatic=False
        self.plan=[]
        self.spec=None
        self.index=0
        self.restore_pet()
        self.entry.setReadOnly(False)
        self.selected=None
        self.goal=''
        self.connect_btn.setEnabled(True)
        self.mode.setEnabled(True)
        self.source.setEnabled(True)
        self.describe.setEnabled(True)
        self.provider.setEnabled(True)
        self.reset_btn.setVisible(True)
        self.reset_btn.setText('Reset')
        if self.direct:
            self.source_name.setText('Automatic   /   Active app')
            self.mode.setText('Tea shop')
            self.action('Do it','')
            hint='Describe your task. Return runs it. Stop cancels the next step.' if self.task_ai else 'Press Return to run. For complex requests, enable AI tasks in Connections.'
            self.explain('READY','What should I do?',note or hint)
        elif self.window:
            self.action('Find on screen','Switch window')
            self.explain('SELECTED WINDOW','Find a control',note or 'Enter a visible label, or use Connections for an AI suggestion. Each press needs your approval.')
        else:
            self.action('Show me','Do it for me')
            self.explain('PRACTICE','Follow the cat',note or 'Try a different order or shuffle the menu. This practice window can’t place an order.')
    def failure(self,msg):
        self.reset()
        self.explain('PAUSED','Let’s try again',msg)
    def primary(self):
        if self.session:
            self.press()
        elif not self.scanning:
            self.start(False)
    def secondary(self):
        if self.session or self.scanning:
            self.reset('Stopped. No more actions queued.')
        elif self.direct or self.window:
            self.choose()
        else:
            self.start(True)
    def job(self,work,next_step):
        token=self.cancel
        def done(value,err):
            if token.is_set() or token is not self.cancel:
                return
            if err:
                self.failure(err)
                return
            try:
                next_step(value)
            except GuideError as e:
                self.failure(str(e))
        self.jobs.run(work,done)
    def busy(self,title,info):
        self.scanning=True
        self.mode.setEnabled(False)
        self.source.setEnabled(False)
        self.describe.setEnabled(False)
        self.connect_btn.setEnabled(False)
        self.provider.setEnabled(False)
        self.entry.setReadOnly(True)
        self.reset_btn.setVisible(False)
        self.explain('WORKING',title,info)
        self.action('Please wait','Stop',False)
    def start(self,auto=False,describe=False):
        self.reset()
        self.read_only=describe
        goal=self.entry.toPlainText().strip()
        if not goal and describe:
            goal='Explain this window'
        self.goal=goal
        if not goal or len(goal)>240:
            self.failure('Enter a request of 1 to 240 characters.')
            return
        if self.service!='offline' and SENSITIVE.search(goal):
            self.failure('Please remove private details from your request.')
            return
        if self.direct:
            try:
                self.run_command(describe)
            except (GuideError,OSError,subprocess.TimeoutExpired) as e:
                self.failure(str(e))
            return
        self.automatic=auto and self.window is None
        self.busy('Reading the window','Looking for labels and controls on this Mac.')
        try:
            if self.window is None:
                self.tea.showNormal()
                self.tea.raise_()
                if not describe:
                    self.tea.clear_order()
                self.scanned(self.tea.controls())
            else:
                spec=dict(self.window)
                self.job(lambda:native('scan',**spec),self.scanned)
        except GuideError as e:
            self.failure(str(e))
    def scanned(self,result):
        choices=labels(result)
        if not choices:
            raise GuideError('No readable labels found. Try a window with larger text.')
        self.count=len(choices)
        if self.direct:
            self.spec=result['window']
            if not self.read_only:
                try:
                    match=commands.exact(self.direct_label,choices)
                except GuideError:
                    if self.service=='offline': raise
                else:
                    self.automatic=commands.wants_press(self.goal) and commands.automatic(match.text)
                    self.present([(match,'Found in '+self.spec['owner'])])
                    return
        if self.window:
            self.spec=self.window=result['window']
            self.set_source(self.window)
        goal=self.goal
        if self.service=='offline':
            if self.read_only:
                self.readout(describe_local(choices))
            else:
                self.present(offline(goal,choices,not self.window))
            return
        token=self.cancel
        review=Review(self,goal,choices)
        approved=review.exec()
        review.deleteLater()
        if not approved or token.is_set():
            self.reset('Request cancelled.')
            return
        selected=review.selected
        if self.service=='handoff':
            paste=Handoff(self,selected)
            accepted=paste.exec()
            paste.deleteLater()
            if not accepted or token.is_set():
                self.reset('Cancelled.')
                return
            if self.read_only:
                self.readout(paste.plan)
            else:
                self.present(paste.plan)
            return
        service=self.service
        model,key=self.accounts.get(service,('',''))
        self.busy('Finding the right label',PROVIDERS[service][0]+' is matching your request to the reviewed text.')
        if self.read_only:
            self.busy('Reading the options','Preparing a text explanation. No clicks.')
            message=explain_prompt(goal,selected)
            self.job(lambda:parse_explanation(generate(service,model,key,message,token)),self.readout)
            return
        message=prompt(goal,selected)
        self.job(lambda:parse_answer(generate(service,model,key,message,token),selected),self.present)
    def readout(self,text):
        if self.spec:
            native('check',**self.spec)
        self.reset()
        dlg=QDialog(self)
        dlg.setWindowTitle('What Tuanzi sees')
        dlg.setStyleSheet(STYLE)
        dlg.setFixedSize(400,422)
        v=QVBoxLayout(dlg)
        v.setContentsMargins(18,18,18,18)
        v.setSpacing(11)
        is_local=self.service=='offline'
        v.addWidget(label("Text on screen" if is_local else "Window summary","hero"))
        v.addWidget(label("On this Mac  /  Offline glossary" if is_local else PROVIDERS[self.service][0]+"  /  Reviewed labels only","accent"))
        info=QPlainTextEdit()
        info.setPlainText(text)
        info.setReadOnly(True)
        v.addWidget(info)
        v.addWidget(label("Use Connections for AI explanations." if is_local else "Based on recognized text. Check the original labels.","sub",True))
        v.addWidget(button("Done",dlg.accept,"primary"))
        dlg.exec()
        dlg.deleteLater()
    def present(self,plan):
        if self.spec:
            native('check',**self.spec)
            # A press may change the page. Never reuse the rest of a plan on a new screen.
            plan=plan[:1]
        else:
            groups=set()
            for item,_ in plan:
                b=self.tea.at(item)
                if b.group() in groups:
                    raise GuideError('I found conflicting choices. Ask for one option per row.')
                groups.add(b.group())
        self.scanning=False
        self.session=True
        self.plan=plan
        self.index=0
        self.anchor=QPointF(self.pet.geometry().center() + QPoint(0,55)) if self.pet.isVisible() else QPointF(self.geometry().center())
        if self.pet.isVisible():
            self.pet.hide()
            self.hide_pet=True
        self.show_target()
    def demo_bounds(self):
        pos=self.tea.mapToGlobal(QPoint(0,0))
        return (pos.x(),pos.y(),self.tea.width(),self.tea.height())
    def show_target(self):
        self.step+=1
        if self.index>=len(self.plan):
            self.finish()
            return
        it,detail=self.plan[self.index]
        self.selected=it
        self.bounds=self.spec['bounds'] if self.spec else self.demo_bounds()
        rect=it.rect(self.bounds)
        if self.spec and QRectF(self.frameGeometry()).intersects(QRectF(*rect).adjusted(-15,-15,15,15)):
            screen=QGuiApplication.screenAt(QRectF(*rect).center().toPoint()) or self.screen()
            geo=screen.availableGeometry()
            other=geo.left()+16 if self.x()>geo.center().x() else geo.right()-self.width()-16
            self.move(other,geo.top()+48)
        self.pointer.point(rect,self.anchor)
        self.watch.start()
        name=it.text
        if self.spec:
            self.explain('SUGGESTION  /  '+str(self.count)+' LABELS',name,detail)
            self.action('Pointing only','Stop',False)
            if pressable(it.text) and it.confidence>=.4:
                try:
                    native('probe',**self.spec,point=it.point(self.bounds),text=it.text)
                except GuideError as e:
                    self.detail.setText(str(e))
                else:
                    self.action('Click once','Stop')
                    if self.direct and self.automatic:
                        self.action('Jumping…','Stop')
                        serial=self.step
                        QTimer.singleShot(680,lambda:self.press() if self.session and self.step==serial else None)
            else:
                self.detail.setText('Pointing only. Check this action and click it yourself if appropriate.')
            self.reset_btn.setVisible(True)
            self.reset_btn.setText('Scan again')
            return
        self.explain('STEP %d OF %d     /     %d BUTTONS'%(self.index+1,len(self.plan),self.count),
                     name+'   ·   '+detail if self.service=='offline' else name,
                     ('Selecting in the practice menu.' if self.automatic else 'Click the highlighted option or let Tuanzi press it.') if self.service=='offline' else detail)
        self.action('Selecting…' if self.automatic else 'Click for me','Stop',not self.automatic)
        if self.automatic:
            serial=self.step
            QTimer.singleShot(870,lambda:self.press() if self.session and self.automatic and serial==self.step else None)
    def monitor(self):
        if not self.session:
            return
        try:
            if self.spec:
                native('check',**self.spec)
            elif not self.tea.isVisible() or self.tea.isMinimized():
                raise GuideError('Menu closed. Press Show me to reopen it.')
            elif self.bounds!=self.demo_bounds():
                if self.scanning:
                    raise GuideError("Menu moved. Scan again.")
                self.bounds=self.demo_bounds()
                self.pointer.point(self.selected.rect(self.bounds),self.anchor)
        except GuideError as e:
            self.failure(str(e))
    def press(self):
        if not self.session or self.scanning:
            return
        if not self.spec:
            self.jump_to_option(False)
            return
        if not self.main.isEnabled() or not pressable(self.selected.text):
            return
        spec=dict(self.spec)
        self.busy('Verifying the button','Checking the window, label and position again.')
        def verified(result):
            current=result['window']
            if current!=spec:
                raise GuideError("The window changed. Scan again.")
            it=recheck(self.selected,labels(result),spec['bounds'])
            if not pressable(it.text):
                raise GuideError('Please click this control yourself.')
            serial=self.step
            def landed():
                if serial!=self.step:
                    return
                try:
                    native('press',**spec,point=it.point(spec['bounds']),text=it.text)
                except GuideError as e:
                    self.failure(str(e))
                    return
                self.watch.stop()
                def sent():
                    if serial==self.step:
                        if self.task:
                            self.task.pressed(it)
                            return
                        self.reset()
                        self.entry.selectAll()
                        self.explain('ONE PRESS SENT',it.text,'Pressed in '+spec['owner']+'. Ready for your next command.')
                QTimer.singleShot(210,sent)
            self.pointer.jump(landed)
        self.job(lambda:native('scan',controlsOnly=self.direct and self.automatic,**spec),verified)
    def jump_to_option(self,already_clicked):
        self.step+=1
        serial=self.step
        self.scanning=True
        self.action('Jumping…','Stop',False)
        def landed():
            if serial!=self.step:
                return
            try:
                if self.bounds!=self.demo_bounds():
                    raise GuideError("The menu moved. Scan again.")
                b=self.tea.at(self.selected)
                if not already_clicked:
                    self.performing=True
                    b.click()
                if not b.isChecked():
                    raise GuideError("The option wasn’t selected. Try again.")
            except GuideError as e:
                self.failure(str(e))
                return
            finally:
                self.performing=False
            def next_one():
                if serial!=self.step:
                    return
                self.scanning=False
                self.index+=1
                self.show_target()
            QTimer.singleShot(215,next_one)
        self.pointer.jump(landed)
    def picked(self,name):
        if self.session and not self.spec and not self.performing:
            if not self.scanning and equivalent(self.selected.text,name):
                self.jump_to_option(True)
            else:
                self.reset('You changed the order. Press Show me to start a new guide.')
    def finish(self):
        count=len(self.plan)
        text=self.tea.summary.text()
        self.reset()
        self.explain('PRACTICE COMPLETE   /   %d SELECTIONS'%count,'All set',text+'\nNo order was placed.')
        self.action('Show again','Do it again')
        self.pet.core.jump()
