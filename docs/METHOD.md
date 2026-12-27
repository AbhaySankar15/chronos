# How it works, and why it was built this way

## The idea in one paragraph

As the cable car moves, near things shift more in the picture than far things. If thousands of small details can be followed from frame to frame, those shifts reveal where the camera was and where each detail sits in space. This is called structure from motion. It gives the right shape at an unknown size, so a map is needed to turn it into metres.

## The steps

1. **Real frames only** (`film.py`). Both scans repeat every third frame so that old film plays at modern speed. Copies are found by looking for the empty gap between "almost unchanged" and "really moved" in each scan, not by a fixed limit. A fixed limit worked on one scan and failed on the other.
2. **Follow details** (`sfm.py`, COLMAP). The road is masked because nearly everything moving is there.
3. **Solve for cameras and points** with the focal length held fixed, starting from two frames far apart.
4. **Reject impossible answers.** A camera bolted to a cable car faces the way it travels. Any solution where it does not is thrown out, however small its error.
5. **Put it in metres** (`calibrate.py`). The known street width sets the scale across and upwards. Two walls on surviving lots set the scale along the street.
6. **Check it** on facts kept out of step 5.
7. **Read rooflines automatically** (`skyline.py`). In each frame, the edge of the sky is turned into a height above the street.
8. **Join film and map** (`build_model.py`), giving every fact its own confidence level and source.

## Decisions worth knowing

| Decision | Why |
|---|---|
| Keep focal length fixed, then calibrate it from the map | Driving straight ahead, a longer lens and a longer street look the same. The film fits both equally well |
| Two different scales, across and along | A wrong focal length stretches only the direction of travel, so heights and widths stay right even if it is off |
| Buildings are plain blocks from the map | The film shows only fronts, at a grazing angle. Detailed surfaces would be guesses that look like findings |
| Confidence per fact, not per building | A building's position may be confirmed twice while its height is an estimate |
| Disagreement is reported, not averaged | An average of two conflicting sources matches neither and hides the conflict |
| Two scans count as one source | They show the same negative. Agreement tests the method, not the history |
| Site facts live in `data/measurements/` | A second site should need new data files, not new code. Not yet proven: the scripts still assume a straight street |

## Repeating it

`README.md` has the commands. The model step was tested from a clean copy of the tracked files plus the solved cameras, and gave identical results. Solving again from the film changes focal length by about 5 px and heights by about 0.1 ft, because the solver uses random sampling.

    .venv/bin/python scripts/experiments.py             # every run in RESULTS.md, about 5 min
    .venv/bin/python scripts/experiments.py --repeat 5  # how often each solver fails
    .venv/bin/python scripts/summarise.py               # table and validation figure

The second scan needs a 2.6 GB download: `chronos acquire --all`, then `chronos frames --scan prelinger`, `chronos sfm --scan prelinger` and `scripts/compare_scans.py`.

Station and lot measurements were read by hand from the Sanborn sheets. The numbers and rules are in `data/measurements/buildings.yaml`; the reading itself is not automated.

## The walk-through

`chronos scene` builds it and `chronos walk` opens it. The steps:

1. **Measure from photographs** (`photo.py`). Click the building's corners at several ledges in two photographs. Knowing only its width from the map, solve for both cameras, the building's depth and the ledge heights together. Flattening each wall through its solved camera then lets windows and mouldings be read off like a drawing. Measurements live in `data/measurements/facades/`.
2. **Generate the building** (`solid.py`, `scripts/scene/call_building.py`). Walls are cut, mouldings swept and columns turned from those numbers. Every piece carries a part name, and every part has an evidence entry.
3. **Work out soft light** (`bake.py`). For each mesh corner, 192 rays ask how much sky and sunlit surroundings it sees. Direct sun is left to the browser, so shadows stay sharp up close. Large walls are split into 0.6 m tiles so light can vary across them.
4. **Walk** (`web/`). Collisions use the plan outlines, not the detailed mesh. `E` colours each part by how it is known; `C` stands at a recovered 1906 camera and fades between the model and the film.

Blender's engine (`bpy`, in `.venv-blender`) was used to preview renders from the historical cameras. It is optional: nothing in the final build needs it.
