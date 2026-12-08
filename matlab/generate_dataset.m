function [X, y, sev, rpmv, noisev, Xraw] = generate_dataset(P, NPC, simpanRaw)
%GENERATE_DATASET  Bangkitkan dataset simulasi 4 kelas dan ekstraksi fitur.
%   [X, y, sev, rpmv, noisev, Xraw] = GENERATE_DATASET(P, NPC, simpanRaw)
%     P         : struct dari bearing_params(profil)
%     NPC       : jumlah sinyal per kelas (bawaan 300)
%     simpanRaw : true -> kembalikan juga sinyal mentah Xraw (single)
%   Dipakai bersama oleh latih_model.m dan export_raw_data.m sehingga urutan
%   bilangan acak (dan hasilnya) selalu identik untuk seed yang sama.
%   Untuk profil CWRU_6205 urutan & rumusnya sama persis dengan versi awal.

if nargin < 2 || isempty(NPC), NPC = 300; end
if nargin < 3, simpanRaw = false; end
P = lengkapi_param(P);

nTot = 4*NPC;
X = zeros(nTot, 10);  y = zeros(nTot, 1);  sev = zeros(nTot, 1);
rpmv = zeros(nTot, 1);  noisev = zeros(nTot, 1);
if simpanRaw
    Xraw = zeros(nTot, P.N, 'single');
else
    Xraw = [];
end

n = 0;
for c = 0:3
    for i = 1:NPC
        n = n + 1;
        if c == 0, s = 0; else, s = P.sevLo + P.sevSpan*rand; end
        rpm   = P.rpms(randi(numel(P.rpms))) + (-P.rpmJitter + 2*P.rpmJitter*rand);
        noise = (P.noiseLo + P.noiseSpan*rand)*P.ampScale;
        xs = simulate_bearing_signal(c, s, rpm, noise, P);
        X(n,:) = extract_features(xs, P.fs, rpm, P);
        if simpanRaw, Xraw(n,:) = single(xs'); end
        y(n) = c;  sev(n) = s;  rpmv(n) = rpm;  noisev(n) = noise;
    end
end
end
