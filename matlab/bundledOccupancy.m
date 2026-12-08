function out = bundledOccupancy(cells,timestampUnit)
% Consume only hardware Timestamp and aligned metadata. Caller declares us or ns.
assert(iscell(cells) && isvector(cells) && ~isempty(cells),'Expected nonempty decoder cells');
keys = ["NumTones","PacketFormat","NumRx","NumTx","CBW","MCS"];
blocks = repmat(struct('ticks',[]),numel(cells),1);
for i = 1:numel(cells)
    p = cells{i};
    assert(isstruct(p) && isscalar(p) && isfield(p,'CSI') && isfield(p,'RxSBasic'));
    c = p.CSI;
    r = p.RxSBasic;
    assert(isstruct(c) && isscalar(c) && isstruct(r) && isscalar(r));
    assert(isfield(r,'Timestamp'),'Hardware Timestamp field required');
    ts = r.Timestamp;
    assert(isinteger(ts) && isvector(ts) && ~isempty(ts),'Expected integral hardware clock ticks');
    if isa(ts,'uint64')
        assert(all(ts(:)<=uint64(intmax('int64'))),'Hardware clock exceeds signed range');
    end
    blocks(i).ticks = int64(ts(:));
    for k = keys
        container = c;
        if k=="MCS"
            container = r;
        end
        assert(isfield(container,k),'Missing bundled metadata');
        v = container.(k);
        assert(isnumeric(v) && isreal(v) && isvector(v) && ...
            (isscalar(v) || numel(v)==numel(ts)),'Malformed bundled metadata shape');
        blocks(i).(k) = v;
    end
end
out = phyOccupancy(blocks,timestampUnit);
end
