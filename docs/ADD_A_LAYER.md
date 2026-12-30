# Adding your own layers

`terrainkit` deliberately stops at the terrain base: elevation, meshes, and
textures. Everything a specific project needs on top — water, roads, buildings,
docks, foliage, markers — is a **layer** you add yourself. This keeps the base
reusable: one project adds boats and piers, another adds a road network, and
neither drags the other's content along.

The trick that makes layers "just work" is that they all live in the **same
local frame** as the terrain: east/north/up in metres, origin at the area
centre. Build geometry in that frame, export it the same way, import it to the
same world origin, and it lines up with the ground.

## Sample the ground height anywhere

To place something on the terrain you need its height at a local `(east, north)`:

```python
import terrainkit as tk
area = tk.load("area.toml")

z = tk.dem.raw_dem(area, area.rings[0])     # (n, n) heights for the finest ring
# ...or sample a custom grid:
z, transform, n = tk.dem.sample(area, half_m=3000, step_m=5)
```

If you want to sit *exactly* on the curved static-mesh surface (Option A in
`UNREAL_IMPORT.md`), subtract the same curvature the meshes use:

```python
height_on_mesh = z_value - tk.dem.drop(east, north)
```

For a flat Landscape (Option B) there's no curvature to subtract.

## Export a layer as `.glb`

Reuse the bundled writer so your layer shares the terrain's axis convention
(positions are `(east, north, up)` in metres; it reorders them for Unreal):

```python
import numpy as np
from terrainkit import glb

pos = np.array([...])   # (V, 3) east, north, up  (metres)
nrm = np.array([...])   # (V, 3) normals
idx = np.array([...])   # (T, 3) triangle indices
glb.write(area.out / "my_layer.glb",
          [dict(name="my_layer", pos=pos, nrm=nrm, idx=idx)])
```

Import `my_layer.glb` into Unreal at world `(0, 0, 0)` — it aligns with the
terrain. (You don't have to use `.glb`; any exporter works as long as you keep
the east/north/up-metres frame and the ×100 metres→cm scale on import.)

## Ideas for layers

- **Water**: a flat (or wave-displaced) plane at a chosen lake/sea level.
- **Roads / paths**: ribbons from OpenStreetMap ways, draped on the sampled height.
- **Buildings**: extruded OSM footprints.
- **Foliage**: scatter points masked by the landcover texture, placed with the
  sampled height.
- **Markers / gameplay volumes**: anything positioned in local metres.

> The project this toolkit was extracted from is itself one big stack of layers
> (a lake, docks, boats, vegetation and more) on top of exactly this base — kept
> out of here so the base stays generic.
