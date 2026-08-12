/**
 * scraper-ui.js
 * =============
 * Handles UI untuk:
 * 1. Scraping properti dari sumber web (rumah123.com)
 * 2. NJOP enrichment untuk CSV upload manual
 * 3. Tabel referensi NJOP per kecamatan
 */

(function () {
  'use strict';

  const KECAMATAN_LIST = [
    'Asemrowo','Benowo','Bubutan','Bulak','Dukuh Pakis','Gayungan','Genteng',
    'Gubeng','Gunung Anyar','Jambangan','Karang Pilang','Kenjeran','Krembangan',
    'Lakarsantri','Mulyorejo','Pabean Cantikan','Pakal','Rungkut','Sambikerep',
    'Sawahan','Semampir','Simokerto','Sukolilo','Sukomanunggal','Tambaksari',
    'Tandes','Tegalsari','Tenggilis Mejoyo','Wiyung','Wonocolo','Wonokromo',
  ];

  let _currentJobId   = null;
  let _pollInterval   = null;
  let _njopLoaded     = false;

  // ─── Utils ────────────────────────────────────────────────────────────────

  function fmtRupiah(n) {
    if (!n && n !== 0) return '–';
    return 'Rp ' + Number(n).toLocaleString('id-ID');
  }

  function showEl(id)  { const e = document.getElementById(id); if (e) e.style.display = 'block'; }
  function hideEl(id)  { const e = document.getElementById(id); if (e) e.style.display = 'none'; }
  function setText(id, t) { const e = document.getElementById(id); if (e) e.textContent = t; }
  function setHtml(id, h) { const e = document.getElementById(id); if (e) e.innerHTML = h; }

  // ─── Init ─────────────────────────────────────────────────────────────────

  document.addEventListener('DOMContentLoaded', function () {
    buildKecamatanCheckboxes();
    setupScraperForm();
    setupEnrichForm();
    setupNjopReference();
  });

  // ─── Kecamatan checkboxes ─────────────────────────────────────────────────

  function buildKecamatanCheckboxes() {
    const container = document.getElementById('kecamatanCheckboxes');
    if (!container) return;

    KECAMATAN_LIST.forEach(kec => {
      const col = document.createElement('div');
      col.className = 'col-6 col-sm-4 col-md-3';
      col.innerHTML = `
        <div class="form-check">
          <input class="form-check-input kec-checkbox" type="checkbox"
                 value="${kec}" id="kec_${kec.replace(/\s/g,'_')}">
          <label class="form-check-label small" for="kec_${kec.replace(/\s/g,'_')}">${kec}</label>
        </div>`;
      container.appendChild(col);
    });

    // Select All / Deselect All
    const selAllBtn = document.getElementById('selectAllKec');
    const deselAllBtn = document.getElementById('deselectAllKec');
    if (selAllBtn)   selAllBtn.addEventListener('click', () => document.querySelectorAll('.kec-checkbox').forEach(c => c.checked = true));
    if (deselAllBtn) deselAllBtn.addEventListener('click', () => document.querySelectorAll('.kec-checkbox').forEach(c => c.checked = false));
  }

  // ─── Scraper Form ─────────────────────────────────────────────────────────

  function setupScraperForm() {
    const btn = document.getElementById('startScrapeBtn');
    if (!btn) return;

    btn.addEventListener('click', async function () {
      const source    = document.getElementById('scrapeSource')?.value || 'rumah123';
      const tipe      = document.getElementById('scrapeTipe')?.value   || 'bangunan';
      const maxPages  = parseInt(document.getElementById('scrapeMaxPages')?.value || '2');
      const checked   = [...document.querySelectorAll('.kec-checkbox:checked')].map(c => c.value);

      if (checked.length === 0) {
        showScrapeError('Pilih minimal satu kecamatan.');
        return;
      }

      // Tampilkan disclaimer dan konfirmasi
      const confirmed = confirm(
        '⚠️  DISCLAIMER\n\n' +
        'Scraping situs web pihak ketiga mungkin melanggar Terms of Service (ToS) situs tersebut.\n' +
        'Dengan melanjutkan, Anda menyatakan bertanggung jawab penuh atas penggunaan fitur ini.\n\n' +
        'Lanjutkan scraping dari ' + source + '?'
      );
      if (!confirmed) return;

      btn.disabled = true;
      btn.innerHTML = '<i class="fas fa-spinner fa-spin me-1"></i>Memulai...';
      hideEl('scrapeResult');
      showEl('scrapeProgress');
      setHtml('scrapeProgressBar', '');
      setText('scrapeProgressMsg', 'Mengirim permintaan...');

      try {
        const resp = await fetch('/scraper/scrape', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ source, tipe, kecamatan: checked, max_pages: maxPages }),
        });
        const data = await resp.json();

        if (!resp.ok || !data.success) {
          throw new Error(data.error || 'Gagal memulai scraping');
        }

        _currentJobId = data.job_id;
        startPolling();

      } catch (err) {
        showScrapeError(err.message);
        hideEl('scrapeProgress');
        btn.disabled = false;
        btn.innerHTML = '<i class="fas fa-spider me-1"></i>Mulai Scraping';
      }
    });
  }

  // ─── Polling ──────────────────────────────────────────────────────────────

  function startPolling() {
    if (_pollInterval) clearInterval(_pollInterval);
    _pollInterval = setInterval(pollJobStatus, 2500);
  }

  async function pollJobStatus() {
    if (!_currentJobId) return;
    try {
      const resp = await fetch(`/scraper/scrape_status?job_id=${_currentJobId}`);
      const data = await resp.json();
      if (!data.success || !data.job) return;

      const job = data.job;
      updateProgressUI(job);

      if (['done', 'done_empty', 'error'].includes(job.status)) {
        clearInterval(_pollInterval);
        _pollInterval = null;
        onJobFinished(job);
      }
    } catch (err) {
      console.warn('Poll error:', err);
    }
  }

  function updateProgressUI(job) {
    const pct = job.progress || 0;
    const msg = job.progress_message || '...';
    setText('scrapeProgressMsg', msg);

    const bar = document.getElementById('scrapeProgressBar');
    if (bar) {
      bar.style.width = pct + '%';
      bar.textContent = pct + '%';
      bar.setAttribute('aria-valuenow', pct);
    }
  }

  function onJobFinished(job) {
    const btn = document.getElementById('startScrapeBtn');
    if (btn) {
      btn.disabled = false;
      btn.innerHTML = '<i class="fas fa-spider me-1"></i>Mulai Scraping';
    }
    hideEl('scrapeProgress');

    if (job.status === 'error') {
      showScrapeError(job.error || 'Scraping gagal');
      return;
    }
    if (job.status === 'done_empty') {
      showScrapeWarning('Scraping selesai tapi tidak ada data yang berhasil dikumpulkan. ' +
        'Kemungkinan situs memblokir request atau struktur halaman berubah.');
      return;
    }

    // Sukses
    renderScrapeResult(job);
  }

  function renderScrapeResult(job) {
    showEl('scrapeResult');
    const el = document.getElementById('scrapeResultContent');
    if (!el) return;

    // Preview table
    let previewHtml = '';
    if (job.preview && job.preview.length > 0) {
      const cols = Object.keys(job.preview[0]);
      const headerRow = cols.map(c => `<th class="small">${c}</th>`).join('');
      const bodyRows = job.preview.map(row =>
        '<tr>' + cols.map(c => `<td class="small">${row[c] ?? '–'}</td>`).join('') + '</tr>'
      ).join('');
      previewHtml = `
        <div class="table-responsive mt-3">
          <p class="text-muted small mb-1">Preview 5 baris pertama:</p>
          <table class="table table-sm table-bordered mb-0">
            <thead class="table-dark"><tr>${headerRow}</tr></thead>
            <tbody>${bodyRows}</tbody>
          </table>
        </div>`;
    }

    el.innerHTML = `
      <div class="d-flex flex-wrap gap-2 mb-3">
        <span class="badge bg-success fs-6 px-3 py-2">
          <i class="fas fa-check-circle me-1"></i>${job.total_scraped} data berhasil
        </span>
        <span class="badge bg-info text-dark px-3 py-2">
          <i class="fas fa-map-marker-alt me-1"></i>${(job.kecamatan||[]).join(', ')}
        </span>
        <span class="badge bg-secondary px-3 py-2">
          NJOP terisi: ${job.njop_filled || 0} baris
        </span>
      </div>
      <div class="d-flex gap-2 flex-wrap">
        <a href="/scraper/download/${job.job_id}"
           class="btn btn-success btn-sm">
          <i class="fas fa-download me-1"></i>Download CSV
        </a>
        <button type="button" class="btn btn-primary btn-sm"
                onclick="ingestScrapedCsv('${job.job_id}', '${job.tipe}')">
          <i class="fas fa-upload me-1"></i>Gunakan untuk Training Model
        </button>
      </div>
      ${previewHtml}`;
  }

  function showScrapeError(msg) {
    showEl('scrapeResult');
    setHtml('scrapeResultContent', `
      <div class="alert alert-danger mb-0">
        <i class="fas fa-times-circle me-2"></i><strong>Error:</strong> ${msg}
        <div class="mt-2 small text-muted">
          Kemungkinan penyebab: situs memblokir scraping, koneksi timeout,
          atau struktur halaman situs berubah.
        </div>
      </div>`);
  }

  function showScrapeWarning(msg) {
    showEl('scrapeResult');
    setHtml('scrapeResultContent', `
      <div class="alert alert-warning mb-0">
        <i class="fas fa-exclamation-triangle me-2"></i>${msg}
      </div>`);
  }

  // ─── Ingest hasil scraping ke dataset training ────────────────────────────

  window.ingestScrapedCsv = async function (jobId, tipe) {
    if (!confirm(`Gunakan hasil scraping ini sebagai dataset ${tipe} untuk training model?`)) return;

    try {
      const resp = await fetch('/scraper/ingest_scraped', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ job_id: jobId, tipe }),
      });
      const data = await resp.json();
      if (data.success) {
        alert(`Dataset berhasil diingest!\n${data.message}`);
        // Refresh dataset version selector jika ada
        if (window.predictionManager) {
          window.predictionManager.loadDatasetVersions(tipe);
        }
      } else {
        alert('Gagal ingest: ' + (data.error || 'Unknown error'));
      }
    } catch (err) {
      alert('Error: ' + err.message);
    }
  };

  // ─── NJOP Enrichment Form ─────────────────────────────────────────────────

  function setupEnrichForm() {
    const btn = document.getElementById('enrichNjopBtn');
    if (!btn) return;

    btn.addEventListener('click', async function () {
      const fileEl = document.getElementById('enrichCsvFile');
      const tipe   = document.getElementById('enrichTipe')?.value || 'tanah';
      const resultEl = document.getElementById('enrichResult');

      if (!fileEl?.files[0]) {
        if (resultEl) resultEl.innerHTML = '<div class="alert alert-warning small py-2">Pilih file CSV terlebih dahulu.</div>';
        showEl('enrichResult');
        return;
      }

      btn.disabled = true;
      btn.innerHTML = '<i class="fas fa-spinner fa-spin me-1"></i>Memproses...';
      hideEl('enrichResult');

      try {
        const formData = new FormData();
        formData.append('file', fileEl.files[0]);
        formData.append('tipe', tipe);

        const resp = await fetch('/scraper/enrich_njop', {
          method: 'POST',
          body: formData,
        });
        const data = await resp.json();

        if (!resp.ok || !data.success) throw new Error(data.error || 'Gagal');

        renderEnrichResult(data);

      } catch (err) {
        showEl('enrichResult');
        setHtml('enrichResult', `<div class="alert alert-danger small py-2"><i class="fas fa-times-circle me-1"></i>${err.message}</div>`);
      } finally {
        btn.disabled = false;
        btn.innerHTML = '<i class="fas fa-magic me-1"></i>Isi NJOP Otomatis';
      }
    });
  }

  function renderEnrichResult(data) {
    showEl('enrichResult');
    const el = document.getElementById('enrichResult');
    if (!el) return;

    // Preview table
    let previewHtml = '';
    if (data.preview && data.preview.length > 0) {
      const cols = Object.keys(data.preview[0]);
      const njopCols = cols.filter(c => c.toLowerCase().includes('njop') || c.includes('Kepadatan'));
      const headerRow = cols.map(c => {
        const isNew = njopCols.includes(c);
        return `<th class="small${isNew ? ' table-warning' : ''}">${c}${isNew ? ' ✓' : ''}</th>`;
      }).join('');
      const bodyRows = data.preview.map(row =>
        '<tr>' + cols.map(c => {
          const isNew = njopCols.includes(c);
          return `<td class="small${isNew ? ' fw-bold' : ''}">${row[c] !== undefined ? Number(row[c]).toLocaleString('id-ID') || row[c] : '–'}</td>`;
        }).join('') + '</tr>'
      ).join('');
      previewHtml = `
        <div class="table-responsive mt-2">
          <p class="text-muted small mb-1">Preview (kolom baru ditandai ✓):</p>
          <table class="table table-sm table-bordered mb-0">
            <thead class="table-light"><tr>${headerRow}</tr></thead>
            <tbody>${bodyRows}</tbody>
          </table>
        </div>`;
    }

    el.innerHTML = `
      <div class="border rounded p-3 bg-light">
        <div class="d-flex flex-wrap gap-2 mb-3">
          <span class="badge bg-success px-3 py-2">${data.total_rows} baris</span>
          <span class="badge bg-warning text-dark px-3 py-2">
            <i class="fas fa-map-marker-alt me-1"></i>NJOP terisi: ${data.njop_filled}
          </span>
          <span class="badge bg-info text-dark px-3 py-2">
            Populasi terisi: ${data.pop_filled}
          </span>
        </div>
        <a href="${data.download_url}" class="btn btn-success btn-sm">
          <i class="fas fa-download me-1"></i>Download CSV Hasil Enrich
        </a>
        ${previewHtml}
      </div>`;
  }

  // ─── NJOP Reference Table ─────────────────────────────────────────────────

  function setupNjopReference() {
    const btn = document.getElementById('loadNjopRefBtn');
    if (!btn) return;

    btn.addEventListener('click', async function () {
      if (_njopLoaded) {
        const tableEl = document.getElementById('njopReferenceTable');
        if (tableEl) {
          tableEl.style.display = tableEl.style.display === 'none' ? 'block' : 'none';
        }
        return;
      }

      btn.disabled = true;
      btn.innerHTML = '<i class="fas fa-spinner fa-spin me-1"></i>Memuat...';

      try {
        const resp = await fetch('/scraper/njop_reference');
        const data = await resp.json();
        if (!data.success) throw new Error(data.error);

        renderNjopReference(data.njop_per_kecamatan);
        _njopLoaded = true;
      } catch (err) {
        alert('Gagal memuat referensi NJOP: ' + err.message);
      } finally {
        btn.disabled = false;
        btn.innerHTML = '<i class="fas fa-table me-1"></i>Lihat Referensi NJOP';
      }
    });
  }

  function renderNjopReference(njopData) {
    const container = document.getElementById('njopReferenceTable');
    if (!container) return;

    const rows = Object.entries(njopData)
      .sort((a, b) => a[0].localeCompare(b[0]))
      .map(([kec, info]) => `
        <tr>
          <td>${kec}</td>
          <td class="text-end">${info.formatted}</td>
        </tr>`).join('');

    container.innerHTML = `
      <div class="table-responsive mt-3">
        <table class="table table-sm table-bordered table-hover mb-0">
          <thead class="table-dark">
            <tr><th>Kecamatan</th><th class="text-end">Median NJOP (Rp/m²)</th></tr>
          </thead>
          <tbody>${rows}</tbody>
        </table>
        <div class="text-muted small mt-1">
          Sumber: PERWALI Kota Surabaya. Nilai adalah median dari semua kelas bumi per kecamatan.
        </div>
      </div>`;
    container.style.display = 'block';
  }

})();
