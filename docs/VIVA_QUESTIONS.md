# University Viva-Voce Questions & Engineering Answers

1. **Why is pixel-level segmentation preferred over bounding-box object detection for structural cracks?**
   Bounding boxes only localize where a crack sits; they cannot isolate the crack pixels needed to compute crack width (via distance transform), area, or skeleton length. Segmentation produces a binary pixel mask separating crack from intact concrete.

2. **Why is a 50 mm reference marker placed next to the crack, and why is perspective correction required?**
   A photograph measures distances in pixels, which vary with camera distance and lens focal length. A known 50 mm square QR marker gives the exact `mm/pixel` conversion factor, while its four corners define a 3×3 homography matrix that rectifies oblique camera tilt into a fronto-parallel plane.

3. **How does CrackSHM calculate crack width and crack length?**
   Crack width is computed using `cv2.distanceTransform` ($2 \times d$) sampled along interior skeleton pixels (excluding junctions, endpoints, and image borders so intersections do not artificially inflate width). Crack length is computed by converting the 1-pixel `skimage.morphology.skeletonize` medial axis into a NetworkX pixel graph, pruning diagonal staircase chords, and summing unique orthogonal ($1.0$) and diagonal ($\sqrt{2}$) edges.

4. **How does High-Detail Tiled Inference preserve hairline cracks on 4K photos?**
   Resizing a 4000×3000 photo directly to 512×512 compresses thin cracks below 1 pixel. High-detail mode slices the original image into overlapping 512×512 tiles and blends softmax probabilities with a 2D cosine Hann window so hairline cracks are preserved cleanly across tile boundaries.

5. **Can CrackSHM measure crack depth or declare a building structurally safe?**
   No. Monocular RGB photographs only capture surface geometry, not internal crack depth, reinforcement condition, or structural load demand. CrackSHM is strictly an inspection assistance and documentation tool.
