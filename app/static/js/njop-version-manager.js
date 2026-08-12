/**
 * njop-version-manager.js
 * ========================
 * UI untuk mengelola versi data NJOP per tahun PERWALI.
 * Menampilkan:
 *   - Status versi aktif + peringatan kedaluwarsa
 *   - Daftar semua versi tersimpan
 *   - Form upload versi baru
 *   - Tombol aktivasi versi lama
 */

(function () {
  'use strict';

  // ─── Helpers ───────────────────────────────────────────────────────────────

  function fmtTs(ts) {
    if (!ts) return '–';
    const m = String(ts).match(/^(\d{4})(\d{2})(\d{2})_(\d{2})(\d{2})/);
    return m ? `${m[3]}/${m[2]}/${m[1]} ${m[4]}:${m[5]}` : ts;
  }

  function setHtml(id, h) { const e = document.getElementById(id); if (e) e.innerHTML = h; }
  function showEl(id)  { const e = document.getElementById(id); if (e) e.style.display = 'block'; }
  function hideEl(id)  { const e = document.getElementById(id); if (e) e.style.display = 'none'; }

  // ─── Load & render versi NJOP ──────────────────────────────────────────────

  async function loadNjopVersions() {
    const containerEl = document.getElementById('njopVersionList');
    const warningEl   = document.getElementById('njopExpiryWarning');
    const activeEl    = document.getElementById('njopActiveInfo');

    if (!containerEl) return;

    try {
      const resp = await fetch('/scraper/njop_versions');
      const data = await resp.json();
      if (!resp.ok || !data.success) throw new Error(data.error || 'Gagal memuat versi');

      // ── Peringatan kedaluwarsa ─────────────────────────────────────────
      if (data.warning && warningEl) {
        const level = data.warning.level === 'danger' ? 'danger' : 'warning';
        const icon  = level === 'danger' ? 'times-circle' : 'exclamation-triangle';
        warningEl.style.display = 'block';
        warningEl.className = `alert alert-${level} d-flex gap-3 py-2 border-0 rounded-3 mb-3`;
        warningEl.innerHTML = `
          <i class="fas fa-${icon} mt-1 flex-shrink-0"></i>
          <div class="small">${data.warning.message}</div>`;
      } else if (warningEl) {
        warningEl.style.display = 'none';
      }

      // ── Info versi aktif ───────────────────────────────────────────────
      const active = (data.versions || []).find(v => v.is_active);
      if (active && activeEl) {
        const expiredBadge = active.is_expired
          ? `<span class="badge bg-danger ms-2">Kedaluwarsa</span>`
          : active.years_since >= 2
            ? `<span class="badge bg-warning text-dark ms-2">Akan kedaluwarsa</span>`
            : `<span class="badge bg-success ms-2">Aktif</span>`;
        activeEl.innerHTML = `
          <div class="d-flex align-items-center gap-2 flex-wrap">
            <i class="fas fa-check-circle text-success"></i>
            <span class="fw-semibold small">${active.label}</span>
            ${expiredBadge}
            <span class="text-muted small ms-auto">
              Diupload: ${fmtTs(active.uploaded_at)}
              &nbsp;·&nbsp; Berlaku s/d: ${active.expires_year}
            </span>
          </div>`;
      }

      // ── Tabel daftar versi ─────────────────────────────────────────────
      if (!data.versions || data.versions.length === 0) {
        containerEl.innerHTML = `<p class="text-muted small mb-0">Belum ada versi tersimpan.</p>`;
        return;
      }

      const rows = data.versions.map(v => {
        const activeBadge = v.is_active
          ? `<span class="badge bg-success">Aktif</span>`
          : `<span class="badge bg-light text-dark border">Tidak Aktif</span>`;
        const expiredBadge = v.is_expired
          ? `<span class="badge bg-danger ms-1">Kedaluwarsa ${v.expires_year}</span>`
          : v.years_since >= 2
            ? `<span class="badge bg-warning text-dark ms-1">Perlu diperbarui ${v.expires_year}</span>`
            : `<span class="badge bg-light text-muted border ms-1">Berlaku s/d ${v.expires_year}</span>`;

        const activateBtn = v.is_active ? '' : `
          <button class="btn btn-outline-primary btn-sm"
                  onclick="NjopVersionManager.activate('${v.filename}')">
            <i class="fas fa-check me-1"></i>Aktifkan
          </button>`;

        return `
          <tr>
            <td class="small fw-semibold">${v.label}</td>
            <td class="small text-center">${v.perwali_year}</td>
            <td class="small text-center">${fmtTs(v.uploaded_at)}</td>
            <td class="small">${v.note || '–'}</td>
            <td>${activeBadge}${expiredBadge}</td>
            <td>${activateBtn}</td>
          </tr>`;
      }).join('');

      containerEl.innerHTML = `
        <div class="table-responsive">
          <table class="table table-sm table-bordered align-middle mb-0">
            <thead class="table-dark">
              <tr>
                <th>Label / PERWALI</th>
                <th class="text-center">Tahun</th>
                <th class="text-center">Diupload</th>
                <th>Catatan</th>
                <th>Status</th>
                <th></th>
              </tr>
            </thead>
            <tbody>${rows}</tbody>
          </table>
        </div>`;

    } catch (err) {
      if (containerEl) containerEl.innerHTML = `<p class="text-danger small">${err.message}</p>`;
    }
  }

  // ─── Aktivasi versi ────────────────────────────────────────────────────────

  async function activateVersion(filename) {
    if (!confirm('Aktifkan versi NJOP ini? Semua enrich NJOP setelah ini akan menggunakan versi tersebut.')) return;

    const resultEl = document.getElementById('njopVersionActionResult');
    try {
      if (resultEl) { resultEl.className = 'mt-2 alert alert-info small'; resultEl.textContent = 'Mengaktifkan...'; showEl('njopVersionActionResult'); }

      const resp = await fetch('/scraper/njop_activate_version', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ filename }),
      });
      const data = await resp.json();
      if (!resp.ok || !data.success) throw new Error(data.error || 'Gagal');

      if (resultEl) { resultEl.className = 'mt-2 alert alert-success small'; resultEl.textContent = data.message; }
      loadNjopVersions();    // refresh tabel
      // Reload tabel referensi NJOP jika sudah terbuka
      if (window._njopRefLoaded) { window._njopRefLoaded = false; }
    } catch (err) {
      if (resultEl) { resultEl.className = 'mt-2 alert alert-danger small'; resultEl.textContent = 'Error: ' + err.message; }
    }
  }

  // ─── Upload versi baru ─────────────────────────────────────────────────────

  function setupUploadForm() {
    const btn = document.getElementById('njopUploadVersionBtn');
    if (!btn) return;

    btn.addEventListener('click', async function () {
      const fileEl  = document.getElementById('njopVersionFile');
      const yearEl  = document.getElementById('njopVersionYear');
      const labelEl = document.getElementById('njopVersionLabel');
      const noteEl  = document.getElementById('njopVersionNote');
      const resultEl = document.getElementById('njopVersionActionResult');

      if (!fileEl?.files[0]) {
        showResult(resultEl, 'warning', 'Pilih file JSON terlebih dahulu.');
        return;
      }
      const year = parseInt(yearEl?.value || '0');
      if (!year || year < 2000 || year > 2100) {
        showResult(resultEl, 'warning', 'Masukkan tahun PERWALI yang valid (contoh: 2024).');
        return;
      }

      btn.disabled = true;
      btn.innerHTML = '<i class="fas fa-spinner fa-spin me-1"></i>Mengupload...';
      showResult(resultEl, 'info', 'Memvalidasi dan mengupload...');

      try {
        const fd = new FormData();
        fd.append('file',          fileEl.files[0]);
        fd.append('perwali_year',  year);
        fd.append('label',         labelEl?.value || `PERWALI Tahun ${year}`);
        fd.append('note',          noteEl?.value || '');

        const resp = await fetch('/scraper/njop_upload_version', { method: 'POST', body: fd });
        const data = await resp.json();
        if (!resp.ok || !data.success) throw new Error(data.error || 'Gagal');

        showResult(resultEl, 'success', data.message);
        // Reset form
        fileEl.value  = '';
        yearEl.value  = '';
        labelEl.value = '';
        if (noteEl) noteEl.value = '';
        loadNjopVersions();

      } catch (err) {
        showResult(resultEl, 'danger', 'Error: ' + err.message);
      } finally {
        btn.disabled = false;
        btn.innerHTML = '<i class="fas fa-upload me-1"></i>Upload & Aktifkan';
      }
    });
  }

  function showResult(el, level, msg) {
    if (!el) return;
    el.className = `mt-2 alert alert-${level} small py-2`;
    el.innerHTML = msg;
    el.style.display = 'block';
  }

  // ─── Init ──────────────────────────────────────────────────────────────────

  document.addEventListener('DOMContentLoaded', function () {
    setupUploadForm();

    // Load versi saat accordion step2 dibuka
    const step2 = document.getElementById('step2Validate');
    if (step2) {
      step2.addEventListener('show.bs.collapse', function () {
        loadNjopVersions();
      });
    }
  });

  // Expose untuk onclick di tabel
  window.NjopVersionManager = { load: loadNjopVersions, activate: activateVersion };

})();
