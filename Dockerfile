FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=. \
    PORT=8000

WORKDIR /app

COPY requirements-prod.txt .
RUN pip install --no-cache-dir -r requirements-prod.txt

COPY api/ ./api/
COPY src/ ./src/
COPY scripts/ ./scripts/
COPY data/processed/.gitkeep ./data/processed/.gitkeep

EXPOSE 8000

# Single worker required for in-memory rate limiter & agent session cache
CMD ["sh", "-c", "python scripts/fetch_artifacts.py && uvicorn api.main:app --host 0.0.0.0 --port ${PORT:-8000} --workers 1"]
