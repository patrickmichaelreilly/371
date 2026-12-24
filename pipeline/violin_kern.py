#!/usr/bin/env python3
"""
violin_kern.py -- the violin movements KernScores no longer serves, as kern.

    python pipeline/violin_kern.py      # then build_solo.py, then check_solo.py

Reads data/solo/musicxml/bwv100N.mxl (the whole works, public domain, from the
Bach Violin Dataset; see docs/solo/INVENTORY.md) and writes the movements below
to data/solo/kern/violin/. What it does, in order:

  1. Cuts each work into movements by bar count. The dataset also has one file
     per movement, but those have lost their key signatures.
  2. Applies CORRECTIONS, each checked against the Neue Bach-Ausgabe.
  3. Converts with Verovio's own MusicXML-to-Humdrum route. (Its direct
     MusicXML reading gets some pitches wrong by a semitone; this does not.)
  4. Labels the repeated sections, with a norep list, so that Verovio does not
     write the repeats out, and gives first and second endings their brackets.

Requires: pip install verovio==6.2.1
"""
import copy, re, zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

import verovio

ROOT = Path(__file__).resolve().parent.parent
SOURCE, KERN = ROOT / "data/solo/musicxml", ROOT / "data/solo/kern/violin"

# work -> (kern name, title, bars in each movement, counting pickups and endings)
WORKS = {
    1001: ("sonata1", "Sonata for solo violin, No. 1 in G minor", [22, 94, 20, 136]),
    1002: ("partita1", "Partita for solo violin, No. 1 in B minor", [27, 26, 82, 82, 33, 34, 70, 70]),
    1003: ("sonata2", "Sonata for solo violin, No. 2 in A minor", [23, 289, 29, 58]),
    1004: ("partita2", "Partita for solo violin, No. 2 in D minor", [34, 56, 30, 42, 257]),
    1005: ("sonata3", "Sonata for solo violin, No. 3 in C major", [47, 355, 21, 102]),
    1006: ("partita3", "Partita for solo violin, No. 3 in E major", [138, 26, 102, 34, 32, 38, 34]),
}
NAMES = {
    1001: {1: "Adagio", 2: "Fuga", 3: "Siciliana"},
    1002: {1: "Allemanda", 5: "Sarabande", 7: "Tempo di Borea"},
    1003: {1: "Grave", 2: "Fuga", 3: "Andante"},
    1004: {2: "Corrente", 3: "Sarabanda", 5: "Ciaccona"},
    1005: {1: "Adagio", 2: "Fuga", 3: "Largo"},
    1006: {1: "Preludio", 2: "Loure", 3: "Gavotte en Rondeau", 4: "Menuet I", 5: "Menuet II"},
}
# (work, movement, bar counted from 1 in the file, quarters into the bar, wrong, right)
CORRECTIONS = [
    (1001, 2, 33, 1.5, "G#5", "G5"),
    (1003, 2, 87, 1.5, "D5", "G4"),
    (1003, 2, 106, 0, "B3", "C4"),
    (1003, 2, 124, .75, "B4", "C5"),
    (1004, 5, 16, 1, "G4", "E4"),
    (1004, 5, 130, 2, "C4", "Bb3"),
    (1004, 5, 200, 0, "C#5", "D5"),
    (1005, 1, 37, 0, "G4", "F4"),
    (1005, 2, 18, 3, "C5", "C#5"),
    (1005, 2, 61, 3.5, "B4", "D5"),
]
STATE = ("divisions", "key", "time", "clef")


def read(work):
    z = zipfile.ZipFile(SOURCE / f"bwv{work}.mxl")
    name = next(n for n in z.namelist() if n.endswith(".xml") and "META" not in n)
    return ET.fromstring(z.read(name))


def movements(root, counts):
    """Each movement as a score of its own, opening with the clef, key and metre then in force."""
    bars = root.find("part").findall("measure")
    assert len(bars) == sum(counts), "the work does not have the expected number of bars"
    at, state = 0, {}
    for count in counts:
        mine, start = bars[at:at + count], dict(state)
        at += count
        for a in (a for b in mine for a in b.iter("attributes")):
            state.update({c.tag: copy.deepcopy(c) for c in a if c.tag in STATE})
        score = copy.deepcopy(root)
        part = score.find("part")
        for b in list(part): part.remove(b)
        part.extend(copy.deepcopy(b) for b in mine)
        first = part.find("measure")
        attributes = first.find("attributes")
        if attributes is None:
            attributes = ET.Element("attributes")
            first.insert(0, attributes)
        start.update({c.tag: c for c in attributes if c.tag in STATE})
        for c in [c for c in attributes if c.tag in STATE]: attributes.remove(c)
        for i, tag in enumerate(t for t in STATE if t in start): attributes.insert(i, start[tag])
        yield score


def pitch(note):
    p = note.find("pitch")
    if p is None: return None
    alter = int(float(p.findtext("alter", "0")))
    return p.findtext("step") + ("#" * alter if alter > 0 else "b" * -alter) + p.findtext("octave")


def correct(score, bar, at, wrong, right):
    measures = score.find("part").findall("measure")
    divisions = int(next(score.iter("divisions")).text)
    now = previous = 0
    for e in measures[bar - 1]:
        if e.tag in ("backup", "forward"):
            now += int(e.findtext("duration")) * (1 if e.tag == "forward" else -1)
        elif e.tag == "note":
            start = previous if e.find("chord") is not None else now
            if e.find("chord") is None:
                previous, now = now, now + int(e.findtext("duration", "0"))
            if start == at * divisions and pitch(e) == wrong:
                step, sign, octave = re.fullmatch(r"([A-G])([#b]?)(\d)", right).groups()
                p = e.find("pitch")
                for c in list(p): p.remove(c)
                ET.SubElement(p, "step").text = step
                if sign: ET.SubElement(p, "alter").text = "1" if sign == "#" else "-1"
                ET.SubElement(p, "octave").text = octave
                for a in e.findall("accidental"): e.remove(a)
                return
    raise SystemExit(f"correction not applied: bar {bar}, {wrong} -> {right}")


def endings(score):
    """The bars, counted from 0, where an ending begins, with its number."""
    return {i: b.get("number") for i, m in enumerate(score.find("part").findall("measure"))
            for b in m.iter("ending") if b.get("type") == "start"}


def label(kern, ends):
    """Adds *>[A,A,B,B] and *>norep[A,B], and *>A before each section."""
    lines = kern.rstrip("\n").split("\n")
    bars = [i for i, l in enumerate(lines) if l.startswith("=")]
    is_data = lambda l: l and l[0] not in "!*="
    if any(is_data(l) for l in lines[:bars[0]]): raise SystemExit("notes before the first barline")
    if not any(":|" in lines[i] or "|:" in lines[i] for i in bars): return kern

    # A section starts at the first bar, after a repeat sign, and at an ending.
    starts, section, ending = [], 0, None
    for n, i in enumerate(bars):
        if not any(is_data(l) for l in lines[i:]): break
        sign = lines[i].split("\t")[0]
        if n in ends:
            ending = ends[n]
            starts.append((i, f"{'ABCDEFGH'[section - 1]}{ending}"))
        elif n == 0 or ":|" in sign or "|:" in sign:
            starts.append((i, "ABCDEFGH"[section]))
            section += 1
    names = [s for _, s in starts]

    # Played twice: what stands between the last start and a backward repeat, with its endings.
    played, k = [], 0
    while k < len(names):
        if names[k][-1] == "1":
            played += [names[k - 1], names[k + 1]]
            played.insert(-2, names[k])
            k += 2
            continue
        played.append(names[k])
        after = starts[k + 1][0] if k + 1 < len(starts) else next(
            (i for i in reversed(bars) if ":|" in lines[i]), None) if ":|" in lines[bars[-1]] else None
        if after is not None and ":|" in lines[after] and not (k + 1 < len(names) and names[k + 1][-1] == "2"):
            played.append(names[k])
        k += 1

    out, at = [], dict(starts)
    for i, l in enumerate(lines):
        width = len(l.split("\t"))
        if i == bars[0]:
            out += ["\t".join([f"*>[{','.join(played)}]"] * width), "\t".join([f"*>norep[{','.join(names)}]"] * width)]
        out.append(l)
        if i in at: out.append("\t".join([f"*>{at[i]}"] * width))
    return "\n".join(out) + "\n"


def main():
    verovio.enableLog(False)
    for work, (stem, title, counts) in WORKS.items():
        for number, score in enumerate(movements(read(work), counts), 1):
            if number not in NAMES[work]: continue   # KernScores has it
            for w, m, *fix in CORRECTIONS:
                if (w, m) == (work, number): correct(score, *fix)
            toolkit = verovio.toolkit()
            toolkit.setInputFrom("musicxml-hum")
            path = KERN / f"{stem}-{number}.krn"
            if not toolkit.loadData(ET.tostring(score, encoding="unicode")): raise SystemExit(f"{path.name}: not read")
            toolkit.getHumdrumFile(str(path))
            kern = "".join(l for l in path.read_text().splitlines(keepends=True) if not re.match(r"\*I'|!!!(COM|OTL|OMV)", l))
            head = (f"!!!COM: Bach, Johann Sebastian\n!!!OPR: {title}\n!!!OTL: Movement {number}: {NAMES[work][number]}\n"
                    f"!!!SCT: BWV {work}\n")
            path.write_text(head + label(kern, endings(score)))
            sections = re.search(r"^\*>(\[[^\t\n]*)", path.read_text(), re.M)
            print(f"  {path.name:<14} {counts[number - 1]:>3} bars  {sections.group(1) if sections else ''}")


if __name__ == "__main__":
    main()
