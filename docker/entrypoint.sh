#!/bin/bash
set -e

echo "[entrypoint] Menjalankan seed admin..."
python /app/docker/seed_admin.py

echo "[entrypoint] Memulai gunicorn..."
exec gunicorn -b 0.0.0.0:5000 run:app --workers 2 --threads 4 --timeout 120
