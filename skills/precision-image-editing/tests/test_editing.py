import json
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from edit import locate
from make_example import make_example
from precision.io import Inputs, read_image, read_png_exact, sha256, save_png
from precision.masks import region, bounded_alpha
from precision.ops import apply_operation, transform, warp_rgba
from precision.pipeline import render
from precision.verify import pixel_check, verify_bundle, accept_review


@pytest.fixture
def scene(tmp_path):
    recipe = make_example(tmp_path/"input")
    return recipe, tmp_path/"output"


def test_full_bundle_and_deterministic_replay(scene):
    recipe, out = scene
    before = sha256(recipe.parent/"source.png")
    result = render(recipe, out)
    assert result["status"] == "pixel_pass_visual_pending"
    assert verify_bundle(out)["passed"]
    assert sha256(recipe.parent/"source.png") == before
    render(recipe, out.with_name("second"))
    for name in ("final.png", "edit-layer.png", "comparison.png", "zoom-00.png"):
        assert sha256(out/name) == sha256(out.with_name("second")/name)
    report = json.loads((out/"report.json").read_text())
    assert report["visual_review"]["status"] == "pending"
    assert report["pixel_verification"]["outside_changed_pixels"] == 0
    base, final = read_png_exact(out/"base.png"), read_png_exact(out/"final.png")
    # Contacts meet both support inner faces; bolts/supports retain exact pixels.
    assert np.array_equal(base[110:241, 80:140], final[110:241, 80:140])
    assert np.array_equal(base[110:241, 340:400], final[110:241, 340:400])
    assert np.all(final[165, [140, 339], 0] < 215)
    # Original floating metallic bar has been replaced by bright wall pixels.
    assert final[93, 200, 0] > 200 and base[93, 200, 0] < 160


def test_preserve_existing_output(scene):
    recipe, out = scene
    out.mkdir()
    (out/"keep").write_text("user data")
    with pytest.raises(FileExistsError):
        render(recipe, out)
    assert (out/"keep").read_text() == "user data"


def test_detect_one_pixel_leak_and_layer_replay():
    base = np.zeros((10, 10, 3), np.uint8)
    final = base.copy()
    final[4, 4] = 20
    allowed = np.zeros((10, 10), bool)
    allowed[4, 4] = True
    layer = np.zeros((10, 10, 4), np.uint8)
    layer[4, 4] = [20, 20, 20, 255]
    assert pixel_check(base, final, allowed, layer)[0]["passed"]
    final[0, 0, 1] = 1
    report, _ = pixel_check(base, final, allowed, layer)
    assert not report["passed"] and report["outside_changed_pixels"] == 1
    assert report["outside_max_channel_error"] == 1


def test_shape_mismatch_never_resized():
    with pytest.raises(ValueError, match="shape"):
        pixel_check(np.zeros((10, 10, 3)), np.zeros((9, 10, 3)), np.ones((10, 10), bool), np.zeros((10, 10, 4)))


def test_feather_cannot_leak():
    mask = np.zeros((20, 20), np.uint8)
    mask[3:12, 4:15] = 255
    alpha = bounded_alpha(mask, mask > 0, 3)
    assert np.all(alpha[mask == 0] == 0) and np.any((alpha > 0) & (alpha < 1))


@pytest.mark.parametrize("spec", [{"rect": [-1, 0, 4, 4]}, {"rect": [2, 2, 2, 4]},
    {"polygon": [[0, 0], [1, 1], [2, 2]]}, {"rect": [0., 0, 4, 4]}, {"typo": [1]}])
def test_bad_regions_rejected(tmp_path, spec):
    with pytest.raises(ValueError):
        region(spec, (20, 20), Inputs(tmp_path))


def test_mask_size_and_mode_rejected(tmp_path):
    Image.new("L", (2, 2), 255).save(tmp_path/"mask.png")
    with pytest.raises(ValueError, match="exact canvas"):
        region({"mask": "mask.png"}, (20, 20), Inputs(tmp_path))


@pytest.mark.parametrize("mode,src,dst", [
    ("affine", [[0, 0], [1, 1], [2, 2]], [[0, 0], [1, 0], [0, 1]]),
    ("perspective", [[0, 0], [9, 9], [9, 0], [0, 9]], [[0, 0], [9, 0], [9, 9], [0, 9]])])
def test_degenerate_geometry_rejected(mode, src, dst):
    with pytest.raises(ValueError):
        transform(src, dst, mode)


def test_premultiplied_warp_has_no_dark_edge():
    asset = np.zeros((5, 5, 4), np.uint8)
    asset[1:4, 1:4] = [240, 100, 50, 255]
    rgb, alpha = warp_rgba(asset, np.array([[1., 0, .5], [0, 1., .5]]), (8, 8))
    soft = (alpha > 0) & (alpha < 1)
    assert soft.any()
    assert np.all(rgb[soft] == [240, 100, 50])


def test_perspective_maps_known_corners():
    import cv2
    src = np.array([[0, 0], [9, 0], [9, 9], [0, 9]], np.float32)
    dst = np.array([[3, 4], [16, 2], [18, 18], [5, 16]], np.float32)
    matrix = transform(src, dst, "perspective")
    assert np.allclose(cv2.perspectiveTransform(src[None], matrix)[0], dst, atol=1e-4)


@pytest.mark.parametrize("kind", ["color", "inpaint", "shadow"])
def test_operation_bounded_and_changed(tmp_path, kind):
    rng = np.random.default_rng(1)
    base = rng.integers(100, 200, (32, 32, 3), dtype=np.uint8)
    allowed = np.zeros((32, 32), bool)
    allowed[4:28, 4:28] = True
    op = {"type": kind, "mask": {"rect": [10, 10, 20, 20]}}
    if kind == "color":
        op.update(bias=[20, -10, 0])
    result, layer = apply_operation(base, base, op, allowed, Inputs(tmp_path))
    assert np.array_equal(base[~allowed], result[~allowed])
    assert not np.array_equal(base, result)
    assert np.all(layer[..., 3][~allowed] == 0)


def test_color_match_flat_sample_is_finite(tmp_path):
    base = np.full((30, 30, 3), [80, 100, 120], np.uint8)
    base[20:25, 20:25] = [120, 140, 160]
    allowed = np.zeros((30, 30), bool)
    allowed[2:10, 2:10] = True
    result, _ = apply_operation(base, base, {"type": "color", "mask": {"rect": [2, 2, 10, 10]},
            "color_match": {"target": {"rect": [20, 20, 25, 25]}}}, allowed, Inputs(tmp_path))
    assert abs(result[5, 5].astype(int)-base[22, 22].astype(int)).max() < 4


def test_protected_pixel_and_noop_are_errors(tmp_path):
    base = np.zeros((10, 10, 3), np.uint8)
    allowed = np.ones((10, 10), bool)
    allowed[5, 5] = False
    op = {"type": "color", "mask": {"rect": [2, 2, 8, 8]}, "bias": [10, 0, 0]}
    with pytest.raises(ValueError, match="protected"):
        apply_operation(base, base, op, allowed, Inputs(tmp_path))
    op["mask"] = {"rect": [0, 0, 2, 2]}
    op["bias"] = [0, 0, 0]
    with pytest.raises(ValueError, match="no pixels"):
        apply_operation(base, base, op, allowed, Inputs(tmp_path))


def test_exif_orientation_and_transparency(tmp_path):
    im = Image.new("RGB", (10, 20), "red")
    exif = im.getexif()
    exif[274] = 6
    im.save(tmp_path/"oriented.jpg", exif=exif)
    assert read_image(tmp_path/"oriented.jpg").shape == (10, 20, 4)
    Image.new("RGBA", (4, 4), (255, 0, 0, 100)).save(tmp_path/"alpha.png")
    with pytest.raises(ValueError, match="opaque"):
        read_image(tmp_path/"alpha.png", opaque=True)
    assert read_image(tmp_path/"alpha.png")[0, 0, 3] == 100


def test_input_and_output_tampering_detected(scene):
    recipe, out = scene
    render(recipe, out)
    arr = read_png_exact(out/"final.png")
    arr[0, 0, 0] ^= 1
    save_png(out/"final.png", arr)
    assert not verify_bundle(out)["passed"]
    Image.new("RGB", (480, 320), "white").save(recipe.parent/"source.png")
    result = verify_bundle(out)
    assert any("Input" in error for error in result["errors"])


def test_visual_review_not_auto_pass_and_stale_review_rejected(scene):
    recipe, out = scene
    render(recipe, out)
    review = out/"review-template.json"
    with pytest.raises(ValueError, match="reviewer"):
        accept_review(out, review)
    data = json.loads(review.read_text())
    data.update(reviewer="TEST FIXTURE ONLY", status="passed")
    for entry in data["inspected"].values():
        entry["notes"] = "Synthetic test of review schema, not a real visual review."
    for entry in data["checks"].values():
        entry.update(status="passed", notes="Test fixture")
    data["inspected"]["final.png"]["sha256"] = "stale"
    review.write_text(json.dumps(data))
    with pytest.raises(ValueError, match="current-image"):
        accept_review(out, review)


def test_missing_connection_analysis_rejected(scene):
    recipe, out = scene
    data = json.loads(recipe.read_text())
    del data["structure"]["occlusion"]
    recipe.write_text(json.dumps(data))
    with pytest.raises(ValueError, match="occlusion"):
        render(recipe, out)
    assert not out.exists()


def test_reference_localization(tmp_path):
    rng = np.random.default_rng(4)
    base = rng.integers(0, 255, (60, 80, 3), dtype=np.uint8)
    save_png(tmp_path/"base.png", base)
    save_png(tmp_path/"ref.png", base[12:28, 31:48])
    result = locate(tmp_path/"base.png", tmp_path/"ref.png")
    assert result["candidate_box"] == [31, 12, 48, 28]
    assert result["status"] == "candidate_requires_visual_check"


def test_exported_recipe_is_directly_replayable(scene):
    recipe, out = scene
    render(recipe, out)
    replay = out.with_name("replay")
    render(out/"recipe.json", replay)
    assert sha256(out/"final.png") == sha256(replay/"final.png")


def test_concave_polygon_and_self_intersection(tmp_path):
    inputs = Inputs(tmp_path)
    mask = region({"polygon": [[1, 1], [8, 1], [8, 8], [5, 4], [1, 8]]}, (12, 12), inputs)
    assert mask[2, 2] == 255 and mask[8, 5] == 0
    with pytest.raises(ValueError, match="self-intersecting"):
        region({"polygon": [[1, 1], [9, 8], [1, 8], [8, 1], [4, 9]]}, (12, 12), inputs)


def test_rgba_donor_crop_mask_perspective(tmp_path):
    donor = np.zeros((20, 20, 4), np.uint8)
    donor[:] = [210, 40, 20, 255]
    save_png(tmp_path/"donor.png", donor)
    base = np.full((50, 50, 3), 100, np.uint8)
    allowed = np.zeros((50, 50), bool)
    allowed[5:45, 5:45] = True
    op = {"type": "patch", "source": "donor.png", "source_mask": {"ellipse": [2, 2, 18, 18]},
          "crop": [2, 2, 18, 18], "src_points": [[0, 0], [15, 0], [15, 15], [0, 15]],
          "dst_points": [[10, 10], [35, 8], [36, 35], [8, 36]], "mask": {"rect": [5, 5, 45, 45]}}
    result, layer = apply_operation(base, base, op, allowed, Inputs(tmp_path))
    assert np.array_equal(result[20, 20], [210, 40, 20])
    assert np.array_equal(result[5, 5], base[5, 5])
    assert np.array_equal(result[~allowed], base[~allowed])
    assert np.any((layer[..., 3] > 0) & (layer[..., 3] < 255))


def test_review_lifecycle_and_unresolved_gate(scene):
    recipe, out = scene
    render(recipe, out)
    record = json.loads((out/"review-template.json").read_text())
    record.update(reviewer="TEST SCHEMA FIXTURE", status="failed", unresolved=["simulated defect"])
    for entry in record["inspected"].values():
        entry["notes"] = "Test fixture, not a real visual inspection."
    for entry in record["checks"].values():
        entry.update(status="passed", notes="Test fixture")
    path = out/"test-review.json"
    path.write_text(json.dumps(record))
    assert accept_review(out, path)["status"] == "failed"
    record["status"] = "passed"
    path.write_text(json.dumps(record))
    with pytest.raises(ValueError, match="Unresolved"):
        accept_review(out, path)
    record["unresolved"] = []
    path.write_text(json.dumps(record))
    assert accept_review(out, path)["status"] == "passed"
    assert verify_bundle(out)["visual_status"] == "passed"
