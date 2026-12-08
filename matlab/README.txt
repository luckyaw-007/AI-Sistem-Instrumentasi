SISTEM DIAGNOSIS KERUSAKAN BEARING MOTOR INDUKSI
BERBASIS INTEGRASI JST DAN LOGIKA FUZZY
FP MK Kecerdasan Buatan untuk Instrumentasi (TF195S13) - Teknik Fisika ITS
==========================================================================

KEBUTUHAN
- MATLAB R2020b atau lebih baru
- Deep Learning Toolbox  (patternnet, train, plotperform)
- Fuzzy Logic Toolbox    (mamfis, evalfis, genfis, anfis, plotmf, gensurf, writeFIS)
  (Signal Processing / Statistics Toolbox TIDAK diperlukan)

CARA MENJALANKAN
1. Jadikan folder ini sebagai Current Folder di MATLAB.
2. Jalankan:  main_bearing_fd
   - membangkitkan 1200 sinyal, melatih JST dan ANFIS, membangun FIS Mamdani
   - waktu proses kurang lebih 1-3 menit
   - keluaran: folder .\hasil (grafik PNG, file .fis, ringkasan_hasil.txt)
               model_bearing.mat
3. Jalankan:  BearingDiagnosisApp
   - simulator GUI untuk mencoba berbagai kondisi bearing atau memuat sinyal
     nyata (.mat/.csv, mis. data CWRU Bearing Data Center, variabel *_DE_time)
4. File .fis di folder hasil dapat dibuka dengan:  fuzzyLogicDesigner('hasil/BearingSeverity_Mamdani.fis')

DAFTAR FILE
main_bearing_fd.m          program utama (pelatihan, evaluasi, grafik)
BearingDiagnosisApp.m      aplikasi GUI simulator diagnosis
bearing_params.m           parameter bearing SKF 6205 & simulasi
simulate_bearing_signal.m  model sinyal vibrasi (impuls-resonansi + modulasi)
envelope_spectrum.m        analisis envelope (Hilbert via FFT)
extract_features.m         ekstraksi 10 fitur
build_mamdani_fis.m        FIS Mamdani 3 input, 27 aturan
fis_inputs.m, anfis_inputs.m  penyusun input sistem fuzzy
diagnose_bearing.m         diagnosis terintegrasi satu sinyal

CATATAN
Grafik dan angka di laporan & slide berasal dari run MATLAB kelompok (25-11-2026),
tersimpan di folder .\hasil. Implementasi referensi Python (folder 03) memakai
algoritma identik dan menghasilkan kinerja sebanding (validasi silang).
Jika main_bearing_fd.m dijalankan ulang dengan rng(42), hasil akan sama persis.
