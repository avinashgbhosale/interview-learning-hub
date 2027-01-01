FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 LEARNING_HUB_DATA=/data
WORKDIR /app

COPY pyproject.toml README.md ./
COPY learning_hub ./learning_hub
RUN pip install --no-cache-dir . \
    && useradd --create-home hub \
    && mkdir /data && chown hub /data

USER hub
VOLUME /data
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health')"
CMD ["python", "-m", "learning_hub", "--host", "0.0.0.0", "--port", "8000"]
