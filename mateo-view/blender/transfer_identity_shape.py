#!/usr/bin/env python3
"""Topology-safe transfer of an edited head/body duplicate into a shape key.

Adapted from the supplied MATEO shape-key template for the actual MPFB2 build:
the head is part of `Mateo_Body` (13k+ vertices, armature-bound, UV-mapped), so
the edited duplicate is `Mateo_Body_EDIT` (same object transform) and the key is
created on `Mateo_Body`. In addition to vertex/polygon counts the adapter checks
loop/edge topology, polygon vertex indices and UV layers, preserves existing
shape keys (never overwrites `identity_mateo`), and leaves the new key at 0.0.

Usage in Blender (not on the only original .blend):
  BASE_NAME = "Mateo_Body"; EDIT_NAME = "Mateo_Body_EDIT"; KEY_NAME = "identity_mateo"
  python: from transfer_identity_shape import transfer_shape_key; transfer_shape_key(base, edited, KEY_NAME)
"""
from __future__ import annotations

import bpy

BASE_NAME = "Mateo_Body"
EDIT_NAME = "Mateo_Body_EDIT"
KEY_NAME = "identity_mateo"


def transfer_shape_key(base, edited, key_name: str = KEY_NAME, *, initial_value: float = 0.0) -> dict:
    """Validate topology equality and write edited coordinates into a new shape key on `base`."""
    if base is None or edited is None:
        raise RuntimeError("Basis- oder bearbeitetes Kopfobjekt nicht gefunden.")
    if base.type != "MESH" or edited.type != "MESH":
        raise RuntimeError("Beide Objekte müssen Meshes sein.")
    if base is edited or base.data is edited.data:
        raise RuntimeError("Basis und bearbeiteter Kopf müssen verschieden sein.")
    bm, em = base.data, edited.data
    if len(bm.vertices) != len(em.vertices):
        raise RuntimeError(f"Unterschiedliche Vertexzahl: {len(bm.vertices)} vs {len(em.vertices)} "
                           "(Remesh/Retopologie nicht erlaubt).")
    if len(bm.polygons) != len(em.polygons):
        raise RuntimeError("Unterschiedliche Polygonzahl.")
    if len(bm.edges) != len(em.edges) or len(bm.loops) != len(em.loops):
        raise RuntimeError("Unterschiedliche Edge-/Loop-Topologie.")
    for i, (a, b) in enumerate(zip(bm.polygons, em.polygons)):
        if tuple(a.vertices) != tuple(b.vertices):
            raise RuntimeError(f"Topologie stimmt bei Polygon {i} nicht überein: {tuple(a.vertices)} vs {tuple(b.vertices)}")
    bm_uv = tuple(uv.name for uv in bm.uv_layers)
    em_uv = tuple(uv.name for uv in em.uv_layers)
    if bm_uv != em_uv:
        raise RuntimeError(f"UV-Layer unterschiedlich: {bm_uv} vs {em_uv}")
    if bm.shape_keys and key_name in bm.shape_keys.key_blocks:
        raise RuntimeError(f"Shape Key '{key_name}' existiert bereits; nichts überschrieben.")

    # Preserve existing keys: only create Basis if this mesh has no shape keys yet.
    if bm.shape_keys is None:
        base.shape_key_add(name="Basis", from_mix=False)
        basis_created = True
    else:
        basis_created = False
        if not bm.shape_keys.key_blocks or bm.shape_keys.key_blocks[0].name != "Basis":
            raise RuntimeError("Vorhandene Shape Keys haben keinen 'Basis'-Key an Index 0.")

    key = base.shape_key_add(name=key_name, from_mix=False)
    to_base = base.matrix_world.inverted() @ edited.matrix_world
    for i, vertex in enumerate(em.vertices):
        key.data[i].co = to_base @ vertex.co
    key.value = float(initial_value)
    # Keep the evaluated shape deterministic if the base already had other keys.
    print(f"Fertig: '{key_name}' mit {len(em.vertices)} Vertices angelegt "
          f"(Topologie geprüft, Basis neu={basis_created}, Wert={key.value:.2f}).")
    return {
        "key": key_name,
        "vertices": len(em.vertices),
        "polygons": len(em.polygons),
        "basis_created": basis_created,
        "value": key.value,
    }


def main():
    base = bpy.data.objects.get(BASE_NAME)
    edited = bpy.data.objects.get(EDIT_NAME)
    transfer_shape_key(base, edited, KEY_NAME, initial_value=0.0)


if __name__ == "__main__":
    main()
