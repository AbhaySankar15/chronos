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
