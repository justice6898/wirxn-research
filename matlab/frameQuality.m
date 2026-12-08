function out = frameQuality(frames,originNs)
% Distinct historical precheck/calibration policies and stricter portable selection.
n = numel(frames);
if n==0
    t = relativeTicks(zeros(0,1,'int64'),originNs);
else
    t = relativeTicks([frames.timeNs],originNs);
end
assert(numel(unique([frames.id]))==n,'Duplicate frame ID');
out.reasons = cell(n,1);
out.selected = false(n,1);
out.precheck = false(n,1);
out.calibration = false(n,1);
out.gi = nan(n,1);
out.magnitudeErrorDb = nan(n,1);
out.rssiCategory = strings(n,1);
keys = ["PacketFormat","MCS","NumSTS","NumRx","CenterFreq","PacketCBW"];
wanted = [1,7,1,1,5180,20];
for i = 1:n
    f = frames(i);
    why = strings(0,1);
    matches = false(size(keys));
    for j = 1:numel(keys)
        value = scalar(f.meta,keys(j));
        matches(j) = value == wanted(j);
        if ~isfinite(value)
            why(end+1) = "missing_" + keys(j); %#ok<AGROW>
        elseif ~matches(j)
            why(end+1) = "wrong_" + keys(j); %#ok<AGROW>
        end
    end
    z = f.magnitude;
    h = f.channel;
    validMag = isnumeric(z) && isreal(z) && iscolumn(z) && numel(z)==57;
    out.precheck(i) = all(matches(1:4)) && size(z,1)==57;
    out.calibration(i) = all(matches(1:4)) && validMag && nnz(isfinite(z) & z>0)>=40;
    if ~isequal(f.index,(-28:28)')
        why(end+1) = "tone_index";
    end
    if ~(isnumeric(h) && iscolumn(h) && numel(h)==57 && all(isfinite(h) & abs(h)>0))
        why(end+1) = "complex_vector";
    end
    if ~(validMag && all(isfinite(z) & z>0))
        why(end+1) = "reported_magnitude";
    end
    out.reasons{i} = why;
    out.selected(i) = isempty(why);
    if out.selected(i)
        out.magnitudeErrorDb(i) = max(abs(20*log10(z)-20*log10(abs(h))));
    end
    out.gi(i) = scalar(f.meta,"GI");
    r = [scalar(f.meta,"RSSI1") scalar(f.meta,"RSSI2")];
    byte = r>=128 & r<=255;
    r(byte) = r(byte)-256;
    categories = ["neither","first_only","second_only","both"];
    if all(isfinite(r))
        out.rssiCategory(i) = categories(1+(r(1)~=-127)+2*(r(2)~=-127));
    else
        out.rssiCategory(i) = "missing";
    end
end
out.relativeNs = t;
out.allGapsNs = diff(t);
sel = find(out.selected);
out.selectedGapsNs = diff(t(sel));
gi = out.gi(sel);
pair = gi(1:end-1)==400 & gi(2:end)==400 & ...
    out.selectedGapsNs>=int64(100000000) & out.selectedGapsNs<=int64(350000000);
out.pairRows = [sel(find(pair)),sel(find(pair)+1)];
out.giCounts = [sum(gi==400),sum(gi==800),sum(~ismember(gi,[400,800]))];
end

function value = scalar(meta,key)
value = NaN;
if isfield(meta,key)
    candidate = meta.(key);
    if isnumeric(candidate) && isreal(candidate) && isscalar(candidate)
        value = double(candidate);
    end
end
end
