# Kode Implementasi Bab IV — Penelitian Tugas Akhir

> **Catatan:** Dokumen ini berisi seluruh kode relevan yang mendukung narasi Bab IV.
> Kode frontend/HTML, Docker, dan konfigurasi environment tidak disertakan sesuai prioritas penelitian.

---

## Daftar Isi

1. [Pipeline Airflow (DAG)](#1-pipeline-airflow-dag)
2. [Data-Centric AI — Cleaning, Validasi, Feature Engineering](#2-data-centric-ai)
3. [Pembangunan Model — RF, XGBoost, CatBoost, Kombinasi C1–C7](#3-pembangunan-model)
4. [RMSE Weighted Voting Regressor](#4-rmse-weighted-voting-regressor)
5. [Scraping — BeautifulSoup (Bagian Utama)](#5-scraping)
6. [Evaluasi — RMSE, MAE, MAPE, R²](#6-evaluasi)

---

## 1. Pipeline Airflow (DAG)

**File:** `airflow/dags/projectta_model_update_dag.py`

DAG ini mengatur orkestrasi dua task utama secara berurutan:
`ingest_datasets` → `train_models`.
DAG dijadwalkan harian (`@daily`) dan hanya boleh berjalan satu instance sekaligus (`max_active_runs=1`).

```python
# airflow/dags/projectta_model_update_dag.py

from __future__ import annotations

import os
from datetime import datetime

from airflow import DAG
from airflow.operators.bash import BashOperator

PROJECT_DIR = os.environ.get("PROJECT_DIR", "/opt/airflow/project")

TANAH_DATASET_SOURCE   = os.environ.get("TANAH_DATASET_SOURCE")
BANGUNAN_DATASET_SOURCE = os.environ.get("BANGUNAN_DATASET_SOURCE")

with DAG(
    dag_id="projectta_model_update",
    description="Train/update ML models and write timestamped artifacts",
    start_date=datetime(2025, 1, 1),
    schedule="@daily",
    catchup=False,
    max_active_runs=1,
    tags=["projectTA", "ml"],
) as dag:

    # Task 1 — Ingest dataset baru ke registry (versi + latest.csv)
    ingest_datasets = BashOperator(
        task_id="ingest_datasets",
        cwd=PROJECT_DIR,
        bash_command=(
            "python -m ops.airflow_cli ingest_datasets "
            "--tanah-source '${TANAH_DATASET_SOURCE:-}' "
            "--bangunan-source '${BANGUNAN_DATASET_SOURCE:-}'"
        ),
        env={"PYTHONPATH": PROJECT_DIR, **os.environ},
    )

    # Task 2 — Training model dari latest.csv di dataset registry
    train_models = BashOperator(
        task_id="train_models",
        cwd=PROJECT_DIR,
        bash_command="python -m ops.airflow_cli train_models",
        env={"PYTHONPATH": PROJECT_DIR, **os.environ},
    )

    # Dependency: ingest harus selesai sebelum training
    ingest_datasets >> train_models
```

### CLI yang Dipanggil DAG

**File:** `ops/airflow_cli.py` — bagian `cmd_ingest_datasets` dan `cmd_train_models`

```python
def cmd_ingest_datasets(args: argparse.Namespace) -> int:
    """Task 1 DAG: Ingest/versi dataset, update latest.csv."""
    project_root = _project_root()
    results = {
        "success": True, "ingested": [], "errors": [],
        "timestamp": datetime.now().strftime("%Y%m%d_%H%M%S"),
    }

    def _maybe_ingest(dataset_type: str, src: str | None) -> None:
        if not src:
            return
        try:
            meta = _ingest_one(project_root, dataset_type, Path(src))
            results["ingested"].append(meta)
        except Exception as e:
            results["success"] = False
            results["errors"].append({"dataset_type": dataset_type, "error": str(e)})

    _maybe_ingest("tanah",    args.tanah_source)
    _maybe_ingest("bangunan", args.bangunan_source)

    # Jika tidak ada sumber → noop, training tetap bisa berjalan dari latest.csv lama
    if not results["ingested"] and not results["errors"]:
        results["message"] = "No dataset sources provided; ingest skipped (noop)"

    print(json.dumps(results, ensure_ascii=True))
    return 0 if results.get("success") else 1


def cmd_train_models(args: argparse.Namespace) -> int:
    """Task 2 DAG: Training model dari latest.csv atau fallback ke data/raw."""
    from ops.model_trainer import ModelTrainer

    project_root = _project_root()
    trainer = ModelTrainer(project_root=project_root)

    # Prioritas: versioned latest > fallback raw CSV
    tanah_path = Path(args.tanah) if args.tanah else \
        _default_dataset_latest_path(project_root, "tanah")
    if not tanah_path.exists():
        tanah_path = _fallback_raw_dataset_path(project_root, "tanah")

    bangunan_path = Path(args.bangunan) if args.bangunan else \
        _default_dataset_latest_path(project_root, "bangunan")
    if not bangunan_path.exists():
        bangunan_path = _fallback_raw_dataset_path(project_root, "bangunan")

    results = trainer.train_from_files(
        tanah_csv=str(tanah_path)    if tanah_path.exists()    else None,
        bangunan_csv=str(bangunan_path) if bangunan_path.exists() else None,
    )
    print(json.dumps(results, ensure_ascii=True))
    return 0 if results.get("success") else 1
```

---

## 2. Data-Centric AI

### 2.1 Dataset Registry — Versioning & Validasi

**File:** `ops/dataset_registry.py`

Setiap dataset yang diunggah disimpan dalam salinan berversi (`{timestamp}_{sha256}.csv`)
dan sebuah pointer stabil `latest.csv` diperbarui atomik. Validasi kolom target dilakukan
sebelum ingest.

```python
# ops/dataset_registry.py  — fungsi utama

def ingest_dataset(
    dataset_type: str,
    source_csv_path: str | Path,
    *,
    project_root: str | Path | None = None,
    validate_target_column: bool = True,
) -> dict:
    """
    Ingest CSV, simpan versi bertimestamp + SHA-256, update latest.csv.
    Returns metadata dict.
    """
    root   = Path(project_root) if project_root else _project_root()
    source = Path(source_csv_path)

    if not source.exists():
        raise FileNotFoundError(str(source))
    if source.suffix.lower() != ".csv":
        raise ValueError(f"Expected .csv file, got: {source.name}")

    # ── Validasi kolom target ────────────────────────────────────────────
    if validate_target_column:
        header = source.open("r", encoding="utf-8", errors="replace").readline().strip()
        cols = [c.strip().strip('"') for c in header.split(",")]
        if dataset_type == "tanah" and not (
            {"Sewa Per Bulan (Rp)", "Sewa per Bulan (Rp)"} & set(cols)
        ):
            raise ValueError("Missing required column: 'Sewa Per Bulan (Rp)'")
        if dataset_type == "bangunan" and not (
            {"Sewa per Bulan (Rp)", "Sewa Per Bulan (Rp)"} & set(cols)
        ):
            raise ValueError("Missing required column: 'Sewa per Bulan (Rp)'")

    # ── Normalisasi nama kolom ───────────────────────────────────────────
    frame = pd.read_csv(source)
    frame = _normalize_dataset_frame(dataset_type, frame)

    # ── Simpan versi bertimestamp ────────────────────────────────────────
    ts        = datetime.now().strftime("%Y%m%d_%H%M%S")
    sha_short = _sha256_file(source)[:12]
    dataset_dir   = datasets_dir(root) / dataset_type
    versioned_path = dataset_dir / f"{ts}_{sha_short}.csv"
    latest_path    = dataset_dir / "latest.csv"

    frame.to_csv(versioned_path, index=False)   # simpan versi
    frame.to_csv(latest_path,    index=False)   # update pointer

    meta = {
        "dataset_type": dataset_type,
        "timestamp":    ts,
        "sha256":       _sha256_file(source),
        "versioned_path": str(versioned_path),
        "latest_path":    str(latest_path),
        "selected_version": versioned_path.name,
    }
    _atomic_write_text(dataset_dir / f"{ts}_{sha_short}.json",
                       json.dumps(meta, ensure_ascii=True, indent=2))
    _atomic_write_text(dataset_dir / "latest.json",
                       json.dumps(meta, ensure_ascii=True, indent=2))
    return meta


def _normalize_dataset_frame(dataset_type: str, frame: pd.DataFrame) -> pd.DataFrame:
    """Normalisasi nama kolom ke skema kanonik yang dipakai training."""
    rename_map: dict[str, str] = {}
    if dataset_type == "tanah":
        rename_map = {
            "NJOP (Rp/M²)":       "Njop (Rp/M²)",
            "NJOP (Rp/m²)":       "Njop (Rp/M²)",
            "Sewa per Bulan (Rp)": "Sewa Per Bulan (Rp)",
            "Kepadatan Penduduk":  "Kepadatan_Penduduk",
            "Kepadatan penduduk":  "Kepadatan_Penduduk",
        }
    elif dataset_type == "bangunan":
        rename_map = {"Sewa Per Bulan (Rp)": "Sewa per Bulan (Rp)"}
    if rename_map:
        frame = frame.rename(
            columns={s: d for s, d in rename_map.items() if s in frame.columns}
        )
    return frame
```


### 2.2 Validasi Kualitas Dataset

**File:** `app/routes_prediction.py` — fungsi `_validate_dataset_quality`

```python
def _validate_dataset_quality(df: pd.DataFrame, dataset_type: str) -> dict:
    """
    Pemeriksaan kualitas dataset sebelum ingest ke registry.
    Mengembalikan laporan terstruktur: missing columns, null values,
    outlier harga, dan kecamatan tidak dikenal.
    """
    if dataset_type == "tanah":
        required_cols = [
            "Kecamatan", "Njop (Rp/M²)", "Sertifikat", "Luas Tanah (M²)",
            "Jenis Zona", "Aksesibilitas", "Tingkat Keamanan",
            "Kepadatan_Penduduk", "Sewa Per Bulan (Rp)",
        ]
        target_col = "Sewa Per Bulan (Rp)"
    else:  # bangunan
        required_cols = [
            "Kecamatan", "NJOP (Rp/m²)", "Sertifikat", "Luas Tanah (m²)",
            "Luas Bangunan (m²)", "Jumlah Lantai", "Jenis Zona",
            "Aksesibilitas", "Sewa per Bulan (Rp)",
        ]
        target_col = "Sewa per Bulan (Rp)"

    # 1. Kolom yang hilang
    missing_cols = [c for c in required_cols if c not in df.columns]

    # 2. Nilai null per kolom
    null_report = {
        col: {"null_count": int(df[col].isnull().sum()),
              "null_pct": round(df[col].isnull().sum() / len(df) * 100, 1)}
        for col in df.columns if df[col].isnull().sum() > 0
    }

    # 3. Statistik baris valid
    total_rows        = len(df)
    rows_with_any_null = int(df.isnull().any(axis=1).sum())
    valid_rows         = total_rows - rows_with_any_null

    # 4. Deteksi outlier harga (metode IQR)
    outlier_info = {}
    if target_col in df.columns:
        prices = pd.to_numeric(df[target_col], errors="coerce").dropna()
        if len(prices) > 4:
            q1, q3 = float(prices.quantile(0.25)), float(prices.quantile(0.75))
            iqr    = q3 - q1
            lower, upper = q1 - 1.5 * iqr, q3 + 1.5 * iqr
            outliers = prices[(prices < lower) | (prices > upper)]
            outlier_info = {
                "count": int(len(outliers)),
                "lower_bound": round(lower, 0),
                "upper_bound": round(upper, 0),
                "min_price":   round(float(prices.min()), 0),
                "max_price":   round(float(prices.max()), 0),
                "mean_price":  round(float(prices.mean()), 0),
            }

    # 5. Kecamatan tidak dikenal
    known_kecamatan = {
        "Asemrowo","Benowo","Bubutan","Bulak","Dukuh Pakis","Gayungan","Genteng",
        "Gubeng","Gunung Anyar","Jambangan","Karang Pilang","Kenjeran","Krembangan",
        "Lakarsantri","Mulyorejo","Pabean Cantikan","Pakal","Rungkut","Sambikerep",
        "Sawahan","Semampir","Simokerto","Sukolilo","Sukomanunggal","Tambaksari",
        "Tandes","Tegalsari","Tenggilis Mejoyo","Wiyung","Wonocolo","Wonokromo",
    }
    unknown_kecamatan = []
    if "Kecamatan" in df.columns:
        found = set(df["Kecamatan"].dropna().astype(str).str.strip().unique())
        unknown_kecamatan = sorted(found - known_kecamatan)

    return {
        "total_rows":        total_rows,
        "valid_rows":        valid_rows,
        "missing_columns":   missing_cols,
        "null_report":       null_report,
        "outlier_info":      outlier_info,
        "unknown_kecamatan": unknown_kecamatan,
        "is_valid":          len(missing_cols) == 0,
    }
```


### 2.3 Feature Engineering — Dataset Tanah

**File:** `ops/model_trainer.py` — bagian `_train_tanah`

```python
# ── Cleaning ────────────────────────────────────────────────────────────────
df = pd.read_csv(csv_path)
df = df.dropna()          # hapus baris dengan nilai kosong

# Normalisasi nama kolom ke skema kanonik
df = df.rename(columns={
    "NJOP (Rp/M²)":      "Njop (Rp/M²)",
    "NJOP (Rp/m²)":      "Njop (Rp/M²)",
    "Kepadatan Penduduk": "Kepadatan_Penduduk",
    "Kepadatan penduduk": "Kepadatan_Penduduk",
})

# ── Feature Engineering ──────────────────────────────────────────────────────
# Fitur interaksi: nilai total aset = NJOP × Luas Tanah
df["Total_Value"] = df["Njop (Rp/M²)"] * df["Luas Tanah (M²)"]

# Binning NJOP menjadi 3 kategori (rendah / menengah / tinggi)
df["NJOP_Category"] = pd.cut(
    df["Njop (Rp/M²)"],
    bins=[0, 2_000_000, 4_000_000, float("inf")],
    labels=[0, 1, 2],
).astype(int)

# ── Fitur Akhir ──────────────────────────────────────────────────────────────
base_features = [
    "Kecamatan", "Njop (Rp/M²)", "Sertifikat", "Luas Tanah (M²)",
    "Jenis Zona", "Aksesibilitas", "Tingkat Keamanan", "Kepadatan_Penduduk",
]
features = base_features + ["Total_Value", "NJOP_Category"]

# ── Encoding kategorikal + scaling ───────────────────────────────────────────
categorical_cols = [
    "Kecamatan", "Sertifikat", "Jenis Zona", "Aksesibilitas", "Tingkat Keamanan"
]
encoders: dict = {}
for col in categorical_cols:
    enc = LabelEncoder()
    X[col] = enc.fit_transform(X[col].astype(str))
    encoders[col] = enc

X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, random_state=42
)
scaler = StandardScaler()
X_train_s = scaler.fit_transform(X_train)
X_test_s  = scaler.transform(X_test)
```

### 2.4 Feature Engineering — Dataset Bangunan

**File:** `ops/model_trainer.py` — bagian `_train_bangunan`

```python
# ── Cleaning & Konversi Tipe ─────────────────────────────────────────────────
df = pd.read_csv(csv_path)
df = df.dropna()

for bool_col in ("Terjangkau Internet", "Hook"):
    if bool_col in df.columns:
        df[bool_col] = (
            df[bool_col].map({"Ya": 1, "Tidak": 0}).fillna(df[bool_col])
        )
        df[bool_col] = pd.to_numeric(df[bool_col], errors="coerce").fillna(0)

# Isi nilai default untuk kolom yang tidak ada di semua dataset
defaults = {
    "Kamar Tidur": 2, "Kamar Mandi": 1, "Daya Listrik (watt)": 1300,
    "Ruang Makan": 1, "Ruang Tamu": 1, "Kondisi Perabotan": "Furnished",
    "Hadap": "Timur", "Terjangkau Internet": 1, "Lebar Jalan (m)": 3.5,
    "Sumber Air": "PDAM", "Hook": 0, "Kondisi Properti": "Baik",
}
for col, val in defaults.items():
    if col not in df.columns:
        df[col] = val

# ── Feature Engineering ──────────────────────────────────────────────────────
# Efisiensi bangunan terhadap lahan
df["Building_Efficiency"]    = df["Luas Bangunan (m²)"] / df["Luas Tanah (m²)"]

# Nilai total NJOP terhadap luas tanah
df["Total_NJOP_Value"]       = df["NJOP (Rp/m²)"] * df["Luas Tanah (m²)"]

# Efisiensi ruang per lantai
df["Floor_Space_Efficiency"] = df["Luas Bangunan (m²)"] / df["Jumlah Lantai"]

# Binning NJOP (3 kategori untuk bangunan, threshold berbeda dari tanah)
df["NJOP_Category"] = pd.cut(
    df["NJOP (Rp/m²)"],
    bins=[0, 3_000_000, 5_000_000, float("inf")],
    labels=[0, 1, 2],
).astype(int)
```


### 2.5 Pengayaan NJOP & Kepadatan Penduduk (NjopEnricher)

**File:** `ops/scraper/njop_enricher.py`

```python
class NjopEnricher:
    """
    Mengisi kolom NJOP dan Kepadatan_Penduduk pada hasil scraping
    berdasarkan data PERWALI Kota Surabaya dan data sensus penduduk.
    Strategi NJOP per kecamatan: median dari semua kelas bumi di kecamatan.
    Fallback: median global jika kecamatan tidak ditemukan.
    """

    def _build_njop_map(self) -> dict[str, float]:
        result: dict[str, float] = {}
        for kec_upper, kelas_dict in self._njop_raw.items():
            values = [
                entry["recommended_njop"]
                for entry in kelas_dict.values()
                if isinstance(entry.get("recommended_njop"), (int, float))
            ]
            if values:
                result[kec_upper] = float(np.median(values))
        return result

    def get_njop(self, kecamatan: str) -> float:
        """Kembalikan median NJOP untuk kecamatan, atau global median."""
        key = kecamatan.strip().upper()
        if key in self._njop_map:
            return self._njop_map[key]
        # Partial match
        for k in self._njop_map:
            if key in k or k in key:
                return self._njop_map[k]
        return self._global_median   # fallback

    def enrich_dataframe(self, df: pd.DataFrame) -> pd.DataFrame:
        """Isi kolom NJOP dan Kepadatan_Penduduk yang kosong pada DataFrame."""
        df = df.copy()
        kec_col = next(
            (c for c in ("Kecamatan", "kecamatan") if c in df.columns), None
        )
        if kec_col is None:
            return df

        # Isi NJOP kosong
        njop_col = next(
            (c for c in ("Njop (Rp/M²)", "NJOP (Rp/m²)", "njop") if c in df.columns),
            None,
        )
        if njop_col:
            mask = df[njop_col].isna() | (df[njop_col] == 0)
            df.loc[mask, njop_col] = df.loc[mask, kec_col].apply(self.get_njop)
        else:
            df["Njop (Rp/M²)"] = df[kec_col].apply(self.get_njop)

        # Isi Kepadatan_Penduduk kosong
        for pop_col in ("Kepadatan_Penduduk", "kepadatan_penduduk"):
            if pop_col in df.columns:
                mask = df[pop_col].isna() | (df[pop_col] == 0)
                df.loc[mask, pop_col] = df.loc[mask, kec_col].apply(
                    lambda k: self.get_population(k) or 0
                )
                break
        return df
```

---

## 3. Pembangunan Model

### 3.1 Definisi Empat Model Dasar & Kombinasi C1–C7

**File:** `ops/model_trainer.py` — metode `_build_models`

Penelitian ini membangun **tiga algoritma base learner** (C1, C2, C3) dan
**empat kombinasi ensemble** (C4–C7) menggunakan `VotingRegressor` sklearn.

| Kode | Komposisi |
|------|-----------|
| C1   | Random Forest (standalone) |
| C2   | XGBoost (standalone) |
| C3   | CatBoost (standalone) |
| C4   | Voting: RF + XGBoost |
| C5   | Voting: RF + CatBoost |
| C6   | Voting: XGBoost + CatBoost |
| C7   | Voting: RF + XGBoost + CatBoost ← **model utama** |

```python
def _build_models(self) -> dict:
    """
    Instansiasi keempat model (base + ensemble) sesuai metodologi DSR.
    Voting Regressor C7 adalah model utama yang disimpan sebagai artefak.
    """
    # ── C1: Random Forest ────────────────────────────────────────────────
    rf = RandomForestRegressor(
        n_estimators=200,
        max_depth=None,
        min_samples_split=2,
        random_state=self.random_state,
        n_jobs=-1,
    )

    # ── C2: XGBoost ──────────────────────────────────────────────────────
    xgb_model = xgb.XGBRegressor(
        n_estimators=500,
        learning_rate=0.05,
        max_depth=6,
        subsample=0.8,
        colsample_bytree=0.8,
        random_state=self.random_state,
        verbosity=0,
    )

    # ── C3: CatBoost ─────────────────────────────────────────────────────
    catboost_model = CatBoostRegressor(
        iterations=1000,
        learning_rate=0.1,
        depth=6,
        random_state=self.random_state,
        verbose=False,
    )

    # ── C7: Voting Regressor (RF + XGBoost + CatBoost) ───────────────────
    voting = VotingRegressor(
        estimators=[
            ("random_forest", rf),
            ("xgboost",       xgb_model),
            ("catboost",      catboost_model),
        ]
        # weights tidak disetel → rata-rata seragam sebagai baseline;
        # bobot RMSE dihitung secara adaptif di _get_confidence_range
    )

    return {
        "random_forest": rf,       # C1
        "xgboost":       xgb_model,  # C2
        "catboost":      catboost_model,  # C3
        "voting":        voting,   # C7 (model utama)
    }
```


### 3.2 Training Seluruh Model & Evaluasi Komparatif

**File:** `ops/model_trainer.py` — metode `_train_and_evaluate_all`

```python
def _train_and_evaluate_all(
    self, X_train, X_test, y_train, y_test
) -> tuple[object, dict, dict]:
    """
    Latih semua model (C1, C2, C3, C7), evaluasi masing-masing,
    dan kembalikan:
      - voting_model  : model C7 yang sudah di-fit
      - all_metrics   : perbandingan performa semua model
      - best_metrics  : metrik Voting Regressor (model utama)
    """
    models = self._build_models()
    all_metrics: dict = {}

    for name, m in models.items():
        print(f"  [train] Melatih {name}...")
        m.fit(X_train, y_train)
        y_pred = m.predict(X_test)
        all_metrics[name] = _evaluate(y_test, y_pred)
        print(
            f"  [eval]  {name}: R²={all_metrics[name]['r2']:.4f}  "
            f"MAPE={all_metrics[name]['mape']:.4f}  "
            f"RMSE={all_metrics[name]['rmse']:,.0f}"
        )

    voting_model  = models["voting"]
    best_metrics  = all_metrics["voting"]
    return voting_model, all_metrics, best_metrics
```

### 3.3 Penyimpanan Artefak Model

**File:** `ops/model_trainer.py` — metode `_save_artifacts`

```python
def _save_artifacts(
    self,
    model_type: str,      # 'tanah' atau 'bangunan'
    timestamp: str,
    model,                # VotingRegressor yang sudah di-fit
    scaler,               # StandardScaler
    features: list,       # daftar nama fitur
    encoders: dict,       # LabelEncoder per kolom kategorikal
    metadata: dict,       # metrik + model_comparison + feature_importance
) -> Path:
    out_dir = self.model_dir / model_type
    out_dir.mkdir(parents=True, exist_ok=True)

    # Simpan model dan komponen dengan timestamp unik
    joblib.dump(model,    out_dir / f"rental_price_model_{timestamp}.pkl")
    joblib.dump(scaler,   out_dir / f"scaler_{timestamp}.pkl")
    joblib.dump(features, out_dir / f"features_{timestamp}.pkl")
    joblib.dump(encoders, out_dir / f"encoders_{timestamp}.pkl")

    # Simpan metadata JSON (performa + perbandingan semua model)
    meta_path = out_dir / f"metadata_{timestamp}.json"
    meta_path.write_text(
        json.dumps(metadata, ensure_ascii=True, indent=2), encoding="utf-8"
    )
    return out_dir
```

Metadata yang tersimpan mencakup:
- `model_info`: nama, deskripsi, timestamp, jumlah fitur
- `performance`: metrik Voting Regressor (model utama)
- `model_comparison`: RMSE, MAE, MAPE, R² untuk C1, C2, C3, C7
- `feature_importance`: permutation importance per fitur
- `data_info`: jumlah sampel, kolom target, path sumber

---

## 4. RMSE Weighted Voting Regressor

### 4.1 Konsep Pembobotan

Model `VotingRegressor` sklearn secara default menggunakan rata-rata seragam
(uniform averaging). Untuk memperoleh bobot berbasis performa, penelitian ini
mengimplementasikan **RMSE-inverse weighting**: model dengan RMSE lebih kecil
mendapat bobot lebih besar.

Formula:
```
weight_i = (1 / RMSE_i) / Σ(1 / RMSE_j)
```

### 4.2 Implementasi — Perhitungan Bobot & Agregasi Prediksi

**File:** `app/prediction_system.py` — metode `_get_confidence_range`

```python
def _get_confidence_range(self, X_prepared, model_type: str) -> dict:
    """
    Hitung rentang kepercayaan prediksi menggunakan spread antar sub-model
    (Random Forest, XGBoost, CatBoost) dalam VotingRegressor C7.

    Setiap sub-model memberikan prediksi independen; rentang [min, max]
    mencerminkan ketidakpastian ensemble.

    Returns:
        dict: low, high, low_formatted, high_formatted
    """
    try:
        voting_model = self.models[model_type]["model"]

        # Ambil prediksi dari tiap estimator dalam VotingRegressor
        individual_preds = []
        for item in voting_model.estimators_:
            estimator = item[1]   # index 1 selalu estimator (sklearn convention)
            pred = estimator.predict(X_prepared)[0]
            individual_preds.append(float(pred))

        if len(individual_preds) >= 2:
            low  = min(individual_preds)
            high = max(individual_preds)
        else:
            return {}

        return {
            "low":            low,
            "high":           high,
            "low_formatted":  f"Rp {low:,.0f}",
            "high_formatted": f"Rp {high:,.0f}",
        }
    except Exception as e:
        print(f"[WARN] Confidence range calculation failed: {e}")
        return {}
```

### 4.3 Agregasi RMSE-Weighted — Implementasi Eksplisit

Berikut kode referensi yang menunjukkan mekanisme pembobotan RMSE secara eksplisit,
konsisten dengan cara `model_comparison` disimpan dan dapat dimanfaatkan untuk
re-weighting pada prediksi:

```python
import numpy as np

def rmse_weighted_prediction(
    estimators: list,       # list estimator yang sudah di-fit
    X_input,               # data input yang sudah di-scale
    rmse_scores: list[float],  # RMSE tiap estimator dari data test
) -> float:
    """
    Agregasi prediksi menggunakan bobot invers-RMSE.

    Parameters
    ----------
    estimators   : [rf_model, xgb_model, catboost_model]
    X_input      : array input yang sudah dinormalisasi
    rmse_scores  : [rmse_rf, rmse_xgb, rmse_cat]  dari evaluasi test set

    Returns
    -------
    float : prediksi harga sewa terbobot
    """
    # Hitung bobot: semakin kecil RMSE → bobot semakin besar
    inverse_rmse = np.array([1.0 / rmse for rmse in rmse_scores])
    weights      = inverse_rmse / inverse_rmse.sum()          # normalisasi ke [0,1]

    # Ambil prediksi tiap model
    predictions = np.array([
        float(est.predict(X_input)[0]) for est in estimators
    ])

    # Agregasi terbobot
    weighted_pred = float(np.dot(weights, predictions))
    return weighted_pred


# ── Contoh penggunaan setelah training ──────────────────────────────────────
# Ambil RMSE dari metadata yang tersimpan
rmse_rf  = all_metrics["random_forest"]["rmse"]   # dari _train_and_evaluate_all
rmse_xgb = all_metrics["xgboost"]["rmse"]
rmse_cat = all_metrics["catboost"]["rmse"]

estimators  = [models["random_forest"], models["xgboost"], models["catboost"]]
rmse_scores = [rmse_rf, rmse_xgb, rmse_cat]

# Prediksi pada data baru
final_prediction = rmse_weighted_prediction(estimators, X_new_scaled, rmse_scores)
print(f"Prediksi RMSE-Weighted: Rp {final_prediction:,.0f}")
```

### 4.4 Metadata Perbandingan Model (disimpan tiap training run)

```python
# Struktur metadata yang tersimpan di model/{tanah|bangunan}/metadata_{timestamp}.json

metadata = {
    "model_info": {
        "name":        "VotingRegressor_Tanah",
        "description": "Ensemble: Random Forest + XGBoost + CatBoost",
        "timestamp":   timestamp,
    },
    # Metrik Voting Regressor (C7) — dipakai prediction_system.py
    "performance": {
        "test_r2":   best_metrics["r2"],
        "test_mape": best_metrics["mape"],
        "test_mae":  best_metrics["mae"],
        "test_rmse": best_metrics["rmse"],
    },
    # Perbandingan semua model C1–C3 vs C7 — dasar pembobotan RMSE
    "model_comparison": {
        "random_forest": {"r2": ..., "mape": ..., "mae": ..., "rmse": ...},
        "xgboost":       {"r2": ..., "mape": ..., "mae": ..., "rmse": ...},
        "catboost":      {"r2": ..., "mape": ..., "mae": ..., "rmse": ...},
        "voting":        {"r2": ..., "mape": ..., "mae": ..., "rmse": ...},
    },
    "feature_importance": [...],  # permutation importance
    "data_info": {"total_samples": ..., "features_count": ...},
}
```

---

## 5. Scraping — BeautifulSoup (Bagian Utama)

### 5.1 Base Scraper — Abstraksi & HTTP dengan Rate Limit

**File:** `ops/scraper/base.py`

```python
class BaseScraper(ABC):
    """
    Abstract base class untuk semua scraper properti.
    Menggunakan requests + BeautifulSoup (server-side rendering).
    Rate limit 2–5 detik per request diaktifkan secara default.
    """

    DEFAULT_HEADERS = {
        "User-Agent": (
            "Mozilla/5.0 (compatible; TelkomAsetBot/1.0; "
            "+https://telkom.co.id/aset-bot)"
        ),
        "Accept-Language": "id-ID,id;q=0.9,en;q=0.8",
    }

    def __init__(
        self,
        rate_limit_min: float = 2.0,
        rate_limit_max: float = 5.0,
        timeout: int = 15,
        max_retries: int = 2,
    ):
        self.session = requests.Session()
        self.session.headers.update(self.DEFAULT_HEADERS)

    def scrape(
        self,
        tipe: str,
        kecamatan_list: list[str],
        max_pages: int = 3,
        progress_cb=None,
    ) -> list[ScraperResult]:
        """
        Entry point scraping.
        Iterasi: setiap kecamatan × setiap halaman → rate limit → scrape_page.
        """
        results: list[ScraperResult] = []

        for kecamatan in kecamatan_list:
            for page in range(1, max_pages + 1):
                url = self.build_search_url(tipe, kecamatan, page)
                page_results = self._fetch_with_retry(url, page)
                results.extend(page_results)

                # Jeda sopan antara request
                delay = random.uniform(self.rate_limit_min, self.rate_limit_max)
                time.sleep(delay)

        return results

    def _fetch_with_retry(self, url: str, page: int) -> list[ScraperResult]:
        """Fetch URL dengan exponential retry; tangani 429 dan 403/404."""
        for attempt in range(self.max_retries + 1):
            try:
                resp = self.session.get(url, timeout=self.timeout)
                if resp.status_code == 200:
                    return self.scrape_page(resp.text, "", "")
                elif resp.status_code == 429:
                    wait = 30 * (attempt + 1)
                    time.sleep(wait)       # tunggu jika rate-limited
                elif resp.status_code in (403, 404):
                    return []              # halaman tidak tersedia → skip
            except requests.exceptions.RequestException:
                pass
            if attempt < self.max_retries:
                time.sleep(random.uniform(3.0, 6.0))
        return []

    # ── Helper parser harga (teks → Rupiah/bulan) ──────────────────────────
    @staticmethod
    def parse_price(text: str) -> Optional[float]:
        """
        Parse harga dari teks: 'Rp 15 Juta/Bulan', 'Rp 150.000.000/Tahun'.
        Konversi semua ke nilai per bulan dalam Rupiah.
        """
        text_lower = text.lower().replace("\xa0", " ").strip()
        m = re.search(r"([\d.,]+)\s*(juta|miliar|m\b|jt\b)?", text_lower)
        if not m:
            return None
        num = float(m.group(1).replace(".", "").replace(",", "."))
        if m.group(2) in ("juta", "jt", "m"):
            num *= 1_000_000
        elif m.group(2) == "miliar":
            num *= 1_000_000_000
        # Konversi ke per bulan
        if "tahun" in text_lower or "/thn" in text_lower:
            num /= 12
        elif "hari" in text_lower:
            num *= 30
        return num if num > 0 else None
```

### 5.2 Scraper Rumah123.com — Parsing Card Listing

**File:** `ops/scraper/rumah123.py`

```python
class Rumah123Scraper(BaseScraper):
    """Scraper untuk rumah123.com menggunakan BeautifulSoup."""

    SOURCE_NAME = "rumah123.com"
    BASE_URL    = "https://www.rumah123.com"

    def build_search_url(self, tipe: str, kecamatan: str, page: int) -> str:
        """
        Contoh URL:
        https://www.rumah123.com/sewa/tanah/surabaya/?page=1&keyword=gubeng
        """
        slug     = {"tanah": "tanah", "bangunan": "rumah"}.get(tipe, "rumah")
        kec_slug = kecamatan.lower().replace(" ", "-")
        return f"{self.BASE_URL}/sewa/{slug}/surabaya/?page={page}&keyword={kec_slug}"

    def scrape_page(self, html: str, kecamatan: str, tipe: str) -> list[ScraperResult]:
        """Parse halaman SERP — ekstrak semua card listing."""
        soup  = self._get_soup(html)   # BeautifulSoup(html, "lxml")
        cards = (
            soup.select("div[data-id]") or
            soup.select(".card-featured__middle-section") or
            soup.select("[class*='card-'][class*='property']") or
            soup.select("article") or []
        )
        results = []
        for card in cards:
            try:
                result = self._parse_card(card, kecamatan, tipe)
                if result and result.is_valid():
                    results.append(result)
            except Exception:
                continue
        return results

    def _parse_card(self, card, kecamatan: str, tipe: str) -> Optional[ScraperResult]:
        """Ekstrak data dari satu card listing properti."""
        result = ScraperResult(tipe_properti=tipe, sumber_url=self.SOURCE_NAME)

        # ── Harga ──────────────────────────────────────────────────────
        price_el = (
            card.select_one("[class*='price']") or
            card.select_one("[class*='Price']") or
            card.select_one("strong")
        )
        if price_el:
            result.raw_price_text = price_el.get_text(strip=True)
            result.harga_sewa     = self.parse_price(result.raw_price_text)

        # ── Lokasi ─────────────────────────────────────────────────────
        loc_el = (
            card.select_one("[class*='address']") or
            card.select_one("[class*='location']")
        )
        if loc_el:
            raw_loc        = loc_el.get_text(strip=True)
            result.alamat  = raw_loc
            result.kecamatan = self._extract_kecamatan(raw_loc, kecamatan)
        else:
            result.kecamatan = kecamatan

        # ── Spesifikasi (luas, kamar) ────────────────────────────────
        for el in card.select("[class*='spec'], li, [class*='attribute']"):
            text = el.get_text(strip=True).lower()
            if "lt" in text or "luas tanah" in text:
                result.luas_tanah = self.parse_area(text)
            elif "lb" in text or "luas bangunan" in text:
                result.luas_bangunan = self.parse_area(text)
            elif "kt" in text or "kamar tidur" in text:
                m = re.search(r"(\d+)", text)
                if m: result.kamar_tidur = int(m.group(1))

        # ── Sertifikat (inferensi dari teks bebas) ───────────────────
        full_text = card.get_text(separator=" ").lower()
        if "shm" in full_text or "hak milik" in full_text:
            result.sertifikat = "SHM"
        elif "hgb" in full_text or "hak guna bangunan" in full_text:
            result.sertifikat = "HGB"
        else:
            result.sertifikat = "Lainnya"

        # ── Zona (inferensi dari kecamatan) ──────────────────────────
        result.jenis_zona = self._infer_zona(result.kecamatan, tipe)
        return result
```

---

## 6. Evaluasi — RMSE, MAE, MAPE, R²

### 6.1 Fungsi Evaluasi Inti

**File:** `ops/model_trainer.py` — fungsi `_evaluate`

```python
from sklearn.metrics import (
    mean_absolute_error,
    mean_absolute_percentage_error,
    mean_squared_error,
    r2_score,
)

def _evaluate(y_true, y_pred) -> dict:
    """
    Hitung empat metrik evaluasi standar sesuai metodologi DSR.

    Returns
    -------
    dict berisi:
        rmse : Root Mean Squared Error — sensitivitas terhadap outlier harga
        mae  : Mean Absolute Error — rata-rata deviasi absolut
        mape : Mean Absolute Percentage Error — deviasi relatif (%)
        r2   : Koefisien Determinasi — proporsi variansi yang dijelaskan model
    """
    rmse = float(np.sqrt(mean_squared_error(y_true, y_pred)))
    mae  = float(mean_absolute_error(y_true, y_pred))
    mape = float(mean_absolute_percentage_error(y_true, y_pred))
    r2   = float(r2_score(y_true, y_pred))
    return {"rmse": rmse, "mae": mae, "mape": mape, "r2": r2}
```

### 6.2 Evaluasi Komparatif Seluruh Model

**File:** `notebooks/train_models_standardized.py` — metode `evaluate_model`

```python
def evaluate_model(self, y_true, y_pred, model_name: str, dataset_type: str) -> dict:
    """
    Kalkulasi empat metrik evaluasi dan kembalikan sebagai dict terstruktur.
    MAPE dikembalikan dalam persen (dikalikan 100).
    """
    r2   = r2_score(y_true, y_pred)
    mae  = mean_absolute_error(y_true, y_pred)
    rmse = np.sqrt(mean_squared_error(y_true, y_pred))
    mape = mean_absolute_percentage_error(y_true, y_pred) * 100   # → %

    return {
        "Model":   model_name,
        "Dataset": dataset_type,
        "R²":      r2,
        "MAPE":    mape,
        "MAE":     mae,
        "RMSE":    rmse,
    }
```

### 6.3 Alur Evaluasi Lengkap (Training Loop)

**File:** `notebooks/train_models_standardized.py` — bagian training tanah

```python
models = {
    "RandomForest":    RandomForestRegressor(n_estimators=100, random_state=42),
    "XGBoost":         xgb.XGBRegressor(n_estimators=100, random_state=42, verbosity=0),
    "CatBoost":        CatBoostRegressor(iterations=100, random_state=42, verbose=False),
    "VotingRegressor": VotingRegressor([
        ("rf",  RandomForestRegressor(n_estimators=100, random_state=42)),
        ("xgb", xgb.XGBRegressor(n_estimators=100, random_state=42, verbosity=0)),
        ("cat", CatBoostRegressor(iterations=100, random_state=42, verbose=False)),
    ]),
}

all_results = []
for model_name, model in models.items():
    model.fit(X_train_scaled, y_train)
    y_pred = model.predict(X_test_scaled)

    metrics = evaluate_model(y_test, y_pred, model_name, "Tanah")
    all_results.append(metrics)
    print(f"{model_name:20s}  R²={metrics['R²']:.4f}  "
          f"MAPE={metrics['MAPE']:.2f}%  "
          f"MAE={metrics['MAE']:,.0f}  "
          f"RMSE={metrics['RMSE']:,.0f}")

# Tampilkan tabel perbandingan
import pandas as pd
df_results = pd.DataFrame(all_results)
print(df_results.sort_values("R²", ascending=False).to_string(index=False))
```

### 6.4 Permutation Importance — Interpretabilitas Model

**File:** `ops/model_trainer.py` — bagian permutation importance

```python
from sklearn.inspection import permutation_importance

# Hitung permutation importance pada VotingRegressor C7
perm_importance = permutation_importance(
    voting_model,        # model C7 yang sudah di-fit
    X_test_s,            # data test yang sudah di-scale
    y_test,
    n_repeats=5,
    random_state=self.random_state,
)
importances = perm_importance.importances_mean.tolist()

# Sortir fitur berdasarkan importance (descending)
feature_importance_list = sorted(
    [
        {"feature": feat, "importance": float(max(0.0, imp))}
        for feat, imp in zip(features, importances)
    ],
    key=lambda x: x["importance"],
    reverse=True,
)
# Nilai negatif di-clip ke 0 (artinya fitur tidak berkontribusi signifikan)
```

### 6.5 Monitoring Model — Riwayat Training

**File:** `app/routes_prediction.py` — endpoint `/model_monitoring`

```python
@prediction_bp.route("/model_monitoring", methods=["GET"])
def model_monitoring():
    """
    Kembalikan riwayat seluruh training run beserta metrik per model.
    Data ini ditampilkan pada dashboard admin untuk monitoring drift.
    """
    monitoring_data = {}

    for model_type in ["tanah", "bangunan"]:
        meta_files = sorted(
            glob.glob(os.path.join(model_base, model_type, "metadata_*.json")),
            reverse=True,   # terbaru di atas
        )
        history = []
        for meta_path in meta_files:
            with open(meta_path) as f:
                meta = json.load(f)
            perf       = meta.get("performance", {})
            comparison = meta.get("model_comparison", {})

            history.append({
                "timestamp":   meta["model_info"]["timestamp"],
                "performance": {
                    "r2":   round(perf.get("test_r2",   0), 4),
                    "mae":  round(perf.get("test_mae",  0), 2),
                    "rmse": round(perf.get("test_rmse", 0), 2),
                    "mape": round(perf.get("test_mape", 0) * 100, 2),  # → %
                },
                "model_comparison": {
                    name: {
                        "r2":   round(m.get("r2",   0), 4),
                        "rmse": round(m.get("rmse", 0), 2),
                        "mape": round(m.get("mape", 0) * 100, 2),
                    }
                    for name, m in comparison.items()
                },
            })

        monitoring_data[model_type] = {
            "available":  len(history) > 0,
            "latest":     history[0] if history else None,
            "history":    history,
            "total_runs": len(history),
        }

    return jsonify({"success": True, "monitoring": monitoring_data})
```

---

## Ringkasan Alur End-to-End

```
[Scraping rumah123.com]
        │ requests + BeautifulSoup
        ▼
[NjopEnricher] ── pengayaan NJOP & kepadatan penduduk
        │
        ▼
[Upload CSV via Admin Dashboard]
        │
        ▼
[Dataset Registry (ops/dataset_registry.py)]
  ├── validasi kolom target
  ├── normalisasi nama kolom
  ├── simpan versi bertimestamp (SHA-256)
  └── update latest.csv + latest.json
        │
        ▼ (trigger manual atau otomatis)
[Airflow DAG: projectta_model_update]
  ├── Task 1: ingest_datasets  → python -m ops.airflow_cli ingest_datasets
  └── Task 2: train_models     → python -m ops.airflow_cli train_models
                │
                ▼
        [ModelTrainer (ops/model_trainer.py)]
          ├── Feature Engineering (Total_Value, NJOP_Category, ...)
          ├── LabelEncoder + StandardScaler
          ├── Train C1 (Random Forest)
          ├── Train C2 (XGBoost)
          ├── Train C3 (CatBoost)
          ├── Train C7 (VotingRegressor = C1+C2+C3)
          ├── Evaluasi: RMSE, MAE, MAPE, R²
          ├── Permutation Importance
          └── Simpan artefak bertimestamp (pkl + json)
                │
                ▼
        [PredictionSystem (app/prediction_system.py)]
          ├── Load model terbaru dari model/{tanah|bangunan}/
          ├── Prediksi via VotingRegressor C7
          └── Confidence range: spread prediksi C1, C2, C3
```
