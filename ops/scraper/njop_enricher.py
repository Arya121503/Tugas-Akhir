"""
ops/scraper/njop_enricher.py
============================
Mengisi kolom NJOP dan Kepadatan_Penduduk pada DataFrame hasil scraping
berdasarkan data NJOP (PERWALI Surabaya) dan data populasi kecamatan.

Strategi NJOP per kecamatan:
- Ambil median dari semua nilai recommended_njop di kecamatan tersebut
- Jika kecamatan tidak ditemukan: gunakan rata-rata global sebagai fallback

Versi NJOP dikelola oleh NjopVersionManager.
njop_data.json selalu berisi versi aktif.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Optional

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

# Path ke data NJOP dan populasi — selalu baca njop_data.json (versi aktif)
_DATA_DIR = Path(__file__).resolve().parents[2] / "app" / "static" / "data"
_NJOP_JSON  = _DATA_DIR / "njop_data.json"
_POP_JSON   = _DATA_DIR / "population_data.json"


def _load_njop_data() -> dict:
    with open(_NJOP_JSON, "r", encoding="utf-8") as f:
        return json.load(f)


def _load_population_data() -> dict:
    with open(_POP_JSON, "r", encoding="utf-8") as f:
        return json.load(f)


class NjopEnricher:
    """
    Mengisi kolom NJOP dan Kepadatan_Penduduk pada DataFrame atau
    list ScraperResult berdasarkan nama kecamatan.
    """

    def __init__(self):
        self._njop_raw   = _load_njop_data()
        self._pop_raw    = _load_population_data()
        self._njop_map   = self._build_njop_map()
        self._pop_map    = self._build_pop_map()
        self._global_median = self._compute_global_median()

    # ─── Build lookup maps ────────────────────────────────────────────────────

    def _build_njop_map(self) -> dict[str, float]:
        """
        Buat map: kecamatan_upper -> median recommended_njop
        dari semua kelas bumi di kecamatan tersebut.
        """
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

    def _build_pop_map(self) -> dict[str, float]:
        """
        Buat map: kecamatan_title -> kepadatan_penduduk
        Normalisasi key agar konsisten.
        """
        result: dict[str, float] = {}
        for kec, pop in self._pop_raw.items():
            result[kec.strip().title()] = float(pop)
        return result

    def _compute_global_median(self) -> float:
        """Median semua NJOP sebagai fallback."""
        all_values = list(self._njop_map.values())
        return float(np.median(all_values)) if all_values else 2_000_000.0

    # ─── Public API ───────────────────────────────────────────────────────────

    def get_njop(self, kecamatan: str) -> float:
        """Kembalikan median NJOP untuk kecamatan, atau global median jika tidak ditemukan."""
        key = kecamatan.strip().upper()
        if key in self._njop_map:
            return self._njop_map[key]
        # Coba partial match
        for k in self._njop_map:
            if key in k or k in key:
                return self._njop_map[k]
        logger.debug(f"NJOP tidak ditemukan untuk '{kecamatan}', pakai global median")
        return self._global_median

    def get_population(self, kecamatan: str) -> Optional[float]:
        """Kembalikan kepadatan penduduk untuk kecamatan."""
        key = kecamatan.strip().title()
        if key in self._pop_map:
            return self._pop_map[key]
        # Coba partial match
        for k in self._pop_map:
            if key.lower() in k.lower() or k.lower() in key.lower():
                return self._pop_map[k]
        return None

    def enrich_dataframe(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Mengisi kolom NJOP dan Kepadatan_Penduduk pada DataFrame.

        Kolom kecamatan yang didukung: 'Kecamatan', 'kecamatan'
        Kolom NJOP target: 'Njop (Rp/M²)' (tanah) atau 'NJOP (Rp/m²)' (bangunan)
        """
        df = df.copy()

        # Tentukan nama kolom kecamatan
        kec_col = None
        for candidate in ("Kecamatan", "kecamatan"):
            if candidate in df.columns:
                kec_col = candidate
                break
        if kec_col is None:
            logger.warning("Kolom kecamatan tidak ditemukan di DataFrame")
            return df

        # Tentukan nama kolom NJOP (bisa berbeda untuk tanah vs bangunan)
        njop_col = None
        for candidate in ("Njop (Rp/M²)", "NJOP (Rp/m²)", "njop"):
            if candidate in df.columns:
                njop_col = candidate
                break

        # Isi NJOP yang kosong
        if njop_col:
            mask_empty = df[njop_col].isna() | (df[njop_col] == 0)
            if mask_empty.any():
                df.loc[mask_empty, njop_col] = df.loc[mask_empty, kec_col].apply(self.get_njop)
                logger.info(f"Diisi {mask_empty.sum()} nilai NJOP kosong")
        else:
            # Kolom NJOP belum ada — tambahkan
            df["Njop (Rp/M²)"] = df[kec_col].apply(self.get_njop)
            logger.info(f"Ditambahkan kolom NJOP untuk {len(df)} baris")

        # Isi Kepadatan_Penduduk yang kosong
        for pop_col in ("Kepadatan_Penduduk", "kepadatan_penduduk"):
            if pop_col in df.columns:
                mask_pop = df[pop_col].isna() | (df[pop_col] == 0)
                if mask_pop.any():
                    df.loc[mask_pop, pop_col] = df.loc[mask_pop, kec_col].apply(
                        lambda k: self.get_population(k) or 0
                    )
                break

        return df

    def enrich_results(self, results: list) -> list:
        """
        Mengisi field njop dan kepadatan_penduduk pada list ScraperResult.
        """
        for r in results:
            if not r.njop or r.njop == 0:
                r.njop = self.get_njop(r.kecamatan)
            if not r.kepadatan_penduduk:
                r.kepadatan_penduduk = self.get_population(r.kecamatan) or 0.0
        return results

    def get_njop_summary(self) -> dict:
        """Kembalikan ringkasan NJOP per kecamatan untuk ditampilkan di UI."""
        return {
            kec.title(): {
                "median_njop": val,
                "formatted": f"Rp {val:,.0f}",
            }
            for kec, val in sorted(self._njop_map.items())
        }

    def get_version_info(self) -> Optional[dict]:
        """Kembalikan metadata versi NJOP aktif."""
        try:
            from ops.scraper.njop_version_manager import get_active_version
            return get_active_version()
        except Exception:
            return None
