# Alur Training Model

## Metodologi DSR — Pembangunan Model

Sesuai diagram metodologi DSR, sistem membangun **4 model** untuk setiap tipe properti (tanah dan bangunan):

```
┌─────────────────────────────────────────────────────┐
│              Pembangunan Model (DSR)                 │
│                                                     │
│   Random Forest ──┐                                 │
│   XGBoost        ─┼──► Voting Regressor ← UTAMA    │
│   CatBoost       ─┘                                 │
└─────────────────────────────────────────────────────┘

Evaluasi: RMSE, MAE, MAPE, R²
```

**File:** `ops/model_trainer.py`

---

## Alur Training Lengkap

```
train_from_files(tanah_csv, bangunan_csv)
        │
        ├── _train_tanah(csv_path, timestamp)
        │       │
        │       ├── 1. Baca CSV, dropna()
        │       ├── 2. Normalize column names
        │       ├── 3. Feature engineering
        │       ├── 4. Label encoding kolom kategorikal
        │       ├── 5. train_test_split (80/20)
        │       ├── 6. StandardScaler
        │       ├── 7. _train_and_evaluate_all()
        │       │       ├── Latih Random Forest
        │       │       ├── Latih XGBoost
        │       │       ├── Latih CatBoost
        │       │       ├── Latih Voting Regressor
        │       │       └── Evaluasi semua (RMSE, MAE, MAPE, R²)
        │       └── 8. _save_artifacts() → simpan Voting Regressor
        │
        └── _train_bangunan(csv_path, timestamp)
                (alur sama, fitur berbeda)
```

---

## Feature Engineering

### Dataset Tanah

**Fitur dasar (dari dataset):**
| Fitur | Tipe | Keterangan |
|---|---|---|
| Kecamatan | Kategorikal | Lokasi kecamatan di Surabaya |
| Njop (Rp/M²) | Numerik | Nilai Jual Objek Pajak per m² |
| Sertifikat | Kategorikal | SHM / HGB / Lainnya |
| Luas Tanah (M²) | Numerik | Luas tanah dalam m² |
| Jenis Zona | Kategorikal | Perumahan / Komersial / Industri |
| Aksesibilitas | Kategorikal | Baik / Buruk |
| Tingkat Keamanan | Kategorikal | tinggi / rendah |
| Kepadatan_Penduduk | Numerik | Kepadatan penduduk per kecamatan |

**Fitur rekayasa (dibuat saat training):**
| Fitur | Formula | Keterangan |
|---|---|---|
| `Total_Value` | `Njop × Luas Tanah` | Nilai total properti |
| `NJOP_Category` | bins: 0–2jt=0, 2–4jt=1, >4jt=2 | Kategori NJOP (Low/Medium/High) |

**Target:** `Sewa Per Bulan (Rp)`

---

### Dataset Bangunan

**Fitur dasar (dari dataset):**
| Fitur | Tipe | Keterangan |
|---|---|---|
| Kecamatan | Kategorikal | Lokasi kecamatan |
| NJOP (Rp/m²) | Numerik | NJOP per m² |
| Sertifikat | Kategorikal | SHM / HGB / Lainnya |
| Luas Tanah (m²) | Numerik | Luas tanah |
| Luas Bangunan (m²) | Numerik | Luas bangunan |
| Jumlah Lantai | Numerik | Jumlah lantai bangunan |
| Jenis Zona | Kategorikal | Perumahan / Komersial / Industri |
| Aksesibilitas | Kategorikal | Dekat Jalan Raya / Dekat Pusat Kota / dll. |
| Kondisi Perabotan | Kategorikal | Furnished / Semi-Furnished / Unfurnished |
| Hadap | Kategorikal | Timur / Barat / Utara / Selatan |
| Sumber Air | Kategorikal | PDAM / Sumur / dll. |
| Kondisi Properti | Kategorikal | Baik / Sedang / Buruk |
| Terjangkau Internet | Numerik (0/1) | Akses internet tersedia |
| Hook | Numerik (0/1) | Properti di sudut jalan |
| Kamar Tidur | Numerik | Jumlah kamar tidur |
| Kamar Mandi | Numerik | Jumlah kamar mandi |
| Daya Listrik (watt) | Numerik | Kapasitas listrik |
| Lebar Jalan (m) | Numerik | Lebar jalan depan properti |

**Fitur rekayasa:**
| Fitur | Formula | Keterangan |
|---|---|---|
| `Building_Efficiency` | `Luas Bangunan / Luas Tanah` | Rasio pemanfaatan lahan |
| `Total_NJOP_Value` | `NJOP × Luas Tanah` | Nilai total NJOP |
| `Floor_Space_Efficiency` | `Luas Bangunan / Jumlah Lantai` | Luas rata-rata per lantai |
| `NJOP_Category` | bins: 0–3jt=0, 3–5jt=1, >5jt=2 | Kategori NJOP bangunan |

**Target:** `Sewa per Bulan (Rp)`

**Default values** untuk kolom yang tidak ada di dataset:
```python
defaults = {
    'Kamar Tidur': 2, 'Kamar Mandi': 1, 'Daya Listrik (watt)': 1300,
    'Ruang Makan': 1, 'Ruang Tamu': 1, 'Kondisi Perabotan': 'Furnished',
    'Hadap': 'Timur', 'Terjangkau Internet': 1, 'Lebar Jalan (m)': 3.5,
    'Sumber Air': 'PDAM', 'Hook': 0, 'Kondisi Properti': 'Baik',
}
```

---

## Preprocessing

```python
# 1. Label Encoding untuk kolom kategorikal
for col in categorical_cols:
    enc = LabelEncoder()
    X[col] = enc.fit_transform(X[col].astype(str))
    encoders[col] = enc  # disimpan untuk dipakai saat prediksi

# 2. Train-test split
X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, random_state=42
)

# 3. StandardScaler
scaler = StandardScaler()
X_train_s = scaler.fit_transform(X_train)
X_test_s  = scaler.transform(X_test)
```

---

## Empat Model DSR

### 1. Random Forest
```python
RandomForestRegressor(
    n_estimators=200,
    max_depth=None,       # tidak dibatasi
    min_samples_split=2,
    random_state=42,
    n_jobs=-1,            # pakai semua CPU core
)
```

### 2. XGBoost
```python
xgb.XGBRegressor(
    n_estimators=500,
    learning_rate=0.05,
    max_depth=6,
    subsample=0.8,
    colsample_bytree=0.8,
    random_state=42,
    verbosity=0,
)
```

### 3. CatBoost
```python
CatBoostRegressor(
    iterations=1000,
    learning_rate=0.1,
    depth=6,
    random_state=42,
    verbose=False,
)
```

### 4. Voting Regressor (Model Utama)
```python
VotingRegressor(
    estimators=[
        ("random_forest", rf),
        ("xgboost",       xgb_model),
        ("catboost",      catboost_model),
    ]
    # voting='hard' tidak berlaku untuk regressor
    # default: rata-rata aritmetika dari prediksi ketiga model
)
```

Voting Regressor mengambil **rata-rata prediksi** dari ketiga model. Ini mengurangi variance dan bias dibanding model tunggal.

---

## Evaluasi Model

Setiap model dievaluasi dengan 4 metrik sesuai metodologi DSR:

| Metrik | Formula | Keterangan |
|---|---|---|
| **RMSE** | √(Σ(y-ŷ)²/n) | Root Mean Squared Error — sensitif terhadap outlier |
| **MAE** | Σ\|y-ŷ\|/n | Mean Absolute Error — rata-rata error absolut |
| **MAPE** | Σ\|y-ŷ\|/y × 100% | Mean Absolute Percentage Error — error relatif |
| **R²** | 1 - SS_res/SS_tot | Koefisien determinasi — seberapa baik model menjelaskan variasi data |

**Hasil training terakhir (dataset aktif):**

| Model | Tanah R² | Tanah MAPE | Bangunan R² | Bangunan MAPE |
|---|---|---|---|---|
| Random Forest | 0.9007 | 10.60% | 0.7699 | 29.64% |
| XGBoost | 0.8982 | 14.68% | 0.8410 | 21.41% |
| CatBoost | 0.9273 | 19.98% | 0.9031 | 19.99% |
| **Voting Regressor** | **0.9122** | **14.38%** | **0.8577** | **20.88%** |

---

## Artefak yang Disimpan

Setelah training, 5 file disimpan per tipe model dengan timestamp yang sama:

```
model/tanah/
├── rental_price_model_{ts}.pkl   ← VotingRegressor (model utama)
├── scaler_{ts}.pkl               ← StandardScaler (untuk transform input prediksi)
├── features_{ts}.pkl             ← List nama fitur (urutan harus sama saat prediksi)
├── encoders_{ts}.pkl             ← Dict {nama_kolom: LabelEncoder}
└── metadata_{ts}.json            ← Semua info model + perbandingan 4 model
```

**Contoh metadata JSON:**
```json
{
  "model_info": {
    "name": "VotingRegressor_Tanah",
    "description": "Ensemble: Random Forest + XGBoost + CatBoost",
    "timestamp": "20260525_085006",
    "features_count": 10
  },
  "performance": {
    "test_r2": 0.9122,
    "test_mape": 0.1438,
    "test_mae": 9617109.82,
    "test_rmse": 22723052.79
  },
  "model_comparison": {
    "random_forest": {"r2": 0.9007, "mape": 0.1060, "mae": 9729795.68, "rmse": 24164874.88},
    "xgboost":       {"r2": 0.8982, "mape": 0.1468, "mae": 9735486.49, "rmse": 24471074.57},
    "catboost":      {"r2": 0.9273, "mape": 0.1998, "mae": 10205275.46, "rmse": 20685440.13},
    "voting":        {"r2": 0.9122, "mape": 0.1438, "mae": 9617109.82, "rmse": 22723052.79}
  },
  "data_info": {
    "total_samples": 1000,
    "features_count": 10,
    "target_column": "Sewa Per Bulan (Rp)",
    "dataset_source": "/app/data/datasets/tanah/latest.csv"
  }
}
```

---

## Cara Trigger Training

### 1. Manual via UI Admin
```
Admin → Dashboard → Upload Dataset → Klik "Train Model"
POST /prediction/train_models_from_active
```

### 2. Via Airflow (otomatis setelah upload)
```
Admin upload dataset → AIRFLOW_TRIGGER_ENABLED=true
→ trigger_dag_run() → Airflow DAG berjalan
→ ops.airflow_cli train_models
→ ModelTrainer.train_from_files()
```

### 3. Via CLI (di dalam container)
```bash
docker compose exec web python -m ops.airflow_cli train_models
```

### 4. Via Python langsung
```python
from ops.model_trainer import ModelTrainer
trainer = ModelTrainer()
results = trainer.train_from_files(
    tanah_csv='data/datasets/tanah/latest.csv',
    bangunan_csv='data/datasets/bangunan/latest.csv',
)
```

---

## Pemilihan Model Terbaru

`PredictionSystem` secara otomatis memilih model dengan **timestamp terbaru**:

```python
def find_latest_model_files(self, model_type):
    model_files = list(model_dir.glob("*_*.pkl"))
    timestamps = [...]  # ekstrak timestamp dari nama file
    latest_timestamp = sorted(timestamps)[-1]  # ambil yang terbaru
    return {
        'model': model_dir / f"rental_price_model_{latest_timestamp}.pkl",
        ...
    }
```

Ini berarti setiap kali training baru selesai, model lama tetap ada di disk (tidak dihapus) dan model baru otomatis dipakai setelah `reload_models()` dipanggil.
