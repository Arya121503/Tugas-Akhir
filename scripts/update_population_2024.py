"""
scripts/update_population_2024.py
=================================
Update data kepadatan penduduk dari 2020 ke 2024.

Sumber: Kota Surabaya Dalam Angka 2025 (BPS), Tabel 3.1.1
        data_penduduk_kecamatan_2024.csv

Target:
  1. app/static/data/population_data.json  (Jumlah_Penduduk per kecamatan)
  2. data/datasets/tanah/latest.csv        (kolom Kepadatan_Penduduk)
  3. data_penduduk_kecamatan_2024_formatted.txt  (formatted output)
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

# ─── Paths ──────────────────────────────────────────────────────────────────────
CSV_2024 = PROJECT_ROOT / "data_penduduk_kecamatan_2024.csv"
CSV_2020 = PROJECT_ROOT / "data_penduduk_kecamatan_2020.csv"
POP_JSON = PROJECT_ROOT / "app" / "static" / "data" / "population_data.json"
TANAH_CSV = PROJECT_ROOT / "data" / "datasets" / "tanah" / "latest.csv"
FORMATTED_TXT = PROJECT_ROOT / "data_penduduk_kecamatan_2024_formatted.txt"

# ─── Mapping nama kecamatan ─────────────────────────────────────────────────────
# BPS/2024 CSV name -> Dataset name (yang dipakai di latest.csv)
BPS_TO_DATASET = {
    "Karangpilang": "Karang Pilang",
    "Pabean Cantian": "Pabean Cantikan",
    "Sukomanunggal": "Sukomanunggal",   # sama
}

# Reverse: Dataset name -> BPS name (untuk lookup)
DATASET_TO_BPS = {v: k for k, v in BPS_TO_DATASET.items()}


def main() -> None:
    # ─── 1. Load data 2024 dari BPS ─────────────────────────────────────────
    df_2024 = pd.read_csv(CSV_2024)
    print(f"[INFO] Loaded {len(df_2024)} kecamatan dari data BPS 2024")
    print(f"[INFO] Kolom: {list(df_2024.columns)}")
    print(f"[INFO] Total penduduk: {df_2024['Jumlah_Penduduk'].sum():,}")

    # ─── 2. Load data 2020 untuk perbandingan ───────────────────────────────
    pop_2020 = {}
    if CSV_2020.exists():
        df_2020 = pd.read_csv(CSV_2020)
        for _, row in df_2020.iterrows():
            kec = row["Kecamatan"].strip()
            if kec != "Kota Surabaya":
                pop_2020[kec] = int(row["Jumlah_2020"])

    # ─── 3. Build population map (menggunakan nama dataset) ─────────────────
    # population_data.json menggunakan nama dari BPS (konsisten dengan 2020)
    # tapi kita juga perlu mapping ke nama di dataset tanah
    pop_json_map = {}   # untuk population_data.json (nama BPS)
    pop_dataset_map = {}  # untuk dataset tanah (nama dataset)

    for _, row in df_2024.iterrows():
        bps_name = row["Kecamatan"].strip()
        jumlah = int(row["Jumlah_Penduduk"])

        # Untuk JSON, gunakan nama BPS (konsisten dengan file lama)
        pop_json_map[bps_name] = jumlah

        # Untuk dataset, gunakan nama dataset
        dataset_name = BPS_TO_DATASET.get(bps_name, bps_name)
        pop_dataset_map[dataset_name] = jumlah

    # ─── 4. Hitung Laki-laki/Perempuan dari Rasio Jenis Kelamin ─────────────
    # Rasio JK = (Laki-laki / Perempuan) × 100
    # Jadi: P = Total / (1 + Rasio/100), L = Total - P

    print("\n" + "=" * 95)
    print(f"{'Kecamatan':<20} {'Jumlah 2024':>12} {'Laki-laki':>12} {'Perempuan':>12} "
          f"{'Rasio JK':>9} {'Laju(%)':>8}")
    print("=" * 95)

    population_detail = []
    for _, row in df_2024.sort_values("Kecamatan").iterrows():
        kec = row["Kecamatan"].strip()
        total = int(row["Jumlah_Penduduk"])
        rasio = row["Rasio_Jenis_Kelamin"]
        laju = row["Laju_Pertumbuhan"]
        kepadatan_km2 = row["Kepadatan_per_km2"]

        perempuan = round(total / (1 + rasio / 100))
        laki_laki = total - perempuan

        population_detail.append({
            "Kecamatan": kec,
            "Laki_laki_2024": laki_laki,
            "Perempuan_2024": perempuan,
            "Jumlah_2024": total,
            "Rasio_JK": rasio,
            "Laju_Pertumbuhan": laju,
            "Kepadatan_per_km2": kepadatan_km2,
        })
        print(f"  {kec:<20} {total:>12,} {laki_laki:>12,} {perempuan:>12,} "
              f"{rasio:>9.2f} {laju:>8.2f}")

    total_all = sum(d["Jumlah_2024"] for d in population_detail)
    total_l = sum(d["Laki_laki_2024"] for d in population_detail)
    total_p = sum(d["Perempuan_2024"] for d in population_detail)
    print("-" * 95)
    print(f"  {'Kota Surabaya':<20} {total_all:>12,} {total_l:>12,} {total_p:>12,}")

    # ─── 5. Perbandingan 2020 vs 2024 ───────────────────────────────────────
    print("\n" + "=" * 70)
    print("PERBANDINGAN JUMLAH PENDUDUK 2020 vs 2024")
    print("=" * 70)
    print(f"  {'Kecamatan':<20} {'2020':>10} {'2024':>10} {'Selisih':>10} {'%':>8}")
    print("-" * 70)

    for d in population_detail:
        kec = d["Kecamatan"]
        new_val = d["Jumlah_2024"]

        # Cari nama di data 2020
        old_val = pop_2020.get(kec, 0)
        if old_val == 0:
            # Coba nama alternatif
            for k2020, v2020 in pop_2020.items():
                if k2020.lower().replace(" ", "") == kec.lower().replace(" ", ""):
                    old_val = v2020
                    break

        delta = new_val - old_val if old_val else 0
        pct = (delta / old_val * 100) if old_val else 0
        sign = "+" if delta > 0 else ""
        print(f"  {kec:<20} {old_val:>10,} {new_val:>10,} {sign}{delta:>9,} {sign}{pct:>7.1f}%")

    # ─── 6. Update population_data.json ─────────────────────────────────────
    print(f"\n[UPDATE] Menulis {POP_JSON}")

    # Baca file lama untuk backup info
    if POP_JSON.exists():
        with open(POP_JSON, "r", encoding="utf-8") as f:
            old_json = json.load(f)
        print(f"  -> Lama: {len(old_json)} kecamatan")

    with open(POP_JSON, "w", encoding="utf-8") as f:
        json.dump(pop_json_map, f, indent=2, ensure_ascii=False)
    print(f"  -> Baru: {len(pop_json_map)} kecamatan ditulis")

    # ─── 7. Update Kepadatan_Penduduk di dataset tanah ──────────────────────
    if TANAH_CSV.exists():
        df_tanah = pd.read_csv(TANAH_CSV)
        old_values = df_tanah["Kepadatan_Penduduk"].copy()

        # Map menggunakan nama dataset
        df_tanah["Kepadatan_Penduduk"] = df_tanah["Kecamatan"].map(pop_dataset_map)

        # Cek apakah ada NaN (kecamatan tidak ditemukan)
        missing = df_tanah[df_tanah["Kepadatan_Penduduk"].isna()]["Kecamatan"].unique()
        if len(missing) > 0:
            print(f"\n[WARNING] Kecamatan tidak ditemukan di data 2024: {list(missing)}")

        # Hitung perubahan
        changed = (old_values != df_tanah["Kepadatan_Penduduk"]).sum()
        print(f"\n[UPDATE] Dataset tanah: {changed}/{len(df_tanah)} baris berubah")

        # Tampilkan contoh perubahan per kecamatan
        print("\nPerubahan per kecamatan:")
        for kec in sorted(pop_dataset_map.keys()):
            mask = df_tanah["Kecamatan"] == kec
            if mask.any():
                old_v = old_values[mask].iloc[0]
                new_v = pop_dataset_map[kec]
                if old_v != new_v:
                    print(f"  {kec:<20}: {int(old_v):>10,} -> {new_v:>10,}")

        df_tanah.to_csv(TANAH_CSV, index=False)
        print(f"\n[SAVED] {TANAH_CSV}")
    else:
        print(f"\n[SKIP] {TANAH_CSV} tidak ditemukan")

    # ─── 8. Tulis formatted text ────────────────────────────────────────────
    with open(FORMATTED_TXT, "w", encoding="utf-8") as f:
        f.write("BANYAKNYA PENDUDUK PER KECAMATAN MENURUT JENIS KELAMIN, 2024\n")
        f.write("Sumber: Kota Surabaya Dalam Angka 2025 (BPS), Tabel 3.1.1\n")
        f.write("Rasio Jenis Kelamin = (Laki-laki / Perempuan) × 100\n")
        f.write("=" * 75 + "\n\n")
        f.write(f"{'Kecamatan':<20} {'Laki-laki':>12} {'Perempuan':>12} {'Jumlah':>12} {'Rasio JK':>10}\n")
        f.write("-" * 75 + "\n")
        for d in population_detail:
            f.write(
                f"{d['Kecamatan']:<20} {d['Laki_laki_2024']:>12,} "
                f"{d['Perempuan_2024']:>12,} {d['Jumlah_2024']:>12,} "
                f"{d['Rasio_JK']:>10.2f}\n"
            )
        f.write("-" * 75 + "\n")
        f.write(f"{'Kota Surabaya':<20} {total_l:>12,} {total_p:>12,} {total_all:>12,}\n")
    print(f"[SAVED] {FORMATTED_TXT}")

    print("\n[DONE] Selesai! Data kepadatan penduduk berhasil diperbarui ke tahun 2024 (sumber: BPS).")


if __name__ == "__main__":
    main()
