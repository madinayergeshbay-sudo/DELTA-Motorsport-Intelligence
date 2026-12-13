import os
import secrets
import time
from threading import Lock
from urllib.parse import urlencode, urlsplit
from pathlib import Path

import requests
from dotenv import load_dotenv
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import RedirectResponse, HTMLResponse, JSONResponse
from pydantic import BaseModel, Field

load_dotenv(Path(__file__).resolve().parent / '.env', override=True)
router = APIRouter(prefix='/auth/github', tags=['GitHub OAuth'])
flows = {}
lock = Lock()
TTL = 600

class Claim(BaseModel):
    flow: str = Field(min_length=20, max_length=100)
    secret: str = Field(min_length=20, max_length=100)

def config():
    keys = [os.getenv(k) for k in ('GITHUB_CLIENT_ID','GITHUB_CLIENT_SECRET','GITHUB_REDIRECT_URI')]
    if not all(keys): raise HTTPException(503, 'GitHub OAuth is not configured')
    return keys

def cleanup():
    now = time.monotonic()
    for k in list(flows):
        if flows[k]['expires'] <= now: del flows[k]

def page(message, status=200):
    return HTMLResponse(f'<html><head><meta name="referrer" content="no-referrer"><title>DELTA | GitHub</title></head><body style="font:18px system-ui;background:#f5f7fb;color:#17233b;padding:60px"><h1>DELTA.</h1><p>{message}</p><p>Return to your original DELTA tab.</p></body></html>', status_code=status, headers={'Cache-Control':'no-store','Referrer-Policy':'no-referrer'})

@router.post('/prepare')
def prepare():
    _, _, redirect = config()
    flow, secret = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
    with lock:
        cleanup()
        if len(flows) >= 500: raise HTTPException(429, 'Too many pending logins')
        flows[flow] = {'secret':secret,'expires':time.monotonic()+TTL,'status':'new'}
    u = urlsplit(redirect)
    start = f'{u.scheme}://{u.netloc}/auth/github/start?' + urlencode({'flow':flow})
    return JSONResponse({'flow':flow,'secret':secret,'url':start}, headers={'Cache-Control':'no-store'})

@router.get('/start')
def start(flow: str):
    client, _, redirect = config()
    state = secrets.token_urlsafe(32)
    with lock:
        cleanup()
        entry = flows.get(flow)
        if not entry or entry['status'] != 'new': return page('Login expired or already started. Start again.',400)
        entry.update(state=state,status='started')
    url = 'https://github.com/login/oauth/authorize?' + urlencode({'client_id':client,'redirect_uri':redirect,'state':state})
    response = RedirectResponse(url, headers={'Cache-Control':'no-store','Referrer-Policy':'no-referrer'})
    response.set_cookie('delta_oauth_'+state, flow, max_age=TTL, httponly=True, secure=redirect.startswith('https://'), samesite='lax', path='/auth/github/callback')
    return response

@router.get('/callback')
def callback(request: Request, state: str='', code: str='', error: str=''):
    client, secret, redirect = config()
    flow = request.cookies.get('delta_oauth_'+state,'')
    with lock:
        cleanup()
        entry = flows.get(flow)
        if not entry or entry['status'] != 'started' or not secrets.compare_digest(entry.get('state',''),state): return page('Invalid or expired login. Start again.',400)
        entry['status']='processing'
    profile = None
    if code and not error:
        try:
            r=requests.post('https://github.com/login/oauth/access_token', data={'client_id':client,'client_secret':secret,'code':code,'redirect_uri':redirect}, headers={'Accept':'application/json'}, timeout=15)
            r.raise_for_status(); token=r.json()['access_token']
            r=requests.get('https://api.github.com/user', headers={'Authorization':'Bearer '+token,'Accept':'application/vnd.github+json'},timeout=15)
            r.raise_for_status(); user=r.json()
            profile={k:user.get(k) for k in ('id','login','name','avatar_url','html_url')}
            if not profile['id'] or not profile['login']: profile=None
        except (requests.RequestException,ValueError,KeyError): pass
    with lock:
        if flow in flows: flows[flow].update(status='done' if profile else 'failed',profile=profile)
    response=page('GitHub login complete. Click Finish sign in in DELTA.' if profile else 'GitHub login failed or was cancelled. Start again.',200 if profile else 400)
    response.delete_cookie('delta_oauth_'+state,path='/auth/github/callback')
    return response

@router.post('/claim')
def claim(data: Claim):
    with lock:
        cleanup()
        entry=flows.get(data.flow)
        if not entry or not secrets.compare_digest(entry['secret'],data.secret): raise HTTPException(404,'Login expired')
        status=entry['status']
        result={'status':status}
        if status in ('done','failed'):
            result['profile']=entry.get('profile'); del flows[data.flow]
    return JSONResponse(result,headers={'Cache-Control':'no-store'})
