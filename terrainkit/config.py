"""Area configuration and the shared local coordinate frame.

Everything derives from an ``area.toml``: a centre (lat/lon) that becomes the
origin of a local east/north/up frame in metres, and a list of concentric
square *rings* (finest first) that set resolution and extent. The projection is
an azimuthal-equidistant centred on that point, so distances near the centre are
close to true metres.
"""
import math
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from pyproj import CRS as _CRS, Transformer
from rasterio.transform import from_origin


@dataclass
class Ring:
    """One square level of detail, centred on the area origin."""
    name: str
    half_m: float          # requested half-side, in metres (snapped to the grid)
    step_m: float          # vertex spacing of the terrain mesh, in metres
    skirt_m: float = 0.0   # downward skirt on the edges to hide seams (0 = auto)
    parts: int = 1         # split the ring into parts x parts meshes
    detail: bool = False   # add sub-DEM fractal detail to this ring's mesh
    tex_px: int = 2048     # colour / landcover texture resolution for this ring

    def skirt(self):
        return self.skirt_m if self.skirt_m > 0 else max(10.0, 3 * self.step_m)


@dataclass
class Area:
    name: str
    lat: float
    lon: float
    rings: list
    imagery_date: str
    heightmap_ring: str
    heightmap_size: int
    root: Path
    data: Path
    out: Path
    crs: object = field(default=None)
    to_local: object = field(default=None)
    to_lonlat: object = field(default=None)

    def __post_init__(self):
        self.crs = _CRS.from_proj4(
            f"+proj=aeqd +lat_0={self.lat} +lon_0={self.lon} +datum=WGS84 +units=m +no_defs")
        self.to_local = Transformer.from_crs(4326, self.crs, always_xy=True)
        self.to_lonlat = Transformer.from_crs(self.crs, 4326, always_xy=True)
        self.data.mkdir(parents=True, exist_ok=True)
        self.out.mkdir(parents=True, exist_ok=True)

    # --- rings -------------------------------------------------------------
    def ring(self, name):
        for r in self.rings:
            if r.name == name:
                return r
        raise KeyError(f"no ring named {name!r}; have {[r.name for r in self.rings]}")

    def coarsest_step(self):
        return max(r.step_m for r in self.rings)

    def extent(self, name):
        """Half-side snapped to a multiple of the coarsest step, so rings nest."""
        s = self.coarsest_step()
        return int(round(self.ring(name).half_m / s)) * s

    def inner_extent(self, name):
        """Extent of the next finer ring (the hole this ring leaves), or 0."""
        i = [r.name for r in self.rings].index(name)
        return self.extent(self.rings[i - 1].name) if i > 0 else 0.0

    # --- geographic helpers ------------------------------------------------
    def grid_transform(self, name, px):
        h = self.extent(name)
        return from_origin(-h, h, px, px)

    def lonlat_box(self, name):
        """Bounding box (west, south, east, north) in degrees covering a ring."""
        h = self.extent(name)
        lo, la = self.to_lonlat.transform([-h, h, -h, h, 0, 0], [-h, -h, h, h, h, -h])
        return min(lo), min(la), max(lo), max(la)


def load(path="area.toml", data="data", out="out"):
    root = Path(path).resolve().parent
    cfg = tomllib.loads(Path(path).read_text())
    c = cfg["center"]
    rings = [Ring(**r) for r in cfg["ring"]]
    hm = cfg.get("heightmap", {})
    return Area(
        name=cfg.get("name", "terrain"),
        lat=c["lat"], lon=c["lon"],
        rings=rings,
        imagery_date=cfg.get("imagery", {}).get("date", ""),
        heightmap_ring=hm.get("ring", rings[0].name),
        heightmap_size=hm.get("size", 0),
        root=root,
        data=(root / data).resolve(),
        out=(root / out).resolve(),
    )
