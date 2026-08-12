# Panduan Update Docker

## Perubahan yang Akan Di-deploy 🚀

**Model Monitoring Dashboard:**
- ❌ Dihapus: Diagram bar chart yang bermasalah
- ✅ Tetap Ada: Grafik faktor penentu harga (lebih besar, full-width)
- ✅ Tetap Ada: Tabel perbandingan 4 pendekatan dengan badge
- ✅ Tetap Ada: 4 kartu metrik, kesimpulan performa, riwayat training

---

## Cara 1: Update Otomatis dengan Script ⚡ (TERCEPAT)

### Windows CMD:
```cmd
update_docker.cmd web
```

### PowerShell:
```powershell
.\update_docker.ps1 web
```

Script akan otomatis:
1. Stop container yang berjalan
2. Build image baru dengan perubahan terbaru
3. Start container
4. Tampilkan status

---

## Cara 2: Manual Update 🔧

### A. Web App Saja (Tanpa Airflow)

```bash
# 1. Stop container
docker compose -f docker-compose.web.yaml down

# 2. Build ulang image
docker compose -f docker-compose.web.yaml build --no-cache web

# 3. Start container
docker compose -f docker-compose.web.yaml up -d

# 4. Cek status
docker compose -f docker-compose.web.yaml ps
```

### B. Full Stack (Web + Airflow)

```bash
# 1. Stop semua container
docker compose -f docker-compose.full.yaml down

# 2. Build ulang image
docker compose -f docker-compose.full.yaml build --no-cache web airflow-webserver airflow-scheduler

# 3. Start semua container
docker compose -f docker-compose.full.yaml up -d

# 4. Cek status
docker compose -f docker-compose.full.yaml ps
```

---

## Verifikasi Update Berhasil ✅

### 1. Cek Container Running
```bash
docker compose -f docker-compose.web.yaml ps
```

**Output yang diharapkan:**
```
NAME                    STATUS              PORTS
projectta-mysql-1       Up (healthy)        0.0.0.0:3307->3306/tcp
projectta-web-1         Up                  0.0.0.0:5000->5000/tcp
```

### 2. Cek Logs
```bash
docker compose -f docker-compose.web.yaml logs -f web
```

**Log yang diharapkan:**
- ✅ `Booting worker with pid: ...`
- ✅ Tidak ada error Python
- ✅ `Listening at: http://0.0.0.0:5000`

### 3. Test di Browser

1. **Buka:** http://localhost:5000
2. **Login** sebagai admin
3. **Buka tab:** Model Monitoring
4. **Verifikasi:**
   - ✅ Metrik ditampilkan (4 kartu)
   - ✅ Grafik faktor penentu harga muncul (horizontal bars)
   - ✅ Tabel perbandingan dengan badge warna
   - ✅ **TIDAK ADA** diagram kosong atau error

### 4. Test di Browser (Hard Refresh)

**PENTING:** Setelah container baru running, bersihkan browser cache:
```
Ctrl + Shift + R  (Windows/Linux)
Cmd + Shift + R   (Mac)
```

Atau buka di **Incognito Mode** untuk memastikan load file JS terbaru.

---

## Troubleshooting 🔍

### Problem: Container tidak start
```bash
# Cek logs detail
docker compose -f docker-compose.web.yaml logs web

# Cek apakah port 5000 sudah dipakai
netstat -ano | findstr :5000
```

### Problem: MySQL connection error
```bash
# Tunggu MySQL sehat dulu
docker compose -f docker-compose.web.yaml ps

# Pastikan status mysql adalah "healthy"
# Jika "unhealthy", tunggu 1-2 menit
```

### Problem: Perubahan tidak terlihat di browser
```bash
# 1. Pastikan container menggunakan image terbaru
docker compose -f docker-compose.web.yaml ps

# 2. Hard refresh browser
Ctrl + Shift + R

# 3. Atau buka di Incognito Mode
Ctrl + Shift + N
```

### Problem: Port sudah digunakan
```bash
# Ubah port di docker-compose.web.yaml
# Dari: "5000:5000"
# Ke:   "5001:5000"

# Lalu akses di: http://localhost:5001
```

---

## Clean Start (Jika Ada Masalah) 🧹

Jika ada masalah, lakukan clean start:

```bash
# 1. Stop dan hapus container + volumes
docker compose -f docker-compose.web.yaml down -v

# 2. Hapus image lama
docker rmi projectta-web

# 3. Build dari awal
docker compose -f docker-compose.web.yaml build --no-cache

# 4. Start
docker compose -f docker-compose.web.yaml up -d
```

**⚠️ WARNING:** Flag `-v` akan menghapus database MySQL! 
Hanya gunakan jika ingin reset total.

---

## Akses Aplikasi Setelah Update 🌐

### Web App:
```
URL: http://localhost:5000
Admin: admin@telkom.com / admin123
```

### Airflow (jika pakai full mode):
```
URL: http://localhost:8080
User: admin / admin
```

### MySQL (dari host):
```
Host: localhost
Port: 3307
User: root
Password: root
Database: db_kp
```

---

## File-File Penting

- `docker-compose.web.yaml` - Konfigurasi web app saja
- `docker-compose.full.yaml` - Konfigurasi lengkap dengan Airflow
- `Dockerfile` - Image definition untuk web app
- `update_docker.cmd` - Script otomatis untuk Windows CMD
- `update_docker.ps1` - Script otomatis untuk PowerShell
- `docker/entrypoint.sh` - Startup script (seed admin user)

---

## Tips 💡

1. **Gunakan mode `web`** jika tidak perlu Airflow (lebih ringan)
2. **Mount volumes** untuk data, model, uploads sudah dikonfigurasi
3. **Data tidak hilang** saat rebuild container (karena volume mount)
4. **Logs** bisa dilihat real-time dengan: `docker compose ... logs -f web`
5. **Restart cepat** tanpa rebuild: `docker compose ... restart web`

---

## Quick Commands Reference 📝

```bash
# Build dan start
docker compose -f docker-compose.web.yaml up -d --build

# Stop
docker compose -f docker-compose.web.yaml down

# Restart (tanpa rebuild)
docker compose -f docker-compose.web.yaml restart web

# Logs
docker compose -f docker-compose.web.yaml logs -f web

# Status
docker compose -f docker-compose.web.yaml ps

# Shell ke container
docker compose -f docker-compose.web.yaml exec web bash
```

---

## Setelah Update Berhasil ✅

1. Test semua fitur utama
2. Verifikasi Model Monitoring tidak ada error
3. Test upload dataset dan training model
4. Backup data/model jika perlu

**Update selesai! Aplikasi sekarang running dengan perubahan terbaru.** 🎉
