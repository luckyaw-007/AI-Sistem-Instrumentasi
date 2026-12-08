%% ========================================================================
%  EKSPOR RAW DATA (SINYAL VIBRASI MENTAH) HASIL SIMULASI
%  ------------------------------------------------------------------------
%  main_bearing_fd.m hanya menyimpan fitur (dataset_fitur.mat). Skrip ini
%  membangkitkan ulang sinyal yang PERSIS SAMA (seed dan fungsi
%  generate_dataset yang sama dengan latih_model), lalu menyimpannya.
%
%  Keluaran (folder .\hasil):
%   sinyal_mentah.mat     Xraw (1200 x 12000, single, satuan g), y, sev,
%                         rpmv, noisev, subset, fs, t, kelas
%   metadata_sinyal.csv   indeks, kelas, severity, rpm, noise, split
%   contoh_csv\*.csv      contoh 1 sinyal per kelas (1 kolom, g) untuk
%                         dicoba di BearingDiagnosisApp (mode File)
%
%  Verifikasi: fitur dihitung ulang dari raw data dan dibandingkan dengan
%  dataset_fitur.mat (jika ada). Selisih ~0 berarti raw data identik.
%  Waktu proses kurang lebih 1-2 menit. Ukuran sinyal_mentah.mat ~ 40-60 MB.
%  ========================================================================
clear; clc;
PROFIL = 'CWRU_6205';                     % samakan dengan PROFIL di main_bearing_fd.m
SEED   = 42;                              % samakan dengan opsi.seed
NPC    = 300;                             % samakan dengan opsi.NPC

rng(SEED);
P = bearing_params(PROFIL);
if strcmp(P.profil, 'CWRU_6205')
    outDir = fullfile(pwd, 'hasil');
else
    outDir = fullfile(pwd, ['hasil_' P.profil]);
end
if ~exist(outDir, 'dir'), mkdir(outDir); end

fprintf('Membangkitkan ulang %d sinyal mentah (profil %s)...\n', 4*NPC, P.profil);
tic;
[Xchk, y, sev, rpmv, noisev, Xraw] = generate_dataset(P, NPC, true);   % sama dengan latih_model
nTot = numel(y);
idx = randperm(nTot);                     % sama dengan pembagian data di latih_model
ntr = round(0.70*nTot);  nva = round(0.15*nTot);
subset = strings(nTot, 1);
subset(idx(1:ntr)) = "latih";
subset(idx(ntr+1:ntr+nva)) = "validasi";
subset(idx(ntr+nva+1:end)) = "uji";
fprintf('  selesai dalam %.1f s\n', toc);

% --- verifikasi terhadap dataset_fitur.mat ---
fFit = fullfile(outDir, 'dataset_fitur.mat');
if isfile(fFit)
    D = load(fFit, 'X');
    relErr = max(abs(Xchk(:) - D.X(:)) ./ max(abs(D.X(:)), eps));
    if relErr < 1e-9
        fprintf('Verifikasi OK: raw data identik dengan data run main_bearing_fd (selisih relatif maks %.1e)\n', relErr);
    else
        warning(['Fitur hasil hitung ulang berbeda dari dataset_fitur.mat (selisih relatif maks %.2e). ' ...
                 'Pastikan bearing_params.m / simulate_bearing_signal.m tidak diubah sejak run main.'], relErr);
    end
else
    fprintf('dataset_fitur.mat tidak ditemukan; verifikasi dilewati.\n');
end

% --- simpan raw data ---
fs = P.fs;
t  = (0:P.N-1)/P.fs;
kelas = P.classes;
save(fullfile(outDir, 'sinyal_mentah.mat'), 'Xraw', 'y', 'sev', 'rpmv', 'noisev', 'subset', 'fs', 't', 'kelas');
fprintf('Tersimpan: %s\n', fullfile(outDir, 'sinyal_mentah.mat'));

% --- metadata (bisa dibuka di Excel) ---
Tm = table((1:nTot)', string(P.classes(y+1))', sev, rpmv, noisev, subset, ...
    'VariableNames', {'indeks', 'kelas', 'severity', 'rpm', 'noise_g', 'split'});
writetable(Tm, fullfile(outDir, 'metadata_sinyal.csv'));
fprintf('Tersimpan: %s\n', fullfile(outDir, 'metadata_sinyal.csv'));

% --- contoh CSV: 1 sinyal per kelas (severity terdekat 0,6) untuk GUI ---
csvDir = fullfile(outDir, 'contoh_csv');
if ~exist(csvDir, 'dir'), mkdir(csvDir); end
for c = 0:3
    kand = find(y == c);
    if c == 0
        k = kand(1);
    else
        [~, j] = min(abs(sev(kand) - 0.6));  k = kand(j);
    end
    nama = sprintf('%s_sev%.2f_%04.0frpm_fs%d.csv', strrep(P.classes{c+1}, ' ', ''), sev(k), rpmv(k), fs);
    writematrix(double(Xraw(k,:))', fullfile(csvDir, nama));
    fprintf('Contoh CSV: %s  (indeks %d)\n', nama, k);
end
fprintf('\nCara memuat di MATLAB:  S = load(''hasil/sinyal_mentah.mat'');  plot(S.t, S.Xraw(5,:))\n');
fprintf('Di GUI: Sumber = File, muat CSV contoh, isi fs dan rpm sesuai nama file.\n');
