FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY pyproject.toml ./
COPY src ./src
RUN apt-get update \
    && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-eng \
    && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -e '.[test]'

COPY tests ./tests
COPY cases ./cases
COPY scripts ./scripts
COPY alembic.ini ./

CMD ["sh", "-c", "alembic upgrade head && uvicorn sourcery.web:app --host 0.0.0.0 --port 8777"]
