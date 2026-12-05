# One file, three stages: "base" is shared, "dev" adds the test tools, "prod" is what runs.
FROM python:3.13-slim AS base

# logs appear at once, and no .pyc files are written
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1

WORKDIR /code

# a normal user for the app; 1000 is the usual first user id on Linux
RUN useradd --create-home --uid 1000 app

# packages first: this layer is rebuilt only when requirements.txt changes
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# the one folder the app writes to
RUN mkdir uploads && chown app:app uploads


FROM base AS dev
COPY requirements-dev.txt .
RUN pip install --no-cache-dir -r requirements-dev.txt
COPY . .
USER app
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--reload", "--reload-dir", "app"]


# the last stage is the default: a plain "docker build ." gives this one
FROM base AS prod
COPY alembic.ini .
COPY alembic ./alembic
COPY app ./app
USER app
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
