function [frames,audit] = adaptDecodedPackets(packets)
% Adapt basic PicoScenes cells in decoder order. IDs are original one-based ordinals.
assert(iscell(packets) && (isvector(packets) || isempty(packets)),'Expected a vector of decoder cells');
n = numel(packets);
template = struct('id',0,'timeNs',int64(0),'meta',struct(),'channel',[], ...
    'magnitude',[],'index',[]);
frames = repmat(template,n,1);
reason = strings(n,1);
missing = strings(n,1);
channelShape = cell(n,1);
magnitudeShape = cell(n,1);
indexShape = cell(n,1);
keys = ["PacketFormat","MCS","NumSTS","NumRx","CenterFreq","PacketCBW","GI","RSSI1","RSSI2"];
used = false(n,1);
previous = uint64(0);
seen = false;
for i = 1:n
    p = packets{i};
    if ~isstruct(p) || ~isscalar(p) || ~isfield(p,'RxSBasic') || ~isstruct(p.RxSBasic)
        reason(i) = "missing_receiver_struct";
        continue
    end
    r = p.RxSBasic;
    if ~isscalar(r) || multiple(r,'SystemTime') || multiple(r,'Timestamp')
        error('wirxn:Bundled','Bundled packet timing. Use read_rxs_log for basic cells or bundledOccupancy for metadata.');
    end
    absent = strings(0,1);
    for key = keys
        if isfield(r,key) && isnumeric(r.(key)) && isreal(r.(key)) && isscalar(r.(key))
            frames(i).meta.(key) = double(r.(key));
        else
            absent(end+1) = key; %#ok<AGROW>
        end
    end
    c = struct();
    if isfield(p,'CSI') && isstruct(p.CSI) && isscalar(p.CSI)
        c = p.CSI;
    end
    input = ["CSI","Mag","SubcarrierIndex"];
    output = ["channel","magnitude","index"];
    for j = 1:3
        key = input(j);
        if isfield(c,key) && isnumeric(c.(key))
            frames(i).(output(j)) = double(c.(key)); % Keep dimensions and complex values.
        else
            absent(end+1) = "CSI."+key; %#ok<AGROW>
        end
    end
    channelShape{i} = size(frames(i).channel);
    magnitudeShape{i} = size(frames(i).magnitude);
    indexShape{i} = size(frames(i).index);
    if ~isempty(absent)
        missing(i) = strjoin(absent,",");
    end
    if ~isfield(r,'SystemTime') || isempty(r.SystemTime)
        reason(i) = "missing_SystemTime";
    elseif ~isa(r.SystemTime,'uint64') || ~isscalar(r.SystemTime)
        reason(i) = "expected_uint64_ns";
    elseif r.SystemTime > uint64(intmax('int64'))
        reason(i) = "epoch_out_of_range";
    elseif seen && r.SystemTime <= previous
        reason(i) = "nonincreasing_SystemTime";
    else
        previous = r.SystemTime;
        seen = true;
        frames(i).timeNs = int64(previous);
        frames(i).id = i;
        used(i) = true;
    end
end
frames = frames(used);
audit = table((1:n)',used,reason,missing,channelShape,magnitudeShape,indexShape, ...
    'VariableNames',{'ordinal','adapted','clockOrRecordIssue','missingFields', ...
    'channelShape','magnitudeShape','indexShape'});
end

function yes = multiple(s,name)
yes = isfield(s,name) && numel(s.(name))>1;
end
