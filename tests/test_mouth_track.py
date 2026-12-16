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
        # 20 ms Onset: der erste Abtastpunkt liegt bei +22 ms, also bereits voll offen
        self.assertEqual(track[0]["top_a"], 1.0)
        self.assertEqual(track[0]["top"],"A")
        # Nur M ist eine geschlossene Mundform: M wechselt diskret (kein Doppelkontur), F/W blenden offen.
        tl2={"duration":0.3,"visemes":[{"v":"A","t0":0,"t1":0.1},{"v":"M","t0":0.1,"t1":0.2},{"v":"O","t0":0.2,"t1":0.3}]}
        for p in viseme_track(tl2,100):
            if p["under"] is not None:
                self.assertNotIn(p["under"],("M",)); self.assertNotIn(p["top"],("M",))

    def test_f_and_w_are_open_sprites_and_blend(self):
        # F und W sind geöffnete Sprites: offen->offen erzeugt eine kurze Überblendung (under+top),
        # nur M bleibt diskret geschlossen.
        tl={"duration":0.3,"visemes":[{"v":"F","t0":0,"t1":0.1},{"v":"W","t0":0.1,"t1":0.2}]}
        track=viseme_track(tl,100)
        self.assertEqual(track[8]["under"],"F")
        self.assertEqual(track[8]["top"],"W")
        self.assertGreater(track[8]["top_a"],0.0)
        self.assertLess(track[8]["top_a"],1.0)

    def test_micro_closed_m_is_not_merged(self):
        # Ein kurzes geschlossenes M darf nicht in den vorherigen Visem integriert werden.
        tl={"duration":0.3,"visemes":[{"v":"A","t0":0.0,"t1":0.1},{"v":"M","t0":0.1,"t1":0.125}]}
        track=viseme_track(tl,100)
        self.assertEqual(track[10]["top"],"M")
        self.assertEqual(track[12]["top"],"M")

    def test_short_word_gap_holds_shape_long_gap_fades(self):
        # Kurze Wortlücke (<= 100 ms) hält die Mundform; lange Lücke blenden auf die Basisläche aus.
        short={"duration":0.4,"visemes":[{"v":"A","t0":0.0,"t1":0.1},{"v":"O","t0":0.15,"t1":0.25}]}
        track=viseme_track(short,100)
        self.assertEqual(track[11]["top"],"A")   # t=0.132, in der 50-ms-Lücke: Form halten
        self.assertEqual(track[11]["top_a"],1.0)
        long={"duration":0.5,"visemes":[{"v":"A","t0":0.0,"t1":0.1},{"v":"O","t0":0.3,"t1":0.4}]}
        track2=viseme_track(long,100)
        self.assertIsNone(track2[16]["top"])     # t=0.182, nach Fadeout in der langen Lücke
    def test_near_chunk_end_and_missing_or_unknown(self):
        t={"duration":0.2,"visemes":[{"v":"A","t0":0,"t1":0.2}]}
        self.assertEqual(viseme_track(t,100)[-1]["top"],"A")
        self.assertIsNone(viseme_track({"duration":0.1,"visemes":[{"v":"NO","t0":0,"t1":0.1}]},100)[0]["top"])
        self.assertIsNone(viseme_track({"duration":0.1},100)[0]["top"])
    def test_existing_de_es_mapping(self):
        self.assertEqual(word_to_visemes("¿Qué?","es"),["K","E"])
        self.assertEqual(word_to_visemes("nein","de"),["N","A","I","N"])

if __name__ == "__main__": unittest.main()
