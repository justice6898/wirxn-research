function out = motionProfile(frames,startNs,stopNs)
% Earlier amplitude-only policy. Median centering includes every valid decoder index.
assert(isa(startNs,'int64') && isa(stopNs,'int64') && stopNs>startNs);
quality = frameQuality(frames,startNs);
t = quality.relativeNs;
span = relativeTicks(stopNs,startNs);
second = int64(1000000000);
bins = double(idivide(span-1,second,'floor'))+1;
ids = find(quality.calibration & t>=0 & t<span);
p = nan(numel(ids),57);
for j = 1:numel(ids)
    z = frames(ids(j)).magnitude(:).';
    z(~isfinite(z) | z<=0) = NaN;
    db = 20*log10(z);
    p(j,:) = db - median(db,'omitnan');
end
which = double(idivide(t(ids),second,'floor'))+1;
out.profileDb = nan(bins,57);
out.count = zeros(bins,1);
out.activityDb = nan(bins,1);
for b = 1:bins
    rows = which==b;
    out.count(b) = nnz(rows);
    if out.count(b)>=2
        out.profileDb(b,:) = median(p(rows,:),1,'omitnan');
        if b>1 && out.count(b-1)>=2
            out.activityDb(b) = median(abs(out.profileDb(b,:)-out.profileDb(b-1,:)),'omitnan');
        end
    end
end
out.centersSec = (0:bins-1)' + 0.5;
end
