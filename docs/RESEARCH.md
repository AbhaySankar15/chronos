# Research background and choice of method

Searched 26 December 2026. Unless noted, papers were read at abstract level only; check the full text before citing.

## What is already known

- **Forward motion is a known hard case.** Vedaldi, Guidi and Soatto, "Moving Forward in Structure from Motion" (CVPR 2007, doi 10.1109/CVPR.2007.383117), describe the many local minima that forward motion creates in reprojection error. Our false "sideways" solution is an instance of this, not a discovery.
- **Lost buildings have been reconstructed from historical film.** Condorelli, Rinaudo and co-workers (Politecnico di Torino) combine deep learning, to find the frames showing a monument, with COLMAP. They also note how hard it is to establish metric accuracy for such footage.
- **Sanborn maps have been turned into 3D models.** Lin et al., PLOS ONE 18(6) 2023, e0286340, extract footprints, materials and floor counts by machine learning for two neighbourhoods in Columbus, Ohio.
- **Learned reconstruction models** (DUSt3R, MASt3R, VGGT) have been evaluated on aerial blocks (arXiv 2507.14798). We found no evaluation on archival film or forward motion.
- **TimeWalk**, named in the brief, did not turn up in our search. Its methods have not been reviewed.

## Where CHRONOS differs

We found no published work that calibrates century-old forward-moving film against contemporary insurance maps and then tests the result on printed building heights. One round of searching does not establish novelty; a proper review is still needed before publication.

## Methods considered

| Method | Decision | Reason |
|---|---|---|
| SIFT + COLMAP incremental SfM | **Used** | Runs on CPU, deterministic features, every parameter can be inspected and constrained |
| GLOMAP global SfM | Tested | Never fell into the false solution (RESULTS, E4); fewer points than incremental SfM |
| Learned matching (LightGlue, LoFTR) | Not run | SIFT already registered every frame; more useful for linking photographs to film |
| DUSt3R / MASt3R / VGGT | Not run | Would supply learned priors, so output could not be treated as direct evidence without separate validation; licences also need checking |
| Dense multi-view stereo | Not run | pycolmap's PatchMatch needs CUDA, which this machine lacks. Median viewing angle is under 2 degrees, so dense depth would be weak anyway |
| NeRF / Gaussian splatting | Rejected for now | Views lie on a single line; results would look convincing while hiding poor geometry |
| Map-constrained volumes | **Used** | Supplies what the film cannot: focal length, scale, hidden walls |
