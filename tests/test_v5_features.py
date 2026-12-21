import asyncio
import json
import unittest
from pathlib import Path

import numpy as np

from app import config, rig, tts, tools


class FakeSession:
    def __init__(self, private_mode=False):
        self.private_mode = private_mode
        self.sent = []

    async def send(self, payload):
        self.sent.append(payload)


class WardrobeTests(unittest.TestCase):
    def cfg_outfits(self):
        c = config.load_config()
        return {o["id"]: o for o in c["wardrobe"]["outfits"]}

    def test_seven_outfits_and_privacy_flags(self):
        outfits = self.cfg_outfits()
        self.assertEqual(set(outfits), {"freizeit", "shirtless", "relaxed", "boxers", "swim", "sleep", "artistic"})
        for oid in ("shirtless", "relaxed", "boxers", "swim", "artistic"):
            self.assertTrue(outfits[oid]["private_only"], oid)
        for oid in ("freizeit", "sleep"):
            self.assertFalse(outfits[oid]["private_only"], oid)
        self.assertEqual(outfits["freizeit"]["display"], "standing")

    def _run(self, text, private_mode=False):
        sess = FakeSession(private_mode)
        res = asyncio.run(tools.handle_scene_outfit(sess, text, text.lower()))
        return sess, res

    def test_private_only_outfit_requires_private_mode(self):
        for text, oid in [
            ("Zieh die Badehose an", "swim"),
            ("Zeig mir die Boxershorts", "boxers"),
            ("Ich will dich oben ohne sehen", "shirtless"),
            ("Zeig mir die entspannte Sitzpose", "relaxed"),
            ("Zeig mir die Aktstudie", "artistic"),
        ]:
            sess, res = self._run(text, False)
            self.assertTrue(res.handled, text)
            self.assertIn("Privatmodus", res.text, text)
            self.assertFalse(any(m.get("key") == "outfit" for m in sess.sent), text)

    def test_private_outfits_allowed_in_private_mode(self):
        for text, oid in [
            ("Zieh die Badehose an", "swim"),
            ("Wechsle zu den Boxershorts", "boxers"),
            ("Zeig mir die entspannte Sitzpose", "relaxed"),
            ("Zeig mir die Aktstudie", "artistic"),
            ("Zieh dir ein Muskelshirt an", "freizeit"),
        ]:
            sess, res = self._run(text, True)
            self.assertTrue(res.handled, text)
            sent = [m for m in sess.sent if m.get("key") == "outfit"]
            self.assertEqual(sent[-1]["value"], oid, text)

    def test_public_outfits_work_without_private(self):
        for text, oid in [("Zieh dir den Schlafanzug an", "sleep"), ("Wechsle zum Standard-Look", "freizeit")]:
            sess, res = self._run(text, False)
            self.assertTrue(res.handled, text)
            self.assertEqual([m for m in sess.sent if m.get("key") == "outfit"][-1]["value"], oid, text)

    def test_all_wardrobe_looks_map_to_existing_atlas_base_and_css(self):
        root = Path(__file__).resolve().parent.parent
        outfits = config.load_config()["wardrobe"]["outfits"]
        css = (root / "web/static/styles.css").read_text(encoding="utf-8")
        appjs = (root / "web/static/app.js").read_text(encoding="utf-8")
        index = (root / "web/index.html").read_text(encoding="utf-8")
        sw = (root / "web/sw.js").read_text(encoding="utf-8")
        # copies and cache-busted entrypoints stay in sync so no stale app.js/styles can map a look to the face
        self.assertEqual((root / "web/styles.css").read_text(encoding="utf-8"), css)
        self.assertEqual((root / "web/app.js").read_text(encoding="utf-8"), appjs)
        self.assertEqual((root / "web/static/index.html").read_text(encoding="utf-8"), index)
        for asset in ("app.js", "rig.js", "styles.css"):
            q = f"/static/{asset}?v="
            self.assertIn(q, index, asset)
            self.assertIn(q, sw, asset)
        for item in outfits:
            disp = item["display"]
            self.assertIn(f'data-persp="{disp}"', css, f"CSS-Sichtbarkeit/Layout fehlt für {disp}")
            self.assertIn(f"'{disp}'", appjs, f"Client-Perspektive fehlt für {disp}")
            atlas_path = root / ("web/static/rig/atlas.json" if disp == "face" else f"web/static/rig/{disp}/atlas.json")
            self.assertTrue(atlas_path.exists(), atlas_path)
            atlas = json.loads(atlas_path.read_text(encoding="utf-8"))
            self.assertEqual(atlas.get("perspective"), disp, atlas_path)
            base = str(atlas.get("base") or "")
            self.assertTrue(base.startswith("/static/avatar/"), base)
            self.assertTrue((root / "web" / base.lstrip("/")).exists(), f"Basisbild fehlt: {base}")
            outfit_img = str(item.get("image") or "")
            self.assertTrue(outfit_img.startswith("/static/avatar/outfits/"), outfit_img)
            self.assertTrue((root / "web" / outfit_img.lstrip("/")).exists(), f"Vorschaubild fehlt: {outfit_img}")

    def test_durable_device_session_and_progressive_ui_cache_wiring(self):
        root = Path(__file__).resolve().parent.parent
        main_src = (root / "app/main.py").read_text(encoding="utf-8")
        appjs = (root / "web/static/app.js").read_text(encoding="utf-8")
        sw = (root / "web/sw.js").read_text(encoding="utf-8")
        css = (root / "web/static/styles.css").read_text(encoding="utf-8")
        # HttpOnly/Secure/SameSite=Lax device cookie + restore/logout endpoints
        self.assertIn('DEVICE_COOKIE = "mateo_device"', main_src)
        self.assertIn("httponly=True, secure=True, samesite=\"lax\"", main_src)
        self.assertIn('@app.get("/api/auth/session")', main_src)
        self.assertIn('@app.post("/api/auth/logout")', main_src)
        # Health/pairing endpoints must use the cached non-blocking network snapshot
        self.assertIn("_network_snapshot", main_src)
        # Client restores cookie sessions silently and does not prompt for a token while server is starting
        self.assertIn("/api/auth/session", appjs)
        self.assertIn("tryRestoreSession", appjs)
        self.assertIn("cookieAuth", appjs)
        self.assertIn("/api/auth/logout", appjs)
        # Service worker v36: network-first shell with offline cache, automatic upgrade navigation of old clients,
        # versioned asset cache, no blocking optional prefetch.
        self.assertIn("handleNavigation", sw)
        self.assertIn("cache: 'no-store'", sw)
        self.assertIn("cachedShell", sw)
        self.assertIn("ignoreSearch: false", sw)
        self.assertNotIn("precache(cache, OPTIONAL)", sw)
        self.assertIn("sw-activated", sw)
        self.assertNotIn("client.navigate", sw)
        self.assertIn("sw-activated", sw)
        self.assertIn("controllerchange", appjs)
        self.assertIn("migrate3DAvatar", appjs)
        self.assertIn("CLIENT_BUILD", appjs)
        # Relaxed pose layout rules are present for look perspectives (same CSS contract as other looks)
        for persp in ("relaxed", "shirtless", "boxers", "swim", "sleep", "artistic"):
            self.assertGreaterEqual(css.count(f'data-persp="{persp}"'), 5, persp)


    def test_auto_spanish_lesson_skips_stress_and_serious_turns(self):
        from app import spanish
        self.assertTrue(spanish.auto_lesson_blocked("Ich hatte heute ziemlich viel Stress, ehrlich gesagt."))
        self.assertTrue(spanish.auto_lesson_blocked("Mir geht es heute richtig schlecht und ich bin traurig."))
        self.assertFalse(spanish.auto_lesson_blocked("Hey, wie geht es dir heute?"))
        self.assertFalse(spanish.auto_lesson_blocked("Was kochst du heute Abend?"))
        src = (Path(__file__).resolve().parent.parent / "app/spanish.py").read_text(encoding="utf-8")
        self.assertIn("if not practice:", src)
        self.assertNotIn('"spanisch", "español"', src)
        from app import tts
        reply = spanish.lesson_reply({"mode": "practice", "item": {"spanish": "¡Hola!", "german": "Hallo!", "example_es": "¡Hola, Mateo! ¿Qué tal?", "example_de": "Hallo, Mateo! Wie geht's?"}})
        self.assertIn("¡Hola!", reply)
        self.assertIn("Sprich mir nach", reply)
        spans = tts.split_language_spans(reply)
        self.assertTrue(any(sp["lang"] == "es" and "Hola" in sp["text"] for sp in spans), spans)
        self.assertTrue(any(sp["lang"] == "de" for sp in spans), spans)

    def test_compact_prompt_language_directive_and_asr_hint_wiring(self):
        from app import orchestrator
        cfg = config.load_config()
        prompt = orchestrator.build_static_system_prompt(cfg, use_memory=False)
        self.assertEqual(prompt, orchestrator.build_static_system_prompt(cfg, use_memory=False))
        self.assertLess(len(prompt), 1700)
        self.assertIn("ausschließlich auf Deutsch", prompt)
        self.assertIn("keine Begrüßung am Anfang", prompt)
        self.assertIn("Sage niemals, du seist ein Computerprogramm", prompt)
        self.assertNotIn("digitaler Companion", prompt)
        root = Path(__file__).resolve().parent.parent
        appjs = (root / "web/static/app.js").read_text(encoding="utf-8")
        self.assertIn("fd.append('language', asrHint)", appjs)
        self.assertNotIn("fd.append('language', 'auto')", appjs)
        worker = (root / "app/workers/asr_worker_fw.py").read_text(encoding="utf-8")
        self.assertIn("without_timestamps=True", worker)
        self.assertIn("temperature=0.0", worker)
        self.assertIn("detected_language", (root / "app/main.py").read_text(encoding="utf-8"))
        llm_src = (root / "app/llm.py").read_text(encoding="utf-8")
        self.assertIn('_ollama_root(cfg)}/api/chat', llm_src)
        self.assertIn('"num_predict"', llm_src)
        piper_src = (root / "app/workers/piper_worker.py").read_text(encoding="utf-8")
        self.assertIn("allow_spinning", piper_src)
        self.assertIn("SetPriorityClass.argtypes", piper_src)
        self.assertIn("0x00000080", piper_src)

    def test_relaxed_look_enlarged_layout_rules_in_portrait_and_landscape(self):
        root = Path(__file__).resolve().parent.parent
        css = (root / "web/static/styles.css").read_text(encoding="utf-8")
        self.assertGreaterEqual(css.count('.stage[data-persp="relaxed"] .hero'), 4)
        self.assertIn('calc(100% - var(--sat) - var(--sab) - 158px)', css)
        self.assertIn('calc(119.16% - 126px)', css)
        self.assertIn('calc(30px - 13.66dvh)', css)
        # Character solid bounds of the 2:3 relaxed image [137..887] stay inside the portrait crop window.
        self.assertIn('calc(100vw * 1.96)', css)

    def test_normal_sentence_does_not_change_clothes(self):
        sess, res = self._run("Was kochst du heute Abend?", True)
        self.assertFalse(res.handled)
        self.assertEqual(sess.sent, [])


class MouthMorphTests(unittest.TestCase):
    def test_viseme_track_single_sprite_no_double_contours(self):
        tl = {"duration": 0.3, "visemes": [
            {"v": "A", "t0": 0.0, "t1": 0.10},
            {"v": "O", "t0": 0.10, "t1": 0.20},
        ]}
        plans = rig.viseme_track(tl, fps=100)
        self.assertEqual(plans[7], {"under": None, "top": "A", "top_a": 1.0})
        # open-to-open change: opaque previous OPEN shape underneath, next open shape blends smoothly (no hard pop)
        self.assertEqual(plans[8]["under"], "A")
        self.assertEqual(plans[8]["top"], "O")
        self.assertGreater(plans[8]["top_a"], 0.0)
        self.assertLess(plans[8]["top_a"], 1.0)
        # after the short blend only one opaque sprite remains
        self.assertEqual(plans[13], {"under": None, "top": "O", "top_a": 1.0})
        # phrase end: single sprite fades softly into the base face (no second mouth sprite, no hard pop)
        self.assertEqual(plans[19]["under"], None)
        self.assertEqual(plans[19]["top"], "O")
        self.assertGreater(plans[19]["top_a"], 0.0)
        self.assertLess(plans[19]["top_a"], 1.0)
        self.assertEqual(plans[25], {"under": None, "top": None, "top_a": 0.0})
        self.assertTrue(all(0.0 <= p["top_a"] <= 1.0 for p in plans))
        # 20 ms Onset: der erste Abtastpunkt liegt bei +22 ms, also bereits voll offen
        self.assertEqual(plans[0]["top"], "A")
        self.assertEqual(plans[0]["top_a"], 1.0)
        # only M switches as a single opaque sprite (no ghost teeth); F/W are open and blend
        tl2 = {"duration": 0.3, "visemes": [
            {"v": "A", "t0": 0.0, "t1": 0.10},
            {"v": "M", "t0": 0.10, "t1": 0.20},
            {"v": "O", "t0": 0.20, "t1": 0.30},
        ]}
        for p in rig.viseme_track(tl2, fps=100):
            if p["under"] is not None:
                self.assertNotIn(p["under"], ("M",))
                self.assertNotIn(p["top"], ("M",))

    def test_streaming_helpers_slice_and_cut(self):
        sr = 24000
        toks = tts._stream_visemes("Hallo, wie geht es dir?", "de")
        self.assertGreater(len(toks), 5)
        total = sum(w for _, w in toks)
        part1 = tts._slice_visemes(toks, 0.0, total * 0.4)
        part2 = tts._slice_visemes(toks, total * 0.4, total)
        self.assertTrue(part1 and part2)
        self.assertAlmostEqual(sum(w for _, w in part1) + sum(w for _, w in part2), total, places=2)
        tl = tts._timeline_from_weights(part1, 0.6, sr, [0.5, 1.0, 0.4])
        self.assertEqual(tl["sampleRate"], sr)
        self.assertAlmostEqual(tl["visemes"][-1]["t1"], 0.6, places=2)
        self.assertTrue(tl["streaming"])
        # quiet gap detection: 0.8 s tone + 60 ms silence + tone
        t = np.arange(int(sr * 0.8)) / sr
        tone = 0.3 * np.sin(2 * np.pi * 160 * t).astype(np.float32)
        gap = np.zeros(int(sr * 0.06), dtype=np.float32)
        pcm = np.concatenate([tone, gap, tone])
        cut = tts._find_quiet_cut(pcm, sr, 0.52, 1.15)
        self.assertIsNotNone(cut)
        self.assertGreaterEqual(cut, int(sr * 0.75))
        self.assertLessEqual(cut, int(sr * 0.87))


if __name__ == "__main__":
    unittest.main()
