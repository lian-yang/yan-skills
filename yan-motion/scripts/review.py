#!/usr/bin/env python3
"""Review a rendered film from the file itself: what it is, where it changes, how loud it is.

  probe      VIDEO                                 what the file is, and what numbers can flag
  sheet      VIDEO OUT.png                         the whole film as contact sheets, each tile labelled with its time
  strips     VIDEO OUT.png T [T ...]               frames before and after each cut at 10 fps, the cut frame outlined
  sync       VIDEO [T ...]                         with times: what the picture does at each and whether the sound jumps there;
                                                   without: list the hard cuts
  loudness   AUDIO_OR_VIDEO [LABEL:FROM-TO ...]    RMS and peak per section, integrated loudness, true peak
  bbox       IMG THRESHOLD X0 Y0 X1 Y1             box of the dark pixels inside a region of a still
  colorbbox  IMG R G B TOLERANCE                   box of the pixels near one colour in a still

Needs ffmpeg (5.1 or newer) and ffprobe on PATH, nothing else. `strips` and `sync` count
frames, so they assume a constant-frame-rate file (`mos render -cfr`); `probe` says whether
that is the case. Coordinates are pixels of the file. `bbox` also prints them divided by
`--scale`, which is 2 for a MotionScript film laid out at 960x540 and rendered at 1920x1080.

These are measurements to look with, not a score. A clean run says the file is what it
claims to be; whether the film is any good is decided by looking at the frames.
"""
import argparse
import array
import itertools
import json
import math
import os
import re
import subprocess
import sys

SR = 48000
HOP = SR // 1000  # one millisecond of audio
WIN = 6  # milliseconds of sound averaged for the level at each millisecond
BEFORE = 40  # milliseconds before the asked time over which the level before it is read
AFTER = 60  # milliseconds after the asked time in which the level right after it is read
LEAD = 14  # milliseconds before the asked time where an onset may start (the window lets a hit show a little early)
PART = 0.2  # the onset is where the amplitude has covered this part of the jump
CLEAR = 6.0  # dB; a smaller jump is not an onset anyone would hear as one
CUT = 2.0  # mean pixel difference (0-255) that makes a frame change a cut, not an element landing
MOVE = 0.5  # mean pixel difference above which the picture is changing; still frames stay within 0.3
HARD = 6.0  # mean pixel difference for a frame change to count as a hard cut when listing them
REACH = 2.0  # seconds: how far a move is followed on either side before the report lets go of it
BLANK = 2.0  # standard deviation below which a frame is one flat colour

# A 3x5 typeface for the time labels, so the sheets need no font file.
GLYPHS = {
    "0": "111101101101111", "1": "010110010010111", "2": "111001111100111", "3": "111001111001111",
    "4": "101101111001001", "5": "111100111001111", "6": "111100111101111", "7": "111001010010010",
    "8": "111101111101111", "9": "111101111001111", ".": "000000000000010", "s": "000111100111001",
    "+": "000010111010000", "-": "000000111000000",
}


def run(cmd, data=None):
    result = subprocess.run(cmd, capture_output=True, input=data)
    if result.returncode:
        raise SystemExit(f"{os.path.basename(cmd[0])} failed: {result.stderr.decode(errors='replace').strip()[:400]}")
    return result.stdout


def db(value):
    return 20 * math.log10(value) if value > 1e-9 else -99.0


def number(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def ratio(text):
    try:
        num, den = str(text).split("/")
        return float(num) / float(den)
    except (ValueError, ZeroDivisionError):
        return 0.0


# ───────────────────────── the file ─────────────────────────

def info(path):
    if not os.path.exists(path):
        raise SystemExit(f"no such file: {path}")
    data = json.loads(run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", path]))
    streams = data.get("streams", [])
    videos = [s for s in streams if s.get("codec_type") == "video" and not s.get("disposition", {}).get("attached_pic")]
    audios = [s for s in streams if s.get("codec_type") == "audio"]
    v, a, fmt = (videos[0] if videos else {}), (audios[0] if audios else {}), data.get("format", {})
    return {
        "path": path,
        "width": int(number(v.get("width"))), "height": int(number(v.get("height"))),
        "vcodec": v.get("codec_name"), "pix_fmt": v.get("pix_fmt"),
        "fps": ratio(v.get("r_frame_rate")), "avg_fps": ratio(v.get("avg_frame_rate")),
        "frames": int(number(v.get("nb_frames"))), "vdur": number(v.get("duration")) or number(fmt.get("duration")),
        "acodec": a.get("codec_name"), "channels": int(number(a.get("channels"))),
        "sample_rate": int(number(a.get("sample_rate"))), "adur": number(a.get("duration")),
        "duration": number(fmt.get("duration")), "size": int(number(fmt.get("size"))),
        "bitrate": int(number(fmt.get("bit_rate"))),
    }


def gray_frames(args, width, height):
    raw = run(["ffmpeg", "-v", "error", *args, "-vf", f"scale={width}:{height},format=gray", "-f", "rawvideo", "-"])
    size = width * height
    return [raw[i:i + size] for i in range(0, len(raw) - size + 1, size)]


def spread(frame):
    mean = sum(frame) / len(frame)
    return (sum((b - mean) ** 2 for b in frame) / len(frame)) ** 0.5


def probe(path):
    inf = info(path)
    flags = []
    if not inf["width"]:
        flags.append("no video stream")
    else:
        if inf["fps"] and inf["avg_fps"] and abs(inf["fps"] - inf["avg_fps"]) > 0.001 * inf["fps"]:
            flags.append(f"frame rate is not constant ({inf['fps']:.3f} nominal, {inf['avg_fps']:.3f} average): render with -cfr")
        if inf["fps"] and inf["frames"] and abs(inf["frames"] / inf["fps"] - inf["duration"]) > 1.5 / inf["fps"]:
            flags.append(f"{inf['frames']} frames at {inf['fps']:g} fps is {inf['frames'] / inf['fps']:.3f} s, the file says {inf['duration']:.3f} s")
        first = gray_frames(["-i", path, "-frames:v", "1"], 96, 54)
        last = gray_frames(["-sseof", "-0.3", "-i", path], 96, 54)
        inf["first_std"] = spread(first[0]) if first else None
        inf["last_std"] = spread(last[-1]) if last else None
        if inf["first_std"] is not None and inf["first_std"] < BLANK:
            flags.append(f"frame 0 is one flat colour (std {inf['first_std']:.1f}): platforms show it as the thumbnail")
    if not inf["acodec"]:
        flags.append("no audio stream")
    elif inf["adur"] and inf["vdur"] and abs(inf["adur"] - inf["vdur"]) > 0.05:
        flags.append(f"audio runs {inf['adur']:.3f} s, video {inf['vdur']:.3f} s")
    inf["flags"] = flags
    return inf


def print_probe(inf):
    print(f"file        {inf['path']}")
    if inf["width"]:
        print(f"video       {inf['vcodec']} {inf['width']}x{inf['height']} {inf['pix_fmt']}  {inf['fps']:g} fps  "
              f"{inf['frames']} frames  {inf['vdur']:.3f} s")
        for name, key in (("frame 0", "first_std"), ("last frame", "last_std")):
            if inf.get(key) is not None:
                state = "one flat colour" if inf[key] < BLANK else "has content"
                print(f"{name:<11} {state} (std {inf[key]:.1f})")
    if inf["acodec"]:
        print(f"audio       {inf['acodec']} {inf['sample_rate']} Hz {inf['channels']} ch  {inf['adur']:.3f} s")
    else:
        print("audio       none")
    print(f"size        {inf['size'] / 1e6:.1f} MB  {inf['duration']:.3f} s  {inf['bitrate'] / 1e6:.1f} Mbps")
    for flag in inf["flags"]:
        print(f"! {flag}")
    if not inf["flags"]:
        print("checks      nothing to flag")


# ───────────────────────── pictures ─────────────────────────

def blit(img, stride, x, y, width, height, buf):
    for row in range(height):
        o = ((y + row) * stride + x) * 3
        img[o:o + width * 3] = buf[row * width * 3:(row + 1) * width * 3]


def ink_at(img, stride, x, y):
    o = (y * stride + x) * 3
    luminance = 0.2126 * img[o] + 0.7152 * img[o + 1] + 0.0722 * img[o + 2]
    return (0, 0, 0) if luminance > 127 else (255, 255, 255)


def stamp(img, stride, x, y, text, px, rgb):
    for ch in text:
        rows = GLYPHS.get(ch)
        if rows:
            for r in range(5):
                for c in range(3):
                    if rows[r * 3 + c] == "1":
                        for dy in range(px):
                            o = ((y + r * px + dy) * stride + x + c * px) * 3
                            img[o:o + 3] = bytes(rgb)
        x += 4 * px


def outline(img, stride, x, y, width, height, px, rgb):
    edge = list(range(px)) + list(range(width - px, width))
    for row in range(height):
        for dx in edge:
            o = ((y + row) * stride + x + dx) * 3
            img[o:o + 3] = bytes(rgb)
    edge = list(range(px)) + list(range(height - px, height))
    for col in range(width):
        for dy in edge:
            o = ((y + dy) * stride + x + col) * 3
            img[o:o + 3] = bytes(rgb)


def write_png(name, img, width, height):
    run(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{width}x{height}", "-i", "-",
         "-frames:v", "1", "-update", "1", name], bytes(img))


def page_name(out, page, total):
    if total == 1:
        return out
    stem, ext = os.path.splitext(out)
    return f"{stem}-{page + 1:02d}{ext}"


def tile_pixels(cell):
    return 3 if cell >= 240 else 2 if cell >= 120 else 1


# Time labels sit in a dark band above each row of tiles, so they never cover the picture.
BAND_RGB = (40, 40, 40)


def canvas(cols, nrows, cell, ch):
    band = 5 * tile_pixels(cell) + 8
    stride = cols * cell
    img = bytearray(stride * nrows * (ch + band) * 3)
    for r in range(nrows):
        y = r * (ch + band)
        img[y * stride * 3:(y + band) * stride * 3] = bytes(BAND_RGB) * (stride * band)
    return img, stride, band


def place(img, stride, band, r, c, cell, ch, buf, text, outlined=False):
    x, y = c * cell, r * (ch + band) + band
    if buf is not None:
        blit(img, stride, x, y, cell, ch, buf)
    stamp(img, stride, x + 5, r * (ch + band) + 4, text, tile_pixels(cell), (255, 255, 255))
    if outlined:
        outline(img, stride, x, y, cell, ch, 3, ink_at(img, stride, x + 2, y + 2))


def sheet(path, out, fps=2.0, cols=6, rows=4, cell=320, start=None, end=None):
    """Contact sheets of the whole film: `cols` x `rows` frames per image, one every 1/fps s."""
    inf = info(path)
    if not inf["width"]:
        raise SystemExit("no video stream")
    ch = max(2, round(cell * inf["height"] / inf["width"]))
    start = start or 0.0
    end = min(end or inf["duration"], inf["duration"])
    seek = ["-ss", f"{start:.3f}"] if start else []
    proc = subprocess.Popen(
        ["ffmpeg", "-v", "error", *seek, "-t", f"{end - start:.3f}", "-i", path, "-an", "-vf",
         f"fps={fps},scale={cell}:{ch},format=rgb24", "-f", "rawvideo", "-"],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    size, per = cell * ch * 3, cols * rows
    total = max(1, math.ceil(math.ceil((end - start) * fps - 1e-6) / per))
    pages, index = [], 0
    while True:
        block = []
        while len(block) < per:
            buf = proc.stdout.read(size)
            if len(buf) < size:
                break
            block.append(buf)
        if not block:
            break
        nrows = math.ceil(len(block) / cols)
        img, stride, band = canvas(cols, nrows, cell, ch)
        times = []
        for k, buf in enumerate(block):
            r, c = divmod(k, cols)
            t = start + index / fps
            place(img, stride, band, r, c, cell, ch, buf, f"{t:.{1 if fps <= 10 else 2}f}s")
            times.append(round(t, 3))
            index += 1
        name = page_name(out, len(pages), total)
        write_png(name, img, cols * cell, nrows * (ch + band))
        pages.append({"file": name, "cols": cols, "rows": nrows, "times": times})
    proc.stdout.close()
    code = proc.wait()
    if code:
        raise SystemExit(proc.stderr.read().decode(errors="replace") or "ffmpeg failed")
    proc.stderr.close()
    return pages


def strips(path, out, times, fps=10.0, around=0.5, cols=5, per_image=2, cell=400):
    """For each cut time: `2 * around` seconds of frames at `fps`, the first frame after the cut outlined."""
    inf = info(path)
    if not inf["fps"]:
        raise SystemExit("no video stream")
    step = inf["fps"] / fps
    if abs(step - round(step)) > 1e-6:
        raise SystemExit(f"{fps:g} frames per second does not fall on whole frames of a {inf['fps']:g} fps film")
    step = int(round(step))
    count = int(round(2 * around * fps))
    ch = max(2, round(cell * inf["height"] / inf["width"]))
    cuts = []
    for t in times:
        frame = int(round(t * inf["fps"]))
        first = frame - int(round(around * inf["fps"]))
        cuts.append({"time": t, "frame": frame, "frames": [first + k * step for k in range(count)],
                     "mark": int(round(around * fps))})
    # One pass over the film, keeping only the wanted frames: counting them here is exact
    # for a constant-frame-rate file, and needs no frame-selection expression to stay short.
    size = cell * ch * 3
    proc = subprocess.Popen(
        ["ffmpeg", "-v", "error", "-i", path, "-an", "-vf", f"scale={cell}:{ch},format=rgb24", "-f", "rawvideo", "-"],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    wanted = sorted({n for cut in cuts for n in cut["frames"] if n >= 0})
    frames = {}
    n = 0
    while wanted:
        buf = proc.stdout.read(size)
        if len(buf) < size:
            break
        if n == wanted[0]:
            frames[wanted.pop(0)] = buf
        n += 1
    # Stopping ffmpeg early makes it complain about a broken pipe; that is only noise.
    if not wanted:
        proc.terminate()
    proc.stdout.close()
    code = proc.wait()
    if wanted and code:
        raise SystemExit(proc.stderr.read().decode(errors="replace") or "ffmpeg failed")
    proc.stderr.close()
    rows_per_cut = math.ceil(count / cols)
    images = []
    for g in range(0, len(cuts), per_image):
        group = cuts[g:g + per_image]
        img, stride, band = canvas(cols, len(group) * rows_per_cut, cell, ch)
        for row, cut in enumerate(group):
            for k, n in enumerate(cut["frames"]):
                r, c = divmod(k, cols)
                rel = (n - cut["frame"]) / inf["fps"]
                place(img, stride, band, row * rows_per_cut + r, c, cell, ch, frames.get(n), f"{rel:+.1f}",
                      outlined=k == cut["mark"])
        name = page_name(out, g // per_image, math.ceil(len(cuts) / per_image))
        write_png(name, img, cols * cell, len(group) * rows_per_cut * (ch + band))
        images.append({"file": name, "cuts": group})
    return images


# ───────────────────────── sound against picture ─────────────────────────

def picture_diffs(path, inf):
    """Mean difference of each frame from the one before (0-255), measured on a 160-px-wide copy."""
    w, h = 160, max(2, round(160 * inf["height"] / inf["width"]))
    bw, bh = 16, max(1, round(16 * inf["height"] / inf["width"]))
    raw = run(["ffmpeg", "-v", "error", "-i", path, "-an", "-vf",
               f"scale={w}:{h},format=gray,tblend=all_mode=difference,scale={bw}:{bh}:flags=area,format=gray",
               "-f", "rawvideo", "-"])
    size = bw * bh
    return [sum(raw[i:i + size]) / size for i in range(0, len(raw) - size + 1, size)]


def load_mono(path):
    inf = info(path)
    if not inf["acodec"]:
        raise SystemExit("no audio stream")
    # An explicit average: "-ac 1" alone sums the two channels and reads 3 dB hot.
    mix = "pan=mono|c0=0.5*c0+0.5*c1" if inf["channels"] >= 2 else "anull"
    raw = run(["ffmpeg", "-v", "error", "-i", path, "-vn", "-af", mix, "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"])
    a = array.array("f")
    a.frombytes(raw[: len(raw) // 4 * 4])
    return a


def level(a, s0, s1):
    seg = a[int(s0 * SR):int(s1 * SR)]
    if not seg:
        return -99.0, -99.0
    return db(math.sqrt(sum(v * v for v in seg) / len(seg))), db(max(abs(v) for v in seg))


def envelope(path):
    """Sound amplitude at each millisecond: the RMS of the WIN milliseconds centred on it.
    A shorter window follows the waveform of a bass note up and down, which is not an onset."""
    a = load_mono(path)
    prefix = array.array("d", itertools.accumulate((v * v for v in a), initial=0.0))
    w, half, n = WIN * HOP, WIN * HOP // 2, len(a) // HOP
    out = []
    for j in range(n):
        s = j * HOP - half
        lo, hi = max(0, s), min(len(a), s + w)
        out.append(math.sqrt((prefix[hi] - prefix[lo]) / max(hi - lo, 1)))
    return out


def median(values):
    ordered = sorted(values)
    half = len(ordered) // 2
    return ordered[half] if len(ordered) % 2 else (ordered[half - 1] + ordered[half]) / 2


def picture_at(diffs, t, fps, window):
    """What the picture does around time t: holds still, cuts, or moves.

    diffs[n] is how much frame n differs from the one before (0-255). Around the largest step near
    t, the run of large steps (a quarter of the run's largest and up) is found. The run ends in a
    cut when its largest step is one of its last two and the step after it falls to a quarter: an
    accelerating dive takes its largest step one frame before the cut it aims at, and the cut is
    what stops it. A move that starts fast and slows down has its largest step first, and is not a
    cut. The report also says when the picture started and stopped changing at all."""
    last = len(diffs) - 1
    f = max(1, min(int(round(t * fps)), last))
    wide = int(round(window * fps))
    lo, hi = max(1, f - wide), min(last, f + wide)
    peak = max(range(lo, hi + 1), key=lambda n: diffs[n])
    r = {"state": "still", "peak": peak, "trace_frame": f}
    if diffs[peak] < CUT:
        return r
    reach = int(REACH * fps)
    a = e = peak
    for _ in range(4):
        limit = 0.25 * max(diffs[a:e + 1])
        grown = a, e
        while grown[0] > max(1, peak - reach) and diffs[grown[0] - 1] >= limit:
            grown = grown[0] - 1, grown[1]
        while grown[1] < min(last, peak + reach) and diffs[grown[1] + 1] >= limit:
            grown = grown[0], grown[1] + 1
        if grown == (a, e):
            break
        a, e = grown
    top = max(range(a, e + 1), key=lambda n: diffs[n])
    if e < last and e - top <= 1 and diffs[e + 1] < 0.25 * diffs[top]:
        r["state"], r["frame"], r["trace_frame"] = "cut", e, e
    else:
        r["state"] = "move"
    first, stop = a, e
    while first > max(1, a - reach) and diffs[first - 1] >= MOVE:
        first -= 1
    while stop < min(last, e + reach) and diffs[stop + 1] >= MOVE:
        stop += 1
    r["large"], r["span"] = (a, e), (first, stop)
    return r


def sound_at(t, env, window):
    """Whether the sound jumps at time t, and where it crosses into the jump."""
    ms = int(round(t * 1000))
    before = env[max(0, ms - BEFORE):max(0, ms - WIN)]  # the last WIN ms are left out: a hit shows early in the window
    soon = env[ms:min(len(env), ms + AFTER)]
    r = {"before_db": db(median(before)) if before else None, "after_db": db(max(soon)) if soon else None,
         "onset": None, "offset_ms": None, "early": False, "later": None, "later_db": None}
    if r["before_db"] is None or not soon:
        return r
    if r["after_db"] - r["before_db"] >= CLEAR:
        # The level before a cut is the typical one, not the quietest millisecond: music dips and
        # swells on its own, and a dip read as the floor would turn the next swell into an onset.
        quiet, loud = median(before), max(soon)
        threshold = quiet + PART * (loud - quiet)
        for j in range(max(0, ms - LEAD), len(env)):
            if env[j] >= threshold:
                if j == 0 or ms - LEAD < 0 or env[j - 1] < threshold:
                    r["onset"], r["offset_ms"] = j / 1000, j - ms
                else:
                    r["early"] = True
                break
        return r
    # Nothing lands on this time. If the sound rises later inside the window, say when.
    later = env[ms + AFTER:min(len(env), int(round((t + window) * 1000)))]
    if not later or db(max(later)) - r["before_db"] < CLEAR:
        return r
    quiet, loud = median(before), max(later)
    threshold = max(quiet + PART * (loud - quiet), 0.7 * loud)  # where it gets near its new level
    for j in range(ms, len(env)):
        if env[j] >= threshold:
            r["later"], r["later_db"] = j / 1000, db(loud)
            break
    return r


def hard_cuts(diffs):
    """Frames that differ from everything within six frames of them four times over: a cut, not a move."""
    found = []
    for n in range(1, len(diffs)):
        d = diffs[n]
        near = [diffs[i] for i in range(max(1, n - 6), min(len(diffs), n + 7)) if i != n]
        if d >= HARD and d >= 4 * max(near):
            if found and n - found[-1][0] <= 6:
                if d > found[-1][1]:
                    found[-1] = (n, d)
            else:
                found.append((n, d))
    return found


def against(t, moment, frame_ms):
    """One clause: how far a measured moment is from the asked time, in ms and in frames."""
    offset = (moment - t) * 1000
    verdict = "within one frame" if abs(offset) <= frame_ms else f"off by {abs(offset) / frame_ms:.1f} frames"
    return f"{offset:+.0f} ms from the asked time, {verdict}"


def print_sync(inf, diffs, env, times, window):
    fps, frame_ms = inf["fps"], 1000 / inf["fps"]
    if not times:
        found = hard_cuts(diffs)
        if not found:
            print("no hard cuts found: the film changes by moves and pushes, or is one page")
        for n, d in found:
            print(f"{n / fps:7.3f} s  frame {n:<6} difference {d:.1f}")
        if found:
            print("times for `strips`: " + " ".join(f"{n / fps:.3f}" for n, _ in found))
        return
    for t in times:
        p = picture_at(diffs, t, fps, window)
        s = sound_at(t, env, window)
        when = p["trace_frame"] / fps
        if p["state"] == "still":
            print(f"{t:7.3f} s  picture: holds still around this time (the largest frame difference within ±{window:g} s is "
                  f"{diffs[p['peak']]:.1f} at {p['peak'] / fps:.3f} s)")
        elif p["state"] == "cut":
            print(f"{t:7.3f} s  picture: cuts at frame {p['frame']} = {when:.3f} s ({against(t, when, frame_ms)})")
            first, last = p["span"]
            if first < p["large"][0]:
                print(f"           it is already moving before the cut, since frame {first} = {first / fps:.3f} s")
            if last > p["frame"]:
                print(f"           and keeps moving a little after it, until frame {last} = {last / fps:.3f} s")
        else:
            first, stop = p["span"]
            print(f"{t:7.3f} s  picture: no cut here. It changes from frame {first} = {first / fps:.3f} s "
                  f"({against(t, first / fps, frame_ms)}) to frame {stop} = {stop / fps:.3f} s, "
                  f"{stop - first + 1} frames; largest step {diffs[p['peak']]:.1f} at {p['peak'] / fps:.3f} s")
        print("           frame differences: " + " | ".join(
            f"{n / fps:.3f} {diffs[n]:.1f}" for n in range(max(1, p["trace_frame"] - 3), min(len(diffs), p["trace_frame"] + 3))))
        if s["before_db"] is None or s["after_db"] is None:
            print(f"          sound: {db(env[0]):.1f} dB in the first millisecond; there is nothing before it to compare with")
            continue
        jump = s["after_db"] - s["before_db"]
        if jump < CLEAR:
            line = (f"          sound: no clear onset at this time ({s['before_db']:.1f} dB before it, {s['after_db']:.1f} dB after, "
                    f"a jump of {jump:.1f} dB; an onset is {CLEAR:g} dB or more)")
            if s["later"] is not None:
                line += f". It rises {s['later_db'] - s['before_db']:.1f} dB at {s['later']:.3f} s ({against(t, s['later'], frame_ms)})"
            print(line)
            continue
        if s["early"]:
            print(f"          sound: already up at this time ({jump:.1f} dB above the level before it, but it rose more than "
                  f"{LEAD} ms early, or never dropped): no onset to line up with the picture here")
            continue
        print(f"          sound: jumps {jump:.1f} dB at {s['onset']:.3f} s ({against(t, s['onset'], frame_ms)})")


# ───────────────────────── stills ─────────────────────────

def bbox(img, threshold, x0, y0, x1, y1, scale=2):
    """The smallest box holding every pixel darker than `threshold` inside the region."""
    w, h = x1 - x0, y1 - y0
    raw = run(["ffmpeg", "-v", "error", "-i", img, "-vf", f"crop={w}:{h}:{x0}:{y0},format=gray", "-f", "rawvideo", "-"])
    xs, ys = [], []
    for y in range(h):
        row = raw[y * w:(y + 1) * w]
        if min(row) >= threshold:
            continue
        for x in range(w):
            if row[x] < threshold:
                xs.append(x)
                ys.append(y)
    if not xs:
        return None
    return {"x0": x0 + min(xs), "x1": x0 + max(xs), "y0": y0 + min(ys), "y1": y0 + max(ys), "scale": scale}


def print_bbox(b):
    if not b:
        print("no matching pixel")
        return
    s = b["scale"]
    print(f"px   x {b['x0']}-{b['x1']} y {b['y0']}-{b['y1']}  {b['x1'] - b['x0'] + 1}x{b['y1'] - b['y0'] + 1}")
    if s != 1:
        print(f"/{s}   x {b['x0'] / s:.1f}-{b['x1'] / s:.1f} y {b['y0'] / s:.1f}-{b['y1'] / s:.1f}  "
              f"{(b['x1'] - b['x0'] + 1) / s:.1f}x{(b['y1'] - b['y0'] + 1) / s:.1f}  "
              f"centre ({(b['x0'] + b['x1'] + 1) / 2 / s:.1f}, {(b['y0'] + b['y1'] + 1) / 2 / s:.1f})")


def colorbbox(img, target, tolerance):
    """The smallest box holding every pixel within `tolerance` of one colour."""
    probe_line = run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
                      "-of", "csv=p=0", img]).decode().strip()
    w, h = (int(v) for v in probe_line.split(",")[:2])
    data = run(["ffmpeg", "-v", "error", "-i", img, "-vf", "format=rgb24", "-f", "rawvideo", "-"])
    xs, ys = [], []
    for i in range(min(len(data) // 3, w * h)):
        o = i * 3
        if all(abs(data[o + k] - target[k]) <= tolerance for k in range(3)):
            xs.append(i % w)
            ys.append(i // w)
    if not xs:
        return None
    return {"x0": min(xs), "x1": max(xs), "y0": min(ys), "y1": max(ys), "scale": 1}


# ───────────────────────── loudness ─────────────────────────

def integrated(path):
    text = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-vn", "-af", "ebur128=peak=true", "-f", "null", "-"],
                          capture_output=True, text=True, check=True).stderr
    tail = text[text.rfind("Summary:"):] if "Summary:" in text else text
    lufs = re.search(r"I:\s+(-?[\d.]+) LUFS", tail)
    peak = re.search(r"Peak:\s+(-?[\d.]+) dBFS", tail)
    return (float(lufs.group(1)) if lufs else None, float(peak.group(1)) if peak else None)


def loudness(path, sections):
    a = load_mono(path)
    total = len(a) / SR
    if not sections:
        sections = [f"{i}:{i}-{i + 1}" for i in range(math.ceil(total))]
    rows = []
    for sec in sections:
        label, span = sec.rsplit(":", 1)
        s0, s1 = (float(v) for v in span.split("-"))
        rms, peak = level(a, s0, min(s1, total))
        rows.append({"label": label, "from": s0, "to": s1, "rms": rms, "peak": peak})
    return {"seconds": total, "rows": rows, "integrated": integrated(path)}


def print_loudness(result):
    lufs, peak = result["integrated"]
    print(f"{result['seconds']:.2f} s   integrated {lufs} LUFS   true peak {peak} dBFS   "
          "(social platforms normalise near -14 LUFS; a peak above -1 dBFS can clip after conversion)")
    print(f"{'section':<16} {'time':<13} {'RMS dBFS':>9} {'peak dBFS':>10}")
    for r in result["rows"]:
        print(f"{r['label']:<16} {r['from']:>5.1f}-{r['to']:<7.1f} {r['rms']:>9.1f} {r['peak']:>10.1f}")


# ───────────────────────── command line ─────────────────────────

def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("probe").add_argument("video")

    p = sub.add_parser("sheet")
    p.add_argument("video")
    p.add_argument("out")
    p.add_argument("--fps", type=float, default=2.0)
    p.add_argument("--cols", type=int, default=6)
    p.add_argument("--rows", type=int, default=4)
    p.add_argument("--cell", type=int, default=320)
    p.add_argument("--from", dest="start", type=float)
    p.add_argument("--to", dest="end", type=float)

    p = sub.add_parser("strips")
    p.add_argument("video")
    p.add_argument("out")
    p.add_argument("times", type=float, nargs="+")
    p.add_argument("--fps", type=float, default=10.0)
    p.add_argument("--around", type=float, default=0.5)
    p.add_argument("--cols", type=int, default=5)
    p.add_argument("--per-image", type=int, default=2)
    p.add_argument("--cell", type=int, default=400)

    p = sub.add_parser("sync")
    p.add_argument("video")
    p.add_argument("times", type=float, nargs="*")
    p.add_argument("--window", type=float, default=0.3)

    p = sub.add_parser("loudness")
    p.add_argument("audio")
    p.add_argument("sections", nargs="*")

    p = sub.add_parser("bbox")
    p.add_argument("img")
    p.add_argument("threshold", type=int)
    p.add_argument("x0", type=int)
    p.add_argument("y0", type=int)
    p.add_argument("x1", type=int)
    p.add_argument("y1", type=int)
    p.add_argument("--scale", type=int, default=2)

    p = sub.add_parser("colorbbox")
    p.add_argument("img")
    p.add_argument("r", type=int)
    p.add_argument("g", type=int)
    p.add_argument("b", type=int)
    p.add_argument("tolerance", type=int)

    a = parser.parse_args()
    if a.command == "probe":
        print_probe(probe(a.video))
    elif a.command == "sheet":
        for page in sheet(a.video, a.out, a.fps, a.cols, a.rows, a.cell, a.start, a.end):
            print(f"{page['file']}  {page['rows']} rows x {page['cols']}, {page['times'][0]:.2f}–{page['times'][-1]:.2f} s")
            for r in range(page["rows"]):
                print("   " + "  ".join(f"{t:6.2f}" for t in page["times"][r * page["cols"]:(r + 1) * page["cols"]]))
    elif a.command == "strips":
        if not a.times:
            raise SystemExit("strips needs at least one cut time")
        for image in strips(a.video, a.out, a.times, a.fps, a.around, a.cols, a.per_image, a.cell):
            print(image["file"])
            for cut in image["cuts"]:
                print(f"   {cut['time']:7.3f} s  frames {cut['frames'][0]}–{cut['frames'][-1]}  "
                      f"outlined tile: frame {cut['frame']} (tile {cut['mark'] + 1} of {len(cut['frames'])})")
    elif a.command == "sync":
        inf = info(a.video)
        if not inf["fps"] or not inf["acodec"]:
            raise SystemExit("sync needs a video stream and an audio stream")
        print_sync(inf, picture_diffs(a.video, inf), envelope(a.video), a.times, a.window)
    elif a.command == "loudness":
        print_loudness(loudness(a.audio, a.sections))
    elif a.command == "bbox":
        print_bbox(bbox(a.img, a.threshold, a.x0, a.y0, a.x1, a.y1, a.scale))
    elif a.command == "colorbbox":
        print_bbox(colorbbox(a.img, (a.r, a.g, a.b), a.tolerance))
    return 0


if __name__ == "__main__":
    sys.exit(main())
