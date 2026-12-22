"""Model API contract, using an isolated asset root and synthetic auth."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from app import main


class AvatarDeliveryTests(unittest.TestCase):
    def test_auth_path_version_and_cache(self):
        client = TestClient(main.app)
        with tempfile.TemporaryDirectory() as tmp, patch.object(main.config, 'ASSETS_DIR', Path(tmp)), \
                patch.object(main, '_device_auth', return_value=None) as auth:
            root = Path(tmp) / 'avatar3d'
            root.mkdir()
            url = '/api/avatar/3d/model/mark_phillips/'
            self.assertEqual(client.get(url + 'sport').status_code, 401)
            auth.return_value = {'role': 'device', 'device_id': 'isolated'}
            for slot in ('basis', 'nude'):
                self.assertEqual(client.get(url + slot).status_code, 403)
            # Bathroom/shower context may load only the base model (basis), never Nude.
            (root / 'mark_phillips_basis.glb').write_bytes(b'basis-bathroom')
            (root / 'mark_phillips_nude.glb').write_bytes(b'nude-bathroom')
            for params in ({'context': 'bathroom'}, {'context': 'shower'}, {'scene': 'bathroom'}, {'shower': 'run'}):
                response = client.get(url + 'basis', params=params)
                self.assertEqual(response.status_code, 200, params)
                self.assertEqual(response.headers['content-type'], 'model/gltf-binary')
                self.assertEqual(client.get(url + 'nude', params=params).status_code, 403, params)
            self.assertEqual(client.get(url + 'basis', params={'context': 'studio'}).status_code, 403)
            self.assertEqual(client.get(url + 'nude', params={'scene': 'bathroom'}).status_code, 403)
            for slot in ('basis', 'nude'):
                (root / f'mark_phillips_{slot}.glb').unlink()
            auth.return_value = {'role': 'admin'}
            for slot in ('basis', 'alltag', 'sport', 'nude'):
                file = root / f'mark_phillips_{slot}.glb'
                self.assertEqual(client.get(url + slot).status_code, 404)
                for revision in (b'old', b'new'):
                    file.write_bytes(slot.encode() + revision)
                    response = client.get(url + slot, params={'v': main.config.WEB_BUILD})
                    self.assertEqual(response.status_code, 200)
                    self.assertEqual(response.content, file.read_bytes())
                    expected_cache = ('private, no-store' if slot in ('basis', 'nude')
                                      else 'private, max-age=3600')
                    self.assertEqual(response.headers['cache-control'], expected_cache)
                    self.assertEqual(response.headers['content-type'], 'model/gltf-binary')
