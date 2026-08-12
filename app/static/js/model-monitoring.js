/**
 * Model Monitoring Dashboard — Bahasa Bisnis
 * ============================================
 * Menampilkan performa sistem estimasi harga sewa dalam
 * bahasa yang dapat dipahami oleh manajemen dan tim bisnis.
 */

(function () {
  'use strict';

  // ─── Helpers ────────────────────────────────────────────────────────────────

  function fmt(n, decimals = 2) {
    if (n === null || n === undefined || isNaN(n)) return '–';
    return Number(n).toLocaleString('id-ID', {
      minimumFractionDigits: decimals,
      maximumFractionDigits: decimals,
    });
  }

  function fmtRupiah(n) {
    if (!n && n !== 0) return '–';
    return 'Rp ' + Number(n).toLocaleString('id-ID');
  }

  function fmtTimestamp(ts) {
    if (!ts) return '–';
    const m = String(ts).match(/^(\d{4})(\d{2})(\d{2})_(\d{2})(\d{2})(\d{2})$/);
    if (m) return `${m[3]}/${m[2]}/${m[1]} pukul ${m[4]}:${m[5]}`;
    return ts;
  }

  // ─── Konversi nilai teknikal ke label bisnis ─────────────────────────────────

  /**
   * R² → Tingkat Keakuratan Estimasi
   * 0.9+ = Sangat Akurat, 0.75-0.9 = Cukup Akurat, <0.75 = Perlu Perbaikan
   */
  function accuracyLabel(r2) {
    const val = Number(r2);
    const pct = Math.round(val * 100);
    if (val >= 0.9)  return { pct, text: 'Sangat Akurat',   cls: 'success' };
    if (val >= 0.75) return { pct, text: 'Cukup Akurat',    cls: 'warning' };
    return               { pct, text: 'Perlu Peningkatan', cls: 'danger'  };
  }

  function accuracyBadge(r2) {
    const { pct, text, cls } = accuracyLabel(r2);
    return `<span class="badge bg-${cls}">${pct}% — ${text}</span>`;
  }

  /**
   * MAPE → Rata-rata Selisih Estimasi
   * ≤10% = Selisih Kecil, ≤20% = Selisih Wajar, >20% = Selisih Besar
   */
  function deviationLabel(mape) {
    const val = Number(mape);
    if (val <= 10)  return { text: `±${fmt(val, 1)}%`, desc: 'Selisih Kecil',  cls: 'success' };
    if (val <= 20)  return { text: `±${fmt(val, 1)}%`, desc: 'Selisih Wajar',  cls: 'warning' };
    return               { text: `±${fmt(val, 1)}%`, desc: 'Selisih Besar',  cls: 'danger'  };
  }

  function deviationBadge(mape) {
    const { text, desc, cls } = deviationLabel(mape);
    return `<span class="badge bg-${cls}">${text} — ${desc}</span>`;
  }

  /**
   * Nama pendekatan estimasi — bahasa bisnis
   */
  const APPROACH_LABELS = {
    random_forest: 'Pendekatan Berbasis Pola Data',
    xgboost:       'Pendekatan Berbasis Koreksi Bertahap',
    catboost:      'Pendekatan Berbasis Kategori',
    voting:        'Estimasi Gabungan (Rekomendasi Utama)',
  };

  const APPROACH_DESC = {
    random_forest: 'Menganalisis ribuan pola dari data historis untuk menghasilkan estimasi',
    xgboost:       'Memperbaiki estimasi secara bertahap hingga mendekati nilai pasar',
    catboost:      'Dioptimalkan untuk data properti dengan banyak kategori (kecamatan, zona, dll)',
    voting:        'Menggabungkan ketiga pendekatan di atas untuk hasil estimasi terbaik',
  };

  const APPROACH_COLORS = {
    random_forest: '#198754',
    xgboost:       '#0d6efd',
    catboost:      '#fd7e14',
    voting:        '#6f42c1',
  };

  // ─── Nama faktor ke bahasa bisnis ────────────────────────────────────────────

  function cleanFeatureName(name) {
    const n = name.toLowerCase();
    if (n.includes('njop'))                                           return 'Nilai Jual Objek Pajak (NJOP)';
    if (n.includes('luas tanah'))                                     return 'Luas Tanah';
    if (n.includes('luas bangunan'))                                  return 'Luas Bangunan';
    if (n.includes('kepadatan') || n.includes('penduduk'))            return 'Kepadatan Penduduk';
    if (n.includes('aksesibilitas'))                                  return 'Kemudahan Akses Lokasi';
    if (n.includes('sertifikat'))                                     return 'Jenis Sertifikat';
    if (n.includes('kecamatan'))                                      return 'Lokasi (Kecamatan)';
    if (n.includes('lantai'))                                         return 'Jumlah Lantai';
    if (n.includes('kondisi'))                                        return 'Kondisi Properti';
    if (n.includes('zona') || n.includes('jenis zona'))               return 'Jenis Zona (Komersial/Industri/dll)';
    if (n.includes('total_value') || n.includes('total value'))       return 'Total Nilai Aset';
    if (n.includes('njop_category') || n.includes('njop category'))   return 'Kategori Nilai Lokasi';
    if (n.includes('building_efficiency') || n.includes('efisiensi')) return 'Rasio Bangunan terhadap Tanah';
    if (n.includes('floor_space') || n.includes('efisiensi lantai'))  return 'Efisiensi Ruang per Lantai';
    return name;
  }

  // ─── Render kartu metrik bisnis ──────────────────────────────────────────────

  function renderMetricCards(perf) {
    const acc = accuracyLabel(perf.r2);
    const dev = deviationLabel(perf.mape);

    return `
      <div class="row g-3 mb-4">

        <!-- Keakuratan Estimasi (R²) -->
        <div class="col-sm-6 col-lg-3">
          <div class="card border-0 h-100" style="background:#f0fdf4;">
            <div class="card-body py-3 text-center">
              <div class="small text-muted mb-1 fw-semibold">Keakuratan Estimasi</div>
              <div class="fs-4 fw-bold text-${acc.cls}">${acc.pct}%</div>
              <span class="badge bg-${acc.cls} mt-1">${acc.text}</span>
              <div class="text-muted mt-2" style="font-size:.7rem;">
                Seberapa dekat hasil estimasi dengan harga pasar aktual
              </div>
            </div>
          </div>
        </div>

        <!-- Rata-rata Selisih (MAPE) -->
        <div class="col-sm-6 col-lg-3">
          <div class="card border-0 h-100" style="background:#fffbeb;">
            <div class="card-body py-3 text-center">
              <div class="small text-muted mb-1 fw-semibold">Rata-rata Selisih Estimasi</div>
              <div class="fs-4 fw-bold text-${dev.cls}">${dev.text}</div>
              <span class="badge bg-${dev.cls} mt-1">${dev.desc}</span>
              <div class="text-muted mt-2" style="font-size:.7rem;">
                Rata-rata perbedaan antara harga estimasi dan harga aktual
              </div>
            </div>
          </div>
        </div>

        <!-- Selisih Rata-rata Rupiah (MAE) -->
        <div class="col-sm-6 col-lg-3">
          <div class="card border-0 h-100" style="background:#eff6ff;">
            <div class="card-body py-3 text-center">
              <div class="small text-muted mb-1 fw-semibold">Selisih Harga Rata-rata</div>
              <div class="fs-6 fw-bold text-primary">${fmtRupiah(perf.mae)}</div>
              <span class="badge bg-light text-muted border mt-1">per bulan</span>
              <div class="text-muted mt-2" style="font-size:.7rem;">
                Rata-rata selisih nominal antara estimasi dan harga pasar
              </div>
            </div>
          </div>
        </div>

        <!-- Selisih Maksimum Tipikal (RMSE) -->
        <div class="col-sm-6 col-lg-3">
          <div class="card border-0 h-100" style="background:#fdf4ff;">
            <div class="card-body py-3 text-center">
              <div class="small text-muted mb-1 fw-semibold">Batas Wajar Selisih</div>
              <div class="fs-6 fw-bold text-secondary">${fmtRupiah(perf.rmse)}</div>
              <span class="badge bg-light text-muted border mt-1">per bulan</span>
              <div class="text-muted mt-2" style="font-size:.7rem;">
                Kisaran selisih tertinggi yang masih wajar terjadi
              </div>
            </div>
          </div>
        </div>

      </div>`;
  }

  // ─── Kesimpulan bisnis otomatis ───────────────────────────────────────────────

  function renderBusinessSummary(perf, info, modelType) {
    const acc = accuracyLabel(perf.r2);
    const dev = deviationLabel(perf.mape);
    const typeLabel = modelType === 'Tanah' ? 'sewa tanah' : 'sewa bangunan';

    let verdict = '';
    let icon    = '';
    let bgClass = '';

    if (acc.cls === 'success' && dev.cls === 'success') {
      verdict  = `Sistem estimasi harga ${typeLabel} berjalan dengan baik. Estimasi yang dihasilkan dapat dijadikan acuan dalam pengambilan keputusan penetapan harga sewa aset perusahaan.`;
      icon     = 'fas fa-check-circle text-success';
      bgClass  = 'border-success';
    } else if (acc.cls === 'danger' || dev.cls === 'danger') {
      verdict  = `Sistem estimasi harga ${typeLabel} perlu ditingkatkan. Disarankan untuk menambah data transaksi terbaru atau memperbarui dataset agar akurasi estimasi lebih baik.`;
      icon     = 'fas fa-exclamation-circle text-danger';
      bgClass  = 'border-danger';
    } else {
      verdict  = `Sistem estimasi harga ${typeLabel} berjalan cukup baik. Untuk meningkatkan akurasi, pertimbangkan menambah data transaksi dari periode terbaru.`;
      icon     = 'fas fa-info-circle text-warning';
      bgClass  = 'border-warning';
    }

    return `
      <div class="card ${bgClass} mb-4">
        <div class="card-body py-3 d-flex gap-3">
          <i class="${icon} fs-4 mt-1 flex-shrink-0"></i>
          <div>
            <div class="fw-semibold small mb-1">Kesimpulan Performa</div>
            <p class="mb-0 text-muted small">${verdict}</p>
            <div class="mt-2 text-muted" style="font-size:.72rem;">
              Dilatih menggunakan <strong>${info.total_samples.toLocaleString('id-ID')} data transaksi</strong>
              dengan <strong>${info.features_count} faktor penentu harga</strong>.
            </div>
          </div>
        </div>
      </div>`;
  }

  // ─── Faktor penentu harga ─────────────────────────────────────────────────────

  function renderFeatureImportanceChart(canvasId, featImportance) {
    if (!featImportance || featImportance.length === 0) return '';
    return `
      <div class="mb-4">
        <h6 class="fw-semibold mb-1">
          <i class="fas fa-list-ol me-2 text-secondary"></i>Faktor Paling Berpengaruh terhadap Harga Sewa
        </h6>
        <p class="text-muted small mb-2">
          Faktor-faktor berikut paling menentukan tinggi-rendahnya estimasi harga sewa.
          Semakin panjang batang, semakin besar pengaruhnya.
        </p>
        <div style="height:220px; position:relative;">
          <canvas id="${canvasId}"></canvas>
        </div>
      </div>`;
  }

  function drawFeatureImportanceChart(canvasId, featImportance) {
    if (!featImportance || featImportance.length === 0 || !window.Chart) return;

    const sorted  = [...featImportance].sort((a, b) => b.importance - a.importance).slice(0, 8);
    const labels  = sorted.map(x => cleanFeatureName(x.feature));
    const values  = sorted.map(x => Number(x.importance).toFixed(4));
    const isTanah = canvasId.includes('Tanah');
    const color   = isTanah ? '#198754' : '#0d6efd';

    const ctx = document.getElementById(canvasId);
    if (!ctx) return;

    if (window._monitoringCharts && window._monitoringCharts[canvasId]) {
      window._monitoringCharts[canvasId].destroy();
    }
    if (!window._monitoringCharts) window._monitoringCharts = {};

    window._monitoringCharts[canvasId] = new Chart(ctx, {
      type: 'bar',
      data: {
        labels,
        datasets: [{
          label: 'Tingkat Pengaruh',
          data: values,
          backgroundColor: color + 'BB',
          borderColor: color,
          borderWidth: 1.5,
          borderRadius: 4,
        }],
      },
      options: {
        indexAxis: 'y',
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { display: false },
          tooltip: {
            callbacks: {
              label: ctx => ` Tingkat pengaruh: ${Number(ctx.raw).toFixed(4)}`,
            },
          },
        },
        scales: {
          x: { beginAtZero: true, grid: { color: 'rgba(0,0,0,0.05)' } },
          y: { grid: { display: false } },
        },
      },
    });
  }

  // ─── Riwayat pembaruan ────────────────────────────────────────────────────────

  function renderHistoryTable(history) {
    if (!history || history.length <= 1) return '';

    const rows = history.map((run, idx) => {
      const isLatest = idx === 0;
      const acc = accuracyLabel(run.performance.r2);
      const dev = deviationLabel(run.performance.mape);
      return `
        <tr class="${isLatest ? 'table-success' : ''}">
          <td class="small">
            ${fmtTimestamp(run.timestamp)}
            ${isLatest ? '<span class="badge bg-success ms-1">Terbaru</span>' : ''}
          </td>
          <td class="text-center">
            <span class="badge bg-${acc.cls}">${acc.pct}% — ${acc.text}</span>
          </td>
          <td class="text-center">
            <span class="badge bg-${dev.cls}">${dev.text}</span>
          </td>
          <td class="text-end small">${fmtRupiah(run.performance.mae)}</td>
          <td class="text-center small">${run.data_info.total_samples.toLocaleString('id-ID')} data</td>
        </tr>`;
    }).join('');

    return `
      <div class="mb-2">
        <h6 class="fw-semibold mb-1">
          <i class="fas fa-history me-2 text-secondary"></i>Riwayat Pembaruan Sistem (${history.length}x)
        </h6>
        <p class="text-muted small mb-2">
          Setiap kali admin mengunggah data baru dan melakukan training,
          performa sistem direkam di sini.
        </p>
        <div class="table-responsive">
          <table class="table table-sm table-bordered align-middle mb-0">
            <thead class="table-secondary">
              <tr>
                <th>Tanggal Pembaruan</th>
                <th class="text-center">Keakuratan</th>
                <th class="text-center">Rata-rata Selisih</th>
                <th class="text-end">Selisih Harga Rata-rata</th>
                <th class="text-center">Jumlah Data</th>
              </tr>
            </thead>
            <tbody>${rows}</tbody>
          </table>
        </div>
      </div>`;
  }

  // ─── Section per tipe aset ────────────────────────────────────────────────────

  function renderModelSection(typeData, modelType) {
    if (!typeData || !typeData.available || !typeData.latest) {
      return `
        <div class="alert alert-warning mb-0">
          <i class="fas fa-exclamation-triangle me-2"></i>
          Sistem estimasi harga <strong>${modelType}</strong> belum tersedia.
          Upload dataset dan jalankan training melalui tab <em>Perbarui Model</em>.
        </div>`;
    }

    const latest      = typeData.latest;
    const perf        = latest.performance;
    const info        = latest.data_info;
    const chartId     = `monitoringChart_${modelType}`;
    const featChartId = `featureImportanceChart_${modelType}`;
    const featImportance = latest.feature_importance || [];

    return `
      <!-- Info bar -->
      <div class="d-flex flex-wrap gap-2 mb-4 align-items-center">
        <span class="badge bg-secondary px-3 py-2">
          <i class="fas fa-calendar-alt me-1"></i>Terakhir diperbarui: ${fmtTimestamp(latest.timestamp)}
        </span>
        <span class="badge bg-info text-dark px-3 py-2">
          <i class="fas fa-database me-1"></i>${info.total_samples.toLocaleString('id-ID')} data transaksi
        </span>
        <span class="badge bg-light text-dark border px-3 py-2">
          <i class="fas fa-sliders-h me-1"></i>${info.features_count} faktor penentu harga
        </span>
      </div>

      ${renderBusinessSummary(perf, info, modelType)}
      ${renderMetricCards(perf)}

      <div class="row g-4 mb-2">
        <div class="col-12">
          ${featImportance.length > 0
            ? renderFeatureImportanceChart(featChartId, featImportance)
            : `<div class="border rounded-3 p-4 text-center bg-light d-flex flex-column align-items-center justify-content-center" style="min-height:220px;">
                <i class="fas fa-chart-bar text-muted fs-2 mb-2"></i>
                <p class="text-muted small mb-0">Data faktor penentu harga belum tersedia.<br>Lakukan training ulang untuk menampilkan grafik ini.</p>
               </div>`
          }
        </div>
      </div>

      ${renderHistoryTable(typeData.history)}
    `;
  }

  // ─── Main load ────────────────────────────────────────────────────────────────

  async function loadMonitoring() {
    const loadingEl = document.getElementById('monitoringLoading');
    const contentEl = document.getElementById('monitoringContent');
    const errorEl   = document.getElementById('monitoringError');

    if (!loadingEl) {
      console.error('[ModelMonitoring] Loading element not found!');
      return;
    }

    console.log('[ModelMonitoring] Starting load...');
    console.log('[ModelMonitoring] Chart.js available:', typeof Chart !== 'undefined');

    loadingEl.style.display = 'block';
    contentEl.style.display = 'none';
    errorEl.style.display   = 'none';

    try {
      console.log('[ModelMonitoring] Fetching data from /prediction/model_monitoring...');
      const resp = await fetch('/prediction/model_monitoring');
      const data = await resp.json();

      console.log('[ModelMonitoring] Response received:', resp.ok, resp.status);
      console.log('[ModelMonitoring] Data:', data);

      if (!resp.ok || !data.success) throw new Error(data.error || 'Gagal memuat data monitoring');

      const mon = data.monitoring || {};

      const tanahEl = document.getElementById('monitoringTanah');
      if (tanahEl) {
        console.log('[ModelMonitoring] Rendering Tanah section...');
        tanahEl.innerHTML = renderModelSection(mon.tanah, 'Tanah');
      } else {
        console.error('[ModelMonitoring] monitoringTanah element not found!');
      }

      const bangunanEl = document.getElementById('monitoringBangunan');
      if (bangunanEl) {
        console.log('[ModelMonitoring] Rendering Bangunan section...');
        bangunanEl.innerHTML = renderModelSection(mon.bangunan, 'Bangunan');
      } else {
        console.error('[ModelMonitoring] monitoringBangunan element not found!');
      }

      loadingEl.style.display = 'none';
      contentEl.style.display = 'block';

      console.log('[ModelMonitoring] Data loaded:', mon);
      console.log('[ModelMonitoring] Tanah data:', mon.tanah);
      console.log('[ModelMonitoring] Bangunan data:', mon.bangunan);

      requestAnimationFrame(() => {
        console.log('[ModelMonitoring] Drawing charts in requestAnimationFrame...');
        
        // Re-check canvas elements inside requestAnimationFrame
        console.log('[ModelMonitoring] RAF - featureImportanceChart_Tanah exists:', !!document.getElementById('featureImportanceChart_Tanah'));
        console.log('[ModelMonitoring] RAF - featureImportanceChart_Bangunan exists:', !!document.getElementById('featureImportanceChart_Bangunan'));
        
        if (mon.tanah?.latest) {
          console.log('[ModelMonitoring] Drawing Tanah charts...');
          if (mon.tanah.latest.feature_importance?.length > 0)
            drawFeatureImportanceChart('featureImportanceChart_Tanah', mon.tanah.latest.feature_importance);
        } else {
          console.warn('[ModelMonitoring] No Tanah data available');
        }
        
        if (mon.bangunan?.latest) {
          console.log('[ModelMonitoring] Drawing Bangunan charts...');
          if (mon.bangunan.latest.feature_importance?.length > 0)
            drawFeatureImportanceChart('featureImportanceChart_Bangunan', mon.bangunan.latest.feature_importance);
        } else {
          console.warn('[ModelMonitoring] No Bangunan data available');
        }
      });

    } catch (err) {
      loadingEl.style.display = 'none';
      errorEl.style.display   = 'block';
      errorEl.textContent     = 'Gagal memuat data performa sistem: ' + err.message;
      console.error('[ModelMonitoring]', err);
    }
  }

  // ─── Init ─────────────────────────────────────────────────────────────────────

  document.addEventListener('DOMContentLoaded', function () {
    const monTab = document.getElementById('model-monitoring-tab');
    if (monTab) monTab.addEventListener('shown.bs.tab', loadMonitoring);

    const refreshBtn = document.getElementById('refreshMonitoringBtn');
    if (refreshBtn) refreshBtn.addEventListener('click', loadMonitoring);
  });

  window.ModelMonitoring = { load: loadMonitoring };

})();
