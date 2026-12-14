# DELTA Motorsport Intelligence

**기말 프로젝트 | 2555048 Yergeshbay Madina**

![DELTA dashboard](docs/screenshots/overview.jpg)

> Data into insight. Insight into strategy.

FastAPI와 Streamlit을 활용한 AI·데이터 분석 통합 웹 애플리케이션. Formula 1 경기 분석을 중심으로 머신러닝, 컴퓨터 비전, 생성형 AI 및 문서 검색 기능을 하나의 서비스에 통합하였다.

**개발자:** Yergeshbay Madina | 경복대학교 빅데이터과

- [GitHub 소스코드](https://github.com/madinayergeshbay-sudo/DELTA-Motorsport-Intelligence)
- [Docker Hub 저장소](https://hub.docker.com/r/2555048/delta-motorsport) — 이미지 태그 `1.0` (업로드 완료 후 사용 가능)
- 로컬 웹 서비스: https://delta-frontend-h68j.onrender.com/
- FastAPI Swagger: http://127.0.0.1:8001/docs
- 외부 접속 URL: 별도 클라우드 배포 필요

## 1. 주요 기능

| 모듈 | 구현 내용 |
|---|---|
| Gemini AI Agent | Webhook으로 댓글 수신, 저장 및 Gemini 자동 답변 생성 |
| Data Analytics Lab | Titanic 및 MovieLens EDA, 필터, 결측치, 기술통계, Plotly 시각화 및 CSV 내보내기 |
| Machine Learning Lab | Titanic 생존 예측, 6개 후보 모델 비교 및 최종 모델 선택 |
| CNN Classification | 사전학습 ResNet-18 기반 개·고양이 이미지 분류 |
| YOLO Detection | YOLOv8 Nano 기반 다중 객체 탐지, 신뢰도 및 Bounding Box 시각화 |
| Knowledge Center | PDF 업로드, 임베딩, FAISS 벡터 검색, LangChain 및 Gemini 기반 문서 Q&A |
| Race Performance | F1 경기 기록, 랩타임 및 드라이버 비교 |
| Telemetry / Strategy | FastF1 기반 텔레메트리 조회 및 가정 기반 피트스톱 전략 시뮬레이션 |
| GitHub OAuth | 선택적 GitHub 로그인, 공개 프로필 표시 및 로그아웃, 비회원 사용 가능 |

## 2. 시스템 구성 및 MVC

```mermaid
flowchart LR
    U[User] --> V[View: Streamlit]
    V --> C[Controller: FastAPI]
    C --> M[Model: AI and data services]
    M --> D[(Data / SQLite / FAISS)]
    M --> G[Gemini API]
    M --> F[FastF1 / Jolpica]
    C --> O[GitHub OAuth]
```

MVC 개념에 따라 화면(View), API 요청 처리(Controller), 모델 추론 및 데이터 처리(Model)를 구분하였다. EDA 등 일부 화면의 데이터 처리 로직은 Streamlit에도 포함되어 있다.

```text
DELTA/
├── backend/
│   ├── main.py           # FastAPI routes / Controller
│   ├── agent.py          # 댓글 및 Gemini 처리
│   └── github_auth.py    # OAuth 처리
├── frontend/
│   └── app.py            # Streamlit / View
├── services/
│   ├── f1_service.py
│   ├── ml_service.py
│   ├── cnn_service.py
│   ├── yolo_service.py
│   ├── rag_service.py
│   └── strategy_service.py
├── assets/
├── .streamlit/config.toml
├── tests/test_webhook.py
├── data/                 # 실행 시 데이터 저장 (로컬)
├── models/               # 모델 저장 (로컬)
├── train_models.py
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
├── .dockerignore
├── .gitignore
├── .env.example
└── README.md
```

## 3. 데이터 분석 및 머신러닝 평가

데이터 출처: [Python for Data Analysis datasets, 3rd edition](https://github.com/wesm/pydata-book/tree/3rd-edition/datasets).

- Titanic: 891명, 생존율 38.4%, 중앙 연령 28세.
- MovieLens: 최소 평가 수 100건 필터 적용 시 942,225건, 영화 2,019편, 사용자 6,040명, 평균 평점 3.61/5.

Titanic `train.csv` 기반 교차검증 결과:

| Model | Recall | F1 | AUROC | PRAUC (AP) |
|---|---:|---:|---:|---:|
| Logistic Regression | 0.7512 | **0.7703** | 0.8726 | 0.8542 |
| XGBoost | 0.7193 | 0.7658 | **0.8756** | **0.8605** |
| Decision Tree | 0.7247 | 0.7649 | 0.8576 | 0.8032 |
| KNN | 0.7252 | 0.7503 | 0.8629 | 0.7937 |
| Random Forest | 0.7426 | 0.7492 | 0.8729 | 0.8288 |
| Naive Bayes | 0.7512 | 0.7473 | 0.8454 | 0.7908 |

최종 모델: Logistic Regression (F1 기준). `test.csv` 예측을 `genderclassmodel.csv`와 비교한 결과는 Recall 0.9858, F1 0.8997, AUROC 0.9734, AP 0.9331이다. 해당 CSV는 실제 생존 정답이 아닌 참조 예측이므로 독립적인 정답 기반 성능으로 해석하지 않는다. PRAUC 지표는 Average Precision 방식으로 표시한다.

![6-model benchmark](docs/screenshots/benchmark.png)

![실제 모델 평가 화면](docs/screenshots/ml.jpg)

## 4. 실행 방법

### Docker Compose (권장)

Docker Desktop 또는 Docker Engine 및 Compose가 필요하다.

```bash
git clone https://github.com/madinayergeshbay-sudo/DELTA-Motorsport-Intelligence.git
cd DELTA-Motorsport-Intelligence
```

프로젝트 루트에 `.env` 파일을 직접 생성한다. 실제 키는 공개 저장소에 저장하지 않는다.

```dotenv
GOOGLE_API_KEY=your_google_api_key
GEMINI_MODEL=gemini-3.5-flash
GEMINI_EMBEDDING_MODEL=models/gemini-embedding-001
GITHUB_CLIENT_ID=your_oauth_client_id
GITHUB_CLIENT_SECRET=your_oauth_client_secret
GITHUB_REDIRECT_URI=http://127.0.0.1:8001/auth/github/callback
FRONTEND_URL=http://127.0.0.1:8501
```

Gemini 모델은 API 계정에서 사용 가능한 모델을 설정한다. GitHub OAuth는 선택 사항이며, 등록된 콜백 URL과 일치해야 한다.

```bash
docker compose up -d --build
docker compose ps
```

접속: http://127.0.0.1:8501. 종료: `docker compose down`.

Docker Hub 업로드가 완료된 경우 이미지 다운로드는 `docker pull 2555048/delta-motorsport:1.0`으로 가능하다. 단일 이미지를 백엔드와 프론트엔드 서비스에서 각각 실행하도록 Compose를 구성하였다. 최초 실행 시 모델과 데이터 다운로드에 인터넷 연결이 필요할 수 있다.

## 5. 주요 API

| Method | Endpoint | 기능 |
|---|---|---|
| GET | `/api/health` | 백엔드 상태 |
| POST | `/webhook/comment` | 댓글 접수 및 비동기 응답 처리 |
| GET | `/api/comments` | 댓글 처리 결과 |
| GET | `/api/ml/metrics` | 후보 모델 성능 |
| POST | `/api/ml/predict` | 생존 예측 |
| POST | `/api/cnn/classify` | 이미지 분류 |
| POST | `/api/yolo/detect` | 객체 탐지 |
| POST | `/api/rag/upload` | PDF 인덱싱 |
| POST | `/api/rag/ask` | 문서 기반 질의응답 |
| GET | `/api/f1/race` | 경기 데이터 |

## 6. 테스트 및 제한사항

- Docker 컨테이너에서 FastAPI health check 및 Streamlit 화면 확인.
- ML 6개 모델 평가, ResNet-18 고양이 분류(98.66% 모델 점수), YOLO 다중 객체 탐지(14개 탐지 결과), Titanic/MovieLens EDA, PDF RAG(2페이지, 2개 벡터 청크) 테스트 확인.
- Gemini Webhook 댓글 수신 및 답변 표시 확인. Docker에서 새 댓글의 처리 완료 여부는 추가 확인 필요.
- GitHub OAuth 로컬 로그인 및 공개 프로필 표시 확인. Docker 및 외부 배포 환경의 OAuth는 별도 확인 필요.
- FastF1 텔레메트리 데이터는 외부 서비스의 인증 및 응답 상태에 따라 제한될 수 있다. 전략 계산은 가정 기반 시뮬레이션이며 실제 예측을 보장하지 않는다.
- 현재 Docker Compose는 로컬 접속용이다. 외부 공개 배포 시 HTTPS, 콜백 주소, 환경 변수, 요청 제한 및 접근 정책을 별도 구성해야 한다.

## 7. 기술 스택

Python 3.12 · FastAPI · Streamlit · pandas · Plotly · scikit-learn · XGBoost · PyTorch · torchvision · Ultralytics YOLO · LangChain · FAISS · Gemini · FastF1 · Docker · GitHub


## 8. 기능별 구현 및 실행 결과

### 8.1 Gemini 자동 댓글 답변
댓글 ID와 작성자, 내용을 POST 요청으로 전송하고 저장한다. 백그라운드 처리에서 Gemini 답변을 생성하며 Dashboard에서 pending, processing, completed, failed 상태를 확인한다. 아래 화면은 댓글 수신 및 저장된 답변을 보여준다. Docker에서 신규 요청의 완료 여부는 추가 확인이 필요하다.

![Webhook](docs/screenshots/webhook.jpg)
![Comment dashboard](docs/screenshots/gemini.jpg)

### 8.2 Titanic EDA
성별, 객실 등급, 연령 필터를 제공한다. 연령 분포, 객실 등급별 요금, 성별·등급별 생존율을 비교한다. Age 177건, Cabin 687건, Embarked 2건의 결측치를 확인했다. 상관관계는 인과관계를 의미하지 않는다.

![Titanic overview](docs/screenshots/titanic.jpg)
![Survival and missing data](docs/screenshots/titanic-quality.jpg)
![Descriptive statistics](docs/screenshots/titanic-table.jpg)

### 8.3 MovieLens EDA
영화와 평가 데이터를 MovieID로 결합한다. 최소 평가 수 필터를 적용하고 평가 분포, 인기 영화, 평균 평점 순위 및 기술통계를 제공한다. 100건 이상 평가 조건에서 American Beauty (1999)는 3,428건의 평가를 기록했다.

![MovieLens overview](docs/screenshots/movielens.jpg)
![Movie rankings](docs/screenshots/movie-ranking.jpg)
![Data quality](docs/screenshots/movie-quality.jpg)
![Data preview](docs/screenshots/movie-preview.jpg)

### 8.4 CNN 이미지 분류
사전학습 ResNet-18을 이용해 입력 이미지의 클래스를 추론한다. 고양이 테스트 이미지의 분류 결과는 Cat, 모델 점수는 98.66%였다. 단일 이미지의 점수이며 전체 데이터셋 정확도는 아니다.

![ResNet18 result](docs/screenshots/cnn.jpg)

### 8.5 YOLOv8 Nano 객체 탐지
이미지를 업로드하면 객체 클래스, confidence, bounding box를 반환한다. 거리 이미지에서 14개 탐지 결과가 생성되었다. 낮은 confidence의 결과에는 오탐 가능성이 있다.

![YOLO detection](docs/screenshots/yolo.jpg)
![Detection table](docs/screenshots/yolo-table.jpg)

### 8.6 RAG 문서 질의응답
PDF → 텍스트 분할 → 임베딩 → FAISS 검색 → Gemini 답변 생성 순서로 처리한다. 2페이지 문서에서 2개 청크를 생성하였으며, 질문에 대한 답변과 검색된 페이지를 표시한다. 문서에 명시되지 않은 정보는 답변에서 한계를 표시하였다.

![RAG result](docs/screenshots/rag.jpg)

### 8.7 GitHub OAuth
선택적 로그인으로 공개 GitHub 프로필을 표시한다. 로컬 환경에서 로그인 완료를 확인했으며, 게스트도 주요 기능을 사용할 수 있다. 외부 배포 환경에서는 OAuth callback을 별도 등록해야 한다.

![OAuth profile](docs/screenshots/oauth.jpg)

## 9. 평가 요구사항 대응 및 배포

| 요구사항 | 검증 결과 |
|---|---|
| 5개 핵심 AI·데이터 모듈 | 구현 및 주요 실행 화면 확인 |
| FastAPI / Streamlit 연동 | Docker에서 health 및 화면 확인 |
| MVC | 계층 분리 적용, EDA 일부는 View 내부 처리 |
| GitHub | 소스 공개 저장소 |
| Docker Image | 로컬 빌드 및 두 컨테이너 실행 확인 |
| 외부 접속 | 공개 클라우드 URL 별도 구성 필요 |

Docker Hub 이미지 업로드 상태는 저장소의 Tags에서 확인할 수 있다. 공개 배포 시에는 비밀 키를 서버 환경 변수로 설정하고, 공개 API 호출량과 업로드를 제한해야 한다.
