"""Minimal binary glTF (.glb) writer.

Unreal imports glTF (x, y, z) as 100 * (x, z, y) centimetres. We feed positions
as (east, north, up) in metres and write them reordered so that, once imported,
the axes line up with Unreal's convention: X = north, Y = east, Z = up, with the
terrain's reference height at Z = 0.
"""
import json
import struct

import numpy as np


def write(path, prims):
    """Write one mesh with one or more primitives.

    Each prim is a dict with:
      name          material name
      pos           (n, 3) float, columns = (east, north, up) in metres
      nrm           (n, 3) float normals, same ordering as pos
      idx           (m, 3) int triangle indices
      uv            optional (n, 2) float, V pointing down
      col           optional (n, 4) float RGBA in 0..1 (linear), stored as 8-bit
    """
    blob, views, accs, out, mats = bytearray(), [], [], [], []

    def acc(a, typ, comp, target, bounds=False, norm=False):
        blob.extend(b"\0" * (-len(blob) % 4))
        b = a.tobytes()
        views.append(dict(buffer=0, byteOffset=len(blob), byteLength=len(b), target=target))
        blob.extend(b)
        d = dict(bufferView=len(views) - 1, componentType=comp, count=len(a), type=typ)
        if norm:
            d["normalized"] = True
        if bounds:
            d["min"], d["max"] = a.min(0).tolist(), a.max(0).tolist()
        accs.append(d)
        return len(accs) - 1

    for p in prims:
        g = lambda k: np.asarray(p[k])[:, [1, 2, 0]].astype("<f4")   # (e, n, u) -> glTF (north, up, east)
        at = dict(POSITION=acc(g("pos"), "VEC3", 5126, 34962, True), NORMAL=acc(g("nrm"), "VEC3", 5126, 34962))
        if "uv" in p:
            at["TEXCOORD_0"] = acc(np.asarray(p["uv"], "<f4"), "VEC2", 5126, 34962)
        if "col" in p:
            at["COLOR_0"] = acc((np.clip(p["col"], 0, 1) * 255).astype("u1"), "VEC4", 5121, 34962, norm=True)
        i = acc(np.asarray(p["idx"], "<u4").reshape(-1), "SCALAR", 5125, 34963)
        mats.append(dict(name=p["name"], pbrMetallicRoughness=dict(metallicFactor=0, roughnessFactor=.9)))
        out.append(dict(attributes=at, indices=i, material=len(mats) - 1))
    blob.extend(b"\0" * (-len(blob) % 4))
    j = json.dumps(dict(asset=dict(version="2.0"), scene=0, scenes=[dict(nodes=[0])],
                        nodes=[dict(mesh=0, name=path.stem)], meshes=[dict(name=path.stem, primitives=out)],
                        materials=mats, accessors=accs, bufferViews=views, buffers=[dict(byteLength=len(blob))])).encode()
    j += b" " * (-len(j) % 4)
    path.write_bytes(struct.pack("<4sII", b"glTF", 2, 28 + len(j) + len(blob))
                     + struct.pack("<I4s", len(j), b"JSON") + j
                     + struct.pack("<I4s", len(blob), b"BIN\0") + bytes(blob))
