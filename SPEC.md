# Chorale Analysis Game — Handoff Spec

Project: a mobile game presenting Bach chorales (Riemenschneider 371) one
phrase at a time; the puzzle is Roman-numeral functional analysis entered
below the staff. This document is the canonical handoff from the prototyping
session (2026-07-04) to Claude Code development. It is primarily a **pitfall
ledger**: everything in "Hard-won facts" was discovered by hitting the
failure, and re-discovering any of them will cost a session.

## Current state (all verified by running code)

The prototype (`app/chorale_analysis.html`, built from `app/ui_template.html`)
is a self-contained HTML file for Riemenschneider 1 / BWV 269. It renders the
full chorale as one horizontal-scrolling system with 60 answer slots aligned
under chord onsets, a progressive token-builder palette (numeral, quality,
figures, /x secondary, key change) rendering proper stacked theory typography,
press-and-hold drone of Bach's actual voicing per slot (WebAudio), two-attempt
grading with reveal, and a tight/med/wide spacing switcher. Medium spacing is
the locked default. Slot alignment is confirmed correct on desktop and phone.

The pipeline (`pipeline/build_chorale.py`) is parametrized by Riemenschneider
number and reproduces the session's verified output exactly (asserted). It
emits three SVGs plus `game_data.json` containing answer events, per-level
notehead element ids, and per-part note data (offset/duration/MIDI/fermata)
ready for playback. 59/60 events pitch-verify for chorale 1; the one flag is
an incomplete V7 (omitted fifth), i.e. a true musical subtlety, not a bug.

## Data sources

Scores: music21's bundled corpus contains all 371 Riemenschneider chorales
(`corpus.chorales.Iterator`, `numberingSystem='riemenschneider'`).
Answer key: When in Rome meta-corpus (github.com/MarkGotham/When-in-Rome),
directory `Corpus/Early_Choral/Bach,_Johann_Sebastian/Chorales/NNN/`, one
RomanText `analysis.txt` per chorale for all 371, plus a second independent
analysis (`analysis_BCMH.txt`) for 100 of them, plus inline variant readings
(`mNNvar1` lines) and phrase marks (`||`). music21 parses RomanText natively.
License: CC BY-SA 4.0 — fine for a free app with attribution; revisit if
monetizing. Clone sparsely (see script docstring); the full repo is large.

## Hard-won facts — do not relearn these

1. **Verovio's timemap expands repeats.** qstamps after a repeat barline
   desynchronize from music21 offsets AND collide with second-pass qstamps of
   earlier material, silently mapping onsets to wrong elements. Strip all
   `bar.Repeat` barlines from the score before export. `load_score()` does
   this; never remove it.

2. **A Verovio note `<g>`'s bounding box includes its lyric verse and melisma
   extender line.** Centering anything on the note group's bbox drifts right
   by up to a full beat under long extenders. Only ever measure the
   `<g class="notehead">` subgroup.

3. **The notehead `<use>` `translate(x,…)` is the glyph ORIGIN (left edge),
   in viewBox units, nested under a page-margin transform.** Server-side
   coordinate math from it will be wrong on screen. The shipped design:
   server picks WHICH element (leftmost voice per onset, via these origins,
   relative comparison only); the browser measures WHERE
   (`getBoundingClientRect()` of the `.notehead`, center-x). Element ids
   regenerate on every render — never reuse ids across renders or levels.

4. **`spacingLinear` hard-caps at 1.0** and out-of-range values silently fall
   back to the 0.25 default (warning on stderr only). The nonlinear exponent
   dominates perceived width. Locked medium = (0.40, 0.58) ≈ 7.6k px for a
   21-measure chorale.

5. **Verification invariant worth keeping in CI:** for every spacing level,
   slot x-positions must be strictly increasing in event order. This test
   catches every alignment failure mode encountered so far.

6. **~15 When-in-Rome analyses are in a different key than the music21
   score** (edition transposition; e.g. riem 17 score f#, analysis e).
   Figures are key-relative and stay valid; the pipeline detects the
   semitone shift maximizing pitch verification and transposes the analysis
   keys (`transposition` field in game_data.json). Discovered 2026-07-04
   during Milestone 1.

7. **Some analyses mark a harmony on a beat where no voice attacks** (held
   or tied chords, or edition rhythm differences) — no attack means no
   notehead to hang a slot on. The pipeline drops such events but retains
   them in `droppedEvents` (Milestone 3 alternatives seed data). If >20% of
   events are unmatched, the build fails loudly: that means a systematic
   analysis/score desync, not a droppable edge case.

8. **An analysis and its score may count bars differently.** Sixteen
   chorales (11, 43, 46, 55, 107, 121, 170, 179, 184, 261, 272, 279, 327,
   333, 344, 368) looked as if the analysis followed another harmonization
   and were left out of v1. It does not: with a constant shift in time they
   fit 84-98%, and moved by one beat from there they fall to 5-50%. The
   scores write repeats out, have an orchestra between the phrases, or are
   the wrong file for the number. `pipeline/build_repaired.py` mends each and
   says how (2026-12-24). All 371 are in. When a new pair does not match, try
   shifts bar by bar before blaming the harmony.

9. **iOS WebAudio needs two separate unlocks** (found on-device 2026-07-04,
   Safari- and Chrome-saved PWAs). (a) The AudioContext must be created and
   resumed SYNCHRONOUSLY inside a user-gesture handler — resuming it in the
   drone's 300 ms hold-timer callback leaves Safari-PWA audio permanently
   silent. (b) WebAudio runs in iOS's "ambient" audio session, which the
   ring/silent switch mutes; Bluetooth routing bypasses the switch, which is
   why audio "worked only with Bluetooth" in the Chrome PWA. A looping
   silent <audio> element promotes the session to "playback", which ignores
   the switch. Both are handled by `unlockAudio()` in the template
   (document-level capture pointerdown); never move context resume back
   into a timer.

10. **Expansion labels and `expandRepeats()` are two different repeat
   mechanisms — do not confuse them.** The chorale pipeline's hazard is
   music21's `expandRepeats()` (pitfall 1: never call it; strip
   `bar.Repeat` instead). The solo pipeline never touches music21, but
   Verovio's own ExpansionMap auto-expands repeats when a kern declares
   `*>[A,A,B,B]` without a `*>norep[A,B]` fallback label: every notated
   note is replayed a second time under synthetic `-rend2` ids in the
   timemap and SVG (measured: bwv1011-04, 108 written notes → 216
   note-ons). `check_solo.py` fails any bundle whose timemap contains
   `rend` ids; the fix is a `*>norep[A,B]` canon edit to the kern (done
   for the bwv1011-03/04 scordatura pair, see docs/solo/INVENTORY.md).
   Verovio's `ExpansionMap::Expand: Element referenced in @plist not
   found: label-X` and "expansion cannot be generated" warnings are
   harmless — ignore them (HANDOFF says so explicitly).

11. **Verovio qstamps are not music21 offsets.** They drift by up to a
   bar wherever there is a pickup or partial measure (measured:
   partita1-2 ends at qstamp 99.25 vs music21 95.25). Never mix the two
   timelines: chorale playback timing comes from `parts[].notes`
   (music21 offsets of the same stripped score the SVGs come from);
   solo playback timing comes ONLY from `tk.renderToTimemap()` — start =
   the entry qstamp whose `on` holds the id, end = the qstamp where it
   appears in `off`. That is also why the solo build derives
   `parts[].notes` from that same toolkit timemap (one timeline; the
   gate asserts parts == timemap exactly). Related order-dependency
   (found in P2, Verovio 6.2.x): `getMIDIValuesForElement(id)` returns
   `{}` until `renderToTimemap()` has run — call the timemap first.

12. **Humdrum kern `!!!` header metadata is unreliable for identity.**
   Work titles, keys and movement names are inconsistent across the
   KernScores solo set, and a `!!!SCA:` bibliographic record even
   contains a stray `(` ("Bach-Werke-Verzeichnis (Schmieder)") that
   trips naive text greps for slur marks. All identity — work, key,
   movement names/numbers (movementNo = file order) — comes from the
   build script's own tables (the WORKS table in check_solo.py, the
   HANDOFF movement table), and the MEI `<title>` is rewritten from
   them; never parse kern headers for identity.

13. **Verovio 6.2's `redoLayout()` ignores new spacing options.** It lays
   the score out again with the spacing it was loaded with, so the spacing
   slider snapped back on release. 6.5 applies them (ids stay the same). The
   app now runs 6.5.0; the pipeline stays on pip 6.2.1, and both read every
   bundle alike (checked 2026-12-22: each chord of all 355 chorales finds its
   note, in order, at four spacings; timemaps of all 28 solo movements equal
   the stored parts).

14. **Blanks need about 37 px and often do not have it**: half the gaps
   between chords are narrower at medium spacing, nine in ten at tight.
   `BlankRows` in the engine drops crowded blanks to lower rows without
   overlaps or crossed lines. Only where notes are under about 10 px apart
   can it fail.

15. **Verovio's timemap strikes every note of a tie.** Each tied note has
   its own `on`. `Performance.Of` joins them: the first sounds to the end of
   the last, the others are only highlighted. `check_solo.py` leaves the
   others out too when it counts the notes against the kern.

16. **`env(safe-area-inset-*)` is zero without `viewport-fit=cover`** in the
   viewport meta tag, so padding for the iPhone's round corners did nothing.

17. **The browser build has no Unicode tables**, so `Normalize` leaves
   accents alone there although it works in unit tests.


## Milestone 1 — full corpus build

Loop `build_chorale.py` over 1..371 and emit a verification report (per
chorale: event count, % pitch-verified, phrase count, alignment success).
Expect a failure tail, not a clean sweep: known hazards are analysis/score
measure-numbering disagreements in When in Rome, occasional non-SATB textures,
and time-signature variety. Magnitude of the tail is unknown — do not assume;
measure, then triage into (a) pipeline fixes, (b) upstream data issues to
patch locally, (c) chorales to exclude from v1. Also parse and retain the
`mNNvarN` variant readings and the 100 BCMH second analyses: they are the
seed data for grading alternatives.

## Milestone 2 — full-piece playback

All required data already ships in `game_data.json` (`parts[].notes`).
Standard WebAudio lookahead scheduler: a ~25 ms tick schedules notes falling
within the next ~100 ms window at `AudioContext` time; tempo is a
quarter-note-duration multiplier read live so the slider takes effect
mid-playback. Reuse the drone's voice (triangle + octave sine through a
lowpass) per scheduled note with a short envelope. Start/stop, tempo 40–120
qpm. The slot x-mapping doubles as a playhead: interpolate cursor x between
adjacent onset positions by playback time. Optional: multiply fermata note
durations ~1.7x.

## Milestone 3 — grading equivalence engine

Current grading is exact-match after normalization (see `parseFig` /
`sameRN` in the template; the figure regex is verified against all 60
figures of chorale 1 — re-verify against the full corpus vocabulary in
Milestone 1). Needed equivalences, roughly in priority order: V ≈ V7 when
the seventh enters mid-span; tonicization vs. modulation boundary tolerance
(accept either the secondary-function reading or the key-change reading);
variant readings and BCMH disagreements as accepted alternatives; enharmonic
and figure shorthand normalization. Where the two human corpora disagree is
machine-readable evidence of legitimate ambiguity — use it.

## Milestone 4 — mobile shell ("conveyor mode")

Design decision already taken in principle: on mobile, the app owns scrolling
and slot advancement; entry happens in a fixed thumb zone; the drone moves to
a dedicated hold button beside Enter; slots become display-only (which also
dissolves tap-target size constraints). Keep free-navigation mode for review.
Replace pre-rendered SVGs with client-side Verovio (WASM) — this converts the
discrete spacing levels into a true continuous slider and shrinks the payload
by ~500 KB per chorale. Target stack per prior projects: PWA, offline-first;
the whole corpus as JSON should be a few MB.

## Status (2026-12-22): the app is on the Pats stack

`index.html` was ported to C# and Blazor; README.md has the layout. What the
sections below say of `index.html`, `vendor/`, `sw.js` and the smoke test
describes the app before that. Behaviour, saved progress and storage keys are
the same, and playback was compared with the old code note for note over the
whole corpus. `Figure` in the engine is now the one that MUST match
`canon_fig()`. Changes: the spacing slider works, crowded blanks go to lower
rows, taps go to the nearest blank, and the staff shrinks on short screens so
that the blanks show.

## Status (2026-07-04, Claude Code session)

Milestones 1-3 are built; see git history for details.

- **M1**: `pipeline/build_corpus.py` builds 1..371 in parallel with the
  alignment invariant as a check; 368 build, 355 pass triage (>=60%
  pitch-verified), 16 excluded (reports/milestone1.md). Transposed-edition
  and no-attack-event hazards are auto-handled in build_chorale.py.
- **M2**: playback lives in index.html exactly per the design above
  (25 ms tick / 120 ms horizon, live tempo re-anchor, fermata x1.7,
  playhead via slot-x interpolation). iOS unlock: see pitfall 9.
- **M3**: build_chorale.py emits per-event `accepts`
  ([{f: canonical figure, k: null|''|key}]) from: V<->V7 by sounding
  evidence, tonicization<->modulation boundary readings both directions,
  N/aug6 spellings, mNNvarN variant lines (mini-parser: RomanText beats
  can be fractional like b11/3, and raw lines spell ø as "/o"), and the
  BCMH second analyses. The client (index.html) canonicalizes entries the
  same way (canonFig MUST stay byte-identical to canon_fig; there is a
  vocabulary cross-check in the session test scripts) and matches against
  accepts. Palette gained b/#, Δ(maj), N, It6/Ger6/5/Fr4/3 and a dynamic
  per-chorale key row.
- The app is a fetch-based loader at /index.html with a chorale picker.
  Bundles are decompressed client-side with DecompressionStream.
- **M4**: client-side Verovio (vendor/verovio-toolkit-wasm.js, npm 6.2.0
  UMD ~6.7 MB / 2.2 MB gz, wasm embedded; server pipeline pins pip 6.2.1 —
  keep the versions in lockstep when upgrading either). Bundles now carry
  MusicXML instead of SVGs: whole corpus 2.3 MB. The app reimplements the
  server slot-pick (leftmost notehead origin per timemap onset from the
  raw SVG string, then DOM-measured .notehead center — pitfalls 2/3 still
  apply) with a runtime strictly-increasing warning; verified in node with
  the real toolkit across all 355 bundles x 3 spacings. NOTE: the JS
  toolkit's renderToTimemap() returns an array, NOT a JSON string like the
  Python binding. The three spacing levels became a continuous slider
  (piecewise-linear through the tight/med/wide anchors). Conveyor mode
  (default when pointer:coarse): app owns scrolling and advancement, slots
  display-only, dedicated hold-to-hear button beside Enter, auto-advance
  after reveal; browse mode keeps free navigation. PWA: manifest +
  offline-first service worker (shell precached network-first; bundles
  cache-first as visited).
- **Solo library (2026-11-02; spec in docs/solo/HANDOFF.md)**: a
  listen-and-read library of the violin Sonatas & Partitas and cello
  Suites — engraved score, playback with a moving highlight, no analysis
  game (`events` is always `[]`; the analysis UI is hidden). Violin
  complete since 2026-12-23, cello since 2026-12-24 (docs/solo/INVENTORY.md). `pipeline/build_solo.py` builds
  `solo/<id>.json.gz` with MEI straight from the pinned Python Verovio's
  Humdrum import — music21 is NOT used for solo (its kern→MusicXML route
  drops slurs and truncates at mid-file spine splits); `parts[].notes`
  are derived from the same toolkit's timemap so score and playback share
  one timeline (pitfalls 10–12). The app gains a listen mode: `s:<id>`
  picker entries render the MEI with page layout, play from
  `tk.renderToTimemap()` only, highlight sounding notes, tap-to-start.
  Gated by `pipeline/check_solo.py` (independent kern tokenizer, MEI slur
  check, repeat-expansion ban); chorale behaviour is pinned byte-identical
  by docs/solo/chorales.sha256. Offline: `solo/index.json` precached,
  `solo/*.json.gz` cache-first in sw.js.
- **Contents drawer, ties, safe area (2026-12-23)**: the title opens a
  drawer (`Contents.razor`) in place of the select; each chorale's rule is
  its score, green for named and red for given away. See pitfalls 15–17.

## Manifest

    pipeline/build_chorale.py   per-chorale build: SVGs + game_data (accepts,
                                transposition, droppedEvents)
    pipeline/build_corpus.py    Milestone 1 runner: parallel build, invariant
                                checks, report.json/md, alternatives.json
    pipeline/build_site.py      package chorales/NNN.json.gz + index.json
    src/, tests/, stack/        the app (see README.md)
    chorales/                   published bundles + manifest (committed)
    reports/milestone1.md       verification report + triage
    data/game_data.json         riem 1 prototype-session reference output
    data/analysis_001.txt       reference copy of the When-in-Rome source
