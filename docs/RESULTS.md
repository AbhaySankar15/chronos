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

# Walk-through, first stage: Call Building and street

Written before the rest of the street was built. Later corrections are listed in the second stage below.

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

# Walk-through, second stage: the whole street

![Film and photographs beside the walk-through](../results/walk_compare.jpg)

All 20 mapped buildings now have fronts, nine in detail and eleven simpler. Twenty-two plain filler buildings, a distant street, three cable cars and a few wagons complete the view. The nineteen new buildings carry 114 evidence notes: 13 corroborated, 44 observed in one source, 29 inferred, 27 guessed and 1 unknown.

## Do the fronts stand where the film shows them?

`film_fronts.py` slides each front over film frames that were never used for measuring. As a control it repeats this with the film window moved 4 or 6 m aside, where a right answer is impossible.

- **13 of 15 fronts match best in the right place.** Luck would give about 3.
- The typical shift is **0.2 m sideways and 0.4 m vertically**, against 0.85 m and 1.1 m in the wrong places.
- Five narrow fronts could not be judged, as too few frames show them: 653-655 Market, and 620, 622, 624 and 626 Market.
- The frames are new but the film is not: many windows were measured from other frames of it. This checks the measuring and placing, not the history.

| Front | Frames | Sideways | Up | Beats all wrong places |
|---|---|---|---|---|
| Call Building | 8 | -0.1 m | -0.3 m | yes |
| Hearst | 12 | -0.2 m | +0.3 m | yes |
| Monadnock | 16 | +0.1 m | -0.7 m | yes |
| Palace Hotel | 16 | +0.6 m | +1.1 m | yes |
| Spreckels Annex | 6 | +0.0 m | -0.4 m | yes |
| 715-717 Market | 6 | -0.1 m | +0.6 m | yes |
| 742-754 Market | 6 | +1.0 m | -0.1 m | yes |
| S. N. Wood | 8 | +0.2 m | -0.1 m | yes |
| 714-726 Market | 9 | +0.3 m | +1.3 m | yes |
| Mutual Savings Bank | 10 | +0.0 m | -0.2 m | yes |
| 700-702 Market | 10 | +0.6 m | +0.2 m | **no** |
| Chronicle | 16 | -0.5 m | +0.3 m | yes |
| 634-640 Market | 13 | -0.3 m | -0.4 m | **no** |
| 628-634 Market | 15 | +1.1 m | +1.6 m | yes |
| Crocker | 16 | +0.0 m | +0.5 m | yes |

"Up" means the film shows the front higher than the model. The largest errors (Palace, 714-726 and 628-634 Market) have not been corrected: these matches are weak, and the last one sits at the edge of the search.

The Call Building's entrance, now set back 0.4 m, is **0.09 m sideways and 0.13 m vertically** from the film over 15 new frames. Before, it was 0.55 m out.

## A test that failed

`front_check.py` first flattened the film onto each wall and called a match "clear" if it beat the next best by 25%. It found 3 clear fronts in 20. Given the wrong piece of street on purpose, it still said "clear" 8 times in 76. It is barely better than luck, so its results per building should not be quoted. Flattening stretches the distant film until only level streaks remain.

## The north wall was in the wrong place

Buildings on the north side sat 2 to 8 m too far east compared with the film, and the gap grew with distance. An earlier note here blamed the map and ruled out a sideways error. **That was wrong.** Moving only the north wall back by 0.68 m brings six edges read from the film from 3.8, 3.7, 2.0, 3.5, 4.6 and 7.9 m out to -0.1, -0.2, -1.3, 0.2, 0.3 and 0.5 m. The model uses 0.7 m, so Market Street is 37.7 m wide between buildings. Surviving lots allow 37.0 to 37.8 m.

This also means the film's scale, set with 37.0 m, could be up to 2% too small. It has not been changed.

## What the 1905 city directory changed

The directory was searched late, after many signs had been drawn. It showed that:

- **KNOX HATS did not belong on the Mutual Bank.** It came from a photograph taken after 1906. In 1905 that agent was at 746 Market.
- **MONACO and BALDWIN JEWELRY had left 700-702 Market.** Both names came from a 1902 photograph.
- **S. N. Wood & Co. was at 730-740 Market, not 718-722.** The numbers on the map scan are hard to read. The map prints the firm's name on the lot, so its place was right.
- PAINTINGS, SEWING MACHINES, CLOCKS, TAILORS and DINING ROOMS were stand-ins. They are now listed tenants, or blank boards where nothing is known.
- **The Palace Hotel's front was a row of railway offices.** The map prints shop numbers 615 to 639 with a stair at 619. The directory lists nine railways and Thomas Cook at ten of those twelve numbers.

About thirty shops now carry a listed name. Which window each had, and how its board looked, are guesses. The filler buildings keep invented trades, marked as such.

## Other corrections

- **The Palace has twelve bay windows on Market Street**, not sixteen. The map draws them. It also had a pitched roof, not a flat one.
- "CALL" on the Call Building's upper windows was a misreading of **CAFE**. Its Market front windows are 13.6 ft apart, not 12.85, and it moved 1.5 m west and 0.4 m back.
- The Humboldt Bank at 626 Market had been given a curved gable that belongs to its neighbour.
- Library of Congress 95505563 is catalogued as 1900. It shows buildings after the fire, so it is only used for what survived.

## Open conflicts

- The solved 1902 camera puts the Call Building another 2.4 ± 0.4 m west. It misses two Hearst corners by 22 and 28 pixels. Leaving out the Chronicle corner makes the solution fail (275 pixels), so it rests heavily on one point. The film is trusted over it.
- The film shows every Hearst window row about 1 m higher than the 1902 photograph. Street-level views follow the film.
- The Mutual Bank's roof could be 2 to 3 m out. S. N. Wood's cornice is 12.4 m in the film, but the map prints 11 m.
- Whether the Chronicle's added floors had begun by April 1906 is unknown, so the old roofline is shown.

## Real, researched and guessed

| | What |
|---|---|
| Measured | Positions, sizes and heights of the 20 buildings; window rows, bands and cornices of the nine detailed fronts, except where noted; the builders' shed; tracks, kerbs, lamps, clock and poles; the S. N. WOOD, PIANOS and TRUNKS signs |
| Researched | Shop names, stone types, awnings, side walls, colours of brick and tile; far buildings that show in the film |
| Guessed | Paint colours, doors, shop goods, blinds, lettering styles, the back of every building, all wagons' places, the 22 filler buildings and the distant street |

No photograph or film used here shows true colour.

## Browser checks

24,000 steps of random walking over the whole street never entered a wall, left the ground or got stuck. The slowest typical frame took 25 ms (40 a second) against a limit of 33. The scene has 1.57 million triangles. 0.37% of sight lines meet a surface from behind, all in thin parts such as awnings and wagon covers.

# Walk-through, third stage: people, traffic and the block to Grant Avenue

![The walk-through at eye level](../results/walk_views.jpg)

The street now has 282 people and 39 vehicles that move, and the model reaches about 130 m further west, to Grant Avenue. Including the Call Building there are 36 modelled fronts, 16 of them new. The 35 in `fronts.yaml` carry 197 evidence notes: 30 corroborated, 65 observed in one source, 61 inferred, 40 guessed and 1 unknown.

## New evidence

Twenty sources were added since the first walk-through; `docs/DATA.md` lists them. The most useful in this stage:

- **T. E. Hecht's photograph of 23 March 1905**, supplied by the project owner. It shows eight fronts between Third and Fourth, one after another, with their signs, traffic and dress.
- **The 1905 telephone directory**, which confirms many of the signs independently of the city directory.
- **Photographs of the ruins** from the National Archives and two 1906 books, which show upper walls no earlier picture does.
- **USGS Bulletin 324 (1907)**, in which engineers describe the materials and state of the Call, Chronicle, Monadnock, Palace and Crocker buildings.

## Placing fronts from one photograph

`photo_lots.py` solves a photograph's camera from the lot lines on the 1905 map, then reads the fronts off it.

- **Hecht photograph:** eight lot lines fit to within 0.54 m, except the last at 1.0 m.
- **National Archives 522951**, not used for measuring, gives the same lots. Its lines fit to 0.32 m, and to 0.64 m when each is left out in turn, except the end line at 1.16 m.
- **Wrong-place control:** sliding the lots along by one to three places needs a lens of 94,000 pixels or more with the camera on the wall itself. That is impossible, so the match is not luck.

## The film shows windows the model had missed

The Mutual Bank's side wall was drawn blank. Enlarged film frames show pale piers, windows, white bands and slanting lines on its rear part. They were first taken for the Chronicle's unfinished annex. Following them across four frames ruled that out: they lie on the bank's own wall, about 70 m short of the annex. The same method puts the bank's street corner within 0.4 m of the map. On that wall the windows agree across three frames to about 0.1 m, and the floors are 3.8 m apart. The slanting lines are read as a fire escape.

Frame 6297 was reserved for checking and had just been measured from. A test caught this, and frame 6252 replaces it.

## Corrections

- **The Emporium was drawn 65 m too near.** A corner in the Hecht photograph belonged to another building. House numbers and a 1902 photograph both place it from 407 to 483 m west of the Hearst corner.
- **The Palace's corner roofs were inside out**, which left holes when seen from the street. The surface check found it (0.54% of sight lines against 0.34% now), and a test now guards it.
- **Kamm Building:** 30.0 m high, not 32.4, with windows in threes, not pairs.
- **The PIANOS sign** hangs on the History Building, not its neighbour.
- **739 Market** read GUNS in 1905 and GLOVES by 1906.
- **Shops moved.** S. N. Wood was at 718 Market in 1902 and at 730-740 by 1905. Eugene Korn went from 726 to 746.
- **People and horses.** Hooves hung 3-4 cm above the ground. Men's feet sank up to 4.7 cm and slid by 40% of a step; they now slide about 1%.
- **Walkers cut through the Call Building's entrance columns** in 27 of 84,600 looks. They now go round.
- **The downloader named this project** in its requests to archives. It now gives a generic name.

## Open conflicts

- **Chronicle annex.** USGS engineers describe a fifteen-storey annex under construction beside the Chronicle. No picture used here shows it before the fire, so it is not modelled.
- **Monadnock west wall.** The same report says it had not been built. The model shows brick there, as in photographs of the ruins.
- **A photograph captioned "Phelan Building", 20 April 1906** (USGS, Mendenhall 692) shows a flat corner and pointed arches. An 1890 photograph shows a round corner tower and bay windows. The fire may explain it, or the caption may be wrong. It was not used, so the Phelan's heights remain estimates.
- **Directories disagree** on Cooper & Co. (746 or 776 Market) and Wichman (754 or 790).
- National Archives 522933 is titled as fire approaching, but the Palace behind is already burnt out.
- The lamp at -129.8 m stands about 2 m further from the kerb in the photograph than in the model.

## People and vehicles

No figure is a real person. Bodies come from MakeHuman's public-domain model; the clothes were made for this project.

| | What | From |
|---|---|---|
| Observed | Bowler hats, dark suits, long skirts, cable-car crews' double row of buttons, kinds of wagon, waiting places on the island | The film, the Hecht photograph, a book of 1902 |
| Judged by eye | About one woman to seven men | The Hecht photograph |
| Researched | Cable cars bright red for Haight, dark green for Hayes, sky blue for Valencia | An SFMTA article of 2016; a modern account |
| Guessed | How many people, where each one walks, the policeman's post, which line cars 34, 61 and 117 ran on, all clothing colours | |

`P` hides them all.

## Checks

**Fronts against unused film frames** (`film_fronts.py`): 12 of 16 match best in the right place, where luck would give about 3. Before this stage it was 13 of 15. Two weak matches that passed then, 714-726 and 628-634 Market, now fail along with 700-702 and 634-640; the last two failed before as well. One frame of the 23 was swapped and the scenery changed, so borderline results can tip either way. The typical shift is still 0.2 m sideways and 0.35 m vertically. Of the sixteen new fronts only 756 Market could be judged this way. The other fifteen rest on the photographs alone.

**Call Building entrance:** 0.09 m sideways and 0.14 m vertically from the film, over 15 frames.

**In the browser:**

- 24,000 steps of random walking never entered a wall, left the ground or got stuck.
- In five simulated minutes nobody walked through a wall, was run over or saw vehicles collide (84,600 looks).
- The slowest typical frame took 31.6 ms against a limit of 33, so there is little to spare. Two earlier runs took 40 and 74 ms while the computer was busy indexing files. The viewer lowers its sharpness by itself when it falls behind.
- The scene has 1.85 million triangles, plus the figures. 0.34% of sight lines meet a surface from behind, all in thin parts.

## Getting ready to publish

- **The README's build commands did not work from a clean copy.** The scene build stopped unless the solved cameras of both film scans were present, and packaging needed the library's photograph. It now builds without them and says which comparison pictures it left out. A clean copy took 85 seconds, and two test views from it match the original pixel for pixel.
- **The download was unpacked elsewhere and compared with the build.** Every file is identical except the list of comparison pictures, which leaves out the Hecht photograph. It opened with the Python that comes with macOS and contacted no other site.
- **Speed is on the limit.** Two runs of the browser check took 35.1 and 33.1 ms a frame at the slowest spot, just over the limit of 33. Measured in turn, this version and the previous commit gave the same times (27 to 36 ms at the slowest spots), so the cause was the computer's other work. Expect 28 to 32 frames a second there.
- **Not tested:** Windows, Linux, browsers other than Chrome, and slower computers.
