# Project Overview

## Problem Statement

Manual visual inspection of concrete buildings, bridges, walls, beams, columns, slabs, and pavements relies on subjective sketching and handheld crack comparators. Recording exact crack lengths, branching topology, and progression across repeated visits is time-consuming and prone to perspective distortion errors when photographs are taken at oblique angles or without physical scale references.

## Objectives

1. Provide a browser-based structural inspection system supporting live mobile/desktop camera capture and lossless image upload.
2. Verify photograph quality (blur, lighting, contrast, resolution, marker presence) prior to analysis.
3. Rectify perspective distortion and calibrate pixel-to-millimeter scale using a 50 mm QR reference marker or manual two-point/four-point geometry.
4. Perform local AI crack segmentation (SegFormer-B0 and optional YOLOv8-Seg) with overlapping high-detail tiled inference.
5. Quantify crack width, skeleton graph length, area, coverage, orientation, and branching topology without fabricating uncalibrated physical metrics.
6. Support browser-based manual mask refinement, multi-inspection historical comparison, and A4 PDF engineering report generation.

## Proposed Solution

CrackSHM combines a React/TypeScript frontend with a FastAPI/PyTorch/OpenCV backend and persistent SQLite storage. All primary AI inference runs locally on the user's Windows machine (using NVIDIA CUDA GPU when supported, with automatic CPU fallback) so inspection photographs never leave the local environment.
