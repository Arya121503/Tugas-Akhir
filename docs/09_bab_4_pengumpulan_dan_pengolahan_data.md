# BAB IV PENGUMPULAN DAN PEMBANGUNAN MODEL

Bab ini membahas secara komprehensif mengenai perancangan dan pengembangan sistem prediksi harga sewa aset properti (tanah dan bangunan) milik Telkom di Kota Surabaya. Sesuai dengan sistematika penyelesaian masalah pada Bab III.1 yang mengadopsi metodologi *Design Science Research* (DSR), bab ini diorganisasikan ke dalam beberapa tahapan utama, dimulai dari identifikasi pengumpulan data, pengembangan artefak orkestrasi otomatisasi data, penerapan prinsip *Data-Centric AI*, hingga pembangunan model prediktif berbasis *ensemble learning*.

---

## 4.1 Identifikasi Pengumpulan Data

Tahap awal penyelesaian masalah adalah melakukan identifikasi data yang diperlukan untuk mendukung akurasi prediksi. Data yang digunakan dalam penelitian ini dikelompokkan menjadi data aset tanah dan data aset bangunan. Data diperoleh melalui proses integrasi antara database internal aset properti Telkom Regional III, data regulasi eksternal berupa Peraturan Walikota (Perwali) Surabaya mengenai Nilai Jual Objek Pajak (NJOP) tahun 2024, serta data demografis kependudukan Kota Surabaya tahun 2020. 

Integrasi multi-sumber ini dilakukan untuk mendapatkan cakupan fitur komprehensif yang memengaruhi harga sewa properti secara riil di pasar, baik dari aspek fisik aset maupun aspek spasial-kewilayahan. Karakteristik dan spesifikasi setiap sumber data yang diidentifikasi dirangkum pada Tabel 4.1.

### Tabel 4.1 Spesifikasi Sumber Data Penelitian
| No | Identitas Dataset | Format File | Deskripsi / Cakupan Data | Jumlah Record | Institusi / Sumber Sumber | Kontribusi terhadap Sistem |
| :--- | :--- | :---: | :--- | :---: | :--- | :--- |
| 1 | `Dataset_Tanah_Surabaya.csv` | CSV | Data spesifikasi fisik, legalitas, zonasi, harga sewa, dan lokasi geografis aset tanah di Kota Surabaya. | 1.001 | Database Aset Properti & Observasi Lapangan | Menjadi dataset latih dan uji utama untuk modul prediksi harga sewa tanah. |
| 2 | `Dataset_Bangunan_Surabaya.csv` | CSV | Data spesifikasi teknik, fasilitas, utilitas, dimensi fisik, dan harga sewa aset bangunan di Kota Surabaya. | 1.001 | Database Aset Properti & Observasi Lapangan | Menjadi dataset latih dan uji utama untuk modul prediksi harga sewa bangunan. |
| 3 | `data_penduduk_kecamatan_2020.csv` | CSV / TXT | Data jumlah penduduk Kota Surabaya per kecamatan menurut jenis kelamin berdasarkan sensus penduduk 2020. | 31 | Badan Pusat Statistik (BPS) Kota Surabaya | Digunakan untuk mengisi fitur kepadatan penduduk secara otomatis via *auto-fill* spasial. |
| 4 | `Perwali Surabaya No 1 2024.pdf` | PDF | Peraturan Walikota Surabaya tentang pedoman dan rujukan nilai batas bawah NJOP tanah dan bangunan per wilayah. | Dokumen Regulasi | Pemerintah Kota Surabaya | Menjadi basis referensi validasi silang nilai NJOP rupiah per meter persegi. |

### 4.1.1 Kamus Data Aset Tanah
Secara operasional, data properti tanah memiliki karakteristik fitur yang berbeda dengan properti bangunan. Spesifikasi kamus data mentah (*raw dataset*) untuk variabel tanah disajikan pada Tabel 4.2.

#### Tabel 4.2 Kamus Data Fitur Dataset Tanah (Raw Data)
| Nama Kolom (Fitur) | Jenis Data | Deskripsi Variabel | Representasi / Satuan | Contoh Nilai |
| :--- | :--- | :--- | :---: | :--- |
| `Alamat` | Teks / String | Lokasi fisik alamat lengkap dari aset tanah. | Alamat Jalan | Jl. Kenjeran No. 45, Surabaya |
| `Kecamatan` | Kategorikal | Wilayah administratif tingkat kecamatan lokasi aset. | Nama Kecamatan | Kenjeran, Rungkut, Gubeng |
| `Njop (Rp/M²)` | Numerik Kontinu | Nilai Jual Objek Pajak tanah per meter persegi. | Rupiah / $m^2$ | 1.862.000,00 |
| `Sertifikat` | Kategorikal | Legalitas atau jenis sertifikat kepemilikan tanah. | Status Hukum | SHM, HGB, AJB, Lainnya |
| `Luas Tanah (M²)` | Numerik Kontinu | Total luas dimensi fisik tanah. | Meter Persegi ($m^2$) | 407,00 |
| `Jenis Zona` | Kategorikal | Peruntukan tata ruang wilayah lokasi aset tanah. | Tata Ruang Spasial | Perumahan, Komersial, Industri, Campuran |
| `Aksesibilitas` | Kategorikal | Kategori akses transportasi menuju lokasi aset. | Kemudahan Akses | Baik, Buruk, Dekat Jalan Raya, Dekat Sekolah |
| `Tingkat Keamanan` | Kategorikal | Tingkat kondusivitas keamanan lingkungan sekitar aset. | Skala Keamanan | rendah, tinggi |
| `Kepadatan_Penduduk` | Numerik Diskrit | Jumlah populasi penduduk di kecamatan lokasi aset. | Jiwa / Orang | 181.325 |
| **`Sewa Per Bulan (Rp)`** | **Numerik Kontinu** | **Nilai harga sewa properti tanah per bulan (Target).** | **Rupiah (Rp)** | **3.789.170,00** |

### 4.1.2 Kamus Data Aset Bangunan
Untuk variabel properti bangunan, cakupan fiturnya melibatkan karakteristik fisik gedung, utilitas kelistrikan, tata ruang interior, hingga kondisi struktural properti. Spesifikasi kamus data mentah untuk properti bangunan dirinci pada Tabel 4.3.

#### Tabel 4.3 Kamus Data Fitur Dataset Bangunan (Raw Data)
| Nama Kolom (Fitur) | Jenis Data | Deskripsi Variabel | Representasi / Satuan | Contoh Nilai |
| :--- | :--- | :--- | :---: | :--- |
| `Kecamatan` | Kategorikal | Wilayah administratif kecamatan lokasi bangunan. | Nama Kecamatan | Asemrowo, Benowo, Bubutan |
| `NJOP (Rp/m²)` | Numerik Kontinu | Nilai Jual Objek Pajak bangunan per meter persegi. | Rupiah / $m^2$ | 189.440,00 |
| `Sertifikat` | Kategorikal | Legalitas kepemilikan aset properti bangunan. | Status Hukum | SHM, HGB, AJB |
| `Luas Tanah (m²)` | Numerik Kontinu | Total luas lahan tempat bangunan berdiri. | Meter Persegi ($m^2$) | 549, 452 |
| `Luas Bangunan (m²)` | Numerik Kontinu | Total luas lantai tertutup bangunan. | Meter Persegi ($m^2$) | 287, 533 |
| `Jumlah Lantai` | Numerik Diskrit | Ketinggian vertikal gedung properti. | Jumlah Lantai | 1, 2, 3 |
| `Jenis Zona` | Kategorikal | Rencana tata ruang zonasi penempatan properti. | Tata Ruang Spasial | Campuran, Komersial, Perumahan |
| `Aksesibilitas` | Kategorikal | Karakteristik jarak spasial terhadap fasilitas publik. | Lokasi Spasial | Dekat Jalan Raya, Dekat Pusat Kota|
| `Tingkat Keamanan` | Kategorikal / Numerik | Indeks tingkat kondusivitas keamanan sekitar. | Skala Indeks (1-5) atau Kategori | 5, 4, 3, rendah, tinggi |
| **`Sewa per Bulan (Rp)`**| **Numerik Kontinu** | **Harga sewa properti bangunan per bulan (Target).** | **Rupiah (Rp)** | **162.000.000,00** |

---

## 4.2 Pengembangan Artefak

Tahap pengembangan artefak dalam metodologi DSR berfokus pada pembangunan sistem dan otomatisasi aliran kerja (*data workflow pipeline*). Artefak sistem ini diorkestrasi menggunakan **Apache Airflow** yang diimplementasikan di dalam kontainer **Docker** untuk menjamin keterulangan (*reproducibility*) dan keterpindahan (*transferability*) modul di lingkungan produksi Telkom Regional III.

Apache Airflow mengelola alur kerja dalam bentuk *Directed Acyclic Graph* (DAG) secara terjadwal maupun *event-driven* (reaktif saat admin mengunggah berkas data baru). Arsitektur orkestrasi ini membagi seluruh alur pemrosesan ke dalam unit tugas (*tasks*) terisolasi untuk menghindari kegagalan eksekusi library komputasi ilmiah. Struktur tugas dan relasi alur kerja orkestrasi Airflow dideskripsikan pada Tabel 4.4.

### Tabel 4.4 Struktur Tugas (Tasks) pada Pipeline Apache Airflow
| Nama Task (Airflow) | Operator yang Digunakan | Parameter Masukan / Dependensi | Output yang Dihasilkan | Peran Task dalam Pipeline Data |
| :--- | :--- | :--- | :--- | :--- |
| `ingest_datasets` | `BashOperator` (CLI) | `tanah_data_{ts}.csv` & `bangunan_data_{ts}.csv` dari folder `data/raw/` | Berkas terversi `data/datasets/<type>/{ts}_{sha}.csv` & berkas pembaruan pointer `latest.csv` | Melakukan pembersihan header kolom, penyeragaman nama fitur, pengarsipan historis dataset, dan pembaruan berkas referensi terkini. |
| `train_models` | `BashOperator` (CLI) | Pointer dataset terkini `data/datasets/<type>/latest.csv` (Dependensi: task `ingest_datasets` selesai) | Berkas biner ter-serialisasi: `rental_price_model.pkl` (model utama), `scaler.pkl`, `feature_names.pkl`, dan `model_metadata.json`. | Mengeksekusi pipa pra-pengolahan data (imputasi, *label encoding*, rekayasa fitur, standardisasi skala), melatih algoritma ML, dan mengevaluasi metrik akurasi model. |
| `reload_models` | `PythonOperator` (Flask API Call) | Berkas biner di folder `model/` (Dependensi: task `train_models` selesai) | Pembaruan model aktif di memori RAM server Flask (*instant switchover*) | Mengirimkan sinyal REST API dari orkestrator Airflow ke aplikasi web Flask agar memperbarui pointer rujukan model ke artefak biner bertimestamp paling baru tanpa menyebabkan downtime. |

---

### 4.2.1 Scraping Data

Proses akuisisi data dimulai dengan pengumpulan data eksternal dari situs properti publik (seperti Rumah123.com) melalui teknik *web scraping*. Proses ini memanfaatkan pustaka Python `BeautifulSoup` untuk memecah struktur HTML halaman web properti dan mengekstrak informasi spesifikasi fisik properti di Kota Surabaya secara otomatis. Data hasil scraping ini dikumpulkan untuk melatih model proof-of-concept (1.001 sampel tanah dan 1.001 sampel bangunan) guna merepresentasikan kondisi pasar sewa properti riil secara objektif.

Dataset hasil ekstraksi disimpan dalam format CSV pada direktori `data/raw/`. Melalui unit tugas `ingest_datasets` di Airflow, sistem akan menjalankan pencatatan (*registry*) dan *versioning* data secara otomatis dengan menggunakan nilai hash SHA-256 untuk mendeteksi perubahan isi file dan menghindari bias historis saat model melakukan pelatihan ulang.

---

### 4.2.2 Penerapan Data Centric

Pendekatan *Data-Centric AI* menempatkan kualitas dan konsistensi data sebagai fokus utama untuk meningkatkan performa model, dibandingkan hanya berfokus pada modifikasi arsitektur algoritma. Di dalam orkestrasi otomatisasi sistem, sub-proses *Data-Centric AI* diimplementasikan secara sistematis melalui tiga tahapan:

#### A. Pembersihan Data (Cleaning)
Data mentah hasil scraping atau unggahan CSV dari admin sering kali memiliki ketidakseragaman sintaksis penulisan dan nilai kosong (*missing values*). Prosedur operasional pembersihan dilakukan secara otomatis pada pipa pemrosesan sebagai berikut:
1. **Pembersihan Inkonsistensi**: Sistem melakukan konversi karakter string menjadi format huruf kecil (*lowercase*), menghapus spasi ganda (*strip/trim*), serta membersihkan nilai duplikat menggunakan fungsi `drop_duplicates()`.
2. **Penanganan Data Kosong (Imputation)**: 
   * Untuk variabel numerik kontinu (seperti `Luas Tanah`, `NJOP`), nilai kosong digantikan dengan nilai **Median** dari variabel tersebut untuk meminimalkan distorsi akibat adanya pencilan (*outliers*).
   * Untuk variabel kategorikal (seperti `Kecamatan`, `Sertifikat`), nilai kosong digantikan dengan **Modus** (kategori yang paling sering muncul) untuk mempertahankan konsistensi distribusi logis data.

#### B. Validasi Data (Validation)
Sistem menerapkan pipa validasi kualitas data secara otomatis (*Automated Data Quality Validation*) pada modul Flask backend sebelum data dialirkan ke dalam training model. Mekanisme logika keputusan (*decision logic*) ini tertuang pada fungsi `_validate_dataset_quality()` yang mencakup:
1. **Validasi Skema Kolom**: Mengecek keberadaan seluruh variabel wajib (seperti `Luas`, `Kecamatan`, `NJOP`, `Sertifikat`, dan target `Harga Sewa`) sesuai dengan tipe properti terkait.
2. **Deteksi Pencilan Harga (Outlier Detection)**: Menggunakan metode statistik **Interquartile Range (IQR)** pada kolom harga sewa (target) untuk menyaring data transaksi ekstrim yang tidak wajar akibat kesalahan ketik atau manipulasi pasar:
   $$\text{IQR} = Q_3 - Q_1$$
   $$\text{Batas Bawah} = Q_1 - 1.5 \times \text{IQR}$$
   $$\text{Batas Atas} = Q_3 + 1.5 \times \text{IQR}$$
   Data di luar batas bawah dan batas atas diidentifikasi sebagai pencilan (*outliers*) untuk diberikan peringatan (*warning*) atau disaring saat training model berjalan.
3. **Validasi Administrasi Wilayah**: Memastikan nama kecamatan yang tercantum dalam berkas CSV sesuai dengan 31 nama kecamatan resmi Kota Surabaya yang tercatat dalam sistem.

#### C. Rekayasa Fitur (Feature Engineering)
Rekayasa fitur diterapkan untuk menambah dimensi informasi baru dengan memanfaatkan hubungan matematis antar-variabel dasar. Penambahan kolom-kolom rekayasa baru ini diproses secara otomatis di dalam pipa data guna meningkatkan korelasi input terhadap target prediksi:
1. **Rekayasa Kalkulatif**:
   * **`Total_Value` (Aset Tanah)**: Menghasilkan variabel baru di dataset tanah yang menggabungkan dimensi fisik dan nilai zonasi NJOP. Formulasinya mengacu pada penjelasan di **Bab III.1.2**.
   * **`Building_Efficiency` (Aset Bangunan)**: Menghasilkan kolom rasio pemanfaatan lahan untuk menilai efisiensi luas bangunan terhadap luas tanah. Formulasinya mengacu pada **Bab III.1.2**.
   * **`Total_NJOP_Value` (Aset Bangunan)**: Menghasilkan kolom perkiraan nilai pajak total dari lahan dasar tempat bangunan berdiri. Formulasinya mengacu pada **Bab III.1.2**.
   * **`Floor_Space_Efficiency` (Aset Bangunan)**: Menghasilkan kolom rata-rata luas ruang per lantai. Formulasinya mengacu pada **Bab III.1.2**.
   * **`NJOP_Category`**: Melakukan pengelompokan (*binning*) tarif NJOP menjadi 3 tingkat kategori (Rendah, Sedang, Tinggi) untuk memudahkan pembagian keputusan pohon keputusan.

2. **Integrasi Kepadatan Penduduk (BPS Surabaya 2020)**:
   Sistem mengintegrasikan data kependudukan Kota Surabaya tahun 2020 sebagai fitur spasial krusial. Wilayah kecamatan dengan kepadatan penduduk tinggi mencerminkan tingkat permintaan (*demand*) hunian atau komersial yang tinggi, sehingga mendorong kenaikan tarif sewa properti secara spasial. Basis pemetaan data demografis kependudukan Kota Surabaya untuk 31 kecamatan disajikan pada Tabel 4.5.

##### Tabel 4.5 Data Kepadatan Penduduk per Kecamatan di Kota Surabaya (Sensus 2020)
| No | Nama Kecamatan | Jumlah Penduduk Laki-laki (Jiwa) | Jumlah Penduduk Perempuan (Jiwa) | Total Penduduk (Jiwa) / Fitur Kepadatan | Klasifikasi Kepadatan Wilayah |
| :--- | :--- | :---: | :---: | :---: | :--- |
| 1 | Tambaksari | 106.512 | 108.454 | 214.966 | Sangat Tinggi |
| 2 | Sawahan | 93.421 | 95.272 | 188.693 | Sangat Tinggi |
| 3 | Kenjeran | 91.025 | 90.300 | 181.325 | Sangat Tinggi |
| 4 | Semampir | 87.219 | 85.450 | 172.669 | Sangat Tinggi |
| 5 | Wonokromo | 71.420 | 73.230 | 144.650 | Tinggi |
| 6 | Gubeng | 60.825 | 63.136 | 123.961 | Tinggi |
| 7 | Rungkut | 61.127 | 62.630 | 123.757 | Tinggi |
| 8 | Sukolilo | 54.892 | 55.665 | 110.557 | Tinggi |
| 9 | Krembangan | 54.120 | 54.907 | 109.027 | Tinggi |
| 10 | Sukomanunggal | 50.125 | 51.134 | 101.259 | Tinggi |
| 11 | Tegalsari | 45.190 | 46.824 | 92.014 | Sedang |
| 12 | Bubutan | 44.912 | 45.734 | 90.646 | Sedang |
| 13 | Tandes | 43.125 | 44.386 | 87.511 | Sedang |
| 14 | Simokerto | 43.012 | 43.885 | 86.897 | Sedang |
| 15 | Mulyorejo | 42.615 | 43.930 | 86.545 | Sedang |
| 16 | Wonocolo | 37.125 | 38.190 | 75.315 | Sedang |
| 17 | Pabean Cantikan | 37.210 | 38.105 | 75.315 | Sedang |
| 18 | Karang Pilang | 37.115 | 38.200 | 75.315 | Sedang |
| 19 | Wiyung | 35.120 | 36.485 | 71.605 | Sedang |
| 20 | Benowo | 34.125 | 35.813 | 69.938 | Sedang |
| 21 | Sambikerep | 31.420 | 32.358 | 63.778 | Rendah |
| 22 | Gunung Anyar | 30.825 | 31.657 | 62.482 | Rendah |
| 23 | Pakal | 29.412 | 30.559 | 59.971 | Rendah |
| 24 | Lakarsantri | 29.120 | 30.136 | 59.256 | Rendah |
| 25 | Dukuh Pakis | 28.012 | 28.695 | 56.707 | Rendah |
| 26 | Genteng | 26.012 | 26.912 | 52.924 | Rendah |
| 27 | Jambangan | 24.892 | 25.578 | 50.470 | Rendah |
| 28 | Asemrowo | 22.415 | 23.132 | 45.547 | Sangat Rendah |
| 29 | Bulak | 21.615 | 22.149 | 43.764 | Sangat Rendah |
| 30 | Gayungan | 20.125 | 21.164 | 41.289 | Sangat Rendah |

3. **Mekanisme Spasial Auto-Fill pada Antarmuka**:
   Untuk menghindari bias input data oleh pengguna, sistem dilengkapi dengan mekanisme *auto-fill* berbasis JavaScript pada halaman form input web. Ketika pengguna memilih nama `Kecamatan`, sistem mendeteksi *change event* dan mengambil jumlah penduduk asli dari kecamatan terkait dari pemetaan data kependudukan secara *real-time*, lalu mengisikannya ke kolom `Kepadatan Penduduk` secara otomatis. Penanganan eksepsi diterapkan untuk menyinkronkan penulisan spasial (seperti "Karang Pilang" dengan "Karangpilang") demi menjamin konsistensi format masukan model hingga 100%.

---

## 4.3 Pembangunan Model

Tahap pembangunan model dalam metodologi DSR berfokus pada arsitektur teknis pelatihan dan konfigurasi algoritma pembelajaran mesin untuk memprediksi target kontinu harga sewa properti per bulan.

### 4.3.1 Skema Enkoding dan Penskalaan Fitur
Sebelum model dilatih, pipa pemrosesan data menjalankan dua langkah transformasi matematika:
1. **Transformasi Kategorikal (Label Encoding)**: Variabel kategorikal bertipe string didekode menggunakan metode *Label Encoding* dari library `Scikit-learn`. Setiap kategori unik dipetakan ke sebuah nilai integer berurutan (0 hingga $n-1$) agar dapat diproses oleh struktur keputusan pohon.
2. **Penyelarasan Skala Fitur (Standardization)**: Seluruh fitur numerik kontinu ditransformasikan menjadi nilai standar $z$ menggunakan `StandardScaler` melalui rumus:
   $$z = \frac{x - \mu}{\sigma}$$
   Di mana $\mu$ melambangkan nilai rata-rata (*mean*) dari fitur, dan $\sigma$ melambangkan deviasi standar (*standard deviation*). Langkah ini penting untuk mempercepat proses konvergensi optimalisasi gradien algoritma boosting (*XGBoost* dan *CatBoost*).

### 4.3.2 Skenario Partisi Dataset (Train-Test Split)
Untuk memvalidasi performa model secara objektif, dataset dibagi menjadi dua bagian terpisah dengan proporsi persentase 80% untuk data pelatihan (*training data*) dan 20% untuk data pengujian (*testing data*). Skenario ini menghasilkan 800 sampel latih dan 201 sampel uji independen untuk masing-masing tipe properti (tanah dan bangunan).

### 4.3.3 Pembangunan Model Ensemble (RMSE Weighted Voting Regressor)
Tahap pembangunan model pada penelitian ini dirancang menggunakan metode *Ensemble Learning* yang dikombinasikan melalui pembobotan berbasis tingkat kesalahan (*RMSE Weighted Voting Regressor*). Pendekatan ini merupakan salah satu kontribusi utama dalam rancangan artefak prediktif ini, yang dikembangkan untuk mengatasi keterbatasan model regresi tunggal dalam memprediksi harga sewa properti Surabaya yang memiliki heterogenitas tinggi. Pembangunan model dirinci secara mendalam sebagai berikut:

#### A. Spesifikasi Teknis dan Parameter Base Learners (Model Dasar)
Sistem menggunakan tiga algoritma regresi berbasis pohon keputusan (*Tree-based Regressors*) sebagai model dasar karena kemampuannya dalam memodelkan hubungan non-linear antar-variabel properti tanpa memerlukan asumsi normalitas:
1. **Random Forest Regressor ($M_1$)**: Berjalan dengan paradigma *bagging* yang membangun 100 pohon keputusan acak. Penggunaan parameter `n_jobs=-1` diatur agar proses komputasi memanfaatkan seluruh inti prosesor (*CPU cores*) yang tersedia untuk mempercepat waktu eksekusi.
   $$\text{RF Configuration: } n\_estimators=100, random\_state=42, n\_jobs=-1$$
2. **XGBoost Regressor ($M_2$)**: Berjalan dengan paradigma *gradient boosting* step-wise. Algoritma ini meminimalkan bias prediksi melalui optimasi fungsi objektif dengan regularisasi terintegrasi untuk mencegah *overfitting*.
   $$\text{XGB Configuration: } n\_estimators=100, learning\_rate=0.3, max\_depth=6, random\_state=42$$
3. **CatBoost Regressor ($M_3$)**: Dikembangkan khusus untuk menangani fitur kategorikal nominal (seperti nama kecamatan dan jenis zona) tanpa memicu kebocoran target (*target leakage*). ordered target encoding native diaktifkan secara otomatis.
   $$\text{CatBoost Configuration: } iterations=100, random\_state=42, verbose=\text{False}$$

#### B. Pembentukan 7 Konfigurasi Sub-Ensemble
Dari 3 model dasar di atas, sistem membentuk 7 konfigurasi ($C_1$ hingga $C_7$). Pembentukan ini bertujuan untuk mengevaluasi apakah penggabungan model tertentu dapat menghasilkan performa yang lebih stabil dibandingkan model tunggal:
1. **Konfigurasi 1 ($C_1$ - RF)**: Model estimator tunggal Random Forest. Sangat tangguh terhadap *outliers* karena rata-rata pohon mengurangi varians.
2. **Konfigurasi 2 ($C_2$ - XGB)**: Model estimator tunggal XGBoost. Sangat cepat dalam konvergensi data numerik kontinu.
3. **Konfigurasi 3 ($C_3$ - Cat)**: Model estimator tunggal CatBoost. Sangat akurat dalam menangani variabel kategorikal string.
4. **Konfigurasi 4 ($C_4$ - RF+XGB)**: Model ensemble gabungan RF (bagging) dan XGBoost (boosting) secara rata-rata aritmetika:
   $$\hat{y}_{C4} = \frac{\hat{y}_{RF} + \hat{y}_{XGB}}{2}$$
5. **Konfigurasi 5 ($C_5$ - RF+Cat)**: Model ensemble gabungan RF dan CatBoost:
   $$\hat{y}_{C5} = \frac{\hat{y}_{RF} + \hat{y}_{Cat}}{2}$$
6. **Konfigurasi 6 ($C_6$ - XGB+Cat)**: Model ensemble gabungan dua arsitektur boosting:
   $$\hat{y}_{C6} = \frac{\hat{y}_{XGB} + \hat{y}_{Cat}}{2}$$
7. **Konfigurasi 7 ($C_7$ - RF+XGB+Cat)**: Model ensemble gabungan seluruh estimator dasar (kombinasi penuh):
   $$\hat{y}_{C7} = \frac{\hat{y}_{RF} + \hat{y}_{XGB} + \hat{y}_{Cat}}{3}$$

#### C. Justifikasi Akademis Pemilihan RMSE-Weighted Voting
Penggunaan rata-rata sederhana (*Simple Average Voting*) sering kali tidak optimal jika salah satu konfigurasi menghasilkan kesalahan yang sangat tinggi, karena error tersebut akan menarik turun performa ensemble secara keseluruhan. Oleh karena itu, penelitian ini menerapkan **RMSE-Weighted Voting**. 

Dengan metode ini, setiap konfigurasi diberikan bobot kontribusi ($w_i$) yang dihitung berdasarkan kebalikan dari nilai *Root Mean Squared Error* ($RMSE_i$) masing-masing konfigurasi pada data validasi. Konfigurasi dengan error lebih kecil akan mendapatkan bobot yang lebih besar, sedangkan konfigurasi dengan error besar akan diredam kontribusinya:
$$w_i = \frac{1}{\text{RMSE}_i}$$
$$\hat{y}_{final} = \frac{\sum_{i=1}^{7} w_i \times \hat{y}_i}{\sum_{i=1}^{7} w_i}$$

```mermaid
graph TD
    A[Dataset Uji / Testing Dataset] --> B1[RF]
    A --> B2[XGB]
    A --> B3[Cat]
    
    B1 -.-> C1[C1: RF]
    B2 -.-> C2[C2: XGB]
    B3 -.-> C3[C3: Cat]
    
    B1 -.-> C4[C4: RF-XGB]
    B2 -.-> C4
    
    B1 -.-> C5[C5: RF-Cat]
    B3 -.-> C5
    
    B2 -.-> C6[C6: XGB-Cat]
    B3 -.-> C6
    
    B1 -.-> C7[C7: RF-XGB-Cat]
    B2 -.-> C7
    B3 -.-> C7
    
    C1 --> H[RMSE Weighted Voting Regressor]
    C2 --> H
    C3 --> H
    C4 --> H
    C5 --> H
    C6 --> H
    C7 --> H
    
    H --> I[Prediksi Akhir: Y-hat]
```
*Gambar 4.1 Struktur Alur Penggabungan RMSE Weighted Voting Regressor dengan 7 Konfigurasi*

#### D. Detail Aliran Komputasi Pipeline Retraining Otomatis
Secara arsitektural, proses pembobotan ini diintegrasikan langsung ke dalam pipeline otomatisasi yang diorkestrasi oleh Apache Airflow:
1. **Perhitungan Bobot Dinamis**: Ketika task `train_models` dijalankan oleh Airflow, sistem melakukan pembagian data latih (80%) secara acak menjadi sub-data latih untuk pelatihan model dan data validasi (*Single Split Validation*) untuk mengevaluasi kesalahan prediksi. Nilai RMSE dihitung pada subset data validasi tersebut untuk setiap konfigurasi $C_i$.
2. **Penyimpanan Nilai Bobot**: Nilai RMSE beserta bobot hasil kalkulasi ($w_1$ hingga $w_7$) disimpan ke dalam metadata model dengan format JSON (`model_metadata.json`) yang menyertai penyimpanan biner model `.pkl`.
3. **Proses Inferensi Real-time**: Ketika pengguna mengirimkan input melalui aplikasi web Flask, modul `PredictionSystem` akan mengambil prediksi individu dari ke-7 konfigurasi tersebut secara simultan. Sistem kemudian memuat berkas `model_metadata.json` untuk mengekstrak bobot $w_i$ aktif, lalu menghitung rata-rata tertimbang secara instan untuk mengeluarkan rekomendasi harga sewa final. Proses ini memastikan model prediktif selalu beradaptasi dengan karakteristik data transaksi properti terbaru tanpa intervensi kode manual.

*Catatan: Sesuai sistematika DSR, hasil pengujian akurasi metrik evaluasi model (RMSE, MAE, MAPE, dan R²) secara empiris pada data uji independen (20%) serta visualisasi demonstrasi antarmuka dashboard disajikan dan dibahas secara mendalam pada Bab V (Analisis dan Pembahasan).*
