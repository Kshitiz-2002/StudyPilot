# Stage 1 installs packages. Stage 2 copies only the result, without pip's leftovers.
FROM python:3.11-slim AS packages
WORKDIR /build
COPY requirements.txt .
RUN python -m venv /venv && /venv/bin/pip install --no-cache-dir -r requirements.txt

FROM python:3.11-slim
RUN useradd --system --no-create-home app
WORKDIR /srv
COPY --from=packages /venv /venv
COPY alembic.ini .
COPY alembic alembic
COPY app app
ENV PATH=/venv/bin:$PATH PYTHONUNBUFFERED=1
# Not root, so a bug in the app can't change the system inside the container.
USER app
EXPOSE 8000
# One process, because the rate limit is counted in memory.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
