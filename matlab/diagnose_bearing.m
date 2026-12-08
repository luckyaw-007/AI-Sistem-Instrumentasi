function R = diagnose_bearing(x, fs, rpm, model, maxSeg)
%DIAGNOSE_BEARING  Diagnosis terintegrasi satu sinyal vibrasi (JST + Fuzzy).
%   R = DIAGNOSE_BEARING(x, fs, rpm, model)
%   R = DIAGNOSE_BEARING(x, fs, rpm, model, maxSeg)
%     x      : sinyal percepatan (g)
%     fs     : frekuensi sampling sinyal (Hz). Jika berbeda dari fs model,
%              sinyal di-resample otomatis (fft_resample).
%     rpm    : kecepatan poros aktual (rpm)
%     model  : struct hasil latih_model (net, fisM, fisA, P)
%     maxSeg : jumlah maksimum segmen yang dianalisis (bawaan 10)
%   Sinyal yang lebih panjang dari satu segmen (P.T detik) dipotong menjadi
%   beberapa segmen. Probabilitas JST dirata-rata dan indeks keparahan
%   diambil mediannya, sehingga hasil lebih stabil terhadap derau.
%   Keluaran R: probabilitas kelas, indeks Mamdani/ANFIS/fusi, kategori,
%   status, rekomendasi, konsistensi antarsegmen, dan data untuk plot.

if nargin < 5 || isempty(maxSeg), maxSeg = 10; end
P = lengkapi_param(model.P);
x = double(x(:));
x = x(isfinite(x));
fsAsli = fs;
if abs(fs - P.fs) > 1e-6
    x = fft_resample(x, fs, P.fs);
    fs = P.fs;
end
nseg = round(P.T*fs);
if numel(x) < nseg
    error('Sinyal terlalu pendek: %.2f s (minimal %.2f s pada fs %.0f Hz).', numel(x)/fs, P.T, fs);
end
K = min(maxSeg, floor(numel(x)/nseg));

F  = zeros(K, 10);
p  = zeros(K, 4);
si = zeros(K, 1);
sa = zeros(K, 1);
for k = 1:K
    seg = x((k-1)*nseg+1 : k*nseg);
    seg = seg - mean(seg);
    [F(k,:), aux] = extract_features(seg, fs, rpm, P);
    if k == 1
        aux1 = aux;  seg1 = seg;
    end
    pk = model.net(F(k,:)');
    p(k,:) = pk(:)';
    si(k) = evalfis(model.fisM, fis_inputs(F(k,:), model.fisM));          % Mamdani (pakar)
    sa(k) = min(max(evalfis(model.fisA, anfis_inputs(F(k,:))), 0), 100);  % ANFIS (data)
end

% --- agregasi antarsegmen ---
pm = mean(p, 1);
[~, ic] = max(pm);
[~, icSeg] = max(p, [], 2);
siM = median(si);
saM = median(sa);
sf  = 0.5*(siM + saM);                                 % fusi
cat = 1 + sum(sf >= P.catEdges);

% --- logika keputusan terintegrasi ---
kelas = P.classes{ic};
if ic == 1 && sf < P.catEdges(1)
    status = 'Bearing NORMAL';
elseif ic == 1
    status = 'ANOMALI: JST memprediksi Normal tetapi indeks keparahan tinggi - lakukan inspeksi manual';
elseif sf < P.catEdges(1)
    status = sprintf('Indikasi awal kerusakan %s (belum signifikan)', kelas);
else
    status = sprintf('Kerusakan %s - tingkat %s', kelas, P.catNames{cat});
end

R.features    = mean(F, 1);
R.featuresSeg = F;
R.p           = pm;
R.pSeg        = p;
R.nSeg        = K;
R.konsistensi = mean(icSeg == ic);                     % fraksi segmen yang sepakat
R.classIdx    = ic;
R.className   = kelas;
R.si          = siM;
R.sa          = saM;
R.sf          = sf;
R.siSeg       = si;
R.saSeg       = sa;
R.cat         = cat;
R.catName     = P.catNames{cat};
R.status      = status;
R.rekom       = P.rekom{cat};
R.fe          = aux1.fe;
R.E           = aux1.E;
R.ff          = aux1.ff;
R.x           = seg1;
R.fs          = fs;
R.fsAsli      = fsAsli;
end
