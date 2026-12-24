#!/usr/bin/env python3
"""
cello_kern.py -- the cello Suites as kern.

    python pipeline/cello_kern.py       # then build_solo.py, then check_solo.py

Reads data/solo/musicxml/cello/*.musicxml.gz and writes every movement to
data/solo/kern/cello/. The scores are those of DCMLab/bach_solo (CC BY-NC-SA
4.0), exported from its MuseScore files with MuseScore 3.6.2 and otherwise
unchanged; see docs/solo/INVENTORY.md. What it does, in order:

  1. Takes out what is not Bach's: the corpus's harmony labels, titles, and
     metronome marks.
  2. Applies CORRECTIONS, each checked against the Neue Bach-Ausgabe. Suite 5
     is printed there for a cello with its top string tuned down to G, so
     what is written A3 and up sounds a tone lower; here it is as it sounds.
  3. Puts back the repeat signs in the middle of a bar, which MuseScore does
     not export, by dividing the bar there.
  4. Converts and labels the repeats as violin_kern.py does.

Requires: pip install verovio==6.2.1
"""
import gzip
import re
import xml.etree.ElementTree as ET

import verovio

from violin_kern import KERN, SOURCE, correct, endings, label, pitch

KEYS = {1007: "G major", 1008: "D minor", 1009: "C major", 1010: "E-flat major", 1011: "C minor", 1012: "D major"}
PAIRS = {1007: "Menuet", 1008: "Menuet", 1009: "Bourrée", 1010: "Bourrée", 1011: "Gavotte", 1012: "Gavotte"}
# (work, movement, bar counted from 1 in the file, quarters into the bar, wrong, right; None takes the note out)
CORRECTIONS = [
    (1009, 4, 7, 1, "C#3", "D3"),
    (1010, 3, 61, 0, "Eb3", None),
    (1010, 4, 16, 1.75, "C4", "D4"),
    (1010, 7, 25, 5.5, "Gb3", "G3"),
    (1011, 1, 170, 0, "A3", "G3"),
    (1011, 1, 193, 0.5, "A2", "G2"),
    (1011, 2, 2, 1.75, "Ab3", "G3"),
    (1011, 2, 16, 0, "Ab2", "A2"),
    (1011, 2, 29, 1.875, "Ab3", "G3"),
    (1011, 2, 32, 0.75, "Ab3", "G3"),
    (1011, 5, 9, 0.5, "Ab3", "Bb3"),
    (1011, 5, 34, 1.5, "B2", "C3"),
    (1011, 7, 17, 0.75, "Db4", "D4"),
    (1011, 7, 41, 1, "Ab3", "G3"),
    (1011, 7, 48, 0, "Ab3", "G3"),
    (1011, 7, 61, 0, "Ab3", "G3"),
    (1012, 1, 47, 0, "D4", "D3"),
    (1012, 1, 95, 5.5, "C#4", "A3"),
    (1012, 4, 9, 2, "A2", "G2"),
    (1012, 4, 16, 0, "C#4", "C4"),
    (1012, 5, 27, 0, "D4", "C#4"),
    (1012, 6, 15, 1, "G4", "A4"),
    (1012, 6, 15, 2, "F#4", "G4"),
    (1012, 6, 19, 1, "G4", "A4"),
    (1012, 6, 19, 2, "F#4", "G4"),
]

# (work, movement): the bar, counted from 1, with the end of one repeat and the start of the next, and the quarters before it.
MIDDLES = {
    (1009, 2): (13, 3.25), (1009, 5): (9, 3), (1009, 6): (9, 3), (1009, 7): (49, 1),
    (1010, 2): (17, 3.5), (1010, 3): (27, 2.5), (1010, 5): (13, 3), (1010, 6): (5, 3), (1010, 7): (11, 5.5),
    (1011, 2): (19, 3.75), (1011, 3): (13, 5.5), (1011, 5): (13, 2), (1011, 6): (5, 2), (1011, 7): (25, 1),
    (1012, 2): (9, 3.75), (1012, 3): (29, 2.5), (1012, 5): (9, 2), (1012, 6): (5, 2), (1012, 7): (29, 2.5),
}


def name(work, number):
    return ["Prélude", "Allemande", "Courante", "Sarabande", f"{PAIRS[work]} I", f"{PAIRS[work]} II", "Gigue"][number - 1]


def clean(score):
    """Leaves the notes and their signs."""
    for parent in list(score.iter()):
        for child in list(parent):
            words = "".join(child.itertext()) if child.tag == "direction" and child.find(".//words") is not None else None
            tempo = child.tag == "direction" and child.find(".//metronome") is not None
            if tempo or child.tag in ("harmony", "lyric", "credit") or words is not None and "da capo" not in words.lower():
                parent.remove(child)


def take_out(score, bar, at, wrong):
    """Takes out one note at a bar's start."""
    assert at == 0
    measure = score.find("part").findall("measure")[bar - 1]
    here = list(measure)
    i = next(i for i, e in enumerate(here) if e.tag == "note" and pitch(e) == wrong)
    after = here[i + 1]
    if here[i].find("chord") is None and after.find("chord") is not None:
        after.remove(after.find("chord"))   # the next note of the chord now leads it
    measure.remove(here[i])


def repeat(measure, location, direction):
    for b in measure.findall("barline"):
        if b.get("location", "right") == location: measure.remove(b)
    b = ET.Element("barline", location=location)
    ET.SubElement(b, "bar-style").text = "light-heavy" if direction == "backward" else "heavy-light"
    ET.SubElement(b, "repeat", direction=direction)
    measure.insert(0 if location == "left" else len(measure), b)


def divide(score, bar, at):
    """Makes two bars of one, with a repeat sign between them."""
    part = score.find("part")
    whole = part.findall("measure")[bar - 1]
    middle = at * int(next(score.iter("divisions")).text)
    halves = [ET.Element("measure", number=whole.get("number")), ET.Element("measure", number=f"X{whole.get('number')}", implicit="yes")]
    voices = [{}, {}]
    now, side = 0, 0
    for e in list(whole):
        if e.tag in ("backup", "forward"):
            now += int(e.findtext("duration")) * (1 if e.tag == "forward" else -1)
        elif e.tag == "note":
            length = int(e.findtext("duration", "0"))
            if e.find("chord") is None:
                side = int(now >= middle)
                assert side or now + length <= middle, "a repeat sign goes through a note"
                voices[side].setdefault(e.findtext("voice"), []).append([now - side * middle, [e]])
                now += length
            else:
                voices[side][e.findtext("voice")][-1][1].append(e)
        elif e.tag != "barline":
            halves[0 if now < middle else 1].append(e)
    for half, mine in zip(halves, voices):
        end = 0
        def move(to):
            if to != end:
                step = ET.SubElement(half, "forward" if to > end else "backup")
                ET.SubElement(step, "duration").text = str(int(abs(to - end)))
        for notes in mine.values():
            for start, chord in notes:
                move(start)
                half.extend(chord)
                end = start + int(chord[0].findtext("duration", "0"))
    i = list(part).index(whole)
    part.remove(whole)
    part.insert(i, halves[1])
    part.insert(i, halves[0])
    repeat(halves[0], "right", "backward")
    repeat(halves[1], "left", "forward")


def main():
    verovio.enableLog(False)
    for path in sorted((SOURCE / "cello").glob("*.musicxml.gz")):
        work, number = (int(n) for n in re.fullmatch(r"bwv(\d+)-(\d+)\.musicxml\.gz", path.name).groups())
        score = ET.fromstring(gzip.decompress(path.read_bytes()))
        clean(score)
        for w, m, bar, at, wrong, right in CORRECTIONS:
            if (w, m) != (work, number): continue
            if right is None: take_out(score, bar, at, wrong)
            else: correct(score, bar, at, wrong, right)
        if (work, number) in MIDDLES: divide(score, *MIDDLES[work, number])
        # Every movement but the preludes ends with a repeat; one lacks the sign.
        if number > 1: repeat(score.find("part").findall("measure")[-1], "right", "backward")
        toolkit = verovio.toolkit()
        toolkit.setInputFrom("musicxml-hum")
        out = KERN.parent / "cello" / f"bwv{work}-{number:02d}.krn"
        if not toolkit.loadData(ET.tostring(score, encoding="unicode")): raise SystemExit(f"{path.name}: not read")
        toolkit.getHumdrumFile(str(out))
        kern = "".join(l for l in out.read_text().splitlines(keepends=True) if not re.match(r"\*I'|!!!(COM|OTL|OMV)", l))
        kern = re.sub(r'^\*\*kern\n(\*I"[^\n]*\n)?', '**kern\n*I"Violoncello\n', kern, flags=re.M)
        out.write_text(f"!!!COM: Bach, Johann Sebastian\n!!!OPR: Suite for solo cello in {KEYS[work]}\n"
                       f"!!!OTL: Movement {number}: {name(work, number)}\n!!!SCT: BWV {work}\n" + label(kern, endings(score)))
        sections = re.search(r"^\*>(\[[^\t\n]*)", out.read_text(), re.M)
        print(f"  {out.name}  {sections.group(1) if sections else ''}")


if __name__ == "__main__":
    main()
