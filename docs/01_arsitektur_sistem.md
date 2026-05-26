# Arsitektur Sistem

## Gambaran Besar

ProjectTA adalah sistem prediksi harga sewa properti (tanah dan bangunan) di Surabaya yang dibangun menggunakan metodologi **Design Science Research (DSR)**. Sistem terdiri dari tiga lapisan utama:

1. **Web App (Flask)** — antarmuka pengguna dan API
2. **ML Pipeline (ops/)** — training model dan versioning dataset
3. **Orkestrasi (Airflow)** — penjadwalan training otomatis

---

## Struktur Folder

```
projectTA/
│
├── app/                            # Flask application package
│   ├── __init__.py                 # App factory, inisialisasi extension, register blueprint
│   ├── prediction_system.py        # Core ML engine — load model, prediksi
│   ├── routes.py                   # Route utama: login, register, dashboard admin
│   ├── routes_admin.py             # Route khusus admin
│   ├── routes_prediction.py        # Blueprint /prediction/* — upload, train, predict
│   ├── airflow_trigger.py          # HTTP client untuk trigger Airflow DAG via REST API
│   ├── models_sqlalchemy.py        # ORM model: RentalAsset, RentalRequest
│   ├── models_rental_transaction.py
│   ├── models_user_notification.py
│   ├── static/                     # CSS, JS, data JSON (njop, population)
│   └── templates/                  # Jinja2 HTML templates
│
├── ops/                            # ML operations layer (dipakai Flask + Airflow)
│   ├── model_trainer.py            # ModelTrainer — training 4 model DSR
│   ├── dataset_registry.py         # Versioning dataset (ingest, list, set_latest)
│   └── airflow_cli.py              # CLI entry point untuk Airflow BashOperator
│
├── airflow/                        # Airflow standalone setup
│   ├── dags/
│   │   └── projectta_model_update_dag.py   # DAG: ingest_datasets >> train_models
│   ├── Dockerfile                  # apache/airflow:2.9.3-python3.11 + ML deps
│   ├── requirements-airflow.txt    # pandas, numpy, sklearn, xgboost, catboost, joblib
│   ├── docker-compose.yaml         # Airflow-only compose (standalone/development)
│   ├── logs/                       # Log Airflow task (di-mount dari container)
│   └── plugins/                    # Airflow plugins (kosong, placeholder)
│
├── docker/                         # Helper scripts untuk Docker
│   ├── entrypoint.sh               # Startup: seed_admin.py → gunicorn
│   ├── seed_admin.py               # Buat user admin default di MySQL
│   └── mysql-init/
│       └── 01_init.sql             # DDL otomatis: CREATE DATABASE + CREATE TABLE users
│
├── model/                          # Artefak model ML (di-persist via volume mount)
│   ├── tanah/                      # rental_price_model_*.pkl, scaler_*.pkl, dll.
│   └── bangunan/
│
├── data/                           # Data (di-persist via volume mount)
│   ├── raw/                        # CSV upload sementara dari form
│   └── datasets/
│       ├── tanah/                  # latest.csv + versioned CSVs + latest.json
│       └── bangunan/
│
├── uploads/                        # File upload temporary
├── logs/                           # Log aplikasi
│
├── Dockerfile                      # Flask app image (python:3.11-slim)
├── docker-compose.web.yaml         # Mode web-only: MySQL + Flask
├── docker-compose.full.yaml        # Mode full stack: MySQL + Flask + Airflow + Postgres
├── requirements.txt                # Semua dependency Flask + ML (versi di-pin)
├── config.py                       # Config class (baca env vars)
├── run.py                          # Entry point Flask (dipakai gunicorn)
└── .env.example                    # Template environment variables
```

---

## Koneksi Antar Komponen

```
┌─────────────────────────────────────────────────────────────┐
│                        Flask App (app/)                      │
│                                                             │
│  routes_prediction.py                                       │
│    ├── upload CSV ──────────────► ops/dataset_registry.py   │
│    ├── train langsung ──────────► ops/model_trainer.py      │
│    ├── trigger Airflow ─────────► app/airflow_trigger.py    │
│    └── prediksi ───────────────► app/prediction_system.py   │
│                                         │                   │
│                                    load model/*.pkl         │
└─────────────────────────────────────────────────────────────┘
                              │
                    AIRFLOW_TRIGGER_ENABLED=true
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                    Apache Airflow                            │
│                                                             │
│  DAG: projectta_model_update                                │
│    task: ingest_datasets ──► ops/airflow_cli.py             │
│    task: train_models    ──► ops/airflow_cli.py             │
│                                    │                        │
│                          ops/model_trainer.py               │
└─────────────────────────────────────────────────────────────┘
                              │
                    Shared volume (host filesystem)
                              │
                    data/datasets/*/latest.csv  ← "kontrak" antara Flask dan Airflow
                    model/{tanah|bangunan}/*.pkl ← hasil training
```

### Titik Kritis: Shared Volume

Flask dan Airflow **membaca dan menulis folder yang sama** di host:
- Flask menulis → `data/datasets/*/latest.csv` (setelah upload)
- Airflow membaca → `data/datasets/*/latest.csv` (saat training)
- Airflow menulis → `model/{tanah|bangunan}/*.pkl` (hasil training)
- Flask membaca → `model/{tanah|bangunan}/*.pkl` (saat prediksi)

---

## Database

Sistem menggunakan **dua database** yang berbeda:

| Database | Engine | Digunakan untuk |
|---|---|---|
| `db_kp` | MySQL 8.0 | Data aplikasi (users, rental_assets, rental_requests, transactions) |
| `airflow` | PostgreSQL 14 | Metadata Airflow (DAG runs, task instances, logs) |

### Tabel di MySQL (`db_kp`)

| Tabel | Dibuat oleh | Keterangan |
|---|---|---|
| `users` | `docker/mysql-init/01_init.sql` + `seed_admin.py` | Login admin/pengguna |
| `rental_assets` | SQLAlchemy `db.create_all()` | Aset properti yang disewakan |
| `rental_requests` | SQLAlchemy `db.create_all()` | Permintaan sewa dari pengguna |
| `rental_transactions` | SQLAlchemy `db.create_all()` | Transaksi sewa aktif |
| `user_notifications` | SQLAlchemy `db.create_all()` | Notifikasi pengguna |

---

## Metodologi DSR — Pembangunan Model

Sesuai diagram metodologi DSR, sistem membangun **4 model** untuk setiap tipe properti:

```
Data (latest.csv)
    │
    ▼
Cleaning → Validation → Feature Engineering
    │
    ▼
┌─────────────────────────────────────────┐
│         Pembangunan Model               │
│                                         │
│  Random Forest  ─┐                      │
│  XGBoost        ─┼─► Voting Regressor  │ ← Model Utama
│  CatBoost       ─┘                      │
└─────────────────────────────────────────┘
    │
    ▼
Evaluasi: RMSE, MAE, MAPE, R²
```

Model yang **disimpan ke disk** adalah Voting Regressor, tapi metadata menyimpan perbandingan performa semua 4 model.
