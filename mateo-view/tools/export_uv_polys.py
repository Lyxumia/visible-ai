#!/usr/bin/env python3
"""Export head polygons with world-space center/normal + UV corners for texture masks.

Run inside Blender on the final blend:
  Blender -b mateo-view/blender/mateo_view.blend --python mateo-view/tools/export_uv_polys.py -- \
      mateo-view/tools/head_uv_polys.json

The JSON is consumed by tools/prepare_mpfb_textures.py to paint facial/beard/stubble
zones into the derived skin texture in UV space (no reference pixels are copied).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import bpy

out = Path(sys.argv[sys.argv.index("--") + 1]) if "--" in sys.argv else Path("head_uv_polys.json")
body = bpy.data.objects["Mateo_Body"]
me = body.data
uv = me.uv_layers.active.data
mat = body.matrix_world
rows = []
for poly in me.polygons:
    c = mat @ poly.center
    if c.z < 1.50:
        continue
    n = (mat.to_3x3() @ poly.normal).normalized()
    rows.append({
        "c": [round(float(c.x), 6), round(float(c.y), 6), round(float(c.z), 6)],
        "n": [round(float(n.x), 6), round(float(n.y), 6), round(float(n.z), 6)],
        "uv": [[round(float(uv[li].uv[0]), 6), round(float(uv[li].uv[1]), 6)] for li in poly.loop_indices],
        "v": [[round(float((mat @ me.vertices[me.loops[li].vertex_index].co).x), 6),
               round(float((mat @ me.vertices[me.loops[li].vertex_index].co).y), 6),
               round(float((mat @ me.vertices[me.loops[li].vertex_index].co).z), 6)]
              for li in poly.loop_indices],
    })
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(json.dumps({"polys": rows}, separators=(",", ":")))
print(f"WROTE {out} polys={len(rows)}")
