# Roadmap, in priority order

**Done: the walk-through.** The street can be walked from Grant Avenue to the Crocker Building, with people and traffic. What would improve it most:

- **More photographs.** Most wanted: the Phelan Building after 1890, the Chronicle annex on Kearny Street in early 1906, and the upper floors of the Palace and Monadnock. OpenSFHistory, the Bancroft Library and DigitalSF block scripts, so a person has to look there. Pictures can go in `data/raw/photos/user/`.
- **Follow surfaces across film frames.** This found windows on the Mutual Bank that single frames had hidden. Other side walls may repay it.
- **More natural people.** Faces, cloth and gaits are simple. A few closer figures with more detail would help most.
- **Colour.** Nothing used here records true colour. Written descriptions or surviving stone could settle some of it.
- **Read signs from several frames together.** Single frames are too soft for most of them.
- **Side streets.** Third, Kearny, Geary, Annie and New Montgomery are plain filler.

Then the research priorities:

1. **Test the overhang explanation on another building.** It turns a 10% height error into almost none for the Palace Hotel, but was found after the fact. Pick the building and write down the prediction first. A rival explanation has turned up: the Palace had a **pitched roof** about 2.7 m above its cornice (height judged by eye). It would show from far off and vanish close up, which is how the error behaves. Prediction: the extra height should disappear within about 75 m of the hotel.
2. **Make the sharper scan the main one.** It recovers wall directions that the first scan misses. The tower and rail measurements must be redone on it. A full-width version exists (91.7 GB).
3. **Link photographs to the film model.** Pre-1906 views look from other angles, which fixes what one straight line of views cannot. Try learned matching here. Larger scans are needed: the copies used now are 1024 px wide.
4. **Extend along the street.** The film covers about 1.55 miles. Process it in overlapping sections with the direction check on each. A streetcar blocks the view around frame 6082, so sections must be joined through the map.
5. **Facade detail.** Project frames onto the mapped walls to get real 1906 texture, with unseen areas left visibly blank.
6. **Read Sanborn sheets semi-automatically**, using the hand-measured lots here as test data.
7. **Test learned models (VGGT, MASt3R)** against the same held-out checks, not by appearance.
8. **Second site**, to find out which parts are really general. The method assumes a straight street.
9. **Immersive viewer** once textures exist. The GLB, points and provenance JSON already load in a browser.

## Open questions

- Why does the implied Palace overhang shrink as the camera approaches?
- What were the camera and lens? A documented focal length would replace the weakest part of the calibration.
- How finished was the Monadnock Building in April 1906? The film gives its height, not its state.
