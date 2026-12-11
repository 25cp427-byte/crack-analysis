# SegFormer Model Directory

Place verified concrete crack SegFormer weights here:
- `20230407-024559-best_model.pth` (Apache-2.0, sourced from `Li-Hubing/CrackQR-ImageAnalysis`)

This model uses MiT-B0 + SegFormerHead (`num_classes=2`), 512×512 patch normalization:
`mean = (0.570, 0.564, 0.555)`, `std = (0.102, 0.102, 0.102)`.
