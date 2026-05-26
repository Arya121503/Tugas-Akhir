# Alur Dataset Registry

## Tujuan

Dataset registry memastikan setiap dataset yang diupload tersimpan secara permanen dengan versioning, sehingga:
- Audit trail lengkap (siapa upload apa dan kapan)
- Bisa rollback ke versi dataset sebelumnya jika model baru lebih buruk
- `latest.csv` sebagai pointer stabil yang dipakai training

**File:** `ops/dataset_registry.py`

---

## Struktur Penyimpanan

```
data/
└── datasets/
    ├── tanah/
    │   ├── 20260518_113655_9fc06177ce29.csv   ← versi 1 (timestamp_sha12)
    │   ├── 20260518_113655_9fc06177ce29.json  ← metadata versi 1
    │   ├── 20260520_213852_275de3e6c967.csv   ← versi 2
    │   ├── 20260520_213852_275de3e6c967.json  ← metadata versi 2
    │   ├── latest.csv                          ← pointer aktif (copy dari versi terpilih)
    │   └── latest.json                         ← metadata versi aktif
    └── bangunan/
        └── (struktur sama)
```

**Nama file versioned:** `{YYYYMMDD_HHMMSS}_{sha256[:12]}.csv`
- Timestamp memastikan urutan kronologis
- SHA256 (12 karakter) memastikan deteksi duplikat

---

## Alur Ingest Dataset

**Fungsi:** `ingest_dataset(dataset_type, source_csv_path)`

```
Admin upload CSV via form
        │
        ▼
ingest_dataset('tanah', '/app/data/raw/tanah_data_20260525.csv')
        │
        ├── 1. Validasi file
        │       ├── File harus ada dan berekstensi .csv
        │       └── Header harus mengandung kolom target:
        │           - tanah: "Sewa Per Bulan (Rp)" atau "Sewa per Bulan (Rp)"
        │           - bangunan: "Sewa per Bulan (Rp)" atau "Sewa Per Bulan (Rp)"
        │
        ├── 2. Normalize column names
        │       Tanah:
        │         "NJOP (Rp/M²)"      → "Njop (Rp/M²)"
        │         "NJOP (Rp/m²)"      → "Njop (Rp/M²)"
        │         "Sewa per Bulan (Rp)" → "Sewa Per Bulan (Rp)"
        │         "Kepadatan Penduduk" → "Kepadatan_Penduduk"
        │       Bangunan:
        │         "Sewa Per Bulan (Rp)" → "Sewa per Bulan (Rp)"
        │
        ├── 3. Hitung SHA256 dari file sumber
        │
        ├── 4. Simpan versioned copy
        │       data/datasets/tanah/{ts}_{sha12}.csv
        │       data/datasets/tanah/{ts}_{sha12}.json  ← metadata
        │
        ├── 5. Update latest pointer
        │       data/datasets/tanah/latest.csv   ← overwrite
        │       data/datasets/tanah/latest.json  ← overwrite
        │
        └── 6. Return metadata dict
```

**Metadata yang disimpan (JSON):**
```json
{
  "dataset_type": "tanah",
  "timestamp": "20260525_085006",
  "source": "/app/data/raw/tanah_data_20260525.csv",
  "sha256": "abc123...full hash...",
  "versioned_path": "/app/data/datasets/tanah/20260525_085006_abc123def456.csv",
  "latest_path": "/app/data/datasets/tanah/latest.csv",
  "selected_version": "20260525_085006_abc123def456.csv"
}
```

---

## Atomic Write

Semua operasi tulis menggunakan **atomic write** untuk mencegah file korup jika proses tiba-tiba berhenti:

```python
def _atomic_write_text(path, text):
    tmp = path.with_suffix(path.suffix + ".tmp")  # tulis ke .tmp dulu
    tmp.write_text(text)
    tmp.replace(path)  # rename atomik — tidak bisa setengah-setengah
```

---

## Fungsi-Fungsi Utama

### `ingest_dataset(dataset_type, source_csv_path)`
Upload dan versi dataset baru. Otomatis update `latest.csv`.

### `latest_dataset_path(dataset_type)`
Kembalikan path ke `latest.csv` untuk tipe dataset tertentu.
```python
path = latest_dataset_path('tanah')
# → Path('data/datasets/tanah/latest.csv')
```

### `list_versions(dataset_type)`
Daftar semua versi yang tersedia, diurutkan dari terbaru.
```python
versions = list_versions('tanah')
# → [Path('...20260525_...csv'), Path('...20260520_...csv'), ...]
```

### `list_versions_with_metadata(dataset_type)`
Sama seperti `list_versions` tapi menyertakan metadata JSON tiap versi.

### `set_latest_dataset(dataset_type, version_filename)`
Ganti versi aktif ke versi tertentu (rollback).
```python
set_latest_dataset('tanah', '20260518_113655_9fc06177ce29.csv')
# latest.csv sekarang berisi data dari versi tersebut
```

### `get_active_version(dataset_type)`
Baca `latest.json` untuk mengetahui versi mana yang sedang aktif.

---

## Alur dari UI Admin

### Upload Dataset Baru
```
Admin → POST /prediction/update_prediction_models
  (multipart form: tanah_file, bangunan_file)
        │
        ├── Simpan ke data/raw/{type}_data_{ts}.csv
        ├── ingest_dataset() → versioned + update latest
        └── Return {success, dataset_registry: {timestamp, sha256, ...}}
```

### Lihat Versi Dataset
```
Admin → GET /prediction/dataset_versions?type=tanah
        │
        └── Return {versions: [...], latest: "...", active: {...}}
```

### Ganti Versi Aktif (Rollback)
```
Admin → POST /prediction/set_active_dataset
  Body: {"type": "tanah", "version": "20260518_113655_9fc06177ce29.csv"}
        │
        └── set_latest_dataset() → latest.csv diupdate ke versi lama
            (training berikutnya akan menggunakan dataset versi lama ini)
```

---

## Validasi Kolom Target

Sebelum dataset disimpan, sistem memvalidasi bahwa kolom target ada:

| Tipe | Kolom yang diterima |
|---|---|
| tanah | `Sewa Per Bulan (Rp)` atau `Sewa per Bulan (Rp)` |
| bangunan | `Sewa per Bulan (Rp)` atau `Sewa Per Bulan (Rp)` |

Jika kolom tidak ditemukan, `ingest_dataset` akan raise `ValueError` dan file tidak disimpan.

---

## Hubungan dengan Training

`latest.csv` adalah **kontrak** antara upload flow dan training flow:

```
Flask upload → ingest_dataset() → latest.csv diupdate
                                        │
                                        ▼
Airflow/Flask training → baca latest.csv → latih model
```

Ini memungkinkan:
1. Upload dataset baru tanpa langsung training
2. Training bisa dijadwalkan kapan saja (Airflow @daily)
3. Rollback dataset tanpa perlu upload ulang
