FROM python:3.12-slim
WORKDIR /srv
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY agent/ agent/
COPY app/ app/
COPY data/entries/ data/entries/
# Cloud Run sets $PORT. PROVIDER/MODEL/GCP_PROJECT_ID come from --set-env-vars, never baked in.
CMD exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8080}
