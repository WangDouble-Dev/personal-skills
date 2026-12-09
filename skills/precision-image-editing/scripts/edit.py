#!/usr/bin/env python3
"""Render, verify, review or locate; all editing is local and deterministic."""
import argparse
import json
import sys
from pathlib import Path

import cv2
import numpy as np

from precision.io import read_image
from precision.pipeline import render
from precision.verify import verify_bundle, accept_review


def locate(source, reference):
    image = cv2.cvtColor(read_image(source)[..., :3], cv2.COLOR_RGB2GRAY)
    template = cv2.cvtColor(read_image(reference)[..., :3], cv2.COLOR_RGB2GRAY)
    h, w = template.shape
    if h > image.shape[0] or w > image.shape[1] or template.std() < 1:
        raise ValueError("Template must fit source and contain distinct texture")
    scores = cv2.matchTemplate(image, template, cv2.TM_CCOEFF_NORMED)
    _, best, _, (x, y) = cv2.minMaxLoc(scores)
    others = scores.copy()
    others[max(0, y-h//2):y+h//2+1, max(0, x-w//2):x+w//2+1] = -1
    second = float(others.max())
    return {"candidate_box": [x, y, x+w, y+h], "score": best,
            "second_nonlocal_score": second, "score_gap": best-second,
            "status": "candidate_requires_visual_check",
            "limitation": "Same-scale, same-orientation template only; no semantic recognition"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("render")
    p.add_argument("--recipe", required=True)
    p.add_argument("--out", required=True)
    p = sub.add_parser("verify")
    p.add_argument("--bundle", required=True)
    p = sub.add_parser("review")
    p.add_argument("--bundle", required=True)
    p.add_argument("--record", required=True)
    p = sub.add_parser("locate")
    p.add_argument("--source", required=True)
    p.add_argument("--reference", required=True)
    args = parser.parse_args()
    try:
        if args.command == "render":
            result = render(args.recipe, args.out)
        elif args.command == "verify":
            result = verify_bundle(args.bundle)
        elif args.command == "review":
            result = accept_review(args.bundle, args.record)
        else:
            result = locate(args.source, args.reference)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 2 if result.get("passed") is False or result.get("status") == "failed" else 0
    except (ValueError, KeyError, TypeError, OSError, cv2.error) as exc:
        print(json.dumps({"status": "error", "message": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
