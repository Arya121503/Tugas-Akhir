# Alur Docker

## Dua Mode Deployment

### Mode 1: Web-Only (tanpa Airflow)

Digunakan untuk development atau deployment sederhana. Training model dilakukan manual melalui UI admin.

```bash
docker compose -f docker-compose.web.yaml up -d --build
```

**Service yang berjalan:**

```
┌──────────────────────────────────────────────────┐
│  Network: projectta-net                          │
│                                                  │
│  mysql (MySQL 8.0)                               │
│    port: 3307:3306 (host:container)              │
│    volume: mysql-data (persistent)               │
│    init: docker/mysql-init/01_init.sql           │
│    healthcheck: mysqladmin ping                  │
│         │                                        │
│         │ depends_on (healthy)                   │
│         ▼                                        │
│  web (Flask/Gunicorn)                            │
│    port: 5000:5000                               │
│    volume: ./data, ./model, ./uploads            │
│    entrypoint: docker/entrypoint.sh              │
└──────────────────────────────────────────────────┘
```

**Environment variables web-only:**
```
AIRFLOW_TRIGGER_ENABLED=false   ← training manual, bukan via Airflow
MYSQL_HOST=mysql                ← nama service Docker, bukan localhost
MYSQL_PORT=3306
MYSQL_USER=root
MYSQL_PASSWORD=root
MYSQL_DB=db_kp
```

---

### Mode 2: Full Stack (dengan Airflow)

Digunakan untuk production. Upload dataset otomatis men-trigger Airflow DAG untuk training.

```bash
docker compose -f docker-compose.full.yaml up -d --build
```

**Service yang berjalan:**

```
┌──────────────────────────────────────────────────────────────┐
│  Network: projectta-net                                      │
│                                                              │
│  mysql (MySQL 8.0)          postgres (PostgreSQL 14)         │
│  port: 3307:3306            (internal only)                  │
│       │                           │                          │
│       │ depends_on                │ depends_on               │
│       ▼                           ▼                          │
│  web (Flask :5000)         airflow-init (one-shot)           │
│  AIRFLOW_TRIGGER_ENABLED=true      │                         │
│       │                           │ service_completed        │
│       │ HTTP REST API             ▼                          │
│       └──────────────► airflow-webserver (:8080)             │
│                         airflow-scheduler                    │
│                                                              │
│  Shared volume: ./ → /opt/airflow/project                    │
│  (Flask dan Airflow baca/tulis folder yang sama)             │
└──────────────────────────────────────────────────────────────┘
```

**Environment variables full stack (web service):**
```
AIRFLOW_TRIGGER_ENABLED=true
AIRFLOW_BASE_URL=http://airflow-webserver:8080
AIRFLOW_USERNAME=admin
AIRFLOW_PASSWORD=admin
AIRFLOW_DAG_ID=projectta_model_update
```

---

## Dockerfile Flask App

**File:** `Dockerfile`

```dockerfile
FROM python:3.11-slim

WORKDIR /app

# Build deps: mysqlclient butuh libmysqlclient-dev + gcc untuk compile dari source
# Runtime deps: libgomp1 untuk XGBoost/CatBoost (OpenMP)
RUN apt-get install -y libgomp1 default-libmysqlclient-dev pkg-config gcc

COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

COPY . /app

ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/app

# Buat folder runtime (jika belum ada dari volume mount)
RUN mkdir -p /app/data/raw /app/data/datasets/tanah /app/data/datasets/bangunan \
             /app/model/tanah /app/model/bangunan /app/uploads /app/logs

RUN chmod +x /app/docker/entrypoint.sh

CMD ["/app/docker/entrypoint.sh"]
```

**Kenapa `default-libmysqlclient-dev` dibutuhkan?**
`Flask-MySQLdb` bergantung pada `mysqlclient` yang harus di-compile dari source di Linux. Tanpa library ini, `pip install` akan gagal dengan error `Can not find valid pkg-config name`.

---

## Startup Sequence Flask Container

Setiap kali container web dimulai, urutan eksekusinya adalah:

```
docker run → /app/docker/entrypoint.sh
    │
    ├── 1. python /app/docker/seed_admin.py
    │       │
    │       ├── wait_for_db()
    │       │     └── Retry 30x (tiap 2 detik) sampai MySQL menerima koneksi
    │       │         Jika gagal semua → exit(1)
    │       │
    │       └── seed_admin()
    │             ├── CREATE TABLE IF NOT EXISTS users (...)
    │             ├── SELECT id FROM users WHERE email = 'admin@telkom.co.id'
    │             └── Jika belum ada → INSERT admin dengan password hash
    │
    └── 2. exec gunicorn -b 0.0.0.0:5000 run:app
              --workers 2
              --threads 4
              --timeout 120
```

**Kenapa seed dijalankan setiap startup?**
Karena `CREATE TABLE IF NOT EXISTS` dan `INSERT ... WHERE NOT EXISTS` bersifat idempotent — aman dijalankan berulang kali. Jika admin sudah ada, tidak ada yang berubah.

---

## MySQL Init Script

**File:** `docker/mysql-init/01_init.sql`

Script ini dijalankan **otomatis oleh MySQL container** saat volume `mysql-data` pertama kali dibuat (fresh install). Jika volume sudah ada, script ini tidak dijalankan ulang.

```sql
CREATE DATABASE IF NOT EXISTS db_kp CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE db_kp;

CREATE TABLE IF NOT EXISTS users (
    id          INT AUTO_INCREMENT PRIMARY KEY,
    name        VARCHAR(100)  NOT NULL,
    email       VARCHAR(150)  NOT NULL UNIQUE,
    password    VARCHAR(255)  NOT NULL,
    role        ENUM('admin','pengguna') NOT NULL DEFAULT 'pengguna',
    phone       VARCHAR(20)   DEFAULT NULL,
    address     TEXT          DEFAULT NULL,
    created_at  DATETIME      DEFAULT CURRENT_TIMESTAMP,
    updated_at  DATETIME      DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
```

**Kenapa tabel `users` tidak dibuat oleh SQLAlchemy?**
Tabel `users` menggunakan raw SQL di `routes.py` (bukan SQLAlchemy model), sehingga `db.create_all()` tidak mengetahui keberadaannya. Tabel lain (`rental_assets`, `rental_requests`, dll.) dibuat oleh SQLAlchemy saat app startup.

---

## Seed Admin

**File:** `docker/seed_admin.py`

Membuat akun admin default jika belum ada. Credentials bisa dikustomisasi via environment variables:

| Env Var | Default |
|---|---|
| `ADMIN_EMAIL` | `admin@telkom.co.id` |
| `ADMIN_PASSWORD` | `admin123` |
| `ADMIN_NAME` | `Admin Telkom` |

Password di-hash menggunakan `werkzeug.security.generate_password_hash` — format yang sama dengan yang digunakan saat login.

---

## Volume Mounts

| Host Path | Container Path | Keterangan |
|---|---|---|
| `./data` | `/app/data` | Dataset CSV (raw + versioned) |
| `./model` | `/app/model` | Artefak model ML (*.pkl, metadata JSON) |
| `./uploads` | `/app/uploads` | File upload temporary |
| `./docker/mysql-init` | `/docker-entrypoint-initdb.d` | SQL init script MySQL |
| `./` | `/opt/airflow/project` | Project root untuk Airflow (full stack) |

**Penting:** `./data` dan `./model` di-mount agar artefak tidak hilang saat container di-rebuild. Tanpa mount ini, setiap `docker compose up --build` akan kehilangan semua model yang sudah dilatih.

---

## Perintah Berguna

```bash
# Jalankan web-only
docker compose -f docker-compose.web.yaml up -d --build

# Jalankan full stack
docker compose -f docker-compose.full.yaml up -d --build

# Lihat log web container
docker compose -f docker-compose.web.yaml logs web -f

# Lihat log MySQL
docker compose -f docker-compose.web.yaml logs mysql -f

# Stop semua container
docker compose -f docker-compose.web.yaml down

# Stop dan hapus volume (HATI-HATI: data MySQL hilang)
docker compose -f docker-compose.web.yaml down -v

# Rebuild image tanpa cache (setelah perubahan kode)
docker compose -f docker-compose.web.yaml build --no-cache web

# Masuk ke shell container web
docker compose -f docker-compose.web.yaml exec web bash

# Jalankan training manual dari dalam container
docker compose -f docker-compose.web.yaml exec web python -c "
from ops.model_trainer import ModelTrainer
from pathlib import Path
trainer = ModelTrainer(project_root=Path('/app'))
results = trainer.train_from_files(
    tanah_csv='/app/data/datasets/tanah/latest.csv',
    bangunan_csv='/app/data/datasets/bangunan/latest.csv',
)
print(results)
"
```

---

## Troubleshooting

### Port 3306 sudah dipakai
MySQL lokal Windows menggunakan port 3306. Docker MySQL di-map ke port **3307** di host:
```
ports: "3307:3306"
```
Untuk koneksi dari host (misal MySQL Workbench): gunakan port 3307.
Untuk koneksi antar container: tetap gunakan port 3306 (internal Docker network).

### Container web gagal start karena MySQL belum ready
`seed_admin.py` sudah menangani ini dengan `wait_for_db()` yang retry 30x. Tapi jika MySQL sangat lambat, tambah `retries` di healthcheck:
```yaml
healthcheck:
  retries: 15  # naikkan dari 10
```

### Model tidak ter-load setelah rebuild
Pastikan volume `./model` sudah di-mount. Cek dengan:
```bash
docker compose -f docker-compose.web.yaml exec web ls /app/model/tanah/
```
