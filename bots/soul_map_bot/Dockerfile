FROM python:3.12-slim
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends libpango-1.0-0 libpangoft2-1.0-0 fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd -m app && mkdir /data && chown app /data
COPY bot.py ./
COPY infra ./infra
COPY assets ./assets
ENV DATA_DIR=/data PYTHONUNBUFFERED=1
USER app
VOLUME ["/data"]
CMD ["python", "bot.py"]
