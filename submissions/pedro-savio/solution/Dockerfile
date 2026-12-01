FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY leadscorer ./leadscorer
COPY data ./data

# A plataforma define PORT; localmente cai em 8000.
CMD ["sh", "-c", "python -m uvicorn leadscorer.api:app --host 0.0.0.0 --port ${PORT:-8000}"]
