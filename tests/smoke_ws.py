"""Manual diagnostic for an isolated Mateo server, not the production Mac process."""
import asyncio, json, ssl, time, os
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit
import httpx
import websockets

ROOT = Path(__file__).resolve().parent.parent

async def main():
    data_env = os.environ.get("VISIBLE_ACCEPTANCE_DATA")
    base = urlsplit(os.environ.get("VISIBLE_ACCEPTANCE_BASE", ""))
    if not data_env or base.scheme != "https" or base.hostname not in ("127.0.0.1", "localhost") or base.port in (None, 8443):
        raise SystemExit("Nur isolierter HTTPS-Testserver auf alternativem Loopback-Port. Standardtest: tests/run_acceptance.py")
    data = Path(data_env).resolve()
    real_data = (ROOT / "data").resolve()
    if data == real_data or real_data in data.parents:
        raise SystemExit("Keine Produktionsdaten als Testdaten verwenden.")
    BASE = urlunsplit(("https", base.netloc, "", "", ""))
    CA = str(data / "certs" / "ca.crt")
    admin = json.loads((data / "secrets.json").read_text())["admin_token"]
    async with httpx.AsyncClient(base_url=BASE, verify=CA, timeout=30) as c:
        r=await c.post('/api/admin/pairing/new', headers={'Authorization':f'Bearer {admin}'}); r.raise_for_status(); p=r.json()['pairing']
        r=await c.post('/api/pair', json={'code':p['code'],'name':'Test iPhone','platform':'iPhone iOS 18 Safari','profile':'marco'}); r.raise_for_status(); print('pair', r.status_code); dev=r.json()
        sslctx=ssl.create_default_context(cafile=CA)
        ws_uri=urlunsplit(("wss", base.netloc, "/ws", "", ""))
        async with websockets.connect(ws_uri, ssl=sslctx, max_size=8_000_000) as ws:
            await ws.send(json.dumps({'type':'auth','role':'device','token':dev['token'],'hello':{'name':'Test iPhone','platform':'iPhone','mode':'client','caps':{'prefer_server':False},'profile':'marco'}}))
            ready=json.loads(await ws.recv()); print('ready keys', sorted(ready.keys())); print('ready name/profile/wake/mode', ready.get('name'), ready.get('profile'), ready.get('wake'), ready.get('mode'))
            t0=time.time()
            await ws.send(json.dumps({'type':'user_text','text':'Hallo Mateo, stell dich bitte in einem Satz vor.','source':'text'}))
            chunks=[]
            while True:
                msg=json.loads(await asyncio.wait_for(ws.recv(), timeout=90))
                tp=msg.get('type')
                if tp in ('state','lesson','notification','sources','memory_added'):
                    print(f'  [{time.time()-t0:.2f}s]', tp, {k:v for k,v in msg.items() if k in ('state','emotion','mode','text')})
                elif tp=='speak_chunk':
                    chunks.append(msg); print(f'  [{time.time()-t0:.2f}s] speak_chunk', msg['index'], 'dur', msg['duration'], 'tts_ms', msg.get('tts_ms'), 'mode', msg['mode'], 'video', bool(msg.get('video')), 'emo', msg['emotion']['id'], 'text', msg['text'][:100], 'spans', [(s['lang'],s['engine']) for s in (msg.get('spans') or [])], 'segs', len(msg['timeline']['visemes']))
                elif tp=='turn_done':
                    print(f'  [{time.time()-t0:.2f}s] turn_done', msg); break
                elif tp in ('error','interrupted'):
                    print('  ERROR/INT', msg); break
            for ch in chunks:
                rr=await c.get(ch['audio']); print('   audio GET', rr.status_code, len(rr.content), rr.headers.get('content-type'))
            await ws.send(json.dumps({'type':'playback_done','turn_id':chunks[-1]['turn_id'] if chunks else 0}))
        # memory save test
        async with websockets.connect(ws_uri, ssl=sslctx, max_size=8_000_000) as ws:
            await ws.send(json.dumps({'type':'auth','role':'device','token':dev['token'],'hello':{'platform':'iPhone','mode':'client','profile':'marco'}}))
            await ws.recv()
            await ws.send(json.dumps({'type':'user_text','text':'Merke dir, dass ich am Freitag keine Zeit habe und gerne Paella esse.','source':'text'}))
            t0=time.time()
            while True:
                msg=json.loads(await asyncio.wait_for(ws.recv(), timeout=90))
                if msg.get('type')=='speak_chunk': print(f'  [{time.time()-t0:.2f}s] mem speak', msg['text'][:120])
                if msg.get('type')=='turn_done': break
            await ws.send(json.dumps({'type':'playback_done','turn_id':msg['turn_id']}))
            await asyncio.sleep(2)
        r=await c.get('/api/admin/memories?profile=marco', headers={'Authorization':f'Bearer {admin}'}); print('memories', [(m['id'],m['content']) for m in r.json()['memories']])
if __name__ == "__main__":
    asyncio.run(main())
