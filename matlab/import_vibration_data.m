function [x, fs, info] = import_vibration_data(file, fsBawaan, satuan)
%IMPORT_VIBRATION_DATA  Baca sinyal percepatan dari file pengukuran lapangan.
%   [x, fs, info] = IMPORT_VIBRATION_DATA(file, fsBawaan, satuan)
%     file     : .csv / .txt / .dat (ekspor CSI/AMS atau DAQ lain) atau .mat
%     fsBawaan : frekuensi sampling (Hz) bila tidak dapat dibaca dari file
%     satuan   : satuan amplitudo di file: 'g' (bawaan), 'm/s2', 'mm/s2'
%     x        : sinyal percepatan dalam g (vektor kolom)
%     fs       : frekuensi sampling (Hz)
%     info     : keterangan sumber kolom dan fs
%
%   Format CSV/TXT yang dikenali:
%     (a) satu kolom amplitudo (baris judul/teks di atas diabaikan), atau
%     (b) dua kolom atau lebih: waktu (naik monoton, detik atau milidetik)
%         dan amplitudo -> fs dihitung dari kolom waktu.
%   Format .mat: variabel *_DE_time (CWRU) atau variabel numerik pertama
%   dengan > 1000 sampel; variabel 'fs' atau 'Fs' (jika ada) dipakai.
%   Catatan: gunakan titik sebagai pemisah desimal pada file CSV.

if nargin < 2 || isempty(fsBawaan), fsBawaan = NaN; end
if nargin < 3 || isempty(satuan),   satuan = 'g'; end
file = char(file);
if ~isfile(file)
    error('File tidak ditemukan: %s', file);
end
[~, ~, ext] = fileparts(file);
fs = fsBawaan;
info = struct('file', file, 'kolom', '', 'sumberFs', 'argumen/bawaan', 'satuanAsli', satuan);

switch lower(ext)
    case '.mat'
        D = load(file);
        fn = fieldnames(D);
        k = find(contains(fn, '_DE_time'), 1);
        if isempty(k)
            k = find(cellfun(@(v) isnumeric(D.(v)) && numel(D.(v)) > 1000, fn), 1);
        end
        if isempty(k)
            error('Tidak ada variabel sinyal (> 1000 sampel) di %s', file);
        end
        x = double(D.(fn{k}));
        info.kolom = fn{k};
        kfs = find(strcmpi(fn, 'fs'), 1);
        if ~isempty(kfs) && isscalar(D.(fn{kfs}))
            fs = double(D.(fn{kfs}));
            info.sumberFs = 'variabel fs di file';
        end

    case {'.csv', '.txt', '.dat'}
        M = readmatrix(file);
        % cadangan: CSV ber-locale Indonesia (pemisah ';' dan koma desimal)
        txt = fileread(file);
        if contains(txt, ';') && (isempty(M) || mean(isnan(M(:))) > 0.5 || size(M, 2) < 2)
            try
                M2 = readmatrix(file, 'Delimiter', ';', 'DecimalSeparator', ',');
                if ~isempty(M2) && mean(isnan(M2(:))) < 0.5
                    M = M2;
                end
            catch
            end
        end
        M = M(:, any(~isnan(M), 1));            % buang kolom kosong
        M = M(all(~isnan(M), 2), :);            % buang baris judul/kosong
        if isempty(M)
            error('Tidak ada data numerik di %s (periksa pemisah desimal/kolom).', file);
        end
        if size(M, 2) >= 2 && all(diff(M(:,1)) > 0)
            % dt dari rentang total (lebih teliti daripada median selisih
            % bila kolom waktu dibulatkan, mis. 8 desimal)
            dt = (M(end,1) - M(1,1))/(size(M,1) - 1);
            fs = 1/dt;
            info.sumberFs = 'kolom waktu (detik)';
            if fs < 500                          % kolom waktu kemungkinan dalam ms
                fs = fs*1000;
                info.sumberFs = 'kolom waktu (milidetik)';
            end
            % bila hampir sama (< 0,5 %) dengan fs yang diisi pengguna, pakai fs pengguna
            if isfinite(fsBawaan) && fsBawaan > 0 && abs(fs - fsBawaan)/fsBawaan < 0.005
                fs = fsBawaan;
                info.sumberFs = [info.sumberFs ' (dibulatkan ke fs isian)'];
            else
                fs = round(fs*100)/100;
            end
            x = M(:, 2);
            info.kolom = 'kolom 2 (kolom 1 = waktu)';
        else
            x = M(:, 1);
            info.kolom = 'kolom 1';
        end

    otherwise
        error('Format %s belum didukung (gunakan .csv, .txt, .dat, atau .mat).', ext);
end

switch lower(strrep(char(satuan), '^', ''))
    case 'g'
        % sudah dalam g
    case 'm/s2'
        x = x/9.80665;
    case 'mm/s2'
        x = x/9806.65;
    otherwise
        error('Satuan "%s" tidak dikenal. Gunakan g, m/s2, atau mm/s2.', satuan);
end

x = x(:);
if ~isfinite(fs) || fs <= 0
    error('Frekuensi sampling %s tidak diketahui: isi fs (Hz).', file);
end
end
