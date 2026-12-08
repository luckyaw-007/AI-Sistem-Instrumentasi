function K = kalibrasi_baseline(T, model, simpan)
%KALIBRASI_BASELINE  Sesuaikan skala amplitudo model dengan mesin sehat nyata.
%   K = KALIBRASI_BASELINE(T, model)
%   K = KALIBRASI_BASELINE(T, model, simpan)
%     T      : tabel hasil batch_diagnosis (T atau Tseg). Baris dengan
%              label "Normal" dianggap pengukuran mesin SEHAT (baseline).
%     model  : model yang dipakai saat batch (load model_<PROFIL>.mat)
%     simpan : true (bawaan) -> tulis kalibrasi_<PROFIL>.mat
%
%   Prinsip: level getaran absolut (RMS, g) berbeda antarmesin, sedangkan
%   kurtosis dan indikator envelope (DFI) relatif tidak bergantung skala.
%   Skala amplitudo simulasi (P.ampScale) diatur agar RMS kelas Normal hasil
%   simulasi sama dengan median RMS mesin sehat yang diukur. Fungsi
%   keanggotaan RMS pada FIS Mamdani ikut diskalakan. Setelah kalibrasi,
%   jalankan ulang latih_model (main_bearing_fd atau tombol "Latih ulang"
%   di GUI) agar JST & ANFIS dilatih dengan skala yang baru.

if nargin < 3, simpan = true; end
P = lengkapi_param(model.P);
lab = string(T.label);
idx = lab == "Normal";
if ismember('nSeg', T.Properties.VariableNames)
    idx = idx & T.nSeg > 0;               % abaikan file yang gagal diproses
end
idx = idx & isfinite(T.RMS);
if ~any(idx)
    error(['Tidak ada pengukuran berlabel "Normal". Isi kolom label = Normal ' ...
           'pada daftar pengukuran untuk mesin/bearing yang diketahui sehat.']);
end

r0   = median(T.RMS(idx));
k0   = median(T.Kurtosis(idx));
dfi0 = median(max([T.EnvBPFO(idx) T.EnvBPFI(idx) T.EnvBSF(idx)], [], 2));
if isfield(model, 'rmsNormalSim')
    rRef = model.rmsNormalSim;            % RMS Normal simulasi pada ampScale model
else
    rRef = 0.078*P.ampScale;              % model versi awal (CWRU): ~0,078 g
end

K.profil           = P.profil;
K.ampScaleLama     = P.ampScale;
K.ampScale         = P.ampScale*r0/rRef;
K.rmsBaseline      = r0;
K.kurtosisBaseline = k0;
K.dfiBaseline      = dfi0;
K.nData            = nnz(idx);
K.tanggal          = datestr(now);

fprintf('=== Kalibrasi baseline profil %s ===\n', K.profil);
fprintf('Data sehat: %d | RMS median %.4f g (simulasi %.4f g)\n', K.nData, r0, rRef);
fprintf('ampScale: %.3f -> %.3f\n', K.ampScaleLama, K.ampScale);
fprintf('Kurtosis median %.2f | DFI median %.1f\n', k0, dfi0);
if k0 > 4.5
    warning(['Kurtosis mesin "sehat" tinggi (%.2f > 4,5): kemungkinan ada komponen impulsif ' ...
             '(roda gigi, looseness) atau bearing sebenarnya sudah rusak. Periksa spektrum & label.'], k0);
end
if dfi0 > 8
    warning(['DFI mesin "sehat" tinggi (%.1f > 8): ada puncak di frekuensi kerusakan. Periksa ' ...
             'geometri bearing / rpm di bearing_params.m, atau kondisi bearing sebenarnya.'], dfi0);
end
if K.nData < 5
    warning('Data sehat hanya %d pengukuran; disarankan >= 5 untuk baseline yang andal.', K.nData);
end
if simpan
    fK = sprintf('kalibrasi_%s.mat', K.profil);
    save(fK, '-struct', 'K');
    fprintf('Tersimpan: %s -> akan dipakai otomatis oleh bearing_params(''%s'').\n', fK, K.profil);
    fprintf('Langkah berikutnya: latih ulang model (main_bearing_fd / tombol "Latih ulang" di GUI).\n');
end
end
