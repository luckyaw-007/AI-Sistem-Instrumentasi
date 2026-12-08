PROGRAM PEMBANDING PYTHON  -  versi 2 (dapat diadaptasi ke mesin & data lapangan)
=================================================================================
FP_Diagnosis_Bearing_Python.ipynb   <- program utama (Google Colab / Jupyter)
   Buka di https://colab.research.google.com -> File -> Upload notebook -> Runtime -> Run all
   Pustaka: numpy, scipy, pandas, scikit-learn, matplotlib, ipywidgets (semua sudah ada di Colab)

PENGATURAN UTAMA (di bagian atas sel masing-masing)
   PROFIL          (bagian 2)  "CWRU_6205"      -> model laporan (bearing SKF 6205)
                               "KOMPRESOR_M250" -> isi dulu nilai None di PROFIL_MESIN:
                                  geometri bearing DE (nb, d, D, phi) ATAU mult_manual
                                  (pengali BPFO/BPFI/BSF2/FTF dari AMS), rpms, fs, gi_gigi
                               Profil baru: salin entri KOMPRESOR_M250 dengan nama lain.
   SUMBER_DATA     (bagian 4)  "python" | "matlab" (dataset_fitur.mat, hanya CWRU_6205)
   FITUR_LAPANGAN  (bagian 4)  CSV segmen lapangan BERLABEL untuk ikut melatih JST
                               (hasil_python/fitur_segmen.csv atau fitur_segmen.csv MATLAB)
   DATA_LAPANGAN   (bagian 12) daftar_pengukuran.csv | folder | "upload" (zip) | "" (lewati)
   JALANKAN_KALIBRASI (bag.12) True -> kalibrasi baseline dari baris berlabel "Normal"

ALUR SETELAH DATA CSI TERSEDIA
   1. Isi profil mesin (bagian 2) -> Run all  (model sesuai geometri bearing)
   2. DATA_LAPANGAN = "upload" -> unggah zip berisi file sinyal + daftar_pengukuran.csv
      -> jalankan sel bagian 12 (tabel hasil, grafik, akurasi bila ada label)
   3. JALANKAN_KALIBRASI = True (butuh >= 5 pengukuran berlabel Normal)
      -> kalibrasi_<PROFIL>.json dibuat -> Run all lagi (otomatis dipakai).
      Unduh json-nya atau salin nilai ampScale ke PROFIL_MESIN agar tidak hilang
      saat sesi Colab berakhir.
   4. (opsional) FITUR_LAPANGAN = "hasil_python/fitur_segmen.csv" -> Run all.
      Validasi dengan pengukuran berlabel LAIN yang tidak ikut dilatih.
   Langkah lengkap & pengaturan CSI: matlab/PANDUAN_DATA_LAPANGAN.txt

   Uji alur tanpa data nyata: DATA_LAPANGAN = "upload" -> contoh_data_lapangan.zip
   (11 file SINTETIS profil CWRU_6205, beberapa format; JANGAN dilaporkan sebagai data
   lapangan). Hasil uji penyusun: 11/11 file terbaca, 10/10 file berlabel benar.

Hasil uji (25-11-2026), profil CWRU_6205, mode "matlab" vs MATLAB:
   Akurasi uji JST        98,33% vs 98,33%
   Mamdani RMSE / akurasi 9,29 / 76,1%  vs 9,29 / 76,1%   (identik)
   ANFIS RMSE / r         4,34 / 0,992  vs 4,30 / 0,992
   Fusi RMSE / r          5,91 / 0,988  vs 5,87 / 0,988
Versi 2 (01-12-2026), profil CWRU_6205 mode "python": hasil identik dengan versi 1
   (akurasi uji JST 96,11 %, RMSE ANFIS 4,379, RMSE fusi 6,085) -> grafik laporan tetap berlaku.

File lain:
   contoh_data_lapangan.zip    contoh data SINTETIS untuk menguji impor & batch
   bearing_ref.py              implementasi referensi awal (versi 1, HANYA SKF 6205,
                               tanpa profil/data lapangan) - pakai notebook
   figs_extra.py               diagram arsitektur, geometri bearing, tata letak GUI
   verifikasi_hasil_matlab.py  hitung ulang metrik dari dataset_fitur.mat & file .fis MATLAB
   hasil/                      keluaran bearing_ref.py
