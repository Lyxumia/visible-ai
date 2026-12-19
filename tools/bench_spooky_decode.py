import json, time, urllib.request

URL = "http://127.0.0.1:11434/api/generate"
PROMPT = "Erzähle mir in drei kurzen Sätzen, was du heute Schönes erlebt hast."
MODEL = "qwen2.5:1.5b-instruct-q8_0"

def call(num_thread, num_predict=48):
    payload = {
        "model": MODEL,
        "prompt": PROMPT,
        "stream": False,
        "options": {"num_thread": num_thread, "num_ctx": 2048, "num_batch": 512, "num_predict": num_predict, "temperature": 0.3},
    }
    data = json.dumps(payload).encode()
    req = urllib.request.Request(URL, data=data, headers={"Content-Type": "application/json"})
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=180) as r:
        obj = json.loads(r.read().decode())
    wall = time.time() - t0
    ec = obj.get("eval_count") or 0
    ed = (obj.get("eval_duration") or 1) / 1e9
    pc = obj.get("prompt_eval_count") or 0
    pd = (obj.get("prompt_eval_duration") or 1) / 1e9
    return {
        "num_thread": num_thread, "wall_s": round(wall, 2),
        "prompt_tokens": pc, "prompt_tok_s": round(pc / pd, 2) if pd else None,
        "decode_tokens": ec, "decode_tok_s": round(ec / ed, 2) if ed else None,
        "total_ms": obj.get("total_duration", 0) / 1e6,
    }

out = {"model": MODEL, "runs": []}
for n in (2, 4, 2, 4):
    try:
        r = call(n)
    except Exception as e:
        r = {"num_thread": n, "error": str(e)}
    r["ts"] = time.strftime("%H:%M:%S")
    out["runs"].append(r)
    print(json.dumps(r, ensure_ascii=False), flush=True)
print("DECODE_THREADS_DONE")
