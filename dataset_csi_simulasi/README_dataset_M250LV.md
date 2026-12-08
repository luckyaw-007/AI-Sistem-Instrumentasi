# Dataset Getaran Simulasi Gaya CSI 2140 – Kompresor IR M250-LV

> **PENTING: Semua data di sini SIMULASI (sintetis).** Data ini dibangkitkan dari model fisika getaran, bukan hasil pengukuran alat CSI sungguhan. Gunakan untuk merancang, melatih, dan menguji sistem AI (fuzzy, ANN, ML, CNN). Sebelum dipakai di lapangan, validasi dengan data ukur nyata.

## 1. Mesin & asumsi kinematika

Mesinnya Ingersoll-Rand M250-LV: kompresor screw satu tahap, 250 kW, 380/415 V, 50 Hz, start star-delta, kapasitas 38,8–43,9 m³/min, arus beban penuh maks. 557 A @380 V (data dari manual O&M, dipakai bersama M200-LV). Manual tidak mencantumkan rasio gear, jumlah lobe, atau tipe bearing. Karena itu nilai berikut adalah **asumsi**; ganti di entri `"M250"` di dict `MODELS` pada `generate_irm_csi.py` dengan data nameplate atau drawing yang sebenarnya.

| Parameter | Nilai | Frekuensi @ 1485 rpm |
|---|---|---|
| Motor 4 kutub, 50 Hz, rpm berbeban 1482–1487 | 1X motor | 24,75 Hz |
| Gear step-up bull 73 T / pinion 29 T (asumsi) | GMF = 73 × 1X | 1806,8 Hz |
| Rotor male 4 lobe (asumsi) | 1X male | 62,30 Hz |
| Rotor female 6 lobe (asumsi) | 1X female | 41,53 Hz |
| Lobe pass = 4 × 1X male | LPF | 249,21 Hz |
| 2 × frekuensi jala-jala | 2FL | 100,0 Hz |
| Bearing motor DE 6322 (asumsi, frame 355) | BPFO 3,057× / BPFI 4,943× / BSF 2,002× / FTF 0,382× | 75,7 / 122,3 Hz |
| Bearing motor NDE 6319 (asumsi) | BPFO 3,053× / BPFI 4,947× | 75,6 Hz |

**Beda utama dari M200-LV:** 1X male, LPF, dan GMF lebih tinggi (airend lebih cepat/besar, sesuai asumsi gear), bearing motor lebih besar, rpm sedikit lebih tinggi (slip lebih kecil). Pola kerusakan dan titik ukur sama, jadi fitur dari kedua mesin bisa digabung kalau model memakai frekuensi relatif (orde) dan bukan Hz absolut.

## 2. Pengaturan akuisisi (meniru rute CSI 2140)

| Pengukuran | Setelan |
|---|---|
| Spektrum kecepatan | Fmax 2000 Hz, 6400 lines (0,3125 Hz), 4 rata-rata, Hanning, satuan mm/s RMS |
| Overall kecepatan | 10–1000 Hz, mm/s RMS (sesuai ISO 10816-3) |
| PeakVue | High-pass 1 kHz, peak-hold, Fmax 1000 Hz, 1600 lines, satuan g peak |
| Akselerasi HF | fs 25,6 kHz untuk overall g RMS, crest factor, dan kurtosis |

Resolusi 6400 lines dipilih supaya 4X (≈99 Hz) dan 2FL (100 Hz) terpisah. Ini penting untuk membedakan looseness dari masalah elektrik.

## 3. Titik ukur (konvensi ID titik CSI)

| ID | Lokasi |
|---|---|
| MOH / MOV / MOA | Motor Outboard (NDE): Horizontal / Vertical / Axial |
| MIH / MIV / MIA | Motor Inboard (DE): H / V / A |
| CIH / CIV / CIA | Compressor Inboard (sisi input gear): H / V / A |
| COH / COV | Compressor Outboard (sisi discharge): H / V |
| MOP / MIP / CIP | Titik PeakVue di MO / MI / CI |

## 4. Kelas kondisi (40 pengukuran rute per kelas, severity acak 0,3–1,0)

| ID | Kelas | Tanda tangan yang dimodelkan |
|---|---|---|
| 0 | NORMAL | 1X rendah, LPF dan GMF wajar, overall zona A/B |
| 1 | UNBALANCE | 1X radial dominan (H > V), aksial rendah, fase H–V ≈ 90° |
| 2 | MISALIGNMENT | 1X dan 2X tinggi, aksial ≥ radial, fase 180° melintasi kopling |
| 3 | LOOSENESS | Harmonik 1X–10X, subharmonik 0,5X / 1,5X, arah V dominan, fase tidak stabil |
| 4 | BEARING_OUTER_RACE | BPFO beserta harmoniknya di PeakVue, kurtosis tinggi; overall velocity masih zona A |
| 5 | BEARING_INNER_RACE | BPFI ± sideband 1X (efek zona beban), kurtosis tinggi |
| 6 | GEAR_WEAR | GMF dengan sideband ±1X bull dan ±1X pinion, g overall tinggi di CI |
| 7 | AIREND_ROTOR_LOBE | LPF dan harmoniknya tinggi, 1X male/female naik, terutama di CO dan CI |
| 8 | ELECTRICAL_2FL | Puncak 100 Hz dominan di titik motor, sideband pole-pass di sekitar 1X |

Cacat bearing dan gear sengaja dibuat **tidak** menaikkan overall velocity (10–1000 Hz). Itu sesuai kenyataan di lapangan, jadi model AI harus memakai fitur PeakVue, kurtosis, dan g overall untuk mendeteksinya.

## 5. File

| File | Isi |
|---|---|
| `M250LV_CSI_features.csv` (salinan: `streamlit/data/features_M250LV.csv`) | 3.960 baris (360 rute × 11 titik), fitur siap pakai beserta label |
| `M250LV_CSI_spectra_1600L.mat` (tidak disertakan di repo, dibuat ulang dengan generator) | Semua spektrum kecepatan, 1600 lines (peak-hold dari 6400 lines): `spectra` [3960×1601], `freq_Hz`, `condition_id`, `sample_id`, `point`, `class_names` |
| `raw_CSI_export/<kelas>/` (contoh ada di `streamlit/data/examples/`) | Contoh ekspor teks bergaya AMS untuk 1 rute per kelas: spektrum 6400 lines semua titik, waveform MIH/CIH, serta spektrum dan waveform PeakVue |
| `preview_spektrum_M250LV.png` | Pratinjau spektrum per kelas |
| `generate_irm_csi.py` | Generator untuk M200 dan M250: `python3 generate_irm_csi.py M250`. Ubah asumsi lalu jalankan ulang (seed 2027, hasil bisa direproduksi) |

### Kolom fitur utama (`M250LV_CSI_features.csv`)
- `overall_vel_mm_s_rms`, `iso10816_zone`: zona ISO 10816-3 grup 2 (15–300 kW, M250 masih masuk), pondasi rigid. Batasnya A ≤ 1,4, B ≤ 2,8, C ≤ 4,5, D > 4,5 mm/s.
- `a_0p5X` … `a_5X`, `a_6to10X_rss`, `a_1p5X_2p5X_rss`: amplitude orde, dalam mm/s RMS.
- `a_2FL_100Hz`, `a_BPFO_DE`, `a_BPFI_DE`, `a_male_1X`, `a_female_1X`, `a_LPF`, `a_2LPF`, `a_GMF`, `a_GMF_sideband_rss`
- `phase_1X_deg`, `acc_overall_g_rms`, `acc_crest_factor`, `acc_kurtosis`
- `peakvue_g_pk`, `peakvue_BPFO_g`, `peakvue_BPFI_g`: kosong (NaN) untuk titik CO karena tidak ada titik PeakVue di sana.
- Label: `condition`, `condition_id`, `severity`

## 6. Contoh pemakaian

**MATLAB (ANN pattern recognition, seperti Romahadi dkk. 2021):**
```matlab
T = readtable('M250LV_CSI_features.csv');
T = T(ismember(T.point, {'MIH','MIA','CIH'}), :);
X = T{:, {'a_0p5X','a_1X','a_2X','a_3X','a_6to10X_rss','a_2FL_100Hz', ...
          'a_LPF','a_GMF','acc_kurtosis','peakvue_g_pk'}}';
Y = full(ind2vec(T.condition_id' + 1));
net = patternnet(16); net = train(net, X, Y);
```

**Python:**
```python
import pandas as pd
df = pd.read_csv("M250LV_CSI_features.csv")
```

Saran: bagi data train/test **per `sample_id`**, bukan per baris. Kalau dibagi per baris, titik-titik dari rute yang sama bisa masuk ke train dan test sekaligus sehingga terjadi kebocoran data.
