# AI untuk Sistem Instrumentasi

Kumpulan dokumen dan program hasil kerja untuk proyek **"AI untuk Sistem Instrumentasi"**: tinjauan pustaka metode kecerdasan buatan untuk diagnosis mesin, program diagnosis bearing berbasis JST dan logika fuzzy (MATLAB dan Python), serta penerapannya pada pemantauan vibrasi bearing motor kompresor Ingersoll-Rand SSR M200-LV/M250-LV.

Penulis: Lucky Andoyo

## Dokumen

| No | Dokumen | Tanggal | Ringkasan |
| --- | --- | --- | --- |
| 01 | [Tinjauan Pustaka: Kecerdasan Buatan untuk Sistem Instrumentasi](docs/01%20Tinjauan%20Pustaka%20Kecerdasan%20Buatan%20untuk%20Sistem%20Instrumentasi.docx) | 25 Nov 2026 | Landasan teori (fuzzy, JST, ANFIS, deep learning, pengolahan sinyal), konteks energi Indonesia, kajian 19 penelitian 2021–2026, celah penelitian, dan arah final project |
| 02 | [FMECA & Maintenance Plan Vibrasi Bearing Motor Kompresor IR SSR M200-LV/M250-LV](docs/02%20FMECA%20dan%20Maintenance%20Plan%20Vibrasi%20Bearing%20M200-LV%20M250-LV.docx) | 1 Des 2026 | FMECA 11 mode kegagalan bearing (RPN sebelum/sesudah) dan rencana perawatan berbasis kondisi dengan vibrasi |
| 03 | [Manual Book Spreadsheet FMECA & Maintenance Plan Vibrasi Bearing M200-LV](docs/03%20Manual%20Book%20Spreadsheet%20FMECA%20Vibrasi%20Bearing%20M200-LV.docx) | 1 Des 2026 | Panduan pemakaian workbook FMECA: pengisian awal, log pengukuran mingguan, status alarm, dan review 6 bulanan |
| 04 | [Panduan Diagnosis Vibrasi Bearing Motor – Kompresor IR SSR M250](docs/04%20Panduan%20Diagnosis%20Vibrasi%20Bearing%20Motor%20Kompresor%20IR%20SSR%20M250.docx) | 26 Nov 2026 | Frekuensi cacat bearing, titik ukur dan setting alat, batas ISO 20816-3, signature per tahap kerusakan, akar penyebab, dan tindakan |

## Program

Sistem diagnosis kerusakan bearing motor induksi berbasis integrasi JST dan logika fuzzy (FP MK Kecerdasan Buatan untuk Instrumentasi, TF195S13, Teknik Fisika ITS). JST mengklasifikasi kondisi bearing (Normal, Outer Race, Inner Race, Ball), sedangkan FIS Mamdani dan ANFIS mengestimasi tingkat keparahan.

| Folder | Isi | Cara menjalankan |
| --- | --- | --- |
| [`matlab/`](matlab) | Program utama: simulasi sinyal vibrasi bearing SKF 6205, analisis envelope, ekstraksi 10 fitur, JST, FIS Mamdani (27 aturan), ANFIS, dan GUI `BearingDiagnosisApp` | MATLAB R2020b+ dengan Deep Learning Toolbox dan Fuzzy Logic Toolbox: jalankan `main_bearing_fd`, lalu `BearingDiagnosisApp`. Detail di [`matlab/README.txt`](matlab/README.txt) |
| [`python/`](python) | Implementasi referensi dengan algoritma dan parameter yang sama, untuk validasi silang hasil MATLAB | Python 3 + NumPy, SciPy, scikit-learn, Matplotlib: `python3 bearing_ref.py hasil`. Detail di [`python/README.txt`](python/README.txt) |
| [`streamlit/`](streamlit) | Dashboard web diagnosis getaran kompresor IR M200-LV/M250-LV (data gaya CSI 2140): fuzzy Mamdani + JST untuk 9 kondisi (normal, unbalance, misalignment, looseness, bearing outer/inner race, gear, rotor airend, elektrik), tingkat keparahan, zona ISO 10816-3, unggah file spektrum/PeakVue | `pip install -r streamlit/requirements.txt` lalu `streamlit run streamlit/app.py`. Deploy online: Streamlit Community Cloud, *Main file path* `streamlit/app.py`. Detail di [`streamlit/README.md`](streamlit/README.md) |
| [`dataset_csi_simulasi/`](dataset_csi_simulasi) | Generator dataset getaran **simulasi** gaya CSI 2140 untuk M200-LV/M250-LV (spektrum 6400 lines, PeakVue, 11 titik ukur, 9 kelas) beserta dokumentasi asumsi | `python3 dataset_csi_simulasi/generate_irm_csi.py M250` (atau `M200`). Detail di [`README_dataset_M200LV.md`](dataset_csi_simulasi/README_dataset_M200LV.md) |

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
├── docs/                      dokumen .docx (01–04)
├── matlab/                    program MATLAB
│   ├── main_bearing_fd.m      program utama (pelatihan, evaluasi, grafik)
│   ├── BearingDiagnosisApp.m  GUI simulator diagnosis
│   ├── ...                    fungsi pendukung (sinyal, envelope, fitur, FIS)
│   ├── model_bearing.mat      model terlatih
│   └── hasil/                 grafik PNG, file .fis, dataset fitur, ringkasan
├── python/                    implementasi referensi Python
│   ├── bearing_ref.py
│   ├── figs_extra.py
│   ├── verifikasi_hasil_matlab.py
│   └── hasil/                 grafik PNG dan metrics.json
├── streamlit/                 dashboard web diagnosis kompresor (fuzzy + JST)
│   ├── app.py                 antarmuka Streamlit
│   ├── core.py                parser CSI, fitur, fuzzy Mamdani, JST
│   ├── requirements.txt
│   └── data/                  dataset fitur simulasi + contoh ekspor CSI per kelas
├── dataset_csi_simulasi/      generator & dokumentasi dataset getaran simulasi
└── .streamlit/config.toml     tema dashboard (harus di root untuk Community Cloud)
```

## Catatan

- Versi terbaru tiap dokumen tetap ada di Claude Docs; file di repo ini adalah salinan per 8 Desember 2026.
- Referensi (artikel jurnal, buku teks, dan manual kompresor) tidak disertakan di repo ini karena hak ciptanya milik penerbit.
- Data di `streamlit/data/` dan `dataset_csi_simulasi/` adalah **data simulasi** dari model fisika getaran, bukan pengukuran nyata. Rasio gear, jumlah lobe, dan tipe bearing kompresor di dalamnya masih asumsi; akurasi pada data simulasi (≈100%) perlu divalidasi dengan data lapangan.
- Nilai yang ditandai "asumsi" di dokumen 02–04 (daya motor, rpm, tipe bearing) perlu dicek terhadap nameplate motor sebelum dipakai.
