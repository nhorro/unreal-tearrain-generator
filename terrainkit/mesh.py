"""Terrain meshes, one per ring, written as .glb for Unreal.

Each ring is a square grid of DEM heights. A ring leaves a square hole in the
middle for the finer ring that sits inside it, and drops a vertical skirt around
every open edge so the seams between rings are never see-through. Earth curvature
is baked into the vertex heights. Large rings can be split into parts x parts
pieces to keep each mesh a manageable size.
"""
import numpy as np

from . import glb
from .dem import add_detail, drop, raw_dem, vertices


def build_ring(area, ring):
    """Build one ring and write ``terrain_<ring>[_ab].glb`` into the output dir.

    Returns the list of written file paths.
    """
    r = ring.step_m
    h = area.extent(ring.name)
    _, n = vertices(area, ring)
    z = raw_dem(area, ring)
    if ring.detail:
        z = add_detail(z, r)

    ax = np.arange(n) * r - h
    x, y = np.meshgrid(ax, -ax)
    zc = z - drop(x, y)
    gy, gx = np.gradient(zc, r)
    nrm = np.stack([-gx, gy, np.ones_like(gx)], -1)
    nrm /= np.linalg.norm(nrm, axis=-1, keepdims=True)
    uv = np.stack([(x + h) / (2 * h), (h - y) / (2 * h)], -1)

    hole = area.inner_extent(ring.name)
    parts = max(1, ring.parts)
    depth = ring.skirt()
    c = (n - 1) // parts
    written = []

    for a in range(parts):
        for b in range(parts):
            # The grid has odd side length, so c = (n-1)//parts tiles it exactly
            # for parts in {1, 2}; any remainder is a thin outer strip the skirt covers.
            i, j = np.meshgrid(np.arange(a * c, (a + 1) * c),
                               np.arange(b * c, (b + 1) * c), indexing="ij")
            # Drop the quads that fall inside the hole left for the finer ring.
            keep = ~((np.abs(x[i, j] + r / 2) < hole) & (np.abs(y[i, j] - r / 2) < hole))
            i, j = i[keep], j[keep]
            if not len(i):
                continue
            v = lambda p, q: p * n + q
            tri = np.concatenate([np.stack([v(i, j), v(i + 1, j), v(i + 1, j + 1)], -1),
                                  np.stack([v(i, j), v(i + 1, j + 1), v(i, j + 1)], -1)])
            pos = np.stack([x, y, zc], -1).reshape(-1, 3)
            nn, uu = nrm.reshape(-1, 3), uv.reshape(-1, 2)
            used, tri = np.unique(tri, return_inverse=True)
            tri = tri.reshape(-1, 3)
            P, N, U = pos[used], nn[used], uu[used]
            # Skirt: every edge used by a single triangle is a boundary edge.
            ed = np.concatenate([tri[:, [0, 1]], tri[:, [1, 2]], tri[:, [2, 0]]])
            key = np.sort(ed, 1)
            _, first, cnt = np.unique(key[:, 0] * len(used) + key[:, 1], return_index=True, return_counts=True)
            e = ed[first[cnt == 1]]
            ids = np.unique(e)
            m = {k: len(P) + q for q, k in enumerate(ids)}
            dn = np.vectorize(m.get)(e)
            P = np.vstack([P, P[ids] - [0, 0, depth]])
            N = np.vstack([N, N[ids]])
            U = np.vstack([U, U[ids]])
            tri = np.vstack([tri, np.stack([e[:, 0], dn[:, 0], e[:, 1]], -1),
                             np.stack([e[:, 1], dn[:, 0], dn[:, 1]], -1)])
            name = f"terrain_{ring.name}" + (f"_{a}{b}" if parts > 1 else "")
            path = area.out / f"{name}.glb"
            glb.write(path, [dict(name=f"terrain_{ring.name}", pos=P, nrm=N, uv=U, idx=tri)])
            written.append(path)

    print(f"{ring.name}: {n} verts/side, {len(written)} mesh(es), peak {round(float(z.max()))} m", flush=True)
    return written


def build(area, rings=None):
    """Build every ring (or a named subset)."""
    names = rings or [r.name for r in area.rings]
    out = []
    for name in names:
        out += build_ring(area, area.ring(name))
    return out
