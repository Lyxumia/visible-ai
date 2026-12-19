"""Contract for the four exported slots of each rig, including sparse morphs."""
import hashlib
import os
from pathlib import Path
import unittest

import numpy as np

from Avatare.Skripte.avatar_body_hair import AVATARS, load_glb, read_float_accessor
from Avatare.Skripte.avatar_outfits import SLOTS


def buffer(doc, data, index):
    view = doc['bufferViews'][index]
    offset = view.get('byteOffset', 0)
    return data[offset:offset + view['byteLength']]


def offsets(doc, data, index):
    accessor = doc['accessors'][index]
    if 'bufferView' in accessor:
        values = np.asarray(read_float_accessor(doc, data, index, 3))
    else:
        values = np.zeros((accessor['count'], 3))
    if 'sparse' in accessor:
        sparse = accessor['sparse']
        idx, rows = sparse['indices'], sparse['values']
        dtype = {5121: 'u1', 5123: '<u2', 5125: '<u4'}[idx['componentType']]
        indices = np.frombuffer(buffer(doc, data, idx['bufferView']), dtype=dtype,
                                offset=idx.get('byteOffset', 0), count=sparse['count'])
        values[indices] = np.frombuffer(buffer(doc, data, rows['bufferView']), dtype='<f4',
                                        offset=rows.get('byteOffset', 0),
                                        count=sparse['count']*3).reshape(-1, 3)
    return values


def protected_assets(doc, data):
    def digest(index):
        return hashlib.sha256(buffer(doc, data, index)).digest()

    def attr(index):
        return digest(doc['accessors'][index]['bufferView'])

    images = [digest(image['bufferView']) for image in doc['images']]
    hairs = {}
    for mesh in doc['meshes']:
        if 'AxillaHair' in mesh['name'] or 'LegHair' in mesh['name']:
            hairs[mesh['name']] = [(attr(p['indices']), {k: attr(v) for k, v in p['attributes'].items()})
                                   for p in mesh['primitives']]
    rigs = [([doc['nodes'][i]['name'] for i in skin['joints']], attr(skin['inverseBindMatrices']))
            for skin in doc['skins']]
    return images, hairs, rigs


class ArmExportTests(unittest.TestCase):
    def test_arm_correctives(self):
        root = Path(os.environ.get('ARM_EXPORTS', 'assets/avatar3d'))
        original = os.environ.get('ARM_REFERENCE')
        for avatar in AVATARS:
            for slot in SLOTS:
                path = root / f'{avatar}_{slot}.glb'
                with self.subTest(model=path.name):
                    doc, data = load_glb(path)
                    if original:
                        self.assertEqual(protected_assets(doc, data),
                                         protected_assets(*load_glb(Path(original) / path.name)))
                    meshes = [m for m in doc['meshes'] if m.get('extras', {}).get('targetNames')]
                    self.assertEqual(len(meshes), 1)
                    self.assertEqual(meshes[0]['extras']['targetNames'], ['ArmFlex_L', 'ArmFlex_R'])
                    self.assertEqual(meshes[0]['weights'], [0, 0])
                    active = [0, 0]
                    for prim in meshes[0]['primitives']:
                        points = np.asarray(read_float_accessor(doc, data, prim['attributes']['POSITION'], 3))
                        self.assertEqual(len(prim['targets']), 2)
                        for i, target in enumerate(prim['targets']):
                            delta = offsets(doc, data, target['POSITION'])
                            length = np.linalg.norm(delta, axis=1)
                            self.assertTrue(np.isfinite(length).all())
                            self.assertLess(length.max(), .012)
                            changed = points[length > 1e-6]
                            active[i] += len(changed)
                            self.assertTrue(np.all(changed[:, 0] * (1 if i == 0 else -1) > .20))
                            self.assertTrue(np.all(changed[:, 1] > 1.0))
                    self.assertGreater(min(active), 50)
