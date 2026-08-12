#!/usr/bin/env python3
"""
Script untuk menampilkan output dari _build_models() beserta
hasil training & evaluasi (R², MAPE, MAE, RMSE) C1-C7,
lalu menyimpannya ke output_build_models.txt.
"""
import json
import sys
from pathlib import Path


project_root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(project_root))

from ops.model_trainer import ModelTrainer

trainer = ModelTrainer(project_root=project_root)
models = trainer._build_models()

output_lines = []
output_lines.append("=" * 70)
output_lines.append("OUTPUT dari _build_models()")
output_lines.append("=" * 70)
output_lines.append("")

for name, model in models.items():
    output_lines.append(f"--- Model: {name} ---")
    output_lines.append(f"Type : {type(model).__name__}")
    output_lines.append(f"Repr : {repr(model)}")
    output_lines.append("")

    # Tampilkan hyperparameters (get_params)
    params = model.get_params()
    output_lines.append("  Hyperparameters:")
    for k, v in sorted(params.items()):
        output_lines.append(f"    {k}: {v}")
    output_lines.append("")

output_lines.append("=" * 70)
output_lines.append("Total model yang di-build: " + str(len(models)))
output_lines.append("Keys: " + ", ".join(models.keys()))
output_lines.append("=" * 70)

# ──────────────────────────────────────────────────────────────────────
# Bagian 2: Training & Evaluasi C1-C7
# ──────────────────────────────────────────────────────────────────────
output_lines.append("")
output_lines.append("")
output_lines.append("=" * 70)
output_lines.append("HASIL TRAINING DAN EVALUASI MODEL (C1-C7)")
output_lines.append("=" * 70)

# Cari dataset
def find_dataset(dataset_type: str):
    candidates = []
    if dataset_type == "tanah":
        candidates = [
            project_root / "data" / "datasets" / "tanah" / "latest.csv",
            project_root / "data" / "raw" / "tanah.csv",
        ]
    elif dataset_type == "bangunan":
        candidates = [
            project_root / "data" / "datasets" / "bangunan" / "latest.csv",
            project_root / "data" / "raw" / "bangunan.csv",
        ]
    for path in candidates:
        if path.exists():
            return path
    return None


tanah_path = find_dataset("tanah")
bangunan_path = find_dataset("bangunan")

try:
    results = trainer.train_from_files(
        tanah_csv=str(tanah_path) if tanah_path else None,
        bangunan_csv=str(bangunan_path) if bangunan_path else None,
    )

    for trained in results.get("models_trained", []):
        model_type = trained["model_type"]
        output_lines.append("")
        output_lines.append("-" * 70)
        output_lines.append(f"  Dataset: {model_type.upper()}")
        output_lines.append("-" * 70)

        comparison = trained.get("model_comparison", {})

        # Header tabel
        output_lines.append(
            f"  {'Model':<25s} {'R²':>10s} {'MAPE':>10s} {'MAE':>18s} {'RMSE':>18s}"
        )
        output_lines.append("  " + "-" * 83)

        for cname, metrics in comparison.items():
            r2   = metrics["r2"]
            mape = metrics["mape"]
            mae  = metrics["mae"]
            rmse = metrics["rmse"]
            output_lines.append(
                f"  {cname:<25s} {r2:>10.4f} {mape:>10.4f} {mae:>18,.2f} {rmse:>18,.2f}"
            )

        output_lines.append("")

        # Tampilkan juga performance model utama (C7_voting)
        perf = trained["performance"]
        output_lines.append(f"  Model Utama (C7_voting) yang disimpan:")
        output_lines.append(f"    R²   = {perf['test_r2']:.4f}")
        output_lines.append(f"    MAPE = {perf['test_mape']:.4f}")
        output_lines.append(f"    MAE  = {perf['test_mae']:,.2f}")
        output_lines.append(f"    RMSE = {perf['test_rmse']:,.2f}")

    output_lines.append("")
    output_lines.append("=" * 70)
    output_lines.append("Training selesai.")
    output_lines.append("=" * 70)

except Exception as exc:
    output_lines.append(f"\n[ERROR] Training gagal: {exc}")

# ──────────────────────────────────────────────────────────────────────
# Simpan ke file
# ──────────────────────────────────────────────────────────────────────
output_text = "\n".join(output_lines)

output_path = project_root / "output_build_models.txt"
output_path.write_text(output_text, encoding="utf-8")

print(output_text)
print(f"\n[INFO] Output disimpan ke: {output_path}")
