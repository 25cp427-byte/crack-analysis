from pathlib import Path
import cv2
import numpy as np
import pytest

from app.services.calibration.calibrator import calibrate_automatic_qr, calibrate_manual_four_point
from app.services.image_processing.quality import _order_quad_points


def test_rotated_marker_has_four_distinct_corners():
    points = np.float32([[50, 0], [100, 50], [50, 100], [0, 50]])
    assert cv2.contourArea(_order_quad_points(points[::-1])) == 5000


@pytest.mark.parametrize("automatic", [True, False])
def test_scale_after_downsampling(tmp_path, automatic):
    image = np.full((300, 8000, 3), 255, np.uint8)
    path = tmp_path / "rect.png"
    if automatic:
        dictionary = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
        image[50:250, 50:250] = cv2.aruco.generateImageMarker(dictionary, 2, 200)[:, :, None]
        result = calibrate_automatic_qr(image, 50, path)
    else:
        corners = [[50, 50], [250, 50], [250, 250], [50, 250]]
        result = calibrate_manual_four_point(image, corners, 50, 50, path)
    assert result["status"] == "calibrated"
    assert result["reference_px_distance"] == pytest.approx(150, abs=1)
    assert result["scale_mm_per_px"] * 30 == pytest.approx(10, abs=0.07)


@pytest.mark.skipif(not hasattr(cv2, "QRCodeDetectorAruco"), reason="OpenCV alternate detector unavailable")
@pytest.mark.parametrize("ratio", [1.0, 0.75])
def test_distant_qr_photo(tmp_path, ratio):
    path = Path(__file__).resolve().parents[2] / "datasets/samples/crackqr_lr.jpg"
    if not path.exists():
        pytest.skip("Sample unavailable")
    photo = cv2.resize(cv2.imread(str(path)), None, fx=ratio, fy=ratio, interpolation=cv2.INTER_AREA)
    result = calibrate_automatic_qr(photo, 50, tmp_path / "lr.png")
    assert result["status"] == "calibrated"
    assert 110 < np.linalg.norm(np.diff(result["marker_corners"], axis=0)[0]) / ratio < 150


def test_horizon_crossing_is_rejected(tmp_path):
    corners = [[1022, 1385], [1084, 1385], [1088.43, 1447], [1023, 1447]]
    photo = np.zeros((1824, 1368, 3), np.uint8)
    result = calibrate_automatic_qr(photo, 50, tmp_path / "invalid.png", corners)
    assert result["status"] == "failed"
    assert not (tmp_path / "invalid.png").exists()
