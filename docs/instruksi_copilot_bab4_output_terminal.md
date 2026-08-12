# Instruksi untuk GitHub Copilot: Menjalankan Kode Bab IV dan Menampilkan Output Terminal

## Tujuan

Dokumen ini digunakan sebagai instruksi kerja untuk GitHub Copilot agar dapat membantu menjalankan setiap kode implementasi Bab IV, menampilkan hasil eksekusi di terminal, serta menyusun output yang dapat dimasukkan ke laporan Tugas Akhir. Fokus utama pekerjaan ini adalah menghasilkan bukti implementasi berupa output terminal asli, bukan output yang dibuat secara manual.

Konteks penelitian: **Sistem Prediksi Harga Sewa Properti Berbasis Voting Regressor dengan Pendekatan Data-Centric AI dan Apache Airflow**. Bab IV harus memuat kode dan hasil implementasi untuk tahapan scraping, pengayaan data, dataset registry, Data-Centric AI, pembangunan model, evaluasi model, dan penyimpanan artefak.

## Aturan Utama untuk Copilot

1. Jalankan kode pada repository lokal, jangan mengarang hasil output.
2. Setiap output yang dimasukkan ke laporan harus berasal dari terminal, file JSON, CSV, atau log hasil eksekusi aktual.
3. Apabila terdapat error, tampilkan error tersebut terlebih dahulu, lalu bantu perbaiki kode atau perintahnya.
4. Jangan mengubah logika utama model tanpa alasan teknis yang jelas.
5. Jika perlu membuat file runner tambahan, letakkan di folder `scripts/` agar tidak mengganggu struktur aplikasi utama.
6. Setiap proses harus menghasilkan output ringkas yang mudah dimasukkan ke Bab IV.
7. Gunakan bahasa Indonesia untuk komentar print dan ringkasan output.

---

# 1. Persiapan Environment

## Instruksi untuk Copilot

Periksa struktur repository dan pastikan file berikut tersedia:

```text
ops/model_trainer.py
ops/dataset_registry.py
ops/airflow_cli.py
ops/scraper/base.py
ops/scraper/rumah123.py
ops/scraper/njop_enricher.py
airflow/dags/projectta_model_update_dag.py
app/routes_prediction.py
app/prediction_system.py
```

Jalankan perintah berikut di terminal PowerShell atau terminal VS Code:

```bash
python --version
pip --version
```

Jika belum ada virtual environment, buat environment baru:

```bash
python -m venv .venv
```

Aktifkan environment:

```bash
.venv\Scripts\activate
```

Instal dependensi:

```bash
pip install -r requirements.txt
```

Jika `requirements.txt` belum lengkap, tambahkan dependensi berikut sesuai kebutuhan:

```bash
pip install pandas numpy scikit-learn joblib xgboost catboost beautifulsoup4 lxml requests flask apache-airflow
```

## Output yang harus ditampilkan di terminal

```text
[ENV] Python version: ...
[ENV] Pip version: ...
[ENV] Virtual environment aktif
[ENV] Dependency berhasil diperiksa
```

## Bukti untuk Bab IV

Masukkan screenshot terminal atau salin output terminal ke laporan sebagai bukti bahwa environment siap digunakan.

---

# 2. Membuat File Runner untuk Output Bab IV

## Instruksi untuk Copilot

Buat file baru berikut:

```text
scripts/run_bab4_outputs.py
```

File ini digunakan untuk menjalankan setiap tahapan Bab IV secara terpisah dan menampilkan output terminal yang rapi.

Gunakan kode dasar berikut, lalu sesuaikan import dengan struktur repository aktual.

```python
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))


def print_header(title: str) -> None:
    print("\n" + "=" * 80)
    print(title)
    print("=" * 80)


def find_dataset(dataset_type: str) -> Path | None:
    candidates = []

    if dataset_type == "tanah":
        candidates = [
            PROJECT_ROOT / "data" / "datasets" / "tanah" / "latest.csv",
            PROJECT_ROOT / "data" / "raw" / "tanah.csv",
            PROJECT_ROOT / "data" / "raw" / "tanah_surabaya.csv",
        ]
    elif dataset_type == "bangunan":
        candidates = [
            PROJECT_ROOT / "data" / "datasets" / "bangunan" / "latest.csv",
            PROJECT_ROOT / "data" / "raw" / "bangunan.csv",
            PROJECT_ROOT / "data" / "raw" / "bangunan_surabaya.csv",
        ]

    for path in candidates:
        if path.exists():
            return path
    return None


def show_dataset_summary(dataset_type: str) -> None:
    print_header(f"HASIL IDENTIFIKASI DATASET {dataset_type.upper()}")
    path = find_dataset(dataset_type)

    if path is None:
        print(f"[ERROR] Dataset {dataset_type} tidak ditemukan.")
        print("[INFO] Periksa folder data/raw atau data/datasets.")
        return

    df = pd.read_csv(path)
    print(f"[DATASET] Path file: {path}")
    print(f"[DATASET] Jumlah baris: {len(df)}")
    print(f"[DATASET] Jumlah kolom: {len(df.columns)}")
    print("[DATASET] Daftar kolom:")
    for col in df.columns:
        print(f"  - {col}")

    print("\n[DATASET] Contoh 5 data pertama:")
    print(df.head().to_string(index=False))


def run_price_parser_demo() -> None:
    print_header("HASIL PARSING HARGA SEWA")
    try:
        from ops.scraper.base import BaseScraper
    except Exception as exc:
        print(f"[ERROR] Gagal import BaseScraper: {exc}")
        return

    samples = [
        "Rp 15 Juta/Bulan",
        "Rp 150.000.000/Tahun",
        "Rp 2 Miliar/Tahun",
        "Rp 500.000/Hari",
    ]

    for text in samples:
        parsed = BaseScraper.parse_price(text)
        print(f"Input: {text:25s} -> Output per bulan: Rp {parsed:,.0f}" if parsed else f"Input: {text} -> gagal diparsing")


def run_dataset_registry_demo() -> None:
    print_header("HASIL DATASET REGISTRY")
    try:
        from ops.dataset_registry import ingest_dataset
    except Exception as exc:
        print(f"[ERROR] Gagal import ingest_dataset: {exc}")
        return

    for dataset_type in ["tanah", "bangunan"]:
        path = find_dataset(dataset_type)
        if path is None:
            print(f"[SKIP] Dataset {dataset_type} tidak ditemukan.")
            continue

        try:
            meta = ingest_dataset(dataset_type, path, project_root=PROJECT_ROOT)
            print(f"\n[REGISTRY] Dataset: {dataset_type}")
            print(json.dumps(meta, indent=2, ensure_ascii=False))
        except Exception as exc:
            print(f"[ERROR] Ingest dataset {dataset_type} gagal: {exc}")


def run_quality_validation_demo() -> None:
    print_header("HASIL VALIDASI KUALITAS DATASET")
    try:
        from app.routes_prediction import _validate_dataset_quality
    except Exception as exc:
        print(f"[ERROR] Gagal import _validate_dataset_quality: {exc}")
        return

    for dataset_type in ["tanah", "bangunan"]:
        path = find_dataset(dataset_type)
        if path is None:
            print(f"[SKIP] Dataset {dataset_type} tidak ditemukan.")
            continue

        df = pd.read_csv(path)
        result = _validate_dataset_quality(df, dataset_type)
        print(f"\n[VALIDASI] Dataset: {dataset_type}")
        print(json.dumps(result, indent=2, ensure_ascii=False))


def run_feature_engineering_preview() -> None:
    print_header("HASIL FEATURE ENGINEERING PREVIEW")

    tanah_path = find_dataset("tanah")
    if tanah_path:
        df = pd.read_csv(tanah_path).dropna()
        df = df.rename(columns={
            "NJOP (Rp/M²)": "Njop (Rp/M²)",
            "NJOP (Rp/m²)": "Njop (Rp/M²)",
            "Kepadatan Penduduk": "Kepadatan_Penduduk",
            "Kepadatan penduduk": "Kepadatan_Penduduk",
        })

        required = ["Njop (Rp/M²)", "Luas Tanah (M²)"]
        if all(col in df.columns for col in required):
            df["Total_Value"] = df["Njop (Rp/M²)"] * df["Luas Tanah (M²)"]
            df["NJOP_Category"] = pd.cut(
                df["Njop (Rp/M²)"],
                bins=[0, 2_000_000, 4_000_000, float("inf")],
                labels=[0, 1, 2],
            ).astype(int)
            print("\n[FEATURE] Dataset Tanah")
            print(df[["Kecamatan", "Njop (Rp/M²)", "Luas Tanah (M²)", "Total_Value", "NJOP_Category"]].head().to_string(index=False))
        else:
            print("[ERROR] Kolom wajib feature engineering tanah tidak lengkap.")

    bangunan_path = find_dataset("bangunan")
    if bangunan_path:
        df = pd.read_csv(bangunan_path).dropna()
        required = ["NJOP (Rp/m²)", "Luas Tanah (m²)", "Luas Bangunan (m²)", "Jumlah Lantai"]
        if all(col in df.columns for col in required):
            df["Building_Efficiency"] = df["Luas Bangunan (m²)"] / df["Luas Tanah (m²)"]
            df["Total_NJOP_Value"] = df["NJOP (Rp/m²)"] * df["Luas Tanah (m²)"]
            df["Floor_Space_Efficiency"] = df["Luas Bangunan (m²)"] / df["Jumlah Lantai"]
            df["NJOP_Category"] = pd.cut(
                df["NJOP (Rp/m²)"],
                bins=[0, 3_000_000, 5_000_000, float("inf")],
                labels=[0, 1, 2],
            ).astype(int)
            print("\n[FEATURE] Dataset Bangunan")
            cols = ["Kecamatan", "NJOP (Rp/m²)", "Luas Tanah (m²)", "Luas Bangunan (m²)", "Building_Efficiency", "Total_NJOP_Value", "Floor_Space_Efficiency", "NJOP_Category"]
            print(df[cols].head().to_string(index=False))
        else:
            print("[ERROR] Kolom wajib feature engineering bangunan tidak lengkap.")


def run_training_demo() -> None:
    print_header("HASIL TRAINING DAN EVALUASI MODEL")
    try:
        from ops.model_trainer import ModelTrainer
    except Exception as exc:
        print(f"[ERROR] Gagal import ModelTrainer: {exc}")
        return

    tanah_path = find_dataset("tanah")
    bangunan_path = find_dataset("bangunan")

    trainer = ModelTrainer(project_root=PROJECT_ROOT)

    try:
        results = trainer.train_from_files(
            tanah_csv=str(tanah_path) if tanah_path else None,
            bangunan_csv=str(bangunan_path) if bangunan_path else None,
        )
        print(json.dumps(results, indent=2, ensure_ascii=False))
    except Exception as exc:
        print(f"[ERROR] Training gagal: {exc}")


def show_artifacts() -> None:
    print_header("HASIL ARTEFAK MODEL")
    model_dir = PROJECT_ROOT / "model"

    if not model_dir.exists():
        print("[ERROR] Folder model belum tersedia.")
        return

    for model_type in ["tanah", "bangunan"]:
        out_dir = model_dir / model_type
        print(f"\n[ARTEFAK] {model_type.upper()}")
        if not out_dir.exists():
            print("Folder belum tersedia.")
            continue

        files = sorted(out_dir.glob("*"), reverse=True)
        for file in files[:10]:
            print(f"  - {file.name}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Runner output Bab IV Tugas Akhir")
    parser.add_argument(
        "--step",
        choices=[
            "dataset",
            "parser",
            "registry",
            "validation",
            "features",
            "training",
            "artifacts",
            "all",
        ],
        default="all",
        help="Tahapan yang ingin dijalankan",
    )
    args = parser.parse_args()

    if args.step in ["dataset", "all"]:
        show_dataset_summary("tanah")
        show_dataset_summary("bangunan")

    if args.step in ["parser", "all"]:
        run_price_parser_demo()

    if args.step in ["registry", "all"]:
        run_dataset_registry_demo()

    if args.step in ["validation", "all"]:
        run_quality_validation_demo()

    if args.step in ["features", "all"]:
        run_feature_engineering_preview()

    if args.step in ["training", "all"]:
        run_training_demo()

    if args.step in ["artifacts", "all"]:
        show_artifacts()


if __name__ == "__main__":
    main()
```

## Perintah untuk menjalankan semua tahapan

```bash
python scripts/run_bab4_outputs.py --step all
```

## Perintah untuk menjalankan tahapan tertentu

```bash
python scripts/run_bab4_outputs.py --step dataset
python scripts/run_bab4_outputs.py --step parser
python scripts/run_bab4_outputs.py --step registry
python scripts/run_bab4_outputs.py --step validation
python scripts/run_bab4_outputs.py --step features
python scripts/run_bab4_outputs.py --step training
python scripts/run_bab4_outputs.py --step artifacts
```

---

# 3. Output untuk Subbab 4.1.1 Sumber dan Karakteristik Dataset

## Instruksi untuk Copilot

Jalankan:

```bash
python scripts/run_bab4_outputs.py --step dataset
```

## Output yang harus muncul

```text
================================================================================
HASIL IDENTIFIKASI DATASET TANAH
================================================================================
[DATASET] Path file: ...
[DATASET] Jumlah baris: ...
[DATASET] Jumlah kolom: ...
[DATASET] Daftar kolom:
  - Kecamatan
  - Njop (Rp/M²)
  - Sertifikat
  - Luas Tanah (M²)
  - ...

[DATASET] Contoh 5 data pertama:
...
```

## Cara memasukkan ke Bab IV

Letakkan output ini pada subbab:

```text
4.1.1 Sumber dan Karakteristik Dataset
```

Tulis narasi berikut sebelum output:

```text
Untuk memastikan bahwa dataset dapat digunakan dalam pembangunan model, sistem terlebih dahulu membaca struktur data dan menampilkan jumlah baris, jumlah kolom, daftar atribut, serta contoh data awal. Output terminal berikut menunjukkan hasil identifikasi dataset tanah dan bangunan yang digunakan dalam penelitian.
```

---

# 4. Output untuk Subbab 4.1.2 Implementasi Scraping Data

## Instruksi untuk Copilot

Jalankan:

```bash
python scripts/run_bab4_outputs.py --step parser
```

## Output yang harus muncul

```text
================================================================================
HASIL PARSING HARGA SEWA
================================================================================
Input: Rp 15 Juta/Bulan        -> Output per bulan: Rp 15,000,000
Input: Rp 150.000.000/Tahun    -> Output per bulan: Rp 12,500,000
Input: Rp 2 Miliar/Tahun       -> Output per bulan: Rp 166,666,667
Input: Rp 500.000/Hari         -> Output per bulan: Rp 15,000,000
```

## Cara memasukkan ke Bab IV

Letakkan output ini setelah potongan kode `parse_price()` pada subbab:

```text
4.1.2 Implementasi Scraping Data Menggunakan BeautifulSoup
```

Tulis narasi berikut:

```text
Hasil pengujian fungsi parse_price() menunjukkan bahwa sistem mampu menyeragamkan berbagai format harga sewa menjadi satuan harga per bulan. Penyeragaman ini penting karena kolom harga sewa digunakan sebagai variabel target dalam pembangunan model regresi.
```

---

# 5. Output untuk Subbab 4.1.3 Pengayaan Data NJOP dan Kepadatan Penduduk

## Instruksi untuk Copilot

Apabila fungsi `NjopEnricher` belum memiliki demo output, tambahkan fungsi kecil di file runner untuk memanggil `enrich_dataframe()` pada 5 baris data pertama. Tampilkan kolom sebelum dan sesudah pengayaan.

Tambahkan fungsi berikut ke `scripts/run_bab4_outputs.py` apabila belum ada:

```python
def run_enrichment_demo() -> None:
    print_header("HASIL PENGAYAAN DATA NJOP DAN KEPADATAN PENDUDUK")
    try:
        from ops.scraper.njop_enricher import NjopEnricher
    except Exception as exc:
        print(f"[ERROR] Gagal import NjopEnricher: {exc}")
        return

    path = find_dataset("tanah")
    if path is None:
        print("[ERROR] Dataset tanah tidak ditemukan.")
        return

    df = pd.read_csv(path).head(5)
    print("[SEBELUM PENGAYAAN]")
    print(df.head().to_string(index=False))

    enricher = NjopEnricher()
    enriched = enricher.enrich_dataframe(df)

    print("\n[SESUDAH PENGAYAAN]")
    print(enriched.head().to_string(index=False))
```

Tambahkan pilihan `enrichment` pada argument `--step`, lalu jalankan:

```bash
python scripts/run_bab4_outputs.py --step enrichment
```

## Output yang harus muncul

```text
================================================================================
HASIL PENGAYAAN DATA NJOP DAN KEPADATAN PENDUDUK
================================================================================
[SEBELUM PENGAYAAN]
...

[SESUDAH PENGAYAAN]
...
```

## Cara memasukkan ke Bab IV

Letakkan output ini pada subbab:

```text
4.1.3 Implementasi Pengayaan Data Menggunakan NjopEnricher
```

Tulis narasi berikut:

```text
Output terminal menunjukkan bahwa proses pengayaan data mampu melengkapi nilai NJOP dan kepadatan penduduk berdasarkan kecamatan. Tahapan ini memperkuat dimensi credibility pada pendekatan Data-Centric AI karena data tambahan berasal dari referensi resmi.
```

---

# 6. Output untuk Subbab 4.2.1 Implementasi DAG Apache Airflow

## Instruksi untuk Copilot

Periksa apakah Airflow sudah dapat membaca DAG:

```bash
airflow dags list
```

Jika DAG muncul, jalankan pengujian DAG:

```bash
airflow dags test projectta_model_update 2026-01-01
```

Jika Airflow belum tersedia, jalankan minimal validasi import DAG:

```bash
python -m py_compile airflow/dags/projectta_model_update_dag.py
```

## Output yang harus muncul

```text
projectta_model_update
```

atau:

```text
DAG test completed successfully
```

atau jika hanya validasi syntax:

```text
Tidak ada error setelah py_compile dijalankan
```

## Cara memasukkan ke Bab IV

Letakkan output ini pada subbab:

```text
4.2.1 Implementasi DAG Apache Airflow
```

Tambahkan screenshot terminal atau screenshot tampilan DAG pada UI Airflow jika tersedia.

Narasi yang digunakan:

```text
Hasil pengujian DAG menunjukkan bahwa Airflow dapat membaca pipeline projectta_model_update. Pipeline ini terdiri atas task ingest_datasets dan train_models yang dijalankan secara berurutan untuk memastikan dataset terbaru diproses sebelum model dilatih.
```

---

# 7. Output untuk Subbab 4.2.2 Implementasi Dataset Registry

## Instruksi untuk Copilot

Jalankan:

```bash
python scripts/run_bab4_outputs.py --step registry
```

## Output yang harus muncul

```text
================================================================================
HASIL DATASET REGISTRY
================================================================================

[REGISTRY] Dataset: tanah
{
  "dataset_type": "tanah",
  "timestamp": "...",
  "sha256": "...",
  "versioned_path": "...",
  "latest_path": "...",
  "selected_version": "...csv"
}
```

## Cara memasukkan ke Bab IV

Letakkan output ini pada subbab:

```text
4.2.2 Implementasi Dataset Registry
```

Narasi yang digunakan:

```text
Hasil implementasi dataset registry menunjukkan bahwa dataset disimpan dalam dua bentuk, yaitu file versi bertimestamp dan file latest.csv sebagai pointer dataset aktif. Penggunaan nilai hash SHA-256 memungkinkan sistem mendeteksi perubahan isi dataset dan mendukung keterlacakan proses training.
```

---

# 8. Output untuk Subbab 4.3.1 Implementasi Cleaning Data

## Instruksi untuk Copilot

Tambahkan fungsi berikut pada `scripts/run_bab4_outputs.py` apabila belum tersedia:

```python
def run_cleaning_demo() -> None:
    print_header("HASIL CLEANING DATA")
    for dataset_type in ["tanah", "bangunan"]:
        path = find_dataset(dataset_type)
        if path is None:
            print(f"[SKIP] Dataset {dataset_type} tidak ditemukan.")
            continue

        df = pd.read_csv(path)
        before_rows = len(df)
        null_before = int(df.isnull().any(axis=1).sum())
        df_clean = df.dropna()
        after_rows = len(df_clean)

        print(f"\n[CLEANING] Dataset: {dataset_type}")
        print(f"Jumlah baris awal          : {before_rows}")
        print(f"Jumlah baris mengandung NaN: {null_before}")
        print(f"Jumlah baris setelah dropna: {after_rows}")
        print("Contoh data setelah cleaning:")
        print(df_clean.head().to_string(index=False))
```

Tambahkan pilihan `cleaning` pada argument `--step`, lalu jalankan:

```bash
python scripts/run_bab4_outputs.py --step cleaning
```

## Output yang harus muncul

```text
================================================================================
HASIL CLEANING DATA
================================================================================

[CLEANING] Dataset: tanah
Jumlah baris awal          : ...
Jumlah baris mengandung NaN: ...
Jumlah baris setelah dropna: ...
Contoh data setelah cleaning:
...
```

## Cara memasukkan ke Bab IV

Letakkan output ini pada subbab:

```text
4.3.1 Implementasi Cleaning Data
```

Narasi yang digunakan:

```text
Output terminal menunjukkan jumlah data sebelum dan sesudah proses cleaning. Tahapan ini memastikan bahwa data yang digunakan untuk pelatihan model tidak mengandung nilai kosong yang dapat mengganggu proses encoding, scaling, dan training model.
```

---

# 9. Output untuk Subbab 4.3.2 Implementasi Validasi Kualitas Dataset

## Instruksi untuk Copilot

Jalankan:

```bash
python scripts/run_bab4_outputs.py --step validation
```

## Output yang harus muncul

```text
================================================================================
HASIL VALIDASI KUALITAS DATASET
================================================================================

[VALIDASI] Dataset: tanah
{
  "total_rows": ...,
  "valid_rows": ...,
  "missing_columns": [],
  "null_report": {},
  "outlier_info": {
    "count": ...,
    "lower_bound": ...,
    "upper_bound": ...,
    "min_price": ...,
    "max_price": ...,
    "mean_price": ...
  },
  "unknown_kecamatan": [],
  "is_valid": true
}
```

## Cara memasukkan ke Bab IV

Letakkan output ini pada subbab:

```text
4.3.2 Implementasi Validasi Kualitas Dataset
```

Narasi yang digunakan:

```text
Hasil validasi kualitas dataset menunjukkan bahwa sistem memeriksa kelengkapan kolom wajib, nilai kosong, pencilan harga, dan validitas nama kecamatan. Validasi ini digunakan untuk memastikan data memenuhi standar kualitas sebelum digunakan dalam proses pembangunan model.
```

---

# 10. Output untuk Subbab 4.3.3 Implementasi Feature Engineering

## Instruksi untuk Copilot

Jalankan:

```bash
python scripts/run_bab4_outputs.py --step features
```

## Output yang harus muncul

```text
================================================================================
HASIL FEATURE ENGINEERING PREVIEW
================================================================================

[FEATURE] Dataset Tanah
Kecamatan  Njop (Rp/M²)  Luas Tanah (M²)  Total_Value  NJOP_Category
...

[FEATURE] Dataset Bangunan
Kecamatan  NJOP (Rp/m²)  Luas Tanah (m²)  Luas Bangunan (m²)  Building_Efficiency  Total_NJOP_Value  Floor_Space_Efficiency  NJOP_Category
...
```

## Cara memasukkan ke Bab IV

Letakkan output ini pada subbab:

```text
4.3.3 Implementasi Feature Engineering
```

Narasi yang digunakan:

```text
Output terminal memperlihatkan fitur baru yang dihasilkan dari proses feature engineering. Pada dataset tanah, sistem membentuk fitur Total_Value dan NJOP_Category. Pada dataset bangunan, sistem membentuk Building_Efficiency, Total_NJOP_Value, Floor_Space_Efficiency, dan NJOP_Category untuk memperkaya representasi data sebelum proses training.
```

---

# 11. Output untuk Subbab 4.3.4 Encoding dan Scaling

## Instruksi untuk Copilot

Tambahkan fungsi berikut pada `scripts/run_bab4_outputs.py`:

```python
def run_encoding_scaling_demo() -> None:
    print_header("HASIL ENCODING DAN SCALING")
    from sklearn.model_selection import train_test_split
    from sklearn.preprocessing import LabelEncoder, StandardScaler

    path = find_dataset("tanah")
    if path is None:
        print("[ERROR] Dataset tanah tidak ditemukan.")
        return

    df = pd.read_csv(path).dropna()
    df = df.rename(columns={
        "NJOP (Rp/M²)": "Njop (Rp/M²)",
        "NJOP (Rp/m²)": "Njop (Rp/M²)",
        "Kepadatan Penduduk": "Kepadatan_Penduduk",
        "Kepadatan penduduk": "Kepadatan_Penduduk",
    })

    df["Total_Value"] = df["Njop (Rp/M²)"] * df["Luas Tanah (M²)"]
    df["NJOP_Category"] = pd.cut(
        df["Njop (Rp/M²)"],
        bins=[0, 2_000_000, 4_000_000, float("inf")],
        labels=[0, 1, 2],
    ).astype(int)

    features = [
        "Kecamatan", "Njop (Rp/M²)", "Sertifikat", "Luas Tanah (M²)",
        "Jenis Zona", "Aksesibilitas", "Tingkat Keamanan", "Kepadatan_Penduduk",
        "Total_Value", "NJOP_Category"
    ]
    target = "Sewa Per Bulan (Rp)"

    X = df[features].copy()
    y = df[target].copy()

    categorical_cols = ["Kecamatan", "Sertifikat", "Jenis Zona", "Aksesibilitas", "Tingkat Keamanan"]
    for col in categorical_cols:
        enc = LabelEncoder()
        X[col] = enc.fit_transform(X[col].astype(str))
        print(f"[ENCODING] {col}: {len(enc.classes_)} kategori")

    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)

    scaler = StandardScaler()
    X_train_s = scaler.fit_transform(X_train)
    X_test_s = scaler.transform(X_test)

    print(f"[SPLIT] Data latih: {X_train_s.shape}")
    print(f"[SPLIT] Data uji  : {X_test_s.shape}")
    print("[SCALING] Contoh 3 baris hasil scaling:")
    print(pd.DataFrame(X_train_s, columns=features).head(3).to_string(index=False))
```

Tambahkan pilihan `encoding` pada argument `--step`, lalu jalankan:

```bash
python scripts/run_bab4_outputs.py --step encoding
```

## Output yang harus muncul

```text
================================================================================
HASIL ENCODING DAN SCALING
================================================================================
[ENCODING] Kecamatan: ... kategori
[ENCODING] Sertifikat: ... kategori
[ENCODING] Jenis Zona: ... kategori
[SPLIT] Data latih: (800, 10)
[SPLIT] Data uji  : (201, 10)
[SCALING] Contoh 3 baris hasil scaling:
...
```

## Cara memasukkan ke Bab IV

Letakkan output ini pada subbab:

```text
4.3.4 Implementasi Encoding dan Penskalaan Fitur
```

Narasi yang digunakan:

```text
Hasil encoding menunjukkan bahwa variabel kategorikal berhasil dikonversi menjadi nilai numerik menggunakan LabelEncoder. Setelah itu, fitur numerik distandardisasi menggunakan StandardScaler agar setiap fitur memiliki skala yang seimbang sebelum digunakan dalam pelatihan model.
```

---

# 12. Output untuk Subbab 4.4.1 sampai 4.4.3 Pembangunan Model

## Instruksi untuk Copilot

Jalankan:

```bash
python scripts/run_bab4_outputs.py --step training
```

## Output yang harus muncul

```text
================================================================================
HASIL TRAINING DAN EVALUASI MODEL
================================================================================
[train] Melatih random_forest...
[eval]  random_forest: R²=... MAPE=... RMSE=...
[train] Melatih xgboost...
[eval]  xgboost: R²=... MAPE=... RMSE=...
[train] Melatih catboost...
[eval]  catboost: R²=... MAPE=... RMSE=...
[train] Melatih voting...
[eval]  voting: R²=... MAPE=... RMSE=...
{
  "success": true,
  ...
}
```

## Cara memasukkan ke Bab IV

Letakkan output ini pada subbab:

```text
4.4.3 Implementasi Training dan Evaluasi Model
```

Narasi yang digunakan:

```text
Output terminal menunjukkan bahwa seluruh model berhasil dilatih dan dievaluasi menggunakan data uji. Model yang dievaluasi meliputi Random Forest, XGBoost, CatBoost, dan Voting Regressor. Setiap model menghasilkan nilai RMSE, MAE, MAPE, dan R² yang digunakan sebagai dasar perbandingan performa model.
```

---

# 13. Output untuk Subbab 4.5.1 Fungsi Evaluasi

## Instruksi untuk Copilot

Pastikan fungsi evaluasi menghasilkan empat metrik berikut:

```python
rmse = float(np.sqrt(mean_squared_error(y_true, y_pred)))
mae = float(mean_absolute_error(y_true, y_pred))
mape = float(mean_absolute_percentage_error(y_true, y_pred))
r2 = float(r2_score(y_true, y_pred))
```

Tambahkan output sederhana setelah evaluasi training:

```text
[EVALUASI] RMSE : ...
[EVALUASI] MAE  : ...
[EVALUASI] MAPE : ...
[EVALUASI] R²   : ...
```

## Cara memasukkan ke Bab IV

Letakkan setelah kode fungsi `_evaluate()` pada subbab:

```text
4.5.1 Implementasi Fungsi Evaluasi
```

Narasi yang digunakan:

```text
Fungsi evaluasi digunakan untuk menghitung empat metrik utama regresi, yaitu RMSE, MAE, MAPE, dan R². Keempat metrik tersebut digunakan karena mampu menggambarkan kesalahan prediksi secara absolut, relatif, dan kemampuan model dalam menjelaskan variasi data harga sewa.
```

---

# 14. Output untuk Subbab 4.5.2 Penyimpanan Artefak Model

## Instruksi untuk Copilot

Jalankan setelah proses training selesai:

```bash
python scripts/run_bab4_outputs.py --step artifacts
```

## Output yang harus muncul

```text
================================================================================
HASIL ARTEFAK MODEL
================================================================================

[ARTEFAK] TANAH
  - rental_price_model_....pkl
  - scaler_....pkl
  - features_....pkl
  - encoders_....pkl
  - metadata_....json

[ARTEFAK] BANGUNAN
  - rental_price_model_....pkl
  - scaler_....pkl
  - features_....pkl
  - encoders_....pkl
  - metadata_....json
```

## Cara memasukkan ke Bab IV

Letakkan output ini pada subbab:

```text
4.5.2 Implementasi Penyimpanan Artefak Model
```

Narasi yang digunakan:

```text
Output terminal menunjukkan bahwa proses training menghasilkan beberapa artefak model, yaitu model prediksi, scaler, daftar fitur, encoder, dan metadata. Artefak tersebut disimpan dengan timestamp agar setiap versi model dapat dilacak dan digunakan kembali apabila diperlukan.
```

---

# 15. Menyimpan Output Terminal ke File Log

## Instruksi untuk Copilot

Agar output dapat disalin dengan mudah ke laporan, jalankan perintah berikut:

```bash
python scripts/run_bab4_outputs.py --step all > output_bab4_terminal.txt
```

Untuk PowerShell, gunakan:

```powershell
python scripts/run_bab4_outputs.py --step all | Tee-Object -FilePath output_bab4_terminal.txt
```

## Output yang diharapkan

File berikut terbentuk:

```text
output_bab4_terminal.txt
```

File tersebut berisi seluruh output terminal dari tahapan Bab IV dan dapat digunakan sebagai dasar penulisan hasil implementasi.

---

# 16. Format Penempatan Kode dan Hasil pada Bab IV

Gunakan format berikut pada setiap subbab:

```text
[Paragraf Penjelasan]
Tahapan ini dilakukan untuk ....

[Letak File Kode]
Kode program pada tahapan ini berada pada file:
ops/....py

[Potongan Kode]
Masukkan kode inti, bukan seluruh isi file.

[Penjelasan Kode]
Kode tersebut berfungsi untuk ....

[Hasil Implementasi]
Masukkan output terminal asli, tabel hasil, atau screenshot terminal.

[Interpretasi Hasil]
Output tersebut menunjukkan bahwa ....
```

Contoh format penulisan:

```text
Kode program untuk proses validasi kualitas dataset berada pada file app/routes_prediction.py melalui fungsi _validate_dataset_quality(). Fungsi tersebut digunakan untuk memeriksa kelengkapan kolom, nilai kosong, outlier harga, dan validitas nama kecamatan.

[Potongan kode]
...

Berdasarkan output terminal, dataset tanah memiliki jumlah baris sebanyak ... dengan missing column sebanyak .... Selain itu, sistem mendeteksi ... data outlier pada kolom harga sewa. Hasil ini menunjukkan bahwa sistem mampu melakukan validasi kualitas data sebelum proses pembangunan model dilakukan.
```

---

# 17. Checklist Akhir untuk Copilot

Pastikan seluruh bukti berikut tersedia sebelum Bab IV disusun:

- [ ] Output identifikasi dataset tanah dan bangunan
- [ ] Output parser harga sewa
- [ ] Output pengayaan NJOP dan kepadatan penduduk
- [ ] Output validasi DAG Apache Airflow
- [ ] Output dataset registry bertimestamp dan SHA-256
- [ ] Output cleaning data
- [ ] Output validasi kualitas dataset
- [ ] Output feature engineering
- [ ] Output encoding dan scaling
- [ ] Output training Random Forest, XGBoost, CatBoost, dan Voting Regressor
- [ ] Output metrik RMSE, MAE, MAPE, dan R²
- [ ] Output artefak model `.pkl` dan metadata `.json`
- [ ] File `output_bab4_terminal.txt`
- [ ] Screenshot terminal atau log yang siap dimasukkan ke laporan

---

# 18. Catatan Penting untuk Penulisan Laporan

Jangan memasukkan seluruh kode program ke Bab IV karena akan membuat laporan terlalu panjang dan kurang fokus. Masukkan hanya kode utama yang mewakili proses, kemudian tampilkan hasil output terminal sebagai bukti implementasi. Kode lengkap dapat diletakkan pada lampiran atau repository GitHub.

Prioritas Bab IV adalah memperlihatkan hubungan antara kode dan hasil, sehingga setiap kode harus langsung diikuti output. Dengan pola ini, Bab IV akan lebih sesuai dengan masukan dosen karena menjelaskan implementasi teknis secara nyata, bukan hanya narasi konseptual.
