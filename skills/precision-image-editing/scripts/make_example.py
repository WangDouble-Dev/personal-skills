#!/usr/bin/env python3
"""Generate synthetic engineering fixture + executable connection-edit recipe."""
import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw


def make_example(directory):
    root = Path(directory)
    root.mkdir(parents=True, exist_ok=False)
    rng = np.random.default_rng(7)
    rgb = np.clip(218+rng.integers(-4, 5, (320, 480, 1)), 0, 255).astype(np.uint8)
    im = Image.fromarray(np.repeat(rgb, 3, axis=2))
    d = ImageDraw.Draw(im)
    d.text((18, 18), "SYNTHETIC FIXTURE - CONNECT THE METAL BAR", fill=(40, 40, 40))
    for x in (80, 340):
        d.rectangle((x, 110, x+59, 240), fill=(56, 84, 104), outline=(25, 42, 57), width=3)
        for y in (125, 215):
            d.ellipse((x+19, y, x+36, y+17), fill=(176, 183, 188), outline=(30, 40, 50), width=2)
    for y in range(75, 95):
        c = 130 + int(80*np.sin((y-75)/19*np.pi))
        d.line((160, y, 319, y), fill=(c, c, min(255, c+5)))
    d.line((160, 75, 319, 75), fill=(245, 245, 250))
    im.save(root/"source.png")
    allowed = Image.new("L", im.size, 0)
    a = ImageDraw.Draw(allowed)
    a.rectangle((157, 72, 322, 97), fill=255)
    a.rectangle((140, 150, 339, 189), fill=255)
    allowed.save(root/"allowed.png")
    recipe = {
        "version": 1, "source": "source.png", "intent": "Move the floating bar to connect the inner faces of both supports.",
        "localization": {"method": "known synthetic coordinates", "coordinate_space": "oriented original pixels"},
        "allowed": {"mask": "allowed.png"},
        "protected": [{"rect": [80, 110, 140, 241]}, {"rect": [340, 110, 400, 241]}],
        "structure": {
            "connection_change": True, "objects": ["left support", "bar", "right support"],
            "depth_order": ["wall", "bar shadow", "bar", "support front faces"],
            "contact_surfaces": "Bar ends meet x=140 and x=340 at y=158..177; supports occlude hidden ends.",
            "occlusion": "Keep both support faces and bolts intact; bar visible only between faces.",
            "perspective": "Front-facing parallel supports; horizontal bar; affine scale in x.",
            "anchors": [[140, 158], [340, 158]],
            "acceptance": "No gap at either end, old bar removed, bolts and support faces unchanged."
        },
        "operations": [
            {"type": "patch", "source": "base", "crop": [158, 45, 322, 69], "mode": "affine",
             "src_points": [[0, 0], [163, 0], [0, 23]], "dst_points": [[158, 73], [321, 73], [158, 96]],
             "mask": {"rect": [158, 73, 322, 97]},
             "note": "Same-wall texture replaces the smooth patch left by the first Telea attempt."},
            {"type": "shadow", "mask": {"rect": [140, 158, 340, 178]}, "offset": [0, 4], "sigma": 2, "opacity": .3},
            {"type": "patch", "source": "base", "crop": [160, 75, 320, 95], "mode": "affine",
             "src_points": [[0, 0], [159, 0], [0, 19]], "dst_points": [[140, 158], [339, 158], [140, 177]],
             "mask": {"rect": [140, 158, 340, 178]}}
        ],
        "rois": [{"name": "left contact", "box": [125, 148, 175, 189], "scale": 4},
                 {"name": "right contact", "box": [305, 148, 355, 189], "scale": 4},
                 {"name": "old position repair", "box": [150, 65, 330, 105], "scale": 3}]
    }
    (root/"recipe.json").write_text(json.dumps(recipe, ensure_ascii=False, indent=2)+"\n")
    return root/"recipe.json"


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", required=True)
    print(make_example(p.parse_args().out))
