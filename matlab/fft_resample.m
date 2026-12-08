function y = fft_resample(x, fs, fsBaru)
%FFT_RESAMPLE  Ubah frekuensi sampling sinyal dengan metode FFT.
%   y = FFT_RESAMPLE(x, fs, fsBaru)
%   Spektrum dipotong (downsampling, sekaligus filter anti-aliasing ideal)
%   atau ditambah nol (upsampling), lalu ditransformasi balik.
%   Tidak memerlukan Signal Processing Toolbox.
%   Dipakai agar sinyal lapangan (mis. CSI fs = 25,6 kHz) diolah pada fs
%   yang sama dengan data latih model.

x = double(x(:));
N = numel(x);
M = round(N*fsBaru/fs);
if M == N
    y = x;
    return;
end
X = fft(x);
Y = zeros(M, 1);
h = floor(min(N, M)/2);                 % jumlah bin frekuensi positif yang dipertahankan
Y(1:h+1) = X(1:h+1);                    % DC dan frekuensi positif
Y(end-h+2:end) = X(end-h+2:end);        % frekuensi negatif
y = real(ifft(Y))*(M/N);
end
