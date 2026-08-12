FROM python:3.11-slim

WORKDIR /app

# Build deps untuk mysqlclient + runtime deps untuk xgboost/catboost
RUN apt-get update \
  && apt-get install -y --no-install-recommends \
       libgomp1 \
       default-libmysqlclient-dev \
       pkg-config \
       gcc \
  && apt-get clean \
  && rm -rf /var/lib/apt/lists/*

COPY requirements.txt /app/requirements.txt

RUN pip install --no-cache-dir -r /app/requirements.txt

COPY . /app

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONPATH=/app

EXPOSE 5000

# Buat folder yang dibutuhkan saat runtime (jika belum ada dari volume mount)
RUN mkdir -p /app/data/raw /app/data/datasets/tanah /app/data/datasets/bangunan \
             /app/model/tanah /app/model/bangunan \
             /app/uploads /app/logs /app/data/scraped \
             /app/app/static/data/njop_versions

# Pastikan entrypoint bisa dieksekusi
RUN chmod +x /app/docker/entrypoint.sh

# Gunakan entrypoint yang seed admin dulu baru jalankan gunicorn
CMD ["/app/docker/entrypoint.sh"]
