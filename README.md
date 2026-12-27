# CHRONOS

**Walk down San Francisco's Market Street as it stood just before the earthquake of 18 April 1906.**

[![A labelled view of the walk-through: Market Street with cable cars and the Call Building](results/walk_street.jpg)](https://github.com/AbhaySankar15/chronos/releases/latest/download/market_street_1906.mp4)

*Click the picture for a ten-second film. Colours show how each part is known; the people and traffic are invented.*

The street is rebuilt from a film shot from a cable car in April 1906, a fire-insurance map corrected to 1905, photographs and city directories. Every part records where it came from and how sure it is.

## Walk it yourself

You need a computer with a keyboard and mouse, Chrome and Python 3. It has only been tested in Chrome on a Mac with an M3 chip, where it runs at about 30 frames a second in the slowest spot.

1. Download `market-street-1906.zip` from the [latest release](https://github.com/AbhaySankar15/chronos/releases/latest) and unzip it.
2. In a terminal, go to that folder and run `python3 start.py` (on Windows, `py start.py`).

| Key | What it does |
|---|---|
| W A S D and mouse | Walk and look. Hold Shift to go faster |
| E | Colour everything by how it is known. Point at something to read why |
| P | Take the people and traffic away, or bring them back |
| C | Stand where the old camera stood and fade between 1906 and the model |

## What is real and what is guessed

| | |
|---|---|
| Measured | Positions and sizes of buildings, most windows and cornices, tracks, kerbs and lamps |
| Researched | Shop names, stone types, awnings, side walls |
| Guessed | Most colours, doors, shop windows, blinds, the backs of buildings, and the plain buildings beyond the mapped ones |
| Invented | The people and vehicles. Their dress follows photographs and film, but nobody is a real person |

Thirty-six fronts are modelled from Grant Avenue to the Crocker Building. There are no interiors. Placement was tested against film frames that were not used to build the model: 12 of the 16 fronts that could be tested match best in the right place, where luck would give about 3. Only one of the 16 newest fronts could be tested this way.

![Film and photographs beside the walk-through](results/walk_compare.jpg)

## How it works, briefly

1. Software follows thousands of points through the 1906 film and works out where the camera was in each frame.
2. The film alone cannot say how big anything is. The insurance map supplies the scale.
3. Windows, floors and cornices are measured from the film and from photographs, then built as geometry.
4. Every part carries an evidence level and its sources, which the E key shows.

`docs/METHOD.md` explains this in plain language. `docs/RESULTS.md` has the findings, including the failures and the places where sources disagree.

![Blocks from the 1905 map drawn on 1906 film frames through the recovered cameras](results/overlay.jpg)

*Outlines come from the map, cameras from the film. Green: film and map agree on position and height. Blue: height known from one source. Orange: height estimated from the number of floors.*

## Build it from the sources

Needs Python 3.12 and [uv](https://docs.astral.sh/uv/).

    uv venv --python 3.12
    uv pip install -e ".[dev]"
    .venv/bin/chronos scene      # downloads about 50 MB of textures and models, then builds: about two minutes
    .venv/bin/chronos walk       # opens in your browser

That uses the measurements stored here. To repeat the measuring as well, starting from the film:

    .venv/bin/chronos acquire --all              # about 3.4 GB of films, photographs and maps, checked against checksums
    .venv/bin/chronos frames && .venv/bin/chronos frames --scan prelinger
    .venv/bin/chronos sfm && .venv/bin/chronos sfm --scan prelinger
    .venv/bin/chronos model                      # calibrate, validate, export
    .venv/bin/chronos scene                      # now with the film comparisons under C
    .venv/bin/python -m pytest

Other results to look at: `results/viewer.html` (the first block model with the camera's route), `results/third_market_1906.glb` and `results/third_market_1906.provenance.json` (every claim with its source).

## Corrections welcome

If you know this street, or have a photograph taken before April 1906, please open an issue. Most wanted: the Phelan Building after 1890, and the Chronicle Building in early 1906.

## Sources and licences

The code is under the MIT licence. Source material keeps its own terms.

Film: Library of Congress, public domain; second scan from Prelinger Archives, through the Internet Archive. The 1905 Sanborn atlas belongs to the San Francisco Public Library and was scanned by the David Rumsey Map Collection; its images are not redistributed here. Photographs: Library of Congress, National Archives and books out of copyright. One photograph used for measuring (T. E. Hecht, 1905, San Francisco Public Library) is not included, because the library asks for permission. Modern footprints: © OpenStreetMap contributors, ODbL. Elevations: US Geological Survey. Textures and sky: Poly Haven, CC0. Body shapes: MakeHuman, CC0. Browser drawing: three.js, MIT. Details are in `docs/DATA.md`.

Built with [Claude Code](https://claude.com/claude-code).
