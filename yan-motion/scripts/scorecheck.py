#!/usr/bin/env python3
"""Check a soundtrack's score before `om sound` renders it.

Usage: scorecheck.py INDEX.html [--engine]     (or a .abc file on its own)

`om sound` plays whatever the notes add up to and does not check that each bar adds up to the
meter. One sixteenth written as an eighth moves everything after it in that voice by half a
beat, and nothing reports it: the drums just sound loose, or a crash lands after the downbeat.
This reads the om-score the way om does and prints, per voice, every bar that is short or long
and how far late or early the voice plays from there on. It also checks the sync points: each
`!mark:name!` needs a `scene:name` label, the score and the timeline need the same length, and
the score's tempo needs to be the one `OM.music` declares.

With --engine it then asks om's own parser where it puts every note (engine-plan.mjs, run with
node) and holds that against the bar line of each bar. Counting cannot see whether the score is
pinned to the picture: a score with no !mark! that matches a scene label starts 50 ms after the
first frame. Run it once before the final `om sound`; it needs node and the huashu-motion skill.

Exit status is 1 when something is flagged, so this can run before every `om sound`.
"""
import json
import os
import re
import shutil
import statistics
import subprocess
import sys
from fractions import Fraction

HERE = os.path.dirname(os.path.abspath(__file__))
LAUNCHERS = ("~/.zcode/skills/huashu-motion/bin/om", "~/.agents/skills/huashu-motion/bin/om")

SCORE = re.compile(r'<script type="text/vnd.abc" id="om-score">(.*?)</script>', re.S)
NOTE = re.compile(r"(\[(?:[\^_=]*[A-Ga-g][,']*[0-9/]*\s*)+\]|[\^_=]*[A-Ga-g][,']*|[zxZ])([0-9]*\/*[0-9]*)")
LABEL = re.compile(r"addLabel\(\s*['\"]scene:([^'\"]+)['\"]\s*,\s*B\(([\d.]+)\)")


def tolerance(per_beat):
    """Seconds: how far om's plan may put a bar from its bar line before it counts as misplaced. What is
    left inside is om's own touch: +-12 ms of humanising and the breath it takes in the last beat of
    every fourth bar (about 3 % of a beat). The shortest slip worth hearing is a thirty-second note,
    half a beat split in four, which is well outside."""
    return 0.02 + 0.032 * per_beat


def frac(text):
    """Length written after a note: '' is 1, '2' is 2, '/' is 1/2, '//' is 1/4, '3/2' is 3/2."""
    text = text or ""
    if not text:
        return Fraction(1)
    if set(text) == {"/"}:
        return Fraction(1, 2 ** len(text))
    match = re.fullmatch(r"(\d*)(?:/(\d*))?", text)
    if not match:
        return Fraction(1)
    top = int(match.group(1)) if match.group(1) else 1
    bottom = int(match.group(2)) if match.group(2) else (2 if "/" in text else 1)
    return Fraction(top, bottom)


def meter_of(text):
    if text.startswith("C|"):
        return Fraction(2, 2)
    if text.startswith("C"):
        return Fraction(4, 4)
    match = re.search(r"(\d+)/(\d+)", text or "4/4")
    return Fraction(int(match.group(1)), int(match.group(2))) if match else Fraction(4, 4)


def tokenize(text):
    """One voice's music as tokens, following om's own tokenizer."""
    i, out = 0, []
    while i < len(text):
        ch = text[i]
        if ch in " \t`":
            i += 1
        elif ch == '"':
            end = text.find('"', i + 1)
            i = len(text) if end < 0 else end + 1
        elif ch in "!+":
            end = text.find(ch, i + 1)
            out.append(("deco", text[i + 1:end if end >= 0 else len(text)]))
            i = len(text) if end < 0 else end + 1
        elif ch == "{":  # grace notes
            end = text.find("}", i)
            i = len(text) if end < 0 else end + 1
        elif ch == "[" and re.match(r"\[[A-Za-z]:", text[i:i + 3]):
            end = text.find("]", i)
            out.append(("field", text[i + 1:end]))
            i = end + 1
        elif ch in "|:" or (ch == "[" and re.match(r"\[\d", text[i:i + 2])):
            end = i
            while end < len(text) and re.search(r"[|:\]\[0-9]", text[end]) \
                    and not (text[end] == "[" and re.match(r"[A-Ga-gz^_=]", text[end + 1:end + 2])):
                end += 1
            out.append(("bar", text[i:end]))
            i = end
        elif ch == "(" and text[i + 1:i + 2].isdigit():
            out.append(("tuplet", int(text[i + 1])))
            i += 2
        elif ch in ".~HTuv":
            if ch == "H":
                out.append(("deco", "fermata"))
            i += 1
        elif ch == ">":
            out.append(("deco", "accent"))
            i += 1
        elif ch == "-":
            out.append(("tie", ""))
            i += 1
        else:
            match = NOTE.match(text, i)
            if match:
                out.append(("note", match.group(1), match.group(2)))
                i = match.end()
            else:
                i += 1
    return out


def read_score(path):
    """(title, unit note length, voices [(name, instrument, tokens)], the Q: tempo line)."""
    try:
        with open(path, encoding="utf-8") as handle:
            raw = handle.read()
    except FileNotFoundError:
        raise SystemExit(f"no such file: {path}")
    found = SCORE.search(raw)
    text = re.sub(r"%.*", "", found.group(1) if found else raw)
    unit, title, tempo = Fraction(1, 8), None, None
    voices = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        head = re.match(r"([A-Za-z]):(.*)", line)
        if head and (not voices or head.group(1) in "KQMLV"):
            letter, value = head.group(1), head.group(2).strip()
            if letter == "T":
                title = value
            elif letter == "L":
                unit = frac(value)
            elif letter == "Q":
                tempo = value
            elif letter == "V":
                name = value.split()[0] if value.split() else str(len(voices) + 1)
                inst = re.search(r"inst=(\S+)", value)
                voices.append((name, inst.group(1) if inst else "", []))
        elif voices:
            voices[-1][2].extend(tokenize(line))
    return title, unit, voices, tempo


def measure(tokens, unit):
    """Where each barline falls and where it should fall, both in quarter notes; where the voice
    ends and where it should; its marks; and how many bars it has played. One wrong bar moves
    every later barline by the same amount, so a barline that is off by something new is a bar
    with the wrong length."""
    bar_len = Fraction(4)
    beat = should = start = grid = Fraction(0)  # `start` is where the current bar began, as written; `grid` is where it begins when every bar before it has the meter's length
    number = Fraction(0)  # bars played so far
    lines, marks, notes, tuplet, tied = [], [], [], None, False
    for token in tokens:
        kind = token[0]
        if kind == "bar":
            should += bar_len  # where this barline falls when the bar has the meter's length
            grid += bar_len  # bar_len is still the closed bar's: a new meter arrives after the barline
            number += 1
            lines.append((beat, should, number))
            start = beat
        elif kind == "tie":
            tied = True
        elif kind == "field":
            letter, _, value = token[1].partition(":")
            if letter == "M":
                bar_len = 4 * meter_of(value)
            elif letter == "L":
                unit = frac(value)
        elif kind == "tuplet":
            n = token[1]
            tuplet = [n, n, {2: 3, 3: 2, 4: 3}.get(n, 2)]
        elif kind == "deco":
            if token[1].startswith("mark:"):
                marks.append((token[1][5:], beat))
        elif kind == "note":
            note, suffix = token[1], token[2]
            length = frac(suffix) * unit * 4
            if note.startswith("[") and not suffix:
                first = re.search(r"[\^_=]*[A-Ga-g][,']*([0-9/]*)", note[1:])
                if first and first.group(1):
                    length = frac(first.group(1)) * unit * 4
            if tuplet:
                length = length * tuplet[2] / tuplet[0]
                tuplet[1] -= 1
                if tuplet[1] <= 0:
                    tuplet = None
            if "Z" in note:  # a multi-bar rest: Z4 is four bars, then comes its one barline
                count = frac(suffix)
                beat += bar_len * count
                should += bar_len * (count - 1)
                number += count - 1
                start += bar_len * (count - 1)
                grid += bar_len * (count - 1)
            else:
                # a note that is not a rest and not tied to the one before: the bar it is written
                # in, its beat counting every bar as long as the meter says, and its beat as written
                if "z" not in note and not tied:
                    notes.append((int(number), float(grid + beat - start), float(beat)))
                tied = False
                beat += length
    return {"lines": lines, "end": beat, "nominal": should, "marks": marks, "bars": number, "notes": notes}


def note_value(eighths):
    """The length of a wrong bar, in note values: a sixteenth, an eighth, 2.5 eighths, ..."""
    names = {Fraction(1, 2): "a sixteenth note", Fraction(1): "an eighth note", Fraction(3, 2): "a dotted eighth note",
             Fraction(2): "a quarter note", Fraction(3): "a dotted quarter note", Fraction(4): "a half note"}
    return names.get(Fraction(eighths).limit_denominator(8), f"{float(eighths):g} eighth notes")


def seconds_per_beat(tempo):
    match = re.search(r"(?:(\d+)/(\d+)\s*=\s*)?(\d+(?:\.\d+)?)", tempo or "")
    if not match:
        return None
    beat = Fraction(int(match.group(1)), int(match.group(2))) if match.group(1) else Fraction(1, 4)
    return 60 / (float(match.group(3)) * beat * 4)


def engine_lib():
    """composer.js of the installed om, found through its launcher; None when om is not installed."""
    for candidate in LAUNCHERS:
        launcher = os.path.expanduser(candidate)
        if not os.path.isfile(launcher):
            continue
        with open(launcher, encoding="utf-8") as handle:
            found = re.search(r'"\$DIR/(.+?)/om\.js"', handle.read())  # non-greedy: the launcher names om.js twice on the line
        if not found:
            continue
        lib = os.path.normpath(os.path.join(os.path.dirname(os.path.realpath(launcher)), found.group(1), "lib", "composer.js"))
        if os.path.isfile(lib):
            return lib
    return None


def engine_plan(path, lib):
    """Where om's own parser starts the score, whether anything pins it to the picture, and when it
    plays every note. The scene times come from the page, read the way renderComposed reads them."""
    with open(path, encoding="utf-8") as handle:
        html = handle.read()
    bpm = re.search(r"OM\.music\(\s*\{\s*bpm:\s*([\d.]+)", html)
    per_beat = 60 / float(bpm.group(1)) if bpm else (seconds_per_beat(read_score(path)[3]) or 0.5)
    align = {name: float(beats) * per_beat for name, beats in LABEL.findall(html)}
    for group in re.findall(r"marks:\s*\{([^}]*)\}", html):
        align.update({name: float(at) for name, at in re.findall(r"(\w+)\s*:\s*([\d.]+)", group)})
    result = subprocess.run(["node", os.path.join(HERE, "engine-plan.mjs"), lib, os.path.abspath(path), json.dumps(align)],
                            capture_output=True, text=True)
    if result.returncode:
        raise SystemExit(f"om's parser failed: {result.stderr.strip()[-400:]}")
    return json.loads(result.stdout)


def runs(late):
    """The bars that sit off their bar line, grouped into runs: (first bar, last bar, offset in seconds).
    Bars next to each other that are off by about the same make one run, the way one bar of the wrong
    length moves them; a rest bar between them does not break the run."""
    groups = []
    for bar in sorted(late):
        if groups and bar - groups[-1][1] <= 2 and abs(late[bar] - groups[-1][2][0]) <= 0.04:
            groups[-1][1], groups[-1][2] = bar, groups[-1][2] + [late[bar]]
        else:
            groups.append([bar, bar, [late[bar]]])
    return [(first, last, statistics.median(amounts)) for first, last, amounts in groups]


def shift(seconds, per_beat):
    """How far a run of bars sits from its bar line: "+250 ms (an eighth note late)". The plan is a
    median over notes om itself moves by a few milliseconds, so the figure is given to the nearest 5 ms."""
    eighths = abs(seconds) / (per_beat / 2) if per_beat else 0
    name = {0.5: "a sixteenth note", 1: "an eighth note", 2: "a quarter note", 3: "a dotted quarter note", 4: "a half note"}
    known = next((text for value, text in name.items() if abs(eighths - value) <= 0.1), None)
    return f"{round(seconds * 200) * 5:+d} ms" + (f" ({known} {'late' if seconds > 0 else 'early'})" if known else "")


def engine_problems(path, voices, per_beat):
    """Ask om's own parser where it puts every note and hold that against the bar lines. Counting the
    notes, as check() does, cannot see whether the score is pinned to the picture, and it is this
    checker's own reading of the notation; this is the engine's. Returns the problems and a line that
    says what was compared."""
    lib = engine_lib()
    if not (lib and shutil.which("node")):
        return ["om's parser was not found (it needs node and the huashu-motion skill): where the engine puts the notes was not checked"], None
    plan = engine_plan(path, lib)
    theirs = {}
    for voice, beat, at in plan["notes"]:
        beat = round(beat, 6)
        theirs.setdefault(voice, {})
        theirs[voice][beat] = min(at, theirs[voice].get(beat, at))
    with open(path, encoding="utf-8") as handle:
        pinned = bool(LABEL.search(handle.read()))  # a page with scene times: seconds count from frame 0
    steady = per_beat and not (plan["tempoChanges"] or plan["rits"] or plan["fermatas"] or plan["breaths"])
    # Seconds count from frame 0 only where a mark holds the score to the picture: unpinned, om lets
    # its own breaths add up, which is nothing to measure against a picture it was never tied to.
    compared = bool(steady) and pinned and plan["aligned"]
    limit = tolerance(per_beat) if per_beat else 0
    problems, worst, count, misplaced = [], 0.0, 0, 0
    for name, inst, m in voices:
        label = name + (f" ({inst})" if inst else "")
        mine, om = m["notes"], theirs.get(name, {})
        if len(mine) != len(om) or any(round(written, 6) not in om for _, _, written in mine):
            problems.append(f"{label}: om reads {len(om)} notes where this checker reads {len(mine)}: one of the two misreads this voice")
            continue
        count += len(mine)
        if not compared:
            continue
        by_bar = {}
        for bar, grid, written in mine:
            by_bar.setdefault(bar, []).append(om[round(written, 6)] - (0 if pinned else plan["start"]) - grid * per_beat)
        late = {bar: statistics.median(amounts) for bar, amounts in by_bar.items()}
        worst = max(worst, max(abs(x) for x in late.values()))
        off = {bar: x for bar, x in late.items() if abs(x) > limit}
        misplaced += len(off)
        for first, last, amount in runs(off):
            problems.append(f"{label}: om plays {'bar' if first == last else 'bars'} {first + 1}{'' if first == last else f'–{last + 1}'} {shift(amount, per_beat)}")
    with open(os.path.normpath(os.path.join(lib, "..", "..", "..", "package.json")), encoding="utf-8") as handle:
        version = json.load(handle).get("version", "?")
    what = f"om {version} reads {count} notes as this checker does"
    if compared:
        what += (f" and puts every bar within {worst * 1000:.0f} ms of its bar line" if not misplaced
                 else f"; {misplaced} bars sit off their bar lines, the furthest {worst * 1000:.0f} ms")
    else:
        why = ("the score has no tempo" if not per_beat else "the tempo is not steady inside the score" if not steady else
               "nothing pins the score to the picture" if pinned else "the file has no scene times")
        what += f"; where the bars fall in seconds was not compared ({why})"
    return problems, what


def check(path, engine=False):
    """What the score is, the problems found, and the things worth a note but not a stop."""
    title, unit, voices, tempo = read_score(path)
    if not voices:
        return {"title": title, "problems": ["no voice in the score (no V: line)"], "notes": []}
    problems, notes = [], []
    with open(path, encoding="utf-8") as handle:
        html = handle.read()
    page = "addLabel" in html  # a composition page has a timeline; a bare .abc file has none
    declared = re.search(r"OM\.music\(\s*\{\s*bpm:\s*([\d.]+)", html)
    declared = float(declared.group(1)) if declared else None
    per_beat = seconds_per_beat(tempo)
    if per_beat and declared and abs(60 / per_beat - declared) > 0.01:
        problems.append(f"the score's tempo is {60 / per_beat:g} bpm and OM.music declares {declared:g}")
    if per_beat is None and declared:
        per_beat = 60 / declared
    seconds = lambda beats: float(beats) * (per_beat or 0)

    measured = [(name, inst, measure(tokens, unit)) for name, inst, tokens in voices]
    longest = max(m["end"] for _, _, m in measured)
    notated = max(m["nominal"] for _, _, m in measured)  # the longest voice in whole bars
    for name, inst, m in measured:
        label = name + (f" ({inst})" if inst else "")
        lines = m["lines"]
        edges = [(Fraction(0), Fraction(0), Fraction(0)), *lines]
        tail = m["end"] > (lines[-1][0] if lines else 0)  # a last bar with no barline after it
        if tail:
            edges.append((m["end"], m["nominal"], m["bars"]))
        drift = Fraction(0)
        for k in range(1, len(edges)):
            at, want, number = edges[k]
            if at - want == drift:
                continue
            length, nominal = at - edges[k - 1][0], want - edges[k - 1][1]
            which = "the last bar" if tail and k == len(edges) - 1 else f"bar {float(number):g}"
            problems.append(
                f"{label}: {which} is {float(length):g} beats instead of {float(nominal):g} "
                f"({note_value((abs(length - nominal)) * 2)} too {'long' if at > want else 'short'}); "
                f"from here on this voice plays {seconds(abs(at - want)):.3f} s {'late' if at > want else 'early'}")
            drift = at - want
        if m["nominal"] < notated:  # fewer bars than the others, as against bars of the wrong length
            problems.append(f"{label} ends {seconds(notated - m['nominal']):.3f} s before the other voices")

    hold = re.search(r"tl\.to\(\s*\{\s*\}\s*,\s*\{\s*duration:\s*([\d.]+)", html)
    if hold and longest * (per_beat or 0) > float(hold.group(1)) + 0.3:
        problems.append(f"the score runs {seconds(longest):.3f} s and the timeline {hold.group(1)} s: "
                        "om sound will warn and fade the end out")

    if page:
        labels = {name: float(beats) for name, beats in LABEL.findall(html)}
        marks = {name: beat for _, _, m in measured for name, beat in m["marks"]}
        for name, beat in marks.items():
            if name not in labels:
                problems.append(f"!mark:{name}! has no scene:{name} label, so it is not lined up with the picture")
            elif per_beat and abs(seconds(beat) - labels[name] * per_beat) > 0.002:
                problems.append(f"!mark:{name}! is in bar {beat / 4 + 1:g} and scene:{name} is in bar {labels[name] / 4 + 1:g}")
        for name in labels:
            if name not in marks:
                notes.append(f"scene:{name} has no !mark:{name}!: the music flows over this cut")
        # om starts a written score 50 ms after the first frame unless a mark pins it to a label
        given = {name for group in re.findall(r"marks:\s*\{([^}]*)\}", html) for name in re.findall(r"(\w+)\s*:\s*[\d.]+", group)}
        if labels and not set(marks) & (set(labels) | given):
            problems.append("nothing pins the score to the picture: no !mark! in it matches a scene label, "
                            "so om starts the whole score 50 ms after the first frame")

    engine_line = None
    if engine:
        more, engine_line = engine_problems(path, measured, per_beat)
        problems += more
    return {"title": title, "bars": max(m["bars"] for _, _, m in measured), "bpm": 60 / per_beat if per_beat else None,
            "seconds": seconds(longest) if per_beat else None, "problems": problems, "notes": notes, "engine": engine_line}


def main():
    args = [arg for arg in sys.argv[1:] if arg != "--engine"]
    if len(args) != 1:
        raise SystemExit(__doc__)
    report = check(args[0], engine="--engine" in sys.argv[1:])
    print(f"score     {(report['title'] or 'untitled')!r} · {float(report['bars']):g} bars"
          + (f" · {report['bpm']:g} bpm" if report.get("bpm") else "")
          + (f" · ends at {report['seconds']:.3f} s" if report.get("seconds") else ""))
    for note in report["notes"]:
        print(f"note      {note}")
    if report.get("engine"):
        print(f"engine    {report['engine']}")
    for problem in report["problems"]:
        print(f"! {problem}")
    if not report["problems"]:
        print("ok        every bar adds up, every mark has its label, and the lengths agree")
    return 1 if report["problems"] else 0


if __name__ == "__main__":
    sys.exit(main())
