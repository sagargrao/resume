FROM python:3.11-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends nodejs npm && rm -rf /var/lib/apt/lists/*

COPY frontend/package*.json /app/frontend/
RUN cd /app/frontend && npm ci

COPY frontend /app/frontend
RUN cd /app/frontend && npm run build

COPY backend/requirements.txt /app/backend/requirements.txt
RUN pip install --no-cache-dir -r /app/backend/requirements.txt

COPY backend /app/backend
COPY ml /app/ml
COPY datasets /app/datasets

RUN mkdir -p /app/backend/dist && cp -R /app/frontend/dist/. /app/backend/dist/

ENV PYTHONUNBUFFERED=1
ENV DATABASE_URL_OVERRIDE=sqlite:////app/data/resumeai.db
ENV UPLOAD_DIR=/app/data/uploads

RUN mkdir -p /app/data /app/data/uploads

CMD ["sh", "-c", "cd /app/backend && uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-10000}"]
