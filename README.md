# CHRONOS

An evidence-grounded computational reconstruction of lost historical worlds.

The first investigation is Market Street at Third, San Francisco, filmed from a cable car days before the earthquake of 18 April 1906. CHRONOS recovers the camera's path and 3D points from that film, sets their scale with a fire-insurance map corrected to autumn 1905, and tests the result on facts that were not used to build it.

![Blocks from the 1905 map drawn on 1906 film frames through the recovered cameras](results/overlay.jpg)

*Outlines come from the map, cameras from the film. Green: film and map agree on position and height. Blue: height known from one source. Orange: height estimated from the number of floors.*

## Walk down the street

    .venv/bin/chronos scene      # build it once, about two minutes after downloads
    .venv/bin/chronos walk       # opens in your browser

![The walk-through at eye level](results/walk_views.jpg)

W A S D and the mouse to move. **E** colours everything by how it is known; **C** fades between the model and the 1906 film from the same spot. **P** hides the people and traffic. Thirty-six fronts are modelled from Grant Avenue to the Crocker Building, and many shops carry names from the 1905 directories.

![Film and photographs beside the walk-through](results/walk_compare.jpg)

## Look at the results

- `results/viewer.html`: open in a browser (needs internet for three.js). Ride the recovered route, or click a building to see its evidence.
- `results/third_market_1906.glb`: the block model, for Blender or any glTF viewer
- `results/third_market_1906.provenance.json`: every claim, its source and its confidence
- `results/third_market_sparse.ply`: 3D points recovered from the film
- `docs/RESULTS.md`: findings, failures and limits
- `docs/METHOD.md`: how it works, in plain language

## Reproduce it

Needs Python 3.12 and [uv](https://docs.astral.sh/uv/). Built on an Apple M3 with 16 GB of memory; no GPU is used.

    uv venv --python 3.12
    uv pip install -e ".[dev]"
    .venv/bin/chronos acquire
    .venv/bin/chronos frames
    .venv/bin/chronos sfm
    .venv/bin/chronos model
    .venv/bin/python -m pytest

## What this is not

It is not a photograph of 1906. Positions, sizes and most fronts are measured, but colours, doors, shop windows and the backs of buildings are guesses, marked as such in the evidence view. So are the plain buildings beyond the mapped ones. The people and vehicles are invented: their dress follows photographs, but no figure is a real person. There are no interiors. See `docs/ROADMAP.md`.

## Sources and licences

Film: Library of Congress, public domain; second scan by the Internet Archive for Prelinger Archives. Modern footprints: © OpenStreetMap contributors, ODbL. Elevations: US Geological Survey. The 1905 Sanborn atlas belongs to the San Francisco Public Library and was scanned by the David Rumsey Map Collection; its images are not redistributed here. Textures and sky: Poly Haven, CC0. Body shapes: MakeHuman, CC0. Browser drawing: three.js, MIT. Details are in `docs/DATA.md`. No licence has been chosen for this repository's own code yet.
