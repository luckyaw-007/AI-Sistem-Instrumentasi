function fis = build_mamdani_fis(P)
%BUILD_MAMDANI_FIS  FIS Mamdani penilai tingkat keparahan kerusakan bearing.
%   Input 1 : DFI      = Defect Frequency Index = max(EnvBPFO, EnvBPFI, EnvBSF)
%   Input 2 : RMS      = nilai RMS percepatan (g)
%   Input 3 : Kurtosis = kurtosis sinyal (impulsivitas)
%   Output  : Severity = indeks keparahan 0-100
%   Metode  : AND = min, implikasi = min, agregasi = max, defuzzifikasi = centroid
%   Basis aturan: 27 aturan (3 x 3 x 3), monoton terhadap ketiga input.
%   Membutuhkan Fuzzy Logic Toolbox (R2018b atau lebih baru).
%
%   build_mamdani_fis(P): fungsi keanggotaan RMS diskalakan dengan P.ampScale
%   (hasil kalibrasi baseline mesin sehat). DFI dan kurtosis tidak bergantung
%   pada skala amplitudo sehingga tidak diubah. Tanpa argumen = skala 1.

s = 1;
if nargin >= 1 && isfield(P, 'ampScale'), s = P.ampScale; end

fis = mamfis('Name', 'BearingSeverity');

fis = addInput(fis, [0 150], 'Name', 'DFI');
fis = addMF(fis, 'DFI', 'trapmf', [0 0 6 15],       'Name', 'Rendah');
fis = addMF(fis, 'DFI', 'trimf',  [8 35 70],        'Name', 'Sedang');
fis = addMF(fis, 'DFI', 'trapmf', [45 90 150 150],  'Name', 'Tinggi');

fis = addInput(fis, [0 0.4]*s, 'Name', 'RMS');
fis = addMF(fis, 'RMS', 'trapmf', [0 0 0.09 0.11]*s,    'Name', 'Rendah');
fis = addMF(fis, 'RMS', 'trimf',  [0.09 0.13 0.18]*s,   'Name', 'Sedang');
fis = addMF(fis, 'RMS', 'trapmf', [0.14 0.2 0.4 0.4]*s, 'Name', 'Tinggi');

fis = addInput(fis, [0 30], 'Name', 'Kurtosis');
fis = addMF(fis, 'Kurtosis', 'trapmf', [0 0 3.3 4.5],   'Name', 'Rendah');
fis = addMF(fis, 'Kurtosis', 'trimf',  [3.5 7 11],      'Name', 'Sedang');
fis = addMF(fis, 'Kurtosis', 'trapmf', [9 14 30 30],    'Name', 'Tinggi');

fis = addOutput(fis, [0 100], 'Name', 'Severity');
fis = addMF(fis, 'Severity', 'trimf', [0 0 20],     'Name', 'Normal');
fis = addMF(fis, 'Severity', 'trimf', [5 25 45],    'Name', 'Ringan');
fis = addMF(fis, 'Severity', 'trimf', [30 50 70],   'Name', 'Sedang');
fis = addMF(fis, 'Severity', 'trimf', [55 75 95],   'Name', 'Berat');
fis = addMF(fis, 'Severity', 'trimf', [80 100 100], 'Name', 'Kritis');

% Tabel aturan R(iDFI, iRMS, iKurt) -> indeks MF output
% (1=Normal 2=Ringan 3=Sedang 4=Berat 5=Kritis)
R = zeros(3,3,3);
R(1,1,:) = reshape([1 1 2],1,1,3);   R(1,2,:) = reshape([1 2 2],1,1,3);   R(1,3,:) = reshape([2 3 3],1,1,3);
R(2,1,:) = reshape([2 2 3],1,1,3);   R(2,2,:) = reshape([2 3 3],1,1,3);   R(2,3,:) = reshape([3 4 4],1,1,3);
R(3,1,:) = reshape([3 3 4],1,1,3);   R(3,2,:) = reshape([3 3 4],1,1,3);   R(3,3,:) = reshape([4 5 5],1,1,3);

ruleList = zeros(27, 6);
n = 0;
for i = 1:3
    for j = 1:3
        for k = 1:3
            n = n + 1;
            ruleList(n,:) = [i j k R(i,j,k) 1 1];   % bobot 1, operator AND
        end
    end
end
fis = addRule(fis, ruleList);
end
