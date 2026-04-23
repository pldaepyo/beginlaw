# beginlaw-api — FastAPI MCP 클라이언트 (Phase 1-A 스캐폴드)
FROM python:3.12-slim AS runtime

RUN useradd -u 10001 -m appuser

WORKDIR /app

RUN apt-get update \
 && apt-get install -y --no-install-recommends curl \
 && rm -rf /var/lib/apt/lists/*

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app

USER appuser

ENV PYTHONUNBUFFERED=1
EXPOSE 5040

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD curl -fsS http://localhost:5040/health || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "5040"]
