"""Canonical 8-bit sRGB image IO; source files are never written."""
import hashlib
import io
from pathlib import Path

import numpy as np
from PIL import Image, ImageCms, ImageOps

SRGB = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read_image(path, opaque=False):
    with Image.open(path) as raw:
        if getattr(raw, "n_frames", 1) != 1:
            raise ValueError("Multi-frame images require an explicitly selected frame")
        if raw.mode not in ("RGB", "RGBA", "L"):
            raise ValueError("Only 8-bit RGB/RGBA/L supported; convert other formats explicitly")
        im = ImageOps.exif_transpose(raw)
        alpha = im.convert("RGBA").getchannel("A")
        rgb = im.convert("RGB")
        profile = raw.info.get("icc_profile")
        if profile:
            rgb = ImageCms.profileToProfile(
                rgb, ImageCms.ImageCmsProfile(io.BytesIO(profile)),
                ImageCms.createProfile("sRGB"), outputMode="RGB")
        rgb.putalpha(alpha)
        result = np.array(rgb, dtype=np.uint8)
    if opaque and np.any(result[..., 3] != 255):
        raise ValueError("Base must be opaque; transparent donor assets are supported")
    return result


def save_png(path, array):
    Image.fromarray(array).save(path, format="PNG", icc_profile=SRGB)


def read_png_exact(path):
    with Image.open(path) as im:
        im.load()
        if im.format != "PNG":
            raise ValueError("Verification requires lossless PNG")
        return np.array(im)


class Inputs:
    def __init__(self, root):
        self.root = Path(root)
        self.hashes = {}

    def path(self, value):
        path = (self.root / value).resolve()
        digest = sha256(path)
        if str(path) in self.hashes and self.hashes[str(path)] != digest:
            raise ValueError("Input changed during execution: " + str(path))
        self.hashes[str(path)] = digest
        return path

    def unchanged(self):
        return all(sha256(p) == h for p, h in self.hashes.items())
