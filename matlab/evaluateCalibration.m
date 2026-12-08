function out = evaluateCalibration(profile,boundaries,labels)
% Boundaries and one-second bin centers use seconds relative to the same event.
t = profile.centersSec(:);
x = profile.activityDb(:);
counts = profile.count(:);
edges = boundaries(:);
labels = string(labels(:));
n = numel(labels);
assert(numel(t)==numel(x) && numel(x)==numel(counts) && ...
    all(isfinite(t)) && all(diff(t)>0) && all(isfinite(counts) & counts>=0 & counts==fix(counts)));
assert(numel(edges)==n+1 && all(isfinite(edges)) && all(diff(edges)>0) && all(strlength(labels)>0));
quiet = find(startsWith(labels,"QUIET"));
assert(numel(quiet)>=4,'At least four labeled quiet segments required');
valid = counts>=2 & isfinite(x);
masks = cell(n,1);
eligible = zeros(n,1);
supported = zeros(n,1);
med = nan(n,1);
for i = 1:n
    interior = t>=edges(i)+2 & t<edges(i+1)-2;
    eligible(i) = nnz(interior);
    masks{i} = interior & valid;
    supported(i) = nnz(masks{i});
    if supported(i)>0
        med(i) = median(x(masks{i}));
    end
end
train = false(size(t));
test = false(size(t));
for j = 1:numel(quiet)
    if j<=4
        train = train | masks{quiet(j)};
    else
        test = test | masks{quiet(j)};
    end
end
out.thresholdDb = NaN;
if any(train)
    out.thresholdDb = prctile(x(train),99);
end
out.trainingBins = nnz(train);
out.testBins = nnz(test);
out.testAbove = NaN;
out.testFraction = NaN;
above = nan(n,1);
early = nan(n,1);
late = nan(n,1);
prior = nan(n,1);
earlyN = zeros(n,1);
lateN = zeros(n,1);
if isfinite(out.thresholdDb) && any(test)
    out.testAbove = nnz(x(test)>out.thresholdDb);
    out.testFraction = out.testAbove/out.testBins;
end
for i = 1:n
    if supported(i)>0 && isfinite(out.thresholdDb)
        above(i) = mean(x(masks{i})>out.thresholdDb);
    end
    if startsWith(labels(i),"SHAM")
        if i>1 && startsWith(labels(i-1),"QUIET")
            prior(i) = med(i-1);
        end
        rel = t-edges(i);
        a = valid & rel>=2 & rel<9 & t<edges(i+1);
        b = valid & rel>=12 & rel<18 & t<edges(i+1);
        earlyN(i) = nnz(a);
        lateN(i) = nnz(b);
        if any(a)
            early(i) = median(x(a));
        end
        if any(b)
            late(i) = median(x(b));
        end
    end
end
out.segments = table(labels,eligible,supported,med,above,prior,early,earlyN,late,lateN, ...
    'VariableNames',{'label','eligibleBins','supportedBins','medianDb','aboveFraction', ...
    'precedingQuietDb','earlyShamDb','earlyBins','lateShamDb','lateBins'});
end
