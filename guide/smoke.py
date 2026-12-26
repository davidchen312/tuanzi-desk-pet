"""Exercise the packaged app using only the practice window."""
import json
import os
from pathlib import Path
import time
import traceback
from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QPlainTextEdit

def run(app,g):
    dest=Path(os.environ.get('TUANZI_TEST_OUT','build/guide-smoke')).resolve()
    dest.mkdir(parents=True,exist_ok=True)
    started=time.monotonic()
    step=0
    cancelled_at=0
    def end(status,info):
        (dest/'result.json').write_text(json.dumps(dict(status=status,detail=info),ensure_ascii=False))
        app.exit(status)
    def tick():
        nonlocal step,cancelled_at
        try:
            if time.monotonic()-started>32 or g.stage.text()=='PAUSED':
                raise Exception('Step %d / %s / %s'%(step,g.heading.text(),g.detail.text()))
            if step==21 and g.pointer.squash>.15:
                g.pointer.grab().save(str(dest/'jump.png'))
            if step==0:
                g.activate()
                assert g.direct and not g.tea.isVisible()
                g.entry.setPlainText("start a timer for 3 mins")
                g.main.click()
                assert g.timer_clock.isActive() and g.timer_button.text().startswith("3:00")
                g.timer_button.click()
                assert not g.timer_clock.isActive()
                g.mode.click()
                step=1
            elif step==1:
                g.grab().save(str(dest/'panel.png'))
                g.tea.grab().save(str(dest/'tea.png'))
                if g.pet._tray_menu:
                    g.pet._refresh_tray_menu()
                    actions=g.pet._tray_menu.actions()
                    assert len(actions)>12 and any(a.text()=='Pet menu' for a in actions)
                assert len(g.tea.controls()['labels'])==14
                g.pet_menu.click()
                panel=next(w for w in app.topLevelWidgets() if w.isVisible() and w.windowTitle()=='团子 · 菜单')
                panel.grab().save(str(dest/'original-menu.png'))
                assert panel.stack.count()>=7, panel.stack.count()
                assert len(panel._page_buttons[0])>=45, len(panel._page_buttons[0])
                panel.guide_btn.click()
                assert g.isVisible() and not panel.isVisible()
                step=10
            elif step==10:
                step=11
                QTimer.singleShot(0,g.describe.click)
            elif step==11 and app.activeModalWidget():
                dlg=app.activeModalWidget()
                assert 'Less ice' in dlg.findChild(QPlainTextEdit).toPlainText()
                assert not g.tea.selection and not g.session
                dlg.grab().save(str(dest/'explain.png'))
                dlg.accept()
                step=12
            elif step==12:
                g.main.click()
                step=2
            elif step==2 and g.session and not g.pointer.timer.isActive():
                g.grab().save(str(dest/'guide.png'))
                g.pointer.grab().save(str(dest/'pointer.png'))
                assert g.selected.text=='珍珠奶茶'
                g.main.click()
                step=20
            elif step==20 and g.pointer.landing:
                g.second.click()
                assert not g.tea.selection and not g.session
                cancelled_at=time.monotonic()
                step=204
            elif step==204 and time.monotonic()-cancelled_at>.5:
                assert not g.tea.selection
                g.main.click()
                step=205
            elif step==205 and g.session and not g.pointer.timer.isActive():
                g.main.click()
                step=21
            elif step==21 and g.index==1 and not g.pointer.timer.isActive():
                assert g.selected.text=='无糖'
                g.tea.at(g.selected).click()
                step=22
            elif step==22 and g.index==2 and not g.pointer.timer.isActive():
                assert g.selected.text=='少冰'
                g.main.click()
                step=23
            elif step==23 and g.heading.text()=='All set':
                assert g.tea.selection=={0:'珍珠奶茶',2:'无糖',3:'少冰'},g.tea.selection
                step=3
            elif step==3:
                g.tea.mix.click()
                g.entry.setPlainText('Large green tea, half sugar, no ice, pickup')
                g.second.click()
                step=4
            elif step==4 and g.session and g.index==1:
                g.second.click()
                assert not g.session and not g.pointer.isVisible()
                step=5
            elif step==5:
                g.tea.mix.click()
                g.second.click()
                step=6
            elif step==6 and g.heading.text()=='All set':
                assert g.tea.selection=={0:'茉莉绿茶',1:'大杯',2:'半糖',3:'去冰',4:'自取'},g.tea.selection
                g.grab().save(str(dest/'done.png'))
                g.tea.grab().save(str(dest/'order.png'))
                end(0,g.tea.selection)
                return
            QTimer.singleShot(100,tick)
        except Exception:
            end(1,traceback.format_exc())
    tick()
