import ast
import asyncio
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]

class LatencyPatchTests(unittest.TestCase):
    def test_defaults_and_no_duplicate_stream_output(self):
        tree = ast.parse((ROOT / 'app/tts.py').read_text())
        fn = next(n for n in tree.body if isinstance(n, ast.AsyncFunctionDef) and n.name == 'synthesize_streaming')
        defaults = {arg.arg: ast.literal_eval(val) for arg, val in zip(fn.args.args[-len(fn.args.defaults):], fn.args.defaults)}
        self.assertEqual(defaults['min_first_s'], .36)
        self.assertEqual(defaults['max_first_s'], .85)
        request = next(n for n in ast.walk(fn) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == 'request_stream')
        self.assertNotIn('out', [k.value for k in request.args[0].keys if isinstance(k, ast.Constant)])

    def test_worker_both_output_modes_and_empty(self):
        # Execute the actual worker streaming block with deterministic sample chunks.
        import base64, contextlib, io, json, numpy as np
        code = (ROOT / 'app/workers/qwen_tts_worker.py').read_text()
        start = code.index('                    # True incremental synthesis:')
        end = code.index('\n                    continue', start)
        import textwrap
        block = textwrap.dedent(code[start:end])
        # The audio-click fix wraps every streamed PCM chunk in the worker's static soft limiter; load the real
        # helper from the worker source so this test exercises the integrated block unchanged.
        hs = code.index('_KNEE = 0.89')
        he = code.index('def _declick_edges', hs)
        helper_env = {'np': np}
        exec(textwrap.dedent(code[hs:he]), helper_env)
        class Model:
            def __init__(self, chunks): self.chunks = chunks
            def generate(self, **kwargs):
                for a in self.chunks:
                    yield type('Part', (), {'audio': np.array(a, dtype=np.float32), 'sample_rate': 4})()
        class SF:
            def __init__(self): self.writes = []
            def write(self, path, data, sr, subtype): self.writes.append((path, data.tolist(), sr, subtype))
        for output in (None, 'full.wav'):
            out = io.StringIO(); sf = SF()
            env = dict(req={'out': output}, kwargs={}, model=Model([[.1,.2],[.3]]), np=np, sf=sf, sys=type('S',(),{'stdout':out,'stderr':io.StringIO()})(), contextlib=contextlib, json=json, base64=base64, time=__import__('time'), t0=0, rid=7, _soft_limit=helper_env['_soft_limit'])
            exec(block, env)
            messages = [json.loads(line) for line in out.getvalue().splitlines()]
            self.assertEqual([m.get('seq') for m in messages[:-1]], [0,1])
            self.assertEqual(messages[-1]['samples'], 3)
            self.assertEqual(len(sf.writes), int(bool(output)))
            if output: self.assertEqual(len(sf.writes[0][1]), 3)
        env.update(model=Model([]), req={'out': None}, kwargs={})  # _soft_limit remains available from the loop above
        with self.assertRaisesRegex(RuntimeError, 'no audio'): exec(block, env)

    def test_direct_reply_stream_and_fallback(self):
        source = (ROOT/'app/orchestrator.py').read_text()
        tree = ast.parse(source)
        node = next(n for n in ast.walk(tree) if isinstance(n, ast.If) and isinstance(n.test, ast.Compare) and ast.unparse(n.test) == 'direct_text is not None')
        # Compile the actual branch unchanged as an async function.
        func = ast.AsyncFunctionDef(name='exercise', args=ast.arguments(posonlyargs=[],args=[ast.arg(arg='self'),ast.arg(arg='tid'),ast.arg(arg='direct_text'),ast.arg(arg='cfg'),ast.arg(arg='state')],kwonlyargs=[],kw_defaults=[],defaults=[],vararg=None,kwarg=None), body=node.body+[ast.Return(value=ast.Name(id='assistant_text',ctx=ast.Load()))], decorator_list=[])
        module = ast.fix_missing_locations(ast.Module(body=[func],type_ignores=[]))
        class TTS:
            @staticmethod
            def split_for_speech(*args, **kw): return ['Hallo zusammen', 'zweiter Satz']
            @staticmethod
            def _qwen_enabled(cfg): return cfg['qwen']
        class Session:
            turn_id=1
            def __init__(self, streaming): self.streaming=streaming; self.calls=[]; self.conn=type('Conn',(),{'effective_mode':lambda s:'client'})()
            async def _emit_chunk_streaming(self, *args, **kw): self.calls.append('stream'); return self.streaming
            async def _emit_chunk(self, *args, **kw): self.calls.append('classic'); return True
            async def set_state(self,*args,**kw): self.calls.append('state')
        import logging
        ns={'tts':TTS,'asyncio':asyncio,'log':logging.getLogger('test')};exec(compile(module,'orchestrator-direct','exec'),ns)
        for stream, qwen, expected in [(True,True,['stream','state','classic']), (False,True,['stream','classic','state','classic']), (False,False,['classic','state','classic'])]:
            session=Session(stream); result=asyncio.run(ns['exercise'](session,1,'reply',{'qwen':qwen},{})); self.assertEqual(result,'reply'); self.assertEqual(session.calls,expected)

    def test_cut_point_natural_chunks_for_qwen_and_classic(self):
        from app.orchestrator import cut_point
        # A long connected reply must not be cut mid-phrase simply because 26 chars have arrived.
        self.assertIsNone(cut_point("Mein Tag war ruhig und", True, streaming=True))
        self.assertIsNone(cut_point("Mein Tag war ruhig und", True, streaming=False))
        text = (
            "Mein Tag war ruhig und hat sich sehr gut angefühlt, wie ein warmer Wind hier in Spanien. "
            "Ich habe die schönsten Facetten des europäischen Spanischen wieder entdeckt, das freut mich sehr. "
            "Es war schön, die kleinen Nuancen aufzunehmen und nicht nur das Oberflächliche zu sehen. "
            "Diese Ruhe am Abend passt einfach perfekt, diese entspannte Stimmung ist Gold wert. "
            "Und diese ruhige Nachtstimmung passt perfekt zu diesem Gefühl jetzt. Wie war dein Tag bisher, ganz ehrlich?"
        )
        def collect(profile):
            buf, first, out = "", True, []
            for i in range(0, len(text), 4):
                buf += text[i:i + 4]
                while True:
                    cp = cut_point(buf, first, streaming=profile)
                    if cp is None:
                        break
                    out.append(buf[:cp].strip())
                    buf, first = buf[cp:].lstrip(), False
            if buf.strip():
                out.append(buf.strip())
            return out
        streamed = collect(True)
        classic = collect(False)
        # Qwen streaming coalesces the remainder into one long stream (two TTS requests total).
        self.assertEqual(len(streamed), 2)
        self.assertGreaterEqual(len(classic), len(streamed))
        for ch in streamed[:-1]:
            self.assertTrue(ch.endswith((".", ",", "!", "?")), ch)
        self.assertGreater(len(streamed[1]), 350)
        # Classic punctuation/conjunction splitting must reconstruct the original text without mid-word splits.
        self.assertEqual(" ".join(classic), text)
        # Coalesced chunks split by language span before Qwen streaming (no slow full-synthesis fallback).
        source = (pathlib.Path(__file__).resolve().parents[1] / "app/orchestrator.py").read_text(encoding="utf-8")
        self.assertIn("split_language_spans(chunk)", source)

    def test_client_jitter_buffer_and_prefetch_wiring(self):
        root = pathlib.Path(__file__).resolve().parents[1]
        appjs = (root / "web/app.js").read_text(encoding="utf-8")
        self.assertEqual(appjs, (root / "web/static/app.js").read_text(encoding="utf-8"))
        for marker in ("PLAY_START_CUSHION_S", "PLAY_REBUFFER_CUSHION_S", "localQueueDur", "function pumpLocal", "function resetLocalPlayback", "localAllReceived", "localProducerRate", "localStartDelay", "paceExtra", "asrLanguageHint"):
            self.assertIn(marker, appjs)
        # Auto mode uses the buffered local canvas rig on all devices (server video remains explicit).
        self.assertIn("prefer_server: false", appjs)
        # Background atlas prefetch yields to active spoken turns instead of competing with playback.
        self.assertIn("State.sessionState !== 'idle'", appjs)
        sw = (root / "web/sw.js").read_text(encoding="utf-8")
        for f in ("web/index.html", "web/static/index.html"):
            html = (root / f).read_text(encoding="utf-8")
            app_url = re.search(r'/static/app\.js\?v=[^"\']+', html)
            css_url = re.search(r'/static/styles\.css\?v=[^"\']+', html)
            self.assertIsNotNone(app_url, f)
            self.assertIsNotNone(css_url, f)
            self.assertIn(app_url.group(0), sw)
            self.assertIn(css_url.group(0), sw)


if __name__ == "__main__":
    unittest.main()
