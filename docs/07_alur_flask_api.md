# Alur Flask API

## Struktur Aplikasi Flask

**File:** `app/__init__.py`

```python
create_app()
  ├── Baca config dari env vars (SECRET_KEY, MYSQL_HOST, PORT, USER, PASSWORD, DB)
  ├── SQLAlchemy URI: mysql+pymysql://{user}:{pass}@{host}:{port}/{db}
  ├── Init extensions: MySQL (Flask-MySQLdb), SQLAlchemy, Flask-Migrate
  ├── Register blueprints:
  │     ├── main          → routes.py         (prefix: /)
  │     ├── admin_routes  → routes_admin.py   (prefix: /)
  │     └── prediction_bp → routes_prediction.py (prefix: /prediction)
  └── db.create_all() → buat tabel SQLAlchemy jika belum ada
```

---

## Blueprint: `main` (routes.py)

### Autentikasi

| Route | Method | Keterangan |
|---|---|---|
| `/` | GET | Redirect ke login atau dashboard |
| `/login` | GET, POST | Form login — hanya admin yang bisa masuk |
| `/register` | GET, POST | Daftarkan user baru (hanya admin yang bisa akses) |
| `/logout` | GET | Clear session, redirect ke login |

**Alur Login:**
```
POST /login
  ├── Ambil email + password dari form
  ├── SELECT id, name, password, role, ... FROM users WHERE email = :email
  ├── check_password_hash(user.password, input_password)
  ├── Validasi role == 'admin' (hanya admin yang bisa login)
  └── Set session: user_id, user_name, role, user_email, dll.
```

### Dashboard Admin

| Route | Method | Keterangan |
|---|---|---|
| `/admin-dashboard` | GET | Dashboard utama dengan statistik |
| `/admin-dashboard/sewakan-aset` | GET | Redirect ke halaman aset sewa |

**Data yang ditampilkan di dashboard:**
- Total aset, aset tersedia, aset disewa
- Pending requests, monthly revenue, occupancy rate
- Total users, avg rental price, active renters
- Expiring contracts, renewal rate

### API Visualisasi

| Route | Method | Keterangan |
|---|---|---|
| `/api/visualization/stats` | GET | Statistik umum untuk chart |
| `/api/visualization/main-chart` | GET | Data chart utama per kecamatan |
| `/api/visualization/location-analysis` | GET | Analisis per lokasi |

---

## Blueprint: `prediction_bp` (routes_prediction.py)

Prefix: `/prediction`

### Prediksi Harga

| Route | Method | Auth | Keterangan |
|---|---|---|---|
| `/predict_land_price` | POST | - | Prediksi harga sewa tanah |
| `/predict_building_price` | POST | - | Prediksi harga sewa bangunan |

**Validasi input prediksi tanah:**
```python
# String fields (wajib tidak kosong)
kecamatan, sertifikat, jenis_zona, aksesibilitas, tingkat_keamanan

# Numeric fields (wajib > 0)
njop: float > 0
luas_tanah: float > 0
kepadatan_penduduk: float > 0
```

**Validasi input prediksi bangunan:**
```python
# String fields
kecamatan, sertifikat, jenis_zona, aksesibilitas

# Numeric fields
njop: float > 0
luas_tanah: float > 0
luas_bangunan: float > 0
jumlah_lantai: int, 1 ≤ x ≤ 10
```

---

### Manajemen Dataset

| Route | Method | Auth | Keterangan |
|---|---|---|---|
| `/update_prediction_models` | POST | Admin | Upload CSV + ingest ke registry |
| `/dataset_versions` | GET | Admin | List semua versi dataset |
| `/set_active_dataset` | POST | Admin | Ganti versi dataset aktif |

**Alur upload dataset:**
```
POST /prediction/update_prediction_models
  multipart/form-data: tanah_file, bangunan_file
        │
        ├── _require_admin() → cek session role == 'admin'
        │
        ├── Untuk setiap file yang diupload:
        │     ├── Simpan ke data/raw/{type}_data_{ts}.csv
        │     └── ingest_dataset() → versioned + update latest.csv
        │
        └── Jika AIRFLOW_TRIGGER_ENABLED=true:
              trigger_dag_run() → Airflow akan training
            Jika false:
              Return success (admin training manual via /train_models_from_active)
```

**Response upload:**
```json
{
  "success": true,
  "tanah": {
    "status": "uploaded",
    "dataset_registry": {
      "timestamp": "20260525_085006",
      "sha256": "abc123...",
      "versioned_path": "data/datasets/tanah/20260525_085006_abc123.csv"
    },
    "message": "File tanah berhasil diunggah."
  },
  "airflow": {
    "success": true,
    "status": 200,
    "response": {"dag_run_id": "manual__2026-05-25T08:50:06+00:00"}
  }
}
```

---

### Training Model

| Route | Method | Auth | Keterangan |
|---|---|---|---|
| `/train_models_from_active` | POST | Admin | Training dari latest.csv |
| `/reload_models` | POST | - | Reload model dari disk ke memori |

**Alur training dari active dataset:**
```
POST /prediction/train_models_from_active
        │
        ├── _require_admin()
        ├── Cek latest_dataset_path('tanah') dan latest_dataset_path('bangunan')
        ├── ModelTrainer.train_from_files(tanah_csv, bangunan_csv)
        │     └── Latih 4 model → simpan Voting Regressor
        ├── prediction_system.reload_models()  ← model baru langsung aktif
        └── Return {success, models_trained, model_status}
```

**Response training:**
```json
{
  "success": true,
  "message": "Training selesai. 2 model diperbarui.",
  "models_trained": [
    {
      "model_type": "tanah",
      "timestamp": "20260525_085006",
      "performance": {"test_r2": 0.9122, "test_mape": 0.1438, ...},
      "model_comparison": {
        "random_forest": {"r2": 0.9007, ...},
        "xgboost": {"r2": 0.8982, ...},
        "catboost": {"r2": 0.9273, ...},
        "voting": {"r2": 0.9122, ...}
      }
    }
  ],
  "model_status": { ... }
}
```

---

### Status Model

| Route | Method | Auth | Keterangan |
|---|---|---|---|
| `/model_status` | GET | - | Status model yang sedang aktif |
| `/get_prediction_stats` | GET | - | Alias untuk model_status |

---

## Middleware: `_require_admin()`

Semua endpoint yang membutuhkan autentikasi admin menggunakan helper ini:

```python
def _require_admin():
    if 'user_id' not in session or session.get('role') != 'admin':
        return jsonify({'success': False, 'error': 'Unauthorized'}), 401
    return None
```

Penggunaan:
```python
@prediction_bp.route('/train_models_from_active', methods=['POST'])
def train_models_from_active():
    unauthorized = _require_admin()
    if unauthorized:
        return unauthorized
    # ... lanjut proses
```

---

## Kompatibilitas MySQL

`routes.py` menggunakan raw SQL dengan `db.session.execute(text(...))` dari SQLAlchemy, bukan `mysql.connection.cursor()` dari Flask-MySQLdb. Ada compatibility layer untuk menangani ini:

```python
class MySQLCursor:
    def execute(self, query, params=None):
        # Konversi %s placeholder ke :param0, :param1, ...
        # Eksekusi via db.session.execute(text(new_query), param_dict)
```

Ini memungkinkan kode lama yang menggunakan sintaks `%s` tetap berjalan dengan SQLAlchemy.

---

## Environment Variables yang Dipakai Flask

| Variable | Default | Keterangan |
|---|---|---|
| `SECRET_KEY` | `telkom-dashboard-secret` | Flask session secret |
| `MYSQL_HOST` | `localhost` | Host MySQL (gunakan `mysql` di Docker) |
| `MYSQL_PORT` | `3306` | Port MySQL |
| `MYSQL_USER` | `root` | Username MySQL |
| `MYSQL_PASSWORD` | `` | Password MySQL |
| `MYSQL_DB` | `db_kp` | Nama database |
| `FLASK_ENV` | `development` | Mode Flask |
| `FLASK_DEBUG` | `True` | Debug mode |
| `PYTHONPATH` | - | Harus di-set ke `/app` di Docker |
| `AIRFLOW_TRIGGER_ENABLED` | `false` | Aktifkan trigger Airflow setelah upload |
| `AIRFLOW_BASE_URL` | `http://localhost:8080` | URL Airflow webserver |
| `AIRFLOW_USERNAME` | `admin` | Username Airflow |
| `AIRFLOW_PASSWORD` | `admin` | Password Airflow |
| `AIRFLOW_DAG_ID` | `projectta_model_update` | ID DAG yang di-trigger |
