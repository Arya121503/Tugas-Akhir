/**
 * prediction-features.js
 * ======================
 * Fitur 2 — Confidence Range Prediksi
 * Fitur 3 — Dataset Quality Validation
 * Fitur 5 — Rekomendasi Harga Aset
 */

(function () {
  'use strict';

  // ─── Shared helpers ──────────────────────────────────────────────────────────

  function fmtRupiah(n) {
    if (n === null || n === undefined) return '–';
    return 'Rp ' + Number(n).toLocaleString('id-ID');
  }

  // ═══════════════════════════════════════════════════════════════════════════
  // FITUR 2 — Confidence Range
  // Patch showSuccessResult di PredictionManager agar menampilkan rentang harga
  // ═══════════════════════════════════════════════════════════════════════════

  function patchPredictionManagerForConfidenceRange() {
    // Tunggu PredictionManager tersedia
    if (typeof PredictionManager === 'undefined') return;

    // Patch handleLandPrediction
    const origLand = PredictionManager.prototype.handleLandPrediction;
    PredictionManager.prototype.handleLandPrediction = async function (event) {
      event.preventDefault();
      const form = event.target;
      const resultDiv = document.getElementById('landPredictionResult');
      const submitBtn = form.querySelector('button[type="submit"]');

      try {
        this.showLoadingState(resultDiv, submitBtn);
        const formData = new FormData(form);
        if (!this.validateLandForm(formData)) throw new Error('Mohon lengkapi semua field yang diperlukan');

        const controller = new AbortController();
        const tid = setTimeout(() => controller.abort(), 30000);
        const response = await fetch('/prediction/predict_land_price', {
          method: 'POST', body: formData, signal: controller.signal
        });
        clearTimeout(tid);
        if (!response.ok) throw new Error('HTTP Error: ' + response.status);
        const data = await response.json();
        if (!data.success) throw new Error(data.error || 'Gagal melakukan prediksi');

        showPredictionResult(resultDiv, data, 'Tanah', 'success');
        const valEl = document.getElementById('landPredictionValue');
        if (valEl) valEl.textContent = data.prediction;

      } catch (error) {
        this.showErrorResult(resultDiv, buildErrorMsg(error));
      } finally {
        this.resetButtonState(submitBtn);
      }
    };

    // Patch handleBuildingPrediction
    const origBuilding = PredictionManager.prototype.handleBuildingPrediction;
    PredictionManager.prototype.handleBuildingPrediction = async function (event) {
      event.preventDefault();
      const form = event.target;
      const resultDiv = document.getElementById('buildingPredictionResult');
      const submitBtn = form.querySelector('button[type="submit"]');

      try {
        this.showLoadingState(resultDiv, submitBtn);
        const formData = new FormData(form);
        if (!this.validateBuildingForm(formData)) throw new Error('Mohon lengkapi semua field yang diperlukan');

        const controller = new AbortController();
        const tid = setTimeout(() => controller.abort(), 30000);
        const response = await fetch('/prediction/predict_building_price', {
          method: 'POST', body: formData, signal: controller.signal
        });
        clearTimeout(tid);
        if (!response.ok) throw new Error('HTTP Error: ' + response.status);
        const data = await response.json();
        if (!data.success) throw new Error(data.error || 'Gagal melakukan prediksi');

        showPredictionResult(resultDiv, data, 'Bangunan', 'info');
        const valEl = document.getElementById('buildingPredictionValue');
        if (valEl) valEl.textContent = data.prediction;

      } catch (error) {
        this.showErrorResult(resultDiv, buildErrorMsg(error));
      } finally {
        this.resetButtonState(submitBtn);
      }
    };
  }

  function buildErrorMsg(error) {
    if (error.name === 'AbortError') return 'Request timeout — coba lagi dalam beberapa saat';
    if (error.message && error.message.includes('HTTP Error')) return 'Server error — periksa koneksi dan coba lagi';
    if (error.message && error.message.includes('Failed to fetch')) return 'Tidak dapat terhubung ke server';
    return error.message || 'Terjadi kesalahan saat melakukan prediksi';
  }

  /**
   * Render hasil prediksi lengkap dengan confidence range.
   * @param {HTMLElement} resultDiv
   * @param {Object}      data       — response JSON dari backend
   * @param {string}      typeLabel  — 'Tanah' | 'Bangunan'
   * @param {string}      alertType  — 'success' | 'info'
   */
  function showPredictionResult(resultDiv, data, typeLabel, alertType) {
    const cr = data.confidence_range || {};
    const hasRange = cr.low_formatted && cr.high_formatted;

    const rangeHtml = hasRange ? `
      <div class="mt-3 p-2 rounded" style="background:rgba(0,0,0,0.05);">
        <div class="d-flex align-items-center gap-2 flex-wrap">
          <span class="badge bg-secondary">Rentang Estimasi Wajar</span>
          <span class="fw-semibold text-dark">${cr.low_formatted}</span>
          <i class="fas fa-arrows-alt-h text-muted"></i>
          <span class="fw-semibold text-dark">${cr.high_formatted}</span>
        </div>
        <div class="text-muted mt-1" style="font-size:0.78rem;">
          Berdasarkan spread prediksi Random Forest, XGBoost, dan CatBoost
        </div>
      </div>` : '';

    const modelInfo = data.model_info || {};
    const r2 = modelInfo.r2_score !== undefined ? Number(modelInfo.r2_score).toFixed(4) : '–';

    resultDiv.style.display = 'block';
    resultDiv.innerHTML = `
      <div class="alert alert-${alertType} mb-0">
        <div class="d-flex align-items-start gap-3">
          <i class="fas fa-chart-line fa-2x mt-1 opacity-75"></i>
          <div class="flex-grow-1">
            <h6 class="fw-bold mb-1">Hasil Prediksi ${typeLabel}</h6>
            <div class="mb-1 text-muted small">Estimasi harga sewa per bulan</div>
            <div class="fs-4 fw-bold" id="${typeLabel === 'Tanah' ? 'land' : 'building'}PredictionValue">
              ${data.prediction}
            </div>
            ${rangeHtml}
            <div class="mt-2 text-muted" style="font-size:0.75rem;">
              Model: Voting Regressor &nbsp;|&nbsp; R² = ${r2}
            </div>
          </div>
        </div>
      </div>`;
  }

  // ═══════════════════════════════════════════════════════════════════════════
  // FITUR 3 — Dataset Quality Validation
  // ═══════════════════════════════════════════════════════════════════════════

  function initDatasetValidation() {
    const btn = document.getElementById('validateDatasetBtn');
    if (!btn) return;

    btn.addEventListener('click', async function () {
      const typeEl = document.getElementById('validateDatasetType');
      const fileEl = document.getElementById('validateDatasetFile');
      const resultEl = document.getElementById('validationResult');

      if (!fileEl.files[0]) {
        showValidationResult(resultEl, null, 'Pilih file CSV terlebih dahulu.');
        return;
      }

      const datasetType = typeEl.value;
      const file = fileEl.files[0];

      btn.disabled = true;
      btn.innerHTML = '<i class="fas fa-spinner fa-spin me-1"></i>Memeriksa...';
      resultEl.style.display = 'none';

      try {
        const formData = new FormData();
        formData.append('dataset_type', datasetType);
        formData.append(datasetType + '_file', file);

        const resp = await fetch('/prediction/validate_dataset', {
          method: 'POST',
          body: formData
        });
        const data = await resp.json();

        if (!resp.ok || !data.success) {
          showValidationResult(resultEl, null, data.error || 'Validasi gagal');
        } else {
          renderValidationReport(resultEl, data.report);
        }
      } catch (err) {
        showValidationResult(resultEl, null, 'Error: ' + err.message);
      } finally {
        btn.disabled = false;
        btn.innerHTML = '<i class="fas fa-search me-1"></i>Cek';
      }
    });
  }

  function showValidationResult(el, report, errorMsg) {
    el.style.display = 'block';
    el.innerHTML = `<div class="alert alert-danger py-2 mb-0">
      <i class="fas fa-exclamation-triangle me-2"></i>${errorMsg}
    </div>`;
  }

  function renderValidationReport(el, r) {
    const statusConfig = {
      ok:      { cls: 'success', icon: 'check-circle',       label: 'Dataset Valid' },
      warning: { cls: 'warning', icon: 'exclamation-triangle', label: 'Ada Peringatan' },
      error:   { cls: 'danger',  icon: 'times-circle',        label: 'Ada Masalah Kritis' },
    };
    const sc = statusConfig[r.status] || statusConfig.warning;

    // Summary row
    const summaryHtml = `
      <div class="d-flex flex-wrap gap-2 mb-3">
        <span class="badge bg-${sc.cls} fs-6 px-3 py-2">
          <i class="fas fa-${sc.icon} me-1"></i>${sc.label}
        </span>
        <span class="badge bg-secondary px-3 py-2">${r.total_rows.toLocaleString('id-ID')} total baris</span>
        <span class="badge bg-success px-3 py-2">${r.valid_rows.toLocaleString('id-ID')} baris valid</span>
        ${r.invalid_rows > 0
          ? `<span class="badge bg-warning text-dark px-3 py-2">${r.invalid_rows} baris ada nilai kosong</span>`
          : ''}
        <span class="badge bg-light text-dark border px-3 py-2">${r.total_columns} kolom</span>
      </div>`;

    // Missing columns
    const missingHtml = r.missing_columns && r.missing_columns.length > 0 ? `
      <div class="alert alert-danger py-2 mb-2">
        <strong><i class="fas fa-times-circle me-1"></i>Kolom Wajib Hilang:</strong>
        <ul class="mb-0 mt-1 ps-3">
          ${r.missing_columns.map(c => `<li><code>${c}</code></li>`).join('')}
        </ul>
      </div>` : '';

    // Null report
    let nullHtml = '';
    if (r.null_report && Object.keys(r.null_report).length > 0) {
      const rows = Object.entries(r.null_report).map(([col, info]) => `
        <tr>
          <td><code>${col}</code></td>
          <td class="text-center">${info.null_count.toLocaleString('id-ID')}</td>
          <td class="text-center">
            <span class="badge ${info.null_pct > 20 ? 'bg-danger' : 'bg-warning text-dark'}">
              ${info.null_pct}%
            </span>
          </td>
        </tr>`).join('');
      nullHtml = `
        <div class="mb-2">
          <strong class="small"><i class="fas fa-table me-1 text-warning"></i>Kolom dengan Nilai Kosong:</strong>
          <div class="table-responsive mt-1">
            <table class="table table-sm table-bordered mb-0">
              <thead class="table-light"><tr><th>Kolom</th><th class="text-center">Jumlah Kosong</th><th class="text-center">Persentase</th></tr></thead>
              <tbody>${rows}</tbody>
            </table>
          </div>
        </div>`;
    }

    // Outlier info
    let outlierHtml = '';
    if (r.outlier_info && r.outlier_info.count > 0) {
      const oi = r.outlier_info;
      outlierHtml = `
        <div class="alert alert-warning py-2 mb-2">
          <strong><i class="fas fa-exclamation-triangle me-1"></i>Outlier Harga Terdeteksi: ${oi.count} data</strong>
          <div class="row mt-1 g-2 text-center" style="font-size:0.8rem;">
            <div class="col-4"><div class="text-muted">Batas Bawah</div><strong>${fmtRupiah(oi.lower_bound)}</strong></div>
            <div class="col-4"><div class="text-muted">Rata-rata</div><strong>${fmtRupiah(oi.mean_price)}</strong></div>
            <div class="col-4"><div class="text-muted">Batas Atas</div><strong>${fmtRupiah(oi.upper_bound)}</strong></div>
          </div>
          <div class="text-muted mt-1" style="font-size:0.75rem;">
            Rentang data: ${fmtRupiah(oi.min_price)} – ${fmtRupiah(oi.max_price)}
          </div>
        </div>`;
    }

    // Unknown kecamatan
    let kecamatanHtml = '';
    if (r.unknown_kecamatan && r.unknown_kecamatan.length > 0) {
      kecamatanHtml = `
        <div class="alert alert-warning py-2 mb-2">
          <strong><i class="fas fa-map-marker-alt me-1"></i>Kecamatan Tidak Dikenal (${r.unknown_kecamatan.length}):</strong>
          <div class="mt-1">${r.unknown_kecamatan.map(k => `<span class="badge bg-secondary me-1">${k}</span>`).join('')}</div>
        </div>`;
    }

    // All clear
    const allClearHtml = r.status === 'ok' ? `
      <div class="alert alert-success py-2 mb-0">
        <i class="fas fa-check-circle me-2"></i>
        Dataset siap digunakan untuk training. Tidak ada masalah yang ditemukan.
      </div>` : '';

    el.style.display = 'block';
    el.innerHTML = `
      <div class="border rounded p-3 bg-light">
        ${summaryHtml}
        ${missingHtml}
        ${nullHtml}
        ${outlierHtml}
        ${kecamatanHtml}
        ${allClearHtml}
      </div>`;
  }

  // ═══════════════════════════════════════════════════════════════════════════
  // FITUR 5 — Rekomendasi Harga Aset
  // Digunakan di halaman rental_assets.html (modal tambah aset)
  // ═══════════════════════════════════════════════════════════════════════════

  function initPriceRecommendation() {
    const btn = document.getElementById('checkPriceRecommendationBtn');
    if (!btn) return;

    btn.addEventListener('click', async function () {
      const resultEl = document.getElementById('priceRecommendationResult');
      const assetType = (document.getElementById('asset_type') || {}).value || '';
      const rentalPrice = parseFloat((document.getElementById('rental_price') || {}).value || '0');
      const kecamatan = (document.getElementById('location') || {}).value || '';
      const njop = parseFloat((document.getElementById('njop_per_m2') || {}).value || '0');
      const sertifikat = (document.getElementById('certificate') || {}).value || '';
      const luasTanah = parseFloat((document.getElementById('land_size') || {}).value || '0');
      const jenisZona = (document.getElementById('zone_type') || {}).value || '';

      // Basic validation
      if (!assetType) {
        showRecommendationError(resultEl, 'Pilih tipe aset terlebih dahulu.');
        return;
      }
      if (!rentalPrice || rentalPrice <= 0) {
        showRecommendationError(resultEl, 'Masukkan harga sewa terlebih dahulu.');
        return;
      }
      if (!kecamatan || !njop || !sertifikat || !luasTanah || !jenisZona) {
        showRecommendationError(resultEl, 'Lengkapi data: Kecamatan, NJOP, Sertifikat, Luas Tanah, dan Jenis Zona.');
        return;
      }

      btn.disabled = true;
      btn.innerHTML = '<i class="fas fa-spinner fa-spin me-1"></i>Menganalisis...';
      resultEl.style.display = 'none';

      try {
        // Map zone_type form values to model values
        const zonaMap = {
          'Pemukiman': 'Perumahan',
          'Komersial': 'Komersial',
          'Industri': 'Industri',
          'Khusus': 'Komersial',
        };
        const mappedZona = zonaMap[jenisZona] || jenisZona;

        // Map certificate form values to model values
        const sertMap = { 'HGB': 'HGB', 'SHM': 'SHM', 'AJB': 'Lainnya', 'SHSRS': 'Lainnya' };
        const mappedSert = sertMap[sertifikat] || 'Lainnya';

        const payload = {
          asset_type: assetType,
          harga_sewa: rentalPrice,
          kecamatan: kecamatan,
          njop: njop,
          sertifikat: mappedSert,
          luas_tanah: luasTanah,
          jenis_zona: mappedZona,
          aksesibilitas: 'Baik',
        };

        if (assetType === 'tanah') {
          payload.tingkat_keamanan = 'tinggi';
          payload.kepadatan_penduduk = 50000;
        } else {
          const luasBangunan = parseFloat((document.getElementById('building_size') || {}).value || '0');
          const jumlahLantai = parseInt((document.getElementById('floors') || {}).value || '1');
          payload.luas_bangunan = luasBangunan > 0 ? luasBangunan : luasTanah * 0.6;
          payload.jumlah_lantai = jumlahLantai > 0 ? jumlahLantai : 1;
        }

        const resp = await fetch('/prediction/price_recommendation', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload),
        });
        const data = await resp.json();

        if (!resp.ok || !data.success) {
          showRecommendationError(resultEl, data.error || 'Gagal mendapatkan rekomendasi');
          return;
        }

        renderRecommendation(resultEl, data);

      } catch (err) {
        showRecommendationError(resultEl, 'Error: ' + err.message);
      } finally {
        btn.disabled = false;
        btn.innerHTML = '<i class="fas fa-robot me-1"></i>Cek Rekomendasi Harga ML';
      }
    });
  }

  function showRecommendationError(el, msg) {
    el.style.display = 'block';
    el.innerHTML = `<div class="alert alert-warning py-2 mb-0 small">
      <i class="fas fa-exclamation-triangle me-1"></i>${msg}
    </div>`;
  }

  function renderRecommendation(el, data) {
    const colorMap = {
      success: { bg: '#d1e7dd', border: '#0f5132', text: '#0f5132', icon: 'check-circle' },
      warning: { bg: '#fff3cd', border: '#664d03', text: '#664d03', icon: 'exclamation-triangle' },
      danger:  { bg: '#f8d7da', border: '#842029', text: '#842029', icon: 'times-circle' },
    };
    const c = colorMap[data.label_color] || colorMap.warning;

    const diffSign = data.diff_pct > 0 ? '+' : '';
    const diffBadge = `<span class="badge" style="background:${c.border};">${diffSign}${data.diff_pct}%</span>`;

    el.style.display = 'block';
    el.innerHTML = `
      <div class="rounded p-3 mt-1" style="background:${c.bg}; border:1px solid ${c.border};">
        <div class="d-flex align-items-center gap-2 mb-2">
          <i class="fas fa-${c.icon}" style="color:${c.text};"></i>
          <strong style="color:${c.text};">${data.label_text}</strong>
          ${diffBadge}
        </div>
        <div class="row g-2 text-center mb-2" style="font-size:0.8rem;">
          <div class="col-6">
            <div class="text-muted">Harga Anda</div>
            <div class="fw-bold">${fmtRupiah(data.manual_price)}</div>
          </div>
          <div class="col-6">
            <div class="text-muted">Estimasi ML</div>
            <div class="fw-bold">${data.predicted_formatted}</div>
          </div>
        </div>
        <div style="font-size:0.8rem; color:${c.text};">${data.suggestion}</div>
      </div>`;
  }

  // ─── Init ────────────────────────────────────────────────────────────────────

  document.addEventListener('DOMContentLoaded', function () {
    // Fitur 2: patch PredictionManager setelah ia diinisialisasi
    // PredictionManager diinisialisasi di inline script setelah prediction-manager.js
    // Kita patch prototype sebelum instance dibuat (file ini dimuat setelah prediction-manager.js)
    patchPredictionManagerForConfidenceRange();

    // Fitur 3: dataset validation
    initDatasetValidation();

    // Fitur 5: price recommendation (halaman rental_assets)
    initPriceRecommendation();
  });

  // Expose untuk debugging
  window.PredictionFeatures = {
    renderValidationReport,
    renderRecommendation,
    showPredictionResult,
  };

})();
