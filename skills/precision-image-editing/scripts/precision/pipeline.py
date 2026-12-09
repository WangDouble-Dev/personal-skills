"""Replayable recipe -> immutable source, layers, review bundle."""
import json
import platform
from pathlib import Path

import cv2
import numpy as np
import PIL

from .io import Inputs, read_image, read_png_exact, save_png, sha256
from .masks import box, region, overlay
from .ops import apply_operation
from .verify import pixel_check, write_previews, verify_bundle


def render(recipe_path, output):
    recipe_path = Path(recipe_path).resolve()
    inputs = Inputs(recipe_path.parent)
    recipe = json.loads(inputs.path(str(recipe_path)).read_text())
    valid = {"version", "source", "allowed", "protected", "operations", "rois", "structure", "intent", "localization"}
    if set(recipe)-valid or recipe.get("version") != 1:
        raise ValueError("Unsupported recipe version or unknown root fields")
    if not recipe.get("intent") or not recipe.get("localization"):
        raise ValueError("Record intent and localization evidence before editing")
    if not isinstance(recipe.get("operations"), list) or not recipe["operations"]:
        raise ValueError("At least one operation is required")
    if not recipe.get("rois"):
        raise ValueError("At least one critical detail ROI is required")
    structure = recipe.get("structure", {})
    if type(structure.get("connection_change")) is not bool:
        raise ValueError("structure.connection_change must explicitly be true/false")
    if structure["connection_change"]:
        for key in ("objects", "depth_order", "contact_surfaces", "occlusion", "perspective", "anchors", "acceptance"):
            if not structure.get(key):
                raise ValueError("Connection change needs structure." + key)
    source = inputs.path(recipe["source"])
    base = read_image(source, opaque=True)[..., :3]
    base.setflags(write=False)
    allowed = region(recipe["allowed"], base.shape, inputs) > 0
    protected = np.zeros(base.shape[:2], bool)
    for spec in recipe.get("protected", []):
        protected |= region(spec, base.shape, inputs) > 0
    allowed &= ~protected
    if not allowed.any() or allowed.all():
        raise ValueError("Local edit needs nonempty allowed region and unchanged context")
    for roi in recipe["rois"]:
        if set(roi)-{"name", "box", "scale"} or not roi.get("name"):
            raise ValueError("ROI needs name, box, optional scale")
        box(roi["box"], base.shape)
    cv2.setNumThreads(1)
    cv2.ocl.setUseOpenCL(False)
    cv2.setRNGSeed(0)
    current, layers = base.copy(), []
    for op in recipe["operations"]:
        current, layer = apply_operation(current, base, op, allowed, inputs)
        if np.any(current[~allowed] != base[~allowed]):
            raise ValueError("Internal invariant violated: pixels outside allowed region changed")
        layers.append(layer)
    changed = np.any(current != base, axis=2)
    flat = np.zeros((*base.shape[:2], 4), np.uint8)
    flat[changed, :3] = current[changed]
    flat[changed, 3] = 255
    if not inputs.unchanged():
        raise ValueError("Input files changed during render")
    # A fresh output directory prevents accidental overwrite of any prior work/input.
    out = Path(output).resolve()
    out.mkdir(parents=True, exist_ok=False)
    def resolved_recipe(value):
        if isinstance(value, list):
            return [resolved_recipe(item) for item in value]
        if isinstance(value, dict):
            return {key: str((recipe_path.parent/item).resolve())
                    if key in ("source", "mask") and isinstance(item, str) and item != "base"
                    else resolved_recipe(item) for key, item in value.items()}
        return value
    (out/"recipe-original.json").write_text(json.dumps(recipe, ensure_ascii=False, indent=2)+"\n")
    (out/"recipe.json").write_text(json.dumps(resolved_recipe(recipe), ensure_ascii=False, indent=2)+"\n")
    save_png(out/"base.png", base)
    save_png(out/"final.png", current)
    save_png(out/"edit-layer.png", flat)
    save_png(out/"allowed-mask.png", allowed.astype(np.uint8)*255)
    save_png(out/"protected-mask.png", protected.astype(np.uint8)*255)
    save_png(out/"mask-preview.png", overlay(base, allowed, protected))
    layer_names = []
    for i, layer in enumerate(layers):
        name = "operation-%02d.png" % i
        save_png(out/name, layer)
        layer_names.append(name)
    # Verify persisted bytes, not only in-memory arrays.
    stats, delta = pixel_check(read_png_exact(out/"base.png"), read_png_exact(out/"final.png"),
                               read_png_exact(out/"allowed-mask.png") > 0, read_png_exact(out/"edit-layer.png"))
    save_png(out/"diff-x8.png", np.clip(delta*8, 0, 255).astype(np.uint8))
    visual = write_previews(out, base, current, recipe["rois"])
    report = {
        "source": str(source), "inputs": inputs.hashes,
        "environment": {"python": platform.python_version(), "platform": platform.platform(),
                        "numpy": np.__version__, "pillow": PIL.__version__, "opencv": cv2.__version__,
                        "opencv_threads": 1, "opencl": False, "rng_seed": 0},
        "implementation_sha256": {str(p.relative_to(Path(__file__).parent.parent)): sha256(p)
                                  for p in sorted(Path(__file__).parent.parent.rglob("*.py"))},
        "baseline": "EXIF-oriented, ICC-converted 8-bit sRGB; untagged inputs assumed sRGB",
        "pixel_verification": stats, "operation_layers": layer_names,
        "visual_required": visual, "visual_review": {"status": "pending"},
        "artifacts": {p.name: sha256(p) for p in sorted(out.iterdir()) if p.is_file()},
    }
    (out/"report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2)+"\n")
    review = {
        "reviewer": "", "status": "pending", "unresolved": [],
        "inspected": {name: {"sha256": sha256(out/name), "notes": ""} for name in visual},
        "checks": {key: {"status": "pending", "notes": ""} for key in
                   ("content", "contact", "occlusion", "perspective", "edges", "lighting")},
    }
    (out/"review-template.json").write_text(json.dumps(review, ensure_ascii=False, indent=2)+"\n")
    result = verify_bundle(out)
    if not result["passed"]:
        raise ValueError("Saved output failed verification: " + str(result))
    return {"output": str(out), "status": "pixel_pass_visual_pending", "verification": result}
