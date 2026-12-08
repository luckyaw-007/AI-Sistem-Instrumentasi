function BearingDiagnosisApp()
%BEARINGDIAGNOSISAPP  Simulator GUI diagnosis kerusakan bearing (JST + Fuzzy).
%   Jalankan main_bearing_fd.m terlebih dahulu untuk membuat model_bearing.mat,
%   kemudian ketik BearingDiagnosisApp di Command Window.
%
%   Fitur:
%   - Simulasi sinyal: pilih kondisi bearing, severity, kecepatan, level noise
%   - Muat sinyal nyata (.mat / .csv), mis. data CWRU (variabel *_DE_time)
%   - Tampilan sinyal waktu, spektrum envelope + penanda BPFO/BPFI/2xBSF
%   - Probabilitas kelas dari JST, gauge indeks keparahan (fusi fuzzy),
%     nilai Mamdani & ANFIS, status, dan rekomendasi perawatan
%   - Ekspor laporan diagnosis ke file teks

if ~isfile('model_bearing.mat')
    error('model_bearing.mat tidak ditemukan. Jalankan main_bearing_fd.m terlebih dahulu.');
end
S = load('model_bearing.mat');
model = S.model;
P = model.P;
xFile = [];  fileName = '';  lastR = [];

col = [0.17 0.42 0.69; 0.87 0.42 0.13; 0.18 0.52 0.35; 0.61 0.17 0.17];

% ===================== Tata letak =====================
fig = uifigure('Name', 'Simulator Diagnosis Bearing Motor - JST + Logika Fuzzy', ...
               'Position', [60 60 1280 740]);
gMain = uigridlayout(fig, [1 2]);
gMain.ColumnWidth = {320, '1x'};

% ---------- Panel kiri: pengaturan ----------
pL = uipanel(gMain, 'Title', 'Pengaturan', 'FontWeight', 'bold');
gL = uigridlayout(pL, [12 2]);
gL.RowHeight   = {22, 22, 22, 22, 22, 22, 22, 30, 34, 22, '1x', 30};
gL.ColumnWidth = {120, '1x'};

uilabel(gL, 'Text', 'Sumber sinyal');
ddSrc = uidropdown(gL, 'Items', {'Simulasi', 'File (.mat/.csv)'}, 'ValueChangedFcn', @onSource);

uilabel(gL, 'Text', 'Kondisi bearing');
ddCls = uidropdown(gL, 'Items', P.classes, 'Value', 'Inner Race');

uilabel(gL, 'Text', 'Severity (0-1)');
spSev = uispinner(gL, 'Limits', [0 1], 'Step', 0.05, 'Value', 0.50, 'ValueDisplayFormat', '%.2f');

uilabel(gL, 'Text', 'Kecepatan (rpm)');
efRpm = uieditfield(gL, 'numeric', 'Limits', [300 6000], 'Value', 1797);

uilabel(gL, 'Text', 'Noise (g rms)');
spNoise = uispinner(gL, 'Limits', [0.01 0.20], 'Step', 0.01, 'Value', 0.06, 'ValueDisplayFormat', '%.2f');

uilabel(gL, 'Text', 'fs file (Hz)');
efFs = uieditfield(gL, 'numeric', 'Limits', [1000 200000], 'Value', 12000, 'Enable', 'off');

lblFile = uilabel(gL, 'Text', 'File: -', 'FontAngle', 'italic');
lblFile.Layout.Row = 7;  lblFile.Layout.Column = [1 2];

btnLoad = uibutton(gL, 'Text', 'Muat File Sinyal...', 'ButtonPushedFcn', @onLoad, 'Enable', 'off');
btnLoad.Layout.Row = 8;  btnLoad.Layout.Column = [1 2];

btnRun = uibutton(gL, 'Text', 'SIMULASIKAN & DIAGNOSIS', 'FontWeight', 'bold', ...
                  'BackgroundColor', [0.17 0.42 0.69], 'FontColor', [1 1 1], ...
                  'ButtonPushedFcn', @onRun);
btnRun.Layout.Row = 9;  btnRun.Layout.Column = [1 2];

lblH = uilabel(gL, 'Text', 'Hasil diagnosis', 'FontWeight', 'bold');
lblH.Layout.Row = 10;  lblH.Layout.Column = [1 2];

taOut = uitextarea(gL, 'Editable', 'off', 'FontName', 'Consolas', 'FontSize', 11);
taOut.Layout.Row = 11;  taOut.Layout.Column = [1 2];

btnExp = uibutton(gL, 'Text', 'Ekspor Laporan (.txt)', 'ButtonPushedFcn', @onExport);
btnExp.Layout.Row = 12;  btnExp.Layout.Column = [1 2];

% ---------- Panel kanan: grafik ----------
gR = uigridlayout(gMain, [2 2]);
gR.RowHeight = {'1x', '1x'};  gR.ColumnWidth = {'1x', '1x'};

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
    'ScaleColors', {[0.22 0.63 0.41], [0.84 0.62 0.18], [0.87 0.42 0.13], [0.90 0.24 0.24], [0.45 0.16 0.16]}, ...
    'ScaleColorLimits', [0 20; 20 40; 40 60; 60 80; 80 100], ...
    'MajorTicks', 0:20:100);
lblSev = uilabel(gG, 'Text', '-', 'HorizontalAlignment', 'center', 'FontSize', 14, 'FontWeight', 'bold');
lblDet = uilabel(gG, 'Text', 'Mamdani: -   |   ANFIS: -', 'HorizontalAlignment', 'center');

% ===================== Callback =====================
    function onSource(~, ~)
        isSim = strcmp(ddSrc.Value, 'Simulasi');
        ddCls.Enable   = onoff(isSim);
        spSev.Enable   = onoff(isSim);
        spNoise.Enable = onoff(isSim);
        efFs.Enable    = onoff(~isSim);
        btnLoad.Enable = onoff(~isSim);
    end

    function onLoad(~, ~)
        [f, p] = uigetfile({'*.mat;*.csv;*.txt', 'Sinyal vibrasi (*.mat, *.csv, *.txt)'});
        if isequal(f, 0), return; end
        fp = fullfile(p, f);
        try
            [~, ~, ext] = fileparts(fp);
            if strcmpi(ext, '.mat')
                D = load(fp);
                fn = fieldnames(D);
                k = find(contains(fn, '_DE_time'), 1);          % format CWRU
                if isempty(k)
                    k = find(cellfun(@(v) isnumeric(D.(v)) && numel(D.(v)) > 1000, fn), 1);
                end
                xFile = double(D.(fn{k}));
            else
                M = readmatrix(fp);
                xFile = M(:, 1);
            end
            xFile = xFile(~isnan(xFile));
            fileName = f;
            lblFile.Text = sprintf('File: %s (%d sampel)', f, numel(xFile));
        catch ME
            uialert(fig, ME.message, 'Gagal memuat file');
        end
    end

    function onRun(~, ~)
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
            if fs < 10000
                uialert(fig, 'fs < 10 kHz: pita envelope 2-5 kHz tidak dapat dianalisis dengan baik.', ...
                        'Peringatan', 'Icon', 'warning');
            end
        end
        R = diagnose_bearing(x, fs, rpm, model);
        lastR = R;  lastR.src = src;  lastR.rpm = rpm;

        % --- sinyal waktu ---
        n = min(numel(R.x), round(0.2*fs));
        plot(axT, (0:n-1)/fs*1000, R.x(1:n), 'Color', col(max(R.classIdx,1),:), 'LineWidth', 0.6);
        % --- spektrum envelope ---
        m = R.fe <= 500;
        plot(axE, R.fe(m), R.E(m), 'k', 'LineWidth', 0.7);
        xline(axE, R.ff.BPFO, '--', 'BPFO', 'Color', col(2,:), 'LineWidth', 1);
        xline(axE, R.ff.BPFI, '--', 'BPFI', 'Color', col(3,:), 'LineWidth', 1);
        xline(axE, R.ff.BSF2, '--', '2xBSF', 'Color', col(4,:), 'LineWidth', 1);
        % --- probabilitas JST ---
        b = bar(axP, 100*R.p, 'FaceColor', 'flat');
        b.CData = col;
        axP.XTick = 1:4;  axP.XTickLabel = P.classes;  axP.YLim = [0 110];
        text(axP, 1:4, 100*R.p + 5, compose('%.1f%%', 100*R.p(:)), 'HorizontalAlignment', 'center');
        % --- gauge keparahan ---
        gauge.Value = R.sf;
        lblSev.Text = sprintf('%.1f / 100  ->  %s', R.sf, upper(R.catName));
        lblDet.Text = sprintf('Mamdani: %.1f   |   ANFIS: %.1f', R.si, R.sa);
        % --- teks hasil ---
        F = R.features;
        taOut.Value = { ...
            sprintf('Sumber   : %s', src), ...
            sprintf('Kecepatan: %.0f rpm (fr = %.2f Hz)', rpm, rpm/60), ...
            sprintf('BPFO/BPFI/2xBSF: %.1f / %.1f / %.1f Hz', R.ff.BPFO, R.ff.BPFI, R.ff.BSF2), ...
            '----------------------------------', ...
            sprintf('RMS      : %.3f g', F(1)), ...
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
        fprintf(fid, '%s=%.3f  ', P.classes{1}, lastR.p(1), P.classes{2}, lastR.p(2), ...
                P.classes{3}, lastR.p(3), P.classes{4}, lastR.p(4));
        fprintf(fid, '\nFitur: '); fprintf(fid, '%.4f ', lastR.features);
        fprintf(fid, '\n');
        fclose(fid);
        uialert(fig, sprintf('Laporan disimpan: %s', f), 'Ekspor berhasil', 'Icon', 'success');
    end
end

function s = onoff(tf)
if tf, s = 'on'; else, s = 'off'; end
end
