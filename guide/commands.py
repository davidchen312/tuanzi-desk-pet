"""Local commands. No model, screenshots or clipboard needed."""
import re
from .engine import GuideError, norm, pressable

APPS={'clock':'com.apple.clock','calculator':'com.apple.calculator','calendar':'com.apple.iCal',
      'safari':'com.apple.Safari','finder':'com.apple.finder','notes':'com.apple.Notes',
      'music':'com.apple.Music','maps':'com.apple.Maps','textedit':'com.apple.TextEdit'}
def duration(goal):
    g=norm(goal).strip(' .!?')
    match=re.fullmatch(r'(?:please )?(?:(?:set|start|make|create)(?: up)? )?(?:(?:me )?(?:a |an )?timer(?: for)? )?(?:a |an )?(\d{1,5})[ -]*(seconds?|secs?|s|minutes?|mins?|m|hours?|hrs?|h)(?: timer)?(?: in (?:apple )?clock)?(?: please)?',g)
    if not match:
        if re.search(r'\btimer\b',g) and not re.match(r'(?:click|press|find) ',g):
            raise GuideError('Try “start a timer for 3 mins” or “45 second timer”.')
        return None
    seconds=int(match[1])*dict(s=1,m=60,h=3600)[match[2][0]]
    if not 1<=seconds<86400:
        raise GuideError('Use a duration from 1 second to just under 24 hours.')
    return seconds

def target(goal,windows):
    g=norm(goal).strip(' .!?')
    names={norm(w['owner']) for w in windows}|set(APPS)
    app=None
    for name in sorted(names,key=len,reverse=True):
        if not name: continue
        m=re.fullmatch(r'(.*?) (?:in|on|inside) (?:the )?'+re.escape(name)+r'(?: app)?',g)
        if m:
            app=name
            g=m[1]
            break
        if g.startswith(name+' '):
            app=name
            g=g[len(name)+1:]
            break
    g=re.sub(r'^(?:please )?(?:click(?: on)?|press|select|choose|tap|switch to|go to|show me|find|open|点击|选择)\s*','',g)
    g=re.sub(r'^(?:the )?(.+?)(?: tab| button)?$',r'\1',g).strip(' "“”')
    if app is None and g in ('stopwatch','timers','alarms','world clock'):
        app='clock'
    if app:
        windows=[w for w in windows if norm(w['owner'])==app or w['bundle']==APPS.get(app)]
    if not windows:
        raise GuideError('Open the target app first, then try again.')
    return windows[0],g

def exact(text,items):
    hits=[i for i in items if norm(i.text)==text]
    if len(hits)!=1:
        raise GuideError('Multiple matches. Choose a unique button.' if hits else 'No exact match. Use Explain to see available labels.')
    return hits[0]

def automatic(text):
    return pressable(text) and not re.search(r'(?i)\b(?:restart|shut down|stop|record|call|mail|message|uninstall|block|disconnect|discard|archive|mute|disable|move|sync|reply|forward|password|permissions?|access|empty|merge|return|end|buy|erase|pay)\b',text)

def launch_target(goal):
    g=norm(goal).strip(' .!?')
    for name,bundle in APPS.items():
        if g in ('open '+name,'launch '+name,'show '+name,'open the '+name+' app'):
            return bundle
    return None

def wants_press(goal):
    return bool(re.match(r'^(?:please )?(?:(?:click|tap|press|select|choose|switch to|go to)\s|点击|选择)',norm(goal)))
