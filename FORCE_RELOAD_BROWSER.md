# CARA MEMAKSA BROWSER LOAD FILE BARU

## Masalah
Browser masih menampilkan file JavaScript lama dari cache.

## Solusi Pasti (Pilih Salah Satu)

### ⭐ Cara 1: Incognito Mode (PALING MUDAH)
```
1. Tekan: Ctrl + Shift + N (Chrome/Edge) atau Ctrl + Shift + P (Firefox)
2. Di jendela incognito, buka: http://localhost:5000
3. Login sebagai admin
4. Buka Model Monitoring
```

**Ini 100% pasti akan load file baru karena incognito tidak pakai cache!**

---

### Cara 2: Empty Cache and Hard Reload
```
1. Buka http://localhost:5000
2. Tekan F12 (buka DevTools)
3. Klik KANAN pada tombol Refresh (↻) di browser
4. Pilih "Empty Cache and Hard Reload" atau "Kosongkan cache dan muat ulang paksa"
5. Tunggu sampai halaman selesai load
```

---

### Cara 3: Clear Cache Manual
```
1. Tekan: Ctrl + Shift + Delete
2. Pilih:
   ☑ Cached images and files
   ☑ Cookies and other site data (opsional)
3. Time range: "Last hour" atau "All time"
4. Klik "Clear data" atau "Hapus data"
5. Tutup browser COMPLETELY (X semua jendela)
6. Buka browser lagi
7. Buka http://localhost:5000
```

---

### Cara 4: Disable Cache via DevTools
```
1. Buka http://localhost:5000
2. Tekan F12
3. Buka tab "Network"
4. Centang "Disable cache"
5. BIARKAN DevTools terbuka
6. Refresh halaman (F5)
```

---

### Cara 5: Manual Delete Cache Folder (Nuclear Option)

**Chrome:**
```
1. Tutup Chrome completely
2. Tekan Windows + R
3. Ketik: %LOCALAPPDATA%\Google\Chrome\User Data\Default\Cache
4. Tekan Enter
5. Delete semua file di folder
6. Buka Chrome lagi
```

**Edge:**
```
1. Tutup Edge completely
2. Tekan Windows + R
3. Ketik: %LOCALAPPDATA%\Microsoft\Edge\User Data\Default\Cache
4. Tekan Enter
5. Delete semua file di folder
6. Buka Edge lagi
```

---

## Verifikasi File Baru Sudah Load

### 1. Cek di DevTools
```
1. Tekan F12
2. Buka tab "Network"
3. Refresh halaman (F5)
4. Cari file: model-monitoring.js
5. Klik file tersebut
6. Lihat query string, harus ada: ?v=20260727-[angka random]
```

### 2. Cek di View Source
```
1. Klik kanan di halaman → View Page Source
2. Ctrl + F, cari: model-monitoring.js
3. Harus terlihat: model-monitoring.js?v=20260727-[angka random]
```

### 3. Cek Console
```
1. Tekan F12
2. Tab Console
3. Ketik: window.ModelMonitoring
4. Tekan Enter
5. Harus muncul: {load: ƒ}
```

---

## Cara Test Apakah Sudah Berhasil

Setelah clear cache dan load ulang:

### Yang HARUS Hilang:
- ❌ Diagram "Perbandingan Keakuratan Tiap Pendekatan" (chart kosong)
- ❌ Tabel dengan 4 baris (Random Forest, XGBoost, CatBoost, Voting)

### Yang HARUS Masih Ada:
- ✅ 4 Kartu metrik di bagian atas
- ✅ Kesimpulan performa (box dengan icon)
- ✅ Grafik horizontal bars (Faktor Penentu Harga)
- ✅ Tabel Riwayat Pembaruan Sistem

---

## Jika Masih Belum Hilang Setelah Semua Cara Di Atas

Berarti ada kemungkinan:

1. **Flask belum restart** - Pastikan restart Flask server
   ```bash
   Ctrl + C
   python run.py
   ```

2. **File belum tersimpan** - Cek timestamp file
   ```bash
   dir "app\static\js\model-monitoring.js"
   ```

3. **Salah file** - Pastikan edit file yang benar, bukan backup

4. **Docker masih pakai image lama** - Rebuild Docker
   ```bash
   docker compose -f docker-compose.web.yaml restart web
   ```

---

## Langkah Demi Langkah (RECOMMENDED)

**Ikuti ini secara berurutan:**

```
STEP 1: Restart Flask Server
  → Ctrl + C (stop)
  → python run.py (start)
  → Tunggu sampai "Running on http://127.0.0.1:5000"

STEP 2: Buka Incognito Mode
  → Ctrl + Shift + N

STEP 3: Buka Aplikasi
  → http://localhost:5000
  → Login: admin@telkom.com / admin123

STEP 4: Buka Model Monitoring
  → Dashboard Admin
  → Tab "Model Monitoring"

STEP 5: Verifikasi
  → Diagram "Perbandingan Keakuratan" sudah hilang? ✅
  → Tabel perbandingan 4 pendekatan sudah hilang? ✅
  → Grafik faktor masih ada? ✅
```

---

**TIP:** Cara paling mudah dan pasti adalah **INCOGNITO MODE**! 
Browser incognito tidak menggunakan cache sama sekali.
