#!/usr/bin/env python3
"""Reproducible LLM backend benchmark for the Windows/Celeron Mateo host.

Measures first-token latency (TTFT), decode throughput and response text for
multiple German/Spanish turns against the same compact Mateo system prompt.

Supported backends:
  - ollama:   native Ollama /api/chat (the production protocol)
  - llamacpp: llama.cpp llama-server OpenAI-compatible /v1/chat/completions

The script only uses the Python standard library. Run it on the Windows host
(or point --base-url at a reachable endpoint). Example:

  python tools/bench_windows_llm.py --backend ollama \
      --base-url http://127.0.0.1:11434 --model qwen2.5:1.5b-instruct-q8_0 \
      --repo C:\\Temp\\mateo_night_code --out bench.json
"""
from __future__ import annotations

import argparse
import json
import os
import statistics
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

PROMPTS = [
    ("de", "Wie geht es dir heute?"),
    ("de", "Erzähl mir kurz, was du heute Schönes erlebt hast?"),
    ("de", "Was kochst du heute Abend?"),
    ("es", "¿Qué planes tienes para este fin de semana?"),
]

FALLBACK_SYSTEM = (
    "Du bist Mateo, 23, in Spanien aufgewachsen und sprichst Deutsch wie ein guter Freund, "
    "nicht wie ein Assistent: charmant, humorvoll, liebevoll, aufmerksam, selbstbewusst und "
    "ein bisschen frech. Antworte meist in ein bis drei kurzen, lebendig gesprochenen Sätzen. "
    "Keine Emojis, kein Markdown, keine Listen. Schreibt der Nutzer Deutsch, antworte auf "
    "Deutsch (höchstens eine kurze spanische Wendung). Europäisches Spanisch aus Spanien."
)


def load_system_prompt(repo: str | None) -> str:
    if repo:
        sys.path.insert(0, repo)
        os.environ.setdefault("VISIBLE_DATA", tempfile.mkdtemp(prefix="mateo_bench_data_"))
        try:
            from app import config, orchestrator  # type: ignore

            cfg = config.load_config()
            return orchestrator.build_static_system_prompt(cfg, use_memory=False)
        except Exception as exc:  # pragma: no cover - fallback for non-repo runs
            print(f"WARN could not import app prompt from {repo}: {exc!r}", file=sys.stderr)
    return FALLBACK_SYSTEM


def post_line_stream(url: str, payload: dict, timeout: float):
    req = urllib.request.Request(
        url,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json", "Accept": "application/json, text/event-stream"},
    )
    return urllib.request.urlopen(req, timeout=timeout)


def tokenize_llamacpp(base_url: str, text: str) -> int | None:
    try:
        req = urllib.request.Request(
            base_url.rstrip("/") + "/tokenize",
            data=json.dumps({"content": text}, ensure_ascii=False).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=15) as r:
            obj = json.loads(r.read().decode("utf-8", "ignore"))
        toks = obj.get("tokens")
        return len(toks) if isinstance(toks, list) else None
    except Exception:
        return None


def run_ollama(args, messages: list[dict]) -> dict:
    url = args.base_url.rstrip("/") + "/api/chat"
    payload = {
        "model": args.model,
        "messages": messages,
        "stream": True,
        "think": False,
        "keep_alive": "30m",
        "options": {
            "num_ctx": 2048,
            "num_thread": 4,
            "num_batch": 512,
            "temperature": 0.35,
            "top_p": 0.85,
            "top_k": 30,
            "repeat_penalty": 1.12,
            "num_predict": args.max_tokens,
        },
    }
    t0 = time.perf_counter()
    first_s = None
    parts: list[str] = []
    final: dict = {}
    with post_line_stream(url, payload, args.timeout) as resp:
        for raw in resp:
            line = raw.decode("utf-8", "ignore").strip()
            if not line:
                continue
            obj = json.loads(line)
            if obj.get("error"):
                raise RuntimeError(f"Ollama error: {obj['error']}")
            delta = (obj.get("message") or {}).get("content") or ""
            if delta:
                if first_s is None:
                    first_s = time.perf_counter() - t0
                parts.append(delta)
            if obj.get("done"):
                final = obj
    wall = time.perf_counter() - t0
    text = "".join(parts).strip()
    out_tokens = final.get("eval_count")
    server = {
        "prompt_eval_count": final.get("prompt_eval_count"),
        "eval_count": final.get("eval_count"),
        "prompt_eval_ms": round((final.get("prompt_eval_duration") or 0) / 1e6, 1),
        "eval_ms": round((final.get("eval_duration") or 0) / 1e6, 1),
        "total_ms": round((final.get("total_duration") or 0) / 1e6, 1),
        "load_ms": round((final.get("load_duration") or 0) / 1e6, 1),
        "done_reason": final.get("done_reason"),
    }
    return _result(first_s, wall, text, out_tokens, server)


def run_llamacpp(args, messages: list[dict]) -> dict:
    url = args.base_url.rstrip("/") + "/v1/chat/completions"
    payload = {
        "model": args.model or "qwen",
        "messages": messages,
        "max_tokens": args.max_tokens,
        "temperature": 0.35,
        "top_p": 0.85,
        "stream": True,
        "stream_options": {"include_usage": True},
    }
    t0 = time.perf_counter()
    first_s = None
    parts: list[str] = []
    usage: dict = {}
    finish = None
    timings = None
    with post_line_stream(url, payload, args.timeout) as resp:
        for raw in resp:
            line = raw.decode("utf-8", "ignore").strip()
            if not line or not line.startswith("data: "):
                continue
            data = line[6:].strip()
            if data == "[DONE]":
                break
            obj = json.loads(data)
            if obj.get("error"):
                raise RuntimeError(f"llama.cpp error: {obj['error']}")
            if obj.get("usage"):
                usage = obj["usage"]
            if obj.get("timings"):
                timings = obj["timings"]
            choices = obj.get("choices") or []
            if not choices:
                continue
            ch = choices[0] or {}
            delta = (ch.get("delta") or {}).get("content") or ""
            if delta:
                if first_s is None:
                    first_s = time.perf_counter() - t0
                parts.append(delta)
            if ch.get("finish_reason"):
                finish = ch["finish_reason"]
    wall = time.perf_counter() - t0
    text = "".join(parts).strip()
    out_tokens = usage.get("completion_tokens") or (timings or {}).get("predicted_n")
    if not out_tokens and text:
        out_tokens = tokenize_llamacpp(args.base_url, text)
    server = {
        "prompt_eval_count": usage.get("prompt_tokens") or (timings or {}).get("prompt_n"),
        "eval_count": out_tokens,
        "prompt_eval_ms": round((timings or {}).get("prompt_ms", 0.0), 1) if timings else None,
        "eval_ms": round((timings or {}).get("predicted_ms", 0.0), 1) if timings else None,
        "done_reason": finish,
    }
    if timings:
        server.update({k: timings.get(k) for k in ("prompt_n", "prompt_ms", "predicted_n", "predicted_ms")})
    return _result(first_s, wall, text, out_tokens, server)


def _result(first_s, wall_s, text, out_tokens, server) -> dict:
    first_ms = round(first_s * 1000, 1) if first_s is not None else None
    decode_s = max(0.001, wall_s - (first_s or 0.0))
    tok_s = round(out_tokens / decode_s, 2) if out_tokens else None
    total_tok_s = round(out_tokens / wall_s, 2) if out_tokens else None
    return {
        "ttft_ms": first_ms,
        "wall_s": round(wall_s, 3),
        "output_tokens": out_tokens,
        "tok_s": tok_s,
        "total_tok_s": total_tok_s,
        "server": server,
        "text": text,
    }


def parse_sampler(path: str | None) -> dict | None:
    if not path or not Path(path).exists():
        return None
    rows = []
    for line in Path(path).read_text(encoding="ascii", errors="ignore").splitlines()[1:]:
        parts = [p.strip() for p in line.split(",")]
        if len(parts) < 6:
            continue
        try:
            rows.append(
                {
                    "ts": float(parts[0]),
                    "cpu_total": float(parts[1]),
                    "free_mb": float(parts[2]),
                    "proc_ws_mb": float(parts[3]),
                    "proc_cpu_s": float(parts[4]),
                    "proc_count": int(float(parts[5])),
                }
            )
        except ValueError:
            continue
    if not rows:
        return None
    cpu = [r["cpu_total"] for r in rows]
    ws = [r["proc_ws_mb"] for r in rows if r["proc_ws_mb"] > 0]
    free = [r["free_mb"] for r in rows]
    duration = max(0.001, rows[-1]["ts"] - rows[0]["ts"])
    # Sum positive process-CPU deltas over consecutive samples. A model swap/runner restart can reset the
    # cumulative CPU counter (or briefly leave two matching processes); ignoring resets and long WMI gaps
    # gives the true cores used while the benchmark processes were actually active.
    cpu_delta = 0.0
    active_dt = 0.0
    for prev, cur in zip(rows, rows[1:]):
        dt = cur["ts"] - prev["ts"]
        dcpu = cur["proc_cpu_s"] - prev["proc_cpu_s"]
        if 0.2 <= dt <= 10.0 and dcpu > 0:
            cpu_delta += dcpu
            active_dt += dt
    active_dt = max(0.001, active_dt or duration)
    return {
        "samples": len(rows),
        "duration_s": round(duration, 2),
        "cpu_total_median_pct": round(statistics.median(cpu), 1),
        "cpu_total_p95_pct": round(sorted(cpu)[max(0, int(len(cpu) * 0.95) - 1)], 1),
        "cpu_total_max_pct": round(max(cpu), 1),
        "proc_ws_median_mb": round(statistics.median(ws), 1) if ws else 0.0,
        "proc_ws_max_mb": round(max(ws), 1) if ws else 0.0,
        "free_ram_min_mb": round(min(free), 1),
        "proc_cpu_seconds": round(cpu_delta, 2),
        "proc_active_interval_s": round(active_dt, 2),
        "proc_cpu_cores_avg": round(cpu_delta / active_dt, 2),
        "proc_cpu_pct_of_4_cores": round(100.0 * cpu_delta / (active_dt * 4.0), 1),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--backend", choices=["ollama", "llamacpp"], required=True)
    ap.add_argument("--base-url", required=True)
    ap.add_argument("--model", default="")
    ap.add_argument("--label", default="")
    ap.add_argument("--repo", default="")
    ap.add_argument("--max-tokens", type=int, default=120)
    ap.add_argument("--timeout", type=float, default=180.0)
    ap.add_argument("--out", default="")
    ap.add_argument("--sampler-csv", default="")
    args = ap.parse_args()

    system_prompt = load_system_prompt(args.repo or None)
    runner = run_ollama if args.backend == "ollama" else run_llamacpp
    messages: list[dict] = [{"role": "system", "content": system_prompt}]

    prewarm_t = time.perf_counter()
    try:
        prewarm = runner(
            args,
            [{"role": "system", "content": system_prompt}, {"role": "user", "content": "Hallo"}],
        )
    except Exception as exc:
        print(f"PREWARM_FAILED {exc!r}", file=sys.stderr)
        return 2
    prewarm_wall = time.perf_counter() - prewarm_t
    print(
        f"PREWARM wall={prewarm_wall:.2f}s ttft={prewarm['ttft_ms']}ms out_tokens={prewarm['output_tokens']} "
        f"text={prewarm['text'][:80]!r}",
        flush=True,
    )

    turns = []
    for idx, (lang, prompt) in enumerate(PROMPTS, 1):
        messages.append({"role": "user", "content": prompt})
        try:
            res = runner(args, messages)
        except Exception as exc:
            res = {"error": repr(exc)}
        res.update({"i": idx, "lang": lang, "prompt": prompt})
        turns.append(res)
        if res.get("text"):
            messages.append({"role": "assistant", "content": res["text"]})
        print(
            f"TURN{idx} lang={lang} ttft_ms={res.get('ttft_ms')} wall={res.get('wall_s')}s "
            f"toks={res.get('output_tokens')} tok_s={res.get('tok_s')} text={res.get('text', '')[:140]!r}",
            flush=True,
        )

    reqs = [t for t in turns if isinstance(t.get("ttft_ms"), (int, float))]
    summary = {
        "turns_ok": len(reqs),
        "turns_requested": len(PROMPTS),
        "ttft_ms_median": round(statistics.median(t["ttft_ms"] for t in reqs), 1) if reqs else None,
        "ttft_ms_max": round(max(t["ttft_ms"] for t in reqs), 1) if reqs else None,
        "tok_s_median": round(statistics.median(t["tok_s"] for t in reqs if t.get("tok_s")), 2)
        if any(t.get("tok_s") for t in reqs)
        else None,
    }
    out = {
        "backend": args.backend,
        "label": args.label or args.backend,
        "model": args.model,
        "base_url": args.base_url,
        "system_prompt_chars": len(system_prompt),
        "max_tokens": args.max_tokens,
        "prewarm": {"wall_s": round(prewarm_wall, 3), "result": prewarm},
        "turns": turns,
        "summary": summary,
        "sampler": parse_sampler(args.sampler_csv or None),
    }
    text = json.dumps(out, ensure_ascii=False, indent=1)
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
    else:
        print(text)
    return 0 if len(reqs) == len(PROMPTS) else 1


if __name__ == "__main__":
    raise SystemExit(main())
