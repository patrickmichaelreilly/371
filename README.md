# 371 — Chorale Analysis Game

A mobile game presenting Bach chorales (Riemenschneider 371) one phrase at a
time; the puzzle is Roman-numeral functional analysis entered below the staff.

**Live:** https://371.pats.work

A static Blazor WebAssembly app on
[pats.stack](https://github.com/patrickmichaelreilly/pats.stack), with no backend.

Read `SPEC.md` first — it is the canonical spec and pitfall ledger.

There is also a **listen-and-read library** of Bach's solo works — the
violin Sonatas & Partitas (BWV 1001–1006) and the cello Suites
(BWV 1007–1012) — in the same app: tap the title to open the contents, then
Violin or Cello, to see the engraved score and play it back with a moving
highlight (no analysis game). Both sets are complete: 32 violin
movements and 42 for cello. Where each comes from is in
`docs/solo/INVENTORY.md`. Bundles are built by `pipeline/build_solo.py` and gated by `pipeline/check_solo.py`.

## Layout

| Folder | What it is |
| --- | --- |
| `src/Chorales.Engine` | Reading figures, grading, playback timing, and setting the blanks under the staff |
| `src/Chorales.Web` | The app. `wwwroot/js/score.js` engraves and handles touch, `player.js` makes the sound |
| `chorales/`, `solo/` | The packed music, written by the pipeline and copied into the app when it is built |
| `pipeline/`, `data/`, `reports/` | Python that builds and checks the music |
| `tests/` | xUnit tests of the engine and of every chorale; `smoke.py` drives the published app in a browser |
| `stack/` | The shared modules, a git submodule |

Clone with `--recurse-submodules`.

## Building the app

Needs the .NET 10 SDK.

```sh
dotnet test Chorales.slnx
dotnet run --project src/Chorales.Web
dotnet publish src/Chorales.Web -c Release -o publish    # static site in publish/wwwroot
python tests/smoke.py                                    # then this; see its first lines
```

## Building the music

```sh
python3 -m venv .venv
.venv/bin/pip install music21 verovio

git clone --filter=blob:none --sparse https://github.com/MarkGotham/When-in-Rome.git
cd When-in-Rome && git sparse-checkout set "Corpus/Early_Choral/Bach,_Johann_Sebastian/Chorales" && cd ..

# one chorale
.venv/bin/python pipeline/build_chorale.py 1 --wir When-in-Rome

# full corpus + verification report (Milestone 1)
PYTHONPATH=pipeline .venv/bin/python pipeline/build_corpus.py --jobs 8
# -> build/report.md, build/report.json, build/NNN/{game_data.json,alternatives.json,sys*.svg}

# package the site data (gzipped MusicXML+data bundles + picker manifest)
.venv/bin/python pipeline/build_site.py
# -> chorales/NNN.json.gz, chorales/index.json (committed; the app fetches them)
```

## Attribution

Sixteen chorales are built by `pipeline/build_repaired.py`, which mends scores laid out differently from their analyses. The score of
170 is from the [DCML chorales](https://github.com/DCMLab/bach_chorales) (Ulrich Kaiser), CC0.

Analyses from [When in Rome](https://github.com/MarkGotham/When-in-Rome)
(Gotham et al.), CC BY-SA 4.0. Chorale scores from the music21 corpus.
The cello Suites are from
[DCMLab/bach_solo](https://github.com/DCMLab/bach_solo) (Hentschel et al.),
CC BY-NC-SA 4.0, corrected in `pipeline/cello_kern.py`. The files made from
them, `solo/bwv1007-*` to `bwv1012-*` and `data/solo/*/cello/`, are under
that same licence: not for commercial use.
Violin Sonatas & Partitas: scores from
[KernScores](https://kern.humdrum.org) (Craig Sapp / CCARH), Humdrum
`**kern` format; 20 of the violin movements from the public domain scores
of the [Bach Violin Dataset](https://github.com/salu133445/bach-violin-dataset)
(Dong et al.), corrected in `pipeline/violin_kern.py`.
Engraved with [Verovio](https://www.verovio.org) 6.5.0 (LGPL-3.0), in
`src/Chorales.Web/wwwroot/js/verovio`, unmodified but for file names.
