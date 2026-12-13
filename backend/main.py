from fastapi import FastAPI, HTTPException, UploadFile, File, Form, BackgroundTasks
from pydantic import BaseModel, Field
from importlib.util import find_spec
from fastapi.concurrency import run_in_threadpool

app = FastAPI(title='DELTA Motorsport Intelligence', description='AI-powered Motorsport Analytics Platform', version='3.0.0')

def call(fn,*args):
    try: return fn(*args)
    except Exception as e: raise HTTPException(502, detail=str(e)) from e

@app.get('/',tags=['System'])
def root(): return {'platform':'DELTA Motorsport Intelligence','status':'online'}

@app.get('/api/health',tags=['System'])
def health(): return {'status':'online','backend':'FastAPI','platform':'DELTA'}

@app.get('/api/system/modules',tags=['System'])
def modules():
    return {x:find_spec('services.'+x+'_service') is not None for x in ['f1','ml','cnn','yolo','rag']}

@app.get('/api/f1/seasons',tags=['Formula 1'])
def seasons(): return {'seasons':list(range(2023,2027)),'default':2026}

@app.get('/api/f1/schedule',tags=['Formula 1'])
def schedule(year:int=2026):
    from services.f1_service import get_schedule
    return call(get_schedule,year)

@app.get('/api/f1/sessions',tags=['Formula 1'])
def sessions(year:int=2026,grand_prix:str='Japan'):
    from services.f1_service import get_sessions
    return call(get_sessions,year,grand_prix)

@app.get('/api/f1/race',tags=['Formula 1'])
def race(year:int=2026,grand_prix:str='Japan',session:str='R'):
    from services.f1_service import get_race_data
    return call(get_race_data,year,grand_prix,session)

@app.get('/api/f1/telemetry',tags=['Formula 1'])
def telemetry(year:int=2026,grand_prix:str='Japan',session:str='R',driver:str='NOR'):
    from services.f1_service import get_telemetry
    return call(get_telemetry,year,grand_prix,session,driver)

class TitanicInput(BaseModel):
    Pclass:int
    Sex:str
    Age:float
    SibSp:int=0
    Parch:int=0
    Fare:float
    Embarked:str='S'
    Title:str='Mr'

@app.get('/api/ml/metrics',tags=['Machine Learning'])
def metrics():
    from services.ml_service import get_metrics
    return call(get_metrics)

@app.post('/api/ml/predict',tags=['Machine Learning'])
def predict(data:TitanicInput):
    from services.ml_service import predict_survival
    return call(predict_survival,data.model_dump())

async def read_upload(file):
    data=await file.read(10*1024*1024+1)
    if len(data)>10*1024*1024: raise HTTPException(413,detail='Maximum upload size: 10 MB')
    return data

@app.post('/api/cnn/classify',tags=['Computer Vision'])
async def classify(file:UploadFile=File(...)):
    from services.cnn_service import classify_image
    return await run_in_threadpool(call,classify_image,await read_upload(file))

@app.post('/api/yolo/detect',tags=['Computer Vision'])
async def detect(file:UploadFile=File(...),confidence:float=Form(.25,ge=.1,le=.95)):
    from services.yolo_service import detect_objects
    return await run_in_threadpool(call,detect_objects,await read_upload(file),confidence)

class CommentInput(BaseModel):
    comment_id:str=Field(min_length=1,max_length=100)
    author:str=Field(min_length=1,max_length=100)
    content:str=Field(min_length=1,max_length=4000)
    post_id:str=''
    platform:str='DELTA'

@app.post('/webhook/comment',tags=['Gemini AI Agent'],status_code=202)
def webhook(data:CommentInput,background_tasks:BackgroundTasks):
    from backend.agent import save_comment,process_comment
    if not save_comment(data.comment_id,data.author,data.content): raise HTTPException(409,detail='Duplicate comment ID')
    background_tasks.add_task(process_comment,data.comment_id,data.content)
    return {'accepted':True,'comment_id':data.comment_id,'status':'pending'}

@app.get('/api/comments',tags=['Gemini AI Agent'])
def comments():
    from backend.agent import get_comments
    return call(get_comments)

class RAGQuestion(BaseModel):
    document_id:str
    question:str=Field(min_length=1,max_length=4000)

@app.post('/api/rag/upload',tags=['RAG'])
async def upload(file:UploadFile=File(...)):
    from services.rag_service import upload_document
    if not (file.filename or '').lower().endswith('.pdf'): raise HTTPException(400,detail='PDF only')
    return await run_in_threadpool(call,upload_document,await read_upload(file),file.filename)

@app.post('/api/rag/ask',tags=['RAG'])
def ask(data:RAGQuestion):
    from services.rag_service import ask_document
    return call(ask_document,data.document_id,data.question)


from backend.github_auth import router as github_router
app.include_router(github_router)
