#!/usr/bin/env python3
"""Dataset registry/versioning utilities.

Goal:
- Every uploaded dataset is stored in a versioned location for audit/reuse.
- A stable `latest.csv` pointer is maintained per dataset type.

This module is used by both the Flask web upload flow and Airflow tasks.
"""

from __future__ import annotations

import hashlib
import json
import shutil
from datetime import datetime
from pathlib import Path

import pandas as pd


def _project_root() -> Path:
    # ops/ -> project root
    return Path(__file__).resolve().parents[1]


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _atomic_write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(path)


def _atomic_copy(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_suffix(dst.suffix + ".tmp")
    shutil.copyfile(src, tmp)
    tmp.replace(dst)


def _coerce_root(project_root: str | Path | None) -> Path:
    if project_root is None:
        return _project_root()
    return Path(project_root)


def _normalize_dataset_frame(dataset_type: str, frame: pd.DataFrame) -> pd.DataFrame:
    """Normalize dataset column names to the canonical schema used by training."""

    rename_map: dict[str, str] = {}

    if dataset_type == "tanah":
        rename_map = {
            "NJOP (Rp/M²)": "Njop (Rp/M²)",
            "NJOP (Rp/m²)": "Njop (Rp/M²)",
            "Sewa per Bulan (Rp)": "Sewa Per Bulan (Rp)",
            "Kepadatan Penduduk": "Kepadatan_Penduduk",
            "Kepadatan penduduk": "Kepadatan_Penduduk",
        }
    elif dataset_type == "bangunan":
        rename_map = {
            "Sewa Per Bulan (Rp)": "Sewa per Bulan (Rp)",
        }

    if rename_map:
        frame = frame.rename(columns={src: dst for src, dst in rename_map.items() if src in frame.columns})

    return frame


def datasets_dir(project_root: str | Path | None = None) -> Path:
    root = _coerce_root(project_root)
    return root / "data" / "datasets"


def latest_dataset_path(dataset_type: str, project_root: str | Path | None = None) -> Path:
    return datasets_dir(project_root) / dataset_type / "latest.csv"


def latest_metadata_path(dataset_type: str, project_root: str | Path | None = None) -> Path:
    return datasets_dir(project_root) / dataset_type / "latest.json"


def ingest_dataset(
    dataset_type: str,
    source_csv_path: str | Path,
    *,
    project_root: str | Path | None = None,
    validate_target_column: bool = True,
) -> dict:
    """Ingest a dataset CSV, store a versioned copy, and update latest.csv.

    Returns a metadata dict (also persisted as JSON next to the versioned file).
    """

    root = Path(project_root) if project_root is not None else _project_root()
    source = Path(source_csv_path)

    if not source.exists():
        raise FileNotFoundError(str(source))
    if source.suffix.lower() != ".csv":
        raise ValueError(f"Expected .csv file, got: {source.name}")

    if validate_target_column:
        header = source.open("r", encoding="utf-8", errors="replace").readline().strip("\n\r")
        cols = [c.strip().strip('"') for c in header.split(",")]
        if dataset_type == "tanah" and not ({"Sewa Per Bulan (Rp)", "Sewa per Bulan (Rp)"} & set(cols)):
            raise ValueError("Missing required column: 'Sewa Per Bulan (Rp)'")
        if dataset_type == "bangunan" and not ({"Sewa per Bulan (Rp)", "Sewa Per Bulan (Rp)"} & set(cols)):
            raise ValueError("Missing required column: 'Sewa per Bulan (Rp)'")

    frame = pd.read_csv(source)
    frame = _normalize_dataset_frame(dataset_type, frame)

    if dataset_type == "tanah" and "Sewa Per Bulan (Rp)" not in frame.columns:
        raise ValueError("Missing required column: 'Sewa Per Bulan (Rp)'")
    if dataset_type == "bangunan" and "Sewa per Bulan (Rp)" not in frame.columns:
        raise ValueError("Missing required column: 'Sewa per Bulan (Rp)'")

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    sha_full = _sha256_file(source)
    sha_short = sha_full[:12]

    dataset_dir = datasets_dir(root) / dataset_type
    versioned_path = dataset_dir / f"{ts}_{sha_short}.csv"
    latest_path = dataset_dir / "latest.csv"
    latest_meta_path = dataset_dir / "latest.json"

    frame.to_csv(versioned_path, index=False)
    frame.to_csv(latest_path, index=False)

    meta = {
        "dataset_type": dataset_type,
        "timestamp": ts,
        "source": str(source),
        "sha256": sha_full,
        "versioned_path": str(versioned_path),
        "latest_path": str(latest_path),
        "selected_version": versioned_path.name,
    }
    _atomic_write_text(dataset_dir / f"{ts}_{sha_short}.json", json.dumps(meta, ensure_ascii=True, indent=2))
    _atomic_write_text(latest_meta_path, json.dumps(meta, ensure_ascii=True, indent=2))
    return meta


def list_versions(dataset_type: str, project_root: str | Path | None = None) -> list[Path]:
    root = Path(project_root) if project_root is not None else _project_root()
    d = datasets_dir(root) / dataset_type
    if not d.exists():
        return []
    return sorted([p for p in d.glob("*.csv") if p.name != "latest.csv"], reverse=True)


def set_latest_dataset(
    dataset_type: str,
    version_filename: str,
    *,
    project_root: str | Path | None = None,
) -> dict:
    """Point latest.csv to a specific version file (by filename)."""

    root = Path(project_root) if project_root is not None else _project_root()
    dataset_dir = datasets_dir(root) / dataset_type
    version_path = (dataset_dir / version_filename).resolve()

    # Prevent path traversal.
    if dataset_dir.resolve() not in version_path.parents:
        raise ValueError("Invalid version filename")
    if not version_path.exists():
        raise FileNotFoundError(str(version_path))
    if version_path.name == "latest.csv":
        raise ValueError("Cannot set latest.csv to itself")

    latest_path = dataset_dir / "latest.csv"
    latest_meta_path = dataset_dir / "latest.json"
    _atomic_copy(version_path, latest_path)

    # Try to reuse metadata from the versioned manifest if present.
    version_meta_path = version_path.with_suffix(".json")
    version_meta = None
    if version_meta_path.exists():
        try:
            version_meta = json.loads(version_meta_path.read_text(encoding="utf-8"))
        except Exception:
            version_meta = None

    meta = {
        "dataset_type": dataset_type,
        "latest_path": str(latest_path),
        "selected_version": version_path.name,
        "selected_version_metadata": version_meta,
    }

    _atomic_write_text(latest_meta_path, json.dumps(meta, ensure_ascii=True, indent=2))
    return meta


def get_active_version(
    dataset_type: str,
    *,
    project_root: str | Path | None = None,
) -> dict | None:
    root = Path(project_root) if project_root is not None else _project_root()
    meta_path = latest_metadata_path(dataset_type, project_root=root)
    if not meta_path.exists():
        return None
    try:
        return json.loads(meta_path.read_text(encoding="utf-8"))
    except Exception:
        return None


def list_versions_with_metadata(
    dataset_type: str,
    *,
    project_root: str | Path | None = None,
    limit: int = 50,
) -> list[dict]:
    root = Path(project_root) if project_root is not None else _project_root()
    out: list[dict] = []
    for csv_path in list_versions(dataset_type, project_root=root)[:limit]:
        meta_path = csv_path.with_suffix(".json")
        meta = None
        if meta_path.exists():
            try:
                meta = json.loads(meta_path.read_text(encoding="utf-8"))
            except Exception:
                meta = None
        out.append(
            {
                "filename": csv_path.name,
                "path": str(csv_path),
                "metadata": meta,
            }
        )
    return out
