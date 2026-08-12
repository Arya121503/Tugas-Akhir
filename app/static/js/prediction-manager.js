/**
 * Prediction Feature JavaScript Handler
 * Handles land prediction, building prediction, and model update forms
 */

class PredictionManager {
    constructor() {
        this.initializeForms();
        this.loadModelStatus();
        this.checkBackendStatus();
        this.initializeDatasetVersioning();
    }

    initializeDatasetVersioning() {
        // Optional UI; only runs if elements exist.
        const setTanahBtn = document.getElementById('setActiveTanahDatasetBtn');
        if (setTanahBtn) {
            setTanahBtn.addEventListener('click', () => this.setActiveDataset('tanah'));
        }

        const setBangunanBtn = document.getElementById('setActiveBangunanDatasetBtn');
        if (setBangunanBtn) {
            setBangunanBtn.addEventListener('click', () => this.setActiveDataset('bangunan'));
        }

        const retrainBtn = document.getElementById('retrainModelsBtn');
        if (retrainBtn) {
            retrainBtn.addEventListener('click', () => this.retrainFromActiveDatasets());
        }

        // Load dataset versions asynchronously in parallel without blocking listeners
        this.loadDatasetVersions('tanah');
        this.loadDatasetVersions('bangunan');
    }

    async loadDatasetVersions(type) {
        const selectEl = document.getElementById(`${type}DatasetVersionSelect`);
        const statusEl = document.getElementById(`${type}DatasetVersionsStatus`);
        if (!selectEl) return;

        try {
            if (statusEl) statusEl.textContent = 'Memuat daftar versi...';
            const resp = await fetch(`/prediction/dataset_versions?type=${encodeURIComponent(type)}`);
            const data = await resp.json();
            if (!resp.ok || !data.success) {
                throw new Error(data.error || 'Gagal memuat versi dataset');
            }

            const versions = data.versions || [];
            const activeVersion = data.active && data.active.selected_version ? data.active.selected_version : '';
            selectEl.innerHTML = '';
            const placeholder = document.createElement('option');
            placeholder.value = '';
            placeholder.textContent = versions.length ? 'Pilih versi dataset...' : 'Belum ada versi dataset';
            selectEl.appendChild(placeholder);

            for (const item of versions) {
                const opt = document.createElement('option');
                opt.value = item.filename;
                const ts = item.metadata && item.metadata.timestamp ? item.metadata.timestamp : '';
                opt.textContent = ts ? `${item.filename} (${ts})` : item.filename;
                selectEl.appendChild(opt);
            }

            if (activeVersion) {
                // Preselect active version if it exists in options.
                selectEl.value = activeVersion;
            }

            if (statusEl) {
                statusEl.textContent = activeVersion
                    ? `Versi tersedia: ${versions.length}. Aktif: ${activeVersion}`
                    : `Versi tersedia: ${versions.length}. Aktif: (belum diset)`;
            }
        } catch (e) {
            if (statusEl) statusEl.textContent = `Error: ${e.message}`;
        }
    }

    async setActiveDataset(type) {
        const selectEl = document.getElementById(`${type}DatasetVersionSelect`);
        const resultEl = document.getElementById('datasetVersionActionResult');
        if (!selectEl) return;

        const version = selectEl.value;
        if (!version) {
            if (resultEl) resultEl.textContent = 'Pilih versi dataset terlebih dulu.';
            return;
        }

        try {
            if (resultEl) resultEl.textContent = `Mengaktifkan dataset ${type}...`;
            const resp = await fetch('/prediction/set_active_dataset', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ type, version })
            });
            const data = await resp.json();
            if (!resp.ok || !data.success) {
                throw new Error(data.error || 'Gagal mengaktifkan dataset');
            }
            if (resultEl) resultEl.textContent = `Dataset ${type} aktif: ${version}`;
            // Refresh versions so UI reflects new active pointer.
            setTimeout(() => this.loadDatasetVersions(type), 300);
        } catch (e) {
            if (resultEl) resultEl.textContent = `Error: ${e.message}`;
        }
    }

    async retrainFromActiveDatasets() {
        const resultEl = document.getElementById('datasetVersionActionResult');
        const btn = document.getElementById('retrainModelsBtn');
        const originalText = btn ? btn.innerHTML : '<i class="fas fa-redo me-2"></i>Training Ulang dari Dataset Aktif';

        this.showConfirmModal({
            title: 'Konfirmasi Training Ulang Model',
            message: 'Apakah Anda yakin ingin melatih ulang model menggunakan dataset yang aktif saat ini? Proses ini memerlukan waktu beberapa menit dan performa model yang baru akan dihitung kembali secara menyeluruh.',
            iconClass: 'fas fa-sync-alt',
            iconColorClass: 'text-primary',
            iconBgColor: 'rgba(13, 110, 253, 0.15)',
            confirmBtnText: 'Ya, Mulai Training',
            confirmBtnClass: 'btn-primary',
            onConfirm: () => {
                this.executeRetrainFromActiveDatasets(resultEl, btn, originalText);
            }
        });
    }

    _showRetrainResult(resultEl, type, msg) {
        // Pastikan Step 4 accordion terbuka agar result terlihat
        const step4Panel = document.getElementById('step4Version');
        if (step4Panel && !step4Panel.classList.contains('show')) {
            const step4Btn = document.querySelector('[data-bs-target="#step4Version"]');
            if (step4Btn) step4Btn.click();
        }

        // Re-query resultEl setiap saat — accordion mungkin belum ter-render saat pertama kali
        const el = resultEl || document.getElementById('datasetVersionActionResult');
        if (el) {
            el.className = `mt-2 alert alert-${type}`;
            el.textContent = msg;
            el.style.display = 'block';
            el.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
        } else {
            // Fallback: tampilkan di toast/alert browser jika elemen tidak ditemukan
            if (type === 'danger') {
                console.error('[Training]', msg);
            } else {
                console.log('[Training]', msg);
            }
        }
    }

    async executeRetrainFromActiveDatasets(resultEl, btn, originalText) {
        // Re-query elemen supaya tidak stale setelah modal animation
        const resultElement = document.getElementById('datasetVersionActionResult') || resultEl;
        const btnElement = document.getElementById('retrainModelsBtn') || btn;

        try {
            if (btnElement) {
                btnElement.disabled = true;
                btnElement.innerHTML = '<i class="fas fa-spinner fa-spin me-2"></i>Training ulang...';
            }

            this._showRetrainResult(resultElement, 'info',
                'Memulai training dari dataset aktif (latest.csv)... Proses ini membutuhkan beberapa menit.');

            let data;
            try {
                const resp = await fetch('/prediction/train_models_from_active', { method: 'POST' });
                // Cek content-type sebelum parse JSON
                const contentType = resp.headers.get('content-type') || '';
                if (!contentType.includes('application/json')) {
                    const text = await resp.text();
                    throw new Error(`Server mengembalikan respons bukan JSON (${resp.status}). Mungkin perlu login ulang.`);
                }
                data = await resp.json();
                if (!resp.ok || !data.success) {
                    throw new Error(data.error || 'Training gagal');
                }
            } catch (fetchErr) {
                throw fetchErr;
            }

            let msg = data.message || 'Training selesai.';
            if (data.models_trained && data.models_trained.length > 0) {
                const details = data.models_trained.map(m => {
                    const r2 = m.performance && m.performance.test_r2 !== undefined
                        ? ` (R²: ${m.performance.test_r2.toFixed(4)})`
                        : '';
                    return `${m.model_type}${r2}`;
                }).join(', ');
                msg += ` Model: ${details}.`;
            }
            if (data.errors && data.errors.length > 0) {
                msg += ` Peringatan: ${data.errors.join('; ')}`;
            }

            this._showRetrainResult(resultElement, 'success', msg);

            // Refresh model status cards
            setTimeout(() => this.loadModelStatus(), 500);
            // Refresh model monitoring data jika sudah pernah dibuka
            if (window.ModelMonitoring) {
                setTimeout(() => window.ModelMonitoring.load(), 800);
            }
        } catch (e) {
            this._showRetrainResult(resultElement, 'danger', `Error: ${e.message}`);
        } finally {
            const b = document.getElementById('retrainModelsBtn') || btnElement;
            if (b) {
                b.disabled = false;
                b.innerHTML = originalText;
            }
        }
    }

    showConfirmModal({ title, message, iconClass, iconColorClass, iconBgColor, confirmBtnText, confirmBtnClass, onConfirm }) {
        // Fallback to standard confirm if bootstrap or bootstrap.Modal is not defined
        if (typeof bootstrap === 'undefined' || !bootstrap.Modal) {
            console.warn('Bootstrap or bootstrap.Modal is not defined. Falling back to standard confirm.');
            const textMessage = message.replace(/<\/?[^>]+(>|$)/g, ""); // strip html tags
            if (confirm(`${title}\n\n${textMessage}`)) {
                onConfirm();
            }
            return;
        }

        // Ensure styles are injected
        if (!document.getElementById('prediction-confirm-modal-styles')) {
            const style = document.createElement('style');
            style.id = 'prediction-confirm-modal-styles';
            style.textContent = `
                @keyframes modalPulse {
                    0%, 100% { transform: scale(1); }
                    50% { transform: scale(1.05); }
                }
                .modal-pulse-icon {
                    animation: modalPulse 2s infinite ease-in-out;
                }
                .prediction-confirm-btn:hover {
                    transform: translateY(-2px);
                    box-shadow: 0 4px 12px rgba(0,0,0,0.15);
                }
                .prediction-cancel-btn:hover {
                    background-color: #e9ecef !important;
                }
            `;
            document.head.appendChild(style);
        }

        // Remove existing modal if any
        const oldModal = document.getElementById('predictionConfirmModal');
        if (oldModal) {
            oldModal.remove();
        }

        // Create modal HTML
        const modalHtml = `
        <div class="modal fade" id="predictionConfirmModal" tabindex="-1" aria-hidden="true" style="backdrop-filter: blur(4px);">
            <div class="modal-dialog modal-dialog-centered">
                <div class="modal-content border-0 shadow-lg" style="border-radius: 16px; background: rgba(255, 255, 255, 0.98);">
                    <div class="modal-header border-0 pb-0 pt-4 px-4 d-flex justify-content-between align-items-center">
                        <h5 class="modal-title fw-bold text-dark d-flex align-items-center mb-0">
                            <i class="${iconClass} ${iconColorClass} me-2" style="font-size: 1.25rem;"></i>
                            <span>${title}</span>
                        </h5>
                        <button type="button" class="btn-close" data-bs-dismiss="modal" aria-label="Close" style="font-size: 0.8rem;"></button>
                    </div>
                    <div class="modal-body py-4 px-4">
                        <div class="d-flex align-items-start">
                            <div class="me-3">
                                <div class="rounded-circle d-flex align-items-center justify-content-center modal-pulse-icon" style="width: 48px; height: 48px; min-width: 48px; background-color: ${iconBgColor};">
                                    <i class="${iconClass} ${iconColorClass} fs-4"></i>
                                </div>
                            </div>
                            <div>
                                <p class="text-secondary mb-0" style="font-size: 0.95rem; line-height: 1.6; font-weight: 400;">${message}</p>
                            </div>
                        </div>
                    </div>
                    <div class="modal-footer border-0 pt-0 pb-4 px-4 d-flex justify-content-end gap-2">
                        <button type="button" class="btn btn-light px-4 py-2 prediction-cancel-btn" data-bs-dismiss="modal" style="border-radius: 10px; font-weight: 500; font-size: 0.9rem; background-color: #f8f9fa; border: 1px solid #e9ecef; transition: all 0.2s;">Batal</button>
                        <button type="button" id="predictionConfirmModalSubmit" class="btn ${confirmBtnClass} px-4 py-2 prediction-confirm-btn" style="border-radius: 10px; font-weight: 600; font-size: 0.9rem; transition: all 0.2s;">${confirmBtnText}</button>
                    </div>
                </div>
            </div>
        </div>
        `;

        // Inject modal into body
        document.body.insertAdjacentHTML('beforeend', modalHtml);

        // Get modal element
        const modalEl = document.getElementById('predictionConfirmModal');
        const bsModal = new bootstrap.Modal(modalEl);

        // Add event listener for submit button
        const confirmBtn = document.getElementById('predictionConfirmModalSubmit');
        confirmBtn.addEventListener('click', () => {
            bsModal.hide();
            // Wait for modal animation to finish before running action
            setTimeout(() => {
                onConfirm();
                modalEl.remove();
            }, 350);
        });

        // Clean up modal element from DOM when it is hidden without action
        modalEl.addEventListener('hidden.bs.modal', () => {
            setTimeout(() => {
                modalEl.remove();
            }, 500);
        });

        // Show modal
        bsModal.show();
    }

    async checkBackendStatus() {
        try {
            const response = await fetch('/prediction/get_prediction_stats');
            if (!response.ok) {
                console.warn('Backend prediction service may not be available');
            }
        } catch (error) {
            console.warn('Cannot connect to prediction backend:', error);
        }
    }

    initializeForms() {
        // Land prediction form handler
        const landForm = document.getElementById('landPredictionForm');
        if (landForm) {
            landForm.addEventListener('submit', (e) => this.handleLandPrediction(e));
        }

        // Building prediction form handler
        const buildingForm = document.getElementById('buildingPredictionForm');
        if (buildingForm) {
            buildingForm.addEventListener('submit', (e) => this.handleBuildingPrediction(e));
        }

        // Model update form handler
        const updateForm = document.getElementById('modelUpdateForm');
        if (updateForm) {
            updateForm.addEventListener('submit', (e) => this.handleModelUpdate(e));
        }
    }

    async handleLandPrediction(event) {
        event.preventDefault();
        
        const form = event.target;
        const resultDiv = document.getElementById('landPredictionResult');
        const submitBtn = form.querySelector('button[type="submit"]');
        
        try {
            // Show loading state
            this.showLoadingState(resultDiv, submitBtn);
            
            // Collect form data
            const formData = new FormData(form);
            
            // Validate required fields
            if (!this.validateLandForm(formData)) {
                throw new Error('Mohon lengkapi semua field yang diperlukan');
            }
            
            // Make API request with timeout
            const controller = new AbortController();
            const timeoutId = setTimeout(() => controller.abort(), 30000); // 30 second timeout
            
            const response = await fetch('/prediction/predict_land_price', {
                method: 'POST',
                body: formData,
                signal: controller.signal
            });
            
            clearTimeout(timeoutId);
            
            // Check if response is ok
            if (!response.ok) {
                throw new Error(`HTTP Error: ${response.status} - ${response.statusText}`);
            }
            
            const data = await response.json();
            
            if (data.success) {
                this.showSuccessResult(resultDiv, data.prediction, 'Tanah');
                // Update the specific result value element
                const valueElement = document.getElementById('landPredictionValue');
                if (valueElement) {
                    valueElement.textContent = data.prediction;
                }
            } else {
                throw new Error(data.error || 'Gagal melakukan prediksi');
            }
            
        } catch (error) {
            console.error('Land prediction error:', error);
            
            let errorMessage = 'Terjadi kesalahan saat melakukan prediksi';
            
            if (error.name === 'AbortError') {
                errorMessage = 'Request timeout - Coba lagi dalam beberapa saat';
            } else if (error.message.includes('HTTP Error')) {
                errorMessage = 'Server error - Periksa koneksi dan coba lagi';
            } else if (error.message.includes('Failed to fetch')) {
                errorMessage = 'Tidak dapat terhubung ke server - Periksa koneksi internet';
            } else if (error.message) {
                errorMessage = error.message;
            }
            
            this.showErrorResult(resultDiv, errorMessage);
        } finally {
            // Always reset button state
            this.resetButtonState(submitBtn);
        }
    }

    async handleBuildingPrediction(event) {
        event.preventDefault();
        
        const form = event.target;
        const resultDiv = document.getElementById('buildingPredictionResult');
        const submitBtn = form.querySelector('button[type="submit"]');
        
        try {
            // Show loading state
            this.showLoadingState(resultDiv, submitBtn);
            
            // Collect form data
            const formData = new FormData(form);
            
            // Validate required fields
            if (!this.validateBuildingForm(formData)) {
                throw new Error('Mohon lengkapi semua field yang diperlukan');
            }
            
            // Make API request with timeout
            const controller = new AbortController();
            const timeoutId = setTimeout(() => controller.abort(), 30000); // 30 second timeout
            
            const response = await fetch('/prediction/predict_building_price', {
                method: 'POST',
                body: formData,
                signal: controller.signal
            });
            
            clearTimeout(timeoutId);
            
            // Check if response is ok
            if (!response.ok) {
                throw new Error(`HTTP Error: ${response.status} - ${response.statusText}`);
            }
            
            const data = await response.json();
            
            if (data.success) {
                this.showSuccessResult(resultDiv, data.prediction, 'Bangunan');
                // Update the specific result value element
                const valueElement = document.getElementById('buildingPredictionValue');
                if (valueElement) {
                    valueElement.textContent = data.prediction;
                }
            } else {
                throw new Error(data.error || 'Gagal melakukan prediksi');
            }
            
        } catch (error) {
            console.error('Building prediction error:', error);
            
            let errorMessage = 'Terjadi kesalahan saat melakukan prediksi';
            
            if (error.name === 'AbortError') {
                errorMessage = 'Request timeout - Coba lagi dalam beberapa saat';
            } else if (error.message.includes('HTTP Error')) {
                errorMessage = 'Server error - Periksa koneksi dan coba lagi';
            } else if (error.message.includes('Failed to fetch')) {
                errorMessage = 'Tidak dapat terhubung ke server - Periksa koneksi internet';
            } else if (error.message) {
                errorMessage = error.message;
            }
            
            this.showErrorResult(resultDiv, errorMessage);
        } finally {
            // Always reset button state
            this.resetButtonState(submitBtn);
        }
    }

    async handleModelUpdate(event) {
        event.preventDefault();
        
        const form = event.target;
        const progressDiv = document.getElementById('updateProgress');
        const resultDiv = document.getElementById('updateResult');
        const submitBtn = form.querySelector('button[type="submit"]');
        
        // Check if at least one file is selected — ambil dari form step3
        const tanahInput    = document.getElementById('tanah_file');
        const bangunanInput = document.getElementById('bangunan_file');
        const tanahFile    = tanahInput    ? tanahInput.files[0]    : null;
        const bangunanFile = bangunanInput ? bangunanInput.files[0] : null;
        
        if (!tanahFile && !bangunanFile) {
            this.showUpdateError(progressDiv, resultDiv, 'Mohon pilih minimal satu file untuk diupload');
            return;
        }

        // Determine which models are being updated to provide a more specific message
        let updatedModelsText = [];
        if (tanahFile) updatedModelsText.push('Model Tanah');
        if (bangunanFile) updatedModelsText.push('Model Bangunan');
        const modelsString = updatedModelsText.join(' & ');

        this.showConfirmModal({
            title: 'Konfirmasi Upload & Training Model',
            message: `Anda akan mengunggah data baru untuk <strong>${modelsString}</strong> dan memulai proses training. Proses ini membutuhkan beberapa menit. Lanjutkan?`,
            iconClass: 'fas fa-rocket',
            iconColorClass: 'text-primary',
            iconBgColor: 'rgba(13, 110, 253, 0.12)',
            confirmBtnText: 'Ya, Upload & Latih',
            confirmBtnClass: 'btn-primary',
            onConfirm: () => {
                this.executeModelUpdate(form, progressDiv, resultDiv, submitBtn);
            }
        });
    }

    async executeModelUpdate(form, progressDiv, resultDiv, submitBtn) {
        try {
            // Show progress
            this.showUpdateProgress(progressDiv, resultDiv);
            submitBtn.disabled = true;
            
            // Prepare form data
            const formData = new FormData(form);
            
            // Make API request
            const response = await fetch('/prediction/update_prediction_models', {
                method: 'POST',
                body: formData
            });
            
            const data = await response.json();
            
            if (data.success || (data.tanah && !data.tanah.error) || (data.bangunan && !data.bangunan.error)) {
                this.showUpdateSuccess(progressDiv, resultDiv, data);
                // Refresh model status
                setTimeout(() => this.loadModelStatus(), 1000);
                // Refresh dataset versions so the training dropdown reflects the newly uploaded data.
                setTimeout(() => {
                    this.loadDatasetVersions('tanah');
                    this.loadDatasetVersions('bangunan');
                }, 1000);
            } else {
                throw new Error('Gagal memperbarui model');
            }
            
        } catch (error) {
            this.showUpdateError(progressDiv, resultDiv, error.message);
        } finally {
            submitBtn.disabled = false;
        }
    }

    validateLandForm(formData) {
        const required = ['kecamatan', 'njop', 'sertifikat', 'luas_tanah', 'jenis_zona', 'aksesibilitas', 'tingkat_keamanan', 'kepadatan_penduduk'];
        
        console.log('Validating land form with data:', Object.fromEntries(formData.entries()));
        
        for (const field of required) {
            const value = formData.get(field);
            console.log(`Field ${field}:`, value);
            
            if (!value || value.trim() === '') {
                console.error(`Field ${field} is empty or missing`);
                return false;
            }
            
            // Additional validation for numeric fields
            if (['njop', 'luas_tanah', 'kepadatan_penduduk'].includes(field)) {
                const numValue = parseFloat(value);
                if (isNaN(numValue) || numValue <= 0) {
                    console.error(`Field ${field} has invalid numeric value:`, value);
                    return false;
                }
            }
        }
        
        console.log('Land form validation passed');
        return true;
    }

    validateBuildingForm(formData) {
        // Field yang diperlukan untuk prediksi bangunan (tidak termasuk tingkat_keamanan dan kepadatan_penduduk)
        const required = ['kecamatan', 'njop', 'sertifikat', 'luas_tanah', 'luas_bangunan', 'jumlah_lantai', 'jenis_zona', 'aksesibilitas'];
        
        for (const field of required) {
            const value = formData.get(field);
            if (!value || value.trim() === '') {
                console.log(`Field ${field} is empty or missing`);
                return false;
            }
            // Additional validation for numeric fields
            if (['njop', 'luas_tanah', 'luas_bangunan'].includes(field)) {
                const numValue = parseFloat(value);
                if (isNaN(numValue) || numValue <= 0) {
                    console.log(`Field ${field} has invalid numeric value: ${value}`);
                    return false;
                }
            }
            // Special validation for jumlah_lantai
            if (field === 'jumlah_lantai') {
                const numValue = parseInt(value);
                if (isNaN(numValue) || numValue < 1 || numValue > 10) {
                    console.log(`Field ${field} has invalid value: ${value}`);
                    return false;
                }
            }
        }
        return true;
    }

    showLoadingState(resultDiv, submitBtn) {
        resultDiv.style.display = 'block';
        resultDiv.innerHTML = `
            <div class="alert alert-info">
                <h5><i class="fas fa-spinner fa-spin me-2"></i>Memproses Prediksi</h5>
                <p class="mb-0">Mohon tunggu, sedang menghitung prediksi harga...</p>
            </div>
        `;
        
        if (submitBtn) {
            submitBtn.disabled = true;
            // Store original text to restore later if not already stored
            if (!submitBtn.dataset.originalText) {
                submitBtn.dataset.originalText = submitBtn.innerHTML;
            }
            submitBtn.innerHTML = '<i class="fas fa-spinner fa-spin me-2"></i>Memproses...';
        }
    }

    showSuccessResult(resultDiv, prediction, type) {
        resultDiv.style.display = 'block';
        resultDiv.innerHTML = `
            <div class="alert alert-success">
                <h5><i class="fas fa-chart-line me-2"></i>Hasil Prediksi ${type}</h5>
                <p class="mb-0">Estimasi harga sewa per bulan: <strong>${prediction}</strong></p>
            </div>
        `;
    }

    showErrorResult(resultDiv, message) {
        resultDiv.style.display = 'block';
        resultDiv.innerHTML = `
            <div class="alert alert-danger">
                <h5><i class="fas fa-exclamation-triangle me-2"></i>Error</h5>
                <p class="mb-0">${message}</p>
            </div>
        `;
    }

    resetButtonState(submitBtn) {
        if (submitBtn) {
            submitBtn.disabled = false;
            
            // Restore original text if available
            if (submitBtn.dataset.originalText) {
                submitBtn.innerHTML = submitBtn.dataset.originalText;
            } else {
                // Fallback to default texts
                if (submitBtn.closest('#landPredictionForm')) {
                    submitBtn.innerHTML = '<i class="fas fa-calculator me-2"></i>Prediksi Harga Sewa Tanah';
                } else if (submitBtn.closest('#buildingPredictionForm')) {
                    submitBtn.innerHTML = '<i class="fas fa-calculator me-2"></i>Prediksi Harga Sewa Bangunan';
                }
            }
        }
    }

    showUpdateProgress(progressDiv, resultDiv) {
        progressDiv.style.display = 'block';
        // Reset dan sembunyikan result dari run sebelumnya
        resultDiv.style.display = 'none';
        resultDiv.className = 'mt-4';
        const content = document.getElementById('updateResultContent');
        if (content) content.innerHTML = '';
    }

    showUpdateSuccess(progressDiv, resultDiv, data) {
        progressDiv.style.display = 'none';
        resultDiv.style.display = 'block';
        resultDiv.className = 'mt-4 alert alert-success border-0 rounded-3';

        let content = `
            <div class="d-flex align-items-center gap-2 mb-2">
              <i class="fas fa-check-circle text-success"></i>
              <span class="fw-bold">Upload &amp; Training Berhasil</span>
            </div>`;

        if (data.tanah && !data.tanah.error) {
            content += `<div class="small mb-1"><i class="fas fa-map text-success me-1"></i><strong>Tanah:</strong> ${data.tanah.message || 'Berhasil diunggah'}</div>`;
        }
        if (data.bangunan && !data.bangunan.error) {
            content += `<div class="small mb-1"><i class="fas fa-building text-primary me-1"></i><strong>Bangunan:</strong> ${data.bangunan.message || 'Berhasil diunggah'}</div>`;
        }
        if (data.airflow) {
            content += `<div class="small text-muted mt-1"><i class="fas fa-stream me-1"></i>Airflow: ${data.airflow.success ? 'Triggered' : 'Trigger gagal — ' + (data.airflow.error || '')}</div>`;
        }

        const el = document.getElementById('updateResultContent');
        if (el) el.innerHTML = content;
    }

    showUpdateError(progressDiv, resultDiv, message) {
        progressDiv.style.display = 'none';
        resultDiv.style.display = 'block';
        resultDiv.className = 'mt-4 alert alert-danger border-0 rounded-3';

        const el = document.getElementById('updateResultContent');
        if (el) el.innerHTML = `
            <div class="d-flex align-items-center gap-2 mb-1">
              <i class="fas fa-times-circle text-danger"></i>
              <span class="fw-bold">Gagal</span>
            </div>
            <div class="small">${message}</div>`;
    }

    async loadModelStatus() {
        try {
            const response = await fetch('/prediction/get_prediction_stats');
            const data = await response.json();
            
            if (data.success && data.stats) {
                this.updateModelStatusDisplay(data.stats);
            }
        } catch (error) {
            console.error('Failed to load model status:', error);
            this.showModelStatusError();
        }
    }

    updateModelStatusDisplay(stats) {
        // Update tanah model status
        const tanahStatus = document.getElementById('tanahModelStatus');
        if (tanahStatus) {
            if (stats.tanah && stats.tanah.available) {
                const ts = this.formatTimestamp(stats.tanah.last_updated);
                tanahStatus.className = 'border rounded-3 px-3 py-2';
                tanahStatus.style.background = '#f0fdf4';
                tanahStatus.style.borderColor = '#86efac !important';
                tanahStatus.innerHTML = `
                    <div class="d-flex align-items-center gap-2">
                      <i class="fas fa-check-circle text-success" style="font-size:.8rem;"></i>
                      <span class="small fw-semibold text-success">Model Tanah Tersedia</span>
                      <span class="text-muted small ms-auto">${ts}</span>
                    </div>`;
            } else {
                const info = stats.tanah && stats.tanah.dataset_uploaded_at
                    ? `Dataset diupload ${this.formatTimestamp(stats.tanah.dataset_uploaded_at)} — klik <strong>Training Ulang dari Dataset Aktif</strong> untuk melatih model`
                    : 'Belum ada data — upload CSV di Step 3 terlebih dahulu';
                tanahStatus.className = 'border rounded-3 px-3 py-2';
                tanahStatus.style.background = '#fffbeb';
                tanahStatus.innerHTML = `
                    <div class="d-flex align-items-center gap-2">
                      <i class="fas fa-exclamation-triangle text-warning" style="font-size:.8rem;"></i>
                      <span class="small fw-semibold text-warning">Model Tanah Terbaru Belum Tersedia</span>
                    </div>
                    <div class="small text-muted mt-1" style="font-size:.72rem;">${info}</div>`;
            }
        }

        // Update bangunan model status
        const bangunanStatus = document.getElementById('bangunanModelStatus');
        if (bangunanStatus) {
            if (stats.bangunan && stats.bangunan.available) {
                const ts = this.formatTimestamp(stats.bangunan.last_updated);
                bangunanStatus.className = 'border rounded-3 px-3 py-2';
                bangunanStatus.style.background = '#eff6ff';
                bangunanStatus.innerHTML = `
                    <div class="d-flex align-items-center gap-2">
                      <i class="fas fa-check-circle text-primary" style="font-size:.8rem;"></i>
                      <span class="small fw-semibold text-primary">Model Bangunan Tersedia</span>
                      <span class="text-muted small ms-auto">${ts}</span>
                    </div>`;
            } else {
                const info = stats.bangunan && stats.bangunan.dataset_uploaded_at
                    ? `Dataset diupload ${this.formatTimestamp(stats.bangunan.dataset_uploaded_at)} — klik <strong>Training Ulang dari Dataset Aktif</strong> untuk melatih model`
                    : 'Belum ada data — upload CSV di Step 3 terlebih dahulu';
                bangunanStatus.className = 'border rounded-3 px-3 py-2';
                bangunanStatus.style.background = '#fffbeb';
                bangunanStatus.innerHTML = `
                    <div class="d-flex align-items-center gap-2">
                      <i class="fas fa-exclamation-triangle text-warning" style="font-size:.8rem;"></i>
                      <span class="small fw-semibold text-warning">Model Bangunan Terbaru Belum Tersedia</span>
                    </div>
                    <div class="small text-muted mt-1" style="font-size:.72rem;">${info}</div>`;
            }
        }
    }

    showModelStatusError() {
        const errHtml = `
            <div class="d-flex align-items-center gap-2">
              <i class="fas fa-times-circle text-danger" style="font-size:.8rem;"></i>
              <span class="small text-danger fw-semibold">Gagal memuat status model</span>
            </div>`;
        const tanahStatus = document.getElementById('tanahModelStatus');
        const bangunanStatus = document.getElementById('bangunanModelStatus');
        if (tanahStatus)    { tanahStatus.className = 'border rounded-3 px-3 py-2 bg-light'; tanahStatus.innerHTML = errHtml; }
        if (bangunanStatus) { bangunanStatus.className = 'border rounded-3 px-3 py-2 bg-light'; bangunanStatus.innerHTML = errHtml; }
    }

    formatTimestamp(timestamp) {
        if (!timestamp || timestamp === 'Unknown') return 'Tidak diketahui';
        
        try {
            // Handle timestamp format from filename (YYYYMMDD_HHMMSS)
            if (typeof timestamp === 'string' && timestamp.includes('_')) {
                const [datePart, timePart] = timestamp.split('_');
                
                if (datePart.length === 8 && timePart.length === 6) {
                    const year = datePart.substr(0, 4);
                    const month = datePart.substr(4, 2);
                    const day = datePart.substr(6, 2);
                    const hour = timePart.substr(0, 2);
                    const minute = timePart.substr(2, 2);
                    
                    const date = new Date(`${year}-${month}-${day}T${hour}:${minute}:00`);
                    
                    return date.toLocaleDateString('id-ID', {
                        year: 'numeric',
                        month: 'long',
                        day: 'numeric',
                        hour: '2-digit',
                        minute: '2-digit'
                    });
                }
            }
            
            // Handle regular date string
            const date = new Date(timestamp);
            return date.toLocaleDateString('id-ID', {
                year: 'numeric',
                month: 'long', 
                day: 'numeric',
                hour: '2-digit',
                minute: '2-digit'
            });
        } catch (error) {
            return 'Format tanggal tidak valid';
        }
    }

    showAlertMessage(element, type, message) {
        const card = element.closest('.card-body');
        if (!card) return;
        
        const alertClass = type === 'success' ? 'alert-success' : 'alert-danger';
        const iconClass = type === 'success' ? 'fas fa-check' : 'fas fa-exclamation-triangle';
        
        const alert = document.createElement('div');
        alert.className = `alert ${alertClass} alert-dismissible fade show mt-2`;
        alert.innerHTML = `
            <i class="${iconClass} me-2"></i>${message}
            <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
        `;
        
        card.appendChild(alert);
        
        // Auto dismiss after 3 seconds
        setTimeout(() => {
            if (alert.parentNode) {
                alert.remove();
            }
        }, 3000);
    }
}

// Initialize when DOM is loaded
document.addEventListener('DOMContentLoaded', function() {
    new PredictionManager();
});

// Export for potential use in other modules
if (typeof module !== 'undefined' && module.exports) {
    module.exports = PredictionManager;
}
