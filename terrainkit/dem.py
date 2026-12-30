"""Elevation sampling from Copernicus DEM tiles, plus noise and Earth curvature.

DEM tiles are read from ``<data>/dem/*.tif`` (download them with ``fetch``).
Heights are sampled onto the local grid of a ring. Earth curvature (with
atmospheric refraction) is applied as a drop that grows with distance from the
centre, so a far horizon falls away the way it does in the real world.
"""
import cv2
import numpy as np
import rasterio
from rasterio.transform import from_origin
from rasterio.warp import Resampling, reproject

EARTH_R = 6_371_000.0   # mean Earth radius, metres
REFRACTION = 0.87       # ~apparent curvature under standard atmospheric refraction


def drop(x, y):
    """Metres the surface falls at horizontal distance (x, y) from the origin."""
    return (x * x + y * y) / (2 * EARTH_R) * REFRACTION


def vertices(area, ring):
    """Pixel-centre transform and side count for a ring's terrain grid."""
    h, r = area.extent(ring.name), ring.step_m
    n = int(2 * h // r + 1)
    return from_origin(-h - r / 2, h + r / 2, r, r), n


def sample(area, half_m, step_m, coarse=None):
    """Sample all DEM tiles onto an (n, n) grid of the given extent and spacing.

    Returns (z, transform, n). Missing cells are filled with the minimum height.
    """
    if coarse is None:
        coarse = step_m >= 100
    n = int(2 * half_m // step_m + 1)
    t = from_origin(-half_m - step_m / 2, half_m + step_m / 2, step_m, step_m)
    z = np.full((n, n), np.nan, "f4")
    tiles = sorted((area.data / "dem").glob("*.tif"))
    if not tiles:
        raise FileNotFoundError(f"no DEM tiles in {area.data / 'dem'}; run fetch first")
    for f in tiles:
        part = np.full((n, n), np.nan, "f4")
        with rasterio.open(f) as s:
            reproject(rasterio.band(s, 1), part, dst_transform=t, dst_crs=area.crs, dst_nodata=np.nan,
                      num_threads=4, resampling=Resampling.average if coarse else Resampling.cubic_spline)
        z = np.where(np.isnan(z), part, z)
    return np.where(np.isnan(z), np.nanmin(z), z), t, n


def raw_dem(area, ring):
    return sample(area, area.extent(ring.name), ring.step_m)[0]


def fractal(n, res, waves, seed):
    """Band-limited noise with wavelengths given in metres; unit standard deviation."""
    rng = np.random.default_rng(seed)
    out = np.zeros((n, n), "f4")
    for w in waves:
        k = max(int(n * res / w) + 3, 4)
        out += cv2.resize(rng.standard_normal((k, k)).astype("f4"), (n, n),
                          interpolation=cv2.INTER_CUBIC) * (w / waves[0]) ** .8
    return out / out.std()


def add_detail(z, step_m, seed=1):
    """Add slope-scaled fractal detail below the DEM resolution (finest ring only)."""
    n = z.shape[0]
    zb = cv2.GaussianBlur(z, (0, 0), 2.5)
    gy, gx = np.gradient(zb, step_m)
    slope = np.hypot(gx, gy)
    return z + fractal(n, step_m, (90, 45, 22, 11), seed) * np.clip(.25 + 2.2 * slope, 0, 2.2)
