#!/usr/bin/env python3
"""
Script untuk menjalankan pipeline Airflow DAG secara lokal
dan menyimpan output ke file TXT untuk keperluan Tugas Akhir.

Meniru alur DAG: ingest_datasets >> train_models

Jalankan:
    .venv\\Scripts\\python.exe scripts/output_airflow_dag.py
"""
import io
import json
import sys
from contextlib import redirect_stdout
from datetime import datetime
from pathlib import Path

# Setup project root
project_root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(project_root))

output_lines: list[str] = []


def log(text: str = "") -> None:
    """Tambahkan baris ke output dan juga print ke terminal."""
    output_lines.append(text)
    print(text)


def separator(char: str = "=", width: int = 80) -> None:
    log(char * width)


def header(title: str) -> None:
    log()
    separator()
    log(title)
    separator()


# ══════════════════════════════════════════════════════════════════════
# 0. INFORMASI DAG
# ══════════════════════════════════════════════════════════════════════
run_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

header("SIMULASI PIPELINE AIRFLOW DAG: projectta_model_update")
log(f"Waktu eksekusi  : {run_time}")
log(f"Project root    : {project_root}")
log()
log("Alur DAG:")
log("  Task 1: ingest_datasets  — Ingest/versioning dataset ke data/datasets/*/")
log("  Task 2: train_models     — Training 7 kombinasi model (C1-C7)")
log("  Flow  : ingest_datasets >> train_models")


# ══════════════════════════════════════════════════════════════════════
# 1. TASK: ingest_datasets
# ══════════════════════════════════════════════════════════════════════
header("TASK 1: ingest_datasets")

from ops.dataset_registry import ingest_dataset

ingest_results: dict = {"success": True, "ingested": [], "errors": []}


def find_dataset(dataset_type: str) -> Path | None:
    candidates = [
        project_root / "data" / "datasets" / dataset_type / "latest.csv",
        project_root / "data" / "raw" / f"Dataset_{dataset_type.capitalize()}_Surabaya.csv",
        project_root / "data" / "raw" / f"{dataset_type}.csv",
    ]
    for p in candidates:
        if p.exists():
            return p
    return None


for ds_type in ["tanah", "bangunan"]:
    ds_path = find_dataset(ds_type)
    if ds_path is None:
        log(f"  [SKIP] Dataset {ds_type} tidak ditemukan.")
        continue

    log(f"  [INGEST] Dataset {ds_type}: {ds_path.name}")
    try:
        meta = ingest_dataset(ds_type, ds_path, project_root=project_root)
        ingest_results["ingested"].append(meta)
        log(f"  [OK] Ingest {ds_type} berhasil.")
        log(f"    - Jumlah baris : {meta.get('row_count', 'N/A')}")
        log(f"    - Jumlah kolom : {meta.get('col_count', 'N/A')}")
        log(f"    - Timestamp    : {meta.get('timestamp', 'N/A')}")
    except Exception as exc:
        ingest_results["success"] = False
        ingest_results["errors"].append({"dataset_type": ds_type, "error": str(exc)})
        log(f"  [ERROR] Ingest {ds_type} gagal: {exc}")

log()
log("Hasil ingest_datasets (JSON):")
log(json.dumps(ingest_results, indent=2, ensure_ascii=False))


# ══════════════════════════════════════════════════════════════════════
# 2. TASK: train_models
# ══════════════════════════════════════════════════════════════════════
header("TASK 2: train_models")

from ops.model_trainer import ModelTrainer

trainer = ModelTrainer(project_root=project_root)

tanah_path = find_dataset("tanah")
bangunan_path = find_dataset("bangunan")

log(f"  Dataset tanah    : {tanah_path}")
log(f"  Dataset bangunan : {bangunan_path}")
log()

# Capture stdout dari trainer (yang print progress) ke output_lines juga
captured = io.StringIO()
with redirect_stdout(captured):
    train_results = trainer.train_from_files(
        tanah_csv=str(tanah_path) if tanah_path else None,
        bangunan_csv=str(bangunan_path) if bangunan_path else None,
    )

# Tambahkan captured output ke log
for line in captured.getvalue().splitlines():
    log(line)

log()
log("Hasil train_models (JSON):")
log(json.dumps(train_results, indent=2, ensure_ascii=False))


# ══════════════════════════════════════════════════════════════════════
# 3. RINGKASAN EVALUASI C1-C7
# ══════════════════════════════════════════════════════════════════════
header("RINGKASAN EVALUASI MODEL C1-C7")

for trained in train_results.get("models_trained", []):
    model_type = trained["model_type"]
    comparison = trained.get("model_comparison", {})
    perf = trained["performance"]

    log()
    log("-" * 80)
    log(f"  Dataset: {model_type.upper()}")
    log("-" * 80)
    log(
        f"  {'Model':<25s} {'R²':>10s} {'MAPE':>10s} {'MAE':>18s} {'RMSE':>18s}"
    )
    log("  " + "-" * 83)

    for cname, metrics in comparison.items():
        log(
            f"  {cname:<25s} {metrics['r2']:>10.4f} {metrics['mape']:>10.4f} "
            f"{metrics['mae']:>18,.2f} {metrics['rmse']:>18,.2f}"
        )

    log()
    log(f"  Model Utama (C7_voting) yang disimpan:")
    log(f"    R²   = {perf['test_r2']:.4f}")
    log(f"    MAPE = {perf['test_mape']:.4f}")
    log(f"    MAE  = {perf['test_mae']:,.2f}")
    log(f"    RMSE = {perf['test_rmse']:,.2f}")


# ══════════════════════════════════════════════════════════════════════
# 4. ARTEFAK YANG DIHASILKAN
# ══════════════════════════════════════════════════════════════════════
header("ARTEFAK MODEL YANG DIHASILKAN")

model_dir = project_root / "model"
for model_type in ["tanah", "bangunan"]:
    out_dir = model_dir / model_type
    log(f"\n  [{model_type.upper()}] {out_dir}")
    if not out_dir.exists():
        log("    (belum tersedia)")
        continue
    files = sorted(out_dir.glob("*"), key=lambda f: f.name, reverse=True)
    for f in files[:10]:
        size_kb = f.stat().st_size / 1024
        log(f"    - {f.name}  ({size_kb:,.1f} KB)")


# ══════════════════════════════════════════════════════════════════════
# PENUTUP
# ══════════════════════════════════════════════════════════════════════
log()
separator()
log(f"Pipeline DAG selesai pada: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
log(f"Status: {'SUKSES' if train_results.get('success') else 'GAGAL'}")
separator()


# ══════════════════════════════════════════════════════════════════════
# SIMPAN KE FILE
# ══════════════════════════════════════════════════════════════════════
output_path = project_root / "output_airflow_dag.txt"
output_path.write_text("\n".join(output_lines), encoding="utf-8")
print(f"\n[INFO] Output disimpan ke: {output_path}")
