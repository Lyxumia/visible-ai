"""Optional Home Assistant integration (strictly opt-in, allowlist-first, read-only by default).

v72 hardening:
- Disabled by default; nothing is read or sent unless explicitly enabled in config/admin UI.
- Only explicitly approved entities are used for context/control. Legacy living presence/light
  lists count as explicit approval for those two groups.
- Control is restricted to explicitly approved ``light`` entities and approved actions
  (``turn_on``/``turn_off``) and requires ``allow_control``. Door locks, alarms, cameras,
  covers and other safety-critical domains can never be approved or controlled.
- Tokens stay server-side and are never included in prompts, logs or API responses.
"""
from __future__ import annotations

import re
import time
from typing import Any

import httpx

from . import config

# Domains that may be read if the entity id is explicitly listed in an allowlist.
READ_DOMAINS = {"sensor", "binary_sensor", "weather", "climate", "light", "switch",
                "person", "device_tracker", "input_boolean", "input_number", "sun"}
# Only explicitly approved lights can be controlled; no locks/alarms/covers/climate/etc.
CONTROL_DOMAINS = {"light"}
CONTROL_ACTIONS = ("turn_on", "turn_off")
FORBIDDEN_DOMAINS = {"lock", "alarm_control_panel", "camera", "cover", "siren", "valve",
                     "water_heater", "vacuum", "button", "scene", "script", "automation"}
CONTEXT_DOMAINS = {"sensor", "binary_sensor", "weather", "climate", "light", "person", "device_tracker", "sun"}

HOME_WORDS = (
    "zuhause", "wohnung", "haus", "wohnzimmer", "küche", "kueche", "schlafzimmer", "bad", "balkon", "temperatur",
    "warm", "kalt", "heizung", "thermostat", "licht", "lampe", "fenster", "tür", "tuer", "luftfeuchtigkeit",
    "feuchtigkeit", "co2", "strom", "energie", "verbrauch", "home assistant", "sensor", "batterie", "wetter",
    "rollladen", "jalousie", "steckdose", "bewegung", "alarm", "rauchmelder",
)


def entity_domain(entity_id: str) -> str:
    return str(entity_id or "").split(".", 1)[0].strip().lower()


def is_forbidden_entity(entity_id: str) -> bool:
    return entity_domain(entity_id) in FORBIDDEN_DOMAINS


def normalize_entity(entity_id: str) -> str:
    eid = str(entity_id or "").strip().lower()
    if not re.match(r"^[a-z0-9_]+\.[a-z0-9_]+$", eid):
        return ""
    return "" if is_forbidden_entity(eid) else eid


def _clean_entities(values: Any) -> list[str]:
    out: list[str] = []
    for raw in values if isinstance(values, (list, tuple, set)) else []:
        eid = normalize_entity(str(raw))
        if eid and eid not in out:
            out.append(eid)
    return out[:80]


def validate_config_section(ha: dict | None, living_ha: dict | None = None) -> dict:
    """Validate and clean HA allowlists; rejects forbidden safety entities."""
    ha = dict(ha) if isinstance(ha, dict) else {}
    living_ha = dict(living_ha) if isinstance(living_ha, dict) else {}
    for label, source, key in (("allowed_entities", ha, "allowed_entities"),
                               ("read_entities", ha, "read_entities"),
                               ("living_entities", living_ha, "allowed_entities"),
                               ("presence_entities", living_ha, "presence_entities"),
                               ("light_entities", living_ha, "light_entities")):
        raw = source.get(key) if isinstance(source, dict) else None
        if raw is None:
            continue
        if not isinstance(raw, list):
            raise ValueError(f"{label} muss eine Liste von Entitäts-IDs sein")
        cleaned_ents = []
        for item in raw:
            eid = str(item or "").strip().lower()
            if not eid:
                continue
            if is_forbidden_entity(eid):
                raise ValueError(f"Sicherheitskritische Entität nicht erlaubt: {eid}")
            if entity_domain(eid) not in READ_DOMAINS and entity_domain(eid) not in CONTROL_DOMAINS:
                raise ValueError(f"Nicht unterstützte Entitätsart: {eid}")
            if not re.match(r"^[a-z0-9_]+\.[a-z0-9_]+$", eid):
                raise ValueError(f"Ungültige Entitäts-ID: {eid}")
            if eid not in cleaned_ents:
                cleaned_ents.append(eid)
        source[key] = cleaned_ents[:80]
    for key in ("weather_entity", "time_entity"):
        if key in ha:
            eid = str(ha.get(key) or "").strip().lower()
            if eid:
                if is_forbidden_entity(eid) or entity_domain(eid) not in READ_DOMAINS:
                    raise ValueError(f"Ungültige Entität für {key}: {eid}")
            ha[key] = eid[:80]
    actions = ha.get("allowed_actions")
    if actions is not None:
        if not isinstance(actions, list):
            raise ValueError("allowed_actions muss eine Liste sein")
        cleaned = []
        for action in actions:
            a = str(action or "").strip().lower()
            if a not in CONTROL_ACTIONS:
                raise ValueError(f"Nicht erlaubte Home-Assistant-Aktion: {a}")
            if a not in cleaned:
                cleaned.append(a)
        ha["allowed_actions"] = cleaned
    return {"home_assistant": ha, "living_home_assistant": living_ha}


def _section() -> dict:
    return config.load_config().get("home_assistant", {}) or {}


def _living_section(cfg: dict | None = None) -> dict:
    cfg = cfg or config.load_config()
    return ((cfg.get("living") or {}).get("home_assistant") or {})


class HomeAssistant:
    def __init__(self) -> None:
        self._cache = {"ts": 0.0, "states": []}

    def _cfg(self) -> dict:
        return _section()

    def _headers(self, token: str) -> dict:
        return {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}

    def approved_entities(self, cfg: dict | None = None) -> list[str]:
        cfg = cfg or config.load_config()
        ha = cfg.get("home_assistant") or {}
        living_ha = _living_section(cfg)
        ents: list[str] = []
        for source in (ha.get("allowed_entities"), ha.get("read_entities"),
                       living_ha.get("allowed_entities"), living_ha.get("presence_entities"),
                       living_ha.get("light_entities")):
            for eid in _clean_entities(source):
                if eid not in ents:
                    ents.append(eid)
        for key in ("weather_entity", "time_entity"):
            eid = normalize_entity(str(ha.get(key) or living_ha.get(key) or ""))
            if eid and eid not in ents:
                ents.append(eid)
        return ents

    def controllable_entities(self, cfg: dict | None = None) -> list[str]:
        cfg = cfg or config.load_config()
        ha = cfg.get("home_assistant") or {}
        if not (ha.get("enabled") and ha.get("allow_control")):
            return []
        explicit = set(_clean_entities(ha.get("allowed_entities")) + _clean_entities(ha.get("control_entities")))
        explicit |= set(_clean_entities(_living_section(cfg).get("light_entities")))
        return [e for e in self.approved_entities(cfg) if e in explicit and entity_domain(e) in CONTROL_DOMAINS]

    def allowed_actions(self, cfg: dict | None = None) -> list[str]:
        cfg = cfg or config.load_config()
        ha = cfg.get("home_assistant") or {}
        raw = ha.get("allowed_actions")
        if not isinstance(raw, list):
            return list(CONTROL_ACTIONS)
        out = [str(a).strip().lower() for a in raw if str(a).strip().lower() in CONTROL_ACTIONS]
        return out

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

    async def raw_states(self, force: bool = False) -> list[dict]:
        """Raw states for the admin setup picker only; never injected into prompts."""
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

    async def states(self, force: bool = False) -> list[dict]:
        """Approved, non-forbidden states only (used for living context and conversation)."""
        cfg = config.load_config()
        ha = cfg.get("home_assistant") or {}
        if not ha.get("enabled"):
            return []
        approved = set(self.approved_entities(cfg))
        if not approved:
            return []
        raw = await self.raw_states(force=force)
        out = []
        for s in raw:
            eid = normalize_entity(str((s or {}).get("entity_id") or ""))
            if not eid or eid not in approved:
                continue
            dom = entity_domain(eid)
            if dom not in READ_DOMAINS and not (dom in CONTROL_DOMAINS and dom == "light"):
                continue
            out.append(s)
        return out

    async def entities_for_setup(self) -> list[dict]:
        """Sanitized entity metadata for the admin allowlist picker (no token/secret attributes)."""
        raw = await self.raw_states(force=True)
        approved = set(self.approved_entities())
        out = []
        for s in raw:
            eid = normalize_entity(str((s or {}).get("entity_id") or ""))
            if not eid:
                continue
            dom = entity_domain(eid)
            if dom not in READ_DOMAINS and dom not in CONTROL_DOMAINS:
                continue
            attr = s.get("attributes") or {}
            out.append({"entity_id": eid, "name": str(attr.get("friendly_name") or eid),
                        "state": str(s.get("state") or ""), "unit": str(attr.get("unit_of_measurement") or ""),
                        "domain": dom, "approved": eid in approved,
                        "controllable": dom in CONTROL_DOMAINS and eid in set(self.controllable_entities())})
        return out[:300]

    async def context_for_query(self, query: str, cfg: dict | None = None) -> str:
        cfg = cfg or config.load_config()
        ha = cfg.get("home_assistant") or {}
        if not ha.get("enabled"):
            return ""
        q = (query or "").lower()
        if not any(w in q for w in HOME_WORDS) and not re.search(r"\b(uhrzeit|wie spät|wie spaet|wetter|temperatur|licht|lampe|zuhause)\b", q):
            return ""
        states = await self.states()
        if not states:
            return ""
        try:
            from datetime import datetime
            local_time = datetime.now().strftime("%H:%M")
        except Exception:
            local_time = ""
        rows = []
        for s in states:
            eid = str(s.get("entity_id") or "")
            dom = entity_domain(eid)
            attr = s.get("attributes") or {}
            name = str(attr.get("friendly_name") or eid)
            unit = str(attr.get("unit_of_measurement") or "")
            state = str(s.get("state") or "")
            if dom == "weather":
                temp = attr.get("temperature")
                extra = []
                if temp is not None:
                    extra.append(f"{temp}°")
                if attr.get("humidity") is not None:
                    extra.append(f"{attr.get('humidity')}% Luftfeuchte")
                rows.append(f"- Wetter ({name}): {state}" + ((" " + ", ".join(extra)) if extra else ""))
            elif dom == "light":
                if q and not any(w in q for w in ("licht", "lampe", "wohnzimmer", "küche", "kueche", "schlafzimmer", "bad", "flur", "hell", "dunkel")):
                    continue
                rows.append(f"- Licht ({name}, {eid}): {state}")
            elif dom in CONTEXT_DOMAINS:
                if dom in ("sensor", "binary_sensor", "climate") and q and not any(
                        w in q for w in ("temperatur", "feucht", "co2", "strom", "energie", "verbrauch", "bewegung", "wetter", "klima", "heizung", "zuhause", "haus", "fenster", "tür", "tuer", "batterie")):
                    # only include when query is home-related; all rows here already matched HOME_WORDS/above
                    pass
                rows.append(f"- {name} ({eid}): {state}" + ((" " + unit) if unit else ""))
        if not rows:
            return ""
        intro = f"Aktuelle freigegebene Home-Assistant-Zustände (nur lesend, lokale Uhrzeit {local_time}):" if local_time else "Aktuelle freigegebene Home-Assistant-Zustände (nur lesend):"
        return intro + "\n" + "\n".join(rows[:25])

    async def call_service(self, entity_id: str, service: str, payload: dict | None = None) -> dict:
        """Control an explicitly approved light entity (never locks/alarms/safety devices)."""
        cfg = config.load_config()
        ha = cfg.get("home_assistant") or {}
        eid = normalize_entity(entity_id)
        svc = str(service or "").strip().lower()
        if not ha.get("enabled"):
            return {"ok": False, "error": "disabled", "message": "Home Assistant ist nicht aktiviert."}
        if not ha.get("allow_control"):
            return {"ok": False, "error": "control_not_allowed", "message": "Die Gerätesteuerung ist nicht freigegeben; ich darf nur Zustände lesen."}
        if not eid or is_forbidden_entity(eid):
            return {"ok": False, "error": "forbidden_entity", "message": "Diese Entität ist aus Sicherheitsgründen nicht freigegeben."}
        if entity_domain(eid) not in CONTROL_DOMAINS:
            return {"ok": False, "error": "forbidden_domain", "message": "Es dürfen nur ausdrücklich freigegebene Leuchten geschaltet werden."}
        if eid not in self.controllable_entities(cfg):
            return {"ok": False, "error": "not_approved", "message": "Diese Leuchte ist nicht ausdrücklich freigegeben."}
        if svc not in self.allowed_actions(cfg):
            return {"ok": False, "error": "action_not_allowed", "message": f"Die Aktion {svc} ist nicht freigegeben."}
        url = str(ha.get("url") or "").rstrip("/")
        token = str(ha.get("token") or "")
        if not url or not token:
            return {"ok": False, "error": "missing_config", "message": "Für Home Assistant fehlen URL oder Token."}
        body: dict = {"entity_id": eid}
        if payload:
            if svc == "turn_on" and payload.get("brightness_pct") is not None:
                try:
                    pct = max(1, min(100, int(round(float(payload.get("brightness_pct"))))))
                    body["brightness_pct"] = pct
                except Exception:
                    pass
        try:
            async with httpx.AsyncClient(timeout=8) as client:
                r = await client.post(f"{url}/api/services/light/{svc}", headers=self._headers(token), json=body)
                if r.status_code >= 400:
                    return {"ok": False, "error": f"http_{r.status_code}", "message": f"Home Assistant hat den Befehl abgelehnt (HTTP {r.status_code})."}
            try:
                from . import db
                db.log_event("ha_service_called", {"entity_id": eid, "service": f"light.{svc}", "profile": db.get_active_profile()})
            except Exception:
                pass
            return {"ok": True, "entity_id": eid, "service": f"light.{svc}", "message": "ausgeführt"}
        except Exception:
            return {"ok": False, "error": "unreachable", "message": "Home Assistant war nicht erreichbar; nichts wurde geschaltet."}

    async def handle_voice_command(self, text: str) -> dict | None:
        """Deterministic German voice control for explicitly approved lights only.

        Returns None when the utterance is not a control command. Never calls an LLM and never
        guesses an entity outside the explicit allowlist.
        """
        cfg = config.load_config()
        ha = cfg.get("home_assistant") or {}
        if not ha.get("enabled"):
            return None
        low = str(text or "").lower()
        if not re.search(r"\b(schalte|schalte|mach|mache|stelle|dreh|dimme|aktiviere|deaktiviere|aus|an)\b", low):
            return None
        if not re.search(r"(licht|lampe|leuchte|hue)", low):
            return None
        controllable = self.controllable_entities(cfg)
        if not ha.get("allow_control"):
            return {"handled": True, "ok": False, "message": "Die Home-Assistant-Steuerung ist nicht freigegeben – ich darf nur Zustände lesen."}
        if not controllable:
            return {"handled": True, "ok": False, "message": "Es sind keine Leuchten ausdrücklich für die Steuerung freigegeben."}
        states = await self.states()
        by_id = {str(s.get("entity_id") or ""): s for s in states}
        # match room/name tokens against approved lights only
        room_words = ["wohnzimmer", "küche", "kueche", "schlafzimmer", "bad", "flur", "esszimmer", "balkon", "büro", "buero", "kinderzimmer", "garage", "garten"]
        room = next((w for w in room_words if w in low), "")
        best = None; best_score = -1
        for eid in controllable:
            s = by_id.get(eid) or {}
            name = str((s.get("attributes") or {}).get("friendly_name") or eid).lower()
            score = 0
            if room and (room.replace("ü", "ue") in name.replace("ü", "ue")):
                score += 4
            for tok in re.findall(r"[a-zäöüß]{4,}", low):
                if tok in ("licht", "lampe", "leuchte", "schalte", "mache", "stelle", "dreh", "dimme", "bitte", "gerade", "etwas"):
                    continue
                if tok in name or tok in eid.split(".")[-1]:
                    score += 2
            if eid in low:
                score += 5
            if score > best_score:
                best, best_score = eid, score
        # if a room was named, never fall back to a different room's light
        if room and best_score < 4:
            return {"handled": True, "ok": False, "message": f"Ich habe keine freigegebene Leuchte für {room} gefunden – ich habe nichts geschaltet."}
        if not best:
            return {"handled": True, "ok": False, "message": "Ich habe keine passende freigegebene Leuchte gefunden – nichts geschaltet."}
        fname = str((by_id.get(best, {}).get("attributes") or {}).get("friendly_name") or best)
        if re.search(r"\b(aus|ab|ausschalten|deaktiviere|dunkel)\b", low):
            svc = "turn_off"; payload = None
        elif re.search(r"\b(dimme|dimmen|prozent|%)\b", low):
            svc = "turn_on"; payload = {"brightness_pct": 35}
            m = re.search(r"(\d{1,3})\s*%", low)
            if m:
                payload["brightness_pct"] = max(1, min(100, int(m.group(1))))
        elif re.search(r"\b(an|ein|einschalten|aktiviere|hell)\b", low):
            svc = "turn_on"; payload = None
        else:
            return {"handled": True, "ok": False, "message": f"Was genau soll ich mit „{fname}“ machen – an- oder ausschalten?"}
        res = await self.call_service(best, svc, payload)
        if res.get("ok"):
            msg = f"Erledigt: Ich habe „{fname}“ über Home Assistant {'ausgeschaltet' if svc == 'turn_off' else 'eingeschaltet'}."
            if payload and payload.get("brightness_pct") is not None:
                msg = f"Erledigt: „{fname}“ ist jetzt auf {payload['brightness_pct']} % gedimmt."
            return {"handled": True, "ok": True, "message": msg, "entity_id": best, "service": f"light.{svc}"}
        return {"handled": True, "ok": False, "message": res.get("message") or "Home Assistant hat nicht geantwortet; nichts geschaltet."}


home_assistant = HomeAssistant()
