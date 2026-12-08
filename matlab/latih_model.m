function model = latih_model(profil, opsi)
%LATIH_MODEL  Bangun dataset, latih JST + FIS Mamdani + ANFIS, evaluasi, simpan.
%   model = LATIH_MODEL(profil, opsi)
%     profil : nama profil di bearing_params.m (bawaan 'CWRU_6205')
%     opsi   : struct (semua opsional)
%       .NPC        jumlah sinyal simulasi per kelas      (bawaan 300)
%       .seed       seed bilangan acak                    (bawaan 42)
%       .grafik     tampilkan grafik & jendela pelatihan  (bawaan true)
%       .fiturNyata path CSV fitur data lapangan BERLABEL (keluaran
%                   batch_diagnosis: fitur_segmen.csv). Baris berlabel
%                   Normal/Outer Race/Inner Race/Ball ikut melatih JST.
%                   Kosongkan ('') jika belum ada data lapangan.
%   Keluaran disimpan ke:
%     model_<profil>.mat (+ model_bearing.mat untuk profil CWRU_6205)
%     folder hasil (CWRU_6205) atau hasil_<profil> (profil lain)
%
%   Untuk profil CWRU_6205 dengan opsi bawaan, hasilnya identik dengan
%   versi awal main_bearing_fd.m (dataset, pembagian data, dan model).

if nargin < 1 || isempty(profil), profil = 'CWRU_6205'; end
if nargin < 2, opsi = struct(); end
def = struct('NPC', 300, 'seed', 42, 'grafik', true, 'fiturNyata', '');
fn = fieldnames(def);
for i = 1:numel(fn)
    if ~isfield(opsi, fn{i}) || isempty(opsi.(fn{i}))
        opsi.(fn{i}) = def.(fn{i});
    end
end
vis = 'on';  if ~opsi.grafik, vis = 'off'; end
figs = gobjects(0);

rng(opsi.seed);                            % reprodusibilitas
P = bearing_params(profil);                % (tidak memakai bilangan acak)
profil = P.profil;
if strcmp(profil, 'CWRU_6205')
    outDir = fullfile(pwd, 'hasil');
else
    outDir = fullfile(pwd, ['hasil_' profil]);
end
if ~exist(outDir, 'dir'), mkdir(outDir); end
featNames = {'RMS','Peak','CrestFactor','Kurtosis','Skewness','ShapeFactor', ...
             'ImpulseFactor','EnvBPFO','EnvBPFI','EnvBSF'};
col = [0.17 0.42 0.69; 0.87 0.42 0.13; 0.18 0.52 0.35; 0.61 0.17 0.17];
rpmA = P.rpms(1);                          % rpm contoh grafik
rpmB = P.rpms(min(2, numel(P.rpms)));

fprintf('=== PROFIL %s: %s | %s ===\n', profil, P.mesin, P.bearing);
fprintf('Pengali frekuensi (x fr, %s): BPFO=%.4f BPFI=%.4f 2xBSF=%.4f FTF=%.4f\n', ...
    P.sumberMult, P.mult.BPFO, P.mult.BPFI, P.mult.BSF2, P.mult.FTF);
fprintf('fs = %.0f Hz, segmen %.2f s, ampScale = %.3f, komponen tambahan: %d\n', ...
    P.fs, P.T, P.ampScale, numel(P.extra.mult));

%% 1-2. Dataset simulasi & ekstraksi fitur --------------------------------
fprintf('Membangkitkan %d sinyal vibrasi dan mengekstraksi fitur...\n', 4*opsi.NPC);
tic;
[X, y, sev, rpmv] = generate_dataset(P, opsi.NPC);
fprintf('  selesai dalam %.1f s\n', toc);
nSim = numel(y);
idx = randperm(nSim);                      % pembagian 70/15/15 (acak)
ntr = round(0.70*nSim);  nva = round(0.15*nSim);
itr = idx(1:ntr);  iva = idx(ntr+1:ntr+nva);  ite = idx(ntr+nva+1:end);
rmsNormalSim = median(X(y == 0, 1));       % acuan kalibrasi baseline
save(fullfile(outDir, 'dataset_fitur.mat'), 'X', 'y', 'sev', 'rpmv', 'itr', 'iva', 'ite', 'featNames');

%% 2b. (Opsional) tambahkan data lapangan berlabel ke data latih JST ------
nNyata = 0;
if ~isempty(opsi.fiturNyata)
    Tn = readtable(opsi.fiturNyata, 'TextType', 'string');
    lab = string(Tn.label);
    [ok, loc] = ismember(lab, string(P.classes));
    ok = ok & all(isfinite(Tn{:, featNames}), 2);   % buang baris gagal/NaN
    if any(ok)
        Xn = Tn{ok, featNames};
        yn = loc(ok) - 1;
        nNyata = size(Xn, 1);
        X   = [X; Xn];
        y   = [y; yn];
        sev = [sev; NaN(nNyata, 1)];       % severity data lapangan tidak diketahui
        itr = [itr, nSim+1:nSim+nNyata];
        fprintf('Data lapangan berlabel ditambahkan ke data latih JST: %d segmen\n', nNyata);
    else
        warning('Tidak ada baris berlabel valid di %s (label harus: %s).', ...
            opsi.fiturNyata, strjoin(P.classes, ', '));
    end
end
nTot = numel(y);

%% 3. JST: klasifikasi jenis kerusakan ------------------------------------
T = zeros(4, nTot);
T(sub2ind(size(T), (y+1)', 1:nTot)) = 1;          % target one-hot

net = patternnet(12, 'trainscg');                 % 10-12-4, tansig-softmax
net.layers{1}.transferFcn = 'tansig';
net.divideFcn = 'divideind';
net.divideParam.trainInd = itr;
net.divideParam.valInd   = iva;
net.divideParam.testInd  = ite;
net.trainParam.epochs    = 1000;
net.trainParam.max_fail  = 20;                    % early stopping
net.trainParam.showWindow = opsi.grafik;
[net, tr] = train(net, X', T);

Pr = net(X');
[~, yhat] = max(Pr, [], 1);
yhat = yhat' - 1;
acc = @(ii) mean(yhat(ii) == y(ii));
fprintf('\n=== JST ===\nAkurasi latih %.2f%% | validasi %.2f%% | uji %.2f%%\n', ...
    100*acc(itr), 100*acc(iva), 100*acc(ite));
if nNyata > 0
    iN = nSim+1:nTot;
    fprintf('Akurasi pada data lapangan yang ikut dilatih: %.2f%% (bukan uji independen)\n', 100*acc(iN));
end

cm = zeros(4);
for k = ite
    cm(y(k)+1, yhat(k)+1) = cm(y(k)+1, yhat(k)+1) + 1;
end
disp('Confusion matrix data uji (baris = aktual, kolom = prediksi):'); disp(cm);
prec = diag(cm)'./max(sum(cm,1),1);  rec = diag(cm)'./max(sum(cm,2)',1);
f1 = 2*prec.*rec./max(prec+rec, eps);
for c = 1:4
    fprintf('  %-11s precision %.3f recall %.3f F1 %.3f\n', P.classes{c}, prec(c), rec(c), f1(c));
end

%% 4. FIS Mamdani: indeks keparahan berbasis pengetahuan pakar -------------
fisM = build_mamdani_fis(P);
SI = evalfis(fisM, fis_inputs(X, fisM));
tgt = 100*sev;
catOf  = @(v) 1 + sum(v(:) >= P.catEdges, 2);
catTrue = catOf(tgt);
cM = catOf(SI);
rmseM = sqrt(mean((SI(ite) - tgt(ite)).^2));
rM = corr_p(SI(ite), tgt(ite));
fprintf('\n=== FIS Mamdani ===\nRMSE uji %.2f | r = %.3f | akurasi kategori %.1f%% (+-1: %.1f%%)\n', ...
    rmseM, rM, 100*mean(cM(ite)==catTrue(ite)), 100*mean(abs(cM(ite)-catTrue(ite))<=1));

%% 5. ANFIS: indeks keparahan berbasis data (hanya data simulasi) ----------
itrA = itr(~isnan(sev(itr)));
Z = anfis_inputs(X);
gopt = genfisOptions('GridPartition');
gopt.NumMembershipFunctions       = 3;
gopt.InputMembershipFunctionType  = 'gbellmf';
gopt.OutputMembershipFunctionType = 'linear';
fisA0 = genfis(Z(itrA,:), tgt(itrA), gopt);       % 27 aturan Sugeno orde-1
aopt = anfisOptions('InitialFIS', fisA0, 'EpochNumber', 60, ...
                    'ValidationData', [Z(iva,:) tgt(iva)]);
aopt.DisplayANFISInformation = 0;  aopt.DisplayErrorValues = 0;
aopt.DisplayStepSize = 0;          aopt.DisplayFinalResults = 0;
[~, trErr, ~, fisAv, vaErr] = anfis([Z(itrA,:) tgt(itrA)], aopt);   % hybrid learning
SA = min(max(evalfis(fisAv, Z), 0), 100);
cA = catOf(SA);
rmseA = sqrt(mean((SA(ite) - tgt(ite)).^2));
rA = corr_p(SA(ite), tgt(ite));
fprintf('\n=== ANFIS ===\nRMSE uji %.2f | r = %.3f | akurasi kategori %.1f%% (+-1: %.1f%%)\n', ...
    rmseA, rA, 100*mean(cA(ite)==catTrue(ite)), 100*mean(abs(cA(ite)-catTrue(ite))<=1));

SF = 0.5*(SI + SA);                                 % fusi pakar + data
cF = catOf(SF);
rmseF = sqrt(mean((SF(ite) - tgt(ite)).^2));
rF = corr_p(SF(ite), tgt(ite));
fprintf('\n=== Fusi (Mamdani+ANFIS)/2 ===\nRMSE uji %.2f | r = %.3f | akurasi kategori %.1f%% (+-1: %.1f%%)\n', ...
    rmseF, rF, 100*mean(cF(ite)==catTrue(ite)), 100*mean(abs(cF(ite)-catTrue(ite))<=1));

%% 6. Simpan model ---------------------------------------------------------
model.net = net;  model.fisM = fisM;  model.fisA = fisAv;  model.P = P;
model.featNames = featNames;
model.profil = profil;
model.rmsNormalSim = rmsNormalSim;
model.nDataLapangan = nNyata;
model.tanggal = datestr(now);
model.metrik = struct('accLatih', acc(itr), 'accVal', acc(iva), 'accUji', acc(ite), ...
    'rmseMamdani', rmseM, 'rmseANFIS', rmseA, 'rmseFusi', rmseF, 'cm', cm);
fModel = ['model_' profil '.mat'];
save(fModel, 'model');
if strcmp(profil, 'CWRU_6205')
    save('model_bearing.mat', 'model');            % kompatibel versi awal
end
writeFIS(fisM,  fullfile(outDir, 'BearingSeverity_Mamdani'));
writeFIS(fisAv, fullfile(outDir, 'BearingSeverity_ANFIS'));
fprintf('\nModel disimpan: %s\n', fModel);

%% 7. Grafik ---------------------------------------------------------------
% (a) Sinyal waktu 4 kondisi
rng(7);
n150 = round(0.15*P.fs);
figs(end+1) = figure('Name','Sinyal waktu','Position',[50 50 800 650],'Visible',vis);
ex = cell(1,4);
for c = 0:3
    if c == 0, s = 0; else, s = 0.6; end
    ex{c+1} = simulate_bearing_signal(c, s, rpmA, 0.06*P.ampScale, P);
    subplot(4,1,c+1);
    t = (0:n150-1)/P.fs*1000;
    plot(t, ex{c+1}(1:n150), 'Color', col(c+1,:), 'LineWidth', 0.6); grid on;
    ylabel('a (g)'); title(P.classes{c+1});
end
xlabel('Waktu (ms)');
saveas(figs(end), fullfile(outDir, 'fig_sinyal_waktu.png'));

% (b) Spektrum envelope + penanda frekuensi kerusakan
figs(end+1) = figure('Name','Spektrum envelope','Position',[50 50 800 650],'Visible',vis);
fr = rpmA/60;
fmaxPlot = max(500, ceil(2.2*max([P.mult.BPFO P.mult.BPFI P.mult.BSF2])*fr/100)*100);
for c = 1:4
    [fe, E] = envelope_spectrum(ex{c}, P.fs, P.band);
    m = fe <= fmaxPlot;
    subplot(4,1,c);
    plot(fe(m), E(m), 'Color', col(c,:), 'LineWidth', 0.7); grid on; hold on;
    xline(P.mult.BPFO*fr, 'k--', 'BPFO');
    xline(P.mult.BPFI*fr, 'k:',  'BPFI');
    xline(P.mult.BSF2*fr, 'k-.', '2xBSF');
    ylabel('|E(f)|'); title(P.classes{c});
end
xlabel('Frekuensi (Hz)');
saveas(figs(end), fullfile(outDir, 'fig_spektrum_envelope.png'));

% (c) Confusion matrix data uji
figs(end+1) = figure('Name','Confusion matrix','Position',[100 100 520 450],'Visible',vis);
imagesc(cm); colormap([linspace(1,0.35,64)' linspace(1,0.6,64)' linspace(1,0.85,64)']); colorbar;
for i = 1:4
    for j = 1:4
        text(j, i, num2str(cm(i,j)), 'HorizontalAlignment','center', 'FontWeight','bold');
    end
end
set(gca, 'XTick', 1:4, 'XTickLabel', P.classes, 'YTick', 1:4, 'YTickLabel', P.classes);
xlabel('Prediksi JST'); ylabel('Kelas sebenarnya');
title(sprintf('Confusion matrix data uji (akurasi %.1f%%)', 100*acc(ite)));
saveas(figs(end), fullfile(outDir, 'fig_confusion_matrix.png'));

% (d) Kinerja pelatihan JST
hp = plotperform(tr);
hp.Visible = vis;
figs(end+1) = hp;
saveas(hp, fullfile(outDir, 'fig_jst_performance.png'));

% (e) Sebaran fitur
figs(end+1) = figure('Name','Sebaran fitur','Position',[50 50 900 380],'Visible',vis);
subplot(1,2,1); hold on; grid on;
for c = 0:3
    m = y == c; scatter(X(m,4), X(m,1), 8, col(c+1,:), 'filled', 'MarkerFaceAlpha', 0.5);
end
set(gca, 'XScale', 'log'); xlabel('Kurtosis'); ylabel('RMS (g)'); legend(P.classes, 'Location', 'northwest');
subplot(1,2,2); hold on; grid on;
for c = 0:3
    m = y == c; scatter(X(m,8), X(m,9), 8, col(c+1,:), 'filled', 'MarkerFaceAlpha', 0.5);
end
set(gca, 'XScale', 'log', 'YScale', 'log'); xlabel('Indikator envelope BPFO'); ylabel('Indikator envelope BPFI');
saveas(figs(end), fullfile(outDir, 'fig_sebaran_fitur.png'));

% (f) Fungsi keanggotaan FIS Mamdani
figs(end+1) = figure('Name','Fungsi keanggotaan','Position',[50 50 900 600],'Visible',vis);
subplot(2,2,1); plotmf(fisM, 'input', 1); title('Input DFI');
subplot(2,2,2); plotmf(fisM, 'input', 2); title('Input RMS (g)');
subplot(2,2,3); plotmf(fisM, 'input', 3); title('Input Kurtosis');
subplot(2,2,4); plotmf(fisM, 'output', 1); title('Output Indeks Keparahan');
saveas(figs(end), fullfile(outDir, 'fig_fungsi_keanggotaan.png'));

% (g) Permukaan FIS (Kurtosis = 6)
figs(end+1) = figure('Name','Permukaan FIS','Visible',vis);
sopt = gensurfOptions('InputIndex', [1 2], 'ReferenceInputs', [NaN NaN 6]);
gensurf(fisM, sopt); title('Permukaan FIS Mamdani (Kurtosis = 6)');
saveas(figs(end), fullfile(outDir, 'fig_permukaan_fis.png'));

% (h) Keparahan estimasi vs sebenarnya (data uji)
figs(end+1) = figure('Name','Estimasi keparahan','Position',[50 50 900 400],'Visible',vis);
est = {SI, SA};  nm = {'FIS Mamdani', 'ANFIS'};  rr = [rM rA];
for s = 1:2
    subplot(1,2,s); hold on; grid on;
    for c = 0:3
        m = ite(y(ite) == c);
        scatter(tgt(m), est{s}(m), 12, col(c+1,:), 'filled');
    end
    plot([0 100], [0 100], 'k--');
    xlabel('Severity sebenarnya \times 100'); ylabel('Indeks keparahan estimasi');
    title(sprintf('%s (data uji, r = %.3f)', nm{s}, rr(s)));
end
legend(P.classes, 'Location', 'northwest');
saveas(figs(end), fullfile(outDir, 'fig_severity_estimasi.png'));

% (i) Kurva pelatihan ANFIS
figs(end+1) = figure('Name','Pelatihan ANFIS','Visible',vis);
plot(trErr, 'LineWidth', 1.2); hold on; plot(vaErr, 'LineWidth', 1.2); grid on;
xlabel('Epoch'); ylabel('RMSE'); legend('Latih', 'Validasi');
title('Kurva pelatihan ANFIS (hybrid learning)');
saveas(figs(end), fullfile(outDir, 'fig_anfis_training.png'));

% (j) Contoh diagnosis terintegrasi
rng(11);
xd = simulate_bearing_signal(2, 0.65, rpmB, 0.07*P.ampScale, P);
Rd = diagnose_bearing(xd, P.fs, rpmB, model);
n200 = round(0.2*P.fs);
figs(end+1) = figure('Name','Contoh diagnosis','Position',[50 50 1000 620],'Visible',vis);
subplot(2,2,1); t = (0:n200-1)/P.fs*1000; plot(t, xd(1:n200), 'Color', col(3,:)); grid on;
xlabel('Waktu (ms)'); ylabel('a (g)'); title(sprintf('Sinyal vibrasi masukan (%.0f rpm)', rpmB));
subplot(2,2,2); m = Rd.fe <= fmaxPlot; plot(Rd.fe(m), Rd.E(m), 'k'); grid on; hold on;
xline(Rd.ff.BPFO, '--', 'BPFO', 'Color', col(2,:)); xline(Rd.ff.BPFI, '--', 'BPFI', 'Color', col(3,:));
xline(Rd.ff.BSF2, '--', '2xBSF', 'Color', col(4,:)); xlabel('Frekuensi (Hz)');
title(sprintf('Spektrum envelope (%.0f-%.0f kHz)', P.band(1)/1000, P.band(2)/1000));
subplot(2,2,3); b = bar(100*Rd.p); b.FaceColor = 'flat'; b.CData = col; grid on;
set(gca, 'XTickLabel', P.classes, 'XTickLabelRotation', 20); ylabel('Probabilitas (%)'); ylim([0 110]); title('Keluaran JST: jenis kerusakan');
subplot(2,2,4); barh([Rd.sf Rd.sa Rd.si], 'FaceColor', [0.18 0.22 0.28]); xlim([0 100]); grid on;
set(gca, 'YTickLabel', {'Fusi', 'ANFIS', 'FIS Mamdani'}); xlabel('Indeks keparahan (0-100)');
for e = P.catEdges, xline(e, ':'); end
title('Keluaran fuzzy: tingkat keparahan');
sgtitle(sprintf('%s | Indeks %.0f/100 | %s', Rd.status, Rd.sf, Rd.rekom), 'FontWeight', 'bold', 'FontSize', 10);
saveas(figs(end), fullfile(outDir, 'fig_contoh_diagnosis.png'));

%% 8. Ringkasan hasil ------------------------------------------------------
fid = fopen(fullfile(outDir, 'ringkasan_hasil.txt'), 'w');
fprintf(fid, 'RINGKASAN HASIL SIMULASI (%s)\n', datestr(now));
fprintf(fid, 'Profil: %s | %s | %s | ampScale %.3f\n', profil, P.mesin, P.bearing, P.ampScale);
fprintf(fid, 'Jumlah data: latih %d (termasuk %d segmen data lapangan), validasi %d, uji %d\n', ...
    numel(itr), nNyata, numel(iva), numel(ite));
fprintf(fid, 'JST  akurasi latih %.2f%%, validasi %.2f%%, uji %.2f%%, epoch terbaik %d\n', ...
    100*acc(itr), 100*acc(iva), 100*acc(ite), tr.best_epoch);
fprintf(fid, 'Confusion matrix uji:\n'); fprintf(fid, '%5d %5d %5d %5d\n', cm');
for c = 1:4
    fprintf(fid, '  %-11s P=%.3f R=%.3f F1=%.3f\n', P.classes{c}, prec(c), rec(c), f1(c));
end
fprintf(fid, 'Mamdani RMSE uji %.2f, r %.3f, akurasi kategori %.1f%%\n', rmseM, rM, 100*mean(cM(ite)==catTrue(ite)));
fprintf(fid, 'ANFIS   RMSE uji %.2f, r %.3f, akurasi kategori %.1f%%\n', rmseA, rA, 100*mean(cA(ite)==catTrue(ite)));
fprintf(fid, 'Fusi    RMSE uji %.2f, r %.3f, akurasi kategori %.1f%%\n', rmseF, rF, 100*mean(cF(ite)==catTrue(ite)));
fclose(fid);
fprintf('\nSelesai. Grafik & ringkasan di folder: %s\n', outDir);
if ~opsi.grafik
    close(figs(isvalid(figs)));
end
end

%% Fungsi lokal ------------------------------------------------------------
function r = corr_p(a, b)
% Koefisien korelasi Pearson (tanpa Statistics Toolbox)
a = a(:) - mean(a);  b = b(:) - mean(b);
r = sum(a.*b)/sqrt(sum(a.^2)*sum(b.^2));
end
