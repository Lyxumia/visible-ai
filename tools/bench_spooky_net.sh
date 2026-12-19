#!/bin/zsh
# Latenz/Jitter vom Entwicklungs-Mac zum Server messen (LAN + Tailscale).
# Aufruf: tools/bench_spooky_net.sh <ausgabe.txt> <LAN-IP> [TAILSCALE-IP] [MAGICDNS-NAME]
# Hinweis: IPs/Hostnamen sind bewusst keine Defaults (Sanitisierung, AGENTS.md §3).
set -u
out="${1:?Ausgabedatei}"
lan_ip="${2:?LAN-IP des Servers}"
ts_ip="${3:-}"
ts_name="${4:-}"
{
  echo "=== $(date -Iseconds) ==="
  echo "--- ping LAN ${lan_ip} (30x, 200 ms) ---"
  ping -c 30 -i 0.2 -W 1000 "$lan_ip"
  if [[ -n "$ts_ip" ]]; then
    echo "--- ping Tailscale ${ts_ip} (20x, 300 ms) ---"
    ping -c 20 -i 0.3 -W 1000 "$ts_ip"
  fi
  if [[ -n "$ts_name" ]] && command -v tailscale >/dev/null 2>&1; then
    echo "--- tailscale ping ${ts_name} (10x) ---"
    tailscale ping -c 10 "$ts_name"
  fi
} > "$out" 2>&1
cat "$out"
