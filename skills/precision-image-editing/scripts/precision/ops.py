"""Reuse OpenCV geometry, LAB conversion, Gaussian blur and Telea/NS repair."""
import cv2
import numpy as np
from PIL import Image

from .io import read_image
from .masks import box, region, bounded_alpha


def number(value, low, high, label):
    value = float(value)
    if not np.isfinite(value) or not low <= value <= high:
        raise ValueError(label + " outside valid range")
    return value


def transform(source, target, mode):
    count = 3 if mode == "affine" else 4
    src, dst = np.asarray(source, np.float32), np.asarray(target, np.float32)
    if src.shape != (count, 2) or dst.shape != (count, 2) or not np.isfinite([src, dst]).all():
        raise ValueError("Transform needs paired finite points")
    for pts in (src, dst):
        if abs(cv2.contourArea(pts)) < 1e-3 or (count == 4 and not cv2.isContourConvex(pts)):
            raise ValueError("Degenerate or unordered transform points")
    matrix = cv2.getAffineTransform(src, dst) if count == 3 else cv2.getPerspectiveTransform(src, dst)
    full = np.vstack((matrix, [0, 0, 1])) if count == 3 else matrix
    if not np.isfinite(matrix).all() or np.linalg.cond(full) > 1e10:
        raise ValueError("Unstable transform")
    if count == 4:
        denom = np.c_[src, np.ones(count)] @ full[2]
        if np.any(np.abs(denom) < 1e-8) or np.min(denom)*np.max(denom) <= 0:
            raise ValueError("Perspective crosses infinity")
    return matrix


def warp_rgba(asset, matrix, size):
    # Premultiplication prevents dark/colored fringes from transparent donor pixels.
    a = asset[..., 3:4].astype(np.float32)/255
    premul = np.concatenate((asset[..., :3].astype(np.float32)*a, a), axis=2)
    fn = cv2.warpAffine if matrix.shape == (2, 3) else cv2.warpPerspective
    warped = fn(premul, matrix, size, flags=cv2.INTER_LINEAR,
                borderMode=cv2.BORDER_CONSTANT, borderValue=0)
    alpha = np.clip(warped[..., 3], 0, 1)
    rgb = np.divide(warped[..., :3], alpha[..., None],
                    out=np.zeros_like(warped[..., :3]), where=alpha[..., None] > 1e-7)
    return np.clip(np.rint(rgb), 0, 255).astype(np.uint8), alpha


def match_color(rgb, sample, reference, target_sample, strength):
    if np.count_nonzero(sample) < 4 or np.count_nonzero(target_sample) < 4:
        raise ValueError("Color matching requires at least four sampled pixels")
    src = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB).astype(np.float32)
    dst = cv2.cvtColor(reference, cv2.COLOR_RGB2LAB).astype(np.float32)
    a, b = src[sample], dst[target_sample]
    # Clamp variance gain to avoid amplifying noise on flat surfaces.
    gain = np.clip(b.std(axis=0)/np.maximum(a.std(axis=0), 1), .5, 2)
    adjusted = (src-a.mean(axis=0))*gain+b.mean(axis=0)
    mixed = np.clip(np.rint(src*(1-strength)+adjusted*strength), 0, 255).astype(np.uint8)
    return cv2.cvtColor(mixed, cv2.COLOR_LAB2RGB)


def composite(base, rgb, alpha):
    layer = np.dstack((rgb, np.rint(np.clip(alpha, 0, 1)*255).astype(np.uint8)))
    result = Image.alpha_composite(Image.fromarray(base).convert("RGBA"), Image.fromarray(layer))
    return np.array(result)[..., :3], layer


def apply_operation(current, original, op, allowed, inputs):
    kind = op["type"]
    common = {"type", "mask", "feather", "opacity", "note"}
    fields = {
        "patch": {"source", "crop", "source_mask", "mode", "src_points", "dst_points", "color_match"},
        "color": {"color_match", "gain", "bias"},
        "inpaint": {"radius", "method"},
        "shadow": {"offset", "sigma", "color"},
    }
    if kind not in fields or set(op)-common-fields[kind]:
        raise ValueError("Unknown operation or parameters: " + str(op))
    mask = region(op["mask"], current.shape, inputs)
    alpha = bounded_alpha(mask, allowed, op.get("feather", 0))
    opacity = number(op.get("opacity", 1), 0, 1, "opacity")
    rgb = current.copy()
    if kind == "patch":
        asset = np.dstack((original, np.full(original.shape[:2], 255, np.uint8))) if op["source"] == "base" else read_image(inputs.path(op["source"]))
        if "source_mask" in op:
            sm = region(op["source_mask"], asset.shape, inputs)
            asset[..., 3] = np.rint(asset[..., 3].astype(float)*sm/255).astype(np.uint8)
        if "crop" in op:
            x0, y0, x1, y1 = box(op["crop"], asset.shape)
            asset = asset[y0:y1, x0:x1].copy()
        mode = op.get("mode", "perspective")
        if mode not in ("affine", "perspective"):
            raise ValueError("mode must be affine or perspective")
        matrix = transform(op["src_points"], op["dst_points"], mode)
        rgb, donor_alpha = warp_rgba(asset, matrix, (current.shape[1], current.shape[0]))
        alpha *= donor_alpha
    elif kind == "color":
        gain = np.asarray(op.get("gain", [1, 1, 1]), dtype=float)
        bias = np.asarray(op.get("bias", [0, 0, 0]), dtype=float)
        if gain.shape != (3,) or bias.shape != (3,) or not np.isfinite([gain, bias]).all():
            raise ValueError("gain/bias need three finite RGB values")
        rgb = np.clip(np.rint(rgb*gain+bias), 0, 255).astype(np.uint8)
    elif kind == "inpaint":
        radius = number(op.get("radius", 3), .1, 100, "inpaint radius")
        methods = {"telea": cv2.INPAINT_TELEA, "ns": cv2.INPAINT_NS}
        if op.get("method", "telea") not in methods:
            raise ValueError("method must be telea or ns")
        if np.all(mask > 0):
            raise ValueError("Inpainting needs unmasked context")
        bgr = cv2.cvtColor(current, cv2.COLOR_RGB2BGR)
        repaired = cv2.inpaint(bgr, (mask > 0).astype(np.uint8)*255, radius, methods[op.get("method", "telea")])
        rgb = cv2.cvtColor(repaired, cv2.COLOR_BGR2RGB)
    elif kind == "shadow":
        offset = np.asarray(op.get("offset", [0, 0]), float)
        if offset.shape != (2,) or not np.isfinite(offset).all():
            raise ValueError("offset needs finite dx,dy")
        sigma = number(op.get("sigma", 2), 0, 1000, "shadow sigma")
        alpha = cv2.warpAffine(alpha, np.array([[1, 0, offset[0]], [0, 1, offset[1]]]),
                               (current.shape[1], current.shape[0]), borderMode=cv2.BORDER_CONSTANT)
        if sigma:
            alpha = cv2.GaussianBlur(alpha, (0, 0), sigma, borderType=cv2.BORDER_CONSTANT)
        # Shadow can expand within the predeclared allowed area, never beyond it.
        alpha[~allowed] = 0
        color = np.asarray(op.get("color", [0, 0, 0]), float)
        if color.shape != (3,) or not np.isfinite(color).all() or np.any(color < 0) or np.any(color > 255):
            raise ValueError("shadow color needs three values in 0..255")
        rgb[:] = np.rint(color).astype(np.uint8)
    if "color_match" in op:
        cfg = op["color_match"]
        if set(cfg)-{"target", "strength"}:
            raise ValueError("Unknown color_match field")
        target = region(cfg["target"], current.shape, inputs) > 0
        rgb = match_color(rgb, alpha > .5, current, target,
                          number(cfg.get("strength", 1), 0, 1, "color strength"))
    alpha *= opacity
    alpha[~allowed] = 0
    result, layer = composite(current, rgb, alpha)
    if np.array_equal(result, current):
        raise ValueError("Operation changed no pixels; check mask, alignment and opacity")
    return result, layer
