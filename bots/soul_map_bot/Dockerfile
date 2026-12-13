FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd -m app && mkdir /data && chown app /data
COPY bot.py ./
COPY infra ./infra
COPY assets ./assets
ENV DATA_DIR=/data PYTHONUNBUFFERED=1
USER app
VOLUME ["/data"]
CMD ["python", "bot.py"]
