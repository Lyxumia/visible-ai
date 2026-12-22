"""v75 correction contracts: reliable walking animation on iPhone/Safari,
occlusion-safe camera selection, activity picker access and menu structure."""
from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path

if not os.environ.get("VISIBLE_DATA"):
    os.environ["VISIBLE_DATA"] = tempfile.mkdtemp(prefix="v75_correction_test_")

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "web"


class V75WalkingAndClockTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = (WEB / "app.js").read_text(encoding="utf-8")
        cls.apt = (WEB / "static/avatar3d_apartment.js").read_text(encoding="utf-8")
        cls.base = (WEB / "static/avatar3d.js").read_text(encoding="utf-8")
        cls.comp = (WEB / "static/avatar3d_companion.js").read_text(encoding="utf-8")

    def test_visual_clock_is_independent_of_frozen_audio_clock(self):
        self.assertIn("function rigVisualNow()", self.app)
        self.assertIn("performance.now) ? performance.now() / 1000", self.app)
        self.assertNotIn("_visualClockCarry", self.app)
        # Speech timelines are converted from AudioContext time into the visual clock domain.
        self.assertIn("function audioStartToVisual(audioT)", self.app)
        self.assertIn("var visualStart = audioStartToVisual(startAt);", self.app)
        self.assertGreaterEqual(self.app.count("visualStart"), 4)
        self.assertIn("jannikPortrait.companionTimeline(timeline, visualStart, dur)", self.app)
        self.assertIn("jannikPortrait.timeline(timeline, visualStart, dur)", self.app)
        self.assertIn("rig.addTimeline(msg.timeline || null, visualStart, dur, rigVisualNow)", self.app)
        # Single visual clock for world movement and AnimationMixer dt.
        self.assertIn("function nowS() { return (typeof performance !== 'undefined' ? performance.now() : Date.now()) / 1000; }", self.apt)
        self.assertIn("self._play(motion, frame.time, dt, forceRestart);", self.base)
        self.assertIn("if (self.mixer) { self._resetFaceForMixer(); self.mixer.update(dt); }", self.base)

    def test_director_and_activity_timers_use_director_relative_clock(self):
        self.assertIn("function avatarDirectorClock()", self.app)
        self.assertIn("var dirStartAt = startAt - ((jannikPortrait.epoch || 0));", self.app)
        self.assertIn("director.request(text, avatarDirectorClock()", self.app)
        self.assertIn("director.wake(avatarDirectorClock())", self.app)
        self.assertIn("var now = avatarDirectorClock();", self.app)

    def test_walking_only_advances_with_actual_running_walk_animation(self):
        for tok in ("function aptWalkAnimReady(actor)", "act.paused", "act.isRunning", "getEffectiveWeight",
                    "if (!(w > 0.08)) return false;", "if (!clip || clip === 'stand') return false;",
                    "var actorNow = key === 'companion' ? self.companion : self;",
                    "if (!aptWalkAnimReady(actorNow)) return;"):
            self.assertIn(tok, self.apt, tok)
        # Fallback walk clips if the primary library clip is unavailable, never glide in 'stand'.
        for tok in ("'a2_bewegung_02', 'a2_bewegung_03', 'a2_gehvariante_02', 'k70_stomp_walk'",
                    "if (!this.clipMap || !this.clipMap[clip])", "if (!(comp && comp.clipMap && comp.clipMap[clip]))"):
            self.assertIn(tok, self.apt, tok)
        # Sequential animation pack loading with retry so a failed library pack does not remove walking.
        for tok in ("_loadAnimsPacks", "_packsFailed", "_packNames", "animations_library.glb", "attempt < 2"):
            self.assertIn(tok, self.base, tok)
        # Companion walking uses the same mixer/timeScale path.
        self.assertIn("comp.action.timeScale = ws.phase === 'walk' ? (Number(ws.rate) || 1) : 1;", self.apt)
        self.assertIn("if (comp.mixer) comp.mixer.update(dt || 0.016);", self.comp)

    def test_motion_diagnostics_cover_iphone_fields(self):
        for tok in ("function motionDiagnostics()", "window.__mateoMotionDiag = motionDiagnostics",
                    "window.__mateoWalkDiag = motionDiagnostics", "serviceWorker:", "audioState:",
                    "audioTime:", "timeScale:", "weight:", "fullyWalked", "loadedOutfit",
                    "currentClip:", "build: CLIENT_BUILD"):
            self.assertIn(tok, self.app, tok)


class V75CameraTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.apt = (WEB / "static/avatar3d_apartment.js").read_text(encoding="utf-8")

    def test_camera_guarantees_full_body_visibility_and_avoids_foreground_companion(self):
        for tok in ("function aptMaxNdc", "if (ndc0 > 1.04) continue;", "function aptCompanionBlocks",
                    "inCone", "nearForeground" if False else "between || inCone", "function aptBlockersFor",
                    "A.prototype._aptConcealBlockers", "A.prototype._aptRestoreConcealed", "function aptHallDoorAligned",
                    "aptCameraAllowed(this, checkRoom, this._aptCamPos, want.target)", "blockedActual",
                    "function aptDoorForRoom"):
            self.assertIn(tok, self.apt, tok)
        # Companion is only rejected for solo views; shared pair includes both actors.
        self.assertIn("for (var i = 0; i < actors.length; i++) if (actors[i] === comp) return false;", self.apt)
        self.assertIn("if (self.duo && (self.duo.pairId || self._pairSync) && self.compAction) return false;", self.apt)
        # Actual actor rooms drive visibility so the avatar's room can never be culled during camera follow.
        self.assertIn("var pActualRoom = (this.root && this._aptRoomAtWorld)", self.apt)
        self.assertIn("var cActualRoom = (this.companion && this.companion.root && this._aptRoomAtWorld)", self.apt)
        # Smooth zoom / immediate anti-crop protection.
        self.assertIn("if (reqLive + 0.4 > nextFov) nextFov = needFov;", self.apt)


class V75MenuAndOutfitTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = (WEB / "app.js").read_text(encoding="utf-8")
        cls.html = (WEB / "index.html").read_text(encoding="utf-8")
        cls.css = (WEB / "styles.css").read_text(encoding="utf-8")
        cls.base = (WEB / "static/avatar3d.js").read_text(encoding="utf-8")

    def test_activity_modal_is_body_level_and_reliably_openable(self):
        nav_end = self.html.index("</nav>\n</div>")
        modal = self.html.index('id="quickActivityModal"')
        self.assertGreater(modal, nav_end)
        self.assertIn("z-index: 120; display: flex; pointer-events: auto;", self.css)
        self.assertIn("m.removeAttribute('hidden'); m.classList.add('is-open'); m.style.pointerEvents = 'auto';", self.app)
        self.assertIn("document.body.classList.add('quick-activity-open');", self.app)
        self.assertIn("function openQuickActivity()", self.app)
        self.assertIn("function closeQuickActivity()", self.app)
        # Quick bar binds first and old duplicate quickOutfit handler is removed.
        self.assertIn("function bindUI() {\n    bindQuickBar();", self.app)
        self.assertNotIn("['quickOutfit', 'outfit']", self.app)
        self.assertNotIn("['quickAvatar', 'avatar']", self.app)

    def test_outfit_controls_cover_both_avatars_and_prevent_stale_loads(self):
        for tok in ("quickCompanionOutfit", "applyLivingOutfitChoice", "setAvatarOutfit",
                    "outfitsByAvatar[avatarId] = value", "token !== self.token"):
            self.assertIn(tok, self.app if tok != "token !== self.token" else self.base, tok)
        # Stale GLB requests are ignored via request token in the 3D client.
        self.assertIn("if (!gltf || token !== self.token) return null;", self.base)
        # Explicit outfit choices supersede automatic Living outfit and persist per avatar.
        self.assertIn("settings.outfitsByAvatar[avatarId] = value;", self.app)
        self.assertIn("if (settings.livingOutfits && settings.livingOutfits[avatarId] && settings.livingOutfits[avatarId] !== value) delete settings.livingOutfits[avatarId];", self.app)
        self.assertIn('id="quickCompanionOutfit"', self.html)
        self.assertIn('id="outfitCards"', self.html)
        self.assertIn('id="companionOutfitCards"', self.html)

    def test_menu_structure_has_grouped_tabs_and_audio_panel(self):
        for label in ("Avatare &amp; Outfits", "Aktivitäten &amp; Interaktionen", "Wohnung &amp; Kamera",
                      "Living Mode", "Sprache &amp; Audio"):
            self.assertIn(label, self.html, label)
        for el in ('id="panelAudio"', 'id="panelLanguage"', 'id="panelVolume"', 'id="audioOpenVoice"',
                   'id="livingMusicSwitch"', 'id="ambientSoundSwitch"', 'id="tabAudio"'):
            self.assertIn(el, self.html, el)
        self.assertIn("repeat(5, minmax(0, 1fr))", self.css)
        for tok in ("function renderAudioPanel", "audio: 'panelAudio'", "sprache: 'audio'",
                    "livingDetails" if False else "renderAudioPanel()", "audioStartToVisual"):
            self.assertIn(tok, self.app, tok)
        self.assertIn("audioVoice.addEventListener('click'", self.app)
        self.assertIn("det.open = true;", self.app)
        # Every existing tab and settings entry remains.
        for tab in ('data-control-tab="avatars"', 'data-control-tab="activities"',
                    'data-control-tab="environment"', 'data-control-tab="mode"', 'data-control-tab="audio"'):
            self.assertIn(tab, self.html, tab)
        for el in ('id="settingsSheet"', 'id="controlSheet"', 'id="livingSocialActivity"',
                   'id="livingHaSwitch"', 'id="presentationSwitch"', 'id="btnWcUse"',
                   'id="personaVoice"', 'id="memoryList"'):
            self.assertIn(el, self.html, el)
        self.assertEqual((WEB / "index.html").read_bytes(), (WEB / "static/index.html").read_bytes())
        self.assertEqual((WEB / "styles.css").read_bytes(), (WEB / "static/styles.css").read_bytes())
        self.assertEqual((WEB / "app.js").read_bytes(), (WEB / "static/app.js").read_bytes())


if __name__ == "__main__":
    unittest.main()
