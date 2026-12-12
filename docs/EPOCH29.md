# CrackSHM SegFormer-B0 v1, epoch 29

Select epoch 29 in Settings or New Inspection after restarting the backend. Existing preferences are preserved. Use 512 px tiles with 25% overlap and the model threshold of 0.30. The checkpoint and dataset manifest hashes are in the [model metadata](../models/segformer/crackshm_segformer_b0_v1_epoch029.validation.json).

## Evaluation

The model was selected by highest validation IoU among 29 completed epochs. Epoch 30 was interrupted. The split audit passed with 700 training images, 150 validation images and 150 evaluation images. Each split uses separate synthetic parent scenes with two variants per parent. The threshold was fixed before testing. The scorer in training/phase5_score.py pooled valid pixels against visible crack masks at a single threshold on CUDA.

| Split | IoU | Dice | Precision | Recall |
|---|---:|---:|---:|---:|
| Validation | 92.47% | 96.09% | 95.76% | 96.42% |
| Held-out synthetic evaluation | 92.64% | 96.18% | 95.76% | 96.61% |

The evaluation covers segmentation on the same synthetic generator. It cannot establish physical width accuracy on concrete.

## Calibration and field checks

Enter the measured side of the marker square in mm, excluding margins. Keep it on the crack plane. Automatic detection filters candidates below 24 pixels per side and checks perspective stability. The scale uses the actual rectified marker size after any resizing. If detection fails, use 2-Pt Measure with a known distance in a straight-on photograph or retake the shot. Leave physical dimensions unavailable without a reliable reference.

The CrackQR samples exercise marker recovery and the inspection workflow. For field testing, keep each original photo, a separate annotated copy showing gauge locations, the measured reference size, and gauge readings in mm. Compare local widths at matching positions. Record missed points separately and report signed bias and mean absolute error in mm for matched points. Do not compare a local gauge reading with the whole-image maximum or mean. No paired gauge readings were available for this release.
