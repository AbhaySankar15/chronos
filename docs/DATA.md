# Data sources

The full catalog is `data/catalog/evidence.yaml`; checksums are in `data/catalog/SHA256SUMS`. `chronos acquire` downloads and verifies everything except the optional 2.6 GB alternate scan (`--all`).

| Source | Use | Status |
|---|---|---|
| Library of Congress 00694408, film | Primary evidence | Public domain. 1440x1080, 16 real frames/s in a 24 fps file |
| Sanborn atlas, corrected to autumn 1905 (Rumsey / SF Public Library) | Lots, floors, printed heights | Map is pre-1929; **the digital images carry a copyright claim**, so they are not redistributed here |
| OpenStreetMap | Surviving lots, scale | ODbL, attribution required |
| USGS elevation service | Street grade | Public domain, modern ground |
| Library of Congress photographs and stereo views | One visual check (55310); the rest **not yet used** | Rights not individually checked |
| Internet Archive scan of the Prelinger print (2K version) | Second transfer, tests robustness | Reuse permitted with attribution. Same negative, so not independent evidence |
| Two 1900 Detroit Photographic Co. views (LoC 2015647623, 2018645151) | Call Building facade measurements | No known restrictions |
| Blumberg photograph of the Call on fire (LoC cph.3b04298) | Dome detail | Public domain. Taken 18 April 1906 |
| California Bulletin 38 (1906) | Names building stones | Public domain by age |
| San Francisco survey record 3706/001 | Call Building history | Public record, a later description |
| Poly Haven textures and sky, three.js | Drawing only, **not evidence** | CC0 and MIT; listed in `data/catalog/assets.yaml` |
| OpenSFHistory, UC Berkeley Digital Collections | None | Blocked scripted access; not bypassed |

## Traps found

- **Sanborn streets are not to scale.** Annie Street is labelled 28-38 ft but drawn at more than twice that. Measure within one block and cross streets using printed widths.
- **Catalog dates mislead.** LoC photo 3a12489 is catalogued only as "c1906" but shows ruins. It is marked excluded.
- **Duplicates look like corroboration.** 1s10717 and 1s10732 are the same stereo view, no. 3730.
- **Photochrom colour was added by hand** (39502, 55310): geometry only.
- **The Hearst, Chronicle and Call buildings survive in altered form.** Only their lots and frames are used.
- One web source says the film was shot with a Bell & Howell camera. That company was founded in 1907, so the claim is doubtful and is not relied on.
