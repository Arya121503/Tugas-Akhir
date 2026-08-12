"""
ops/scraper/csv_converter.py
=============================
Mengkonversi list ScraperResult ke DataFrame berformat CSV
yang kompatibel dengan pipeline training model.

Schema tanah:
  Kecamatan, Njop (Rp/M²), Sertifikat, Luas Tanah (M²),
  Jenis Zona, Aksesibilitas, Tingkat Keamanan, Kepadatan_Penduduk,
  Sewa Per Bulan (Rp)

Schema bangunan:
  Kecamatan, NJOP (Rp/m²), Sertifikat, Luas Tanah (m²),
  Luas Bangunan (m²), Jumlah Lantai, Jenis Zona, Aksesibilitas,
  Sewa per Bulan (Rp)
"""

from __future__ import annotations

import logging
from typing import List

import pandas as pd

from ops.scraper.base import ScraperResult

logger = logging.getLogger(__name__)


# ─── Kolom wajib per tipe ────────────────────────────────────────────────────

TANAH_COLUMNS = [
    "Kecamatan",
    "Njop (Rp/M²)",
    "Sertifikat",
    "Luas Tanah (M²)",
    "Jenis Zona",
    "Aksesibilitas",
    "Tingkat Keamanan",
    "Kepadatan_Penduduk",
    "Sewa Per Bulan (Rp)",
]

BANGUNAN_COLUMNS = [
    "Kecamatan",
    "NJOP (Rp/m²)",
    "Sertifikat",
    "Luas Tanah (m²)",
    "Luas Bangunan (m²)",
    "Jumlah Lantai",
    "Jenis Zona",
    "Aksesibilitas",
    "Sewa per Bulan (Rp)",
]


def results_to_dataframe(results: List[ScraperResult], tipe: str) -> pd.DataFrame:
    """
    Konversi list ScraperResult ke DataFrame.

    Args:
        results: list hasil scraping (sudah di-enrich NJOP)
        tipe   : 'tanah' atau 'bangunan'

    Returns:
        DataFrame dengan kolom sesuai schema training, hanya baris valid.
    """
    if not results:
        return pd.DataFrame()

    rows = []
    for r in results:
        if tipe == "tanah":
            row = {
                "Kecamatan":            r.kecamatan,
                "Njop (Rp/M²)":         r.njop or 0,
                "Sertifikat":           r.sertifikat,
                "Luas Tanah (M²)":       r.luas_tanah or 0,
                "Jenis Zona":           r.jenis_zona,
                "Aksesibilitas":        r.aksesibilitas,
                "Tingkat Keamanan":     r.tingkat_keamanan,
                "Kepadatan_Penduduk":   r.kepadatan_penduduk or 0,
                "Sewa Per Bulan (Rp)":  r.harga_sewa or 0,
            }
        else:
            row = {
                "Kecamatan":            r.kecamatan,
                "NJOP (Rp/m²)":         r.njop or 0,
                "Sertifikat":           r.sertifikat,
                "Luas Tanah (m²)":       r.luas_tanah or 0,
                "Luas Bangunan (m²)":    r.luas_bangunan or (r.luas_tanah * 0.6 if r.luas_tanah else 0),
                "Jumlah Lantai":        r.jumlah_lantai or 1,
                "Jenis Zona":           r.jenis_zona,
                "Aksesibilitas":        r.aksesibilitas,
                "Sewa per Bulan (Rp)":  r.harga_sewa or 0,
            }
        rows.append(row)

    df = pd.DataFrame(rows)

    # Hapus baris tidak valid
    price_col = "Sewa Per Bulan (Rp)" if tipe == "tanah" else "Sewa per Bulan (Rp)"
    area_col  = "Luas Tanah (M²)"      if tipe == "tanah" else "Luas Tanah (m²)"

    before = len(df)
    df = df[df[price_col] > 0]
    df = df[df[area_col]  > 0]
    df = df[df["Kecamatan"].str.strip() != ""]
    after = len(df)

    if before != after:
        logger.info(f"Dihapus {before - after} baris tidak valid dari {before}")

    # Pastikan tipe data numerik
    numeric_cols = [c for c in df.columns if c not in ("Kecamatan", "Sertifikat", "Jenis Zona", "Aksesibilitas", "Tingkat Keamanan")]
    for col in numeric_cols:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0)

    # Reset index
    df = df.reset_index(drop=True)
    logger.info(f"Konversi selesai: {len(df)} baris valid untuk tipe '{tipe}'")
    return df


def enrich_csv_with_njop(df: pd.DataFrame, tipe: str) -> pd.DataFrame:
    """
    Wrapper: isi NJOP dan Kepadatan_Penduduk yang kosong pada DataFrame CSV
    yang diupload manual (bukan dari scraper).

    Args:
        df  : DataFrame dari CSV upload
        tipe: 'tanah' atau 'bangunan'

    Returns:
        DataFrame dengan NJOP dan Kepadatan_Penduduk terisi
    """
    from ops.scraper.njop_enricher import NjopEnricher
    enricher = NjopEnricher()
    return enricher.enrich_dataframe(df)
