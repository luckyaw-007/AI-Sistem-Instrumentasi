function BearingDiagnosisApp()
%BEARINGDIAGNOSISAPP  Simulator & aplikasi diagnosis kerusakan bearing (JST + Fuzzy).
%   Ketik BearingDiagnosisApp di Command Window (folder kerja = folder ini).
%   Model dibaca dari file model_<PROFIL>.mat (hasil main_bearing_fd /
%   latih_model). Model versi awal (model_bearing.mat) tetap dapat dipakai.
%
%   Tab 1 - Diagnosis tunggal : simulasi kondisi bearing atau muat satu file
%           (.mat/.csv/.txt), tampil sinyal, spektrum envelope, probabilitas
%           JST, gauge indeks keparahan, status & rekomendasi, ekspor laporan.
%   Tab 2 - Batch / data lapangan : proses banyak file sekaligus dari daftar
%           pengukuran (.csv) atau folder, tabel hasil, akurasi (jika ada
%           label), ekspor CSV, kalibrasi baseline dari pengukuran mesin sehat.
%   Tab 3 - Profil mesin & adaptasi : parameter bearing/akuisisi model aktif,
%           frekuensi kerusakan, langkah adaptasi ke mesin baru.
%   Tombol "Latih ulang..." : melatih model untuk profil terpilih (dengan
%           kalibrasi & data lapangan berlabel bila ada) langsung dari GUI.

model = [];  P = [];
xFile = [];  fileName = '';  lastR = [];
srcBatch = '';  Tbatch = table();  TsegBatch = table();  Rbatch = {};  batchProfil = '';
col = [0.17 0.42 0.69; 0.87 0.42 0.13; 0.18 0.52 0.35; 0.61 0.17 0.17];
catCol = [0.22 0.63 0.41; 0.84 0.62 0.18; 0.87 0.42 0.13; 0.90 0.24 0.24; 0.45 0.16 0.16];

% ============================ KERANGKA ===================================
fig = uifigure('Name', 'Simulator Diagnosis Bearing Motor - JST + Logika Fuzzy', ...
               'Position', [40 40 1320 780]);
gTop = uigridlayout(fig, [2 1]);
gTop.RowHeight = {30, '1x'};
gTop.Padding = [6 6 6 6];

gBar = uigridlayout(gTop, [1 5]);
gBar.ColumnWidth = {50, 240, 90, 110, '1x'};
gBar.Padding = [0 0 0 0];
uilabel(gBar, 'Text', 'Model:', 'FontWeight', 'bold');
ddModel = uidropdown(gBar, 'Items', {'-'}, 'ValueChangedFcn', @onModel);
uibutton(gBar, 'Text', 'Muat ulang', 'ButtonPushedFcn', @(~,~) refreshModels(''));
uibutton(gBar, 'Text', 'Latih ulang...', 'ButtonPushedFcn', @onTrain);
lblModel = uilabel(gBar, 'Text', '', 'FontAngle', 'italic');

tg = uitabgroup(gTop);
t1 = uitab(tg, 'Title', 'Diagnosis tunggal');
t2 = uitab(tg, 'Title', 'Batch / data lapangan');
t3 = uitab(tg, 'Title', 'Profil mesin & adaptasi');

% ============================ TAB 1 ======================================
g1 = uigridlayout(t1, [1 2]);
g1.ColumnWidth = {320, '1x'};
pL = uipanel(g1, 'Title', 'Pengaturan', 'FontWeight', 'bold');
gL = uigridlayout(pL, [13 2]);
gL.RowHeight   = {22, 22, 22, 22, 22, 22, 22, 22, 30, 34, 22, '1x', 30};
gL.ColumnWidth = {120, '1x'};

uilabel(gL, 'Text', 'Sumber sinyal');
ddSrc = uidropdown(gL, 'Items', {'Simulasi', 'File (.mat/.csv/.txt)'}, 'ValueChangedFcn', @onSource);
uilabel(gL, 'Text', 'Kondisi bearing');
ddCls = uidropdown(gL, 'Items', {'Normal', 'Outer Race', 'Inner Race', 'Ball'}, 'Value', 'Inner Race');
uilabel(gL, 'Text', 'Severity (0-1)');
spSev = uispinner(gL, 'Limits', [0 1], 'Step', 0.05, 'Value', 0.50, 'ValueDisplayFormat', '%.2f');
uilabel(gL, 'Text', 'Kecepatan (rpm)');
efRpm = uieditfield(gL, 'numeric', 'Limits', [60 20000], 'Value', 1797);
uilabel(gL, 'Text', 'Noise (g rms)');
spNoise = uispinner(gL, 'Limits', [0 10], 'Step', 0.01, 'Value', 0.06, 'ValueDisplayFormat', '%.3f');
uilabel(gL, 'Text', 'fs file (Hz)');
efFs = uieditfield(gL, 'numeric', 'Limits', [1000 500000], 'Value', 12000, 'Enable', 'off');
uilabel(gL, 'Text', 'Satuan file');
ddSat = uidropdown(gL, 'Items', {'g', 'm/s2', 'mm/s2'}, 'Value', 'g', 'Enable', 'off');
lblFile = uilabel(gL, 'Text', 'File: -', 'FontAngle', 'italic');
lblFile.Layout.Row = 8;  lblFile.Layout.Column = [1 2];
btnLoad = uibutton(gL, 'Text', 'Muat File Sinyal...', 'ButtonPushedFcn', @onLoad, 'Enable', 'off');
btnLoad.Layout.Row = 9;  btnLoad.Layout.Column = [1 2];
btnRun = uibutton(gL, 'Text', 'SIMULASIKAN & DIAGNOSIS', 'FontWeight', 'bold', ...
                  'BackgroundColor', [0.17 0.42 0.69], 'FontColor', [1 1 1], 'ButtonPushedFcn', @onRun);
btnRun.Layout.Row = 10;  btnRun.Layout.Column = [1 2];
lblH = uilabel(gL, 'Text', 'Hasil diagnosis', 'FontWeight', 'bold');
lblH.Layout.Row = 11;  lblH.Layout.Column = [1 2];
taOut = uitextarea(gL, 'Editable', 'off', 'FontName', 'Consolas', 'FontSize', 11);
taOut.Layout.Row = 12;  taOut.Layout.Column = [1 2];
btnExp = uibutton(gL, 'Text', 'Ekspor Laporan (.txt)', 'ButtonPushedFcn', @onExport);
btnExp.Layout.Row = 13;  btnExp.Layout.Column = [1 2];

gR = uigridlayout(g1, [2 2]);
axT = uiaxes(gR);  title(axT, 'Sinyal vibrasi (200 ms pertama)');
xlabel(axT, 'Waktu (ms)'); ylabel(axT, 'a (g)'); grid(axT, 'on');
axE = uiaxes(gR);  title(axE, 'Spektrum envelope');
xlabel(axE, 'Frekuensi (Hz)'); ylabel(axE, '|E(f)|'); grid(axE, 'on');
axP = uiaxes(gR);  title(axP, 'JST: probabilitas jenis kerusakan');
ylabel(axP, 'Probabilitas (%)'); grid(axP, 'on');
pG = uipanel(gR, 'Title', 'Logika fuzzy: indeks keparahan (fusi Mamdani + ANFIS)');
gG = uigridlayout(pG, [3 1]);
gG.RowHeight = {'1x', 26, 26};
gauge = uigauge(gG, 'semicircular', 'Limits', [0 100], ...
    'ScaleColors', {catCol(1,:), catCol(2,:), catCol(3,:), catCol(4,:), catCol(5,:)}, ...
    'ScaleColorLimits', [0 20; 20 40; 40 60; 60 80; 80 100], 'MajorTicks', 0:20:100);
lblSev = uilabel(gG, 'Text', '-', 'HorizontalAlignment', 'center', 'FontSize', 14, 'FontWeight', 'bold');
lblDet = uilabel(gG, 'Text', 'Mamdani: -   |   ANFIS: -', 'HorizontalAlignment', 'center');

% ============================ TAB 2 ======================================
g2 = uigridlayout(t2, [1 2]);
g2.ColumnWidth = {320, '1x'};
pB = uipanel(g2, 'Title', 'Data lapangan', 'FontWeight', 'bold');
gB = uigridlayout(pB, [12 2]);
gB.RowHeight   = {30, 30, 22, 22, 22, 22, 22, 34, 30, 30, '1x', 30};
gB.ColumnWidth = {130, '1x'};
b1 = uibutton(gB, 'Text', 'Pilih daftar pengukuran (.csv)...', 'ButtonPushedFcn', @onPickList);
b1.Layout.Row = 1;  b1.Layout.Column = [1 2];
b2 = uibutton(gB, 'Text', 'Pilih folder data...', 'ButtonPushedFcn', @onPickFolder);
b2.Layout.Row = 2;  b2.Layout.Column = [1 2];
lblSrc = uilabel(gB, 'Text', 'Sumber: -', 'FontAngle', 'italic');
lblSrc.Layout.Row = 3;  lblSrc.Layout.Column = [1 2];
l4 = uilabel(gB, 'Text', 'fs bawaan (Hz)');  l4.Layout.Row = 4;  l4.Layout.Column = 1;
efFsB = uieditfield(gB, 'numeric', 'Limits', [1000 500000], 'Value', 25600);
efFsB.Layout.Row = 4;  efFsB.Layout.Column = 2;
l5 = uilabel(gB, 'Text', 'rpm bawaan');  l5.Layout.Row = 5;  l5.Layout.Column = 1;
efRpmB = uieditfield(gB, 'numeric', 'Limits', [60 20000], 'Value', 1485);
efRpmB.Layout.Row = 5;  efRpmB.Layout.Column = 2;
l6 = uilabel(gB, 'Text', 'Satuan bawaan');  l6.Layout.Row = 6;  l6.Layout.Column = 1;
ddSatB = uidropdown(gB, 'Items', {'g', 'm/s2', 'mm/s2'}, 'Value', 'g');
ddSatB.Layout.Row = 6;  ddSatB.Layout.Column = 2;
l7 = uilabel(gB, 'Text', 'Maks. segmen/file');  l7.Layout.Row = 7;  l7.Layout.Column = 1;
spSeg = uispinner(gB, 'Limits', [1 100], 'Step', 1, 'Value', 10);
spSeg.Layout.Row = 7;  spSeg.Layout.Column = 2;
b3 = uibutton(gB, 'Text', 'JALANKAN BATCH', 'FontWeight', 'bold', ...
              'BackgroundColor', [0.17 0.42 0.69], 'FontColor', [1 1 1], 'ButtonPushedFcn', @onBatch);
b3.Layout.Row = 8;  b3.Layout.Column = [1 2];
b4 = uibutton(gB, 'Text', 'Ekspor hasil (.csv)', 'ButtonPushedFcn', @onExportBatch);
b4.Layout.Row = 9;  b4.Layout.Column = [1 2];
b5 = uibutton(gB, 'Text', 'Kalibrasi baseline (label Normal)', 'ButtonPushedFcn', @onCalibrate);
b5.Layout.Row = 10;  b5.Layout.Column = [1 2];
taB = uitextarea(gB, 'Editable', 'off', 'FontName', 'Consolas', 'FontSize', 11);
taB.Layout.Row = 11;  taB.Layout.Column = [1 2];
b6 = uibutton(gB, 'Text', 'Buat template daftar pengukuran', 'ButtonPushedFcn', @onTemplate);
b6.Layout.Row = 12;  b6.Layout.Column = [1 2];

gB2 = uigridlayout(g2, [2 1]);
gB2.RowHeight = {'1x', 230};
tbl = uitable(gB2);
gB3 = uigridlayout(gB2, [1 2]);
axSevB = uiaxes(gB3);  title(axSevB, 'Indeks keparahan (fusi) per file');  grid(axSevB, 'on');
axCM = uiaxes(gB3);    title(axCM, 'Prediksi JST');

% ============================ TAB 3 ======================================
g3 = uigridlayout(t3, [1 2]);
g3.ColumnWidth = {'1x', '1x'};
tblP = uitable(g3, 'ColumnName', {'Parameter', 'Nilai'}, 'ColumnWidth', {220, 'auto'});
pA = uipanel(g3, 'Title', 'Langkah adaptasi ke mesin / data lapangan', 'FontWeight', 'bold');
gA = uigridlayout(pA, [3 1]);
gA.RowHeight = {'1x', 30, 30};
uitextarea(gA, 'Editable', 'off', 'FontSize', 12, 'Value', { ...
    '1. ISI PROFIL MESIN di bearing_params.m (mis. KOMPRESOR_M250):', ...
    '   - geometri bearing DE (nb, d, D, phi) dari katalog, ATAU', ...
    '     pengali BPFO/BPFI/BSF2/FTF dari AMS Machinery Manager;', ...
    '   - rpm pelat nama, fs pengukuran (CSI: 2,56 x Fmax);', ...
    '   - jumlah gigi pinion (integral gear drive), bila diketahui.', ...
    '2. LATIH MODEL AWAL: tombol "Latih ulang..." -> pilih profil.', ...
    '3. UKUR dengan CSI: waveform percepatan (g), Fmax >= 10 kHz,', ...
    '   >= 1 detik, titik DE/NDE arah H/V/A. Ekspor ke CSV.', ...
    '4. ISI DAFTAR PENGUKURAN (tombol template di tab Batch):', ...
    '   file, fs, rpm, satuan, lokasi, arah, label, catatan.', ...
    '   label = kondisi sebenarnya bila diketahui (Normal/...).', ...
    '5. JALANKAN BATCH dengan model profil tersebut.', ...
    '6. KALIBRASI BASELINE dari baris berlabel Normal', ...
    '   (menyesuaikan level getaran absolut mesin).', ...
    '7. LATIH ULANG (otomatis memakai kalibrasi; data lapangan', ...
    '   berlabel dapat diikutkan sebagai data latih JST).', ...
    '8. VALIDASI dengan pengukuran berlabel yang TIDAK ikut dilatih.', ...
    '', ...
    'Lihat juga PANDUAN_DATA_LAPANGAN.txt.'});
uibutton(gA, 'Text', 'Buka bearing_params.m', 'ButtonPushedFcn', @(~,~) edit('bearing_params.m'));
uibutton(gA, 'Text', 'Buka PANDUAN_DATA_LAPANGAN.txt', 'ButtonPushedFcn', @(~,~) edit('PANDUAN_DATA_LAPANGAN.txt'));

refreshModels('');

% ============================ FUNGSI MODEL ===============================
    function refreshModels(pilih)
        d = dir('model_*.mat');
        names = {d.name};
        if isempty(names)
            ddModel.Items = {'(belum ada model - jalankan main_bearing_fd)'};
            model = [];  P = [];
            lblModel.Text = 'Belum ada model. Jalankan main_bearing_fd atau klik "Latih ulang...".';
            return;
        end
        % model_bearing.mat diletakkan di akhir (salinan model CWRU)
        isLama = strcmp(names, 'model_bearing.mat');
        names = [names(~isLama), names(isLama)];
        ddModel.Items = names;
        if ~isempty(pilih) && any(strcmp(names, pilih))
            ddModel.Value = pilih;
        elseif any(strcmp(names, 'model_CWRU_6205.mat'))
            ddModel.Value = 'model_CWRU_6205.mat';
        else
            ddModel.Value = names{1};
        end
        loadModel(ddModel.Value);
    end

    function onModel(~, ~)
        if startsWith(ddModel.Value, 'model_')
            loadModel(ddModel.Value);
        end
    end

    function loadModel(f)
        try
            S = load(f);
            model = S.model;
            model.P = lengkapi_param(model.P);
            if ~isfield(model, 'featNames')
                model.featNames = {'RMS','Peak','CrestFactor','Kurtosis','Skewness','ShapeFactor', ...
                                   'ImpulseFactor','EnvBPFO','EnvBPFI','EnvBSF'};
            end
            P = model.P;
            lblModel.Text = sprintf('Profil %s | %s | bearing %s | fs %.0f Hz | ampScale %.3f', ...
                P.profil, P.mesin, P.bearing, P.fs, P.ampScale);
            ddCls.Items = P.classes;
            efRpm.Value = P.rpms(1);
            efFs.Value  = P.fs;
            spNoise.Value = (P.noiseLo + P.noiseSpan/2)*P.ampScale;
            efRpmB.Value = P.rpms(1);
            updateProfileTable();
        catch ME
            uialert(fig, ME.message, 'Gagal memuat model');
        end
    end

    function updateProfileTable()
        if isempty(P), tblP.Data = {}; return; end
        fr = P.rpms(1)/60;
        if isempty(P.extra.mult)
            ekstra = 'tidak ada';
        else
            ekstra = sprintf('%s x fr (amp %s g)', mat2str(P.extra.mult), mat2str(P.extra.amp*P.ampScale, 3));
        end
        geo = 'dari pengali manual';
        if isfield(P, 'nb') && all(isfinite([P.nb P.d P.D]))
            geo = sprintf('nb = %g, d = %.3f mm, D = %.3f mm, phi = %.1f deg', P.nb, P.d, P.D, P.phi*180/pi);
        end
        C = { ...
            'Profil', P.profil; 'Mesin', P.mesin; 'Bearing', P.bearing; ...
            'Geometri bearing', geo; 'Sumber pengali', P.sumberMult; ...
            'BPFO / BPFI (x fr)', sprintf('%.4f / %.4f', P.mult.BPFO, P.mult.BPFI); ...
            '2xBSF / FTF (x fr)', sprintf('%.4f / %.4f', P.mult.BSF2, P.mult.FTF); ...
            'rpm nominal (variasi)', sprintf('%s (+- %g rpm)', mat2str(P.rpms), P.rpmJitter); ...
            sprintf('Frek. kerusakan @%.0f rpm', P.rpms(1)), sprintf('BPFO %.1f | BPFI %.1f | 2xBSF %.1f | FTF %.2f Hz', ...
                P.mult.BPFO*fr, P.mult.BPFI*fr, P.mult.BSF2*fr, P.mult.FTF*fr); ...
            'fs model / segmen', sprintf('%.0f Hz / %.2f s', P.fs, P.T); ...
            'Pita envelope', sprintf('%.0f - %.0f Hz (toleransi +- %g Hz)', P.band(1), P.band(2), P.envTol); ...
            'Komponen tambahan', ekstra; ...
            'Skala amplitudo (ampScale)', sprintf('%.3f', P.ampScale); ...
            'Kalibrasi', P.kalibrasi; ...
            'Derau simulasi (g)', sprintf('%.3f - %.3f', P.noiseLo*P.ampScale, (P.noiseLo+P.noiseSpan)*P.ampScale); ...
            'Amplitudo impuls A0 (g)', sprintf('%.3f', P.A0*P.ampScale)};
        if isfield(model, 'tanggal')
            C(end+1,:) = {'Model dilatih', model.tanggal};
        end
        if isfield(model, 'nDataLapangan')
            C(end+1,:) = {'Segmen data lapangan di data latih', sprintf('%d', model.nDataLapangan)};
        end
        if isfield(model, 'metrik')
            C(end+1,:) = {'Akurasi uji JST (simulasi)', sprintf('%.2f %%', 100*model.metrik.accUji)};
            C(end+1,:) = {'RMSE uji Mamdani / ANFIS / fusi', sprintf('%.2f / %.2f / %.2f', ...
                model.metrik.rmseMamdani, model.metrik.rmseANFIS, model.metrik.rmseFusi)};
        end
        tblP.Data = C;
    end

    function onTrain(~, ~)
        prof = daftarProfil();
        pil = uiconfirm(fig, 'Latih model untuk profil mana? (profil diatur di bearing_params.m)', ...
            'Latih ulang model', 'Options', [prof, {'Batal'}], ...
            'DefaultOption', 1, 'CancelOption', numel(prof) + 1);
        if strcmp(pil, 'Batal'), return; end
        opsi = struct('grafik', false, 'fiturNyata', '');
        if ~isempty(TsegBatch) && strcmp(batchProfil, pil) ...
                && ismember('label', TsegBatch.Properties.VariableNames) ...
                && any(ismember(string(TsegBatch.label), string({'Normal','Outer Race','Inner Race','Ball'})))
            ikut = uiconfirm(fig, ['Sertakan segmen data lapangan berlabel dari batch terakhir ' ...
                'sebagai data latih tambahan JST? (gunakan data lain untuk validasi)'], ...
                'Data lapangan', 'Options', {'Ya', 'Tidak'}, 'DefaultOption', 2);
            if strcmp(ikut, 'Ya')
                opsi.fiturNyata = fullfile(pwd, 'fitur_lapangan_latih.csv');
                writetable(TsegBatch, opsi.fiturNyata);
            end
        end
        dlg = uiprogressdlg(fig, 'Title', 'Melatih model', 'Indeterminate', 'on', ...
            'Message', sprintf('Profil %s: membangkitkan data, melatih JST & ANFIS (1-3 menit)...', pil));
        try
            m = latih_model(pil, opsi);
            close(dlg);
            refreshModels(['model_' m.profil '.mat']);
            uialert(fig, sprintf(['Model %s selesai dilatih.\nAkurasi uji JST (simulasi) %.2f %%\n' ...
                'Grafik & ringkasan: folder hasil%s'], m.profil, 100*m.metrik.accUji, ...
                ternary(strcmp(m.profil, 'CWRU_6205'), '', ['_' m.profil])), 'Selesai', 'Icon', 'success');
        catch ME
            close(dlg);
            uialert(fig, ME.message, 'Pelatihan gagal');
        end
    end

% ============================ FUNGSI TAB 1 ===============================
    function onSource(~, ~)
        isSim = strcmp(ddSrc.Value, 'Simulasi');
        ddCls.Enable   = onoff(isSim);
        spSev.Enable   = onoff(isSim);
        spNoise.Enable = onoff(isSim);
        efFs.Enable    = onoff(~isSim);
        ddSat.Enable   = onoff(~isSim);
        btnLoad.Enable = onoff(~isSim);
    end

    function onLoad(~, ~)
        [f, p] = uigetfile({'*.mat;*.csv;*.txt;*.dat', 'Sinyal vibrasi (*.mat, *.csv, *.txt, *.dat)'});
        if isequal(f, 0), return; end
        try
            [xFile, fsF, info] = import_vibration_data(fullfile(p, f), efFs.Value, ddSat.Value);
            efFs.Value = fsF;
            fileName = f;
            lblFile.Text = sprintf('File: %s (%d sampel, %.2f s, fs %s)', f, numel(xFile), ...
                numel(xFile)/fsF, info.sumberFs);
        catch ME
            uialert(fig, ME.message, 'Gagal memuat file');
        end
    end

    function onRun(~, ~)
        if isempty(model)
            uialert(fig, 'Belum ada model. Jalankan main_bearing_fd atau "Latih ulang...".', 'Model'); return;
        end
        rpm = efRpm.Value;
        if strcmp(ddSrc.Value, 'Simulasi')
            cls = find(strcmp(ddCls.Value, P.classes)) - 1;
            sev = spSev.Value;
            if cls == 0, sev = 0; end
            x  = simulate_bearing_signal(cls, sev, rpm, spNoise.Value, P);
            fs = P.fs;
            src = sprintf('Simulasi %s, severity %.2f', ddCls.Value, sev);
        else
            if isempty(xFile)
                uialert(fig, 'Muat file sinyal terlebih dahulu.', 'Data kosong'); return;
            end
            x = xFile;  fs = efFs.Value;  src = ['File ' fileName];
            if fs < 2.2*P.band(2)
                uialert(fig, sprintf('fs %.0f Hz terlalu rendah untuk pita envelope %.0f-%.0f Hz.', ...
                    fs, P.band(1), P.band(2)), 'Peringatan', 'Icon', 'warning');
            end
        end
        try
            R = diagnose_bearing(x, fs, rpm, model);
        catch ME
            uialert(fig, ME.message, 'Diagnosis gagal'); return;
        end
        lastR = R;  lastR.src = src;  lastR.rpm = rpm;

        n = min(numel(R.x), round(0.2*R.fs));
        plot(axT, (0:n-1)/R.fs*1000, R.x(1:n), 'Color', col(max(R.classIdx,1),:), 'LineWidth', 0.6);
        fmaxPlot = max(500, ceil(2.2*max([R.ff.BPFO R.ff.BPFI R.ff.BSF2])/100)*100);
        m = R.fe <= fmaxPlot;
        plot(axE, R.fe(m), R.E(m), 'k', 'LineWidth', 0.7);
        xline(axE, R.ff.BPFO, '--', 'BPFO', 'Color', col(2,:), 'LineWidth', 1);
        xline(axE, R.ff.BPFI, '--', 'BPFI', 'Color', col(3,:), 'LineWidth', 1);
        xline(axE, R.ff.BSF2, '--', '2xBSF', 'Color', col(4,:), 'LineWidth', 1);
        b = bar(axP, 100*R.p, 'FaceColor', 'flat');
        b.CData = col;
        axP.XTick = 1:4;  axP.XTickLabel = P.classes;  axP.YLim = [0 110];
        text(axP, 1:4, 100*R.p + 5, compose('%.1f%%', 100*R.p(:)), 'HorizontalAlignment', 'center');
        gauge.Value = R.sf;
        lblSev.Text = sprintf('%.1f / 100  ->  %s', R.sf, upper(R.catName));
        lblDet.Text = sprintf('Mamdani: %.1f   |   ANFIS: %.1f', R.si, R.sa);
        F = R.features;
        taOut.Value = { ...
            sprintf('Sumber   : %s', src), ...
            sprintf('Profil   : %s', P.profil), ...
            sprintf('Kecepatan: %.0f rpm (fr = %.2f Hz)', rpm, rpm/60), ...
            sprintf('BPFO/BPFI/2xBSF: %.1f / %.1f / %.1f Hz', R.ff.BPFO, R.ff.BPFI, R.ff.BSF2), ...
            sprintf('fs       : %.0f Hz (dianalisis pada %.0f Hz)', R.fsAsli, R.fs), ...
            sprintf('Segmen   : %d x %.2f s (konsistensi %.0f%%)', R.nSeg, P.T, 100*R.konsistensi), ...
            '----------------------------------', ...
            sprintf('RMS      : %.4f g', F(1)), ...
            sprintf('Kurtosis : %.2f', F(4)), ...
            sprintf('Crest F. : %.2f', F(3)), ...
            sprintf('DFI      : %.1f', max(F(8:10))), ...
            '----------------------------------', ...
            sprintf('JST      : %s (%.1f%%)', R.className, 100*max(R.p)), ...
            sprintf('Keparahan: %.1f (%s)', R.sf, R.catName), ...
            '----------------------------------', ...
            ['STATUS   : ' R.status], ...
            ['TINDAKAN : ' R.rekom]};
    end

    function onExport(~, ~)
        if isempty(lastR)
            uialert(fig, 'Belum ada hasil diagnosis.', 'Info'); return;
        end
        [f, p] = uiputfile('laporan_diagnosis.txt');
        if isequal(f, 0), return; end
        fid = fopen(fullfile(p, f), 'w');
        fprintf(fid, 'LAPORAN DIAGNOSIS BEARING - %s\n', datestr(now));
        fprintf(fid, '%s\n', taOut.Value{:});
        fprintf(fid, '\nProbabilitas JST: ');
        for k = 1:numel(P.classes)
            fprintf(fid, '%s=%.3f  ', P.classes{k}, lastR.p(k));
        end
        fprintf(fid, '\nFitur (rata-rata segmen): '); fprintf(fid, '%.4f ', lastR.features);
        fprintf(fid, '\n');
        fclose(fid);
        uialert(fig, sprintf('Laporan disimpan: %s', f), 'Ekspor berhasil', 'Icon', 'success');
    end

% ============================ FUNGSI TAB 2 ===============================
    function onPickList(~, ~)
        [f, p] = uigetfile({'*.csv', 'Daftar pengukuran (*.csv)'});
        if isequal(f, 0), return; end
        srcBatch = fullfile(p, f);
        lblSrc.Text = ['Sumber: ' f];
    end

    function onPickFolder(~, ~)
        d = uigetdir(pwd, 'Pilih folder data pengukuran');
        if isequal(d, 0), return; end
        srcBatch = d;
        [~, nm] = fileparts(d);
        lblSrc.Text = ['Sumber: folder ' nm];
    end

    function onBatch(~, ~)
        if isempty(model)
            uialert(fig, 'Belum ada model.', 'Model'); return;
        end
        if isempty(srcBatch)
            uialert(fig, 'Pilih daftar pengukuran (.csv) atau folder data terlebih dahulu.', 'Sumber'); return;
        end
        dlg = uiprogressdlg(fig, 'Title', 'Batch', 'Indeterminate', 'on', 'Message', 'Memproses file pengukuran...');
        try
            opsi = struct('fs', efFsB.Value, 'rpm', efRpmB.Value, 'satuan', ddSatB.Value, 'maxSeg', spSeg.Value);
            [Tbatch, TsegBatch, Rbatch] = batch_diagnosis(srcBatch, model, opsi);
            batchProfil = P.profil;
            close(dlg);
        catch ME
            close(dlg);
            uialert(fig, ME.message, 'Batch gagal'); return;
        end
        kol = intersect({'file','lokasi','arah','label','rpm','nSeg','prediksi','konsistensi', ...
                         'S_Mamdani','S_ANFIS','S_Fusi','kategori','status'}, Tbatch.Properties.VariableNames, 'stable');
        tbl.Data = Tbatch(:, kol);
        tampilkanBatch();
    end

    function tampilkanBatch()
        ok = Tbatch.nSeg > 0;
        nF = height(Tbatch);
        % --- grafik keparahan per file ---
        cla(axSevB);
        if any(ok)
            v = Tbatch.S_Fusi;  v(~ok) = 0;
            b = bar(axSevB, v, 'FaceColor', 'flat');
            kc = 1 + sum(v(:) >= P.catEdges, 2);
            b.CData = catCol(kc, :);
            axSevB.YLim = [0 100];  axSevB.XTick = 1:nF;
            for e = P.catEdges, yline(axSevB, e, ':'); end
            xlabel(axSevB, 'Nomor file');  ylabel(axSevB, 'Indeks (0-100)');
        end
        % --- prediksi vs label ---
        cla(axCM);
        lab = string(Tbatch.label);
        adaLabel = ok & lab ~= "";
        txt = {sprintf('File: %d | berhasil: %d | gagal: %d', nF, nnz(ok), nF - nnz(ok))};
        if any(adaLabel)
            cmB = zeros(4);
            for i = find(adaLabel)'
                a = find(strcmp(P.classes, lab(i)));
                q = find(strcmp(P.classes, Tbatch.prediksi(i)));
                if ~isempty(a) && ~isempty(q)
                    cmB(a, q) = cmB(a, q) + 1;
                end
            end
            imagesc(axCM, cmB);
            colormap(axCM, [linspace(1,0.35,64)' linspace(1,0.6,64)' linspace(1,0.85,64)']);
            for i = 1:4
                for j = 1:4
                    text(axCM, j, i, num2str(cmB(i,j)), 'HorizontalAlignment', 'center', 'FontWeight', 'bold');
                end
            end
            axCM.XTick = 1:4;  axCM.YTick = 1:4;
            axCM.XTickLabel = P.classes;  axCM.YTickLabel = P.classes;
            axCM.XLim = [0.5 4.5];  axCM.YLim = [0.5 4.5];  axCM.YDir = 'reverse';
            xlabel(axCM, 'Prediksi');  ylabel(axCM, 'Label');
            accB = mean(Tbatch.benar(adaLabel));
            title(axCM, sprintf('Label vs prediksi (akurasi %.1f%%)', 100*accB));
            txt{end+1} = sprintf('Akurasi jenis kerusakan (berlabel, n=%d): %.1f%%', nnz(adaLabel), 100*accB);
        else
            cnt = zeros(1, 4);
            for k = 1:4, cnt(k) = sum(Tbatch.prediksi(ok) == P.classes{k}); end
            bb = bar(axCM, cnt, 'FaceColor', 'flat');
            bb.CData = col;
            axCM.XTick = 1:4;  axCM.XTickLabel = P.classes;
            title(axCM, 'Jumlah prediksi per kelas (tanpa label)');
        end
        for k = 1:numel(P.catNames)
            txt{end+1} = sprintf('  %-7s: %d file', P.catNames{k}, sum(Tbatch.kategori(ok) == P.catNames{k})); %#ok<AGROW>
        end
        gagal = find(~ok);
        for i = gagal(:)'
            txt{end+1} = sprintf('  %s -> %s', Tbatch.file(i), Tbatch.status(i)); %#ok<AGROW>
        end
        taB.Value = txt;
    end

    function onExportBatch(~, ~)
        if isempty(Tbatch)
            uialert(fig, 'Belum ada hasil batch.', 'Info'); return;
        end
        [f, p] = uiputfile('hasil_batch.csv');
        if isequal(f, 0), return; end
        writetable(Tbatch, fullfile(p, f));
        [~, nm] = fileparts(f);
        if ~isempty(TsegBatch)
            writetable(TsegBatch, fullfile(p, [nm '_segmen.csv']));
        end
        uialert(fig, sprintf('Tersimpan: %s dan %s_segmen.csv', f, nm), 'Ekspor berhasil', 'Icon', 'success');
    end

    function onCalibrate(~, ~)
        if isempty(Tbatch)
            uialert(fig, 'Jalankan batch dengan pengukuran mesin sehat (label = Normal) terlebih dahulu.', 'Info'); return;
        end
        try
            K = kalibrasi_baseline(Tbatch, model, true);
            uialert(fig, sprintf(['Kalibrasi profil %s tersimpan (kalibrasi_%s.mat).\n' ...
                'RMS baseline %.4f g dari %d pengukuran sehat.\nampScale %.3f -> %.3f\n\n' ...
                'Klik "Latih ulang..." dan pilih profil %s agar model memakai kalibrasi ini.'], ...
                K.profil, K.profil, K.rmsBaseline, K.nData, K.ampScaleLama, K.ampScale, K.profil), ...
                'Kalibrasi baseline', 'Icon', 'success');
        catch ME
            uialert(fig, ME.message, 'Kalibrasi gagal');
        end
    end

    function onTemplate(~, ~)
        f = 'daftar_pengukuran_template.csv';
        Tt = table(["kompresor_DE_H_2026-12-01.csv"; "kompresor_DE_V_2026-12-01.csv"; "kompresor_NDE_H_2026-12-01.csv"], ...
            [25600; 25600; 25600], [1485; 1485; 1485], ["g"; "g"; "g"], ["DE"; "DE"; "NDE"], ["H"; "V"; "H"], ...
            ["Normal"; ""; ""], ["bearing baru diganti 2026-10"; "label kosong = tidak diketahui"; ""], ...
            'VariableNames', {'file','fs','rpm','satuan','lokasi','arah','label','catatan'});
        writetable(Tt, f);
        uialert(fig, sprintf('Template dibuat: %s (folder kerja).\nIsi satu baris per file pengukuran.', f), ...
            'Template', 'Icon', 'success');
    end
end

% ============================ FUNGSI LOKAL ===============================
function s = onoff(tf)
if tf, s = 'on'; else, s = 'off'; end
end

function prof = daftarProfil()
% nama profil dibaca dari blok case '...' di bearing_params.m
prof = {'CWRU_6205'};
try
    txt = fileread('bearing_params.m');
    tok = regexp(txt, '\n\s*case\s+''(\w+)''', 'tokens');
    if ~isempty(tok), prof = unique(cellfun(@(c) c{1}, tok, 'UniformOutput', false), 'stable'); end
catch
end
end

function v = ternary(c, a, b)
if c, v = a; else, v = b; end
end
