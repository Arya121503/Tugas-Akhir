# Alur Apache Airflow

## Peran Airflow dalam Sistem

Airflow berperan sebagai **orkestrator** untuk pipeline training model. Sesuai diagram metodologi DSR, Airflow mengelola alur:

```
Cleaning → Validation → Feature Engineering → Training Model
```

Airflow digunakan agar training bisa berjalan **asinkron** (tidak memblokir web server) dan bisa dijadwalkan otomatis setiap hari.

---

## DAG: `projectta_model_update`

**File:** `airflow/dags/projectta_model_update_dag.py`

```
DAG: projectta_model_update
  Schedule: @daily
  Catchup: False
  Max active runs: 1

  ┌─────────────────────┐     ┌─────────────────────┐
  │   ingest_datasets   │────►│    train_models     │
  │   (BashOperator)    │     │   (BashOperator)    │
  └─────────────────────┘     └─────────────────────┘
```

### Task 1: `ingest_datasets`
```bash
python -m ops.airflow_cli ingest_datasets \
  --tanah-source '${TANAH_DATASET_SOURCE:-}' \
  --bangunan-source '${BANGUNAN_DATASET_SOURCE:-}'
```

- Jika `TANAH_DATASET_SOURCE` / `BANGUNAN_DATASET_SOURCE` di-set → ingest dataset dari path tersebut
- Jika tidak di-set → **noop** (skip ingest, lanjut ke training dengan `latest.csv` yang sudah ada)
- Berguna untuk skenario: dataset sudah diupload via web, Airflow tinggal training

### Task 2: `train_models`
```bash
python -m ops.airflow_cli train_models
```

- Baca `data/datasets/tanah/latest.csv` dan `data/datasets/bangunan/latest.csv`
- Fallback ke `data/raw/Dataset_Tanah_Surabaya.csv` jika `latest.csv` tidak ada
- Latih 4 model (RF, XGB, CatBoost, Voting Regressor)
- Simpan artefak ke `model/{tanah|bangunan}/`

---

## Cara Airflow Dijalankan

### Standalone (development Airflow terpisah)

**File:** `airflow/docker-compose.yaml`

```bash
cd airflow/
docker compose up -d --build
```

Service yang berjalan:
- `postgres` — metadata database Airflow
- `airflow-init` — inisialisasi DB + buat user admin/admin (one-shot)
- `airflow-webserver` — UI Airflow di port 8080
- `airflow-scheduler` — eksekutor DAG

> **Catatan:** Mode standalone menggunakan network `projectta-net` yang harus sudah dibuat oleh `docker-compose.web.yaml`. Jalankan web-only dulu sebelum Airflow standalone.

### Full Stack (terintegrasi dengan web)

**File:** `docker-compose.full.yaml`

```bash
docker compose -f docker-compose.full.yaml up -d --build
```

Semua service (MySQL, Flask, Postgres, Airflow) berjalan dalam satu compose file dan satu network.

---

## Dockerfile Airflow

**File:** `airflow/Dockerfile`

```dockerfile
FROM apache/airflow:2.9.3-python3.11

USER root
# libgomp1 dibutuhkan oleh XGBoost dan CatBoost (OpenMP runtime)
RUN apt-get install -y --no-install-recommends libgomp1

USER airflow
COPY requirements-airflow.txt /requirements-airflow.txt
RUN pip install --no-cache-dir -r /requirements-airflow.txt
```

**File:** `airflow/requirements-airflow.txt`
```
pandas==2.3.1
numpy==2.3.2
scikit-learn==1.7.1
xgboost==3.0.2
catboost==1.2.8
joblib==1.5.1
```

Versi di-pin sama dengan `requirements.txt` Flask untuk memastikan konsistensi artefak model (file `.pkl` yang dibuat Airflow bisa dibaca Flask dan sebaliknya).

---

## Integrasi Flask → Airflow

### Trigger DAG via REST API

**File:** `app/airflow_trigger.py`

```python
trigger_dag_run(
    base_url="http://airflow-webserver:8080",
    dag_id="projectta_model_update",
    username="admin",
    password="admin",
    conf={
        "source": "web_upload",
        "uploaded_files": ["tanah", "bangunan"],
    }
)
```

Implementasi menggunakan `urllib.request` (pure Python stdlib, tanpa dependency tambahan):
```
POST http://airflow-webserver:8080/api/v1/dags/projectta_model_update/dagRuns
Authorization: Basic YWRtaW46YWRtaW4=  (base64 admin:admin)
Content-Type: application/json
Body: {"conf": {"source": "web_upload", ...}}
```

### Feature Flag

Trigger Airflow hanya aktif jika env var di-set:
```
AIRFLOW_TRIGGER_ENABLED=true   → trigger Airflow setelah upload
AIRFLOW_TRIGGER_ENABLED=false  → tidak trigger (training manual)
```

Ini memungkinkan deployment web-only tanpa Airflow tetap berfungsi penuh.

---

## Shared Volume — Kunci Integrasi

Flask dan Airflow **berbagi filesystem** yang sama:

| Container | Mount | Host Path |
|---|---|---|
| Flask (`web`) | `/app/data` | `./data` |
| Flask (`web`) | `/app/model` | `./model` |
| Airflow | `/opt/airflow/project` | `./` (project root) |

Karena Airflow mount seluruh project root, path di dalam Airflow adalah:
- Dataset: `/opt/airflow/project/data/datasets/tanah/latest.csv`
- Model output: `/opt/airflow/project/model/tanah/`

Ini adalah folder yang **sama** dengan yang diakses Flask di `/app/data/` dan `/app/model/`.

---

## Konfigurasi Environment Airflow

| Variable | Nilai | Keterangan |
|---|---|---|
| `AIRFLOW__CORE__EXECUTOR` | `LocalExecutor` | Eksekusi task di proses lokal (tidak butuh Celery/K8s) |
| `AIRFLOW__DATABASE__SQL_ALCHEMY_CONN` | `postgresql+psycopg2://airflow:airflow@postgres/airflow` | Koneksi ke PostgreSQL |
| `AIRFLOW__CORE__LOAD_EXAMPLES` | `false` | Tidak load DAG contoh bawaan Airflow |
| `AIRFLOW__CORE__DAGS_ARE_PAUSED_AT_CREATION` | `true` | DAG baru tidak langsung aktif |
| `PROJECT_DIR` | `/opt/airflow/project` | Path project root di dalam container |
| `PYTHONPATH` | `/opt/airflow/project` | Agar `import ops.model_trainer` bisa berjalan |

---

## Alur Lengkap dengan Airflow

```
1. Admin upload CSV via web
        │
        ▼
2. Flask: ingest_dataset() → data/datasets/*/latest.csv diupdate
        │
        ▼
3. Flask: trigger_dag_run() → POST ke Airflow REST API
        │
        ▼
4. Airflow Scheduler menerima trigger
        │
        ▼
5. Task: ingest_datasets (noop jika source tidak di-set)
        │
        ▼
6. Task: train_models
        ├── Baca data/datasets/tanah/latest.csv
        ├── Baca data/datasets/bangunan/latest.csv
        ├── Latih 4 model (RF, XGB, CatBoost, Voting)
        └── Simpan artefak ke model/{tanah|bangunan}/
        │
        ▼
7. Admin klik "Reload Model" di UI
        │
        ▼
8. Flask: prediction_system.reload_models()
        └── Load model terbaru dari disk ke memori
```

---

## Akses Airflow UI

Setelah container berjalan:
- URL: `http://localhost:8080`
- Username: `admin`
- Password: `admin`

Di UI Airflow, kamu bisa:
- Melihat status DAG run (sukses/gagal)
- Membaca log setiap task
- Trigger DAG manual
- Melihat jadwal eksekusi berikutnya
