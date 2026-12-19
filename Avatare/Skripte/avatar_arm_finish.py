"""Bake arm contours and add elbow-driven shape keys to isolated master copies.

Blender -b --factory-startup --disable-autoexec --python-exit-code 1 \
 --python Avatare/Skripte/avatar_arm_finish.py -- --source tmp/arm-final/masters \
 --output tmp/anatomy/masters
"""
import argparse
from pathlib import Path
import sys

import bpy
from mathutils import Vector
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from avatar_jannik_shoulder import _welded_graph
from avatar_registry import AVATARS
from avatar_rig import rest_pair
from avatar_outfits import SLOTS

# Relative contour strengths (deltoid, anterior, posterior, forearm).
# Radii come from each mesh, not a common cylinder.
PROFILES = {
    'anton_drieger': (.84, .82, .88, .80),
    'colten_derozen': (1.02, .97, 1.04, 1.02),
    'ian_francis': (.72, .76, .74, .82),
    'jannik_schumann': (.97, 1.02, .92, .96),
    'johnny_schwarz': (1.05, 1.04, .98, 1.07),
    'mark_phillips': (.85, .90, .80, .84),
    'mateo_busch': (.95, .92, .99, .94),
    'matthias_schweighoefer': (.93, .88, .94, .89),
}


def smooth(x, lo, hi):
    u = np.clip((x-lo)/(hi-lo), 0, 1)
    return u*u*(3-2*u)


def bell(x, center, width):
    return np.exp(-((x-center)/width)**2)


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-10)


def flex_driver(key, rig, side, reach):
    driver = key.driver_add('value').driver
    var = driver.variables.new()
    var.name = 'reach'
    var.type = 'LOC_DIFF'
    for target, bone in zip(var.targets, ('UpperArm', 'Hand')):
        target.id = rig
        target.bone_target = f'b__{side}_{bone}__'
        target.transform_space = 'WORLD_SPACE'
    driver.expression = f'min(1,max(0,(0.986-reach/{reach:.9f})/0.395))'


def arm_fields(points, joints, profile):
    """Metres, mirrored to positive X. Preserve the axillary floor and hands."""
    shoulder, elbow, wrist = joints
    upper, lower = elbow-shoulder, wrist-elbow
    t = (points-shoulder) @ upper / (upper @ upper)
    u = (points-elbow) @ lower / (lower @ lower)
    mix = smooth(t, .88, 1.12)[:, None]
    radial = ((points-shoulder-t[:, None]*upper)*(1-mix)
              + (points-elbow-u[:, None]*lower)*mix)
    radius = np.linalg.norm(radial, axis=1)
    n = unit(radial)
    front = -n[:, 1]
    outer = n @ unit(np.array([-upper[2], 0., upper[0]]))
    x, _, z = points.T
    gate = (smooth(x, .203, .253) * smooth(t, -.09, .12)
            * (1-smooth(u, .89, 1.015)) * (1-smooth(radius, .089, .111)))
    # Keep a buffer around the entire rooted crease, including sleeve seams.
    gate *= np.maximum(smooth(x, .218, .254), smooth(z, 1.47, 1.515))
    cap, biceps, triceps, forearm = profile
    anterior = smooth(front, -.10, .96)
    posterior = smooth(-front, -.06, .94)
    lateral = smooth(outer, -.25, .92)
    contour = cap * (.071*bell(t, .19, .145) - .025*bell(t, .375, .077))*lateral
    contour += biceps * (.091*bell(t, .55, .205) - .032*bell(t, .825, .107))*anterior
    contour += triceps * (.073*bell(t, .49, .24) - .018*bell(t, .79, .13))*posterior
    contour -= .019*bell(t, .57, .22)*lateral
    contour += (.034*posterior - .026*anterior)*bell(u, .0, .084)
    contour += forearm * (.067*bell(u, .233, .19)*(.4+.6*lateral)
                          + .039*bell(u, .32, .22)*anterior - .02*bell(u, .68, .18))
    contour += (.025*outer**2-.014)*bell(u, .87, .08)
    flex = (biceps * anterior * (.136*bell(t, .51, .185)-.044*bell(t, .78, .115))
            - .021*posterior*bell(t, .55, .21)
            + .064*bell(u, .0, .13)*(1-anterior)
            + .04*forearm*lateral*bell(u, .23, .165))
    scale = np.minimum(radius, .063)*gate
    return (n*(scale*contour)[:, None], n*(scale*flex)[:, None], gate,
            gate*(.21*bell(u, 0, .125)+.14*bell(u, .90, .10)+.11*bell(t, .19, .14)))


def refine(obj, rig):
    """Split long arm edges once. Use the adjacent normals to round midpoints."""
    import bmesh
    mesh = obj.data
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.normal_update()
    bm.verts.ensure_lookup_table()
    coords = np.array([v.co[:] for v in bm.verts])
    active = np.zeros(len(coords), dtype=bool)
    for side, sign in [('L', 1), ('R', -1)]:
        mirror = np.array([sign, 1, 1])
        joints = np.array([obj.matrix_world.inverted() @ rig.matrix_world @
                           rig.data.bones[f'b__{side}_{k}__'].head_local
                           for k in ('UpperArm', 'Forearm', 'Hand')])
        active |= arm_fields(coords*mirror, joints*mirror, (1, 1, 1, 1))[2] > .07
    # Exclude non-arm surfaces in the bounding volume.
    arm_groups = {g.index for g in obj.vertex_groups if any(
        name in g.name for name in ('UpperArm', 'ShoulderTwist', 'Forearm', '_Hand__', '_Elbow__'))}
    for v in np.flatnonzero(active):
        if sum(g.weight for g in mesh.vertices[v].groups if g.group in arm_groups) < .35:
            active[v] = False
    edges = [e for e in bm.edges if all(active[v.index] for v in e.verts)
             and .012 < e.calc_length() < .095]
    if edges:
        def key(v):
            return tuple(round(x, 5) for x in v)
        normals = {}
        for v in bm.verts:
            if active[v.index]:
                normals.setdefault(key(v.co), Vector((0, 0, 0)))
                normals[key(v.co)] += v.normal
        offsets = {}
        for edge in edges:
            a, b = [v.co for v in edge.verts]
            na, nb = normals[key(a)].normalized(), normals[key(b)].normalized()
            chord = b-a
            # Cubic Hermite midpoint, with the chord projected onto both
            # tangent planes. Shared coordinates use the same correction.
            delta = (nb*nb.dot(chord) - na*na.dot(chord))*.125
            if delta.length > .0028:
                delta.length = .0028
            offsets[key((a+b)*.5)] = delta
        result = bmesh.ops.subdivide_edges(bm, edges=edges, cuts=1,
                                           use_grid_fill=True, smooth=0.)
        for v in result['geom_inner']:
            if not isinstance(v, bmesh.types.BMVert):
                continue
            delta = offsets.get(key(v.co))
            if delta is not None:
                v.co += delta
                for layer in bm.verts.layers.shape.values():
                    v[layer] += delta
        bm.to_mesh(mesh)
        mesh.update()
    bm.free()


def finish(obj, rig, profile):
    mesh = obj.data
    if obj.get('arm_finish') or mesh.users > 1:
        raise ValueError(f'Expected an independent untreated mesh: {obj.name}')
    refine(obj, rig)
    regions, coords, adj = _welded_graph(mesh)
    points = np.asarray(coords, dtype=float)
    ids = np.empty(len(mesh.vertices), dtype=int)
    for i, group in enumerate(regions):
        ids[group] = i
    groups = list(obj.vertex_groups)
    total = np.zeros_like(points)
    shapes = []
    influence = np.zeros(len(points))
    for side, sign in [('L', 1), ('R', -1)]:
        mirror = np.array([sign, 1, 1])
        joints = np.array([obj.matrix_world.inverted() @ rig.matrix_world @
                           rig.data.bones[f'b__{side}_{k}__'].head_local
                           for k in ('UpperArm', 'Forearm', 'Hand')])
        delta, flex, gate, joint = arm_fields(points*mirror, joints*mirror, profile)
        arm_groups = {g.index for g in groups if g.name.startswith(f'b__{side}_')
                      and g.name.split('_')[3] in ('UpperArm', 'ShoulderTwist', 'Forearm',
                                                   'ForearmTwist', 'Hand', 'Elbow')}
        # The spatial field alone would also catch loose clothing or accessories.
        for i in np.flatnonzero(gate):
            weights = [sum(g.weight for g in mesh.vertices[v].groups if g.group in arm_groups)
                       for v in regions[i]]
            if max(weights) < .35:
                gate[i] = joint[i] = 0
                delta[i] = flex[i] = 0
        total += delta*mirror
        influence += gate
        shapes.append((side, flex*mirror, np.linalg.norm(joints[2]-joints[0])))
        # Diffuse only arm weights. Keep unrelated influences and original
        # joint totals, using the same neighbours across split UV vertices.
        def weights_at(i):
            return {g.group: g.weight for g in mesh.vertices[regions[i][0]].groups
                    if g.group in arm_groups}

        updates = {}
        for i in np.flatnonzero(joint > .005):
            local = weights_at(i)
            ring = [weights_at(j) for j in sorted(adj[i])]
            if not local or not ring:
                continue
            avg = {k: sum(row.get(k, 0) for row in ring)/len(ring) for k in local}
            if sum(avg.values()) < .001:
                continue
            ratio = sum(local.values())/sum(avg.values())
            updates[i] = {k: w*(1-joint[i])+avg[k]*ratio*joint[i] for k, w in local.items()}
        for i, weights in updates.items():
            for k, w in weights.items():
                groups[k].add(regions[i], float(w), 'REPLACE')
    # One bounded normal-only relaxation pass removes high frequency ridges
    # without translating edge loops along the arm or changing topology.
    for i in np.flatnonzero(influence):
        if len(adj[i]) < 3:
            continue
        normal = np.array(mesh.vertices[regions[i][0]].normal)
        lap = points[sorted(adj[i])].mean(axis=0)-points[i]
        total[i] += normal * np.clip(lap @ normal, -.003, .003)*.28*influence[i]
    affected = np.flatnonzero(influence[ids] > 0)
    if not len(affected):
        raise ValueError(f'No arm region on {obj.name}')
    for v in affected:
        vec = Vector(total[ids[v]])
        mesh.vertices[v].co += vec
        if mesh.shape_keys:
            for key in mesh.shape_keys.key_blocks:
                key.data[v].co += vec
    mesh.update()
    # Keep interpolated split normals. Re-encoding every loop would also
    # quantize unrelated custom face normals.
    if not mesh.shape_keys:
        obj.shape_key_add(name='Basis', from_mix=False)
    for side, flex, reach in shapes:
        key = obj.shape_key_add(name='ArmFlex_'+side, from_mix=False)
        for v in np.flatnonzero(np.linalg.norm(flex[ids], axis=1) > 1e-7):
            key.data[v].co += Vector(flex[ids[v]])
        flex_driver(key, rig, side, reach)
    obj['arm_finish'] = 'v1'
    print('ARM', obj.name, len(affected), 'max mm', round(1000*np.linalg.norm(total, axis=1).max(), 2), flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--source', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--avatar', choices=AVATARS, action='append')
    args = parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    args.output.mkdir(parents=True, exist_ok=True)
    for avatar in args.avatar or AVATARS:
        source = (args.source/(avatar+'.blend')).resolve()
        target = (args.output/source.name).resolve()
        if target.exists() or not source.is_file():
            raise ValueError(f'Check source and use a fresh destination for {avatar}')
        bpy.ops.wm.open_mainfile(filepath=str(source), load_ui=False, use_scripts=False)
        body, rig = rest_pair(bpy.context.scene)
        variants = {o.get('visible_outfit_variant'): o for o in rig.children}
        variants['basis'] = body
        for slot in SLOTS:
            finish(variants[slot], rig, PROFILES[avatar])
        bpy.ops.wm.save_as_mainfile(filepath=str(target), check_existing=False)


if __name__ == '__main__':
    main()
