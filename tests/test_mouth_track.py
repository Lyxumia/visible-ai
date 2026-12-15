import unittest
from app.rig import viseme_track, word_to_visemes

class MouthTrackTests(unittest.TestCase):
    def test_single_sprite_and_pause(self):
        tl={"duration":0.3,"visemes":[{"v":"A","t0":0,"t1":0.1},{"v":"O","t0":0.1,"t1":0.2}]}
        track=viseme_track(tl,100)
        self.assertEqual(track[7]["top"],"A")
        self.assertEqual(track[8]["under"],"A")
        self.assertEqual(track[8]["top"],"O")
        self.assertTrue(0.0 < track[8]["top_a"] < 1.0)
        self.assertEqual(track[13], {"under": None, "top": "O", "top_a": 1.0})
        self.assertEqual(track[19]["top"],"O")
        self.assertTrue(0.0 < track[19]["top_a"] < 1.0)
        self.assertIsNone(track[25]["top"])
        self.assertTrue(all(0.0 <= p["top_a"] <= 1.0 for p in track))
        self.assertLess(track[0]["top_a"], 1.0)
        self.assertEqual(track[0]["top"],"A")
        tl2={"duration":0.3,"visemes":[{"v":"A","t0":0,"t1":0.1},{"v":"M","t0":0.1,"t1":0.2},{"v":"O","t0":0.2,"t1":0.3}]}
        for p in viseme_track(tl2,100):
            if p["under"] is not None:
                self.assertNotIn(p["under"],("M","F","W")); self.assertNotIn(p["top"],("M","F","W"))
    def test_near_chunk_end_and_missing_or_unknown(self):
        t={"duration":0.2,"visemes":[{"v":"A","t0":0,"t1":0.2}]}
        self.assertEqual(viseme_track(t,100)[-1]["top"],"A")
        self.assertIsNone(viseme_track({"duration":0.1,"visemes":[{"v":"NO","t0":0,"t1":0.1}]},100)[0]["top"])
        self.assertIsNone(viseme_track({"duration":0.1},100)[0]["top"])
    def test_existing_de_es_mapping(self):
        self.assertEqual(word_to_visemes("¿Qué?","es"),["K","E"])
        self.assertEqual(word_to_visemes("nein","de"),["N","A","I","N"])

if __name__ == "__main__": unittest.main()
