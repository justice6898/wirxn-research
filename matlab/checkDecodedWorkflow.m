function [profile,edges,labels] = checkDecodedWorkflow()
% Hand-derived basic packets, bundled metadata, and activity on a synthetic clock.
epoch = uint64(intmax('int64'))-uint64(20);
h = exp(1i*(-28:28)'/7);
r = struct('SystemTime',epoch,'PacketFormat',1,'MCS',7,'NumSTS',1, ...
    'NumRx',1,'CenterFreq',5180,'PacketCBW',20,'GI',400);
c = struct('CSI',h,'Mag',2*abs(h),'SubcarrierIndex',(-28:28)');
p = struct('RxSBasic',r,'CSI',c);
cells = repmat({p},12,1);
for i=1:numel(cells)
    cells{i}.RxSBasic.SystemTime = epoch+uint64(i-1);
end
cells{2}.RxSBasic.MCS = 3;
cells{3}.CSI.Mag(1) = NaN;
cells{4}.CSI.CSI = h(1:53);
cells{4}.CSI.Mag = abs(h(1:53));
cells{5}.CSI.CSI = repmat(h,1,1,2);
cells{5}.CSI.Mag = abs(cells{5}.CSI.CSI);
cells{6}.RxSBasic = rmfield(r,'SystemTime');
cells{7} = 42;
cells{8}.RxSBasic.SystemTime = uint64(intmax('int64'))+uint64(1);
cells{9}.RxSBasic.SystemTime = cells{5}.RxSBasic.SystemTime;
cells{10}.RxSBasic.SystemTime = epoch;
cells{11}.RxSBasic = rmfield(cells{11}.RxSBasic,'NumRx');
cells{12}.RxSBasic.SystemTime = uint64(intmax('int64'));
cells{12}.CSI.SubcarrierIndex(1) = 7;
[f,a] = adaptDecodedPackets(cells);
assert(height(a)==12 && isequal([f.id],[1 2 3 4 5 11 12]));
assert(isequal(a.clockOrRecordIssue(6:10),["missing_SystemTime";"missing_receiver_struct"; ...
    "epoch_out_of_range";"nonincreasing_SystemTime";"nonincreasing_SystemTime"]));
assert(isequal(a.channelShape{5},[57 1 2]) && contains(a.missingFields(11),"NumRx"));
q = frameQuality(f,int64(epoch));
assert(q.relativeNs(2)==1 && q.relativeNs(end)==20);
assert(nnz(q.selected)==1 && abs(q.magnitudeErrorDb(1)-20*log10(2))<1e-10);
assert(q.calibration(3) && ~any(q.calibration(4:5)));
assert(any(q.reasons{7}=="tone_index"));
[none,rejected] = adaptDecodedPackets({42});
emptyQuality = frameQuality(none,int64(0));
assert(~rejected.adapted && isempty(emptyQuality.selected));

p.RxSBasic.Timestamp = uint64([1 2 2000001]);
p.RxSBasic.MCS = [7 5 3];
for key = ["NumTones","PacketFormat","NumRx","NumTx","CBW"]
    p.CSI.(key) = 1;
end
p.CSI.NumTones = 57;
p.CSI.CBW = 20;
o = bundledOccupancy({p},"us");
assert(isequal(o.allPerSecond,[2;0;1]) && isequal(o.htSinglePerSecond,[2;0;1]));
mustFail(@() adaptDecodedPackets({p}));
p.CSI.NumRx = [1 2];
mustFail(@() bundledOccupancy({p},"us"));

index = (-28:28)';
[A,Q] = channelFeatures([h.'; (3*h.*exp(1i*(.1*index+.4))).'],index);
assert(isequal(size(A),[2 56]) && isequal(size(Q),[2 52]));
assert(max(abs(A(1,:)-A(2,:)))<1e-12 && max(abs(Q(1,:)-Q(2,:)))<1e-12);
h(index==0) = 3i;
[~,q2] = channelFeatures(h.',index);
assert(max(abs(q2-Q(1,:)))<1e-12);
h(3) = 0;
mustFail(@() channelFeatures(h.',index));

% Six 20-second segments, 16 interior centers each. Quiet #5 is held out.
edges = 0:20:120;
labels = ["QUIET1","QUIET2","QUIET3","QUIET4","SHAM1","QUIET5"];
t = (.5:119.5)';
profile = struct('centersSec',t,'count',2*ones(size(t)),'activityDb',ones(size(t)));
profile.activityDb(t==.5) = 100;
profile.count(t==2.5) = 1;
profile.activityDb(t==3.5) = NaN;
profile.activityDb(t>=82 & t<89) = 2;
profile.activityDb(t>=92 & t<98) = 4;
profile.activityDb(t==103.5) = 3;
e = evaluateCalibration(profile,edges,labels);
assert(e.trainingBins==62 && e.testBins==16 && e.thresholdDb==1);
assert(e.testAbove==1 && e.testFraction==1/16);
assert(e.segments.eligibleBins(1)==16 && e.segments.supportedBins(1)==14);
assert(e.segments.precedingQuietDb(5)==1 && e.segments.earlyShamDb(5)==2);
assert(e.segments.earlyBins(5)==7 && e.segments.lateBins(5)==6 && e.segments.lateShamDb(5)==4);
sparse = profile;
sparse.count(:) = 0;
empty = evaluateCalibration(sparse,edges,labels);
assert(isnan(empty.thresholdDb) && isnan(empty.testAbove) && isnan(empty.testFraction));
end

function mustFail(operation)
failed = false;
try
    operation();
catch
    failed = true;
end
assert(failed,'Expected invalid input to fail');
end
