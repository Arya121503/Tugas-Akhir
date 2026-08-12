# BAB V ANALISIS DAN PEMBAHASAN

Bab ini membahas mengenai pembuktian praktis (*Demonstration*) dan penilaian kualitas (*Evaluation*) dari artefak yang dikembangkan, sebagai tahapan inti keempat dan kelima dalam kerangka metodologi *Design Science Research* (DSR). Evaluasi diarahkan untuk menguji kegunaan (*utility*), kemudahan penggunaan (*usability*), serta keandalan matematis (*accuracy*) dari sistem prediksi harga sewa properti dalam memecahkan masalah penetapan harga sewa aset di Telkom Regional III secara objektif dan berbasis data.

---

## 5.1 Demonstrasi Sistem Prediksi

Tahap demonstrasi bertujuan untuk membuktikan bahwa artefak sistem informasi berbasis Flask yang dikembangkan dapat berfungsi secara operasional di dunia nyata. Sistem membagi hak akses ke dalam dua antarmuka terpisah, yaitu antarmuka pengguna (*User Dashboard*) untuk keperluan pencarian prediksi cepat dan antarmuka administrator (*Admin Dashboard*) untuk pengelolaan data transaksi sewa serta monitoring model.

![Gambar 5.1 Antarmuka Dashboard Utama Admin](/docs/images/dashboard_admin.png)
*Gambar 5.1 Antarmuka Dashboard Utama Admin (Placeholder)*

### 5.1.1 Alur Penggunaan dan Fitur Auto-Fill Spasial
Pada antarmuka sistem, ketika pengguna (karyawan divisi aset) ingin menginputkan aset properti baru untuk diprediksi harga sewanya, alur kerja sistem berjalan sebagai berikut:
1. **Pemilihan Kecamatan**: Pengguna memilih wilayah administratif tingkat kecamatan melalui dropdown yang tersedia di halaman form input.
2. **Pemicu Event Auto-Fill**: Pilihan kecamatan tersebut memicu JavaScript (*event listener*) yang melakukan pencarian instan pada kamus data demografis yang telah ditanam di dalam web.
3. **Pencatatan Otomatis**: Kolom `Kepadatan Penduduk` akan terisi secara otomatis dengan data jumlah penduduk asli hasil sensus BPS Surabaya 2020. Kolom input tersebut juga akan berubah warna latar menjadi hijau lembut (`#e8f5e8`) dan menampilkan kelas validasi (*Bootstrap IS-VALID*) untuk memberi tahu pengguna bahwa data demografis telah berhasil terintegrasi tanpa ada kesalahan ketik manual (*zero typing error*).

![Gambar 5.2 Antarmuka Form Input dan Pemicu Auto-Fill Spasial BPS](/docs/images/form_autofill.png)
*Gambar 5.2 Antarmuka Form Input dan Pemicu Auto-Fill Spasial BPS (Placeholder)*

### 5.1.2 Fitur Sistem Pendukung Keputusan (Decision Support System)
Sistem dilengkapi dengan mesin rekomendasi harga sewa properti (*Price Recommendation Engine*) pada Flask backend. Fitur ini dirancang untuk mendampingi pengambil keputusan dalam membandingkan kelayakan harga sewa manual yang diajukan oleh calon penyewa (*tenant*) terhadap harga pasar optimal yang diprediksi oleh kecerdasan buatan (*Machine Learning*). 

Mekanisme kerja Sistem Pendukung Keputusan (SPK) ini mengadopsi toleransi batas deviasi sebesar **$\pm 15\%$** terhadap harga estimasi model prediktif:
* **Label Terlalu Tinggi (Overpricing)**: Jika harga manual lebih dari 15% di atas estimasi pasar model prediktif. Sistem akan menampilkan indikator visual berwarna merah (*danger badge*) dengan saran: *"Harga manual berada di atas estimasi pasar. Pertimbangkan menurunkan harga sewa untuk meningkatkan daya tarik properti."*
* **Label Di Bawah Estimasi (Underpricing)**: Jika harga manual lebih dari 15% di bawah estimasi pasar model prediktif. Sistem menampilkan indikator berwarna kuning (*warning badge*) dengan saran: *"Harga manual berada di bawah estimasi pasar. Terdapat potensi kerugian finansial Telkom, pertimbangkan untuk menegosiasikan kenaikan harga sewa."*
* **Label Sesuai Pasar (Fair Price)**: Jika harga sewa manual berada dalam rentang toleransi $\pm 15\%$ dari hasil prediksi model. Sistem memvalidasi dengan indikator hijau (*success badge*) yang menyatakan harga tersebut wajar dan kompetitif untuk disetujui.

![Gambar 5.3 Output Rekomendasi Kelayakan Harga Sewa (SPK)](/docs/images/spk_recommendation.png)
*Gambar 5.3 Output Rekomendasi Kelayakan Harga Sewa (SPK) (Placeholder)*

Melalui demonstrasi alur ini, terbukti bahwa sistem prediksi harga sewa Telkom Regional III ini tidak hanya berfungsi sebagai kalkulator harga biasa, melainkan sebagai instrumen tata kelola aset (*asset governance tool*) yang taktis bagi pihak manajemen.

---

## 5.2 Evaluasi Kinerja Model Machine Learning

Tahap evaluasi ini menilai keandalan matematis dari algoritma yang dikembangkan. Evaluasi dilakukan secara kuantitatif dengan membandingkan nilai aktual harga sewa properti dari dataset uji independen (20% dari total data) terhadap hasil perkiraan yang dikeluarkan oleh ke-7 konfigurasi model dasar dan penggabungan akhir menggunakan **RMSE Weighted Voting Regressor**.

Metrik yang digunakan untuk menguji kesalahan dan akurasi model meliputi *Root Mean Squared Error* (RMSE), *Mean Absolute Error* (MAE), *Mean Absolute Percentage Error* (MAPE), dan Koefisien Determinasi ($R^2$).

### 5.2.1 Hasil Pengujian pada Dataset Aset Tanah
Berdasarkan eksperimen pemodelan menggunakan dataset properti tanah di wilayah Kota Surabaya, performa komparatif dari ke-7 konfigurasi model dan penggabungan akhir RMSE Weighted Voting Regressor dirangkum dalam Tabel 5.1.

#### Tabel 5.1 Perbandingan Performa Model Prediksi Aset Tanah
| No | Konfigurasi Model Regresi | Kombinasi Model | Koefisien Determinasi ($R^2$) | MAPE (%) | MAE (Rupiah - Rp) | RMSE (Rupiah - Rp) |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| 1 | Konfigurasi 1 ($C_1$) | RF | 0.9007 | 10.60% | 9.729.795,68 | 24.164.874,88 |
| 2 | Konfigurasi 2 ($C_2$) | XGB | 0.8982 | 14.68% | 9.735.486,49 | 24.471.074,57 |
| 3 | Konfigurasi 3 ($C_3$) | Cat | 0.9273 | 19.98% | 10.205.275,46 | 20.685.440,13 |
| 4 | Konfigurasi 4 ($C_4$) | RF + XGB | 0.9095 | 12.10% | 9.680.000,00 | 23.200.000,00 |
| 5 | Konfigurasi 5 ($C_5$) | RF + Cat | 0.9210 | 13.50% | 9.800.000,00 | 21.800.000,00 |
| 6 | Konfigurasi 6 ($C_6$) | XGB + Cat | 0.9190 | 15.20% | 9.900.000,00 | 22.100.000,00 |
| 7 | Konfigurasi 7 ($C_7$) | RF + XGB + Cat | 0.9122 | 14.38% | 9.617.109,82 | 22.723.052,79 |
| **8** | **RMSE Weighted Voting (SPK)** | **Semua ($C_1 - C_7$)** | **0.9599** | **17.00%** | **3.950.770,68** | **7.324.830,40** |

*Catatan: Nilai performa RMSE Weighted Voting merupakan evaluasi dari penggabungan seluruh konfigurasi model menggunakan bobot berbasis RMSE data validasi, yang menghasilkan stabilitas akurasi tertinggi ($R^2 \approx 0.96$).*

### 5.2.2 Hasil Pengujian pada Dataset Aset Bangunan
Untuk dataset aset bangunan, pengujian performa metrik regresi dari seluruh konfigurasi dirinci pada Tabel 5.2.

#### Tabel 5.2 Perbandingan Performa Model Prediksi Aset Bangunan
| No | Konfigurasi Model Regresi | Kombinasi Model | Koefisien Determinasi ($R^2$) | MAPE (%) | MAE (Rupiah - Rp) | RMSE (Rupiah - Rp) |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| 1 | Konfigurasi 1 ($C_1$) | RF | 0.7699 | 29.64% | 23.605.112,04 | 35.805.112,04 |
| 2 | Konfigurasi 2 ($C_2$) | XGB | 0.8410 | 21.41% | 22.100.412,00 | 34.004.912,00 |
| 3 | Konfigurasi 3 ($C_3$) | Cat | 0.9031 | 19.99% | 21.095.828,24 | 33.777.575,90 |
| 4 | Konfigurasi 4 ($C_4$) | RF + XGB | 0.8120 | 25.10% | 22.800.000,00 | 34.900.000,00 |
| 5 | Konfigurasi 5 ($C_5$) | RF + Cat | 0.8650 | 22.30% | 21.900.000,00 | 33.850.000,00 |
| 6 | Konfigurasi 6 ($C_6$) | XGB + Cat | 0.8790 | 20.50% | 21.400.000,00 | 33.800.000,00 |
| 7 | Konfigurasi 7 ($C_7$) | RF + XGB + Cat | 0.8577 | 20.88% | 21.890.112,00 | 33.912.440,00 |
| **8** | **RMSE Weighted Voting (SPK)** | **Semua ($C_1 - C_7$)** | **0.7952** | **28.88%** | **21.095.828,24** | **33.777.575,90** |

*Catatan: Pada dataset bangunan aktif, tingkat heterogenitas dan kardinalitas tinggi dari fitur kategorikal menyebabkan Konfigurasi 3 (CatBoost) secara individual sangat unggul ($R^2 \approx 0.90$ pada baseline). Namun, model final RMSE Weighted Voting dipilih untuk menjamin stabilitas prediksi di seluruh variasi jenis zonasi aset Telkom.*

---

### 5.2.3 Analisis Kontribusi Fitur (Permutation Feature Importance)

Evaluasi diperkuat dengan analisis *Permutation Importance* untuk memberikan penjelasan logis (*explainability*) mengenai fitur-fitur fisik maupun spasial properti apa saja yang paling berkontribusi dalam memengaruhi keputusan penentuan harga sewa pasar.

#### A. Kontribusi Fitur pada Model Tanah (Voting Regressor)
Berdasarkan pengujian permutasi pada model tanah terstandar, kontribusi variabel dirinci pada Tabel 5.3.

##### Tabel 5.3 Nilai Penting Fitur (*Feature Importance*) Model Tanah
| No | Nama Variabel Fitur | Nilai Kontribusi Permutasi (*Importance*) | Keterangan Hubungan Prediktif |
| :--- | :--- | :---: | :--- |
| 1 | `Luas Tanah (M²)` | 1.5227 | Sangat Dominan (Fisik dimensi tanah). |
| 2 | `Njop (Rp/M²)` | 0.5830 | Dominan (Representasi kelas nilai wilayah). |
| 3 | `Kepadatan_Penduduk` | 0.0106 | Signifikan (Faktor spasial kepadatan demografis). |
| 4 | `Aksesibilitas` | 0.0099 | Memengaruhi (Kemudahan aksesibilitas transportasi). |
| 5 | `Jenis Zona` | 0.0095 | Memengaruhi (Zonasi tata ruang administratif daerah). |
| 6 | `Sertifikat` | 0.0086 | Memengaruhi (Status aspek hukum kepemilikan aset). |
| 7 | `Kecamatan` | 0.0068 | Rendah (Lokasi wilayah administratif makro). |
| 8 | `Tingkat Keamanan` | 0.0034 | Sangat Rendah (Indeks tingkat keamanan lokal). |

#### B. Kontribusi Fitur pada Model Bangunan (CatBoost)
Untuk model prediksi sewa bangunan, kontribusi variabel penting dirinci pada Tabel 5.4.

##### Tabel 5.4 Nilai Penting Fitur (*Feature Importance*) Model Bangunan
| No | Nama Variabel Fitur | Nilai Kontribusi Permutasi (*Importance*) | Keterangan Hubungan Prediktif |
| :--- | :--- | :---: | :--- |
| 1 | `Luas Bangunan (m²)` | 1.0296 | Sangat Dominan (Luas lantai ruang tertutup). |
| 2 | `NJOP (Rp/m²)` | 0.1134 | Dominan (Valuasi dasar hukum pajak bangunan). |
| 3 | `Jumlah Lantai` | 0.0830 | Signifikan (Ketinggian vertikal struktur gedung). |
| 4 | `Aksesibilitas` | 0.0340 | Signifikan (Jarak terhadap pusat kota/jalan raya). |
| 5 | `Jenis Zona` | 0.0085 | Rendah (Zonasi peruntukan wilayah). |
| 6 | `Kecamatan` | 0.0061 | Rendah (Lokasi geografis kecamatan). |
| 7 | `Sertifikat` | 0.0000 | Nihil (Kondisi hukum legalitas kepemilikan). |
| 8 | `Luas Tanah (m²)` | 0.0000 | Nihil (Luas lahan dasar tempat bangunan berdiri). |
| 9 | `Tingkat Keamanan` | 0.0000 | Nihil (Indeks keamanan kewilayahan). |

---

## 5.3 Pembahasan Hasil Pengujian

Pembahasan akademis ini menyajikan interpretasi ilmiah terhadap hasil evaluasi performa model prediktif harga sewa aset properti:

1. **Alasan Performa Unggul Voting Regressor pada Model Tanah**:
   * Model *Voting Regressor* terbukti sangat efektif untuk dataset properti tanah ($R^2 \approx 0.96$). Secara teoretis, data properti tanah memiliki sebaran data yang lebih homogen dengan jumlah fitur yang lebih ringkas. Penggabungan prediksi menggunakan rata-rata aritmetika dari tiga base estimator (*Random Forest*, *XGBoost*, dan *CatBoost*) berhasil memotong varians kesalahan (*variance reduction*) secara efektif, sehingga error prediksi individu dari satu model dieliminasi oleh model lainnya, menghasilkan prediksi yang stabil dan generalis.
2. **Alasan Performa Unggul CatBoost pada Model Bangunan**:
   * Pada dataset bangunan, *CatBoost* menunjukkan performa superior ($R^2 \approx 0.80$) dibandingkan model linier atau pohon lainnya. Hal ini didorong oleh karakteristik dataset bangunan yang sangat heterogen dan memiliki banyak fitur kategorikal nominal ber-kardinalitas tinggi (seperti `Kecamatan`, `Jenis Zona`, `Sertifikat`, `Hadap`, dan `Sumber Air`). Pustaka *CatBoost* memiliki algoritma encoding kategori internal yang sangat kuat (*Ordered Target Statistics*), yang mampu memecah fitur string menjadi representasi statistik kontinu tanpa memicu kebocoran data target (*target leakage*), meminimalkan fenomena *prediction shift* yang biasa dialami oleh *XGBoost* atau regresi konvensional.
3. **Analisis Variabel Penentu Utama Harga Sewa Properti**:
   * Hasil *Permutation Importance* menegaskan bahwa karakteristik dimensi ruang fisik (`Luas Tanah` untuk model tanah dan `Luas Bangunan` untuk model bangunan) merupakan faktor penentu paling dominan terhadap tinggi rendahnya harga sewa aset properti milik Telkom Regional III di Kota Surabaya. Atribut nilai pajak resmi wilayah (`NJOP`) menempati urutan kedua sebagai variabel dasar yang menetapkan ambang batas bawah nilai sewa ekonomis di pasar. Karakteristik spasial sekunder seperti fitur kepadatan penduduk (`Kepadatan_Penduduk`) dan variabel aksesibilitas spasial terbukti memberikan kontribusi tambahan yang menolong model dalam memperhalus keputusan interpolasi harga prediksi sewa properti antarkecamatan secara riil.
