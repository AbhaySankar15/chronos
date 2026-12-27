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
| 1902 "Newspaper Row" photograph (LoC 96510162) | Hearst, Chronicle and Call fronts | No known restrictions |
| 1905 stereo view (LoC 2002698585) | North side shops, Chronicle, Mutual, S. N. Wood sign | No known restrictions |
| Ruins, 1906 (LoC 90709518) and a later view (LoC 95505563) | Buildings that survived the fire | No known restrictions |
| Crocker-Langley city directory, May 1905 (Internet Archive) | Who traded at each address | Public domain by age. Machine-read, with many misread letters |
| National Register nomination 13001107 | Mutual Bank's materials and history | Public record, not redistributed |
| T. E. Hecht photograph no. 562, March 1905 (San Francisco Public Library) | Fronts between Third and Fourth, traffic, dress | Supplied by the owner. **The library asks for permission to reuse its scans**, so it is not in `results/` |
| Pacific States telephone directory, 1905 | Second check on shop names | Public domain by age. Machine-read |
| National Archives 522933, 522951, 522957 | Ruins; position check | US government, public domain |
| *San Francisco in Ruins* (1906), *Souvenir of San Francisco* (1902), Heininger's view book (1888), a book on the 1902 street-car strike | Upper walls, Emporium, Palace roofs, crews' uniforms | Public domain by age |
| Phelan Building photograph, 1890 (Wikimedia Commons) | Phelan front and tower | Public domain by age. 522 pixels wide |
| USGS Bulletin 324 (1907) | Materials and state of buildings | US government, public domain |
| Film of 1903, LoC 00694419 | Policemen's dress only | Not Market Street |
| SFMTA article on cable-car colours (2016) | Line colours | Modern account; its tinted pictures were not used |
| MakeHuman body model | Drawing only, **not evidence** | CC0 |
| Poly Haven textures and sky, three.js | Drawing only, **not evidence** | CC0 and MIT; listed in `data/catalog/assets.yaml` |
| OpenSFHistory, Bancroft Library (UC Berkeley, Calisphere), San Francisco Public Library's DigitalSF | None fetched | They block or forbid automated access; not bypassed. A person can save pictures into `data/raw/photos/user/` |
| SFMTA Photo Archive | None | Pictures are supplied on request by email |

## Traps found

- **Sanborn streets are not to scale.** Annie Street is labelled 28-38 ft but drawn at more than twice that. Measure within one block and cross streets using printed widths.
- **Catalog dates mislead.** LoC photo 3a12489 is catalogued only as "c1906" but shows ruins. It is marked excluded.
- **LoC 95505563 is catalogued as 1900 but was taken after 1906.** Its signs do not belong to this street.
- **A sign in an older photograph may be out of date.** Two names on 700-702 Market in 1902 had moved by 1905. Check the directory.
- **Street numbers on the map scan are hard to read.** Confirm them in the directory.
- **Duplicates look like corroboration.** 1s10717 and 1s10732 are the same stereo view, no. 3730.
- **Photochrom colour was added by hand** (39502, 55310): geometry only.
- **The Hearst, Chronicle and Call buildings survive in altered form.** Only their lots and frames are used.
- **A caption can name the wrong building.** See the "Phelan Building" ruin in `RESULTS.md`.
- **Modern articles tint old photographs.** Their colours are not evidence.
- One web source says the film was shot with a Bell & Howell camera. That company was founded in 1907, so the claim is doubtful and is not relied on.
