#!/usr/bin/env python3
"""Small CLI helpers intended for Airflow tasks.

Keep this file dependency-light and avoid importing Flask app code.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime
from pathlib import Path

from ops.dataset_registry import ingest_dataset


def _project_root() -> Path:
    # ops/ -> project root
    return Path(__file__).resolve().parents[1]


def _default_dataset_latest_path(project_root: Path, dataset_type: str) -> Path:
    # Versioned datasets live here; latest is always overwritten.
    return project_root / "data" / "datasets" / dataset_type / "latest.csv"


def _fallback_raw_dataset_path(project_root: Path, dataset_type: str) -> Path:
    if dataset_type == "tanah":
        return project_root / "data" / "raw" / "Dataset_Tanah_Surabaya.csv"
    if dataset_type == "bangunan":
        return project_root / "data" / "raw" / "Dataset_Bangunan_Surabaya.csv"
    raise ValueError(f"Unknown dataset_type: {dataset_type}")


def _ingest_one(project_root: Path, dataset_type: str, source: Path) -> dict:
    if not source.exists():
        raise FileNotFoundError(str(source))
    if source.suffix.lower() != ".csv":
        raise ValueError(f"Expected .csv file, got: {source.name}")

    return ingest_dataset(dataset_type, source, project_root=project_root)


def cmd_ingest_datasets(args: argparse.Namespace) -> int:
    project_root = _project_root()

    results = {
        "success": True,
        "ingested": [],
        "errors": [],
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

    _maybe_ingest("tanah", args.tanah_source)
    _maybe_ingest("bangunan", args.bangunan_source)

    # If no sources are provided, treat this as a no-op so DAGs can still run
    # training against already-ingested `data/datasets/*/latest.csv`.
    if not results["ingested"] and not results["errors"]:
        results["success"] = True
        results["message"] = "No dataset sources provided; ingest skipped (noop)"

    print(json.dumps(results, ensure_ascii=True))
    return 0 if results.get("success") else 1


def cmd_train_models(args: argparse.Namespace) -> int:
    # Import inside the command so module import stays cheap.
    from ops.model_trainer import ModelTrainer

    project_root = _project_root()
    trainer = ModelTrainer(project_root=project_root)

    # Prefer versioned latest datasets if available.
    tanah_path = Path(args.tanah) if args.tanah else _default_dataset_latest_path(project_root, "tanah")
    if not tanah_path.exists():
        tanah_path = _fallback_raw_dataset_path(project_root, "tanah")

    bangunan_path = Path(args.bangunan) if args.bangunan else _default_dataset_latest_path(project_root, "bangunan")
    if not bangunan_path.exists():
        bangunan_path = _fallback_raw_dataset_path(project_root, "bangunan")

    results = trainer.train_from_files(
        tanah_csv=str(tanah_path) if tanah_path.exists() else None,
        bangunan_csv=str(bangunan_path) if bangunan_path.exists() else None,
    )

    # Emit a single JSON payload so Airflow logs are easy to parse.
    print(json.dumps(results, ensure_ascii=True))
    return 0 if results.get("success") else 1


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="ops/airflow_cli.py")
    sub = p.add_subparsers(dest="command", required=True)

    p_ingest = sub.add_parser("ingest_datasets", help="Ingest/version datasets and update latest.csv")
    p_ingest.add_argument(
        "--tanah-source",
        default=os.environ.get("TANAH_DATASET_SOURCE"),
        help="Source CSV path for tanah (or env TANAH_DATASET_SOURCE)",
    )
    p_ingest.add_argument(
        "--bangunan-source",
        default=os.environ.get("BANGUNAN_DATASET_SOURCE"),
        help="Source CSV path for bangunan (or env BANGUNAN_DATASET_SOURCE)",
    )
    p_ingest.set_defaults(func=cmd_ingest_datasets)

    p_train = sub.add_parser("train_models", help="Train/update ML models from CSV")
    p_train.add_argument(
        "--tanah",
        default=None,
        help="Path to tanah CSV (default: data/raw/Dataset_Tanah_Surabaya.csv)",
    )
    p_train.add_argument(
        "--bangunan",
        default=None,
        help="Path to bangunan CSV (default: data/raw/Dataset_Bangunan_Surabaya.csv)",
    )
    p_train.set_defaults(func=cmd_train_models)

    return p


def main(argv: list[str]) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
