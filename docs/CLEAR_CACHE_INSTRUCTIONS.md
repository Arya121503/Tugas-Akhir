# Cara Clear Browser Cache

## Masalah yang Terdeteksi
Error screenshot menunjukkan `canvas#monitoringChart_tanah` (lowercase) 
padahal code menggunakan `monitoringChart_Tanah` (uppercase).

Ini kemungkinan karena **browser cache** masih menggunakan file JS lama.

---

## Solusi 1: Hard Refresh Browser ⚡ (TERCEPAT)

### Windows:
```
Ctrl + Shift + R
```
atau
```
Ctrl + F5
```

### Mac:
```
Cmd + Shift + R
```

---

## Solusi 2: Clear Cache dari DevTools

1. Buka DevTools (F12)
2. Klik kanan tombol Refresh di browser
3. Pilih **"Empty Cache and Hard Reload"** atau **"Clear cache and hard reload"**

---

## Solusi 3: Clear Cache dari Settings

### Chrome/Edge:
1. Tekan `Ctrl + Shift + Delete`
2. Pilih "Cached images and files"
3. Time range: "Last hour"
4. Klik "Clear data"

### Firefox:
1. Tekan `Ctrl + Shift + Delete`
2. Pilih "Cache"
3. Time range: "Last hour"
4. Klik "Clear Now"

---

## Solusi 4: Disable Cache Saat Development

1. Buka DevTools (F12)
2. Buka tab **Network**
3. Centang **"Disable cache"**
4. Biarkan DevTools tetap terbuka
5. Refresh halaman

---

## Setelah Clear Cache, Test Lagi:

1. Hard refresh (Ctrl + Shift + R)
2. Buka tab Model Monitoring
3. Buka Console (F12)
4. Lihat log - seharusnya muncul:
   ```
   [ModelMonitoring] Starting load...
   [ModelMonitoring] Chart.js available: true
   [ModelMonitoring] Fetching data...
   [drawBarChart] Called with canvasId: monitoringChart_Tanah
   ```

5. **PENTING:** Pastikan canvasId di log adalah **`monitoringChart_Tanah`** bukan `monitoringChart_tanah`

---

## Jika Masih Gagal:

Coba mode **Incognito/Private**:
- Chrome: `Ctrl + Shift + N`
- Firefox: `Ctrl + Shift + P`
- Edge: `Ctrl + Shift + N`

Ini akan memaksa browser load semua file fresh tanpa cache.
