"""A cancellable, bounded sequence of native Mac actions."""
import subprocess
import json
import re
import ssl
import urllib.request
import certifi
from PyQt6.QtCore import QTimer
from . import tasks
from .engine import native, labels, GuideError, norm, SENSITIVE
from .providers import generate
from .commands import exact, automatic

def video_url(url):
    # Public result metadata only. The default browser handles playback.
    try:
        req=urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36'})
        with urllib.request.urlopen(req,timeout=5,context=ssl.create_default_context(cafile=certifi.where())) as r:
            data=r.read(4500000).decode('utf-8','replace')
        payload=json.JSONDecoder().raw_decode(data.split('var ytInitialData = ',1)[1])[0]
        sections=payload['contents']['twoColumnSearchResultsRenderer']['primaryContents']['sectionListRenderer']['contents']
        for section in sections:
            for result in section.get('itemSectionRenderer',{}).get('contents',[]):
                video=result.get('videoRenderer',{}).get('videoId','')
                if re.fullmatch('[a-zA-Z0-9_-]{11}',video):
                    return 'https://www.youtube.com/watch?v='+video
    except (KeyError,IndexError,TypeError,ValueError,OSError):
        pass
    return url

class Run:
    def __init__(self,g,apps,plan):
        self.g=g
        self.apps=apps
        self.goal=g.goal
        self.token=g.cancel
        self.steps=list(plan)
        self.ai=not self.steps
        self.history=[]
        self.bundle=None
        self.current=None
        self.items=[]
        self.owner=''
        self.last=''
        self.last_selection=None

    def later(self,fn,ms=0):
        def call():
            if self.token.is_set():return
            try:fn()
            except (GuideError,OSError,subprocess.SubprocessError) as e:self.g.failure(str(e))
        QTimer.singleShot(ms,call)

    def start(self):
        self.g.task=self
        self.g.busy('Starting task','Working on your Mac. Stop cancels remaining steps.')
        self.later(self.next)

    def finish(self,note):
        self.g.reset()
        self.g.entry.selectAll()
        self.g.entry.setFocus()
        self.g.explain('TASK  /  %d STEPS'%len(self.history),'Done',note)

    def next(self):
        if self.token.is_set():return
        if not self.ai and not self.steps:
            self.finish(self.last)
            return
        if len(self.history)>=10:raise GuideError('Stopped after 10 steps. Check the app before continuing.')
        if not self.ai:
            self.act(self.steps.pop(0))
            return
        g=self.g
        g.busy('Planning step '+str(len(self.history)+1),'Only the task and filtered control names go to your selected AI.')
        prompt=tasks.prompt(self.goal,self.history,self.owner,self.items)
        service=g.service
        model,key=g.accounts.get(service,('',''))
        def plan():
            raw=generate(service,model,key,prompt,self.token,tasks.SCHEMA)
            return tasks.decision(raw,self.goal,self.apps,self.items)
        g.job(plan,lambda a:self.later(lambda:self.act(a)))

    def record(self,note):
        self.history.append([self.current.kind,self.current.value,note])
        self.last=note
        self.later(self.next,160)

    def launch(self,name,action_after=None):
        if name not in self.apps:raise GuideError('Open that app first.')
        path,self.bundle=self.apps[name]
        if subprocess.run(['/usr/bin/open',path],timeout=4).returncode:raise GuideError('Couldn’t launch '+name)
        self.owner=name
        self.g.pet.core.jump()
        def ready():
            if action_after:
                self.act(action_after)
            elif self.ai or self.steps:
                self.observe('Opened '+name)
            else:self.record('Opened '+name)
        self.later(ready,650)

    def act(self,a):
        if self.token.is_set():return
        if self.ai and any(old[:2]==[a.kind,a.value] for old in self.history):
            raise GuideError('Stopped a repeated step. Check the app.')
        self.current=a
        g=self.g
        if a.kind=='blocked':raise GuideError(a.value)
        if a.kind=='finish':
            if not self.history:raise GuideError('No action taken. '+a.value)
            self.finish(a.value)
            return
        g.busy('Step %d · %s'%(len(self.history)+1,a.kind),a.value)
        if a.kind=='app':
            self.launch(a.value)
            return
        if a.kind in ('web','search','videos','video'):
            if SENSITIVE.search(a.value) and a.kind!='web':raise GuideError('Remove sensitive details from the search.')
            url=tasks.url_for(a)
            def browse(link):
                if subprocess.run(['/usr/bin/open',link],timeout=4).returncode:raise GuideError('Couldn’t open the browser.')
                self.bundle=None
                self.owner='Browser'
                self.items=[]
                self.record('Opened search results.' if 'search?' in link or 'results?' in link else 'Opened the page in your browser.')
            if a.kind=='video':g.job(lambda:video_url(url),browse)
            else:browse(url)
            return
        if a.app:
            if a.app not in self.apps:raise GuideError('App not found.')
            self.bundle=self.apps[a.app][1]
            if not self.window():
                self.launch(a.app,tasks.Action(a.kind,a.value))
                return
        if a.kind=='click' and not automatic(a.value):
            raise GuideError('Please handle this action yourself in the app.')
        if a.kind=='type' and (SENSITIVE.search(a.value) or a.value not in self.goal):
            raise GuideError('Only non-sensitive literal text can be entered.')
        self.focus()

    def window(self):
        windows=native('windows')['windows']
        return next((w for w in windows if not self.bundle or w['bundle']==self.bundle),None)

    def focus(self,n=0):
        w=self.window()
        if not w:
            if n<5:self.later(lambda:self.focus(n+1),250);return
            raise GuideError('No supported window. Open the app and check Accessibility.')
        self.bundle=w['bundle']
        self.owner=w['owner']
        self.g.set_source(w)
        native('front',**w)
        self.later(lambda:self.execute(w),380)

    def execute(self,w):
        a=self.current
        if a.kind in ('type','scroll'):
            native(a.kind,argument=a.value,**w)
            self.observe('Entered text without submitting.' if a.kind=='type' else 'Sent scroll '+a.value+'.')
            return
        if a.kind!='click':raise GuideError('Unsupported step.')
        self.g.job(lambda:native('scan',controlsOnly=True,**w),self.candidates)

    def candidates(self,result):
        g=self.g
        self.items=labels(result)
        try:item=exact(norm(self.current.value),self.items)
        except GuideError:
            if self.ai and not self.history:
                self.history.append(['inspect',self.owner,'Target missing'])
                self.later(self.next)
                return
            raise
        self.last_selection=item.selected
        if item.selected is True and self.owner=='Clock':
            self.record(item.text+' is already selected.')
            return
        g.spec=result['window']
        g.count=len(self.items)
        g.automatic=True
        g.present([(item,'Found in '+self.owner)])

    def pressed(self,item):
        g=self.g
        g.watch.stop()
        g.pointer.stop()
        g.restore_pet()
        g.session=False
        g.spec=None
        g.busy('Checking the result',self.owner)
        self.later(lambda:self.observe('Pressed '+item.text+' in '+self.owner+'.'),340)

    def observe(self,note):
        w=self.window()
        if not w:
            self.items=[]
            self.record(note+' No visible controls.')
            return
        def read():
            try:return labels(native('scan',controlsOnly=True,**w))
            except GuideError:return []
        def done(items):
            self.items=items
            if self.current.kind=='click' and self.last_selection is not None:
                matched=[i for i in items if norm(i.text)==norm(self.current.value)]
                if len(matched)!=1 or matched[0].selected==self.last_selection:
                    raise GuideError('The selection did not change. Stopped before the next step.')
                self.record('Verified '+matched[0].text+' in '+self.owner+'.')
                return
            self.record(note)
        self.g.job(read,done)
