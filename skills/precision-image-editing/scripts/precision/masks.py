"""Masks use canonical image coordinates, x right / y down."""
import cv2
import numpy as np
from PIL import Image


def simple_polygon(points):
    points = [tuple(map(int, p)) for p in points]
    if len(set(points)) != len(points):
        return False

    def cross(a, b, c):
        return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])

    def on(a, b, p):
        return min(a[0], b[0]) <= p[0] <= max(a[0], b[0]) and min(a[1], b[1]) <= p[1] <= max(a[1], b[1])

    n = len(points)
    for i in range(n):
        a, b = points[i], points[(i+1) % n]
        for j in range(i+1, n):
            if j == i+1 or (i == 0 and j == n-1):
                continue
            c, d = points[j], points[(j+1) % n]
            p, q, r, s = cross(a, b, c), cross(a, b, d), cross(c, d, a), cross(c, d, b)
            if (p*q < 0 and r*s < 0) or any((v == 0 and on(x, y, z)) for v, x, y, z in
                    ((p, a, b, c), (q, a, b, d), (r, c, d, a), (s, c, d, b))):
                return False
    return True


def box(value, shape):
    h, w = shape[:2]
    if len(value) != 4 or any(type(v) is not int for v in value):
        raise ValueError("Box must be integer [x0,y0,x1,y1], half-open")
    x0, y0, x1, y1 = value
    if not (0 <= x0 < x1 <= w and 0 <= y0 < y1 <= h):
        raise ValueError("Box is empty or outside image")
    return x0, y0, x1, y1


def region(spec, shape, inputs):
    h, w = shape[:2]
    if not isinstance(spec, dict) or len(spec) != 1:
        raise ValueError("Region must contain exactly one of rect/ellipse/polygon/mask")
    kind, data = next(iter(spec.items()))
    out = np.zeros((h, w), np.uint8)
    if kind in ("rect", "ellipse"):
        x0, y0, x1, y1 = box(data, shape)
        if kind == "rect":
            out[y0:y1, x0:x1] = 255
        else:
            yy, xx = np.mgrid[y0:y1, x0:x1]
            inside = ((xx + .5 - (x0+x1)/2)/((x1-x0)/2))**2 + ((yy + .5 - (y0+y1)/2)/((y1-y0)/2))**2 <= 1
            out[y0:y1, x0:x1] = inside.astype(np.uint8)*255
    elif kind == "polygon":
        pts = np.asarray(data, dtype=np.float64)
        if pts.ndim != 2 or pts.shape[1] != 2 or len(pts) < 3 or not np.isfinite(pts).all():
            raise ValueError("Polygon needs at least three finite x,y points")
        if np.any(pts != np.rint(pts)) or np.any(pts < 0) or np.any(pts[:, 0] >= w) or np.any(pts[:, 1] >= h):
            raise ValueError("Polygon points must be integer image coordinates")
        if abs(cv2.contourArea(pts.astype(np.float32))) < .5 or not simple_polygon(pts):
            raise ValueError("Degenerate or self-intersecting polygon")
        cv2.fillPoly(out, [pts.astype(np.int32)], 255)
    elif kind == "mask":
        with Image.open(inputs.path(data)) as im:
            if im.mode != "L" or im.size != (w, h) or im.getexif().get(274, 1) != 1:
                raise ValueError("Mask must be oriented L-mode image of exact canvas size")
            out = np.array(im)
    else:
        raise ValueError("Unknown region type: " + kind)
    if not np.any(out):
        raise ValueError("Empty mask")
    return out


def bounded_alpha(mask, allowed, feather=0):
    if not np.isfinite(feather) or feather < 0:
        raise ValueError("Feather sigma must be finite and nonnegative")
    if np.any((mask > 0) & ~allowed):
        raise ValueError("Operation mask exceeds allowed region or touches protected pixels")
    alpha = mask.astype(np.float32) / 255
    if feather:
        alpha = cv2.GaussianBlur(alpha, (0, 0), feather, borderType=cv2.BORDER_CONSTANT) * alpha
    alpha[~allowed] = 0
    return alpha


def overlay(base, allowed, protected):
    view = base.copy()
    for mask, color in ((allowed, (255, 140, 0)), (protected, (0, 180, 255))):
        view[mask] = np.rint(view[mask]*.55 + np.array(color)*.45).astype(np.uint8)
    return view
