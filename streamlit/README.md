# Sistem Diagnosis Cerdas Getaran Kompresor Screw (Streamlit)

Dashboard untuk mendiagnosis kerusakan kompresor screw **Ingersoll-Rand M200-LV / M250-LV** dari data getaran gaya **Emerson CSI 2140**, memakai **fuzzy logic (Mamdani)** dan **Jaringan Syaraf Tiruan (MLP)**.

> Dataset bawaan (`data/`) adalah **DATA SIMULASI** yang dibangkitkan dari model fisika getaran, bukan hasil pengukuran nyata. Rasio gear, jumlah lobe, dan tipe bearing masih **asumsi** (lihat `core.MACHINES`).

## Fitur aplikasi
- **Diagnosis**: pilih contoh simulasi atau unggah file spektrum/PeakVue gaya CSI. Keluarannya:
  - jenis kerusakan menurut fuzzy dan JST;
  - tingkat keparahan (defuzzifikasi centroid);
  - zona ISO 10816-3;
  - rekomendasi tindakan;
  - spektrum dengan penanda frekuensi kerusakan;
  - hasil yang bisa diunduh sebagai CSV.
- **Kinerja model**: akurasi, F1, confusion matrix, dan uji ketahanan (tanpa PeakVue, derau fitur, latih di M200 lalu uji di M250).
- **Sistem fuzzy**: basis aturan dan grafik fungsi keanggotaan, lengkap dengan nilai data yang sedang didiagnosis.
- **Tentang & data**: asumsi kinematika, format file, dan contoh file.

9 kelas: Normal, Unbalance, Misalignment, Looseness, Bearing outer race, Bearing inner race, Gear wear, Rotor airend (lobe pass), Elektrik (2xFL).

## Struktur (folder `streamlit/` di repo AI-Sistem-Instrumentasi)
```
app.py               # antarmuka Streamlit
core.py              # parser CSI, fitur, fuzzy, JST (bisa dipakai tanpa Streamlit)
requirements.txt     # dependensi (Community Cloud membacanya dari folder app)
data/
  features_M200LV.csv, features_M250LV.csv   # dataset simulasi (1 baris per titik ukur)
  examples/<mesin>/<kelas>/*.csv            # contoh ekspor gaya CSI per kelas
```

## Menjalankan di komputer sendiri
```bash
cd streamlit
python -m venv .venv
# Windows: .venv\Scripts\activate    Linux/Mac: source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```
Aplikasi akan terbuka di `http://localhost:8501`.

## Deploy online gratis (Streamlit Community Cloud)
1. Kode sudah ada di repo GitHub `luckyaw-007/AI-Sistem-Instrumentasi` (folder `streamlit/`; tema di `.streamlit/config.toml` pada root repo).
2. Buka https://share.streamlit.io dan masuk dengan akun GitHub.
3. Klik **Create app**, pilih repository `luckyaw-007/AI-Sistem-Instrumentasi` dan branch `main`, lalu isi *Main file path* dengan `streamlit/app.py`.
4. Di *Advanced settings*, pilih Python 3.11 atau 3.12.
5. Klik **Deploy**. Setelah beberapa menit aplikasi online di alamat `https://<nama>.streamlit.app`.
6. Setiap `git push` ke repo otomatis memperbarui aplikasi.

Catatan: aplikasi yang lama tidak dibuka akan "tidur". Buka link-nya beberapa menit sebelum presentasi.

## Format file unggahan
- Satu file per titik: `MOH MOV MOA MIH MIV MIA CIH CIV CIA COH COV` (spektrum kecepatan), `MOP MIP CIP` (PeakVue).
- Header gaya AMS (opsional), diakhiri baris `-----`:
  ```
  Point         : MIH  Motor Inboard (DE) Horizontal
  Meas. Type    : Spectrum (velocity)
  Units         : mm/s RMS          (in/s, Pk juga dikenali)
  Speed (RPM)   : 1484.0
  ------------------------------------------------------------
  Frequency_Hz,Amplitude_mm_s_RMS
  0.0000,0.01039
  ...
  ```
- CSV dua kolom polos juga diterima, asalkan nama filenya memuat ID titik, misalnya `MIH_spectrum.csv` atau `MIP_peakvue_spectrum.csv`.

## Mengganti asumsi dengan data mesin asli
Ubah `MACHINES` di `core.py`: `z_bull`, `z_pinion` (gear), `lobes`, `brg_de` dan `brg_nde` (tipe bearing serta geometrinya). Batas fungsi keanggotaan fuzzy ada di `FUZZY_SETS`, dan aturannya di `RULES`.

## Rujukan
- ISO 10816-3: zona evaluasi getaran mesin 15 kW – 50 MW (grup 2, pondasi rigid).
- D. Romahadi dkk., *The Implementation of ANN in Designing Intelligent Diagnosis Systems for Centrifugal Machines Using Vibration Signal*, SINERGI 25(1), 2021.
- D. Romahadi dkk., *Intelligent system design for identification of unbalance and misalignment...* (fuzzy logic), SINERGI 28(2), 2024.
