FROM python:3.12-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 libgomp1 && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN python -m pip install --index-url https://download.pytorch.org/whl/cpu torch torchvision && python -m pip install -r requirements.txt && python -m pip check
COPY backend/ backend/
COPY services/ services/
COPY frontend/ frontend/
COPY assets/ assets/
COPY .streamlit/ .streamlit/
COPY train_models.py .
RUN mkdir -p data models .cache
EXPOSE 8001 8501
CMD ["python", "-m", "uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8001"]
