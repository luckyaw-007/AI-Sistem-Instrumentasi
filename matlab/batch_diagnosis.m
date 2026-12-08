function [T, Tseg, Rall] = batch_diagnosis(sumber, model, opsi)
%BATCH_DIAGNOSIS  Diagnosis banyak file pengukuran lapangan sekaligus.
%   [T, Tseg, Rall] = BATCH_DIAGNOSIS(sumber, model, opsi)
%     sumber : (1) path daftar pengukuran .csv dengan kolom:
%                  file, fs, rpm, satuan, lokasi, arah, label, catatan
%                  (lihat daftar_pengukuran_template.csv; kolom yang kosong
%                  diisi dari opsi), atau
%              (2) path folder -> semua .csv/.txt/.dat/.mat diproses dengan
%                  fs, rpm, satuan dari opsi.
%     model  : struct model (load model_<PROFIL>.mat)
%     opsi   : struct opsional: fs, rpm, satuan ('g'), maxSeg (10),
%              simpan (folder keluaran; '' = tidak menyimpan)
%   Keluaran:
%     T    : satu baris per file (fitur rata-rata, prediksi, probabilitas,
%            indeks keparahan, kategori, status, rekomendasi, benar/salah)
%     Tseg : satu baris per segmen (fitur per segmen + label) -> dapat
%            dipakai sebagai opsi.fiturNyata di latih_model (data latih
%            tambahan) dan sebagai masukan kalibrasi_baseline
%     Rall : cell berisi struct hasil diagnose_bearing per file
%   Kolom label (opsional) diisi kondisi sebenarnya bila diketahui dari
%   inspeksi/riwayat perawatan: Normal, Outer Race, Inner Race, Ball.

if nargin < 3, opsi = struct(); end
def = struct('fs', NaN, 'rpm', NaN, 'satuan', 'g', 'maxSeg', 10, 'simpan', '');
fn = fieldnames(def);
for i = 1:numel(fn)
    if ~isfield(opsi, fn{i}) || isempty(opsi.(fn{i}))
        opsi.(fn{i}) = def.(fn{i});
    end
end
P = lengkapi_param(model.P);
if isfield(model, 'featNames')
    featNames = model.featNames;
else
    featNames = {'RMS','Peak','CrestFactor','Kurtosis','Skewness','ShapeFactor', ...
                 'ImpulseFactor','EnvBPFO','EnvBPFI','EnvBSF'};
end
pNames = cellfun(@(c) matlab.lang.makeValidName(['p_' strrep(c, ' ', '')]), P.classes, 'UniformOutput', false);

% ---------- susun daftar file ----------
sumber = char(sumber);
if isfolder(sumber)
    d = [dir(fullfile(sumber, '*.csv')); dir(fullfile(sumber, '*.txt')); ...
         dir(fullfile(sumber, '*.dat')); dir(fullfile(sumber, '*.mat'))];
    nm = lower({d.name}');
    d = d(~startsWith(nm, {'daftar', 'hasil', 'fitur', 'baca', 'readme'}));
    n = numel(d);
    L = table(string(fullfile({d.folder}', {d.name}')), repmat(opsi.fs, n, 1), ...
        repmat(opsi.rpm, n, 1), repmat(string(opsi.satuan), n, 1), strings(n, 1), ...
        strings(n, 1), strings(n, 1), strings(n, 1), ...
        'VariableNames', {'file','fs','rpm','satuan','lokasi','arah','label','catatan'});
    baseDir = sumber;
else
    L = readtable(sumber, 'TextType', 'string');
    baseDir = fileparts(sumber);
    n = height(L);
    teks = {'file','satuan','lokasi','arah','label','catatan'};
    for i = 1:numel(teks)
        v = teks{i};
        if ~ismember(v, L.Properties.VariableNames)
            L.(v) = strings(n, 1);
        elseif ~isstring(L.(v))
            L.(v) = string(L.(v));
        end
        L.(v)(ismissing(L.(v))) = "";
    end
    angka = {'fs','rpm'};
    for i = 1:numel(angka)
        v = angka{i};
        if ~ismember(v, L.Properties.VariableNames)
            L.(v) = NaN(n, 1);
        elseif ~isnumeric(L.(v))
            L.(v) = str2double(string(L.(v)));
        end
    end
end
if n == 0
    error('Tidak ada file pengukuran yang ditemukan di %s', sumber);
end

% ---------- proses setiap file ----------
rows = cell(n, 1);  segRows = cell(n, 1);  Rall = cell(n, 1);
for i = 1:n
    f = char(L.file(i));
    if ~isfile(f), f = fullfile(baseDir, f); end
    [~, nmFile, extF] = fileparts(f);
    s = struct();
    s.file = string([nmFile extF]);
    s.lokasi = L.lokasi(i);  s.arah = L.arah(i);  s.label = L.label(i);
    fsi  = L.fs(i);   if isnan(fsi),  fsi  = opsi.fs;  end
    rpmi = L.rpm(i);  if isnan(rpmi), rpmi = opsi.rpm; end
    sat  = L.satuan(i); if sat == "", sat = string(opsi.satuan); end
    s.rpm = rpmi;  s.fs = fsi;  s.nSeg = 0;
    for j = 1:numel(featNames), s.(featNames{j}) = NaN; end
    s.prediksi = "";
    for j = 1:numel(pNames), s.(pNames{j}) = NaN; end
    s.konsistensi = NaN;  s.S_Mamdani = NaN;  s.S_ANFIS = NaN;  s.S_Fusi = NaN;
    s.kategori = "";  s.status = "";  s.rekomendasi = "";  s.benar = NaN;
    try
        if isnan(rpmi)
            error('rpm belum diisi');
        end
        [x, fsF] = import_vibration_data(f, fsi, char(sat));
        R = diagnose_bearing(x, fsF, rpmi, model, opsi.maxSeg);
        Rall{i} = R;
        s.fs = fsF;  s.nSeg = R.nSeg;
        for j = 1:numel(featNames), s.(featNames{j}) = R.features(j); end
        s.prediksi = string(R.className);
        for j = 1:numel(pNames), s.(pNames{j}) = R.p(j); end
        s.konsistensi = R.konsistensi;
        s.S_Mamdani = R.si;  s.S_ANFIS = R.sa;  s.S_Fusi = R.sf;
        s.kategori = string(R.catName);  s.status = string(R.status);  s.rekomendasi = string(R.rekom);
        if s.label ~= ""
            s.benar = double(s.label == s.prediksi);
        end
        % baris per segmen
        sg = cell(R.nSeg, 1);
        [~, icS] = max(R.pSeg, [], 2);
        for k = 1:R.nSeg
            q = struct('file', s.file, 'segmen', k, 'lokasi', s.lokasi, 'arah', s.arah, ...
                       'label', s.label, 'rpm', rpmi);
            for j = 1:numel(featNames), q.(featNames{j}) = R.featuresSeg(k, j); end
            q.prediksi = string(P.classes{icS(k)});
            q.S_Mamdani = R.siSeg(k);  q.S_ANFIS = R.saSeg(k);
            sg{k} = q;
        end
        segRows{i} = [sg{:}];
    catch ME
        s.status = "GAGAL: " + string(ME.message);
    end
    rows{i} = s;
end
T = struct2table([rows{:}]);
segAll = [segRows{:}];
if isempty(segAll)
    Tseg = table();
else
    Tseg = struct2table(segAll);
end

% ---------- ringkasan ----------
nOk = sum(T.nSeg > 0);
fprintf('Batch selesai: %d file, %d berhasil, %d gagal.\n', n, nOk, n - nOk);
adaLabel = T.label ~= "" & T.nSeg > 0;
if any(adaLabel)
    fprintf('Akurasi jenis kerusakan pada %d file berlabel: %.1f%%\n', nnz(adaLabel), 100*mean(T.benar(adaLabel)));
end
if ~isempty(opsi.simpan)
    if ~exist(opsi.simpan, 'dir'), mkdir(opsi.simpan); end
    writetable(T, fullfile(opsi.simpan, 'hasil_batch.csv'));
    if ~isempty(Tseg)
        writetable(Tseg, fullfile(opsi.simpan, 'fitur_segmen.csv'));
    end
    fprintf('Hasil disimpan di folder %s (hasil_batch.csv, fitur_segmen.csv)\n', opsi.simpan);
end
end
