function [fe, E, env] = envelope_spectrum(x, fs, band)
%ENVELOPE_SPECTRUM  Spektrum envelope (demodulasi amplitudo) berbasis FFT.
%   [fe, E, env] = ENVELOPE_SPECTRUM(x, fs, band)
%   1) filter band-pass ideal di domain frekuensi pada pita band = [f1 f2] Hz
%      (daerah resonansi yang dieksitasi tumbukan),
%   2) sinyal analitik via transformasi Hilbert (FFT), envelope = |x_a(t)|,
%   3) spektrum amplitudo satu sisi dari envelope (tanpa komponen DC).
%   Tidak memerlukan Signal Processing Toolbox.

x  = x(:);
N  = numel(x);
X  = fft(x);
f  = (0:N-1)'*fs/N;
f(f > fs/2) = f(f > fs/2) - fs;              % sumbu frekuensi dua sisi
m  = abs(f) >= band(1) & abs(f) <= band(2);
Xb = X.*m;                                   % band-pass ideal

H = zeros(N,1);  H(1) = 1;                   % pengali sinyal analitik
if mod(N,2) == 0
    H(2:N/2) = 2;  H(N/2+1) = 1;
else
    H(2:(N+1)/2) = 2;
end
env  = abs(ifft(Xb.*H));
env  = env - mean(env);
Eall = abs(fft(env))/N*2;
nh   = floor(N/2);
fe   = (0:nh-1)'*fs/N;
E    = Eall(1:nh);
end
