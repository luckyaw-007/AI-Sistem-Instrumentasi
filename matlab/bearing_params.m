function P = bearing_params(profil)
%BEARING_PARAMS  Parameter mesin, bearing, akuisisi, dan simulasi per PROFIL.
%   P = BEARING_PARAMS()                  -> profil default 'CWRU_6205'
%   P = BEARING_PARAMS('KOMPRESOR_M250')  -> profil kompresor (isi data dulu!)
%
%   Setiap profil berisi empat kelompok data:
%   (1) Geometri bearing  : jumlah bola nb, diameter bola d (mm), diameter
%       pitch D (mm), sudut kontak phi (rad) -- dari katalog SKF/FAG/NSK.
%       ATAU pengali frekuensi langsung (P.multManual) dari software analisis
%       (AMS Machinery Manager, SKF Bearing Calculator).
%   (2) Akuisisi          : fs (Hz) dan panjang segmen T (s) -- samakan dengan
%       pengaturan alat ukur (CSI: fs = 2,56 x Fmax).
%   (3) Operasi           : rpm nominal (pelat nama) dan variasinya.
%   (4) Simulasi          : amplitudo impuls, derau, komponen tambahan (mis.
%       mesh roda gigi), skala amplitudo hasil kalibrasi baseline.
%
%   MENAMBAH PROFIL BARU: salin blok "case 'KOMPRESOR_M250'", ganti nama dan
%   nilainya, lalu jalankan main_bearing_fd dengan PROFIL = '<nama baru>'.
%
%   KALIBRASI: jika file kalibrasi_<PROFIL>.mat ada di folder kerja (dibuat
%   oleh kalibrasi_baseline.m dari data mesin sehat), skala amplitudo
%   simulasi & fungsi keanggotaan RMS disesuaikan otomatis.
%
%   FP MK Kecerdasan Buatan untuk Instrumentasi (TF195S13) - Teknik Fisika ITS

if nargin < 1 || isempty(profil), profil = 'CWRU_6205'; end
profil = upper(char(profil));

% ===================== NILAI UMUM (dapat ditimpa per profil) =============
P.profil    = profil;
P.fs        = 12000;          % frekuensi sampling (Hz)
P.T         = 1.0;            % panjang satu segmen analisis (s)
P.classes   = {'Normal','Outer Race','Inner Race','Ball'};
P.band      = [2000 5000];    % pita demodulasi envelope (Hz)
P.envTol    = 3;              % toleransi pencarian puncak envelope (+- Hz)
P.A0        = 1.5;            % amplitudo impuls (g) pada severity = 1 (sebelum ampScale)
P.noiseLo   = 0.04;           % derau simulasi: noiseLo + noiseSpan*rand (g)
P.noiseSpan = 0.06;
P.sevLo     = 0.05;           % severity simulasi kelas rusak: sevLo + sevSpan*rand
P.sevSpan   = 0.95;
P.rpmJitter = 5;              % variasi rpm acak (+- rpm)
P.ampScale  = 1;              % skala amplitudo (hasil kalibrasi baseline)
P.extra.mult = [];            % komponen tambahan: frekuensi = mult x fr
P.extra.amp  = [];            %                    amplitudo (g, sebelum ampScale)

switch profil
    % ---------------------------------------------------------------------
    case 'CWRU_6205'
        % Test-rig CWRU Bearing Data Center, bearing drive end.
        % PROFIL INI DIPAKAI UNTUK HASIL DI LAPORAN -- JANGAN DIUBAH.
        P.mesin   = 'Test-rig CWRU (motor induksi 2 HP)';
        P.bearing = 'SKF 6205-2RS JEM (drive end)';
        P.nb  = 9;            % jumlah bola
        P.d   = 7.94;         % diameter bola (mm)
        P.D   = 39.04;        % diameter pitch (mm)
        P.phi = 0;            % sudut kontak (rad)
        P.rpms = [1797 1772 1750 1730];   % beban 0-3 HP

    % ---------------------------------------------------------------------
    case 'KOMPRESOR_M250'
        % Motor utama kompresor Ingersoll-Rand SSR M250-LV (integral gear
        % drive). Isi bagian bertanda [ISI] dari pelat nama motor / katalog
        % bearing / pengaturan CSI. Selama masih NaN, pelatihan akan berhenti
        % dengan pesan yang menjelaskan data yang kurang.
        P.mesin   = 'Kompresor Ingersoll-Rand SSR M250-LV (motor utama)';
        P.bearing = '[ISI tipe bearing DE, mis. 63xx C3]';
        % --- Opsi A: geometri bearing DE dari katalog -------------------
        P.nb  = NaN;          % [ISI] jumlah bola / roller
        P.d   = NaN;          % [ISI] diameter bola / roller (mm)
        P.D   = NaN;          % [ISI] diameter pitch (mm) ~ (bore + OD)/2
        P.phi = 0;            % [ISI] sudut kontak (rad), deep groove/NU = 0
        % --- Opsi B: pengali frekuensi langsung (x fr) dari software -----
        %     Jika diisi (semua finite), Opsi A diabaikan.
        P.multManual = struct('BPFO', NaN, 'BPFI', NaN, 'BSF2', NaN, 'FTF', NaN);
        % --- Operasi & akuisisi -----------------------------------------
        P.rpms      = 1485;   % [ISI] rpm pelat nama (50 Hz, 4 kutub ~1480-1490)
        P.rpmJitter = 5;      % [TINJAU] variasi rpm akibat beban (+- rpm)
        P.fs        = 25600;  % [SESUAIKAN] fs pengukuran CSI (Fmax 10 kHz)
        P.T         = 1.0;
        P.band      = [2000 5000];  % [TINJAU] pita resonansi bebas harmonik gear
        % --- Komponen mesh roda gigi (integral gear drive) ---------------
        P.giGigi  = NaN;      % [ISI] jumlah gigi pinion di poros motor (opsional)
        P.ampGear = 0.05;     % [KALIBRASI] amplitudo mesh gear (g), lihat spektrum CSI

    % ---------------------------------------------------------------------
    otherwise
        error(['Profil "%s" belum didefinisikan di bearing_params.m. ' ...
               'Profil tersedia: CWRU_6205, KOMPRESOR_M250.'], profil);
end

% ===================== PENGALI FREKUENSI KARAKTERISTIK ====================
if isfield(P, 'multManual') && all(isfinite(struct2array_local(P.multManual)))
    P.mult = P.multManual;
    P.sumberMult = 'pengali manual (software/katalog)';
elseif all(isfinite([P.nb P.d P.D P.phi]))
    r = P.d/P.D*cos(P.phi);
    P.mult.BPFO = P.nb/2*(1 - r);        % Ball Pass Frequency Outer race
    P.mult.BPFI = P.nb/2*(1 + r);        % Ball Pass Frequency Inner race
    P.mult.BSF2 = P.D/P.d*(1 - r^2);     % 2 x Ball Spin Frequency
    P.mult.FTF  = 0.5*(1 - r);           % Fundamental Train (cage) Frequency
    P.sumberMult = 'geometri bearing';
else
    error(['Profil %s: data bearing belum lengkap.\n' ...
           'Buka bearing_params.m, bagian case ''%s'', lalu isi SALAH SATU:\n' ...
           '  Opsi A: P.nb, P.d, P.D, P.phi (geometri bearing DE dari katalog), atau\n' ...
           '  Opsi B: P.multManual.BPFO/BPFI/BSF2/FTF (pengali x fr dari AMS/SKF).\n' ...
           'Isi juga P.rpms (pelat nama) dan P.fs (pengaturan alat ukur).'], profil, profil);
end
if any(~isfinite(P.rpms))
    error('Profil %s: P.rpms belum diisi (rpm pelat nama motor).', profil);
end

% ===================== KOMPONEN MESH RODA GIGI ============================
if isfield(P, 'giGigi') && isfinite(P.giGigi) && P.giGigi > 0
    P.extra.mult = [P.giGigi, 2*P.giGigi];       % GMF dan 2 x GMF
    P.extra.amp  = [P.ampGear, 0.5*P.ampGear];
end

% ===================== KALIBRASI BASELINE (jika ada) ======================
fK = sprintf('kalibrasi_%s.mat', profil);
if isfile(fK)
    K = load(fK);
    P.ampScale = K.ampScale;
    P.kalibrasi = sprintf('%s (RMS baseline %.4f g, n = %d, %s)', fK, K.rmsBaseline, K.nData, K.tanggal);
    fprintf('[bearing_params] Kalibrasi diterapkan dari %s: ampScale = %.3f\n', fK, P.ampScale);
else
    P.kalibrasi = 'belum ada (ampScale = 1)';
end

% ===================== KATEGORI KEPARAHAN & REKOMENDASI ===================
P.catNames = {'Normal','Ringan','Sedang','Berat','Kritis'};
P.catEdges = [20 40 60 80];          % batas indeks keparahan 0-100
P.rekom = { ...
    'Operasi normal. Lanjutkan monitoring rutin (bulanan).', ...
    'Kerusakan awal. Tingkatkan monitoring (mingguan); lumasi ulang bearing sesuai pelat nama motor, jangan berlebihan.', ...
    'Jadwalkan penggantian bearing pada shutdown terencana berikutnya.', ...
    'Rencanakan penggantian bearing segera (<= 2 minggu) dan kurangi beban.', ...
    'KRITIS! Hentikan mesin secara terkendali dan ganti bearing.'};

P.N = round(P.fs*P.T);
end

function v = struct2array_local(s)
% pengganti struct2array (tanpa toolbox tambahan)
c = struct2cell(s);
v = [c{:}];
end
