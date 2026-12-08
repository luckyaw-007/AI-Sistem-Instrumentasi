function Xin = fis_inputs(F, fis)
%FIS_INPUTS  Susun input FIS Mamdani [DFI RMS Kurtosis] dari matriks fitur F.
%   Nilai dipotong (clip) ke rentang semesta pembicaraan tiap input.
Xin = [max(F(:,8:10), [], 2), F(:,1), F(:,4)];
for i = 1:3
    rg = fis.Inputs(i).Range;
    Xin(:,i) = min(max(Xin(:,i), rg(1)), rg(2));
end
end
