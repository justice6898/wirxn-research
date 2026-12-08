function demoSynthetic(outputDir)
% Supply an optional fresh directory for the synthetic calibration plot.
root = fileparts(fileparts(mfilename('fullpath')));
f = readDecoded(fullfile(root,'examples','synthetic'));
q = frameQuality(f,int64(0));
assert(numel(f)==10 && nnz(q.selected)==6);
assert(isequal([f(q.selected).id],[0 2 4 7 8 9]));
assert(isequal(q.reasons{2},"wrong_MCS") && isequal(q.reasons{4},"missing_NumRx"));
assert(isequal(q.reasons{6},"complex_vector") && isequal(q.reasons{7},"tone_index"));
assert(isequal(q.giCounts,[5 1 0]) && size(q.pairRows,1)==2);
assert(max(q.selectedGapsNs)==int64(1400000000));
assert(max(q.magnitudeErrorDb(q.selected))<1e-8);

% Earlier partial-magnitude policy and common-gain invariance.
g = repmat(f(1),6,1);
clock = int64([0 200000000 1000000000 1200000000 3000000000 3200000000]);
for i = 1:numel(g)
    g(i).id = i;
    g(i).timeNs = clock(i);
    g(i).magnitude = (1:57)'*i;
    g(i).magnitude(1:17) = NaN;
end
g(1).meta.RSSI1 = 200;
g(1).meta.RSSI2 = 129;
u = frameQuality(g,int64(0));
assert(all(u.precheck & u.calibration & ~u.selected));
assert(u.rssiCategory(1)=="first_only");
m = motionProfile(g,int64(0),int64(4000000000));
assert(isequal(m.count,[2;2;0;2]) && abs(m.activityDb(2))<1e-12);
assert(all(isnan(m.activityDb([1 3 4]))));
g(1).magnitude(18) = NaN;
u = frameQuality(g,int64(0));
assert(~u.calibration(1));

b = struct('ticks',int64([0 200000 2000000]),'NumTones',57,'PacketFormat',1, ...
    'NumRx',1,'NumTx',1,'CBW',20,'MCS',[7 7 9]);
o = phyOccupancy(b,"us");
assert(isequal(o.allPerSecond,[2;0;1]) && isequal(o.htSinglePerSecond,[2;0;0]));
assert(abs(o.gapSeconds(3)-1.8)<1e-12);
epoch = int64(2000000000)*int64(1000000000);
assert(isequal(relativeTicks([epoch epoch+int64(1)],epoch),int64([0;1])));
[profile,edges,labels] = checkDecodedWorkflow();
if nargin>0
    plotCalibration(profile,edges,labels,outputDir);
end
disp('Synthetic MATLAB packet, quality, motion, calibration and occupancy checks passed.');
end
