"""Colour and (optional) landcover textures for the terrain.

``color`` turns the Sentinel-2 "visual" product into an sRGB albedo PNG, one per
ring, aligned to the terrain UVs. ``landcover`` turns an ESA WorldCover raster
into a weight texture whose channels are broad surface classes, so a downstream
project can drive a layered material (rock vs vegetation vs bare ground) however
it likes. Both read the ``.npy`` rasters produced by ``fetch``.
"""
import cv2
import numpy as np

# ESA WorldCover 2021 class codes -> output channel (R, G, B, A).
#   R trees(10)  G grass/crops(30,40)  B bare/rock/snow(60,70)  A water+wetland(80,90,95)
WORLDCOVER = {10: 0, 20: 1, 30: 1, 40: 1, 50: 1, 60: 2, 70: 2, 95: 3, 90: 3, 80: 3, 100: 1}
_REFLECT = 0.36   # scales the 8-bit "visual" product to a gentle linear albedo


def color(area, ring_name):
    """Write ``color_<ring>.png`` (sRGB albedo) and return its path."""
    ring = area.ring(ring_name)
    raw = area.data / "raster" / f"color_{ring.name}.npy"
    if not raw.exists():
        raise FileNotFoundError(f"{raw} missing; run fetch(imagery=True) first")
    c = np.load(raw).transpose(1, 2, 0).astype("f4") / 255
    lin = c * _REFLECT
    srgb = np.where(lin < .0031308, lin * 12.92, 1.055 * np.clip(lin, 1e-6, 1) ** (1 / 2.4) - .055)
    img = (np.clip(srgb, 0, 1) * 255).astype("u1")
    if img.shape[0] != ring.tex_px:
        interp = cv2.INTER_AREA if ring.tex_px < img.shape[0] else cv2.INTER_CUBIC
        img = cv2.resize(img, (ring.tex_px, ring.tex_px), interpolation=interp)
    path = area.out / f"color_{ring.name}.png"
    cv2.imwrite(str(path), img[..., ::-1])   # RGB -> BGR for OpenCV
    print(f"color {ring.name}: {ring.tex_px}px, mean albedo {lin.mean((0, 1)).round(3)}", flush=True)
    return path


def landcover(area, ring_name):
    """Write ``landcover_<ring>.png``: a 4-channel class-weight texture, or skip."""
    ring = area.ring(ring_name)
    raw = area.data / "raster" / f"cover_{ring.name}.npy"
    if not raw.exists():
        print(f"landcover {ring.name}: no raster ({raw.name}); run fetch(landcover=True) to enable", flush=True)
        return None
    cov = np.load(raw)[0]
    w = np.zeros((*cov.shape, 4), "f4")
    for code, ch in WORLDCOVER.items():
        w[..., ch] += (cov == code)
    # Soften edges a touch so material transitions are not hard stair-steps.
    w = cv2.GaussianBlur(w, (0, 0), 1.0)
    s = w.sum(-1, keepdims=True)
    w = np.where(s > 0, w / s, w)
    img = (np.clip(w, 0, 1) * 255).astype("u1")
    if img.shape[0] != ring.tex_px:
        img = cv2.resize(img, (ring.tex_px, ring.tex_px), interpolation=cv2.INTER_LINEAR)
    path = area.out / f"landcover_{ring.name}.png"
    cv2.imwrite(str(path), img[..., [2, 1, 0, 3]])   # RGBA -> BGRA
    print(f"landcover {ring.name}: {ring.tex_px}px (R trees G grass B bare A water)", flush=True)
    return path
