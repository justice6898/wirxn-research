function [amplitudeDb,curvature] = channelFeatures(h,index)
% Portable MATLAB counterpart of the archived Python method. Each row is one frame.
assert(isvector(index) && isequal(index(:),(-28:28)') && ismatrix(h) && isnumeric(h) && size(h,2)==57);
assert(all(isfinite(h) & abs(h)>0,'all'),'Expected finite nonzero complex channel values');
db = 20*log10(abs(h(:,index~=0)));
amplitudeDb = db-mean(db,2);
unit = h./abs(h);
k = find(abs(index)>=2 & abs(index)<=27);
curvature = unit(:,k-1).*unit(:,k+1).*conj(unit(:,k)).^2;
end
