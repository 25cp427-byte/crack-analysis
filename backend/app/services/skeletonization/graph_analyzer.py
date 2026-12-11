"""Crack skeletonization and NetworkX topology graph analyzer.

Independently implemented using scikit-image and NetworkX.
Accurately measures 8-connected orthogonal (1.0 px) and diagonal (sqrt(2) px)
skeleton edge lengths without double counting edges or scanning-order artifacts.
"""

import math
from typing import Any, Dict, List, Tuple
import networkx as nx
import numpy as np
from scipy.ndimage import convolve
from skimage.morphology import skeletonize


NEIGHBOR_OFFSETS = [
    (-1, 0, 1.0),
    (1, 0, 1.0),
    (0, -1, 1.0),
    (0, 1, 1.0),
    (-1, -1, math.sqrt(2.0)),
    (-1, 1, math.sqrt(2.0)),
    (1, -1, math.sqrt(2.0)),
    (1, 1, math.sqrt(2.0)),
]


def extract_skeleton(binary_mask: np.ndarray) -> np.ndarray:
    """Compute a 1-pixel topological skeleton (uint8 {0, 255}) from a binary crack mask."""
    bool_mask = binary_mask > 0
    if not np.any(bool_mask):
        return np.zeros_like(binary_mask, dtype=np.uint8)
    skel_bool = skeletonize(bool_mask)
    return (skel_bool.astype(np.uint8)) * 255


def analyze_skeleton_topology(skeleton_mask: np.ndarray) -> Dict[str, Any]:
    """Build a NetworkX pixel graph on a binary skeleton to find endpoints, junctions, branches, and exact path lengths."""
    skel_bin = (skeleton_mask > 0).astype(np.uint8)
    h, w = skel_bin.shape
    if not np.any(skel_bin):
        return {
            "graph": nx.Graph(),
            "endpoints": [],
            "junctions": [],
            "interior_mask": np.zeros((h, w), dtype=bool),
            "branch_count": 0,
            "branches": [],
            "total_length_px": 0.0,
        }

    # 8-neighbor degree map via 3x3 convolution (1s around center)
    kernel = np.array([[1, 1, 1], [1, 0, 1], [1, 1, 1]], dtype=np.uint8)
    neighbor_count = convolve(skel_bin, kernel, mode="constant", cval=0)

    endpoints_arr = np.argwhere((skel_bin == 1) & (neighbor_count == 1))
    junctions_arr = np.argwhere((skel_bin == 1) & (neighbor_count >= 3))
    isolated_arr = np.argwhere((skel_bin == 1) & (neighbor_count == 0))

    # Build full pixel-level undirected graph (no duplicate edges!)
    G = nx.Graph()
    ys, xs = np.where(skel_bin == 1)
    for y, x in zip(ys.tolist(), xs.tolist()):
        G.add_node((y, x))

    for y, x in zip(ys.tolist(), xs.tolist()):
        for dy, dx, dist in NEIGHBOR_OFFSETS:
            ny, nx_ = y + dy, x + dx
            if 0 <= ny < h and 0 <= nx_ < w and skel_bin[ny, nx_] == 1:
                if (y, x) < (ny, nx_):  # add each undirected edge once
                    G.add_edge((y, x), (ny, nx_), weight=dist)

    # Prune 4-connected diagonal chord triangles that overcount staircase steps:
    # If A=(y,x) connects orthogonally to B=(y,x+1) and C=(y+1,x) and B connects to C diagonally,
    # remove the diagonal chord if both orthogonal edges exist in the same 2x2 block so length isn't inflated.
    edges_to_remove = []
    for u, v in G.edges():
        uy, ux = u
        vy, vx = v
        if abs(uy - vy) == 1 and abs(ux - vx) == 1:
            if G.has_edge((uy, ux), (uy, vx)) and G.has_edge((uy, ux), (vy, ux)):
                edges_to_remove.append((u, v))
            elif G.has_edge((vy, vx), (uy, vx)) and G.has_edge((vy, vx), (vy, ux)):
                edges_to_remove.append((u, v))
    G.remove_edges_from(edges_to_remove)

    # Recompute topological degree on pruned graph
    endpoints = [n for n, d in G.degree() if d == 1]
    junctions = [n for n, d in G.degree() if d >= 3]
    key_nodes = set(endpoints) | set(junctions)

    # Total skeleton length = sum of unique undirected edge weights
    total_length_px = float(sum(data["weight"] for _, _, data in G.edges(data=True)))
    # Add 1.0 px contribution for isolated single-pixel components if any
    if len(isolated_arr) > 0 and total_length_px == 0.0:
        total_length_px = float(len(isolated_arr))

    # Decompose into topological branches between key nodes (or closed loops)
    branches: List[Dict[str, Any]] = []
    visited_edges = set()

    def _edge_key(a: Tuple[int, int], b: Tuple[int, int]):
        return (a, b) if a < b else (b, a)

    for start in key_nodes:
        for nbr in G.neighbors(start):
            ek = _edge_key(start, nbr)
            if ek in visited_edges:
                continue
            path = [start, nbr]
            visited_edges.add(ek)
            branch_len = G[start][nbr]["weight"]
            prev, curr = start, nbr
            while curr not in key_nodes:
                next_nodes = [n for n in G.neighbors(curr) if n != prev and _edge_key(curr, n) not in visited_edges]
                if not next_nodes:
                    break
                nxt = next_nodes[0]
                visited_edges.add(_edge_key(curr, nxt))
                branch_len += G[curr][nxt]["weight"]
                path.append(nxt)
                prev, curr = curr, nxt
            branches.append(
                {
                    "start": [int(path[0][1]), int(path[0][0])],  # [x, y]
                    "end": [int(path[-1][1]), int(path[-1][0])],
                    "length_px": round(float(branch_len), 3),
                    "pixel_count": len(path),
                }
            )

    # Handle closed-loop cycles that have no degree-1 or degree>=3 nodes
    for u, v, data in G.edges(data=True):
        ek = _edge_key(u, v)
        if ek not in visited_edges:
            # Trace remaining cycle
            cycle_len = data["weight"]
            visited_edges.add(ek)
            stack = [v]
            pix_cnt = 2
            while stack:
                c = stack.pop()
                for nxt in G.neighbors(c):
                    ek2 = _edge_key(c, nxt)
                    if ek2 not in visited_edges:
                        visited_edges.add(ek2)
                        cycle_len += G[c][nxt]["weight"]
                        pix_cnt += 1
                        stack.append(nxt)
            branches.append(
                {
                    "start": [int(u[1]), int(u[0])],
                    "end": [int(u[1]), int(u[0])],
                    "length_px": round(float(cycle_len), 3),
                    "pixel_count": pix_cnt,
                }
            )

    # Interior mask excludes endpoints, junctions, and 2px image border where distance transform is unreliable
    interior_mask = (skel_bin == 1).copy()
    for y, x in endpoints:
        interior_mask[y, x] = False
    for y, x in junctions:
        # Exclude 1px neighborhood around junctions so intersecting crack widths aren't inflated
        y0, y1 = max(0, y - 1), min(h, y + 2)
        x0, x1 = max(0, x - 1), min(w, x + 2)
        interior_mask[y0:y1, x0:x1] = False
    if h > 4 and w > 4:
        interior_mask[:2, :] = False
        interior_mask[-2:, :] = False
        interior_mask[:, :2] = False
        interior_mask[:, -2:] = False

    return {
        "graph": G,
        "endpoints": [[int(x), int(y)] for (y, x) in endpoints],
        "junctions": [[int(x), int(y)] for (y, x) in junctions],
        "interior_mask": interior_mask,
        "branch_count": max(len(branches), 1 if np.any(skel_bin) else 0),
        "branches": branches,
        "total_length_px": round(total_length_px, 3),
    }
