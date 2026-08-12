"""
scripts/run_bab4_outputs.py
===========================
Runner output Bab IV Tugas Akhir.

Jalankan semua tahapan:
    python scripts/run_bab4_outputs.py --step all

Jalankan tahapan tertentu:
    python scripts/run_bab4_outputs.py --step dataset
    python scripts/run_bab4_outputs.py --step parser
    python scripts/run_bab4_outputs.py --step registry
    python scripts/run_bab4_outputs.py --step validation
    python scripts/run_bab4_outputs.py --step features
    python scripts/run_bab4_outputs.py --step training
    python scripts/run_bab4_outputs.py --step artifacts
    python scripts/run_bab4_outputs.py --step enrichment
    python scripts/run_bab4_outputs.py --step cleaning
    python scripts/run_bab4_outputs.py --step encoding
"""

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


# ─── 1. Dataset Summary ───────────────────────────────────────────────────────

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


# ─── 2. Price Parser Demo ─────────────────────────────────────────────────────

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
        if parsed:
            print(f"Input: {text:25s} -> Output per bulan: Rp {parsed:,.0f}")
        else:
            print(f"Input: {text} -> gagal diparsing")


# ─── 3. Dataset Registry Demo ─────────────────────────────────────────────────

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


# ─── 4. Quality Validation Demo ───────────────────────────────────────────────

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


# ─── 5. Feature Engineering Preview ──────────────────────────────────────────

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
            print(f"Kolom tersedia: {list(df.columns)}")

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
            cols = [
                "Kecamatan", "NJOP (Rp/m²)", "Luas Tanah (m²)", "Luas Bangunan (m²)",
                "Building_Efficiency", "Total_NJOP_Value", "Floor_Space_Efficiency", "NJOP_Category",
            ]
            print(df[cols].head().to_string(index=False))
        else:
            print("[ERROR] Kolom wajib feature engineering bangunan tidak lengkap.")
            print(f"Kolom tersedia: {list(df.columns)}")


# ─── 6. Training Demo ─────────────────────────────────────────────────────────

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

    # Pastikan dataset tanah cukup besar (min 10 baris) sebelum training
    if tanah_path:
        df_check = pd.read_csv(tanah_path).dropna()
        if len(df_check) < 10:
            print(f"[WARNING] Dataset tanah hanya {len(df_check)} baris — terlalu kecil untuk training.")
            print("[INFO] Training tanah dilewati. Gunakan dataset yang lebih lengkap.")
            tanah_path = None

    try:
        results = trainer.train_from_files(
            tanah_csv=str(tanah_path) if tanah_path else None,
            bangunan_csv=str(bangunan_path) if bangunan_path else None,
        )
        print(json.dumps(results, indent=2, ensure_ascii=False))
    except Exception as exc:
        print(f"[ERROR] Training gagal: {exc}")


# ─── 7. Artifacts Summary ─────────────────────────────────────────────────────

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
            print("  Folder belum tersedia.")
            continue

        files = sorted(out_dir.glob("*"), reverse=True)
        for file in files[:10]:
            print(f"  - {file.name}")


# ─── 8. Enrichment Demo ───────────────────────────────────────────────────────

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


# ─── 9. Cleaning Demo ─────────────────────────────────────────────────────────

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


# ─── 10. Encoding & Scaling Demo ─────────────────────────────────────────────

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
        "Total_Value", "NJOP_Category",
    ]
    # Hanya gunakan kolom yang tersedia
    features = [f for f in features if f in df.columns]
    target = "Sewa Per Bulan (Rp)"
    if target not in df.columns:
        target = "Sewa per Bulan (Rp)"
    if target not in df.columns:
        print(f"[ERROR] Kolom target tidak ditemukan. Kolom tersedia: {list(df.columns)}")
        return

    X = df[features].copy()
    y = df[target].copy()

    categorical_cols = [
        c for c in ["Kecamatan", "Sertifikat", "Jenis Zona", "Aksesibilitas", "Tingkat Keamanan"]
        if c in features
    ]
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


# ─── Main ─────────────────────────────────────────────────────────────────────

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
            "enrichment",
            "cleaning",
            "encoding",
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

    if args.step in ["enrichment", "all"]:
        run_enrichment_demo()

    if args.step in ["cleaning", "all"]:
        run_cleaning_demo()

    if args.step in ["encoding", "all"]:
        run_encoding_scaling_demo()

    if args.step in ["training", "all"]:
        run_training_demo()

    if args.step in ["artifacts", "all"]:
        show_artifacts()


if __name__ == "__main__":
    main()
