"""Local fixture only. Never requests a permission or operates on other apps."""
import subprocess, pathlib, time, sys, os
from guide.engine import native, labels, offline, recheck, GuideError
def test():
    fixture=pathlib.Path(os.environ.get('TUANZI_FIXTURE','build/Guide Fixture.app/Contents/MacOS/Fixture')).absolute()
    p=subprocess.Popen([str(fixture)])
    try:
        for i in range(24):
            time.sleep(.2)
            w=next((w for w in native('windows')['windows'] if w['pid']==p.pid and w['bundle']=='org.tuanzi.guide.fixture'),None)
            if w: break
        assert w,"No fixture window"
        time.sleep(.55)
        print('Fixture window only:',w,flush=True)
        result=native('scan',**w)
        w=result["window"]
        print("Settled:",w,flush=True)
        before=labels(result)
        print('Recognized:',[(it.text,it.confidence) for it in before],flush=True)
        buttons=labels(native("scan",controlsOnly=True,**w))
        assert {item.text for item in buttons}=={"Matcha","Lemon","Peach"},buttons
        ax_target=offline("Find Lemon",buttons)[0][0]
        print("Accessibility only:",ax_target,flush=True)
        target=offline('Find Lemon',before)[0][0]
        assert ax_target.box==target.box, (ax_target,target)
        fields=dict(w,point=target.point(w['bounds']),text=target.text)
        try:
            native('probe',**dict(fields,text='Matcha'))
        except GuideError: pass
        else: raise AssertionError('Mismatched label accepted')
        print('Probe:',native('probe',**fields),flush=True)
        recheck(target,labels(native('scan',**w)),w['bounds'])
        assert native('press',**fields)['pressed']
        time.sleep(.5)
        after=labels(native('scan',**w))
        print('After press:',[it.text for it in after],flush=True)
        assert any('lemon selected' in it.text.lower() for it in after)
        print("PASS: cross-process visible confirmation")
    finally:
        if p.poll() is None:
            p.terminate()
            p.wait(3)
if __name__=='__main__':
    test()
