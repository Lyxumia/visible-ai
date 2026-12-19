import asyncio
import base64
from io import BytesIO
import unittest

from PIL import Image

from app import jannik


class FrameRequestTests(unittest.TestCase):
    def test_validate_transition_and_articulation(self):
        state = jannik.frame_request({"clip": "listen", "time": .2, "clock": 6,
                                      "mouth": [4, .3, 0],
                                      "previous": {"clip": "talk", "time": 3.1}})
        self.assertEqual(state["previous"]["clip"], "talk")
        self.assertEqual(state["mouth"], [4, .3, 0])
        self.assertNotIn("previous", jannik.frame_request({**state, "time": .56}))

    def test_reject_bad_pose(self):
        baseline = {"clip": "stand", "time": 1, "clock": 1, "mouth": [0, 0, 0]}
        for invalid in ({"clip": "nude"}, {"clip": []}, {"time": float("nan")},
                        {"clock": float("inf")}, {"mouth": [100, 0, 0]},
                        {"mouth": [True, 0, 0]}, {"previous": [], "time": .2}):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                jannik.frame_request({**baseline, **invalid})


class GalleryRequestTests(unittest.TestCase):
    def test_gallery_requires_clothed_options(self):
        base = {"avatar": "jannik_schumann", "outfit": "alltag", "view": "full",
                "clip": "stand", "time": 1, "clock": 1, "mouth": [0, 0, 0]}
        state = jannik.frame_request({**base, "view": "portrait", "clip": "dance_step_touch",
                                      "previous": {"clip": "stand", "time": 0}}, gallery=True)
        self.assertEqual((state["avatar"], state["outfit"], state["view"]),
                         ("jannik_schumann", "alltag", "portrait"))
        for field, value in (("avatar", "nude"), ("outfit", "nude"), ("outfit", "basis"),
                             ("view", "shirtless"), ("clip", "dance_step_touch_nude"),
                             ("previous", {"clip": "private_dance", "time": 0})):
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                jannik.frame_request({**base, "time": .2, field: value}, gallery=True)
        for field in ("avatar", "outfit", "view"):
            missing = {k: v for k, v in base.items() if k != field}
            with self.assertRaises(ValueError):
                jannik.frame_request(missing, gallery=True)

    def test_legacy_portrait_contract_kept(self):
        state = jannik.frame_request({"clip": "talk", "time": .3, "clock": 2, "mouth": [3, 0, 0]})
        self.assertNotIn("avatar", state)

    def test_gallery_config_exposes_only_clothed_views(self):
        config = jannik.gallery_config()
        self.assertEqual({o["id"] for o in config["outfits"]}, {"alltag", "sport"})
        for item in config["avatars"]:
            self.assertIn(item["id"], jannik.AVATARS)


class FrameTransportTests(unittest.IsolatedAsyncioTestCase):
    async def test_removes_blender_jpeg_comment(self):
        out = BytesIO()
        Image.new("RGB", (384, 384)).save(out, "JPEG")
        original = out.getvalue()
        private_comment = b"Blender:File:/local/master.blend"
        jpeg = original[:2] + b"\xff\xfe" + (len(private_comment) + 2).to_bytes(2, "big") + private_comment + original[2:]
        stream = asyncio.StreamReader()
        stream.feed_data(b"Blender diagnostic line\nJANNIK_FRAME " + base64.b64encode(jpeg) + b"\n")
        stream.feed_eof()
        proc = type("Proc", (), {"stdout": stream})()
        clean = await jannik.Renderer._read(proc)
        self.assertNotIn(private_comment, clean)
        with Image.open(BytesIO(clean)) as image:
            self.assertEqual(image.size, (384, 384))
