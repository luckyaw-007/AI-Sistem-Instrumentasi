function P = lengkapi_param(P)
%LENGKAPI_PARAM  Lengkapi struct parameter dengan nilai bawaan.
%   Menjaga kompatibilitas model lama (model_bearing.mat versi awal) yang
%   belum memiliki field profil, ampScale, envTol, extra, dll.
def.profil    = 'CWRU_6205';
def.mesin     = 'Test-rig CWRU (motor induksi 2 HP)';
def.bearing   = 'SKF 6205-2RS JEM (drive end)';
def.fs        = 12000;
def.T         = 1.0;
def.band      = [2000 5000];
def.envTol    = 3;
def.A0        = 1.5;
def.noiseLo   = 0.04;
def.noiseSpan = 0.06;
def.sevLo     = 0.05;
def.sevSpan   = 0.95;
def.rpmJitter = 5;
def.ampScale  = 1;
def.extra     = struct('mult', [], 'amp', []);
def.sumberMult = 'geometri bearing';
def.kalibrasi = 'belum ada (ampScale = 1)';
fn = fieldnames(def);
for i = 1:numel(fn)
    if ~isfield(P, fn{i})
        P.(fn{i}) = def.(fn{i});
    end
end
if ~isfield(P, 'N')
    P.N = round(P.fs*P.T);
end
end
