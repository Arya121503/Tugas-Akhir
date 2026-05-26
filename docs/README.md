# Dokumentasi ProjectTA

Dokumentasi teknis lengkap untuk sistem prediksi harga sewa properti Telkom Surabaya.

---

## Daftar Dokumen

| File | Isi |
|---|---|
| [01_arsitektur_sistem.md](./01_arsitektur_sistem.md) | Gambaran besar sistem, struktur folder, dan koneksi antar komponen |
| [02_alur_docker.md](./02_alur_docker.md) | Setup Docker, cara menjalankan, startup sequence, dan konfigurasi environment |
| [03_alur_dataset_registry.md](./03_alur_dataset_registry.md) | Sistem versioning dataset — upload, ingest, switch versi |
| [04_alur_training_model.md](./04_alur_training_model.md) | Pipeline training 4 model DSR (RF, XGBoost, CatBoost, Voting Regressor) |
| [05_alur_prediksi.md](./05_alur_prediksi.md) | Alur prediksi harga sewa dari input form sampai output |
| [06_alur_airflow.md](./06_alur_airflow.md) | Orkestrasi training dengan Apache Airflow — DAG, task, dan integrasi |
| [07_alur_flask_api.md](./07_alur_flask_api.md) | Semua endpoint API Flask, blueprint, dan alur request-response |
| [08_alur_data_end_to_end.md](./08_alur_data_end_to_end.md) | Alur data lengkap dari upload CSV sampai hasil prediksi |

---

## Cara Cepat Menjalankan

```bash
# Web saja (tanpa Airflow)
docker compose -f docker-compose.web.yaml up -d --build

# Full stack (dengan Airflow)
docker compose -f docker-compose.full.yaml up -d --build
```

Akses aplikasi di `http://localhost:5000`
Login: `admin@telkom.co.id` / `admin123`
