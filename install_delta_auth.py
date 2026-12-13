from pathlib import Path
import shutil
import ast
from datetime import datetime
root=Path(__file__).resolve().parent
main=root/'backend/main.py'
front=root/'frontend/app.py'
source=root/'github_auth.py'
a=main.read_text(encoding='utf-8-sig'); b=front.read_text(encoding='utf-8-sig')
anchor="    st.caption('Guest workspace / No login required')"
if 'from backend.github_auth import router' not in a:
    a+='\n\nfrom backend.github_auth import router as github_router\napp.include_router(github_router)\n'
if 'def github_account():' not in b:
    if b.count(anchor)!=1: raise SystemExit('Unexpected frontend version; no files changed.')
    code='''def github_account():
    profile=st.session_state.get('github_profile')
    left,right=st.columns([3,2])
    with right:
        if profile:
            a,b=st.columns([1,4])
            if str(profile.get('avatar_url','')).startswith('https://avatars.githubusercontent.com/'):
                a.image(profile['avatar_url'],width=46)
            b.write(profile.get('name') or profile['login'])
            b.caption('@'+profile['login'])
            if st.button('Sign out',key='github_logout'):
                st.session_state.pop('github_profile',None); st.rerun()
            return
        st.caption('Guest access / All research modules available')
        pending=st.session_state.get('github_pending')
        if not pending:
            if st.button('Sign in with GitHub',key='github_prepare'):
                result=api('/auth/github/prepare','POST',timeout=15)
                if result: st.session_state['github_pending']=result; st.rerun()
        else:
            st.link_button('Authorize on GitHub',pending['url'])
            st.caption('Open GitHub in a new tab, then return here.')
            if st.button('Finish sign in',key='github_finish'):
                try:
                    response=requests.post(API_URL+'/auth/github/claim',json={'flow':pending['flow'],'secret':pending['secret']},timeout=15)
                    if response.status_code==404:
                        st.session_state.pop('github_pending',None); st.warning('Login expired. Start again.')
                    else:
                        response.raise_for_status(); result=response.json()
                        if result['status']=='done':
                            st.session_state['github_profile']=result['profile']; st.session_state.pop('github_pending',None); st.rerun()
                        elif result['status']=='failed':
                            st.session_state.pop('github_pending',None); st.warning('Login failed. Start again.')
                        else: st.info('Complete authorization on GitHub first.')
                except (requests.RequestException,ValueError): st.error('Cannot check login. Try again.')
            if st.button('Cancel login',key='github_cancel'):
                st.session_state.pop('github_pending',None); st.rerun()

'''
    b=b.replace('with st.sidebar:\n',code+'with st.sidebar:\n',1)
    b=b.replace(anchor,"    st.caption('GitHub account / optional sign-in')\n\ngithub_account()",1)
ast.parse(a); ast.parse(b); ast.parse(source.read_text(encoding='utf-8'))
backup=root/('backup_auth_'+datetime.now().strftime('%Y%m%d_%H%M%S'))
backup.mkdir(exist_ok=True)
shutil.copy2(main,backup/'main.py'); shutil.copy2(front,backup/'app.py')
shutil.copy2(source,root/'backend/github_auth.py')
main.write_text(a,encoding='utf-8'); front.write_text(b,encoding='utf-8')
print('DELTA GitHub login installed. Backup:',backup.name)
