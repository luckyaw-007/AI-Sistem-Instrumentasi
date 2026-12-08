function P = bearing_params()
%BEARING_PARAMS  Parameter bearing SKF 6205-2RS JEM dan parameter simulasi.
%   P = BEARING_PARAMS() mengembalikan struct berisi geometri bearing,
%   pengali frekuensi karakteristik kerusakan, parameter akuisisi, serta
%   kategori keparahan dan rekomendasi perawatan.
%
%   Geometri mengikuti bearing drive-end pada test-rig CWRU (Case Western
%   Reserve University Bearing Data Center) sehingga model dapat diuji
%   lanjut dengan data eksperimen tersebut.
%
%   FP MK Kecerdasan Buatan untuk Instrumentasi (TF195S13) - Teknik Fisika ITS

% ---- Akuisisi (meniru akselerometer + DAQ) ----
P.fs   = 12000;          % frekuensi sampling (Hz)
P.T    = 1.0;            % panjang satu segmen analisis (s)
P.N    = round(P.fs*P.T);

% ---- Geometri bearing SKF 6205-2RS ----
P.nb   = 9;              % jumlah elemen bola
P.d    = 7.94;           % diameter bola (mm)
P.D    = 39.04;          % diameter pitch (mm)
P.phi  = 0;              % sudut kontak (rad)
r = P.d/P.D*cos(P.phi);

% ---- Pengali frekuensi karakteristik (x frekuensi poros fr) ----
P.mult.BPFO = P.nb/2*(1 - r);        % Ball Pass Frequency Outer race
P.mult.BPFI = P.nb/2*(1 + r);        % Ball Pass Frequency Inner race
P.mult.BSF2 = P.D/P.d*(1 - r^2);     % 2 x Ball Spin Frequency (bola menumbuk 2 lintasan)
P.mult.FTF  = 0.5*(1 - r);           % Fundamental Train (cage) Frequency

% ---- Parameter simulasi ----
P.classes = {'Normal','Outer Race','Inner Race','Ball'};
P.rpms    = [1797 1772 1750 1730];   % kecepatan motor beban 0-3 HP (CWRU)
P.A0      = 1.5;                     % amplitudi impuls (g) pada severity = 1
P.band    = [2000 5000];             % pita demodulasi envelope (Hz)

% ---- Kategori keparahan & rekomendasi perawatan ----
P.catNames = {'Normal','Ringan','Sedang','Berat','Kritis'};
P.catEdges = [20 40 60 80];          % batas indeks keparahan 0-100
P.rekom = { ...
    'Operasi normal. Lanjutkan monitoring rutin (bulanan).', ...
    'Kerusakan awal. Tingkatkan monitoring (mingguan) dan periksa pelumasan.', ...
    'Jadwalkan penggantian bearing pada shutdown terencana berikutnya.', ...
    'Rencanakan penggantian bearing segera (<= 2 minggu) dan kurangi beban.', ...
    'KRITIS! Hentikan mesin secara terkendali dan ganti bearing.'};
end
