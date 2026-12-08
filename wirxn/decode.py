"""Bounded, local FFmpeg adapter. Sample positions come from presentation order."""
from fractions import Fraction
import json
from pathlib import Path
import re
import subprocess
import tempfile

import numpy as np

from .video import Stamp, validate_stamps


def probe_count(path):
    data = subprocess.check_output(["ffprobe","-v","error","-protocol_whitelist","file,pipe",
                                    "-select_streams","v:0","-show_entries","stream=nb_frames",
                                    "-of","json",str(path)], timeout=20)
    streams = json.loads(data)["streams"]
    if len(streams) != 1:
        raise ValueError("expected a first video stream")
    count = streams[0].get("nb_frames")
    return None if count in (None,"N/A") else int(count)


def decode(path, stride, width, height, max_frames):
    path = Path(path).resolve(strict=True)
    if not path.is_file() or any(type(x) is not int or x < 1 for x in (stride,width,height,max_frames)):
        raise ValueError("expected a local file and positive integer limits")
    if (width*height*max_frames > 32*1024**2 or max(width,height) > 2048
            or max_frames > 2048 or stride > 128):
        raise ValueError("requested decode exceeds short-clip budget")
    declared = probe_count(path)
    if declared is not None and (declared+stride-1)//stride > max_frames:
        raise ValueError("video exceeds sample budget")
    filters = (rf"select=not(mod(n\,{stride})),scale={width}:{height}:flags=area,"
               "format=gray,showinfo=checksum=0")
    cmd = ["ffmpeg","-nostdin","-hide_banner","-loglevel","info","-nostats","-copyts",
           "-protocol_whitelist","file,pipe","-threads","1","-filter_threads","1","-i",str(path),
           "-map","0:v:0","-an","-sn","-dn","-vf",filters,"-fps_mode","passthrough",
           "-frames:v",str(max_frames+1),"-pix_fmt","gray","-f","rawvideo","pipe:1"]
    with tempfile.TemporaryFile() as err:
        result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=err, timeout=60)
        if result.returncode:
            raise RuntimeError(f"FFmpeg decode failed with status {result.returncode}")
        err.seek(0)
        log = err.read().decode(errors="replace")
    raw = result.stdout
    count, remainder = divmod(len(raw),width*height)
    if remainder or not 1 <= count <= max_frames:
        raise ValueError("incomplete frame, empty stream or sample limit exceeded")
    bases = re.findall(r"config in time_base:\s*(\d+/\d+)",log)
    records = re.findall(r"\bn:\s*(\d+)\s+pts:\s*(-?\d+)\s+pts_time:[^\n]*?"
                         r"\bfmt:(\w+)[^\n]*?\bs:(\d+)x(\d+)",log)
    if len(set(bases)) != 1 or len(records) != count:
        raise ValueError("timestamp count or time base differs from decoded output")
    stamps = []
    for ordinal, pts, fmt, w, h in records:
        if (fmt,int(w),int(h)) != ("gray",width,height):
            raise ValueError("FFmpeg output geometry or pixel format changed")
        i = int(ordinal)
        stamps.append(Stamp(i,i*stride,int(pts),Fraction(bases[0])))
    validate_stamps(stamps,stride)
    if declared is not None and count != (declared+stride-1)//stride:
        raise ValueError("declared and observed sample counts differ")
    return np.frombuffer(raw,np.uint8).reshape(count,height,width), stamps, declared
