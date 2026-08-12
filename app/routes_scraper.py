"""
app/routes_scraper.py
=====================
Blueprint untuk fitur scraping properti dan NJOP enrichment.

Endpoints:
  POST /scraper/scrape            — mulai scraping (async via thread)
  GET  /scraper/scrape_status     — cek status job scraping
  GET  /scraper/download/<job_id> — download CSV hasil scraping
  POST /scraper/enrich_njop       — enrich CSV upload dengan NJOP
  GET  /scraper/njop_reference    — daftar NJOP per kecamatan
"""

from __future__ import annotations

import io
import json
import logging
import os
import threading
import time
import uuid
from datetime import datetime
from pathlib import Path

import pandas as pd
from flask import (
    Blueprint, current_app, jsonify, request, send_file, session
)

logger = logging.getLogger(__name__)

scraper_bp = Blueprint("scraper", __name__)

# ─── In-memory job store (cukup untuk single-worker gunicorn) ────────────────
# key: job_id, value: dict dengan status, progress, result_path, error
_jobs: dict[str, dict] = {}
_jobs_lock = threading.Lock()

SCRAPED_DIR = Path("/app/data/scraped")  # dalam container


def _require_admin():
    if "user_id" not in session or session.get("role") != "admin":
        return jsonify({"success": False, "error": "Unauthorized"}), 401
    return None


# ─── Helper ───────────────────────────────────────────────────────────────────

def _update_job(job_id: str, **kwargs):
    with _jobs_lock:
        if job_id in _jobs:
            _jobs[job_id].update(kwargs)


def _scraped_dir() -> Path:
    """Gunakan path yang benar baik di container maupun lokal."""
    p = Path(current_app.root_path).parent / "data" / "scraped"
    p.mkdir(parents=True, exist_ok=True)
    return p


# ─── Background scraper thread ───────────────────────────────────────────────

def _run_scrape_job(app, job_id: str, source: str, tipe: str,
                    kecamatan_list: list[str], max_pages: int):
    """Jalankan scraping di background thread."""
    with app.app_context():
        try:
            _update_job(job_id, status="running", started_at=datetime.now().isoformat())

            # Import scraper
            if source == "rumah123":
                from ops.scraper.rumah123 import Rumah123Scraper
                scraper = Rumah123Scraper(rate_limit_min=2.0, rate_limit_max=4.0)
            else:
                _update_job(job_id, status="error", error=f"Sumber tidak dikenal: {source}")
                return

            # Progress callback
            total_tasks = len(kecamatan_list) * max_pages

            def progress_cb(current, total, message):
                pct = round(current / total * 100) if total > 0 else 0
                _update_job(job_id, progress=pct, progress_message=message,
                            progress_current=current, progress_total=total)

            # Scrape
            results = scraper.scrape(
                tipe=tipe,
                kecamatan_list=kecamatan_list,
                max_pages=max_pages,
                progress_cb=progress_cb,
            )

            if not results:
                _update_job(
                    job_id, status="done_empty",
                    progress=100,
                    progress_message="Selesai — tidak ada data ditemukan",
                    total_scraped=0,
                )
                return

            # Enrich NJOP
            _update_job(job_id, progress_message="Mengisi NJOP per kecamatan...")
            from ops.scraper.njop_enricher import NjopEnricher
            enricher = NjopEnricher()
            results = enricher.enrich_results(results)

            # Konversi ke DataFrame
            from ops.scraper.csv_converter import results_to_dataframe
            df = results_to_dataframe(results, tipe)

            if df.empty:
                _update_job(
                    job_id, status="done_empty",
                    progress=100,
                    progress_message="Data ditemukan tapi tidak ada yang valid setelah filter",
                    total_scraped=0,
                )
                return

            # Simpan CSV
            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"scrape_{source}_{tipe}_{ts}_{job_id[:8]}.csv"
            out_dir = _scraped_dir()
            out_path = out_dir / filename
            df.to_csv(out_path, index=False)

            _update_job(
                job_id,
                status="done",
                progress=100,
                progress_message=f"Selesai! {len(df)} data berhasil dikumpulkan.",
                total_scraped=len(df),
                result_filename=filename,
                result_path=str(out_path),
                columns=list(df.columns),
                preview=df.head(5).to_dict(orient="records"),
                njop_filled=int(df.get("Njop (Rp/M²)", df.get("NJOP (Rp/m²)", pd.Series())).notna().sum()),
            )

        except Exception as e:
            logger.exception(f"Scrape job {job_id} error")
            _update_job(job_id, status="error", error=str(e), progress=0)


# ─── Endpoints ───────────────────────────────────────────────────────────────

@scraper_bp.route("/scrape", methods=["POST"])
def start_scrape():
    """Mulai job scraping di background thread."""
    unauth = _require_admin()
    if unauth:
        return unauth

    data = request.get_json(silent=True) or {}

    source        = data.get("source", "rumah123").strip().lower()
    tipe          = data.get("tipe", "bangunan").strip().lower()
    kecamatan_raw = data.get("kecamatan", [])
    max_pages     = int(data.get("max_pages", 2))

    # Validasi
    if source not in ("rumah123",):
        return jsonify({"success": False, "error": f"Sumber '{source}' belum didukung"}), 400
    if tipe not in ("tanah", "bangunan"):
        return jsonify({"success": False, "error": "tipe harus 'tanah' atau 'bangunan'"}), 400
    if not kecamatan_raw or not isinstance(kecamatan_raw, list):
        return jsonify({"success": False, "error": "kecamatan harus berupa list"}), 400

    max_pages = max(1, min(max_pages, 5))  # batasi 1–5 halaman
    kecamatan_list = [k.strip() for k in kecamatan_raw if k.strip()][:10]  # maks 10 kecamatan

    job_id = str(uuid.uuid4())
    with _jobs_lock:
        _jobs[job_id] = {
            "job_id":           job_id,
            "status":           "queued",
            "source":           source,
            "tipe":             tipe,
            "kecamatan":        kecamatan_list,
            "max_pages":        max_pages,
            "progress":         0,
            "progress_message": "Antrian...",
            "total_scraped":    0,
            "created_at":       datetime.now().isoformat(),
        }

    # Jalankan di thread background
    app = current_app._get_current_object()
    t = threading.Thread(
        target=_run_scrape_job,
        args=(app, job_id, source, tipe, kecamatan_list, max_pages),
        daemon=True,
    )
    t.start()

    return jsonify({
        "success": True,
        "job_id": job_id,
        "message": f"Job scraping dimulai untuk {len(kecamatan_list)} kecamatan, maks {max_pages} halaman",
    })


@scraper_bp.route("/scrape_status", methods=["GET"])
def scrape_status():
    """Cek status job scraping."""
    unauth = _require_admin()
    if unauth:
        return unauth

    job_id = request.args.get("job_id", "").strip()
    if not job_id:
        # Kembalikan semua job (maks 20 terbaru)
        with _jobs_lock:
            all_jobs = sorted(_jobs.values(),
                              key=lambda j: j.get("created_at", ""),
                              reverse=True)[:20]
        return jsonify({"success": True, "jobs": all_jobs})

    with _jobs_lock:
        job = _jobs.get(job_id)

    if not job:
        return jsonify({"success": False, "error": "Job tidak ditemukan"}), 404

    return jsonify({"success": True, "job": job})


@scraper_bp.route("/download/<job_id>", methods=["GET"])
def download_result(job_id: str):
    """Download CSV hasil scraping."""
    unauth = _require_admin()
    if unauth:
        return unauth

    with _jobs_lock:
        job = _jobs.get(job_id)

    if not job:
        return jsonify({"error": "Job tidak ditemukan"}), 404
    if job.get("status") != "done":
        return jsonify({"error": "Job belum selesai atau gagal"}), 400

    result_path = job.get("result_path")
    if not result_path or not Path(result_path).exists():
        return jsonify({"error": "File hasil tidak ditemukan"}), 404

    return send_file(
        result_path,
        mimetype="text/csv",
        as_attachment=True,
        download_name=job.get("result_filename", f"scrape_{job_id}.csv"),
    )


@scraper_bp.route("/enrich_njop", methods=["POST"])
def enrich_njop():
    """
    Enrich CSV yang diupload manual dengan NJOP dan Kepadatan_Penduduk.
    Form field: file (CSV), tipe ('tanah'/'bangunan')
    """
    unauth = _require_admin()
    if unauth:
        return unauth

    tipe = request.form.get("tipe", "tanah").strip().lower()
    if tipe not in ("tanah", "bangunan"):
        return jsonify({"success": False, "error": "tipe harus 'tanah' atau 'bangunan'"}), 400

    if "file" not in request.files:
        return jsonify({"success": False, "error": "File tidak ditemukan"}), 400

    uploaded = request.files["file"]
    if not uploaded or uploaded.filename == "":
        return jsonify({"success": False, "error": "File kosong"}), 400
    if not uploaded.filename.lower().endswith(".csv"):
        return jsonify({"success": False, "error": "Hanya file CSV yang diterima"}), 400

    try:
        import io as _io
        content = uploaded.read()
        df = pd.read_csv(_io.BytesIO(content))
    except Exception as e:
        return jsonify({"success": False, "error": f"Gagal membaca CSV: {e}"}), 400

    try:
        from ops.scraper.csv_converter import enrich_csv_with_njop
        df_enriched = enrich_csv_with_njop(df, tipe)
    except Exception as e:
        return jsonify({"success": False, "error": f"Gagal enrich NJOP: {e}"}), 500

    # Hitung berapa kolom yang diisi
    njop_col = "Njop (Rp/M²)" if tipe == "tanah" else "NJOP (Rp/m²)"
    pop_col  = "Kepadatan_Penduduk"

    njop_filled = int(df_enriched[njop_col].notna().sum()) if njop_col in df_enriched.columns else 0
    pop_filled  = int(df_enriched[pop_col].notna().sum())  if pop_col  in df_enriched.columns else 0

    # Simpan hasil ke temp
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    job_id = str(uuid.uuid4())[:8]
    filename = f"enriched_{tipe}_{ts}_{job_id}.csv"
    out_dir = _scraped_dir()
    out_path = out_dir / filename
    df_enriched.to_csv(out_path, index=False)

    return jsonify({
        "success":       True,
        "filename":      filename,
        "total_rows":    len(df_enriched),
        "njop_filled":   njop_filled,
        "pop_filled":    pop_filled,
        "columns":       list(df_enriched.columns),
        "preview":       df_enriched.head(5).to_dict(orient="records"),
        "download_url":  f"/scraper/download_enriched/{filename}",
    })


@scraper_bp.route("/download_enriched/<filename>", methods=["GET"])
def download_enriched(filename: str):
    """Download CSV yang sudah di-enrich NJOP."""
    unauth = _require_admin()
    if unauth:
        return unauth

    # Sanitasi filename — cegah path traversal
    safe_name = Path(filename).name
    if safe_name != filename:
        return jsonify({"error": "Nama file tidak valid"}), 400

    out_dir  = Path(current_app.root_path).parent / "data" / "scraped"
    out_path = out_dir / safe_name

    if not out_path.exists():
        return jsonify({"error": "File tidak ditemukan"}), 404

    return send_file(
        str(out_path),
        mimetype="text/csv",
        as_attachment=True,
        download_name=safe_name,
    )


@scraper_bp.route("/njop_reference", methods=["GET"])
def njop_reference():
    """Daftar median NJOP per kecamatan untuk referensi admin."""
    unauth = _require_admin()
    if unauth:
        return unauth

    try:
        from ops.scraper.njop_enricher import NjopEnricher
        enricher = NjopEnricher()
        summary  = enricher.get_njop_summary()
        return jsonify({"success": True, "njop_per_kecamatan": summary})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@scraper_bp.route("/ingest_scraped", methods=["POST"])
def ingest_scraped():
    """Ingest CSV hasil scraping ke dataset registry untuk training."""
    unauth = _require_admin()
    if unauth:
        return unauth

    data   = request.get_json(silent=True) or {}
    job_id = data.get("job_id", "").strip()
    tipe   = data.get("tipe", "").strip().lower()

    if tipe not in ("tanah", "bangunan"):
        return jsonify({"success": False, "error": "tipe harus 'tanah' atau 'bangunan'"}), 400

    with _jobs_lock:
        job = _jobs.get(job_id)

    if not job:
        return jsonify({"success": False, "error": "Job tidak ditemukan"}), 404
    if job.get("status") != "done":
        return jsonify({"success": False, "error": "Job belum selesai"}), 400

    result_path = job.get("result_path")
    if not result_path or not Path(result_path).exists():
        return jsonify({"success": False, "error": "File hasil tidak ditemukan"}), 404

    try:
        import os as _os
        project_root = _os.path.abspath(_os.path.join(current_app.root_path, ".."))
        from ops.dataset_registry import ingest_dataset
        meta = ingest_dataset(
            tipe,
            result_path,
            project_root=project_root,
            validate_target_column=True,
        )
        return jsonify({
            "success": True,
            "message": f"Dataset {tipe} dari scraping berhasil diingest. {job.get('total_scraped',0)} baris.",
            "meta": meta,
        })
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


# ─── NJOP Version Management ─────────────────────────────────────────────────

@scraper_bp.route("/njop_versions", methods=["GET"])
def njop_versions():
    """List semua versi NJOP beserta status aktif dan kedaluwarsa."""
    unauth = _require_admin()
    if unauth:
        return unauth
    try:
        from ops.scraper.njop_version_manager import (
            initialize_default_version, list_versions, get_expiry_warning
        )
        initialize_default_version()
        versions = list_versions()
        warning  = get_expiry_warning()
        return jsonify({"success": True, "versions": versions, "warning": warning})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@scraper_bp.route("/njop_upload_version", methods=["POST"])
def njop_upload_version():
    """
    Upload versi NJOP baru dari file JSON.
    Form fields:
      - file          : file .json berisi data NJOP
      - perwali_year  : tahun PERWALI (int)
      - label         : label deskriptif, e.g. 'PERWALI No.1 Tahun 2024'
      - note          : catatan opsional
    """
    unauth = _require_admin()
    if unauth:
        return unauth

    # Ambil metadata
    try:
        perwali_year = int(request.form.get("perwali_year", 0))
    except (ValueError, TypeError):
        return jsonify({"success": False, "error": "perwali_year harus angka"}), 400

    if perwali_year < 2000 or perwali_year > 2100:
        return jsonify({"success": False, "error": "perwali_year tidak valid"}), 400

    label = request.form.get("label", "").strip()
    if not label:
        label = f"PERWALI Tahun {perwali_year}"

    note = request.form.get("note", "").strip()

    # Ambil file
    if "file" not in request.files:
        return jsonify({"success": False, "error": "File JSON tidak ditemukan"}), 400

    uploaded = request.files["file"]
    if not uploaded or uploaded.filename == "":
        return jsonify({"success": False, "error": "File kosong"}), 400
    if not uploaded.filename.lower().endswith(".json"):
        return jsonify({"success": False, "error": "Hanya file .json yang diterima"}), 400

    # Parse JSON
    try:
        content = uploaded.read().decode("utf-8")
        json_data = json.loads(content)
    except (UnicodeDecodeError, json.JSONDecodeError) as e:
        return jsonify({"success": False, "error": f"File bukan JSON valid: {e}"}), 400

    # Validasi struktur
    from ops.scraper.njop_version_manager import validate_njop_json, add_version
    is_valid, err_msg = validate_njop_json(json_data)
    if not is_valid:
        return jsonify({"success": False, "error": f"Struktur JSON tidak valid: {err_msg}"}), 400

    # Simpan versi baru
    try:
        username = session.get("user_name", "admin")
        entry = add_version(
            json_data=json_data,
            perwali_year=perwali_year,
            label=label,
            uploaded_by=username,
            note=note,
        )
        return jsonify({
            "success": True,
            "message": f"Versi NJOP '{label}' berhasil diupload dan diaktifkan.",
            "entry": entry,
        })
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@scraper_bp.route("/njop_activate_version", methods=["POST"])
def njop_activate_version():
    """Aktifkan versi NJOP tertentu sebagai versi yang digunakan."""
    unauth = _require_admin()
    if unauth:
        return unauth

    data     = request.get_json(silent=True) or {}
    filename = data.get("filename", "").strip()

    if not filename:
        return jsonify({"success": False, "error": "filename wajib diisi"}), 400

    try:
        from ops.scraper.njop_version_manager import activate_version
        entry = activate_version(filename)
        return jsonify({
            "success": True,
            "message": f"Versi '{entry.get('label', filename)}' berhasil diaktifkan.",
            "entry":   entry,
        })
    except FileNotFoundError as e:
        return jsonify({"success": False, "error": str(e)}), 404
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@scraper_bp.route("/njop_active_info", methods=["GET"])
def njop_active_info():
    """Info singkat versi NJOP aktif + peringatan kedaluwarsa."""
    unauth = _require_admin()
    if unauth:
        return unauth
    try:
        from ops.scraper.njop_version_manager import (
            initialize_default_version, get_active_version, get_expiry_warning
        )
        initialize_default_version()
        active  = get_active_version()
        warning = get_expiry_warning()
        return jsonify({"success": True, "active": active, "warning": warning})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500
