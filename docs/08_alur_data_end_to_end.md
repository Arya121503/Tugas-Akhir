# Alur Data End-to-End

Dokumen ini menggambarkan perjalanan data dari awal (upload CSV) sampai akhir (hasil prediksi), mencakup semua komponen yang terlibat.

---

## Diagram Alur Lengkap

```
┌─────────────────────────────────────────────────────────────────────┐
│  FASE 1: UPLOAD & INGEST DATASET                                    │
│                                                                     │
│  Admin                                                              │
│    │                                                                │
│    │ POST /prediction/update_prediction_models                      │
│    │ (multipart: tanah_file.csv, bangunan_file.csv)                 │
│    ▼                                                                │
│  routes_prediction.py                                               │
│    ├── Simpan ke data/raw/tanah_data_{ts}.csv                       │
│    └── ops.dataset_registry.ingest_dataset()                        │
│          ├── Validasi kolom target                                  │
│          ├── Normalize column names                                 │
│          ├── Simpan versioned: data/datasets/tanah/{ts}_{sha}.csv   │
│          └── Update: data/datasets/tanah/latest.csv                 │
└─────────────────────────────────────────────────────────────────────┘
                              │
                    AIRFLOW_TRIGGER_ENABLED?
                    ┌─────────┴──────────┐
                   YES                  NO
                    │                   │
                    ▼                   ▼
┌───────────────────────┐   ┌───────────────────────────────────────┐
│  FASE 2A: VIA AIRFLOW │   │  FASE 2B: TRAINING MANUAL             │
│                       │   │                                       │
│  airflow_trigger.py   │   │  Admin klik "Train Model"             │
│  POST Airflow REST API│   │  POST /prediction/train_models_from_  │
│                       │   │  active                               │
│  DAG: projectta_model │   │                                       │
│  _update              │   │  ops.model_trainer.ModelTrainer       │
│    task: ingest (noop)│   │  .train_from_files()                  │
│    task: train_models │   └───────────────────────────────────────┘
│      → airflow_cli.py │                   │
│      → model_trainer  │                   │
└───────────────────────┘                   │
                    │                       │
                    └───────────┬───────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────────┐
│  FASE 3: TRAINING 4 MODEL (DSR)                                     │
│                                                                     │
│  Baca data/datasets/{type}/latest.csv                               │
│    │                                                                │
│    ├── Cleaning: dropna()                                           │
│    ├── Validation: cek kolom target                                 │
│    ├── Feature Engineering:                                         │
│    │     Tanah:    Total_Value, NJOP_Category                       │
│    │     Bangunan: Building_Efficiency, Total_NJOP_Value,           │
│    │               Floor_Space_Efficiency, NJOP_Category            │
│    ├── LabelEncoder (kolom kategorikal)                             │
│    ├── train_test_split (80/20)                                     │
│    ├── StandardScaler                                               │
│    │                                                                │
│    ├── Latih Random Forest    → evaluasi (RMSE, MAE, MAPE, R²)     │
│    ├── Latih XGBoost          → evaluasi                           │
│    ├── Latih CatBoost         → evaluasi                           │
│    └── Latih Voting Regressor → evaluasi ← MODEL UTAMA             │
│                                                                     │
│  Simpan artefak ke model/{tanah|bangunan}/                          │
│    rental_price_model_{ts}.pkl  ← VotingRegressor                  │
│    scaler_{ts}.pkl                                                  │
│    features_{ts}.pkl                                                │
│    encoders_{ts}.pkl                                                │
│    metadata_{ts}.json  ← termasuk model_comparison semua 4 model   │
└─────────────────────────────────────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────────┐
│  FASE 4: RELOAD MODEL                                               │
│                                                                     │
│  prediction_system.reload_models()                                  │
│    ├── Clear model di memori                                        │
│    ├── Scan model/{type}/*.pkl → pilih timestamp terbaru            │
│    ├── joblib.load() semua artefak                                  │
│    └── Model baru siap digunakan untuk prediksi                     │
└─────────────────────────────────────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────────┐
│  FASE 5: PREDIKSI                                                   │
│                                                                     │
│  User/Admin                                                         │
│    │                                                                │
│    │ POST /prediction/predict_land_price                            │
│    │ (form: kecamatan, njop, sertifikat, luas_tanah, ...)           │
│    ▼                                                                │
│  routes_prediction.py                                               │
│    └── prediction_system.predict_land_price(input_data)             │
│          │                                                          │
│          ├── Map field names ke format model                        │
│          ├── prepare_input_data():                                  │
│          │     ├── Feature engineering (sama dengan training)       │
│          │     ├── LabelEncoder.transform() per kolom               │
│          │     ├── reindex ke urutan features training              │
│          │     └── scaler.transform()                               │
│          │                                                          │
│          └── VotingRegressor.predict(X_scaled)                      │
│                ├── RandomForest.predict()  ─┐                       │
│                ├── XGBoost.predict()       ─┼─► rata-rata           │
│                └── CatBoost.predict()      ─┘                       │
│                                                                     │
│  Return: {"prediction": "Rp 45,000,000", "success": true, ...}     │
└─────────────────────────────────────────────────────────────────────┘
```

---

## File yang Terlibat per Fase

### Fase 1: Upload & Ingest
| File | Peran |
|---|---|
| `app/routes_prediction.py` | Terima upload, simpan ke raw, panggil ingest |
| `ops/dataset_registry.py` | Versioning, normalize, simpan latest.csv |

### Fase 2A: Via Airflow
| File | Peran |
|---|---|
| `app/airflow_trigger.py` | HTTP client trigger DAG |
| `airflow/dags/projectta_model_update_dag.py` | Definisi DAG dan task |
| `ops/airflow_cli.py` | CLI entry point untuk BashOperator |

### Fase 2B: Training Manual
| File | Peran |
|---|---|
| `app/routes_prediction.py` | Endpoint `/train_models_from_active` |
| `ops/dataset_registry.py` | Baca path latest.csv |

### Fase 3: Training
| File | Peran |
|---|---|
| `ops/model_trainer.py` | Seluruh pipeline training 4 model |

### Fase 4: Reload
| File | Peran |
|---|---|
| `app/prediction_system.py` | `reload_models()` — load artefak dari disk |

### Fase 5: Prediksi
| File | Peran |
|---|---|
| `app/routes_prediction.py` | Endpoint prediksi, validasi input |
| `app/prediction_system.py` | `prepare_input_data()`, `predict_*()` |

---

## Lokasi Data di Filesystem

```
projectTA/
│
├── data/
│   ├── raw/
│   │   ├── tanah_data_20260525_085006.csv      ← upload sementara
│   │   └── bangunan_data_20260525_085006.csv
│   │
│   └── datasets/
│       ├── tanah/
│       │   ├── 20260518_113655_9fc06177ce29.csv  ← versi lama
│       │   ├── 20260518_113655_9fc06177ce29.json
│       │   ├── 20260525_085006_abc123def456.csv  ← versi baru
│       │   ├── 20260525_085006_abc123def456.json
│       │   ├── latest.csv                         ← pointer aktif
│       │   └── latest.json
│       └── bangunan/
│           └── (struktur sama)
│
└── model/
    ├── tanah/
    │   ├── rental_price_model_20260525_085006.pkl  ← VotingRegressor terbaru
    │   ├── scaler_20260525_085006.pkl
    │   ├── features_20260525_085006.pkl
    │   ├── encoders_20260525_085006.pkl
    │   ├── metadata_20260525_085006.json
    │   ├── rental_price_model_20260523_100736.pkl  ← versi lama (tidak dihapus)
    │   └── ...
    └── bangunan/
        └── (struktur sama)
```

---

## Skenario Penggunaan

### Skenario 1: Update Model dengan Dataset Baru (Mode Web-Only)

```
1. Admin login ke http://localhost:5000
2. Buka halaman "Update Model"
3. Upload tanah_dataset.csv dan bangunan_dataset.csv
4. Sistem menyimpan dan memversi dataset
5. Admin klik "Train Model"
6. Sistem melatih 4 model, menyimpan Voting Regressor
7. Model baru otomatis aktif untuk prediksi
```

### Skenario 2: Update Model dengan Dataset Baru (Mode Full Stack + Airflow)

```
1. Admin login ke http://localhost:5000
2. Upload dataset (sama seperti skenario 1)
3. Sistem otomatis trigger Airflow DAG
4. Airflow menjalankan training di background
5. Admin bisa memantau progress di http://localhost:8080
6. Setelah training selesai, admin klik "Reload Model" di web
7. Model baru aktif
```

### Skenario 3: Rollback ke Dataset Lama

```
1. Admin buka halaman "Dataset Versions"
2. Pilih versi dataset yang lebih lama
3. POST /prediction/set_active_dataset
4. latest.csv diupdate ke versi lama
5. Klik "Train Model" untuk training ulang dengan dataset lama
```

### Skenario 4: Prediksi Harga Sewa Tanah

```
1. User buka form prediksi tanah
2. Isi: Kecamatan=Gubeng, NJOP=3.724.000, Sertifikat=SHM,
        Luas=1500m², Zona=Komersial, Aksesibilitas=Baik,
        Keamanan=Tinggi, Kepadatan=75.315
3. Submit → POST /prediction/predict_land_price
4. Sistem:
   - Feature engineering: Total_Value=5.586.000.000, NJOP_Category=1
   - Encode: Gubeng→12, SHM→2, Komersial→1, Baik→0, tinggi→1
   - Scale dengan StandardScaler
   - VotingRegressor.predict() → rata-rata RF+XGB+CatBoost
5. Return: "Rp 45,000,000 / bulan"
```

---

## Catatan Penting

### Konsistensi Preprocessing
Feature engineering dan encoding yang dilakukan saat **training** harus **identik** dengan yang dilakukan saat **prediksi**. Jika ada perbedaan, prediksi akan tidak akurat.

Ini dijaga dengan menyimpan `scaler` dan `encoders` sebagai artefak terpisah — saat prediksi, objek yang sama digunakan untuk transform input.

### Urutan Fitur
`features_{ts}.pkl` menyimpan list nama fitur dalam urutan yang sama dengan saat training. Saat prediksi, `df.reindex(columns=features, fill_value=0)` memastikan urutan kolom selalu benar.

### Model Lama Tidak Dihapus
Setiap training menghasilkan file baru dengan timestamp berbeda. File lama tidak dihapus otomatis. Ini berguna untuk audit dan rollback, tapi perlu dibersihkan secara manual jika disk penuh.
