function delta = relativeTicks(times, origin)
% Input int64 ticks from one clock and unit. Subtract before conversion to double.
assert(isa(times,'int64') && isa(origin,'int64') && isscalar(origin));
times = times(:);
assert(all(times(2:end)>times(1:end-1)),'Timestamps must strictly increase');
% Check signed subtraction bounds without performing the overflowing subtraction.
if origin > 0
    assert(all(times >= intmin('int64') + origin),'Relative time underflow');
elseif origin < 0
    assert(all(times <= intmax('int64') + origin),'Relative time overflow');
end
delta = times-origin;
if ~isempty(delta) && delta(1)<0
    assert(delta(end)<=intmax('int64')+delta(1),'Span exceeds int64');
end
end
