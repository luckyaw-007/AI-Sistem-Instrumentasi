function R = diagnose_bearing(x, fs, rpm, model)
%DIAGNOSE_BEARING  Diagnosis terintegrasi satu sinyal vibrasi (JST + Fuzzy).
%   R = DIAGNOSE_BEARING(x, fs, rpm, model)
%     x     : sinyal percepatan (g)
%     fs    : frekuensi sampling (Hz), disarankan >= 10 kHz
%     rpm   : kecepatan poros (rpm)
%     model : struct hasil main_bearing_fd.m (net, fisM, fisA, P)
%   Keluaran R berisi probabilitas kelas JST, indeks keparahan Mamdani,
%   ANFIS dan fusinya, kategori, status, dan rekomendasi perawatan.

P = model.P;
x = x(:);
nseg = round(P.T*fs);
if numel(x) > nseg
    x = x(1:nseg);                 % gunakan segmen 1 detik pertama
end
x = x - mean(x);

[F, aux] = extract_features(x, fs, rpm, P);

% --- Tahap 1: JST -> jenis kerusakan ---
p = model.net(F');
p = p(:)';
[~, ic] = max(p);

% --- Tahap 2: Fuzzy -> tingkat keparahan ---
si = evalfis(model.fisM, fis_inputs(F, model.fisM));          % Mamdani (pakar)
sa = min(max(evalfis(model.fisA, anfis_inputs(F)), 0), 100);  % ANFIS (data)
sf = 0.5*(si + sa);                                           % fusi
cat = 1 + sum(sf >= P.catEdges);

% --- Tahap 3: logika keputusan terintegrasi ---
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

R.features = F;
R.p        = p;
R.classIdx = ic;
R.className= kelas;
R.si       = si;
R.sa       = sa;
R.sf       = sf;
R.cat      = cat;
R.catName  = P.catNames{cat};
R.status   = status;
R.rekom    = P.rekom{cat};
R.fe       = aux.fe;
R.E        = aux.E;
R.ff       = aux.ff;
R.x        = x;
R.fs       = fs;
end
