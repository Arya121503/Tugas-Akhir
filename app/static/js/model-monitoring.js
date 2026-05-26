/**
 * Model Monitoring Dashboard
 * ===========================
 * Menampilkan performa model ML: R², MAE, RMSE, MAPE,
 * tanggal training, jumlah data, dan perbandingan
 * Random Forest / XGBoost / CatBoost / Voting Regressor.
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
    // Format: YYYYMMDD_HHMMSS
    const m = String(ts).match(/^(\d{4})(\d{2})(\d{2})_(\d{2})(\d{2})(\d{2})$/);
    if (m) {
      return `${m[3]}/${m[2]}/${m[1]} ${m[4]}:${m[5]}:${m[6]}`;
    }
    return ts;
  }

  function r2Badge(r2) {
    const val = Number(r2);
    if (val >= 0.9)  return `<span class="badge bg-success">${fmt(val, 4)}</span>`;
    if (val >= 0.75) return `<span class="badge bg-warning text-dark">${fmt(val, 4)}</span>`;
    return `<span class="badge bg-danger">${fmt(val, 4)}</span>`;
  }

  function mapeBadge(mape) {
    const val = Number(mape);
    if (val <= 10)  return `<span class="badge bg-success">${fmt(val, 2)}%</span>`;
    if (val <= 20)  return `<span class="badge bg-warning text-dark">${fmt(val, 2)}%</span>`;
    return `<span class="badge bg-danger">${fmt(val, 2)}%</span>`;
  }

  const MODEL_LABELS = {
    random_forest: 'Random Forest',
    xgboost:       'XGBoost',
    catboost:      'CatBoost',
    voting:        'Voting Regressor',
  };

  const MODEL_COLORS = {
    random_forest: '#198754',
    xgboost:       '#0d6efd',
    catboost:      '#fd7e14',
    voting:        '#6f42c1',
  };

  // ─── Render helpers ─────────────────────────────────────────────────────────

  function renderMetricCards(perf) {
    return `
      <div class="row g-3 mb-4">
        <div class="col-6 col-md-3">
          <div class="card border-0 bg-light text-center h-100">
            <div class="card-body py-3">
              <div class="text-muted small mb-1">R² Score</div>
              <div class="fs-5 fw-bold">${r2Badge(perf.r2)}</div>
              <div class="text-muted" style="font-size:0.7rem;">Semakin tinggi semakin baik</div>
            </div>
          </div>
        </div>
        <div class="col-6 col-md-3">
          <div class="card border-0 bg-light text-center h-100">
            <div class="card-body py-3">
              <div class="text-muted small mb-1">MAPE</div>
              <div class="fs-5 fw-bold">${mapeBadge(perf.mape)}</div>
              <div class="text-muted" style="font-size:0.7rem;">Error rata-rata (%)</div>
            </div>
          </div>
        </div>
        <div class="col-6 col-md-3">
          <div class="card border-0 bg-light text-center h-100">
            <div class="card-body py-3">
              <div class="text-muted small mb-1">MAE</div>
              <div class="fs-5 fw-bold text-info">${fmtRupiah(perf.mae)}</div>
              <div class="text-muted" style="font-size:0.7rem;">Mean Absolute Error</div>
            </div>
          </div>
        </div>
        <div class="col-6 col-md-3">
          <div class="card border-0 bg-light text-center h-100">
            <div class="card-body py-3">
              <div class="text-muted small mb-1">RMSE</div>
              <div class="fs-5 fw-bold text-secondary">${fmtRupiah(perf.rmse)}</div>
              <div class="text-muted" style="font-size:0.7rem;">Root Mean Sq. Error</div>
            </div>
          </div>
        </div>
      </div>`;
  }

  function renderComparisonTable(comparison) {
    if (!comparison || Object.keys(comparison).length === 0) return '';

    const order = ['random_forest', 'xgboost', 'catboost', 'voting'];
    const rows = order
      .filter(k => comparison[k])
      .map(k => {
        const m = comparison[k];
        const isVoting = k === 'voting';
        const rowClass = isVoting ? 'table-primary fw-bold' : '';
        return `
          <tr class="${rowClass}">
            <td>
              <span class="badge" style="background:${MODEL_COLORS[k]}">&nbsp;</span>
              ${MODEL_LABELS[k] || k}
              ${isVoting ? '<span class="badge bg-primary ms-1">Utama</span>' : ''}
            </td>
            <td class="text-center">${r2Badge(m.r2)}</td>
            <td class="text-center">${mapeBadge(m.mape)}</td>
            <td class="text-end">${fmtRupiah(m.mae)}</td>
            <td class="text-end">${fmtRupiah(m.rmse)}</td>
          </tr>`;
      })
      .join('');

    return `
      <h6 class="fw-semibold mt-4 mb-2">
        <i class="fas fa-table me-2 text-secondary"></i>Perbandingan Semua Model
      </h6>
      <div class="table-responsive">
        <table class="table table-sm table-bordered align-middle mb-0">
          <thead class="table-dark">
            <tr>
              <th>Model</th>
              <th class="text-center">R²</th>
              <th class="text-center">MAPE</th>
              <th class="text-end">MAE</th>
              <th class="text-end">RMSE</th>
            </tr>
          </thead>
          <tbody>${rows}</tbody>
        </table>
      </div>`;
  }

  function renderBarChart(canvasId, comparison) {
    if (!comparison || Object.keys(comparison).length === 0) return '';
    return `
      <h6 class="fw-semibold mt-4 mb-2">
        <i class="fas fa-chart-bar me-2 text-secondary"></i>Visualisasi R² Score per Model
      </h6>
      <div style="max-height:220px;">
        <canvas id="${canvasId}"></canvas>
      </div>`;
  }

  function drawBarChart(canvasId, comparison) {
    if (!comparison || !window.Chart) return;
    const order = ['random_forest', 'xgboost', 'catboost', 'voting'];
    const labels = order.filter(k => comparison[k]).map(k => MODEL_LABELS[k] || k);
    const values = order.filter(k => comparison[k]).map(k => comparison[k].r2);
    const colors = order.filter(k => comparison[k]).map(k => MODEL_COLORS[k]);

    const ctx = document.getElementById(canvasId);
    if (!ctx) return;

    // Destroy existing chart if any
    if (window._monitoringCharts && window._monitoringCharts[canvasId]) {
      window._monitoringCharts[canvasId].destroy();
    }
    if (!window._monitoringCharts) window._monitoringCharts = {};

    window._monitoringCharts[canvasId] = new Chart(ctx, {
      type: 'bar',
      data: {
        labels,
        datasets: [{
          label: 'R² Score',
          data: values,
          backgroundColor: colors,
          borderRadius: 6,
        }],
      },
      options: {
        responsive: true,
        maintainAspectRatio: true,
        plugins: {
          legend: { display: false },
          tooltip: {
            callbacks: {
              label: ctx => ' R²: ' + Number(ctx.raw).toFixed(4),
            },
          },
        },
        scales: {
          y: {
            min: 0,
            max: 1,
            ticks: { callback: v => v.toFixed(2) },
            grid: { color: 'rgba(0,0,0,0.05)' },
          },
          x: { grid: { display: false } },
        },
      },
    });
  }

  function renderHistoryTable(history) {
    if (!history || history.length <= 1) return '';

    const rows = history.map((run, idx) => {
      const isLatest = idx === 0;
      return `
        <tr class="${isLatest ? 'table-success' : ''}">
          <td>${fmtTimestamp(run.timestamp)} ${isLatest ? '<span class="badge bg-success ms-1">Terbaru</span>' : ''}</td>
          <td class="text-center">${r2Badge(run.performance.r2)}</td>
          <td class="text-center">${mapeBadge(run.performance.mape)}</td>
          <td class="text-end">${fmtRupiah(run.performance.mae)}</td>
          <td class="text-end">${fmtRupiah(run.performance.rmse)}</td>
          <td class="text-center">${run.data_info.total_samples.toLocaleString('id-ID')}</td>
        </tr>`;
    }).join('');

    return `
      <h6 class="fw-semibold mt-4 mb-2">
        <i class="fas fa-history me-2 text-secondary"></i>Riwayat Training (${history.length} run)
      </h6>
      <div class="table-responsive">
        <table class="table table-sm table-bordered align-middle mb-0">
          <thead class="table-secondary">
            <tr>
              <th>Tanggal Training</th>
              <th class="text-center">R²</th>
              <th class="text-center">MAPE</th>
              <th class="text-end">MAE</th>
              <th class="text-end">RMSE</th>
              <th class="text-center">Jumlah Data</th>
            </tr>
          </thead>
          <tbody>${rows}</tbody>
        </table>
      </div>`;
  }

  function renderModelSection(typeData, modelType) {
    if (!typeData || !typeData.available || !typeData.latest) {
      return `
        <div class="alert alert-warning mb-0">
          <i class="fas fa-exclamation-triangle me-2"></i>
          Model <strong>${modelType}</strong> belum tersedia. Upload dataset dan lakukan training terlebih dahulu.
        </div>`;
    }

    const latest = typeData.latest;
    const perf   = latest.performance;
    const info   = latest.data_info;
    const chartId = `monitoringChart_${modelType}`;

    return `
      <!-- Info bar -->
      <div class="d-flex flex-wrap gap-3 mb-3 align-items-center">
        <span class="badge bg-secondary fs-6 px-3 py-2">
          <i class="fas fa-calendar-alt me-1"></i>${fmtTimestamp(latest.timestamp)}
        </span>
        <span class="badge bg-info text-dark fs-6 px-3 py-2">
          <i class="fas fa-database me-1"></i>${info.total_samples.toLocaleString('id-ID')} data
        </span>
        <span class="badge bg-light text-dark border fs-6 px-3 py-2">
          <i class="fas fa-layer-group me-1"></i>${info.features_count} fitur
        </span>
        <span class="text-muted small">${latest.description || latest.model_name}</span>
      </div>

      ${renderMetricCards(perf)}
      ${renderBarChart(chartId, latest.model_comparison)}
      ${renderComparisonTable(latest.model_comparison)}
      ${renderHistoryTable(typeData.history)}
    `;
  }

  // ─── Main load function ──────────────────────────────────────────────────────

  async function loadMonitoring() {
    const loadingEl = document.getElementById('monitoringLoading');
    const contentEl = document.getElementById('monitoringContent');
    const errorEl   = document.getElementById('monitoringError');

    if (!loadingEl) return; // tab not in DOM

    loadingEl.style.display = 'block';
    contentEl.style.display = 'none';
    errorEl.style.display   = 'none';

    try {
      const resp = await fetch('/prediction/model_monitoring');
      const data = await resp.json();

      if (!resp.ok || !data.success) {
        throw new Error(data.error || 'Gagal memuat data monitoring');
      }

      const mon = data.monitoring || {};

      // Render tanah
      const tanahEl = document.getElementById('monitoringTanah');
      if (tanahEl) tanahEl.innerHTML = renderModelSection(mon.tanah, 'Tanah');

      // Render bangunan
      const bangunanEl = document.getElementById('monitoringBangunan');
      if (bangunanEl) bangunanEl.innerHTML = renderModelSection(mon.bangunan, 'Bangunan');

      loadingEl.style.display = 'none';
      contentEl.style.display = 'block';

      // Draw charts after DOM update
      requestAnimationFrame(() => {
        if (mon.tanah && mon.tanah.latest) {
          drawBarChart('monitoringChart_Tanah', mon.tanah.latest.model_comparison);
        }
        if (mon.bangunan && mon.bangunan.latest) {
          drawBarChart('monitoringChart_Bangunan', mon.bangunan.latest.model_comparison);
        }
      });

    } catch (err) {
      loadingEl.style.display = 'none';
      errorEl.style.display   = 'block';
      errorEl.textContent     = 'Error: ' + err.message;
      console.error('[ModelMonitoring]', err);
    }
  }

  // ─── Init ────────────────────────────────────────────────────────────────────

  document.addEventListener('DOMContentLoaded', function () {
    // Load when tab is first shown
    const monTab = document.getElementById('model-monitoring-tab');
    if (monTab) {
      monTab.addEventListener('shown.bs.tab', function () {
        loadMonitoring();
      });
    }

    // Refresh button
    const refreshBtn = document.getElementById('refreshMonitoringBtn');
    if (refreshBtn) {
      refreshBtn.addEventListener('click', loadMonitoring);
    }
  });

  // Expose for external use (e.g. after training completes)
  window.ModelMonitoring = { load: loadMonitoring };

})();
