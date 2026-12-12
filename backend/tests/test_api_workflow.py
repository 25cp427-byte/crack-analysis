"""End-to-end FastAPI workflow, SegFormer real inference, persistence, and export tests."""

import base64
from pathlib import Path
import sys
import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app.main import app  # noqa: E402
from app.database.session import init_db  # noqa: E402


@pytest.fixture(scope="module")
def client():
    init_db()
    with TestClient(app) as c:
        yield c


def test_health_models_and_references(client: TestClient):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"

    m = client.get("/api/models/status")
    assert m.status_code == 200
    assert "segformer_b0" in m.json()["models"]
    for retired in ("crackshm_segformer_b0_v1_epoch006", "crackshm_segformer_b0_v1_epoch013"):
        assert retired not in m.json()["models"]

    ref = client.get("/api/references")
    assert ref.status_code == 200
    assert len(ref.json()["repositories"]) == 9


def test_invalid_upload_rejected(client: TestClient):
    insp = client.post(
        "/api/inspections",
        json={
            "project_name": "Test Proj",
            "building_name": "Test Bldg",
            "inspection_location": "Lab Wall",
            "member_code": "TEST-ERR",
            "member_type": "Concrete Wall",
            "inspector_name": "Tester",
        },
    ).json()
    bad_file = client.post(
        "/api/images/upload",
        data={"inspection_id": insp["id"]},
        files={"file": ("bad.txt", b"not an image", "text/plain")},
    )
    assert bad_file.status_code == 400
    client.delete(f"/api/inspections/{insp['id']}")


@pytest.mark.parametrize("model_id,mode", [
    ("segformer_b0","standard"),
    ("crackshm_segformer_b0_v1_epoch015","high_detail"),
    ("crackshm_segformer_b0_v1_epoch015","hairline"),
    ("crackshm_segformer_b0_v1_epoch029","high_detail"),
])
def test_full_inspection_pipeline_with_real_concrete_photo(client: TestClient, model_id, mode):
    if not client.get("/api/models/status").json()["models"].get(model_id, {}).get("available"):
        if model_id == "segformer_b0":
            pytest.fail("Baseline unavailable")
        pytest.skip("Local prototype weights unavailable")
    """Run full workflow on Apache-2.0 CrackQR sample concrete crack photograph."""
    sample_img = ROOT / "datasets" / "samples" / "crackqr_mr.jpg"
    if not sample_img.is_file():
        pytest.skip("Sample concrete image not available.")

    # 1. Create two inspections for the same member to verify comparison
    created_ids = []
    for idx in range(2):
        res = client.post(
            "/api/inspections",
            json={
                "project_name": "University Validation",
                "building_name": "Structures Lab",
                "inspection_location": "North Concrete Wall",
                "member_code": "WALL-TEST-01",
                "member_type": "Concrete Wall",
                "inspector_name": "QA Engineer",
            },
        )
        assert res.status_code == 201
        insp_id = res.json()["id"]
        created_ids.append(insp_id)

        # 2. Upload real concrete image
        with open(sample_img, "rb") as f:
            up = client.post(
                "/api/images/upload",
                data={"inspection_id": insp_id},
                files={"file": ("crackqr_mr.jpg", f, "image/jpeg")},
            )
        assert up.status_code == 200
        up_data = up.json()
        assert up_data["width_px"] > 0

        # 3. Calibrate (manual 2-point on first, automatic QR if detected else manual on second)
        if up_data["quality"]["marker_visible"]:
            cal = client.post(
                "/api/calibration/automatic",
                json={"inspection_id": insp_id, "reference_size_mm": 50.0},
            )
            assert cal.status_code == 200
            assert cal.json()["scale_mm_per_px"] > 0
        else:
            cal = client.post(
                "/api/calibration/manual",
                json={
                    "inspection_id": insp_id,
                    "mode": "manual_two_point",
                    "reference_size_mm": 50.0,
                    "points": [[100, 100], [350, 100]],
                },
            )
            assert cal.status_code == 200

        # 4. Run real SegFormer AI analysis
        an = client.post(
            f"/api/inspections/{insp_id}/analyse",
            json={"model_name": model_id, "analysis_mode": mode},
        )
        assert an.status_code == 202

        st = client.get(f"/api/inspections/{insp_id}/status").json()
        assert st["status"] == "completed", f"Analysis failed: {st}"

        # 5. Fetch results
        res_out = client.get(f"/api/inspections/{insp_id}/results")
        assert res_out.status_code == 200
        rdata = res_out.json()
        review = rdata["visualizations"]["hairline"]
        if mode == "hairline":
            response = client.get(review)
            assert response.status_code == 200 and response.content.startswith(b"\x89PNG")
            assert "review_pixels" in rdata["version"]["preprocessing_params"]
        else:
            assert review is None
        assert rdata["version"]["model_name"] == model_id
        if model_id == "crackshm_segformer_b0_v1_epoch015":
            assert rdata["version"]["model_version"] == "v1-epoch015"
            assert rdata["version"]["preprocessing_params"]["seg_threshold"] == 0.60
        if model_id.endswith("epoch029"):
            assert rdata["version"]["model_version"] == "v1-epoch029"
            assert rdata["version"]["preprocessing_params"]["seg_threshold"] == 0.30
        assert rdata["version"]["crack_count"] >= 1

    initial = client.get(f"/api/inspections/{created_ids[0]}/results").json()["version"]["id"]
    other = rdata["version"]["id"]
    # 6. Manual mask correction & recalculation on first inspection
    first_id = created_ids[0]
    mask_resp = client.get(f"/api/inspections/{first_id}/image/mask")
    assert mask_resp.status_code == 200
    mask_arr = cv2.imdecode(np.frombuffer(mask_resp.content, np.uint8), cv2.IMREAD_GRAYSCALE)
    # Paint an extra synthetic line onto the mask
    cv2.line(mask_arr, (50, 50), (150, 50), 255, thickness=6)
    _, png_buf = cv2.imencode(".png", mask_arr)
    b64 = base64.b64encode(png_buf.tobytes()).decode("ascii")

    upd = client.put(f"/api/inspections/{first_id}/mask", json={"mask_png_base64": b64})
    assert upd.status_code == 200
    assert upd.json()["version_number"] == 2
    assert upd.json()["is_manually_corrected"] is True

    base = f"/api/inspections/{first_id}"
    for suffix in ("results", "export/json", "export/csv", "export/dxf", "report/pdf"):
        assert client.get(f"{base}/{suffix}?version_id={other}").status_code == 404
    assert client.put(f"{base}/mask", json={"base_version_id": initial, "mask_png_base64": b64}).status_code == 409
    assert client.get(f"{base}/export/json?version_id={initial}").json()["analysis_version"]["version_number"] == 1
    for suffix in ("export/csv","export/dxf","report/pdf"):
        response = client.get(f"{base}/{suffix}?version_id={initial}")
        assert response.status_code == 200 and "_v1." in response.headers["content-disposition"]
    assert client.get(f"{base}/export/json").json()["analysis_version"]["version_number"] == 2
    assert client.get("/api/inspections?analyzed_only=1&page_size=1").json()["items"][0]["current_version"]
    # 7. Compare inspections
    cmp_res = client.post("/api/inspections/compare", json={"inspection_ids": created_ids})
    assert cmp_res.status_code == 200
    assert cmp_res.json()["comparison"]["comparable"] is True

    # 8. Exports: PDF, CSV, JSON, DXF
    pdf = client.get(f"/api/inspections/{first_id}/report/pdf")
    assert pdf.status_code == 200
    assert pdf.content[:4] == b"%PDF"

    csv_r = client.get(f"/api/inspections/{first_id}/export/csv")
    assert csv_r.status_code == 200
    assert "crack_label" in csv_r.text

    json_r = client.get(f"/api/inspections/{first_id}/export/json")
    assert json_r.status_code == 200

    dxf_r = client.get(f"/api/inspections/{first_id}/export/dxf")
    assert dxf_r.status_code == 200

    # Clean up test inspections so dashboard starts clean
    for iid in created_ids:
        client.delete(f"/api/inspections/{iid}")
