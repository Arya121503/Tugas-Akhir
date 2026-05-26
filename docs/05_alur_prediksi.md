# Alur Prediksi

## Gambaran Umum

Sistem prediksi menggunakan **Voting Regressor** (ensemble Random Forest + XGBoost + CatBoost) yang sudah dilatih. Model di-load saat aplikasi pertama kali start dan disimpan di memori sebagai singleton global.

**File:** `app/prediction_system.py`

---

## Singleton Global

```python
# Di akhir prediction_system.py — dieksekusi saat module pertama kali di-import
prediction_system = PredictionSystem()
```

Saat Flask app start, `PredictionSystem.__init__()` dipanggil sekali dan model di-load ke memori. Semua request prediksi berikutnya menggunakan instance yang sama tanpa perlu load ulang dari disk.

---

## Alur Load Model saat Startup

```
PredictionSystem.__init__()
        │
        └── load_models()
                │
                ├── find_latest_model_files('tanah')
                │       └── Scan model/tanah/*.pkl
                │           Ekstrak timestamp dari nama file
                │           Pilih timestamp terbesar (terbaru)
                │           Return dict path ke 5 file artefak
                │
                ├── Validasi semua file ada
                │
                ├── joblib.load() semua artefak:
                │       models['tanah'] = {
                │           'model':    VotingRegressor,
                │           'scaler':   StandardScaler,
                │           'features': ['Kecamatan', 'Njop (Rp/M²)', ...],
                │           'encoders': {'Kecamatan': LabelEncoder, ...}
                │       }
                │
                └── Load metadata JSON → self.metadata['tanah']
```

---

## Alur Prediksi Tanah

### Input dari Form
```
POST /prediction/predict_land_price
Form fields:
  - kecamatan: str (misal: "Gubeng")
  - njop: float (misal: 3724000)
  - sertifikat: str ("SHM" / "HGB" / "Lainnya")
  - luas_tanah: float (misal: 1500)
  - jenis_zona: str ("Perumahan" / "Komersial" / "Industri")
  - aksesibilitas: str ("Baik" / "Buruk")
  - tingkat_keamanan: str ("tinggi" / "rendah")
  - kepadatan_penduduk: float (misal: 75315)
```

### Proses Prediksi
```
predict_land_price(input_data)
        │
        ├── 1. Map field names ke format model:
        │       'kecamatan'          → 'Kecamatan'
        │       'njop'               → 'Njop (Rp/M²)'
        │       'luas_tanah'         → 'Luas Tanah (M²)'
        │       'kepadatan_penduduk' → 'Kepadatan_Penduduk'
        │
        └── 2. prepare_input_data(processed_data, 'tanah')
                │
                ├── Buat DataFrame dari input (1 baris)
                │
                ├── Feature engineering:
                │       Total_Value = Njop × Luas Tanah
                │       NJOP_Category:
                │         ≤ 2.000.000 → 0 (Low)
                │         ≤ 4.000.000 → 1 (Medium)
                │         > 4.000.000 → 2 (High)
                │
                ├── Label encoding per kolom kategorikal:
                │       _safe_transform(encoder, value)
                │         → jika value tidak dikenal, pakai classes_[0] sebagai fallback
                │
                ├── reindex ke urutan features training (fill_value=0 untuk kolom hilang)
                │
                └── scaler.transform(df_ordered)
                        │
                        ▼
                    X_scaled (numpy array, shape: [1, n_features])
                        │
                        ▼
                VotingRegressor.predict(X_scaled)
                        │
                        ▼
                prediction = float (misal: 45000000.0)
```

### Output
```json
{
  "success": true,
  "prediction": "Rp 45,000,000",
  "prediction_value": 45000000.0,
  "input_data": {
    "Kecamatan": "Gubeng",
    "Njop (Rp/M²)": 3724000.0,
    ...
  },
  "model_info": {
    "type": "tanah",
    "r2_score": 0.9122,
    "timestamp": "20260525_085006"
  }
}
```

---

## Alur Prediksi Bangunan

### Input dari Form
```
POST /prediction/predict_building_price
Form fields:
  - kecamatan: str
  - njop: float
  - sertifikat: str
  - luas_tanah: float
  - luas_bangunan: float
  - jumlah_lantai: int (1-10)
  - jenis_zona: str
  - aksesibilitas: str ("Baik" / "Buruk")
  
  TIDAK diperlukan: tingkat_keamanan, kepadatan_penduduk
  (model bangunan tidak menggunakan fitur ini)
```

### Perbedaan dengan Prediksi Tanah

1. **Mapping aksesibilitas:**
   ```python
   if aksesibilitas == 'Baik':
       processed_data['Aksesibilitas'] = 'Dekat Jalan Raya'
   else:
       processed_data['Aksesibilitas'] = 'Dekat Sekolah'
   ```
   Form hanya punya 2 pilihan (Baik/Buruk), tapi model bangunan dilatih dengan nilai yang lebih spesifik.

2. **Default values** untuk fitur yang tidak ada di form:
   ```python
   defaults = {
       'Kamar Tidur': 2, 'Kamar Mandi': 1, 'Daya Listrik (watt)': 1300,
       'Kondisi Perabotan': 'Furnished', 'Hadap': 'Timur',
       'Terjangkau Internet': 1, 'Lebar Jalan (m)': 3.5,
       'Sumber Air': 'PDAM', 'Hook': 0, 'Kondisi Properti': 'Baik',
   }
   ```

3. **Feature engineering tambahan:**
   ```python
   Building_Efficiency    = Luas Bangunan / Luas Tanah
   Total_NJOP_Value       = NJOP × Luas Tanah
   Floor_Space_Efficiency = Luas Bangunan / Jumlah Lantai
   NJOP_Category: ≤3jt=0, ≤5jt=1, >5jt=2
   ```

### Output
```json
{
  "success": true,
  "prediction": "Rp 120,000,000",
  "prediction_value": 120000000.0,
  "input_data": {...},
  "model_info": {
    "type": "bangunan",
    "r2_score": 0.8577,
    "timestamp": "20260525_085006"
  },
  "note": "Model bangunan menggunakan nilai default untuk fitur yang tidak tersedia di form"
}
```

---

## Safe Transform untuk Unknown Categories

Jika input mengandung nilai kategorikal yang tidak ada di data training (misal kecamatan baru), sistem tidak crash:

```python
def _safe_transform(self, encoder, value):
    try:
        return encoder.transform([str(value)])[0]
    except ValueError:
        # Fallback ke kelas pertama yang dikenal encoder
        return encoder.transform([encoder.classes_[0]])[0]
```

---

## Reload Model

Setelah training baru selesai, model di memori perlu di-reload agar menggunakan versi terbaru:

```python
prediction_system.reload_models()
# → clear self.models dan self.metadata
# → load_models() ulang dari disk
# → otomatis memilih timestamp terbaru
```

Ini dipanggil otomatis oleh:
- `POST /prediction/train_models_from_active` (setelah training selesai)
- `POST /prediction/reload_models` (manual trigger dari admin)

---

## Status Model

```
GET /prediction/model_status
```

Mengembalikan informasi lengkap tentang model yang sedang aktif:

```json
{
  "tanah": {
    "available": true,
    "model_name": "VotingRegressor_Tanah",
    "model_description": "Ensemble: Random Forest + XGBoost + CatBoost",
    "timestamp": "20260525_085006",
    "last_updated": "20260520_213852",
    "dataset_uploaded_at": "20260520_213852",
    "performance": {
      "r2_score": 0.9122,
      "mape": 0.1438,
      "mae": 9617109.82,
      "rmse": 22723052.79
    },
    "model_comparison": {
      "random_forest": {"r2": 0.9007, ...},
      "xgboost":       {"r2": 0.8982, ...},
      "catboost":      {"r2": 0.9273, ...},
      "voting":        {"r2": 0.9122, ...}
    },
    "data_info": {
      "total_samples": 1000,
      "features_count": 10
    }
  },
  "bangunan": { ... }
}
```

`last_updated` menggunakan waktu upload dataset (dari `latest.json`), bukan waktu training. Ini lebih relevan untuk ditampilkan ke pengguna karena mencerminkan kapan data terakhir diperbarui.
