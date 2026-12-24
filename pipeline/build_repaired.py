#!/usr/bin/env python3
"""
build_repaired.py -- the 16 chorales build_corpus.py could not match with
their analyses, matched.

    python pipeline/build_repaired.py [--wir When-in-Rome] [--only 11,43]

Milestone 1 left them out because the analyses seemed to follow other
harmonizations. They do not. Up to a constant shift they fit, but the scores
music21 gives for these numbers are not laid out as the analyses count them:

  - a repeat is written out in the score and counted once in the analysis;
  - an orchestra plays between the phrases;
  - the number leads to the orchestral version of the movement, or to another
    setting (46, 327, 333, 344, 368), where a plain one is there as well;
  - the analysis is in other note values (179, 344);
  - music21's file for the number is another piece altogether (170).

REPAIRS says, for each, which score to use and what to cut from it. The rest
is build_chorale.py, which is not changed: it is given the repaired score and
an analysis whose bars are moved to match, and does what it does for all.
Then the bundles are written to chorales/ and added to its index.

Requires: pip install music21 verovio==6.2.1, and the When-in-Rome checkout
described in build_chorale.py.
"""
import argparse, copy, csv, gzip, json, shutil, sys, tempfile, warnings
from fractions import Fraction
from pathlib import Path

from music21 import (bar, clef, converter, corpus, expressions, key, layout, metadata, meter,
                     note, roman, spanner, stream, tie)

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_chorale

warnings.filterwarnings("ignore")
ROOT = Path(__file__).resolve().parent.parent
VOICES = ["Soprano", "Alto", "Tenor", "Bass"]

# score: the music21 corpus file. cuts: quarters of it to leave out, from-to.
# scale: quarters of the score for one of the analysis. moves: from this bar
# of the analysis on, how many quarters its place in the cut score differs.
# even: the analysis has triplets (long-short) where the score has even eighths.
# places: where in its bar one chord goes, in quarters of the score.
# drop: bars of the analysis that stand for a repeat's second ending.
REPAIRS = {
    11: dict(score="bach/bwv41.6", title="Jesu, nun sei gepreiset", cuts=[(16, 20), (36, 40), (120, 124)]),
    43: dict(score="bach/bwv8.6", title="Liebster Gott, wann werd’ ich sterben", cuts=[(16, 20)]),
    46: dict(score="bach/bwv248.9-s", title="Vom Himmel hoch, da komm’ ich her"),
    55: dict(score="bach/bwv110.7", title="Wir Christenleut’", cuts=[(0, 4)]),
    107: dict(score="bach/bwv245.40", title="Herzlich lieb hab’ ich dich, o Herr", cuts=[(4, 32)]),
    121: dict(score="bach/bwv244.40", title="Werde munter, mein Gemüte", cuts=[(4, 20)]),
    # The table has no fermatas; these are where the edition has them.
    170: dict(score="data/chorales/170.notes.tsv", title="Nun komm, der Heiden Heiland", fermatas=[6, 14, 22, 30]),
    179: dict(score="bach/bwv140.7", title="Wachet auf, ruft uns die Stimme", scale=Fraction(1, 2), moves={17: -2, 28: -4}, drop=[16, 27]),
    184: dict(score="bach/bwv4.8", title="Christ lag in Todesbanden", moves={5: -1}),
    261: dict(score="bach/bwv279", title="Christ lag in Todesbanden", cuts=[(0, 16)]),
    272: dict(score="bach/bwv348", title="Ich dank’ dir, lieber Herre", cuts=[(3, 19)]),
    279: dict(score="bach/bwv48.3", title="Ach Gott und Herr", cuts=[(16, 17)]),
    327: dict(score="bach/bwv190.7.mxl", title="Jesu, nun sei gepreiset", cuts=[(0, 32), (64, 72), (80, 96)]),
    333: dict(score="bach/bwv69.6.xml", title="Es woll’ uns Gott genädig sein", cuts=[(1, 25)]),
    344: dict(score="bach/bwv248.23-s", title="Vom Himmel hoch, da komm’ ich her", scale=Fraction(2, 3), even=True,
              places={(4, "viio4/3/vi"): Fraction(7, 4)}),
    368: dict(score="bach/bwv248.42-s", title="Hilf, Herr Jesu, laß gelingen", cuts=[(0, 27)]),
}


def from_table(path):
    """A score from a table of notes, as the DCML corpora give them."""
    rows = list(csv.DictReader(open(path), delimiter="\t"))
    voices = {}
    for r in rows:
        voices.setdefault((int(r["staff"]), int(r["voice"])), []).append(r)
    score = stream.Score()
    for name, (_, mine) in zip(VOICES, sorted(voices.items())):
        part = stream.Part()
        part.partName = name
        part.append(clef.BassClef() if name == "Bass" else clef.Treble8vbClef() if name == "Tenor" else clef.TrebleClef())
        part.append(key.KeySignature(0))
        part.append(meter.TimeSignature(rows[0]["timesig"]))
        for r in mine:
            n = note.Note(r["name"].replace("b", "-") if len(r["name"]) > 2 else r["name"])
            assert n.pitch.midi == int(r["midi"]), r
            n.quarterLength = Fraction(r["duration"]) * 4
            if r["tied"]:
                n.tie = tie.Tie({"1": "start", "0": "continue", "-1": "stop"}[r["tied"]])
            part.insert(float(Fraction(r["quarterbeats"])), n)
        score.insert(0, part)
    return score.makeNotation()


def cut(part, cuts):
    """A copy of a voice without some stretches. What is left of a bar on one side of a cut joins what is left on the other."""
    out = stream.Part()
    out.partName = part.partName
    bars, now = [], {}
    joined = None
    for m in part.getElementsByClass(stream.Measure):
        start, end = float(m.offset), float(m.offset + m.quarterLength)
        for kind in ("clef", "keySignature", "timeSignature"):
            if getattr(m, kind) is not None:
                now[kind] = getattr(m, kind)
        kept = [(start, end)]
        for a, b in cuts:
            kept = [p for x, y in kept for p in ((x, min(y, a)), (max(x, b), y)) if p[1] - p[0] > 1e-6]
        if not kept:
            continue
        if joined is None:
            joined = stream.Measure()
            bars.append(joined)
            for kind, value in now.items() if len(bars) == 1 else ():
                setattr(joined, kind, copy.deepcopy(value))
        for a, b in kept:
            base = float(joined.highestTime)
            for e in m.flatten().notesAndRests:
                at = float(m.flatten().elementOffset(e)) + start
                if a - 1e-6 <= at < b - 1e-6:
                    assert at + float(e.quarterLength) <= b + 1e-6, "a cut goes through a note"
                    e2 = copy.deepcopy(e)
                    joined.insert(base + at - a, e2)
            if len(bars) > 1 and m.timeSignature is not None:
                joined.timeSignature = copy.deepcopy(m.timeSignature)
        # Left open for the next bar only when a cut took its end away.
        if abs(kept[-1][1] - end) < 1e-6:
            joined = None
    for m in bars:
        out.append(m)
    # A tie whose other end was cut away is no tie.
    notes = list(out.flatten().notesAndRests)
    for i, n in enumerate(notes):
        if n.isNote and n.tie is not None:
            after = i + 1 < len(notes) and notes[i + 1].isNote and notes[i + 1].pitch == n.pitch and notes[i + 1].tie is not None
            before = i > 0 and notes[i - 1].isNote and notes[i - 1].pitch == n.pitch and notes[i - 1].tie is not None
            if n.tie.type in ("start", "continue") and not after or n.tie.type in ("stop", "continue") and not before:
                n.tie = None
    return out


def repaired(riem):
    fix = REPAIRS[riem]
    if fix["score"].startswith("data/"):
        source = from_table(ROOT / fix["score"])
    else:
        source = corpus.parse(fix["score"])
    parts = [p for name in VOICES for p in source.parts if p.partName and p.partName.split()[0] == name]
    assert len(parts) == 4, [p.partName for p in source.parts]
    score = stream.Score()
    score.metadata = metadata.Metadata(title=fix["title"])
    for name, p in zip(VOICES, parts):
        q = cut(p, fix.get("cuts", []))
        q.partName = name
        for n in q.flatten().notes:
            if float(n.offset) in fix.get("fermatas", []):
                fermata = expressions.Fermata()
                fermata.type, fermata.placement = "upright", "above"
                n.expressions.append(fermata)
        # Bars are numbered as they are heard: an upbeat is 0, and the two halves of a divided bar share a number.
        # A short bar must also say which side of it is missing, or it is filled up with silence when it is written.
        number = held = full = 0
        for i, m in enumerate(q.getElementsByClass(stream.Measure)):
            before = full
            if m.timeSignature is not None:
                full = float(m.timeSignature.barDuration.quarterLength)
            length = float(m.quarterLength)
            rest = i > 0 and 0 < held < before and held + length <= before + 1e-6
            if i == 0:
                number = 0 if length < full else 1
            elif not rest:
                number, held = number + 1, 0
            if length < full:
                if i == 0 or rest:
                    m.paddingLeft = full - length
                else:
                    m.paddingRight = full - length
            held = held + length if i else full   # what follows an upbeat is a bar of its own
            m.number = number
        score.insert(0, q)
    return score


def moved(analysis, fix):
    """The parsed analysis with each of its bars where the repaired score has it."""
    scale, moves, drop = fix.get("scale", 1), fix.get("moves", {}), fix.get("drop", [])
    for part in analysis.parts:
        for m in list(part.getElementsByClass(stream.Measure)):
            if m.number in drop:
                part.remove(m)
                continue
            shift = max(((b, s) for b, s in moves.items() if b <= m.number), default=(0, 0))[1]
            part.setElementOffset(m, float(Fraction(m.offset) * scale) + shift)
            for e in list(m.elements):
                at = Fraction(e.offset).limit_denominator(12) * scale
                if fix.get("even") and at % 1 == Fraction(2, 3):
                    at -= Fraction(1, 6)
                at = fix.get("places", {}).get((m.number, getattr(e, "figure", None)), at)
                m.setElementOffset(e, float(at))
        part.coreElementsChanged()
    return analysis


class Parser:
    """Stands in for music21's converter inside build_chorale, so that it reads the moved analysis."""

    def __init__(self, fix):
        self.fix = fix

    def parse(self, *args, **kwargs):
        return moved(converter.parse(*args, **kwargs), self.fix)


def build(riem, wir, out):
    fix = REPAIRS[riem]
    score = repaired(riem)
    was = build_chorale.load_score, build_chorale.converter
    build_chorale.load_score, build_chorale.converter = lambda _: score, Parser(fix)
    try:
        data = build_chorale.build(riem, wir, out)
    finally:
        build_chorale.load_score, build_chorale.converter = was

    # Say where each chord is as the score counts, not as the analysis did.
    bars = [(float(m.offset), m) for m in score.parts[0].getElementsByClass(stream.Measure)]
    metre, places = None, []
    for i, (at, m) in enumerate(bars):
        metre = m.timeSignature or metre
        beat = float(metre.beatDuration.quarterLength)
        full = float(metre.barDuration.quarterLength)
        before = full - float(m.quarterLength) if i == 0 else 0.0
        if i and bars[i - 1][1].number == m.number:
            before = places[-1][2] + float(bars[i - 1][1].quarterLength)
        places.append((at, m.number, before, beat))
    for e in data["events"] + data["droppedEvents"]:
        at, number, before, beat = [p for p in places if p[0] <= e["offset"] + 1e-6][-1]
        e["measure"], e["beat"] = number, round((e["offset"] - at + before) / beat + 1, 3)
    data["title"] = fix["title"]
    return data


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--wir", type=Path, default=ROOT / "When-in-Rome")
    ap.add_argument("--out", type=Path, default=ROOT / "chorales")
    ap.add_argument("--only")
    a = ap.parse_args()
    wanted = [int(n) for n in a.only.split(",")] if a.only else list(REPAIRS)
    index = {c["riem"]: c for c in json.loads((a.out / "index.json").read_text())}
    for riem in wanted:
        with tempfile.TemporaryDirectory() as tmp:
            data = build(riem, a.wir, Path(tmp))
            for k in ("noteids", "defaultLevel"):
                data.pop(k, None)
            data["musicxml"] = (Path(tmp) / "score.musicxml").read_text()
        (a.out / f"{riem:03d}.json.gz").write_bytes(gzip.compress(json.dumps(data).encode(), 9, mtime=0))
        index[riem] = {"riem": riem, "title": data["title"], "events": len(data["events"]), "phrases": data["numPhrases"]}
    (a.out / "index.json").write_text(json.dumps([index[n] for n in sorted(index)]))
    print(f"{len(index)} chorales in the index")


if __name__ == "__main__":
    main()
