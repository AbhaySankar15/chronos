# CHRONOS: context for future sessions

Mission: reconstruct lost historical places from surviving evidence, and always say what is known, how, and how well. First site: Market Street at Third, San Francisco, days before the 18 April 1906 earthquake. Long-term goal: a navigable 3D environment and a reusable engine.

## Rules

1. Never present inferred or invented geometry as observed. Every building attribute carries a `Claim` (`src/chronos/evidence.py`).
2. Two copies of one source are not corroboration. Conflicts are reported, never averaged.
3. Record failures and corrections in `docs/RESULTS.md`, not only successes.
4. No generative restoration, colourised or interpolated footage as evidence.
5. Raw data is read-only. New evidence needs a catalog entry and a checksum.
6. Ask the owner before pushing to GitHub or spending money.

## Commands

    uv venv --python 3.12 && uv pip install -e ".[dev]"
    .venv/bin/chronos acquire     # download and verify evidence
    .venv/bin/chronos frames      # unique film frames
    .venv/bin/chronos sfm         # cameras and points, about 3 min on an M3
    .venv/bin/chronos model       # calibrate, validate, export, viewer
    .venv/bin/chronos scene       # build the walk-through, about two minutes; works without the raw data
    .venv/bin/chronos walk        # open it in a browser
    node scripts/scene/browser.mjs walk              # collision, key and speed checks in a private Chrome
    node scripts/scene/browser.mjs shots eye_corner  # picture of a view, in build/renders/
    .venv/bin/chronos bundle      # the zip for a GitHub release, in build/release/
    node scripts/scene/browser.mjs video 0-299 && .venv/bin/python scripts/scene/video_labels.py   # the ten-second film; split the range over three processes to save time
    .venv/bin/python scripts/scene/film_fronts.py    # fronts against unused film frames (render them first, see the file)
    .venv/bin/python -m pytest && .venv/bin/python -m ruff check src scripts tests

## Layout

- `src/chronos/`: `acquire`, `film` (frames), `sfm`, `metric` (street coordinates), `georef` (fits), `calibrate` (metres from map and film), `skyline` (roof heights), `evidence` (confidence), `cli`
- `scripts/`: model steps run by `chronos model`, plus `experiments`, `compare_scans`, `summarise`, `modern_survey`; they write `results/`
- `src/chronos/photo.py` (measure a building from photographs), `solid.py` (build geometry), `walk.py` (local server); `scripts/scene/` (generators, light, checks); `web/` (viewer)
- `data/measurements/facades/call.yaml` (Call Building), `fronts.yaml` (the other 35), `street.yaml`: measurements, each part with its evidence level
- `scripts/scene/`: `fronts.py` and `specials.py` (facade kit), `extras.py` (filler, distance, vehicles), `people.py` and `horses.py` (figures; writes `people.bin`), `photo_lots.py` (camera and fronts from a photograph and the lot widths), `film_fronts.py` (are the fronts in the right place?), `photo_1902.py` (camera of the 1902 photograph)
- `bundle.py` packs the download and leaves out pictures that may not be shared (`PRIVATE`); `video_page.js` and `video_labels.py` make the film, with label colours taken from the evidence levels
- `data/measurements/site.yaml`: all facts about this site and its two film scans
- `data/catalog/`, `data/measurements/`: tracked. `data/raw/`, `data/processed/`, `runs/`: ignored by git
- Coordinates: station = metres along Market from the Hearst corner towards the Ferry Building; offset = metres behind the building line

## Hard-won facts

- **pycolmap and torch abort if loaded in one process**, in either order. Keep them in separate processes.
- **The film cannot reveal its own focal length.** Error is flat from 1700 to 4600 px. Keep focal length fixed in SfM and calibrate it in `georef.py`.
- **All frames registered does not mean correct.** A false sideways solution also registers 100%. Check `facing_travel` > 0.98. Never let COLMAP pick its own starting pair on this film.
- **Thresholds tuned on one scan break on another** (copied frames, picture edge). Derive them from the data or put them in `site.yaml`.
- **Skyline heights read 3-10% high**, probably because cornices stand out from the wall. Do not "correct" them silently.
- **COLMAP defaults reject forward-moving starting pairs** (`init_max_forward_motion`).
- **Market Street is not level**: +0.65% up to Third, then down. Assuming level biases the tower check by about 14%.
- **Never measure across a street on a Sanborn sheet.**
- **The scene's axes differ from the film's:** x along the street, y to the north (left) side, 0 at the centre. South building line is y = -18.5.
- **Surfaces drawn inside out are invisible in the browser but look fine in Blender.** Run `scripts/scene/check_faces.py` after changing geometry; about 0.37% is normal (thin leaves); it fails only if one piece is much worse.
- **Use the 1905 map for lot sizes, not modern footprints.** The Call Building was 1.4 m too wide because of this.
- **The north building line is y = 19.2, not 18.5.** `fronts.yaml` is written for 18.5 and shifted when built.
- **A wall drawn too near looks shifted along the street**, more so with distance. Check the wall plane before blaming the map.
- **Any matching test needs a wrong-place control.** One without it passed 1 in 10 impossible matches.
- **Never check against a frame that was measured from.** They are listed in `data/measurements/frames_used.json`.
- **Old photographs carry old signs.** Check names in the 1905 directory (`directory-1905`).
- `web/crowd.js` moves people and vehicles; `P` hides them. `node scripts/scene/browser.mjs eval QUERY SCRIPT` runs a script in the page (see `window.chronos`).
- **`quad_facing` turns a surface towards the point you give it.** Give a point outside the building, or roofs come out inside out.
- **The Hecht photograph (`hecht-562`) must not go into `results/`**: the library asks for permission.
- **Test a clean copy before publishing.** The build once needed solved cameras and the library photograph, which GitHub does not have.
- Frame times vary with whatever else the Mac is doing. Compare with and without a change in the same minute.
- Add `&bare` to a `?shot` address to hide the invented people and vehicles, `&hide=ID` to hide a building.
- In `fronts.yaml`, use `of:` rather than `on:` (YAML reads `on` as true).
- macOS has no `timeout` command.

## State and next steps

See `docs/RESULTS.md` for findings, `docs/METHOD.md` for how it works and why, and `docs/ROADMAP.md` for priorities.
