# Algorithm Explanation & Mathematical Formulas

## 1. Image Quality Verification (OpenCV)

- **Blur Metric**: Variance of the 2D Laplacian operator on grayscale luminance:
  $$\text{BlurScore} = \text{Var}(\nabla^2 I)$$
  Low variance indicates missing high-frequency edge energy (defocus or motion blur).
- **Exposure & Contrast**: Mean intensity $\mu_I$, percentage of clipped pixels ($I < 20$ or $I > 240$), and RMS contrast $\sigma_I = \sqrt{\frac{1}{N}\sum (I_p - \mu_I)^2}$.

## 2. Perspective Rectification & Calibration

Given four detected QR marker corners (or user-selected rectangular corners) $\mathbf{p}_i = (x_i, y_i)$ and target fronto-parallel square coordinates $\mathbf{q}_i$ of side $S_{\text{px}}$, OpenCV solves the $3 \times 3$ planar homography $\mathbf{H}$ via Direct Linear Transform (DLT):
$$\lambda \begin{bmatrix} x' \\ y' \\ 1 \end{bmatrix} = \mathbf{H} \begin{bmatrix} x \\ y \\ 1 \end{bmatrix}$$
The entire image is warped using `cv2.warpPerspective` so cracks coplanar with the marker become geometrically undistorted. The physical calibration scale is:
$$s = \frac{L_{\text{ref, mm}}}{L_{\text{ref, px}}} \quad [\text{mm/px}]$$

## 3. SegFormer-B0 & High-Detail Tiled Inference

Each $512 \times 512$ RGB patch is normalized with CrackQR statistics $\mu = (0.570, 0.564, 0.555)$, $\sigma = (0.102, 0.102, 0.102)$ and passed through the MixVisionTransformer-B0 backbone and MLP decode head. Softmax produces per-pixel crack probability $P(\text{crack} \mid x, y) \in [0, 1]$.

In **High-Detail** mode, overlapping patches with overlap ratio $r \in [0.10, 0.60]$ are blended using a 2D Hanning window $W(u, v) = w(u)w(v)$:
$$P_{\text{merged}}(x,y) = \frac{\sum_k W_k(x,y) P_k(x,y)}{\sum_k W_k(x,y)}$$

## 4. Crack Width (Euclidean Distance Transform)

Given binary mask $M$, `cv2.distanceTransform` computes the Euclidean distance $d(p)$ from every foreground pixel $p$ to the nearest background pixel. Sampled along interior skeleton pixels (excluding endpoints, junctions, and 2 px image borders):
$$w_{\text{px}}(p) = 2 \cdot d(p), \qquad w_{\text{mm}}(p) = w_{\text{px}}(p) \cdot s$$

## 5. Crack Length & Topology (Skeletonization + NetworkX)

1. `skimage.morphology.skeletonize` reduces $M$ to a 1-pixel topological medial axis $S$.
2. A 3×3 neighborhood convolution identifies endpoints ($\text{deg}=1$) and junctions ($\text{deg}\ge 3$).
3. `networkx.Graph` adds unique undirected edges between adjacent skeleton pixels weighted by $1.0$ (orthogonal) or $\sqrt{2}$ (diagonal), pruning redundant diagonal staircase chords in $2\times 2$ blocks:
$$L_{\text{px}} = \sum_{e \in E(G)} w(e), \qquad L_{\text{mm}} = L_{\text{px}} \cdot s$$

## 6. Crack Area, Coverage & Orientation

- **Area**: $A_{\text{mm}^2} = N_{\text{crack\_px}} \cdot s^2$
- **Coverage**: $\text{Coverage (\%)} = \frac{N_{\text{crack\_px}}}{N_{\text{ROI\_px}}} \times 100$
- **Orientation (PCA)**: Eigen-decomposition of the $2 \times 2$ covariance matrix of crack pixel coordinates yields the principal eigenvector $(v_x, v_y)$, with angle $\theta = \text{atan2}(v_y, v_x) \bmod 180^\circ$.
