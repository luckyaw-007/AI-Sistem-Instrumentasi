function Z = anfis_inputs(F)
%ANFIS_INPUTS  Input ANFIS: log10 dari [DFI RMS Kurtosis].
%   Transformasi logaritmik meratakan sebaran fitur yang miring (skewed)
%   sehingga partisi grid fungsi keanggotaan lebih efektif.
Z = log10([max(F(:,8:10), [], 2), F(:,1), F(:,4)]);
end
