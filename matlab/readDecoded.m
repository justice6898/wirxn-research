function frames = readDecoded(directory)
% Load two explicitly joined CSV tables. All times in this schema are relative ns.
opts = detectImportOptions(fullfile(directory,'frames.csv'));
opts = setvartype(opts, 'time_ns', 'int64');
F = readtable(fullfile(directory,'frames.csv'),opts);
T = readtable(fullfile(directory,'tones.csv'));
assert(numel(unique(F.frame_id)) == height(F),'Duplicate frame ID');
assert(all(ismember(T.frame_id,F.frame_id)),'Unmatched tone frame ID');
empty = struct('id',[],'timeNs',int64(0),'meta',struct(), ...
    'index',[],'channel',[],'magnitude',[]);
frames = repmat(empty,height(F),1);
for i = 1:height(F)
    take = T.frame_id == F.frame_id(i);
    frames(i).id = F.frame_id(i);
    frames(i).timeNs = F.time_ns(i);
    frames(i).meta = rmfield(table2struct(F(i,:)),{'frame_id','time_ns'});
    frames(i).index = T.tone_index(take);
    frames(i).channel = complex(T.real(take),T.imag(take));
    frames(i).magnitude = T.reported_mag(take);
end
end
