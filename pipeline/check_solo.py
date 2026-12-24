#!/usr/bin/env python3
"""
check_solo.py -- acceptance gate for the solo-works library (violin
Sonatas & Partitas BWV 1001-1006, cello Suites BWV 1007-1012).

Usage:
    python pipeline/check_solo.py            # full gate (Phase 1+)
    python pipeline/check_solo.py --phase 0  # inventory + untouchables only
    python pipeline/check_solo.py --allow-partial  # missing movements warn
                                                    # instead of failing

Exit code 0 = PASS. Anything else = FAIL. Paste the full output into
docs/solo/STATUS.md for the phase you are closing.
"""
import argparse, gzip, hashlib, json, re, sys, warnings
from pathlib import Path

warnings.filterwarnings("ignore")
ROOT = Path(__file__).resolve().parent.parent

# BWV -> (set, work title, key, expected minimum movement-file count)
WORKS = {
    1001: ("violin", "Sonata No. 1 in G minor", "g", 4),
    1002: ("violin", "Partita No. 1 in B minor", "b", 8),
    1003: ("violin", "Sonata No. 2 in A minor", "a", 4),
    1004: ("violin", "Partita No. 2 in D minor", "d", 5),
    1005: ("violin", "Sonata No. 3 in C major", "C", 4),
    1006: ("violin", "Partita No. 3 in E major", "E", 7),
    1007: ("cello", "Suite No. 1 in G major", "G", 6),
    1008: ("cello", "Suite No. 2 in D minor", "d", 6),
    1009: ("cello", "Suite No. 3 in C major", "C", 6),
    1010: ("cello", "Suite No. 4 in E-flat major", "E-", 6),
    1011: ("cello", "Suite No. 5 in C minor", "c", 6),
    1012: ("cello", "Suite No. 6 in D major", "D", 6),
}
REQ = {"sourceFile": str, "id": str, "bwv": int, "set": str, "work": str, "movement": str,
       "movementNo": int, "key": str, "kind": str, "source": str,
       "mei": str, "parts": list, "events": list}

fails, warns = [], []
def fail(m): fails.append(m); print("FAIL", m)
def warn(m): warns.append(m); print("warn", m)
def ok(m): print("ok  ", m)


def check_untouchables():
    base = ROOT / "docs/solo/chorales.sha256"
    bad = 0
    for line in base.read_text().splitlines():
        h, name = line.split(maxsplit=1)
        p = (ROOT / "chorales" / name) if "/" not in name else (ROOT / name)
        if not p.exists() or hashlib.sha256(p.read_bytes()).hexdigest() != h:
            bad += 1
            fail(f"untouchable file changed or missing: {p.relative_to(ROOT)}")
    if not bad:
        ok("chorale bundles, chorales/index.json, build_chorale.py, build_corpus.py unchanged")


def check_inventory():
    inv = ROOT / "data/solo/kern"
    if not inv.is_dir():
        fail("data/solo/kern/ missing"); return
    files = sorted(inv.rglob("*.krn"))
    ok(f"{len(files)} kern files under data/solo/kern/")
    for f in files:
        head = f.read_text(errors="replace")[:4000]
        if "**kern" not in head:
            fail(f"{f.name}: not a kern file (no **kern spine) -- HTML error page?")
    if not (ROOT / "docs/solo/INVENTORY.md").exists():
        fail("docs/solo/INVENTORY.md missing")


def kern_counts(text):
    """Attacked notes and slur starts in **kern data records."""
    notes = slurs = 0
    for line in text.splitlines():
        if not line or line[0] in "!*=":
            continue
        for field in line.split("\t"):
            if field == ".":
                continue
            for tok in field.split(" "):
                if "r" in tok or not re.search(r"[a-gA-G]", tok):
                    continue
                if "]" in tok or "_" in tok:   # tie continuation, no attack
                    continue
                notes += 1
                slurs += tok.count("(")
    return notes, slurs


def tmap(tk):
    r = tk.renderToTimemap()
    return json.loads(r) if isinstance(r, str) else r


def check_bundles(allow_partial=False):
    import verovio
    verovio.enableLog(False)
    v = verovio.toolkit().getVersion()
    if not v.startswith("6.2"):
        fail(f"pip verovio is {v}; pin verovio==6.2.1 (lockstep with vendor JS 6.2.0)")
    sdir = ROOT / "solo"
    idx_p = sdir / "index.json"
    if not idx_p.exists():
        fail("solo/index.json missing"); return
    idx = json.loads(idx_p.read_text())
    seen = {}
    for m in idx:
        for k in ("id", "bwv", "movementNo", "movement", "work", "set"):
            if k not in m:
                fail(f"index entry missing {k}: {m}")
        bid = m.get("id", "?")
        p = sdir / f"{bid}.json.gz"
        if not p.exists():
            fail(f"{bid}: bundle file missing"); continue
        try:
            d = json.loads(gzip.decompress(p.read_bytes()))
        except Exception as e:
            fail(f"{bid}: cannot read bundle ({e})"); continue
        for k, t in REQ.items():
            if not isinstance(d.get(k), t):
                fail(f"{bid}: field {k} missing or not {t.__name__}")
        if d.get("kind") != "solo":
            fail(f"{bid}: kind must be 'solo'")
        if d.get("events") != []:
            fail(f"{bid}: events must be [] (no answer key exists for these works)")
        w = WORKS.get(d.get("bwv"))
        if not w:
            fail(f"{bid}: unknown bwv {d.get('bwv')}"); continue
        if d.get("set") != w[0] or d.get("work") != w[1] or d.get("key") != w[2]:
            fail(f"{bid}: set/work/key must come from the WORKS table: {w[:3]}")
        seen.setdefault(d["bwv"], set()).add(d.get("movementNo"))
        mei = d.get("mei", "")
        if "musicxml" in d:
            fail(f"{bid}: bundle still carries musicxml; P1 revision ships MEI only")
        # 1. Verovio (same major/minor as the vendored JS) loads and renders it
        tk = verovio.toolkit()
        if not mei.lstrip().startswith("<?xml") or "<mei" not in mei[:2000]:
            fail(f"{bid}: 'mei' is not MEI XML"); continue
        if not tk.loadData(mei):
            fail(f"{bid}: verovio cannot load the MEI"); continue
        pages = tk.getPageCount()
        if pages < 1:
            fail(f"{bid}: verovio rendered 0 pages")
        on_ids = [i for e in tmap(tk) for i in e.get("on", [])]
        rend = sum("rend" in i for i in on_ids)
        if rend:
            fail(f"{bid}: Verovio expands repeats ({rend} replayed notes); "
                 "the kern needs a *>norep[...] expansion label like the others")
        ons = len(on_ids) - rend
        # 2. nothing lost against an independent count of the kern source
        #    (direct tokenizer: music21's Humdrum parser truncates at mid-file
        #    spine splits, so it cannot be the referee). Ids containing
        #    "rend" are Verovio's repeat-expansion copies, not new notes.
        src = ROOT / "data/solo/kern" / d.get("sourceFile", "")
        if not src.is_file():
            fail(f"{bid}: sourceFile '{d.get('sourceFile')}' not found under data/solo/kern/")
        else:
            kn, ks = kern_counts(src.read_text())
            # Verovio's timemap gives every note of a tie; the kern count has
            # attacks only.
            tied = set(re.findall(r'<tie [^>]*endid="#([^"]+)"', mei))
            struck = sum(i not in tied for i in on_ids) - rend
            if abs(struck - kn) > max(3, 0.015 * kn):
                fail(f"{bid}: timemap attacks {struck} vs kern note tokens {kn} "
                     "(more than 1.5% apart -- notes lost or duplicated)")
            ms = mei.count("<slur ")
            if ms < 0.95 * ks - 1:
                fail(f"{bid}: kern has {ks} slur starts, MEI has {ms}")
        # parts must mirror the timemap exactly (single timeline)
        pn_count = sum(len(p.get("notes", [])) for p in d["parts"])
        if pn_count != ons:
            fail(f"{bid}: parts notes {pn_count} != timemap note-ons {ons}")
        # 3. parts.notes sane
        pn = [n for part in d["parts"] for n in part.get("notes", [])]
        if not pn:
            fail(f"{bid}: parts[].notes empty")
        elif any(not {"offset", "dur", "midi"} <= set(n) for n in pn):
            fail(f"{bid}: parts[].notes entries need offset, dur, midi")
        elif any(not (20 <= n["midi"] <= 108) for n in pn):
            fail(f"{bid}: midi values out of range")
        print(f"     {bid:<14} pages={pages:<2} timemap={ons}")
    for bwv, w in WORKS.items():
        got = seen.get(bwv, set())
        if len(got) < w[3]:
            (warn if allow_partial else fail)(
                f"BWV {bwv}: {len(got)} movements bundled, expected >= {w[3]}")
    if allow_partial and warns:
        print("     PARTIAL SET: coverage warnings above are expected until "
              "KernScores is reachable; see docs/solo/INVENTORY.md")
    if len(idx) and not fails:
        ok(f"{len(idx)} solo bundles valid")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--phase", type=int, default=1)
    ap.add_argument("--allow-partial", action="store_true")
    a = ap.parse_args()
    print(f"== check_solo.py phase>={a.phase}")
    check_untouchables()
    check_inventory()
    if a.phase >= 1:
        check_bundles(a.allow_partial)
    print(f"== {'PASS' if not fails else 'FAIL'}  ({len(fails)} failures, {len(warns)} warnings)")
    sys.exit(0 if not fails else 1)


if __name__ == "__main__":
    main()
