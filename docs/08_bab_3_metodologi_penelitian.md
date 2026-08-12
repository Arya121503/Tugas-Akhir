# BAB III METODOLOGI PENELITIAN

Bab ini membahas secara terperinci mengenai metodologi penelitian yang diterapkan untuk merancang, mengembangkan, dan mengevaluasi artefak berupa Sistem Prediksi Harga Sewa Properti milik Telkom Regional III di wilayah Kota Surabaya. Metodologi yang digunakan adalah **Design Science Research (DSR)** yang berfokus pada pemecahan masalah praktis organisasi melalui penciptaan dan evaluasi artefak teknologi informasi yang inovatif.

---

## 3.1 Sistematika Penyelesaian Masalah

Penelitian ini disusun secara sistematis mengikuti kerangka kerja DSR yang dibagi ke dalam tiga fase utama: (1) Identifikasi Masalah & Tujuan, (2) Pengembangan Artefak (*Design & Development*), serta (3) Demonstrasi & Evaluasi.

Untuk memperkuat pendekatan *Data-Centric AI*, alur penyelesaian masalah tidak dirancang secara linear satu arah, melainkan mengadopsi **siklus iteratif berbasis Analisis Kesalahan (*Error Analysis Loop*)**. Apabila terdapat segmen data yang menghasilkan kesalahan prediksi tinggi, sistem akan memutar balik proses untuk memperbaiki dataset guna meningkatkan akurasi secara sistematis. Alur lengkap sistematika penyelesaian masalah—termasuk siklus iteratif Data-Centric AI dan arsitektur pembangunan model ensemble—disajikan secara terpadu pada Gambar 3.1.

```mermaid
flowchart TD
    %% ── FASE 1 ────────────────────────────────────────────────
    subgraph FASE1 ["FASE 1 — Identifikasi Masalah & Tujuan"]
        START([Mulai])
        ID_MAS["Identifikasi Masalah & Studi Literatur"]
    end

    %% ── FASE 2 ────────────────────────────────────────────────
    subgraph FASE2 ["FASE 2 — Pengembangan Artefak / Orkestrasi Apache Airflow"]
        SCRAP["Scraping Data\n(Tanah & Bangunan)"]
        CLEAN["Cleaning\n(Imputasi Median & Modus)"]
        VALID["Validation\n(Skema & IQR Outlier)"]
        FE["Feature Engineering\n(Kalkulatif & Kepadatan BPS)"]
        GATE{Kualitas Data\nCukup?}
        DIAG["Diagnosis Akar Penyebab Data"]
        RF["Random Forest (M₁)"]
        XGB["XGBoost (M₂)"]
        CAT["CatBoost (M₃)"]
        CONF["7 Konfigurasi Sub-Ensemble:\nC1 s.d C7"]
        VR["RMSE Weighted Voting Regressor\n(Bobot: w₁ ... w₇)"]
        PRED["Prediksi Akhir Harga Sewa (ŷ)"]
    end

    %% ── FASE 3 ────────────────────────────────────────────────
    subgraph FASE3 ["FASE 3 — Demonstrasi & Evaluasi"]
        EVAL["Evaluasi Model\nRMSE · MAE · MAPE · R²"]
        FINISH([Selesai])
    end

    %% ── KONEKSI ───────────────────────────────────────────────
    START --> ID_MAS
    ID_MAS --> SCRAP
    SCRAP --> CLEAN
    CLEAN --> VALID
    VALID --> FE
    FE --> GATE
    
    GATE -- "NO" --> DIAG
    DIAG -- "Perbaikan Terarah" --> CLEAN
    
    GATE -- "YES" --> RF & XGB & CAT
    RF & XGB & CAT --> CONF
    CONF --> VR
    VR --> PRED
    PRED --> EVAL
    EVAL --> FINISH

    %% ── Styling ────────────────────────────────────────────────
    style START  fill:#e2e8f0,stroke:#64748b
    style FINISH fill:#e2e8f0,stroke:#64748b
    style GATE   fill:#fef9c3,stroke:#ca8a04
    style DIAG   fill:#fed7aa,stroke:#c2410c
    style CONF   fill:#faf5ff,stroke:#a78bfa
    style VR     fill:#ede9fe,stroke:#7c3aed
    style PRED   fill:#d1fae5,stroke:#059669
    style EVAL   fill:#fefce8,stroke:#ca8a04
    style FASE1  fill:#eff6ff,stroke:#3b82f6
    style FASE2  fill:#f0fdf4,stroke:#22c55e
    style FASE3  fill:#fefce8,stroke:#eab308
```
*Gambar 3.1 Diagram Alur Sistematika Penyelesaian Masalah Berbasis DSR — Siklus Iteratif Data-Centric AI dan Arsitektur RMSE Weighted Voting Regressor*

---

### 3.1.1 Identifikasi Masalah & Tujuan

Fase ini berfokus pada penemuan masalah praktis di Telkom Regional III dan perumusan tujuan penelitian:

1. **Identifikasi Masalah**: Dilakukan melalui wawancara dengan divisi *Asset and Facility Management*. Hasil wawancara menunjukkan penentuan harga sewa properti masih bersifat manual, kurang konsisten, dan belum memanfaatkan data pasar secara terstruktur.
2. **Studi Literatur**: Dilakukan untuk meneliti literatur terkait algoritma regresi ensemble (*Random Forest, XGBoost, CatBoost*), metodologi DSR, dan filosofi *Data-Centric AI* untuk mendukung kualitas dataset.

---

### 3.1.2 Tahap Pengembangan Artefak (Design & Development)

Fase ini merupakan inti dari pembuatan artefak teknologi, yang diorkestrasi menggunakan **Apache Airflow** di dalam kontainer **Docker** untuk menjamin alur kerja yang otomatis dan mudah diulang (*reproducible*).

#### A. Scraping Data (Tanah & Bangunan)

Data properti publik di wilayah Kota Surabaya dikumpulkan secara otomatis dari situs properti (Rumah123.com) menggunakan teknik *web scraping*. Data ini menjadi aset data latih *proof-of-concept* untuk mensimulasikan kondisi pasar properti Surabaya.

---

#### B. Penerapan Data-Centric AI

Dalam paradigma *Model-Centric AI* yang konvensional, tahapan pra-pengolahan data dilakukan **satu kali** sebelum proses pelatihan dan tidak diulang. Apabila performa model rendah, perbaikan dilakukan dengan mengganti arsitektur atau hyperparameter algoritma.

Penelitian ini mengadopsi pendekatan yang berbeda secara fundamental, yaitu ***Data-Centric AI***, di mana **algoritma model ditetapkan konstan** dan yang diperbaiki secara aktif adalah **kualitas serta representasi datanya**. Perbedaan mendasar kedua paradigma ini dirangkum pada Tabel 3.1.

**Tabel 3.1 Perbandingan Paradigma Model-Centric AI dan Data-Centric AI**

| Aspek | Model-Centric AI (Konvensional) | Data-Centric AI (Penelitian Ini) |
|---|---|---|
| **Fokus Perbaikan** | Arsitektur & hyperparameter model | Kualitas & kelengkapan data |
| **Data** | Tetap, tidak berubah sepanjang eksperimen | Diperbaiki secara iteratif berdasarkan *feedback* |
| **Model/Algoritma** | Diuji dalam berbagai variasi | Ditetapkan konstan |
| **Pemicu Iterasi** | Tidak ada; dilakukan satu kali | Dipicu oleh hasil *error analysis* pasca-evaluasi |
| **Panduan Perbaikan** | Intuisi atau *grid search* | Pola kesalahan prediksi menunjukkan segmen bermasalah |
| **Arah Alur Kerja** | Linear satu arah | Siklus iteratif dengan *feedback loop* |

Secara operasional, mekanisme *Data-Centric AI* bekerja melalui siklus empat langkah sebagaimana ditunjukkan pada Gambar 3.1:

1. **Pemicu (*Trigger*)**: Sistem mengidentifikasi segmen data yang menghasilkan *error* prediksi tinggi setelah model dievaluasi.
2. **Diagnosis (*Diagnosis*)**: Pola kesalahan dianalisis untuk menentukan akar penyebab pada data—apakah berasal dari imputasi tidak representatif, pencilan yang belum tersaring, atau fitur yang kurang informatif.
3. **Perbaikan Terarah (*Targeted Improvement*)**: Perbaikan dilakukan spesifik pada segmen bermasalah—berupa kalibrasi IQR, penambahan fitur baru, atau koreksi strategi imputasi.
4. **Pelatihan Ulang & Evaluasi (*Retrain & Evaluate*)**: Model dilatih ulang dengan data yang telah diperbaiki hingga performa memenuhi target.

Implementasi siklus ini diwujudkan melalui tiga tahapan yang dieksekusi otomatis dalam pipeline **Apache Airflow**:

1. **Pembersihan Data (*Cleaning*)**: Menyeragamkan format string, menghapus duplikat, dan mengimputasi *missing values* menggunakan Median (numerik) dan Modus (kategorikal). Strategi ini dapat disesuaikan terarah jika *error analysis* mengindikasikan *bias* imputasi pada segmen tertentu.
2. **Validasi Data (*Validation*)**: Pengecekan skema kolom, validasi nama kecamatan terhadap 31 kecamatan resmi Surabaya, dan deteksi pencilan harga menggunakan metode *Interquartile Range* (IQR). Parameter IQR dapat dikalibrasi ulang berdasarkan hasil *error analysis*.
3. **Rekayasa Fitur (*Feature Engineering*)**: Penambahan fitur baru berbasis hubungan matematis antar-variabel dan data spasial BPS. Penambahan fitur merupakan respons langsung terhadap *error* persisten pada segmen tertentu. Detail teknis diuraikan pada **Bab IV**.

---

#### C. Pembangunan Model Ensemble (Voting Regressor)

Pembangunan model menggunakan arsitektur *ensemble* yang menggabungkan tiga algoritma regresi dasar—*Random Forest* (RF), *XGBoost* (XGB), dan *CatBoost* (Cat)—ke dalam tujuh konfigurasi sub-ensemble ($C_1$ hingga $C_7$), yang selanjutnya digabungkan melalui skema *RMSE Weighted Voting Regressor*. Arsitektur lengkap telah disatukan dalam Gambar 3.1 pada bagian subgraph **Pembangunan Model Ensemble**. Penjelasan teknis mendalam mengenai spesifikasi parameter, formulasi pembobotan, dan variasi konfigurasi diuraikan pada **Bab IV (Pengumpulan dan Pembangunan Model)**.

---

### 3.1.3 Tahap Demonstrasi dan Evaluasi

Fase ini menguji kegunaan operasional (*usability*) dan akurasi matematis (*utility*) dari artefak yang dikembangkan:

1. **Evaluasi & Analisis Kesalahan (*Error Analysis*)**: Kinerja model diukur menggunakan empat metrik regresi standar—RMSE, MAE, MAPE, dan $R^2$—pada data uji (20% dari total dataset). Segmen data yang menghasilkan *error* tinggi menjadi umpan balik (*feedback loop*) ke tahap Data-Centric AI.
2. **Logika Keputusan (*Decision Logic*)**: Jika performa belum memenuhi target, alur kerja berputar kembali ke tahap perbaikan data (**TIDAK**). Jika performa memenuhi target, model dideploy secara permanen (**YA**).
3. **Demonstrasi Sistem**: Model diintegrasikan ke dalam aplikasi web Flask untuk mendemonstrasikan antarmuka *auto-fill* demografis spasial dan modul **Sistem Pendukung Keputusan (SPK)** yang memvisualisasikan kelayakan harga sewa terhadap kisaran harga prediksi pasar.
