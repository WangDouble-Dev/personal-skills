"""Exact pixel checks are separate from visual/semantic acceptance."""
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from .io import read_image, read_png_exact, sha256, save_png
from .masks import box


def pixel_check(base, final, allowed, layer):
    if final.shape != base.shape or layer.shape != (*base.shape[:2], 4) or allowed.shape != base.shape[:2]:
        raise ValueError("Verification shape mismatch; never resize to make a check pass")
    delta = np.abs(final.astype(np.int16)-base.astype(np.int16))
    changed = np.any(delta != 0, axis=2)
    outside = ~allowed
    replay = np.array(Image.alpha_composite(Image.fromarray(base).convert("RGBA"), Image.fromarray(layer)))[..., :3]
    stats = {
        "changed_pixels": int(changed.sum()),
        "outside_changed_pixels": int(np.count_nonzero(changed & outside)),
        "outside_max_channel_error": int(delta[outside].max()) if outside.any() else 0,
        "layer_outside_alpha_pixels": int(np.count_nonzero(layer[..., 3][outside])),
        "layer_replay_exact": bool(np.array_equal(replay, final)),
    }
    stats["passed"] = bool(stats["changed_pixels"] > 0 and stats["outside_changed_pixels"] == 0
                           and stats["layer_outside_alpha_pixels"] == 0 and stats["layer_replay_exact"])
    return stats, delta


def comparison(base, final, scale=1):
    h, w = base.shape[:2]
    canvas = Image.new("RGB", (w*2, h+24), "white")
    canvas.paste(Image.fromarray(base), (0, 24))
    canvas.paste(Image.fromarray(final), (w, 24))
    draw = ImageDraw.Draw(canvas)
    draw.text((5, 5), "BEFORE", fill="black")
    draw.text((w+5, 5), "AFTER", fill="black")
    if scale != 1:
        canvas = canvas.resize((canvas.width*scale, canvas.height*scale), Image.Resampling.NEAREST)
    return np.array(canvas)


def write_previews(out, base, final, rois):
    save_png(out/"comparison.png", comparison(base, final))
    files = ["final.png", "comparison.png", "mask-preview.png"]
    for i, roi in enumerate(rois):
        x0, y0, x1, y1 = box(roi["box"], base.shape)
        scale = roi.get("scale", 4)
        if type(scale) is not int or not 2 <= scale <= 8:
            raise ValueError("ROI scale must be integer 2..8")
        filename = "zoom-%02d.png" % i
        save_png(out/filename, comparison(base[y0:y1, x0:x1], final[y0:y1, x0:x1], scale))
        files.append(filename)
    return files


def verify_bundle(directory):
    out = Path(directory)
    report = json.loads((out/"report.json").read_text())
    errors = []
    for name, digest in report["artifacts"].items():
        path = out/name
        if not path.is_file() or sha256(path) != digest:
            errors.append("Artifact missing or changed: " + name)
        elif path.suffix == ".png":
            read_png_exact(path)  # Decode actual saved artifacts, including previews.
    for path, digest in report["inputs"].items():
        if not Path(path).is_file() or sha256(path) != digest:
            errors.append("Input missing or changed: " + path)
    base = read_png_exact(out/"base.png")
    final = read_png_exact(out/"final.png")
    allowed = read_png_exact(out/"allowed-mask.png") > 0
    layer = read_png_exact(out/"edit-layer.png")
    if not np.array_equal(base, read_image(report["source"], opaque=True)[..., :3]):
        errors.append("Canonical base does not match original input")
    stats, _ = pixel_check(base, final, allowed, layer)
    protected = read_png_exact(out/"protected-mask.png") > 0
    if np.any(allowed & protected):
        errors.append("Allowed/protected masks overlap")
    replay = Image.fromarray(base).convert("RGBA")
    for name in report["operation_layers"]:
        arr = read_png_exact(out/name)
        if arr.shape != (*base.shape[:2], 4) or np.any(arr[..., 3][~allowed]):
            errors.append("Operation layer leaks: " + name)
        replay = Image.alpha_composite(replay, Image.fromarray(arr))
    if not np.array_equal(np.array(replay)[..., :3], final):
        errors.append("Operation layers do not replay exactly")
    return {"passed": bool(stats["passed"] and not errors), "pixels": stats, "errors": errors,
            "visual_status": report.get("visual_review", {}).get("status", "pending")}


def accept_review(directory, record_path):
    out = Path(directory)
    result = verify_bundle(out)
    if not result["passed"]:
        raise ValueError("Pixel/integrity verification failed: " + str(result))
    report = json.loads((out/"report.json").read_text())
    record = json.loads(Path(record_path).read_text())
    if not record.get("reviewer") or record.get("status") not in ("passed", "failed"):
        raise ValueError("Review needs reviewer and passed/failed status")
    if not isinstance(record.get("unresolved"), list):
        raise ValueError("Review needs unresolved list")
    for name in report["visual_required"]:
        entry = record.get("inspected", {}).get(name, {})
        if entry.get("sha256") != sha256(out/name) or not str(entry.get("notes", "")).strip():
            raise ValueError("Missing current-image inspection evidence: " + name)
    checks = record.get("checks", {})
    for key in ("content", "contact", "occlusion", "perspective", "edges", "lighting"):
        value = checks.get(key, {})
        if value.get("status") not in ("passed", "failed", "not_applicable") or not value.get("notes"):
            raise ValueError("Incomplete visual check: " + key)
    if record["status"] == "passed" and (record["unresolved"] or any(v["status"] == "failed" for v in checks.values())
                                          or checks["content"]["status"] != "passed"):
        raise ValueError("Unresolved/failed checks cannot be marked passed")
    report["visual_review"] = record
    (out/"report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2)+"\n")
    return {"status": record["status"], "pixel_verification": result}
