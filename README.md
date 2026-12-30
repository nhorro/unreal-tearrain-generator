# unreal-terrain-generation

Turn a patch of the real world into terrain for **Unreal Engine**. Pick an area,
pull open elevation and satellite imagery, and export:

- a **16-bit heightmap** for the Unreal *Landscape* import, **and**
- **LOD terrain meshes** (`.glb`) with Earth curvature baked in, for a static-mesh
  workflow, **plus**
- aligned **colour / landcover textures**.

The result is a clean terrain **base**. Each project adds its own layers — water,
roads, buildings, foliage — in the same local coordinate frame. The toolkit stays
layer-free on purpose, so it's reusable across very different scenes.

> Extracted from a larger Unreal project (a lake scene) to be shared on its own.
> None of that scene's content lives here — just the terrain pipeline.

![pipeline](docs/pipeline.svg)

## What it produces

| File (in `out/`) | What it is |
|---|---|
| `terrain_<ring>*.glb` | Terrain meshes, one set per LOD ring, Earth curvature baked in |
| `heightmap_<ring>.png` + `.json` | 16-bit heightmap and the exact Unreal import scale (XY, Z) |
| `color_<ring>.png` | sRGB albedo from Sentinel-2, aligned to the terrain |
| `landcover_<ring>.png` | Optional class-weight texture (trees / grass / bare / water) |

## Install

Python 3.11+ (tested on 3.12).

```bash
python -m venv .venv && .venv/bin/pip install -r requirements.txt
```

## Quick start (notebook)

```bash
.venv/bin/jupyter lab notebooks/terrain.ipynb
```

The notebook walks the whole flow: pick the area, fetch sources, preview the
elevation, then export the meshes, heightmap and textures. First run needs
network (to download DEM + imagery); everything is cached under `data/`.

## Quick start (script)

```python
import terrainkit as tk

area = tk.load("area.toml")
tk.fetch(area)                 # DEM + Sentinel-2 (network, cached under data/)
tk.build(area)                 # out/terrain_*.glb
tk.export_heightmap(area)      # out/heightmap_<ring>.png + .json
for r in area.rings:
    tk.color(area, r.name)     # out/color_<ring>.png
```

Then bring the output into Unreal — see **[docs/UNREAL_IMPORT.md](docs/UNREAL_IMPORT.md)**.

## Choosing the area — `area.toml`

A centre point becomes the origin of a local **east/north/up** frame in metres.
Concentric square **rings** (finest first) set the resolution and how far the
terrain reaches; each ring leaves a hole for the finer one inside it.

```toml
name = "example-terrain"

[center]
lat = -41.05
lon = -71.535

[[ring]]
name = "near"
half_m = 3000      # half the side length
step_m = 5         # mesh vertex spacing
detail = true      # add sub-DEM fractal detail (finest ring)
tex_px = 4096

[[ring]]
name = "mid"
half_m = 12000
step_m = 30
parts = 2          # split into parts×parts meshes

[[ring]]
name = "far"
half_m = 40000
step_m = 120
parts = 2

[imagery]
date = "2026-01-09"   # a clear Sentinel-2 day over the area

[heightmap]
ring = "near"         # which ring to also export as a 16-bit heightmap
size = 2017           # Unreal likes 63·n+1 (505, 1009, 2017, 4033…); 0 = native
```

The example is a mountain-and-lake region (Nahuel Huapi, Argentina) that makes a
nice terrain. Swap in your own coordinates. Rings can be scaled up a lot; very
large far rings just cost RAM and import time.

## Coordinate frame

Local **east/north/up**, metres, origin at the area centre. In Unreal (after the
glTF ×100 metres→cm): **X = north, Y = east, Z = up**, terrain reference at Z ≈ 0.
Add layers in this same frame and they line up — see
**[docs/ADD_A_LAYER.md](docs/ADD_A_LAYER.md)**.

## Data sources & attribution

This tool downloads third-party open data at runtime. The **code** is MIT
(`LICENSE`); the **data** keeps each provider's terms — attribute them in
anything you publish:

| Data | Source | Terms |
|---|---|---|
| Elevation | Copernicus DEM GLO-30 (ESA / Airbus) | Free use with attribution |
| Imagery | Sentinel-2 L2A (Copernicus / ESA), via the Element 84 Earth Search STAC | Free use with attribution |
| Landcover | ESA WorldCover 2021 | CC BY 4.0 |

Nothing is redistributed here — it's fetched on demand into `data/` (gitignored).

## Notes & limits

- The **heightmap** is the plain DEM: no Earth curvature, no fractal detail
  (those are mesh-only, so Landscapes stay predictable and editable).
- The heightmap is a **single tile**. For world-partition-scale builds you'd tile
  it yourself; the mesh rings are the intended path for very large areas.
- Copernicus DEM is ~30 m; `detail = true` adds believable sub-resolution relief
  on the finest ring but it's synthetic, not measured.
- Big far rings use a lot of RAM to import into Unreal. Start small.

## License

MIT for the code — see [`LICENSE`](LICENSE). Data sources as above.
