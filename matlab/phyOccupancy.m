function out = phyOccupancy(blocks,clockUnit)
% One explicitly chosen run. Expand bundled scalar fields against timestamp lengths.
% Column order is NumTones, PacketFormat, NumRx, NumTx, CBW, MCS.
assert(isscalar(string(clockUnit)) && ismember(string(clockUnit),["ns","us"]));
fields = ["NumTones","PacketFormat","NumRx","NumTx","CBW","MCS"];
times = zeros(0,1,'int64');
config = zeros(0,numel(fields));
for j = 1:numel(blocks)
    ts = blocks(j).ticks(:);
    assert(isa(ts,'int64'),'Provide integer ticks from one declared clock');
    values = nan(numel(ts),numel(fields));
    for k = 1:numel(fields)
        v = blocks(j).(fields(k));
        assert(isnumeric(v) && isreal(v) && (isscalar(v) || numel(v)==numel(ts)), ...
            'Unexpected metadata shape');
        values(:,k) = double(v(:));
    end
    times = [times; ts]; %#ok<AGROW>
    config = [config; values]; %#ok<AGROW>
end
assert(~isempty(times),'Empty run');
elapsed = relativeTicks(times,times(1));
rate = int64(1e9);
if string(clockUnit)=="us"
    rate = int64(1e6);
end
bin = double(idivide(elapsed,rate,'floor'))+1;
n = bin(end);
out.allPerSecond = accumarray(bin,1,[n 1]);
ht = config(:,1)==57 & config(:,2)==1 & config(:,3)==1 & ...
    config(:,4)==1 & config(:,5)==20 & ismember(config(:,6),0:7);
out.htSinglePerSecond = accumarray(bin,double(ht),[n 1]);
[out.configurations,~,group] = unique(config,'rows');
out.count = accumarray(group,1);
gaps = sort(double(diff(elapsed))/double(rate));
out.gapSeconds = [NaN NaN NaN];
if ~isempty(gaps)
    out.gapSeconds = [median(gaps) gaps(ceil(.95*numel(gaps))) max(gaps)];
end
end
