%% ========================================================================
%  SISTEM DIAGNOSIS KERUSAKAN BEARING MOTOR INDUKSI BERBASIS
%  INTEGRASI JARINGAN SARAF TIRUAN (JST) DAN SISTEM LOGIKA FUZZY
%  ------------------------------------------------------------------------
%  Final Project MK Kecerdasan Buatan untuk Instrumentasi (TF195S13)
%  Program Magister Teknik Fisika - FT-IRS ITS, 2026
%  Nama/NRP : Lucky Andoyo Widyasto / 6009251009
%             Agus Riyadi / 6009242005
%  ------------------------------------------------------------------------
%  Alur (dijalankan oleh latih_model.m):
%   1. Simulasi sinyal vibrasi bearing (4 kondisi, keparahan & kecepatan acak)
%   2. Ekstraksi 10 fitur (domain waktu + spektrum envelope)
%   3. JST patternnet -> klasifikasi jenis kerusakan
%   4. FIS Mamdani (27 aturan) -> indeks keparahan (berbasis pakar)
%   5. ANFIS Sugeno orde-1 -> indeks keparahan (berbasis data)
%   6. Evaluasi, grafik, dan penyimpanan model untuk aplikasi GUI
%
%  PROFIL MESIN (lihat bearing_params.m):
%   'CWRU_6205'       -> bearing SKF 6205 test-rig CWRU (hasil di laporan)
%   'KOMPRESOR_M250'  -> motor kompresor Ingersoll-Rand SSR M250-LV
%                        (isi dulu data bearing, rpm, fs di bearing_params.m)
%
%  Kebutuhan: MATLAB R2020b+, Deep Learning Toolbox, Fuzzy Logic Toolbox
%  Keluaran : folder hasil (atau hasil_<PROFIL>), model_<PROFIL>.mat
%  ========================================================================
clear; clc; close all;

PROFIL = 'CWRU_6205';          % ganti ke 'KOMPRESOR_M250' setelah datanya diisi

opsi.NPC        = 300;         % jumlah sinyal simulasi per kelas
opsi.seed       = 42;          % seed bilangan acak (reprodusibel)
opsi.grafik     = true;        % tampilkan grafik dan jendela pelatihan JST
opsi.fiturNyata = '';          % data lapangan berlabel untuk ikut melatih JST,
                               % mis. 'hasil_batch/fitur_segmen.csv' (dari
                               % batch_diagnosis / tab Batch di GUI)

model = latih_model(PROFIL, opsi);
fprintf('Jalankan BearingDiagnosisApp untuk membuka simulator GUI.\n');
