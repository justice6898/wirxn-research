function [frames,audit,parser] = readCapture(path)
% Optional local raw capture entrypoint. Requires the researcher's external toolbox.
assert((ischar(path) || (isstring(path) && isscalar(path))) && isfile(path),'Supply an existing local capture file');
if exist('read_rxs_log','file')
    parser = "read_rxs_log";
    packets = read_rxs_log(path);
elseif exist('opencsi','file')
    parser = "opencsi";
    packets = opencsi(path);
else
    error('wirxn:NoParser','Install or select an authorized PicoScenes toolbox, or use readDecoded for the CSV example.');
end
[frames,audit] = adaptDecodedPackets(packets);
end
