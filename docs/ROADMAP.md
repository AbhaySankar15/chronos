# Roadmap, in priority order

**In progress: the walk-through.** The Call Building and the street in front of it are done and waiting for the owner's review. After approval: the other eight detailed buildings (Hearst, 653-655 Market, Monadnock; S. N. Wood, 714-716, Mutual, 700-702, Chronicle), simpler fronts for the remaining 11, awnings, signs, a cable car, wagons, and something at the ends of the street. Watch the drawing speed: one building already takes 22 ms a frame at worst, against a limit of 33.

1. **Test the overhang explanation on another building.** It turns a 10% height error into almost none for the Palace Hotel, but was found after the fact. Pick the building and write down the prediction first.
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
