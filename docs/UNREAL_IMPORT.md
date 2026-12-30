# Importing into Unreal

`terrainkit` gives you two ways to get the terrain into Unreal. Use whichever
fits your project — or both.

## Coordinate frame

Everything is built in a local **east / north / up** frame in **metres**, with
the origin at the area centre from `area.toml`. The `.glb` writer reorders axes
so that, once imported, Unreal sees:

- **X = north, Y = east, Z = up**, in centimetres (Unreal scales glTF metres ×100).
- The terrain's reference height is around **Z = 0**.

Keep every layer you add later in this same frame and it will line up (see
[ADD_A_LAYER.md](ADD_A_LAYER.md)).

## Option A — Static meshes (`terrain_<ring>*.glb`)

Best when you want the multi-LOD rings and the baked Earth curvature (useful for
long view distances / a visible horizon).

1. **Import** `out/terrain_*.glb` with the glTF importer (Interchange, enabled by
   default in UE5) or Datasmith. Leave import scale at its default — the meshes
   already carry their true local positions in metres and Unreal applies the ×100.
2. **Place** each imported mesh at world location **(0, 0, 0)** with no rotation.
   Because the vertices hold absolute local coordinates, the rings drop into
   place around the origin and nest into each other's holes automatically.
3. **Material**: assign `color_<ring>.png` as Base Color. The mesh UVs run 0→1
   across the whole ring, so `color_near` maps onto `terrain_near`, etc. Mark the
   meshes **Nanite** for cheap high-poly rendering.

The near ring can be millions of triangles; raise its `parts` in `area.toml` if
your importer struggles with a single large mesh.

## Option B — Landscape (`heightmap_<ring>.png`)

Best when you want Unreal's standard editable **Landscape** (sculpt/paint tools,
landscape materials).

1. **Landscape mode → Manage → New → Import from File.**
2. **Heightmap**: pick `out/heightmap_<ring>.png` (16-bit). Choose an overall
   resolution from Unreal's recommended list — the default export size `2017`
   (= 63 × 32 + 1) is one of them.
3. **Scale**: open `out/heightmap_<ring>.json` and type in the numbers:
   - **Scale X = Scale Y = `unreal_scale_xy`** (cm per quad)
   - **Scale Z = `unreal_scale_z`**
   The sidecar also lists `z_min_m` / `z_max_m`: heightmap value 0 maps to the
   lowest point, 65535 to the highest. Move the Landscape actor in Z so its base
   sits where you want relative to Z = 0.
4. **Colour**: use `color_<ring>.png` as a landscape material texture, or
   `landcover_<ring>.png` (if you fetched WorldCover) as weights for a layered
   material — R trees, G grass, B bare/rock, A water.

> Note: the heightmap is the plain DEM — **no Earth curvature** and no fractal
> detail (those are mesh-only, by design, so Landscapes stay predictable).

## Which one?

| | Static meshes (A) | Landscape (B) |
|---|---|---|
| Multi-LOD rings to the horizon | yes | one tile |
| Earth curvature | yes | no |
| Editable with sculpt/paint tools | no | yes |
| Landscape material layers | manual | native |
