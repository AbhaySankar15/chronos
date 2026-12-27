# Results: Market Street at Third, April 1906

All work was done on 26 December 2026 on an Apple M3 (16 GB), CPU only. Numbers come from the JSON files in `results/`.

## Answer in brief

**Yes, with a condition.** One silent film shot from a moving cable car contains enough to recover the camera's path and the shape of the street, but **not its own scale or focal length**. A 1905 insurance map and a few surviving lots supply both. The combined model then predicts facts it was not given: where the next building stands, to about 1 m, and roof heights, to within 4-10%. A second scan, made from another print of the film, gives the same answers.

## Checks on facts kept out of the fit

| Check | First scan | Second scan | Independent value |
|---|---|---|---|
| Focal length (px, at first-scan size) | 3195 ± 120 | 3178 ± 117 | 3043 ± 134, from the Ferry Building tower |
| Crocker Building wall, along the street | 129.3 m | 130.2 m | 129-131 m, 1905 map |
| Direction of the Hearst corner wall (slope) | -0.20 | -0.58 | -0.64, surviving lot |
| Direction of the Chronicle's Kearny St. wall | -0.92 | -1.27 | -1.24, surviving lot |

| Roof height (ft) | Automatic, first scan | Automatic, second scan | Hand-picked | Printed 1905 |
|---|---|---|---|---|
| Palace Hotel | 130 ± 12 | 132 ± 9 | 115 ± 5 | 120 |
| Crocker Building | 155 ± 12 | 156 ± 11 | 154 ± 7 | 150 |
| Chronicle Building | 136 ± 7 (upper limit) | 145 ± 8 | 125 ± 6 | 131 |
| Hearst Building | above the picture | too few frames | 112 ± 4 | 108 |

Uncertainties are one standard deviation. The Chronicle's upper limit means a taller building may show above it.

![Validation, first scan](../results/validation.png)
![Automatic skyline heights, first scan](../results/skyline_heights.png)

**How far to trust this**

- The automatic heights use no hand-picked pixels, and detection settings were fixed before any height was seen. The hand-picked ones were made by an investigator who had already seen the printed heights. They look better, but they are weaker evidence.
- The Palace hand pick turned out to sit below the true skyline, so its close match was partly luck.
- **Every automatic height is too high**, by 3-10%. See E7 for the likely reason.
- The Crocker position helped choose between two map readings (E3), so it is not a fully blind check either.
- The two scans come from one negative. Their agreement tests the method, not the history.

## Experiments

**E0. Copied frames.** Both scans repeat every third frame, leaving 16 real frames per second. A fixed similarity limit found the copies in the first scan but missed nearly all of them in the second, so the limit is now found from each film.

**E1. Standard structure from motion failed.** With focal length free and near-default settings, COLMAP registered 13 of 85 frames without a mask and 2 with one. A first pass gave 7 and 18. The failures had *lower* reprojection error than every success, so a low error alone proves nothing.

**E2. This film cannot reveal its own focal length.** Held anywhere from 1700 to 4600 px, all 85 frames register with an error of 0.95-0.97 px. Depth divided by focal length stays constant to about 1%: a wrong value just stretches the street lengthwise.

**E3. Calibration from the map.** Two camera-facing walls on surviving lots give focal length and position. Two input errors were found and fixed on the way:
- The Crocker wall was read as 125 m from a low-resolution preview, then "corrected" to 112 m using a modern plaza that does not match the 1906 block. The 1905 scale bar gives 129-131 m. It was removed from the fit and became a check.
- The Chronicle's corner was first taken as the nearest point of its outline (35.2 m) instead of its Market Street corner (45.9 m).

**E4. A false solution that looks convincing.** Some runs register every frame with low error while the camera faces 50-85 degrees away from its direction of travel, which is impossible for a camera fixed to a cable car. Repeating three approaches with five random seeds each, at 3200 and 4600 px:

| Approach | Correct at 3200 px | Correct at 4600 px |
|---|---|---|
| Solver picks its own starting pair | 0 of 5 | 0 of 5 |
| Starting pair with a long baseline | 5 of 5 | 5 of 5 |
| Global solver | 5 of 5 | 5 of 5 |

All 30 runs registered all 85 frames. The false ones had errors of 1.25-1.31 px against about 0.96 for the true one: a visible difference only if the true one is already known. The failure is not certain, because the default approach gave the true solution in single runs at 1700, 2200, 2700 and 3800 px, and in one of two earlier runs at 3200. All 30 runs share one set of features, so other footage may behave differently.

A long-baseline starting pair or the global solver (GLOMAP) avoids the problem here. `facing_travel` rejects it automatically either way.

**E5. Preprocessing made little difference.** On the same 85 frames at 3130 px:

| Variant | Points | Error (px) | Frames per point |
|---|---|---|---|
| Road masked | 7377 | 0.954 | 12.1 |
| No mask | 11564 | 0.941 | 9.1 |
| Road masked, contrast enhanced | 6125 | 0.991 | 12.0 |
| Road masked, global solver | 4073 | 1.018 | 16.6 |

All place the Hearst wall at the same depth to 0.5%. The mask is kept because it removes traffic from the point cloud. Contrast enhancement did not help.

**E6. Camera path.** 196 of 196 frames, 14,938 points, 1.02 px error. The path is 194 ± 7 m long, straight to 5.5 cm RMS though nothing forced it to be, and 2.0 m right of the street's centre. Fifteen other solutions agree with it to 0.3 m along the street and 1.5 cm sideways. The real uncertainty is larger and comes from focal length: 10 m at the start of the ride, falling to 2 m near Third Street.

![Camera path](../results/trajectory.png)

**E7. Automatic roof heights.** The edge of the sky is detected in every frame and turned into a height above the street. Findings:
- **Heights read 3-10% high.** A roofline standing out over the street looks too far away and too tall by the same ratio. For the Palace Hotel, its far roof edge appears about 10% too distant. Dividing the height by that ratio gives 120.4 ft on one scan and 119.7 ft on the other, against 120 printed. It implies an overhang of about 1.6 m. Photograph 55310, taken from the other direction, shows a deep cornice and stacked bay windows there. **This explanation was found after seeing the misfit.** It uses no printed height, but the implied overhang drifts from 1.7 m to 1.2 m along the ride, and gables above the cornice may also contribute. It needs testing on another building.
- **The Monadnock Building had reached about 135 ft.** Both scans show a roofline at that height on its lot. The 1905 map says only "being built".
- Low buildings beside tall ones cannot be measured this way. The first version of the rule for this was wrong and passed a 28 ft shop as 155 ft. It now allows for distance.

**E8. Second scan.** The Prelinger scan is sharper and shows the film edge. Run through the same steps with only its frame range, picture scale and picture edge changed, it registered 194 of 194 frames. Its error is 0.86 px at the first scan's size, against 1.02. The two place the camera within 1.5 m of each other at every moment. It recovers wall directions that the first scan does not.

## What is reconstructed and what is inferred

| Level | Blocks | Meaning here |
|---|---|---|
| Corroborated | 4: Hearst, Palace, Chronicle, Crocker | Film and map agree on position and height |
| Observed | 10 | Height from one source: the 1905 map for nine, the film for the Monadnock |
| Inferred | 6 | Height estimated as floors x 13.1 ± 2.9 ft |
| Unknown | Backs and roof shapes of every building | Never visible in the film |

A block's level is that of its weaker claim, considering position and height. Nothing in the model is hypothetical filler.

## Limits

- **Only two walls set the focal length.** The tower check supports the result but gives a value 5% lower, within the errors.
- **"Position agrees" is partly built in.** The two building lines were found from the film and scaled to the known width, so agreement shows alignment, not independent scale.
- **Six small lots between the Chronicle and Crocker** have weak film support (3 to 49 points) and rest on the map.
- Modern street levels are assumed close to 1906. Lens distortion is assumed zero, and the cable track standard gauge.
- The sprocket holes visible in the second scan were not masked.
- Some points belong to vehicles and people.
- **No dense surfaces.** The median viewing angle is under 2 degrees, and dense stereo here needs CUDA. The blocks are plain volumes from the map.
- Pre-1906 photographs have only been used for the one visual check above.

# Walk-through: Call Building and street (first stage)

![Film and photographs beside the walk-through](../results/walk_compare.jpg)

## Measuring the Call Building from two photographs

Two 1900 photographs, taken from different directions, were solved together from the building's 75 ft width alone. The other printed sizes were held back as checks.

| | Photographs | 1905 map |
|---|---|---|
| Depth | 72.2 ± 3.2 ft | 70 ft |
| Main cornice | 197 and 199 ft | 195 ft |
| Top of the lantern | 317 and 323 ft | 315 ft |

Heights average 1.5% too high, so the model multiplies them by 0.985. The printed heights therefore set the final scale and stop being an independent check.

## Checked against film frames that were not measured from

`film_check.py` slides each browser picture over its film frame to find the best match. 14 frames, 77 to 157 m from the entrance:

- 11 gave a clear match, 2 were ambiguous (the two farthest), and in 1 the entrance is out of the picture.
- The film puts the entrance **0.55 m further back from the street's centre and 0.11 m higher** than the model (medians). The sideways error is steady at 0.50-0.62 m, so it is a real offset, most likely in the street's assumed width or the depth of the entrance. It has not been corrected.
- This tests the entrance only. The film never shows the upper floors.
- One other frame, 6560, was looked at while shaping the entrance cornice, pedestals and poles. It is not among the 14.

## Corrections

- **The first model made the Call Building 24.3 m wide.** That was the modern building, re-clad in 1938. The 1905 map and the photographs give 75 ft (22.9 m). The older block model and viewer still show the wrong width.
- **Its position along the street is uncertain by about 1.4 m.** The surviving corner and the printed width of Third Street disagree by that much.
- A tall pole on the corner in 1900 had gone by 1906; the film shows a short one.
- Smoothing the street's slope too hard first put the entrance 0.8 m too low. The film comparison exposed it.

## Date and time

Five people's shadows put the sun at a bearing of 243-253 degrees. If the film was shot on 14 April 1906, that is about 3:10 pm, give or take 20 minutes. One tram shadow gave 229 degrees and was left out.

## Real, researched and guessed

| | What |
|---|---|
| Measured in two or more sources | Overall shape, floors, window sizes and spacing, cornices, dome outline, entrance |
| Measured in one source | Third Street arches and floors 1-4, "CALL" lettering, tracks, kerbs, paving layout, lamp, clock and pole positions |
| Worked out | Stone colour, pattern of the carving, rear wall, paving colour, lantern and clock-case design, tracks turning into Third |
| Guessed | Doors, shop fronts, how far each blind is drawn |

No source found names the Call Building's stone. Its colour is set to the pale sandstone documented on the Mutual Bank opposite.

## Browser checks

In Chrome on the M3: 24,000 steps of random walking never entered a wall or left the ground. The slowest typical frame took 22 ms (about 45 a second) at 2268 x 1290.
