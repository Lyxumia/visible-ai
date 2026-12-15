#!/usr/bin/env python3
"""End-to-end latency benchmark for Mateo (simulated browser voice turn).

Flow per turn (realistic client timing):
  speech clip plays -> voice ends -> client VAD trailing silence (--vad-ms, default 480 ms)
  -> multipart upload POST /api/transcribe -> WS user_text -> first speak_chunk arrives (audio inline WAV)
  -> estimated first audible = first chunk + fixed browser decode/schedule overhead (--client-ms, default 70 ms)

Reports per-turn phases and median/p95 for: end-of-speech -> first audible, ASR, server (LLM+TTS to first chunk).
"""
from __future__ import annotations
import argparse, asyncio, json, ssl, statistics, sys, time, wave
from pathlib import Path
import httpx, websockets
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
TURNS = [
    ("tmp/lat_audio/de1.wav", "Hey, wie geht es dir heute?"),
    ("tmp/lat_audio/de2.wav", "Erzähl mir kurz, was du heute Schönes erlebt hast."),
    ("tmp/lat_audio/de3.wav", "Was hältst du von einem entspannten Abend zu Hause?"),
    ("tmp/lat_audio/de4.wav", "Kannst du mir ein paar Wörter auf Spanisch beibringen?"),
    ("tmp/lat_audio/es1.wav", "Hola, ¿qué tal tu día?"),
    ("tmp/lat_audio/de5.wav", "Ich hatte heute ziemlich viel Stress, ehrlich gesagt."),
    ("tmp/lat_audio/de6.wav", "Was kochst du heute Abend?"),
    ("tmp/lat_audio/de7.wav", "Glaubst du, wir sollten morgen früh laufen gehen?"),
]


def voiced_end_s(path: str) -> float:
    with wave.open(path, "rb") as w:
        sr = w.getframerate(); n = w.getnframes(); pcm = np.frombuffer(w.readframes(n), dtype=np.int16).astype(np.float32) / 32768.0
    hop = int(sr * 0.01)
    if len(pcm) < hop:
        return len(pcm) / sr
    k = len(pcm) // hop
    rms = np.sqrt((pcm[: k * hop].reshape(k, hop) ** 2).mean(axis=1))
    peak = float(rms.max()) or 1.0
    voiced = np.where(rms >= max(0.008, peak * 0.08))[0]
    if len(voiced) == 0:
        return len(pcm) / sr
    return float((voiced[-1] + 1) * 0.01)


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="https://127.0.0.1:9443")
    ap.add_argument("--data", default="/private/tmp/mateo_lat_v4")
    ap.add_argument("--mode", default="client")
    ap.add_argument("--vad-ms", type=float, default=480.0)
    ap.add_argument("--client-ms", type=float, default=70.0)
    ap.add_argument("--warmups", type=int, default=2)
    ap.add_argument("--out", default="docs/latency_v4.json")
    ap.add_argument("--limit", type=int, default=0)
    args = ap.parse_args()
    data = Path(args.data)
    admin = json.loads((data / "secrets.json").read_text())["admin_token"]
    ca = str(data / "certs/ca.crt")
    ws_url = args.base.replace("https://", "wss://") + "/ws"
    sslctx = ssl.create_default_context(cafile=ca)

    async with httpx.AsyncClient(base_url=args.base, verify=ca, timeout=120) as http:
        async with websockets.connect(ws_url, ssl=sslctx, max_size=16_000_000, open_timeout=15) as ws:
            await ws.send(json.dumps({"type": "auth", "role": "admin_test", "token": admin, "hello": {"name": "LatencyBench", "platform": "admin", "mode": args.mode, "caps": {}}}))
            ready = json.loads(await asyncio.wait_for(ws.recv(), timeout=15))
            assert "wake" in ready or ready.get("type") == "ready", ready
            await ws.send(json.dumps({"type": "set_mode", "mode": args.mode}))

            async def one_turn(clip: str, hint: str, paced: bool = True):
                st = voiced_end_s(clip)
                wav_bytes = Path(clip).read_bytes()
                t0 = time.perf_counter()
                if paced:
                    delay = (t0 + st + args.vad_ms / 1000.0) - time.perf_counter()
                    if delay > 0:
                        await asyncio.sleep(delay)
                t_voice_end = t0 + st
                t_vad = time.perf_counter()
                r = await http.post("/api/transcribe", headers={"Authorization": f"Bearer {admin}"},
                                    files={"audio": ("audio.wav", wav_bytes, "audio/wav")}, data={"language": "auto"})
                t_asr = time.perf_counter()
                rec = r.json()
                text = str(rec.get("text") or "").strip()
                t_send0 = time.perf_counter()
                await ws.send(json.dumps({"type": "user_text", "text": text, "source": "voice", "persp": "standing"}))
                first_chunk = None; turn_done = None; thinking = None; chunks = []
                while True:
                    raw = await asyncio.wait_for(ws.recv(), timeout=120)
                    m = json.loads(raw); now = time.perf_counter()
                    typ = m.get("type")
                    if typ == "state" and m.get("state") == "thinking" and thinking is None:
                        thinking = now
                    elif typ == "speak_chunk":
                        if first_chunk is None:
                            first_chunk = now
                        chunks.append({"dt": round(now - t_send0, 3), "index": m.get("index"), "text": m.get("text"), "duration": m.get("duration"), "tts_ms": m.get("tts_ms"), "mode": m.get("mode"), "spans": [(s.get("lang"), s.get("engine")) for s in (m.get("spans") or [])], "b64": bool(m.get("audio_b64")), "tid": m.get("turn_id"), "streaming": bool(m.get("streaming")), "part": m.get("part")})
                    elif typ == "turn_done":
                        turn_done = (now, m)
                        break
                    elif typ == "error":
                        turn_done = (now, m)
                        break
                tid = turn_done[1].get("turn_id")
                await asyncio.sleep(0.15)
                if tid is not None:
                    await ws.send(json.dumps({"type": "playback_done", "turn_id": tid}))
                await asyncio.sleep(0.25)
                eos_to_chunk = (first_chunk - t_voice_end) if first_chunk else None
                eos_to_audible = (eos_to_chunk + args.client_ms / 1000.0) if eos_to_chunk is not None else None
                res = {
                    "clip": Path(clip).name, "hint": hint, "asr_text": text, "asr_ms": round((t_asr - t_vad) * 1000),
                    "asr_elapsed_ms": round(float(rec.get("elapsed") or 0) * 1000),
                    "vad_wait_ms": round((t_vad - t_voice_end) * 1000),
                    "send_to_thinking_ms": round((thinking - t_send0) * 1000) if thinking else None,
                    "server_send_to_first_chunk_ms": round((first_chunk - t_send0) * 1000) if first_chunk else None,
                    "eos_to_first_chunk_s": round(eos_to_chunk, 3) if eos_to_chunk is not None else None,
                    "eos_to_first_audible_s": round(eos_to_audible, 3) if eos_to_audible is not None else None,
                    "turn_total_s": round(turn_done[0] - t_send0, 3),
                    "chunks": chunks, "turn_done": turn_done[1],
                }
                return res

            for i in range(args.warmups):
                clip, hint = TURNS[i % len(TURNS)]
                res = await one_turn(clip, hint)
                print(f"warmup {i+1}: eos->audible {res['eos_to_first_audible_s']}s asr {res['asr_ms']}ms server {res['server_send_to_first_chunk_ms']}ms text={res['asr_text']!r}", flush=True)
            results = []
            turns = TURNS[: args.limit] if args.limit > 0 else TURNS
            for clip, hint in turns:
                res = await one_turn(clip, hint)
                results.append(res)
                print(f"{res['clip']:8s} eos->chunk {res['eos_to_first_chunk_s']}s audible~{res['eos_to_first_audible_s']}s | vad {res['vad_wait_ms']} asr {res['asr_ms']} (+elapsed {res['asr_elapsed_ms']}) server {res['server_send_to_first_chunk_ms']}ms (ttft {res['send_to_thinking_ms']}) | chunks={len(res['chunks'])} dur={res['turn_done'].get('total_duration')} text={res['asr_text']!r}", flush=True)

    def stats(vals):
        vals = [v for v in vals if v is not None]
        if not vals:
            return None
        arr = sorted(vals)
        p95 = arr[min(len(arr) - 1, int(round(0.95 * (len(arr) - 1))))]
        return {"n": len(arr), "median": round(statistics.median(arr), 3), "p95": round(p95, 3), "min": round(min(arr), 3), "max": round(max(arr), 3), "mean": round(statistics.mean(arr), 3)}

    summary = {
        "mode": args.mode, "vad_ms_assumed": args.vad_ms, "client_decode_ms_assumed": args.client_ms,
        "eos_to_first_audible_s": stats([r["eos_to_first_audible_s"] for r in results]),
        "eos_to_first_chunk_s": stats([r["eos_to_first_chunk_s"] for r in results]),
        "server_send_to_first_chunk_ms": stats([r["server_send_to_first_chunk_ms"] for r in results]),
        "asr_ms": stats([r["asr_ms"] for r in results]),
        "asr_worker_elapsed_ms": stats([r["asr_elapsed_ms"] for r in results]),
        "turns": results,
    }
    print("\n=== SUMMARY", json.dumps({k: v for k, v in summary.items() if k != "turns"}, ensure_ascii=False, indent=1))
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    print("saved", out)

if __name__ == "__main__":
    asyncio.run(main())
