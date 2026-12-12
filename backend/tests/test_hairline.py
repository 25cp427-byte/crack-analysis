"""Small CPU checks independent of installed production weights."""
from pathlib import Path
import sys

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.services.segmentation.segformer_segmentor import hairline_candidates, SegFormerCrackSegmentor


def test_candidate_needs_seed_and_connected_support():
    scores = np.zeros((50, 50), np.float32)
    scores[5:40, 5] = 0.09
    scores[5:40, 10] = 0.09
    scores[8, 10] = 0.25
    scores[15, 15] = 0.4
    review = hairline_candidates(scores, 0.6)
    assert np.all(review[5:40, 10] == 255)
    assert np.count_nonzero(review) == 35


@pytest.mark.parametrize("threshold", [0.5, 0.6])
def test_review_cannot_change_standard_measurement_mask(monkeypatch, threshold):
    segmentor = SegFormerCrackSegmentor()
    monkeypatch.setattr(segmentor, "_ensure_loaded", lambda device: None)

    def infer(model, frame, device, patch, overlap, batch_size):
        scores = np.zeros(frame.shape[:2], np.float32)
        scores[:, 5:8] = 0.8
        if overlap:
            scores[:, 45:48] = 0.9
        return scores

    monkeypatch.setattr(segmentor, "_run_tiled_prob_map", infer)
    photo = np.zeros((64, 64, 3), np.uint8)
    standard, review = [
        segmentor.predict(photo, analysis_mode=mode, device_mode="cpu", seg_threshold=threshold)
        for mode in ("standard", "hairline")
    ]
    np.testing.assert_array_equal(standard.binary_mask, review.binary_mask)
    assert standard.review_mask is None
    assert review.review_mask[:, 31].all()
    assert not review.binary_mask[:, 31].any()
