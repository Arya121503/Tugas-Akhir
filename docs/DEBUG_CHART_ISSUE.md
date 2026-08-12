# Debug: Chart Tidak Muncul di Model Monitoring

## Langkah-Langkah Debugging

### 1. Test File HTML Standalone
Buka file `test_chart.html` di browser:
```
file:///C:/Users/bobok/projectTA/test_chart.html
```

**Yang harus muncul:**
- Diagram batang dengan 4 bars berwarna (hijau, biru, orange, ungu)
- Nilai sekitar 91-93%

**Jika test_chart.html tidak muncul:**
- Buka Console (F12) dan cek error
- Pastikan tidak ada AdBlocker yang memblokir Chart.js CDN

---

### 2. Test di Aplikasi Flask

#### Langkah 2.1: Jalankan Flask
```cmd
python run.py
```

#### Langkah 2.2: Buka Dashboard Admin
1. Login sebagai admin
2. Klik tab **Model Monitoring**
3. Buka Browser Console (F12)

#### Langkah 2.3: Cek Console Log

**Log yang HARUS muncul:**
```
[ModelMonitoring] Data loaded: {...}
[ModelMonitoring] Checking canvas elements...
[ModelMonitoring] monitoringChart_Tanah exists: true
[ModelMonitoring] monitoringChart_Bangunan exists: true
[ModelMonitoring] Drawing charts in requestAnimationFrame...
[drawBarChart] Called with: monitoringChart_Bangunan {...}
[drawBarChart] Comparison keys: ['C1_random_forest', 'C2_xgboost', ...]
[drawBarChart] Found keys: ['C1_random_forest', 'C2_xgboost', ...]
[drawBarChart] Canvas element found: <canvas>
[drawBarChart] Creating new chart...
[drawBarChart] Chart created successfully!
```

---

### 3. Kemungkinan Masalah dan Solusi

#### Masalah A: Canvas exists: false
**Penyebab:** HTML tidak di-render dengan benar
**Solusi:** Cek fungsi `renderModelSection()` dan pastikan `innerHTML` berjalan

#### Masalah B: Chart.js not loaded
**Penyebab:** CDN Chart.js terblokir atau lambat
**Solusi:** 
- Cek Network tab di DevTools
- Pastikan https://cdn.jsdelivr.net/npm/chart.js berhasil dimuat

#### Masalah C: Comparison keys kosong
**Penyebab:** Backend tidak mengirim data `model_comparison`
**Solusi:** 
- Cek endpoint `/prediction/model_monitoring`
- Pastikan metadata JSON memiliki key `model_comparison`

#### Masalah D: "Found keys" kosong
**Penyebab:** Logika `findKey()` tidak cocok
**Solusi:** 
- Cek format key di console log "Comparison keys"
- Seharusnya: `['C1_random_forest', 'C2_xgboost', 'C3_catboost', 'C7_voting']`

#### Masalah E: Chart created tapi tidak terlihat
**Penyebab:** CSS issue atau container height = 0
**Solusi:**
- Inspect element canvas di DevTools
- Pastikan parent div memiliki `height: 250px`
- Cek apakah ada CSS yang override

---

### 4. Manual Check - Inspect Element

1. Klik kanan di area chart yang seharusnya muncul
2. Pilih "Inspect Element"
3. Cari elemen: `<canvas id="monitoringChart_Bangunan">`
4. Cek parent div, pastikan memiliki:
   ```html
   <div style="position:relative; height:250px; width:100%;">
     <canvas id="monitoringChart_Bangunan"></canvas>
   </div>
   ```

5. Di Console, test manual:
   ```javascript
   // Test apakah canvas ada
   document.getElementById('monitoringChart_Bangunan')
   
   // Test apakah Chart.js dimuat
   typeof Chart
   
   // Test apakah data ada
   window._monitoringCharts
   ```

---

### 5. Copy-Paste Log ke Kiro

Jika masih tidak bisa, copy semua log dari Console dan paste ke Kiro untuk analisa lebih lanjut.

**Yang perlu di-copy:**
- Semua log dengan prefix `[ModelMonitoring]` atau `[drawBarChart]`
- Semua error merah
- Screenshot dari Inspect Element (canvas element)
