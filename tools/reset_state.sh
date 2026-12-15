#!/bin/bash
# Reset Mateo's conversation/memory/device state (keeps TLS certificates, admin token and configuration), restart service, create a fresh pairing code.
set -euo pipefail
ROOT="${VISIBLE_ROOT:-$HOME/Visible AI}"; cd "$ROOT"
UID_NUM="$(id -u)"; LABEL="de.visibleai.server"; PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
/bin/launchctl bootout "gui/$UID_NUM/$LABEL" >/dev/null 2>&1 || true
pkill -f "$ROOT/.venv/bin/python -m app.main" >/dev/null 2>&1 || true
pkill -f "app.main" >/dev/null 2>&1 || true
sleep 2
rm -f data/visible.db data/visible.db-wal data/visible.db-shm data/wake_speaker.json
rm -rf data/media/* data/tmp/*
: > data/logs/visible.log; : > data/logs/server.out
.venv/bin/python - <<'PY'
from app import config, db
sec=config.load_secrets(); sec.pop('pairing', None); config.save_secrets(sec)
db.init_db()
for p in ('marco','niels'):
    db.set_active_profile(p)
    conv=db.active_conversation()
    print(p, 'conversation', conv['id'], 'vocab', len(db.list_vocab()))
PY
for try in 1 2 3 4 5; do /bin/launchctl bootstrap "gui/$UID_NUM" "$PLIST" >/dev/null 2>&1 && break; sleep 2; done
for i in $(seq 1 60); do /usr/bin/curl -sk --max-time 2 https://127.0.0.1:8443/api/health | grep -q '"status":"ok"' && break; sleep 0.5; done
# wait for wake models + LLM to come up a bit
sleep 6
/usr/bin/curl -sk --max-time 3 https://127.0.0.1:8443/api/health; echo
