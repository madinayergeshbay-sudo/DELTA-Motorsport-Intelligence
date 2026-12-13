import os
import base64
import uuid
import pandas as pd
import plotly.express as px
import requests
import streamlit as st

st.set_page_config(page_title='DELTA | Motorsport Intelligence',page_icon='🏁',layout='wide')
API_URL=os.getenv('API_URL','http://127.0.0.1:8001').rstrip('/')
ORANGE='#2458D3'
st.markdown('''<style>
.stApp{background:#f5f7fb;color:#17233b}.block-container{max-width:1440px;padding-top:2.4rem;padding-bottom:3rem}
[data-testid="stSidebar"]{background:#fff;border-right:1px solid #e1e6ee}
[data-testid="stMetric"]{background:white;border:1px solid #e1e6ee;padding:18px;border-radius:12px}
.delta-logo{font-size:36px;font-weight:900;letter-spacing:-2px;color:#17233b}.delta-label{color:#2458d3;font-size:11px;font-weight:750;letter-spacing:2px}
.delta-header{background:white;padding:32px;border:1px solid #e1e6ee;border-radius:16px;margin-bottom:24px}.delta-header h1{color:#17233b;font-size:36px;margin:10px 0}.delta-header p{color:#53647a}
.stButton>button{background:#fff;color:#2458d3;font-weight:650;border:1px solid #cbd8f4;border-radius:9px}.stButton>button:hover{background:#eaf0ff;color:#163eaa;border-color:#2458d3}
.delta-hero{background:linear-gradient(120deg,#142440,#253d68);padding:42px 36px;border-radius:20px;color:white;margin-bottom:22px;position:relative;overflow:hidden}.delta-hero h1{font-size:clamp(30px,4vw,56px);color:white;line-height:1.06;letter-spacing:-1.8px;margin:12px 0}.delta-hero p{color:#d8e3f6;max-width:650px;font-size:17px}.delta-hero .delta-label{color:#a5c1ff}.delta-kicker{font-size:11px;font-weight:700;letter-spacing:1.4px;color:#2458d3}.delta-card-title{font-size:20px;font-weight:750;color:#17233b;margin:8px 0}.delta-card-desc{color:#53647a;min-height:58px;font-size:14px;line-height:1.5}
[data-testid="stVerticalBlockBorderWrapper"]{background:#fff;border-radius:13px}
</style>''',unsafe_allow_html=True)

def api(path,method='GET',timeout=300,**kwargs):
    try:
        r=requests.request(method,API_URL+path,timeout=timeout,**kwargs)
        r.raise_for_status()
        return r.json()
    except (requests.RequestException,ValueError) as e:
        st.error(f'{path}: {e}')
        if getattr(e,'response',None) is not None: st.caption(e.response.text[:500])
        return None

def header(section,title,description):
    st.markdown(f'<div class="delta-header"><div class="delta-label">{section}</div><h1>{title}</h1><p>{description}</p></div>',unsafe_allow_html=True)

@st.cache_data(ttl=900,show_spinner=False)
def calendar(year):
    r=requests.get(API_URL+'/api/f1/schedule',params={'year':year},timeout=60);r.raise_for_status();return r.json()

@st.cache_data(ttl=900,show_spinner=False)
def sessions(year,race):
    r=requests.get(API_URL+'/api/f1/sessions',params={'year':year,'grand_prix':race},timeout=60);r.raise_for_status();return r.json()

def selector(key):
    a,b,c=st.columns(3)
    year=a.selectbox('Season',[2026,2025,2024,2023],key=key+'year')
    try: events=calendar(year)
    except Exception as e: st.warning(f'Calendar unavailable: {e}');events=[]
    mapping={str(x['RoundNumber']):x['EventName'] for x in events if 'RoundNumber' in x and 'EventName' in x}
    race=b.selectbox('Grand Prix',list(mapping),format_func=lambda n:mapping[n],key=key+str(year)+'race') if mapping else b.text_input('Grand Prix','Japan',key=key+'manual')
    try: options={x['name']:x['code'] for x in sessions(year,race)}
    except Exception as e: st.warning(f'Session calendar unavailable: {e}');options={}
    if not options: options={'Race':'R'}
    names=list(options)
    name=c.selectbox('Session',names,index=names.index('Race') if 'Race' in names else 0,key=f'{key}{year}{race}session')
    st.caption('FastF1 timing and telemetry / Jolpica race fallback. Only recorded sessions can be loaded.')
    return {'year':year,'grand_prix':race,'session':options[name]}

def load(key,path,params,label):
    signature=(path,tuple(sorted(params.items())))
    if st.button(label,key=key+'load',use_container_width=True):
        with st.spinner('Loading data...'):
            result=api(path,params=params)
        if result is not None: st.session_state[key+'result']=(signature,result)
    saved=st.session_state.get(key+'result')
    return saved[1] if saved and saved[0]==signature else None

def chart(fig,key):
    fig.update_layout(template='plotly_white',font=dict(color='#24334b'),margin=dict(l=25,r=25,t=55,b=25))
    st.plotly_chart(fig,use_container_width=True,key=key)

def laps_frame(data):
    df=pd.DataFrame(data.get('laps',[]))
    if not {'Driver','LapNumber','LapTimeSeconds'}.issubset(df): return pd.DataFrame()
    for c in ['LapNumber','LapTimeSeconds']: df[c]=pd.to_numeric(df[c],errors='coerce')
    return df.dropna(subset=['LapNumber','LapTimeSeconds']).sort_values('LapNumber')

def race_dashboard(data,key):
    st.caption(f"{data['event']} / {data['source']} / {data['session']}")
    df=laps_frame(data)
    if df.empty: st.warning('No valid lap records');return
    fast=df.loc[df.LapTimeSeconds.idxmin()]
    a,b,c,d=st.columns(4);a.metric('Drivers',df.Driver.nunique());b.metric('Max recorded laps',int(df.LapNumber.max()));c.metric('Fastest lap',f'{fast.LapTimeSeconds:.3f}s');d.metric('Driver',fast.Driver)
    names=sorted(df.Driver.unique());default=[x for x in ['NOR','PIA','VER'] if x in names] or names[:3]
    chosen=st.multiselect('Compare drivers',names,default=default,key=key+'drivers');view=df[df.Driver.isin(chosen)]
    if not view.empty:
        chart(px.line(view,x='LapNumber',y='LapTimeSeconds',color='Driver',title='Session Pace Evolution'),key+'pace')
        if 'Position' in view and view.Position.notna().any():
            fig=px.line(view,x='LapNumber',y='Position',color='Driver',title='Position Evolution');fig.update_yaxes(autorange='reversed');chart(fig,key+'position')
        a,b=st.columns(2)
        with a: chart(px.bar(view.groupby('Driver',as_index=False).LapTimeSeconds.median(),x='Driver',y='LapTimeSeconds',color='Driver',title='Median Lap Time'),key+'median')
        with b: chart(px.box(view,x='Driver',y='LapTimeSeconds',color='Driver',title='Lap Distribution'),key+'box')
        if 'Compound' in view and view.Compound.notna().any(): chart(px.scatter(view,x='LapNumber',y='Driver',color='Compound',title='Tyre Compound by Lap',color_discrete_map={'SOFT':'#e53935','MEDIUM':'#e6b800','HARD':'#a0a6ad','INTERMEDIATE':'#169b62','WET':'#1976d2'}),key+'tyres')
    with st.expander('Session results',expanded=True): st.dataframe(pd.DataFrame(data.get('results',[])),use_container_width=True)
    if data.get('pitstops'): st.subheader('Pit stops');st.dataframe(pd.DataFrame(data['pitstops']),use_container_width=True)
    with st.expander('Lap records'): st.dataframe(df,use_container_width=True)
    st.download_button('Export Lap Data',df.to_csv(index=False),'delta_laps.csv','text/csv',key=key+'csv')

@st.cache_data(ttl=86400, show_spinner=False)
def eda_data(name):
    root = 'https://raw.githubusercontent.com/wesm/pydata-book/3rd-edition/datasets/'
    from io import BytesIO
    def read(path, **kwargs):
        response = requests.get(root + path, timeout=(8, 60))
        response.raise_for_status()
        return pd.read_csv(BytesIO(response.content), **kwargs)
    if name == 'Titanic':
        return read('titanic/train.csv')
    movies = read('movielens/movies.dat', sep='::', engine='python', encoding='latin-1', names=['MovieID','Title','Genres'])
    ratings = read('movielens/ratings.dat', sep='::', engine='python', names=['UserID','MovieID','Rating','Timestamp'])
    return ratings.merge(movies, on='MovieID', how='left', validate='many_to_one')


def data_analytics():
    header('09 / DATA ANALYTICS','Data Analytics Laboratory','Exploratory analysis of Titanic and MovieLens datasets from PyData.')
    name = st.radio('Dataset', ['Titanic','MovieLens'], horizontal=True)
    st.caption('Source: wesm/pydata-book, 3rd-edition / datasets / ' + name.lower())
    if not st.button('Load Dataset', key='eda_load') and st.session_state.get('eda_loaded') != name:
        return
    try:
        with st.spinner('Loading dataset...'):
            df = eda_data(name)
        st.session_state['eda_loaded'] = name
    except Exception as e:
        st.error(f'Dataset unavailable: {e}'); return
    if name == 'Titanic':
        a,b,c = st.columns(3)
        sexes = a.multiselect('Sex', sorted(df.Sex.dropna().unique()), default=sorted(df.Sex.dropna().unique()))
        classes = b.multiselect('Passenger class', [1,2,3], default=[1,2,3])
        age_range = c.slider('Age range', 0, 80, (0,80))
        v = df[df.Sex.isin(sexes) & df.Pclass.isin(classes) & (df.Age.between(*age_range) | df.Age.isna())].copy()
        if v.empty: st.warning('No matching passengers'); return
        a,b,c,d = st.columns(4)
        a.metric('Passengers',len(v)); b.metric('Survival rate',f'{v.Survived.mean():.1%}'); c.metric('Median age',f'{v.Age.median():.1f}'); d.metric('Median fare',f'£{v.Fare.median():.2f}')
        v['Outcome'] = v.Survived.map({0:'Not survived',1:'Survived'})
        a,b = st.columns(2)
        with a: chart(px.histogram(v,x='Age',color='Outcome',nbins=25,title='Age distribution'),'eda_age')
        with b: chart(px.box(v,x='Pclass',y='Fare',color='Outcome',title='Fare by passenger class'),'eda_fare')
        rates = v.groupby(['Pclass','Sex'],as_index=False).Survived.mean()
        fig=px.bar(rates,x='Pclass',y='Survived',color='Sex',barmode='group',title='Survival rate by class and sex');fig.update_yaxes(tickformat='.0%',range=[0,1]);chart(fig,'eda_surv')
        st.caption('Survival rates are descriptive associations, not causal effects. Missing ages are retained in the selected population.')
    else:
        minimum = st.slider('Minimum ratings per movie',10,500,100,step=10)
        stats = df.groupby(['MovieID','Title'])['Rating'].agg(['mean','count']).reset_index()
        stats = stats[stats['count'] >= minimum]
        v = df[df.MovieID.isin(stats.MovieID)]
        if v.empty: st.warning('No movies match this threshold'); return
        a,b,c,d=st.columns(4);a.metric('Ratings',f'{len(v):,}');b.metric('Movies',f'{v.MovieID.nunique():,}');c.metric('Users',f'{v.UserID.nunique():,}');d.metric('Mean rating',f'{v.Rating.mean():.2f}/5')
        a,b=st.columns(2)
        with a: chart(px.bar(v.Rating.value_counts().sort_index().rename_axis('Rating').reset_index(name='Count'),x='Rating',y='Count',title='Rating distribution',color_discrete_sequence=[ORANGE]),'eda_ratings')
        with b: chart(px.bar(stats.nlargest(10,'count').sort_values('count'),x='count',y='Title',orientation='h',title='Most rated movies',color_discrete_sequence=[ORANGE]),'eda_popular')
        chart(px.bar(stats.nlargest(10,'mean').sort_values('mean'),x='mean',y='Title',orientation='h',title='Highest average ratings',color_discrete_sequence=[ORANGE]),'eda_best')
        st.caption('Movie rankings use the selected minimum rating count. Ratings represent user preferences, not objective film quality.')
        st.dataframe(stats.sort_values('count',ascending=False),use_container_width=True)
    with st.expander('Data quality and descriptive statistics'):
        st.dataframe(pd.DataFrame({'Missing':df.isna().sum(),'Type':df.dtypes.astype(str)}),use_container_width=True)
        st.dataframe(v.describe(include='all').astype(str),use_container_width=True)
    with st.expander('Data preview'):
        st.dataframe(v.head(500),use_container_width=True)
    if name=='Titanic': st.download_button('Export filtered data',v.to_csv(index=False),'titanic_eda.csv','text/csv')
    else: st.download_button('Export movie summary',stats.to_csv(index=False),'movielens_eda.csv','text/csv')


try: connected=requests.get(API_URL+'/api/health',timeout=3).ok
except requests.RequestException: connected=False
PAGES=['Overview','Race Performance','Telemetry Analysis','Strategy Engineering','Machine Learning Lab','Data Analytics Lab','Gemini AI Agent','CNN Classification','YOLO Detection','Knowledge Center']
def navigate(target):
    st.session_state['delta_nav']=target

def github_account():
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

with st.sidebar:
    st.markdown('<div class="delta-logo">DELTA<span style="color:#2458d3">.</span></div>',unsafe_allow_html=True)
    st.caption('MOTORSPORT INTELLIGENCE');st.divider()
    page=st.radio('WORKSPACE',PAGES,key='delta_nav')
    st.divider();st.caption('SYSTEM STATUS')
    if connected: st.success('FastAPI connected')
    else: st.error('Backend disconnected')
    st.caption('GitHub account / optional sign-in')

github_account()

if page=='Overview':
    st.markdown('''<div class="delta-hero"><div class="delta-label">DELTA / RESEARCH & ENGINEERING</div><h1>Data into insight.<br>Insight into strategy.</h1><p>An integrated workspace for motorsport analytics, predictive modelling, computer vision and generative AI.</p><svg viewBox="0 0 800 95" width="100%" height="95" aria-hidden="true"><path d="M0 80 L100 72 L150 77 L215 45 L280 53 L350 18 L400 27 L460 52 L520 35 L580 45 L650 12 L710 20 L800 4" fill="none" stroke="#86aaff" stroke-width="3" opacity=".65"/><path d="M0 90 L100 84 L150 85 L215 62 L280 69 L350 36 L400 45 L460 67 L520 50 L580 60 L650 29 L710 36 L800 21" fill="none" stroke="#c9daff" stroke-width="1.5" opacity=".35"/></svg></div>''',unsafe_allow_html=True)
    a,b,c,d=st.columns(4);a.metric('AI modules','05');b.metric('ML models','06');c.metric('EDA datasets','02');d.metric('API status','Online' if connected else 'Offline')
    st.subheader('Motorsport engineering')
    def module_cards(items):
        cols=st.columns(3)
        for col,(num,name,desc) in zip(cols,items):
            with col:
                with st.container(border=True):
                    st.markdown(f'<div class="delta-kicker">{num}</div><div class="delta-card-title">{name}</div><div class="delta-card-desc">{desc}</div>',unsafe_allow_html=True)
                    st.button('Open workspace',key='home_'+num,on_click=navigate,args=(name,),use_container_width=True)
    module_cards([('01','Race Performance','Compare lap times, driver positions and recorded race results.'),('02','Telemetry Analysis','Explore recorded speed, throttle, braking and circuit trajectory.'),('03','Strategy Engineering','Investigate pace trends and illustrative pit-stop scenarios.')])
    st.subheader('Data & artificial intelligence')
    module_cards([('04','Machine Learning Lab','Evaluate six models and predict Titanic survival.'),('05','Data Analytics Lab','Explore Titanic and MovieLens with interactive charts.'),('06','Gemini AI Agent','Process comments through a webhook and generate AI replies.')])
    module_cards([('07','CNN Classification','Classify cat and dog images with ResNet-18.'),('08','YOLO Detection','Detect multiple objects in uploaded images.'),('09','Knowledge Center','Ask questions about indexed PDF documents with source evidence.')])
    st.caption('Technology stack: FastAPI / Streamlit / Plotly / scikit-learn / PyTorch / Gemini / LangChain')
elif page=='Race Performance':
    header('01 / MOTORSPORT','Race Performance','Session analytics, driver comparison and race engineering.')
    params=selector('race');data=load('race','/api/f1/race',params,'Load Session Data')
    if data: race_dashboard(data,'race')
elif page=='Telemetry Analysis':
    header('02 / TELEMETRY','Telemetry Analysis','Fastest-lap speed, throttle, braking and track trajectory.')
    params=selector('tel');params['driver']=st.text_input('Driver code','NOR').strip().upper()
    data=load('tel','/api/f1/telemetry',params,'Load Telemetry')
    if data:
        df=pd.DataFrame(data['telemetry']);a,b,c=st.columns(3);a.metric('Driver',data['driver']);b.metric('Lap time',f"{data['lap_time']:.3f}s")
        if 'Speed' in df and df.Speed.notna().any(): c.metric('Top speed',f'{df.Speed.max():.0f} km/h')
        if 'Distance' in df:
            for col,title in [('Speed','Speed (km/h)'),('Throttle','Throttle (%)'),('Brake','Brake'),('RPM','Engine RPM'),('nGear','Gear')]:
                if col in df and df[col].notna().any():
                    if col=='Brake': df[col]=df[col].map({True:1,False:0})
                    chart(px.line(df,x='Distance',y=col,title=title,color_discrete_sequence=[ORANGE]),'tel'+col)
        if {'X','Y'}.issubset(df):
            fig=px.scatter(df,x='X',y='Y',color='Speed' if 'Speed' in df else None,color_continuous_scale='Turbo',title='Circuit Trajectory',height=550);fig.update_yaxes(scaleanchor='x',scaleratio=1);chart(fig,'circuit')
        st.dataframe(df,use_container_width=True)
elif page=='Strategy Engineering':
    header('03 / STRATEGY','Strategy Engineering','Recorded tyre information and illustrative pit-stop scenarios.')
    params=selector('strategy');data=load('strategy','/api/f1/race',params,'Load Session Data')
    if data:
        df=laps_frame(data)
        if not df.empty:
            driver=st.selectbox('Driver',sorted(df.Driver.unique()));v=df[df.Driver==driver].copy();v['Rolling Median']=v.LapTimeSeconds.rolling(5,min_periods=1).median();chart(px.line(v,x='LapNumber',y=['LapTimeSeconds','Rolling Median'],title='Pace Trend'),'strategytrend')
            if 'Compound' in v and v.Compound.notna().any(): st.dataframe(v[[c for c in ['LapNumber','Compound','TyreLife','Stint'] if c in v]],use_container_width=True)
            else: st.info('Tyre data unavailable from this source.')
            if params['session']=='R':
                n=max(2,int(df.LapNumber.max()));a,b,c=st.columns(3);pit=a.slider('Pit lap',1,n-1,n//2);loss=b.number_input('Pit loss (s)',min_value=0.,value=22.);deg=c.number_input('Assumed degradation (s/lap)',min_value=0.,value=.06,step=.01);pace=float(v.LapTimeSeconds.median());t=lambda k:deg*k*(k-1)/2
                comp=pd.DataFrame({'Strategy':['No-stop baseline','One stop'],'Seconds':[pace*n+t(n),pace*n+t(pit)+t(n-pit)+loss]});chart(px.bar(comp,x='Strategy',y='Seconds',color='Strategy',title='Illustrative Race Scenarios'),'strategysim');st.caption('Simulation, not measured tyre degradation. No-stop is a mathematical baseline, not necessarily a legal strategy.')
            else: st.info('Pit strategy simulation is available for Race only.')
elif page=='Machine Learning Lab':
    header('04 / PREDICTIVE INTELLIGENCE','Machine Learning Laboratory','Titanic survival prediction and six-model evaluation.')
    a,b=st.tabs(['Model Comparison','Survival Prediction'])
    with a:
        if st.button('Train and Evaluate Models'):
            with st.spinner('Training six models...'): result=api('/api/ml/metrics')
            if result: st.session_state.ml_metrics=result
        result=st.session_state.get('ml_metrics')
        if result:
            st.metric('Selected model',result['best_model']);df=pd.DataFrame(result['comparison']);st.dataframe(df,use_container_width=True);fig=px.bar(df,x='Model',y=['Recall','F1','AUROC','PRAUC_AP'],barmode='group',title='Cross-validation metrics');fig.update_yaxes(range=[0,1]);chart(fig,'mlcv');st.subheader('Reference test evaluation')
            for col,(name,value) in zip(st.columns(4),result['reference_metrics'].items()): col.metric(name,f'{value:.4f}')
            st.caption(result['evaluation_note'])
    with b:
        with st.form('titanic'):
            l,r=st.columns(2);pclass=l.selectbox('Passenger class',[1,2,3]);sex=l.selectbox('Sex',['male','female']);age=l.slider('Age (years)',0,80,29,step=1);title=l.selectbox('Title',['Mr','Mrs','Miss','Master','Rare']);sib=r.number_input('Siblings / spouses',0,10,0);par=r.number_input('Parents / children',0,10,0);fare=r.number_input('Ticket fare (£)',min_value=0.0,value=32.0,step=1.0,format='%.2f');emb=r.selectbox('Embarked',['S','C','Q']);submitted=st.form_submit_button('Predict Survival')
        if submitted:
            result=api('/api/ml/predict','POST',json={'Pclass':pclass,'Sex':sex,'Age':age,'Title':title,'SibSp':sib,'Parch':par,'Fare':fare,'Embarked':emb})
            if result: st.session_state.ml_prediction=result
        result=st.session_state.get('ml_prediction')
        if result: st.metric('Prediction',result['result']);st.metric('Survival probability',f"{result['survival_probability']:.2f}%");st.progress(max(0.,min(1.,result['survival_probability']/100)));st.caption(result['model'])
elif page=='Data Analytics Lab':
    data_analytics()
elif page=='Gemini AI Agent':
    header('05 / GENERATIVE AI','AI Communication Centre','Webhook processing and automated Gemini replies.')
    a,b=st.tabs(['Webhook Simulator','Comment Dashboard'])
    with a:
        with st.form('webhook'):
            author=st.text_input('Author','F1 Fan');content=st.text_area('Comment','What is an undercut in Formula 1?');submitted=st.form_submit_button('Send Webhook')
        if submitted:
            result=api('/webhook/comment','POST',json={'comment_id':str(uuid.uuid4()),'author':author,'content':content,'platform':'DELTA'})
            if result: st.success('Webhook accepted');st.json(result)
    with b:
        st.button('Refresh Comments');rows=api('/api/comments')
        if rows is not None:
            for col,name,number in zip(st.columns(4),['Total','Pending','Completed','Failed'],[len(rows),sum(r['status'] in ('pending','processing') for r in rows),sum(r['status']=='completed' for r in rows),sum(r['status']=='failed' for r in rows)]): col.metric(name,number)
            if rows:
                st.dataframe(pd.DataFrame(rows),use_container_width=True)
                for r in rows:
                    with st.expander(f"{r['author']} / {r['status']}"): st.write(r['content']);st.write(r.get('ai_reply') or r.get('error') or 'Awaiting reply')
elif page in ['CNN Classification','YOLO Detection']:
    cnn=page=='CNN Classification';header('06 / COMPUTER VISION' if cnn else '07 / OBJECT INTELLIGENCE','Image Classification' if cnn else 'Object Detection','Pretrained ResNet-18' if cnn else 'YOLOv8 Nano')
    file=st.file_uploader('Upload an image',type=['jpg','jpeg','png','webp']);confidence=.25 if cnn else st.slider('Confidence threshold',.1,.95,.25,.05)
    if file:
        st.image(file,caption='Input image',width=500)
        if st.button('Classify Image' if cnn else 'Detect Objects'):
            with st.spinner('Running inference...'): result=api('/api/cnn/classify' if cnn else '/api/yolo/detect','POST',files={'file':(file.name,file.getvalue(),file.type)},data=None if cnn else {'confidence':confidence})
            if result:
                if cnn:
                    a,b,c=st.columns(3);a.metric('Classification',result['animal']);b.metric('Dog probability',f"{result['dog_probability']:.2f}%");c.metric('Cat probability',f"{result['cat_probability']:.2f}%");chart(px.bar(pd.DataFrame(result['top_predictions']),x='confidence',y='class',orientation='h',title='Top 5 predictions',color_discrete_sequence=[ORANGE]),'cnn')
                else:
                    st.metric('Detected objects',result['object_count']);image=base64.b64decode(result['annotated_image']);st.image(image,caption='Detection result',use_container_width=True);st.dataframe(pd.DataFrame(result['detections']),use_container_width=True);st.download_button('Download result',image,'delta_detection.png','image/png')
elif page=='Knowledge Center':
    header('08 / DOCUMENT INTELLIGENCE','Knowledge Centre','LangChain, FAISS and Gemini document analysis.')
    file=st.file_uploader('Upload PDF',type=['pdf'])
    if file and st.button('Index Document'):
        with st.spinner('Creating embeddings...'): result=api('/api/rag/upload','POST',files={'file':(file.name,file.getvalue(),'application/pdf')})
        if result: st.session_state.rag_document=result;st.session_state.pop('rag_answer',None)
    doc=st.session_state.get('rag_document')
    if doc:
        st.success('Indexed: '+doc['filename']);a,b=st.columns(2);a.metric('Pages',doc['pages']);b.metric('Vector chunks',doc['chunks']);question=st.text_area('Question about indexed document')
        if st.button('Generate Answer') and question.strip():
            with st.spinner('Retrieving evidence...'): result=api('/api/rag/ask','POST',json={'document_id':doc['document_id'],'question':question})
            if result: st.session_state.rag_answer=result
        result=st.session_state.get('rag_answer')
        if result:
            st.subheader('Gemini Answer');st.write(result['answer']);st.subheader('Retrieved Sources')
            for source in result['sources']:
                with st.expander(f"{source['file']} / Page {source['page']}"): st.write(source['excerpt'])
st.divider();st.caption('DELTA MOTORSPORT INTELLIGENCE | Yergeshbay Madina | AI & DATA ENGINEERING')
