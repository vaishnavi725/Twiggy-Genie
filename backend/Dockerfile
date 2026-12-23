FROM python:3.13-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN apt-get update && apt-get install -y --no-install-recommends curl && rm -rf /var/lib/apt/lists/*

COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

COPY backend/requirements.txt ./requirements.txt
RUN uv pip install --system --no-cache -r requirements.txt

COPY backend/alembic.ini ./alembic.ini
COPY backend/alembic ./alembic
COPY backend/app ./app
COPY data ./data

ENV DATA_DIR=/app/data

EXPOSE 8000

CMD ["sh", "-c", "alembic upgrade head && python -m app.db.seed && python -m app.db.seed_demo_users && uvicorn app.main:app --host 0.0.0.0 --port 8000"]
