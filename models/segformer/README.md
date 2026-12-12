# SegFormer Model Directory

Place verified concrete crack SegFormer weights here:
- `20230407-024559-best_model.pth` (Apache-2.0, sourced from `Li-Hubing/CrackQR-ImageAnalysis`)

This model uses MiT-B0 + SegFormerHead (`num_classes=2`), 512×512 patch normalization:
`mean = (0.570, 0.564, 0.555)`, `std = (0.102, 0.102, 0.102)`.

## Bundled CrackSHM checkpoint

The repository includes `crackshm_segformer_b0_v1_epoch015.pth` and the matching validation JSON. The API discovers the pair on startup. Select epoch 15 in Settings or New Inspection. The model was fine-tuned from CrackQR on synthetic data. See [upstream notices](../../THIRD_PARTY_NOTICES.md) and [Apache license](../../references/crackqr/LICENSE).

Epoch 15 had the highest validation IoU through epoch 16. At threshold 0.60 it reached 91.80% IoU and 95.73% Dice on 150 synthetic validation images. These scores do not establish field accuracy. The JSON includes the SHA-256 digest for checking the downloaded weights.
