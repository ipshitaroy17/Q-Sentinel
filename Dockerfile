FROM python:3.13-slim

ENV HOST=0.0.0.0 \
    PORT=8000 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app
COPY requirements-web.txt .
RUN python -m pip install --no-cache-dir --only-binary=:all: -r requirements-web.txt \
    && python -m pip check \
    && useradd --system --uid 10001 --user-group --no-create-home --shell /usr/sbin/nologin qsentinel

COPY app.py serve.py ./
COPY src/q_sentinel/ ./src/q_sentinel/
COPY web/ ./web/
COPY outputs/day8/ ./outputs/day8/

USER 10001:10001
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=30s \
    CMD ["python", "-c", "import os, urllib.request; urllib.request.urlopen('http://127.0.0.1:' + os.environ['PORT'] + '/api/health', timeout=3).close()"]
CMD ["python", "serve.py"]
