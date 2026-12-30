"""terrainkit — real-world terrain (heightmaps, meshes, textures) for Unreal.

Pick an area, pull open elevation + imagery, and export both a 16-bit heightmap
(for the Unreal Landscape import) and LOD terrain meshes with Earth curvature
(for a static-mesh workflow), plus aligned colour/landcover textures. The output
is a bare terrain base; add your own layers (water, roads, buildings, foliage...)
downstream in the same local coordinate frame.

Typical use::

    import terrainkit as tk
    area = tk.load("area.toml")
    tk.fetch(area)                 # download DEM + imagery (network, cached)
    tk.build(area)                 # terrain meshes -> out/terrain_*.glb
    tk.export_heightmap(area)      # out/heightmap_<ring>.png (+ .json scale)
    for r in area.rings:
        tk.color(area, r.name)     # out/color_<ring>.png
"""
from . import dem, glb
from .config import Area, Ring, load
from .fetch import fetch, imagery, landcover
from .fetch import dem as fetch_dem
from .mesh import build, build_ring
from .heightmap import export as export_heightmap
from .texture import color
from .texture import landcover as landcover_texture

__all__ = [
    "Area", "Ring", "load",
    "fetch", "fetch_dem", "imagery", "landcover",
    "build", "build_ring",
    "export_heightmap",
    "color", "landcover_texture",
    "dem", "glb",
]
