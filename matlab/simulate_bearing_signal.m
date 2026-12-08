function x = simulate_bearing_signal(cls, sev, rpm, noise, P)
%SIMULATE_BEARING_SIGNAL  Model fenomenologis sinyal vibrasi bearing.
%   x = SIMULATE_BEARING_SIGNAL(cls, sev, rpm, noise, P)
%     cls   : 0 = Normal, 1 = Outer race, 2 = Inner race, 3 = Ball
%     sev   : tingkat keparahan 0..1 (skala amplitudi impuls)
%     rpm   : kecepatan poros (rpm)
%     noise : simpangan baku derau broadband (g)
%     P     : struct dari bearing_params()
%     x     : sinyal percepatan (g), vektor kolom P.N x 1
%
%   Model: x(t) = komponen poros (1x, 2x fr) + derau Gaussian
%               + sum_k A_k q(t_k) h(t - t_k)
%   h(t) = respon impuls resonansi struktur (orde-2 teredam), t_k = deretan
%   tumbukan pada frekuensi kerusakan dengan jitter slip 1%, q(t) = modulasi
%   amplitudi oleh zona beban (inner race: fr, ball: FTF, outer race: tetap).

N  = P.N;  fs = P.fs;
t  = (0:N-1)'/fs;
fr = rpm/60;

% --- komponen poros (unbalance ringan) + derau ---
x = (0.02 + 0.03*rand)*sin(2*pi*fr*t + 2*pi*rand) + ...
    (0.01 + 0.02*rand)*sin(2*pi*2*fr*t + 2*pi*rand);
x = x + noise*randn(N,1);

if cls > 0
    switch cls
        case 1, f0 = P.mult.BPFO*fr;
        case 2, f0 = P.mult.BPFI*fr;
        case 3, f0 = P.mult.BSF2*fr;
    end
    % --- respon impuls resonansi struktur ---
    fn   = 2800 + 1000*rand;            % frekuensi resonansi (Hz)
    zeta = 0.04 + 0.03*rand;            % rasio redaman
    Lh   = round(0.004*fs);
    th   = (0:Lh-1)'/fs;
    h    = exp(-zeta*2*pi*fn*th).*sin(2*pi*fn*sqrt(1-zeta^2)*th);

    % --- deretan tumbukan dengan jitter (slip) ---
    Tf = 1/f0;
    nk = floor(P.T*f0) + 1;
    tk = (0:nk-1)'*Tf + 0.01*Tf*randn(nk,1) + Tf*rand;

    % --- modulasi amplitudi zona beban ---
    switch cls
        case 1, q = ones(nk,1);
        case 2, q = 0.6 + 0.4*cos(2*pi*fr*tk);
        case 3, q = 0.6 + 0.4*cos(2*pi*P.mult.FTF*fr*tk);
    end
    amp = P.A0*sev*q.*(1 + 0.1*randn(nk,1));

    imp = zeros(N+Lh,1);
    for k = 1:nk
        i0 = round(tk(k)*fs) + 1;          % indeks MATLAB dimulai dari 1
        if i0 >= 1 && i0 <= N
            imp(i0:i0+Lh-1) = imp(i0:i0+Lh-1) + amp(k)*h;
        end
    end
    x = x + imp(1:N);
end
end
