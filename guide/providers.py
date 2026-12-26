"""Opt-in connections. The user's official CLI or app owns its own sign-in."""
import json
import os
import subprocess
import tempfile
import urllib.request
import urllib.error
import ssl
import time
from pathlib import Path

import certifi
from .engine import GuideError

PROVIDERS={
    "offline":("On this Mac", "", "Apple Vision + offline matching. No sign-in."),
    "codex":("ChatGPT via Codex", "", "Uses your Codex CLI sign-in and allowance. Review text before sending."),
    "ollama":("Ollama", "gemma4:cloud", "Use an installed model. Cloud models use your Ollama account and may incur usage charges."),
    "claude":("Claude API", "claude-haiku-5-5", "Anthropic API billing. The key stays in memory until you quit."),
    "gemini":("Gemini API", "gemini-helium", "Google AI Studio billing. The key stays in memory until you quit."),
    "handoff":("Copy to another AI", "", "Copy the reviewed prompt to Claude, Gemini or another chat, then paste its reply here."),
}

SCHEMA={"type":"object","properties":{"ids":{"type":"array","items":{"type":"integer"}},
        "explanation":{"type":"string"}},"required":["ids","explanation"],"additionalProperties":False}

def codex_path():
    for path in [Path.home()/'.local/bin/codex',Path('/opt/homebrew/bin/codex'),Path('/usr/local/bin/codex')]:
        if path.is_file() and os.access(path,os.X_OK):
            return str(path)
    raise GuideError("Install the official Codex CLI and run codex login, or select On this Mac.")

def cli_env():
    # No ambient provider keys, additional instructions or executable search paths.
    env={k:os.environ[k] for k in ('HOME','USER','LANG','TMPDIR','LC_ALL') if k in os.environ}
    env.update(PATH="/usr/bin:/bin:/usr/sbin:/sbin:/opt/homebrew/bin:/usr/local/bin",
               PYINSTALLER_RESET_ENVIRONMENT='1')
    return env

def cli_status():
    try:
        p=subprocess.run([codex_path(),'login','status'],capture_output=True,
                         cwd='/private/tmp',timeout=6,env=cli_env())
        msg=(p.stdout+p.stderr).decode(errors='replace').casefold()
        if p.returncode==0 and 'chatgpt' in msg and 'logged in' in msg:
            return 'ChatGPT signed in'
        return "Sign in with ChatGPT using codex login."
    except (OSError, subprocess.TimeoutExpired, GuideError):
        return "Check the official Codex CLI installation."

def codex(prompt,cancel,schema_def=SCHEMA):
    if cli_status()!='ChatGPT signed in':
        raise GuideError("Run codex login and select ChatGPT. No API key fallback.")
    with tempfile.TemporaryDirectory(prefix='tuanzi-labels-') as tmp:
        schema=Path(tmp)/'schema.json'
        schema.write_text(json.dumps(schema_def))
        args=[codex_path(),'exec','--ignore-user-config','--ephemeral','--skip-git-repo-check',
              '--sandbox','read-only','--color','never','--output-schema',str(schema),
              '-c','web_search="disabled"','-c','model_reasoning_effort="low"',
              '-c','project_doc_max_bytes=0']
        for feature in ['shell_tool','unified_exec','plugins','apps','hooks','multi_agent','multi_agent_v2','shell_snapshot']:
            args.extend(['--disable',feature])
        args.append('-')
        if cancel.is_set():
            raise GuideError('Stopped.')
        with subprocess.Popen(args,cwd=tmp,env=cli_env(),stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE,stderr=subprocess.PIPE) as proc:
            end=time.monotonic()+65
            data=prompt.encode()
            while True:
                try:
                    stdout,stderr=proc.communicate(data,timeout=.25)
                    break
                except subprocess.TimeoutExpired:
                    data=None
                    if cancel.is_set() or time.monotonic()>end:
                        proc.kill()
                        proc.communicate()
                        raise GuideError("Stopped." if cancel.is_set() else "Codex timed out. Try On this Mac.")
            if proc.returncode!=0:
                err=stderr.lower()
                if b'usage limit' in err or b'rate limit' in err:
                    raise GuideError("Codex usage limit reached. Switch to On this Mac.")
                raise GuideError("Codex couldn’t reply. Check the CLI version, account and connection.")
            return stdout.decode().strip()

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None

def request(url,data=None,headers=None,timeout=40):
    req=urllib.request.Request(url,data=None if data is None else json.dumps(data).encode(),
            headers={"Content-Type":"application/json",**(headers or {})})
    opener=urllib.request.build_opener(NoRedirect(),urllib.request.ProxyHandler({}),
            urllib.request.HTTPSHandler(context=ssl.create_default_context(cafile=certifi.where())))
    try:
        with opener.open(req,timeout=timeout) as res:
            return json.loads(res.read(1_000_000))
    except urllib.error.HTTPError as e:
        hint={401:'Check your key or sign-in.',403:'Check model access.',404:'Check the selected model.',
              429:'Check your usage limit.'}.get(e.code,'Check the selected service and model.')
        raise GuideError('Provider error '+str(e.code)+'. '+hint) from None
    except (OSError,ValueError):
        raise GuideError("Provider unavailable. Check your connection, or choose On this Mac.") from None

def installed():
    data=request('http://127.0.0.1:11434/api/tags',timeout=3)
    return {m['name']:('cloud' if m.get('remote_host') or m.get('remote_model') or 'cloud' in m['name'] else 'local')
            for m in data.get('models',[]) if m.get('name')}

def generate(service,model,key,prompt,cancel,schema_def=SCHEMA):
    if cancel.is_set():
        raise GuideError('Stopped.')
    if service=='codex':
        return codex(prompt,cancel,schema_def)
    if service in ('claude','gemini') and not key:
        raise GuideError('Enter an API key in Connections.')
    if service=='claude':
        result=request("https://api.anthropic.com/v1/messages",{"model":model,"max_tokens":650,
            "messages":[{"role":"user","content":prompt}]},{"x-api-key":key,"anthropic-version":"2023-06-01"})
        return ''.join(c['text'] for c in result['content'] if c['type']=='text')
    if service=='gemini':
        result=request("https://generativelanguage.googleapis.com/v1beta/interactions",
                       {"model":model,"input":prompt,"store":False},
                       {"x-goog-api-key":key,"Api-Revision":"2026-05-20"})
        return ''.join(c['text'] for s in result.get('steps',result.get('outputs',[]))
                       if s.get('type')=='model_output' for c in s.get('content',[]) if c.get('type')=='text')
    if service=='ollama':
        location=installed().get(model)
        if not location:
            raise GuideError("Select an installed model in Connections. Open Ollama to sign in or add models.")
        payload={"model":model,"messages":[{"role":"user","content":prompt}],"stream":False,
                 "options":{"temperature":0,"num_predict":600},"think":False}
        if location=='local':
            payload["format"]=schema_def
        return request("http://127.0.0.1:11434/api/chat",payload)['message']['content']
    raise GuideError('Choose a connection.')
