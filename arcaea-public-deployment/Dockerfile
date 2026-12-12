FROM python:3.12-slim-bookworm

ARG PIP_INDEX_URL=https://pypi.tuna.tsinghua.edu.cn/simple

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    ARCAEA_SERVER_CONFIG=/config/config.py

WORKDIR /app

COPY ["app/latest version/", "./"]

RUN pip install --no-cache-dir \
    --index-url "${PIP_INDEX_URL}" \
    -r requirements.txt "gunicorn>=22,<24"

RUN groupadd --gid 10001 arcaea \
    && useradd --uid 10001 --gid arcaea --no-create-home --shell /usr/sbin/nologin arcaea \
    && mkdir -p /data/backup /logs \
    && chown -R 10001:10001 /app /data /logs

USER 10001:10001

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/', timeout=3)"]

CMD ["python", "main.py"]
