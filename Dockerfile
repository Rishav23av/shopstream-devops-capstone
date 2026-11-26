# ShopStream - hardened, non-root container image
FROM python:3.12-slim

ARG APP_VERSION=1.0.0
ENV APP_VERSION=${APP_VERSION} \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app

# non-root user (defense in depth)
RUN groupadd -g 10001 appgroup && \
    useradd  -u 10001 -g appgroup -m -s /usr/sbin/nologin appuser

WORKDIR /app

COPY app/requirements.txt /app/app/requirements.txt
RUN pip install --no-cache-dir -r /app/app/requirements.txt

COPY app/ /app/app/

RUN mkdir -p /data && chown -R appuser:appgroup /data /app
ENV DB_PATH=/data/shopstream.db

USER appuser
EXPOSE 5000

HEALTHCHECK --interval=15s --timeout=3s --retries=3 \
  CMD python3 -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:5000/health').status==200 else 1)"

CMD ["python3", "app/app.py"]
