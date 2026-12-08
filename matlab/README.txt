SISTEM DIAGNOSIS KERUSAKAN BEARING MOTOR INDUKSI
BERBASIS INTEGRASI JST DAN LOGIKA FUZZY  -  versi 2 (dapat diadaptasi ke data lapangan)
FP MK Kecerdasan Buatan untuk Instrumentasi (TF195S13) - Teknik Fisika ITS
==========================================================================

KEBUTUHAN
- MATLAB R2020b atau lebih baru
- Deep Learning Toolbox  (patternnet, train, plotperform)
- Fuzzy Logic Toolbox    (mamfis, evalfis, genfis, anfis, plotmf, gensurf, writeFIS)
  (Signal Processing / Statistics Toolbox TIDAK diperlukan)

CARA MENJALANKAN (model laporan, profil CWRU_6205)
1. Jadikan folder ini sebagai Current Folder di MATLAB.
2. Jalankan:  main_bearing_fd
   - membangkitkan 1200 sinyal, melatih JST dan ANFIS, membangun FIS Mamdani
   - waktu proses kurang lebih 1-3 menit
   - keluaran: folder .\hasil (grafik PNG, file .fis, ringkasan_hasil.txt)
               model_CWRU_6205.mat  dan  model_bearing.mat (salinan, kompatibel v1)
   - dengan rng(42) dan profil CWRU_6205, hasil dirancang SAMA PERSIS dengan run v1
     (urutan bilangan acak tidak berubah). Salin folder hasil terlebih dahulu
     (akan ditimpa), lalu bandingkan hasil\ringkasan_hasil.txt yang baru dengan
     ringkasan_hasil_run1_25Nov2026.txt.
3. Jalankan:  BearingDiagnosisApp
   Tab "Diagnosis tunggal"        : simulasi atau satu file sinyal
   Tab "Batch / data lapangan"    : banyak file dari daftar_pengukuran.csv / folder,
                                    akurasi bila ada label, ekspor CSV,
                                    kalibrasi baseline dari pengukuran sehat
   Tab "Profil mesin & adaptasi"  : parameter model aktif + langkah adaptasi
   Tombol "Latih ulang..."         : melatih model profil lain dari GUI
4. Uji alur batch tanpa data nyata: tab Batch -> Pilih daftar pengukuran ->
   contoh_data_lapangan\daftar_pengukuran.csv -> JALANKAN BATCH.
   (File contoh itu SINTETIS, lihat contoh_data_lapangan\BACA_CONTOH.txt.)
5. Untuk mesin baru (mis. motor kompresor Ingersoll-Rand SSR M250-LV) ikuti
   PANDUAN_DATA_LAPANGAN.txt.

PENGGUNAAN DARI COMMAND WINDOW
  model = latih_model('KOMPRESOR_M250');                  % latih profil lain
  load model_KOMPRESOR_M250.mat                            % -> variabel model
  [x, fs] = import_vibration_data('DE_H.csv', 25600, 'g');
  R = diagnose_bearing(x, fs, 1485, model);                % R.className, R.sf, R.catName
  [T, Tseg] = batch_diagnosis('daftar_pengukuran.csv', model);
  K = kalibrasi_baseline(T, model);                        % lalu latih_model lagi
  opsi.fiturNyata = 'fitur_segmen.csv';                    % segmen berlabel ikut dilatih
  model = latih_model('KOMPRESOR_M250', opsi);

DAFTAR FILE
main_bearing_fd.m          program utama (memanggil latih_model untuk profil CWRU_6205)
latih_model.m              pelatihan/evaluasi/grafik untuk profil apa pun
BearingDiagnosisApp.m      aplikasi GUI (3 tab)
bearing_params.m           PROFIL MESIN: geometri bearing, rpm, fs, pita envelope,
                           komponen tambahan (gear mesh), kalibrasi
lengkapi_param.m           melengkapi parameter model lama (kompatibilitas v1)
generate_dataset.m         pembangkit data latih simulasi
simulate_bearing_signal.m  model sinyal vibrasi (impuls-resonansi + modulasi)
envelope_spectrum.m        analisis envelope (Hilbert via FFT)
extract_features.m         ekstraksi 10 fitur
build_mamdani_fis.m        FIS Mamdani 3 input, 27 aturan (fungsi keanggotaan RMS
                           mengikuti skala amplitudo/kalibrasi)
fis_inputs.m, anfis_inputs.m  penyusun input sistem fuzzy
diagnose_bearing.m         diagnosis terintegrasi (resampling + multi-segmen)
import_vibration_data.m    pembaca .mat/.csv/.txt/.dat (kolom waktu otomatis,
                           satuan g / m/s2 / mm/s2, CSV ';' koma desimal)
fft_resample.m             resampling berbasis FFT (tanpa Signal Processing Toolbox)
batch_diagnosis.m          diagnosis banyak file + tabel hasil + akurasi
kalibrasi_baseline.m       kalibrasi level getaran dari pengukuran mesin sehat
export_raw_data.m          ekspor raw data simulasi (identik dengan run main)
daftar_pengukuran_template.csv   format daftar pengukuran lapangan
contoh_data_lapangan\      11 file contoh SINTETIS untuk menguji impor & batch
PANDUAN_DATA_LAPANGAN.txt  langkah lengkap setelah data CSI tersedia

CATATAN
Grafik dan angka di laporan & slide berasal dari run MATLAB kelompok (25-11-2026),
tersimpan di folder .\hasil. Implementasi referensi Python (folder ../python) memakai
algoritma identik dan menghasilkan kinerja sebanding (validasi silang).
Fitur versi 2 (profil, batch, kalibrasi, resampling, GUI 3 tab) ditulis tanpa
dapat dijalankan di MATLAB oleh penyusun; logika numeriknya diuji dengan padanan
Python. Jalankan main_bearing_fd dan BearingDiagnosisApp sekali untuk memastikan,
dan laporkan pesan galat bila ada.
