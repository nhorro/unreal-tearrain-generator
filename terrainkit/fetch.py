"""Download open elevation and imagery for an area into ``<data>/``.

Sources (each keeps its own licence — see the README):
  DEM        Copernicus DEM GLO-30 (1 degree COG tiles, global)
  imagery    Sentinel-2 L2A "visual" product for one date (via earth-search STAC)
  landcover  ESA WorldCover 2021 (10 m, optional)

Everything is reprojected into the area's local frame and cached, so re-running
skips what already exists.
"""
import concurrent.futures as cf
import math
import time

import numpy as np
import rasterio
import requests
from rasterio.warp import Resampling, reproject

S = requests.Session()
S.headers["User-Agent"] = "unreal-terrain-generation/0.1"


def _download(url, path):
    if path.exists():
        return path
    path.parent.mkdir(parents=True, exist_ok=True)
    with S.get(url, stream=True, timeout=180) as r:
        r.raise_for_status()
        tmp = path.with_suffix(".part")
        with open(tmp, "wb") as f:
            for b in r.iter_content(1 << 20):
                f.write(b)
    tmp.rename(path)
    print("  ", path.name, (path.stat().st_size >> 20), "MB", flush=True)
    return path


def _dem_tile(lat, lon):
    ns, ew = ("N" if lat >= 0 else "S"), ("E" if lon >= 0 else "W")
    return f"Copernicus_DSM_COG_10_{ns}{abs(lat):02d}_00_{ew}{abs(lon):03d}_00_DEM"


def dem(area):
    """Download every 1-degree DEM tile that touches the coarsest ring."""
    w, s, e, n = area.lonlat_box(area.rings[-1].name)
    for la in range(math.floor(s), math.floor(n) + 1):
        for lo in range(math.floor(w), math.floor(e) + 1):
            t = _dem_tile(la, lo)
            _download(f"https://copernicus-dem-30m.s3.amazonaws.com/{t}/{t}.tif",
                      area.data / "dem" / f"{t}.tif")


def _warp(area, urls, ring, name, bands, resampling, overview=None):
    """Read just the needed window of each COG and mosaic it into the local grid."""
    out = area.data / "raster" / f"{name}_{ring.name}.npy"
    if out.exists():
        return
    px = 2 * area.extent(ring.name) / ring.tex_px
    n = ring.tex_px
    t = area.grid_transform(ring.name, px)

    def one(u):
        part = np.zeros((bands, n, n), "uint8")
        with rasterio.open(u, **({} if overview is None else {"overview_level": overview})) as src:
            reproject(rasterio.band(src, list(range(1, bands + 1))), part, dst_transform=t, dst_crs=area.crs,
                      src_nodata=0, dst_nodata=0, resampling=resampling, warp_mem_limit=256)
        return part

    acc = np.zeros((bands, n, n), "uint8")
    with cf.ThreadPoolExecutor(5) as pool:
        for part in pool.map(one, urls):
            hole = (acc == 0).all(0)
            acc[:, hole] = part[:, hole]
    out.parent.mkdir(parents=True, exist_ok=True)
    np.save(out, acc)
    print("  ", out.name, acc.shape, f"covered {100 * (acc != 0).any(0).mean():.0f}%", flush=True)


def imagery(area, rings=None):
    """Fetch the Sentinel-2 'visual' product for the configured date, per ring."""
    if not area.imagery_date:
        print("   no imagery date set; skipping", flush=True)
        return
    w, s, e, n = area.lonlat_box(area.rings[-1].name)
    d = area.imagery_date
    r = S.post("https://earth-search.aws.element84.com/v1/search", timeout=60,
               json=dict(collections=["sentinel-2-l2a"], bbox=[w, s, e, n],
                         datetime=f"{d}T00:00:00Z/{d}T23:59:59Z", limit=100))
    r.raise_for_status()
    feats = sorted(r.json()["features"], key=lambda f: f["properties"]["s2:nodata_pixel_percentage"])
    urls = [x["assets"]["visual"]["href"] for x in feats]
    print("   Sentinel-2:", len(urls), "scenes", flush=True)
    for ring in [area.ring(x) for x in (rings or [r.name for r in area.rings])]:
        px = 2 * area.extent(ring.name) / ring.tex_px
        ov = None if px < 15 else (0 if px < 45 else 1)
        _warp(area, urls, ring, "color", 3, Resampling.cubic if px < 10 else Resampling.average, ov)


def _worldcover_tiles(w, s, e, n):
    """ESA WorldCover tile names (3-degree grid, SW corner) covering a box."""
    out = []
    for la in range(int(math.floor(s / 3) * 3), int(math.floor(n / 3) * 3) + 1, 3):
        for lo in range(int(math.floor(w / 3) * 3), int(math.floor(e / 3) * 3) + 1, 3):
            ns, ew = ("N" if la >= 0 else "S"), ("E" if lo >= 0 else "W")
            out.append(f"{ns}{abs(la):02d}{ew}{abs(lo):03d}")
    return out


def landcover(area, rings=None):
    """Optional: fetch ESA WorldCover rasters for the finer rings."""
    w, s, e, n = area.lonlat_box(area.rings[-1].name)
    urls = [f"https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/"
            f"ESA_WorldCover_10m_2021_v200_{t}_Map.tif" for t in _worldcover_tiles(w, s, e, n)]
    for ring in [area.ring(x) for x in (rings or [r.name for r in area.rings])]:
        _warp(area, urls, ring, "cover", 1, Resampling.nearest)


def fetch(area, with_dem=True, with_imagery=True, with_landcover=False):
    """Fetch everything enabled. Returns nothing; results are cached under <data>/."""
    env = dict(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", GDAL_HTTP_MULTIRANGE="YES", GDAL_CACHEMAX=1024)
    with rasterio.Env(**env):
        if with_dem:
            print("dem", flush=True); dem(area)
        if with_landcover:
            print("landcover", flush=True); landcover(area)
        if with_imagery:
            print("imagery", flush=True); imagery(area)
