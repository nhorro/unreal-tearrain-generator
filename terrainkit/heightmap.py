"""16-bit heightmap export for the Unreal Landscape import workflow.

Produces a single square 16-bit greyscale PNG for one ring, plus a JSON sidecar
with the numbers you type into Unreal's Landscape import dialog (XY scale and Z
scale). The heightmap is the raw DEM for the ring; curvature and fractal detail
are left off so the result is the plain, predictable terrain a Landscape expects.
"""
import json

import cv2
import numpy as np

from .dem import sample

# Unreal stores landscape height as uint16 where the 0..65535 range spans
# [-256, 255.992] m at Z scale 100. So a terrain of `z_range` metres needs
# Z scale = z_range / 512 * 100.
UE_Z_RANGE_AT_SCALE_100 = 512.0


def export(area, ring_name=None, size=None, detail=False):
    """Write ``heightmap_<ring>.png`` (+ ``.json``) and return the sidecar dict."""
    ring = area.ring(ring_name or area.heightmap_ring)
    h = area.extent(ring.name)
    size = size or area.heightmap_size or int(2 * h // ring.step_m + 1)
    step = 2 * h / (size - 1)
    z, _, n = sample(area, h, step)
    z = z[:size, :size]
    if detail:
        from .dem import add_detail
        z = add_detail(z, step)

    zmin, zmax = float(z.min()), float(z.max())
    zrange = max(zmax - zmin, 1e-6)
    u16 = np.clip((z - zmin) / zrange * 65535, 0, 65535).astype("u2")
    path = area.out / f"heightmap_{ring.name}.png"
    cv2.imwrite(str(path), u16)

    meta = dict(
        ring=ring.name,
        size=size,
        world_size_m=round(2 * h, 3),
        meters_per_pixel=round(step, 4),
        z_min_m=round(zmin, 3),
        z_max_m=round(zmax, 3),
        z_range_m=round(zrange, 3),
        # Numbers for Unreal's "Import from File" landscape dialog:
        unreal_scale_xy=round(step * 100, 4),                             # cm per quad (Scale X and Y)
        unreal_scale_z=round(zrange / UE_Z_RANGE_AT_SCALE_100 * 100, 4),  # Scale Z
        note="Place the landscape so its lowest point sits at z_min_m; value 0 = z_min, 65535 = z_max.",
    )
    (area.out / f"heightmap_{ring.name}.json").write_text(json.dumps(meta, indent=2))
    print(f"heightmap {ring.name}: {size}x{size}, {meta['meters_per_pixel']} m/px, "
          f"relief {meta['z_range_m']} m -> UE Z scale {meta['unreal_scale_z']}", flush=True)
    return meta
