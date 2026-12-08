function [F, aux] = extract_features(x, fs, rpm, P)
%EXTRACT_FEATURES  10 fitur vibrasi untuk JST dan sistem fuzzy.
%   [F, aux] = EXTRACT_FEATURES(x, fs, rpm, P)
%   F (1x10) = [RMS Peak CrestFactor Kurtosis Skewness ShapeFactor
%               ImpulseFactor EnvBPFO EnvBPFI EnvBSF]
%   Env* = indikator spektrum envelope: jumlah puncak harmonik ke-1 dan ke-2
%          di sekitar frekuensi kerusakan (+-P.envTol Hz, bawaan 3) dibagi median spektrum
%          envelope 5-600 Hz (rasio sinyal terhadap latar).
%   aux  = struct (fe, E, ff) untuk keperluan plot.

x    = x(:);
rmsv = sqrt(mean(x.^2));
pk   = max(abs(x));
mabs = mean(abs(x));
xc   = x - mean(x);
sd   = sqrt(mean(xc.^2));
kurt = mean(xc.^4)/sd^4;
skew = mean(xc.^3)/sd^3;

[fe, E] = envelope_spectrum(x, fs, P.band);
fr = rpm/60;
ff.BPFO = P.mult.BPFO*fr;
ff.BPFI = P.mult.BPFI*fr;
ff.BSF2 = P.mult.BSF2*fr;
tol = 3;
if isfield(P, 'envTol'), tol = P.envTol; end
eo = env_indicator(fe, E, ff.BPFO, tol);
ei = env_indicator(fe, E, ff.BPFI, tol);
eb = env_indicator(fe, E, ff.BSF2, tol);

F = [rmsv, pk, pk/rmsv, kurt, skew, rmsv/mabs, pk/mabs, eo, ei, eb];
aux.fe = fe;  aux.E = E;  aux.ff = ff;
end

function v = env_indicator(fe, E, f0, tol)
base = median(E(fe >= 5 & fe <= 600)) + 1e-12;
s = 0;
for h = 1:2
    w = fe >= h*f0 - tol & fe <= h*f0 + tol;
    s = s + max(E(w));
end
v = s/base;
end
