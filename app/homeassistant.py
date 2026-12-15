"""Optional Home Assistant integration (strictly read-only by default; never writes automations)."""
from __future__ import annotations

import time

import httpx

from . import config

HOME_WORDS = (
    "zuhause", "wohnung", "haus", "wohnzimmer", "küche", "kueche", "schlafzimmer", "bad", "balkon", "temperatur",
    "warm", "kalt", "heizung", "thermostat", "licht", "lampe", "fenster", "tür", "tuer", "luftfeuchtigkeit",
    "feuchtigkeit", "co2", "strom", "energie", "verbrauch", "home assistant", "sensor", "batterie", "wetter",
    "rollladen", "jalousie", "steckdose", "bewegung", "alarm", "rauchmelder",
)


class HomeAssistant:
    def __init__(self) -> None:
        self._cache = {"ts": 0.0, "states": []}

    def _cfg(self) -> dict:
        return config.load_config().get("home_assistant", {})

    def _headers(self, token: str) -> dict:
        return {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}

    async def test(self, url: str | None = None, token: str | None = None) -> dict:
        cfg = self._cfg()
        url = (url if url is not None else cfg.get("url") or "").rstrip("/")
        token = token if token is not None else (cfg.get("token") or "")
        if not url or not token:
            return {"ok": False, "error": "URL oder Token fehlt."}
        try:
            async with httpx.AsyncClient(timeout=6, verify=True) as client:
                r = await client.get(f"{url}/api/", headers=self._headers(token))
                if r.status_code != 200:
                    return {"ok": False, "error": f"HTTP {r.status_code}"}
                data = r.json()
                return {"ok": True, "message": data.get("message", "API running"), "url": url}
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    async def states(self, force: bool = False) -> list[dict]:
        cfg = self._cfg()
        if not cfg.get("enabled") or not cfg.get("url") or not cfg.get("token"):
            return []
        if not force and time.time() - self._cache["ts"] < 8:
            return self._cache["states"]
        url = cfg["url"].rstrip("/")
        try:
            async with httpx.AsyncClient(timeout=5) as client:
                r = await client.get(f"{url}/api/states", headers=self._headers(cfg["token"]))
                r.raise_for_status()
                states = r.json()
            self._cache = {"ts": time.time(), "states": states if isinstance(states, list) else []}
        except Exception:
            # keep stale cache silently; do not disturb the conversation
            pass
        return self._cache["states"]

    async def context_for_query(self, query: str) -> str:
        cfg = self._cfg()
        if not cfg.get("enabled"):
            return ""
        q = (query or "").lower()
        if not any(w in q for w in HOME_WORDS):
            return ""
        states = await self.states()
        if not states:
            return ""
        order = {"climate": 0, "sensor": 1, "binary_sensor": 2, "weather": 3, "light": 4, "switch": 5, "person": 6}
        rows = []
        for s in states:
            eid = s.get("entity_id", "")
            domain = eid.split(".")[0]
            if domain not in order:
                continue
            attr = s.get("attributes") or {}
            name = attr.get("friendly_name") or eid
            unit = attr.get("unit_of_measurement") or ""
            state = s.get("state", "")
            rows.append((order[domain], f"- {name} ({eid}): {state}{(' ' + unit) if unit else ''}"))
        rows.sort(key=lambda x: x[0])
        rows = rows[:35]
        if not rows:
            return ""
        return "Aktuelle Home-Assistant-Zustände (nur lesend, falls relevant):\n" + "\n".join(r[1] for r in rows)


home_assistant = HomeAssistant()
