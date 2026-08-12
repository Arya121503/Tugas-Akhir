"""
ops/scraper/njop_version_manager.py
=====================================
Mengelola versi data NJOP per tahun PERWALI.

Struktur penyimpanan:
  app/static/data/njop_versions/
    manifest.json              ← daftar semua versi + versi aktif
    njop_2017_YYYYMMDD.json    ← versi PERWALI 2017 (bawaan)
    njop_2020_YYYYMMDD.json    ← versi upload baru
    ...

Versi aktif (active_version) adalah file yang digunakan NjopEnricher.
"""

from __future__ import annotations

import json
import shutil
from datetime import datetime, date
from pathlib import Path
from typing import Optional

# Path resolver:
# __file__ = /app/ops/scraper/njop_version_manager.py
# parents[2] = /app  (project root)
# Data ada di: /app/app/static/data  ← sesuai struktur project
_PROJECT_ROOT = Path(__file__).resolve().parents[2]
_DATA_DIR     = _PROJECT_ROOT / "app" / "static" / "data"
_VERS_DIR     = _DATA_DIR / "njop_versions"
_MANIFEST     = _VERS_DIR / "manifest.json"
_ACTIVE_FILE  = _DATA_DIR / "njop_data.json"   # file yang dibaca NjopEnricher

# Siklus pembaruan NJOP dalam tahun
NJOP_CYCLE_YEARS = 3


# ─── Internal helpers ─────────────────────────────────────────────────────────

def _ensure_dirs():
    _VERS_DIR.mkdir(parents=True, exist_ok=True)


def _load_manifest() -> dict:
    if _MANIFEST.exists():
        try:
            return json.loads(_MANIFEST.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"versions": [], "active_version": None}


def _save_manifest(manifest: dict):
    _ensure_dirs()
    tmp = _MANIFEST.with_suffix(".tmp")
    tmp.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(_MANIFEST)


def _expiry_year(perwali_year: int) -> int:
    """Tahun kedaluwarsa = tahun PERWALI + siklus (3 tahun)."""
    return perwali_year + NJOP_CYCLE_YEARS


def _is_expired(perwali_year: int) -> bool:
    return date.today().year >= _expiry_year(perwali_year)


# ─── Inisialisasi versi default dari njop_data.json bawaan ───────────────────

def initialize_default_version():
    """
    Registrasikan njop_data.json bawaan (PERWALI 2017) sebagai versi pertama
    jika belum ada manifest. Dipanggil saat app start atau route pertama kali.
    """
    _ensure_dirs()
    manifest = _load_manifest()

    if manifest["versions"]:
        return  # Sudah ada versi, skip

    if not _ACTIVE_FILE.exists():
        return

    # Salin file bawaan ke folder versions
    ts       = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"njop_2017_{ts}.json"
    dest     = _VERS_DIR / filename
    shutil.copy2(_ACTIVE_FILE, dest)

    entry = {
        "filename":     filename,
        "perwali_year": 2017,
        "label":        "PERWALI No. 2 Tahun 2017",
        "uploaded_at":  ts,
        "uploaded_by":  "system",
        "is_active":    True,
        "note":         "Versi bawaan — data awal",
        "expires_year": _expiry_year(2017),
        "is_expired":   _is_expired(2017),
    }
    manifest["versions"].append(entry)
    manifest["active_version"] = filename
    _save_manifest(manifest)


# ─── Public API ───────────────────────────────────────────────────────────────

def list_versions() -> list[dict]:
    """Kembalikan semua versi beserta status kadaluarsa yang di-refresh."""
    manifest = _load_manifest()
    versions = manifest.get("versions", [])
    active   = manifest.get("active_version")

    result = []
    for v in versions:
        v = v.copy()
        v["is_active"]  = (v["filename"] == active)
        v["is_expired"] = _is_expired(v.get("perwali_year", 9999))
        v["expires_year"] = _expiry_year(v.get("perwali_year", 9999))
        # Berapa tahun sejak terakhir update
        current_year     = date.today().year
        perwali_year     = v.get("perwali_year", current_year)
        years_since      = current_year - perwali_year
        v["years_since"] = years_since
        result.append(v)

    return sorted(result, key=lambda x: x.get("perwali_year", 0), reverse=True)


def get_active_version() -> Optional[dict]:
    """Kembalikan metadata versi aktif, atau None."""
    manifest = _load_manifest()
    active   = manifest.get("active_version")
    if not active:
        return None
    for v in manifest.get("versions", []):
        if v["filename"] == active:
            v = v.copy()
            v["is_expired"]  = _is_expired(v.get("perwali_year", 9999))
            v["expires_year"] = _expiry_year(v.get("perwali_year", 9999))
            v["years_since"] = date.today().year - v.get("perwali_year", date.today().year)
            return v
    return None


def add_version(
    json_data: dict,
    perwali_year: int,
    label: str,
    uploaded_by: str = "admin",
    note: str = "",
) -> dict:
    """
    Tambahkan versi NJOP baru dari dict JSON yang sudah diparse.
    Otomatis menjadi versi aktif.

    Returns: metadata entry yang baru dibuat.
    """
    _ensure_dirs()

    # Validasi struktur dasar
    if not isinstance(json_data, dict) or len(json_data) == 0:
        raise ValueError("Data NJOP tidak valid — harus berupa dict dengan key nama kecamatan")

    # Cek minimal ada satu kecamatan dengan minimal satu kelas
    sample_kec   = next(iter(json_data))
    sample_entry = json_data[sample_kec]
    if not isinstance(sample_entry, dict):
        raise ValueError(f"Format data NJOP tidak valid untuk kecamatan '{sample_kec}'")

    ts       = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"njop_{perwali_year}_{ts}.json"
    dest     = _VERS_DIR / filename

    # Simpan file versi baru
    dest.write_text(json.dumps(json_data, ensure_ascii=False, indent=2), encoding="utf-8")

    # Tandai semua versi lain sebagai tidak aktif
    manifest = _load_manifest()
    for v in manifest["versions"]:
        v["is_active"] = False

    entry = {
        "filename":     filename,
        "perwali_year": perwali_year,
        "label":        label or f"PERWALI Tahun {perwali_year}",
        "uploaded_at":  ts,
        "uploaded_by":  uploaded_by,
        "is_active":    True,
        "note":         note,
        "expires_year": _expiry_year(perwali_year),
        "is_expired":   _is_expired(perwali_year),
        "kecamatan_count": len(json_data),
    }
    manifest["versions"].append(entry)
    manifest["active_version"] = filename
    _save_manifest(manifest)

    # Update njop_data.json aktif
    _update_active_file(dest)

    return entry


def activate_version(filename: str) -> dict:
    """
    Set versi tertentu sebagai aktif dan update njop_data.json.
    Returns metadata versi yang diaktifkan.
    """
    manifest = _load_manifest()
    target   = None

    for v in manifest["versions"]:
        if v["filename"] == filename:
            target = v
        v["is_active"] = (v["filename"] == filename)

    if target is None:
        raise FileNotFoundError(f"Versi '{filename}' tidak ditemukan")

    ver_path = _VERS_DIR / filename
    if not ver_path.exists():
        raise FileNotFoundError(f"File '{filename}' tidak ada di disk")

    manifest["active_version"] = filename
    _save_manifest(manifest)
    _update_active_file(ver_path)

    return target


def _update_active_file(source: Path):
    """Salin file versi ke njop_data.json yang digunakan NjopEnricher."""
    tmp = _ACTIVE_FILE.with_suffix(".tmp")
    shutil.copy2(source, tmp)
    tmp.replace(_ACTIVE_FILE)


def get_expiry_warning() -> Optional[dict]:
    """
    Kembalikan peringatan jika versi aktif sudah kedaluwarsa atau mendekati.
    Returns None jika tidak ada peringatan.
    """
    active = get_active_version()
    if not active:
        return None

    years_since  = active.get("years_since", 0)
    expires_year = active.get("expires_year", 9999)
    current_year = date.today().year

    if active.get("is_expired"):
        return {
            "level":   "danger",
            "message": (
                f"Data NJOP sudah kedaluwarsa sejak tahun {expires_year}. "
                f"Sudah {years_since} tahun sejak PERWALI {active['perwali_year']}. "
                "Pertimbangkan untuk mengunggah data NJOP terbaru."
            ),
        }
    elif years_since >= 2:
        return {
            "level":   "warning",
            "message": (
                f"Data NJOP akan kedaluwarsa tahun {expires_year} "
                f"({expires_year - current_year} tahun lagi). "
                "Persiapkan data NJOP terbaru jika sudah tersedia."
            ),
        }
    return None


def validate_njop_json(data: dict) -> tuple[bool, str]:
    """
    Validasi struktur JSON NJOP yang akan diupload.
    Returns: (is_valid, error_message)
    """
    if not isinstance(data, dict) or len(data) == 0:
        return False, "File harus berupa JSON object dengan key nama kecamatan"

    errors = []
    required_fields = {"recommended_njop"}

    for kec, kelas_dict in list(data.items())[:5]:   # cek 5 kecamatan pertama
        if not isinstance(kelas_dict, dict):
            errors.append(f"Kecamatan '{kec}': nilai harus berupa object kelas NJOP")
            continue
        for kelas, entry in list(kelas_dict.items())[:3]:
            if not isinstance(entry, dict):
                errors.append(f"'{kec}.{kelas}': bukan object")
                continue
            missing = required_fields - set(entry.keys())
            if missing:
                errors.append(f"'{kec}.{kelas}': field '{missing}' tidak ada")

    if errors:
        return False, "; ".join(errors[:3])
    return True, ""
