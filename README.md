# AI untuk Sistem Instrumentasi

Kumpulan dokumen dan program hasil kerja untuk proyek **"AI untuk Sistem Instrumentasi"**: tinjauan pustaka metode kecerdasan buatan untuk diagnosis mesin, program diagnosis bearing berbasis JST dan logika fuzzy (MATLAB dan Python), serta penerapannya pada pemantauan vibrasi bearing motor kompresor Ingersoll-Rand SSR M200-LV/M250-LV.

Penulis: Lucky Andoyo Widyasto (NRP 6009251009) dan Agus Riyadi (NRP 6009242005)

## Dokumen

| No | Dokumen | Tanggal | Ringkasan |
| --- | --- | --- | --- |
| 01 | [Tinjauan Pustaka: Kecerdasan Buatan untuk Sistem Instrumentasi](docs/01%20Tinjauan%20Pustaka%20Kecerdasan%20Buatan%20untuk%20Sistem%20Instrumentasi.docx) | 25 Nov 2026 | Landasan teori (fuzzy, JST, ANFIS, deep learning, pengolahan sinyal), konteks energi Indonesia, kajian 19 penelitian 2021–2026, celah penelitian, dan arah final project |
| 02 | [FMECA & Maintenance Plan Vibrasi Bearing Motor Kompresor IR SSR M200-LV/M250-LV](docs/02%20FMECA%20dan%20Maintenance%20Plan%20Vibrasi%20Bearing%20M200-LV%20M250-LV.docx) | 1 Des 2026 | FMECA 11 mode kegagalan bearing (RPN sebelum/sesudah) dan rencana perawatan berbasis kondisi dengan vibrasi |
| 03 | [Manual Book Spreadsheet FMECA & Maintenance Plan Vibrasi Bearing M200-LV](docs/03%20Manual%20Book%20Spreadsheet%20FMECA%20Vibrasi%20Bearing%20M200-LV.docx) | 1 Des 2026 | Panduan pemakaian workbook FMECA: pengisian awal, log pengukuran mingguan, status alarm, dan review 6 bulanan |
| 04 | [Panduan Diagnosis Vibrasi Bearing Motor – Kompresor IR SSR M250](docs/04%20Panduan%20Diagnosis%20Vibrasi%20Bearing%20Motor%20Kompresor%20IR%20SSR%20M250.docx) | 26 Nov 2026 | Frekuensi cacat bearing, titik ukur dan setting alat, batas ISO 20816-3, signature per tahap kerusakan, akar penyebab, dan tindakan |
| 05 | [Laporan Final Project: Diagnosis Bearing JST–Fuzzy](docs/05%20Laporan%20FP%20Diagnosis%20Bearing%20JST-Fuzzy.docx) | 28 Nov 2026 | Laporan FP (BAB I–V): model simulasi, fitur, rancangan JST/Mamdani/ANFIS, hasil MATLAB, pembahasan. Bagian GUI dan adaptasi masih menggambarkan versi 1 dan sedang direvisi |

Pendukung: [ilustrasi kompresor & posisi bearing DE/NDE](docs/gambar/ilustrasi_kompresor_bearing_DE_NDE.png) · [daftar rujukan dan DOI](docs/Daftar%20Rujukan%20dan%20DOI.txt)

## Slide presentasi

| File | Isi |
| --- | --- |
| [`slides/Presentasi_FP_Diagnosis_Bearing.pptx`](slides/Presentasi_FP_Diagnosis_Bearing.pptx) (+ `.ppt`) | Presentasi akhir, 22 slide: latar belakang, metode, pembagian tugas, alur pekerjaan, rancangan & hasil JST (Lucky) serta fuzzy (Agus), uji terintegrasi, GUI, adaptasi ke kompresor, kesimpulan |
| [`slides/Presentasi_Progress_FP_Diagnosis_Bearing.pptx`](slides/Presentasi_Progress_FP_Diagnosis_Bearing.pptx) (+ `.ppt`) | Presentasi progress, 18 slide: konsep rancangan tanpa hasil |

## Program

Sistem diagnosis kerusakan bearing motor induksi berbasis integrasi JST dan logika fuzzy (FP MK Kecerdasan Buatan untuk Instrumentasi, TF195S13, Teknik Fisika ITS). JST mengklasifikasi kondisi bearing (Normal, Outer Race, Inner Race, Ball), sedangkan FIS Mamdani dan ANFIS mengestimasi tingkat keparahan.

| Folder | Isi | Cara menjalankan |
| --- | --- | --- |
| [`matlab/`](matlab) | Program utama (versi 2): simulasi sinyal vibrasi bearing, analisis envelope, ekstraksi 10 fitur, JST, FIS Mamdani (27 aturan), ANFIS, dan GUI `BearingDiagnosisApp` tiga tab (diagnosis tunggal, batch data lapangan, profil mesin). Berbasis profil mesin (`CWRU_6205`, `KOMPRESOR_M250`), dengan impor data CSI, kalibrasi baseline, dan latih ulang | MATLAB R2020b+ dengan Deep Learning Toolbox dan Fuzzy Logic Toolbox: jalankan `main_bearing_fd`, lalu `BearingDiagnosisApp`. Detail di [`matlab/README.txt`](matlab/README.txt); langkah setelah data lapangan tersedia di [`matlab/PANDUAN_DATA_LAPANGAN.txt`](matlab/PANDUAN_DATA_LAPANGAN.txt) |
| [`python/`](python) | Notebook Colab versi 2 (`FP_Diagnosis_Bearing_Python.ipynb`) dengan algoritma dan profil mesin yang sama: validasi silang hasil MATLAB, diagnosis batch, dan kalibrasi. Skrip `bearing_ref.py` adalah versi 1 (khusus SKF 6205) | Google Colab: unggah notebook lalu *Runtime → Run all*. Detail di [`python/README.txt`](python/README.txt) |

Ringkasan hasil MATLAB pada data uji (180 sinyal, `rng(42)`, dari [`matlab/hasil/ringkasan_hasil.txt`](matlab/hasil/ringkasan_hasil.txt)):

| Model | Hasil |
| --- | --- |
| JST (klasifikasi 4 kondisi) | Akurasi uji 98,33% |
| FIS Mamdani (severity) | RMSE 9,29; r 0,976; akurasi kategori 76,1% |
| ANFIS (severity) | RMSE 4,30; r 0,992; akurasi kategori 88,9% |
| Fusi Mamdani + ANFIS | RMSE 5,87; r 0,988; akurasi kategori 86,1% |

## Struktur

```
AI-Sistem-Instrumentasi/
├── README.md
├── docs/                          dokumen .docx (01–05), gambar/, daftar rujukan
├── slides/                        presentasi akhir dan progress (.pptx, .ppt)
├── matlab/                        program MATLAB (versi 2)
│   ├── main_bearing_fd.m          program utama (memanggil latih_model untuk CWRU_6205)
│   ├── latih_model.m              pelatihan, evaluasi, grafik untuk profil apa pun
│   ├── BearingDiagnosisApp.m      GUI tiga tab
│   ├── bearing_params.m           profil mesin (geometri bearing, rpm, fs, kalibrasi)
│   ├── batch_diagnosis.m, kalibrasi_baseline.m, import_vibration_data.m, ...
│   ├── PANDUAN_DATA_LAPANGAN.txt  langkah adaptasi setelah data CSI tersedia
│   ├── contoh_data_lapangan/      11 file contoh SINTETIS untuk menguji impor & batch
│   ├── model_bearing.mat          model terlatih (run versi 1)
│   └── hasil/                     grafik PNG, file .fis, dataset fitur, ringkasan
└── python/                        notebook Colab versi 2 + implementasi referensi
    ├── FP_Diagnosis_Bearing_Python.ipynb
    ├── contoh_data_lapangan.zip
    ├── bearing_ref.py, figs_extra.py, verifikasi_hasil_matlab.py
    └── hasil/                     grafik PNG dan metrics.json
```

## Catatan

- Versi terbaru tiap dokumen tetap ada di Claude Docs; file di repo ini adalah salinan per 8 Desember 2026.
- Referensi (artikel jurnal, buku teks, dan manual kompresor) tidak disertakan di repo ini karena hak ciptanya milik penerbit.
- Nilai yang ditandai "asumsi" di dokumen 02–04 (daya motor, rpm, tipe bearing) perlu dicek terhadap nameplate motor sebelum dipakai.
- Hasil di `matlab/hasil` berasal dari run MATLAB program versi 1. Program versi 2 dirancang agar profil `CWRU_6205` menghasilkan angka yang sama persis; bandingkan `hasil/ringkasan_hasil.txt` setelah menjalankan `main_bearing_fd` versi 2 dengan `matlab/ringkasan_hasil_run1_25Nov2026.txt`.
- File di `contoh_data_lapangan` adalah data **sintetis** dari model simulasi, hanya untuk menguji alur impor dan batch, bukan hasil pengukuran.
- Profil `KOMPRESOR_M250` masih menunggu data bearing (tipe/geometri dari pelat nama) dan pengukuran CSI.
