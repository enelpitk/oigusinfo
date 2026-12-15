"""Riigi Teataja avaliku API klient: aeglane, vahemällu kettale."""
from __future__ import annotations

import json
import time
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import httpx

API = "https://www.riigiteataja.ee/public-api/api/v1"
TALLINN = ZoneInfo("Europe/Tallinn")


def utc_to_tallinn_date(s: str | None) -> date | None:
    """'2026-12-13T22:00:00Z' -> date(2026, 12, 14)."""
    if not s:
        return None
    dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
    return dt.astimezone(TALLINN).date()


@dataclass
class RedactionInfo:
    global_id: str
    valid_from: date | None
    is_current: bool
    is_future: bool


class RTClient:
    def __init__(self, cache_dir: str | Path = "data/raw", min_interval: float = 3.0,
                 user_agent: str = "personal-law-reader/0.1", redactions_ttl: float = 24 * 3600):
        self.cache = Path(cache_dir)
        self.cache.mkdir(parents=True, exist_ok=True)
        self.min_interval = min_interval
        self.redactions_ttl = redactions_ttl
        self._last = 0.0
        self._http = httpx.Client(headers={"User-Agent": user_agent}, timeout=120, follow_redirects=True)

    def _get(self, path: str, accept: str) -> bytes:
        wait = self.min_interval - (time.monotonic() - self._last)
        if wait > 0:
            time.sleep(wait)
        delay = 5.0
        for attempt in range(5):
            self._last = time.monotonic()
            r = self._http.get(f"{API}/{path}", headers={"Accept": accept})
            if r.status_code == 200:
                return r.content
            if r.status_code in (400, 404):
                r.raise_for_status()
            time.sleep(delay)
            delay *= 2
        raise RuntimeError(f"RT API ei vasta: {path}")

    def _post_json(self, path: str, body: dict) -> dict:
        wait = self.min_interval - (time.monotonic() - self._last)
        if wait > 0:
            time.sleep(wait)
        delay = 5.0
        for _ in range(5):
            self._last = time.monotonic()
            r = self._http.post(f"{API}/{path}", json=body, headers={"Accept": "application/json"})
            if r.status_code == 200:
                return r.json()
            if r.status_code in (400, 404):
                r.raise_for_status()
            time.sleep(delay)
            delay *= 2
        raise RuntimeError(f"RT API ei vasta: {path}")

    def list_acts(self, tab: str = "seadused", ttl: float = 7 * 24 * 3600) -> list[dict]:
        """Kehtivate terviktekstide loend (tab: seadused, vabariigi-valitsuse-maarused, ...).
        Igal kirjel: groupId, id (kehtiva redaktsiooni globaalID), title, abbreviation. ~35 päringut, vahemälu 7 päeva."""
        path = self.cache / f"list_{tab}.json"
        if not path.exists() or time.time() - path.stat().st_mtime > ttl:
            out, seen, off = [], set(), 0
            while True:
                body = {"general": {"searchAfter": off, "sort": "pealkiriSort", "sortAscending": True},
                        "precise": {"status": "KEHTIVAD_KEHTETUTETA"}}
                res = self._post_json(f"otsing/tervik-tekst/{tab}", body).get("results") or []
                for x in res:
                    if x["groupId"] not in seen:
                        seen.add(x["groupId"])
                        out.append({k: x.get(k) for k in ("groupId", "id", "title", "abbreviation", "tekstiliik")})
                if len(res) < 30:
                    break
                off += 30
            path.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
        return json.loads(path.read_text(encoding="utf-8"))

    def redactions(self, group_id: int) -> list[RedactionInfo]:
        path = self.cache / f"redactions_{group_id}.json"
        if not path.exists() or time.time() - path.stat().st_mtime > self.redactions_ttl:
            path.write_bytes(self._get(f"akt/{group_id}/redaktsioonid", "application/json"))
        data = json.loads(path.read_text(encoding="utf-8"))
        today = datetime.now(TALLINN).date()
        out = []
        for x in data["redaktsioonid"]:
            vf = utc_to_tallinn_date(x.get("kehtivuseAlgus"))
            out.append(RedactionInfo(str(x["id"]), vf, str(x["id"]) == str(data.get("kehtivRedaktsioon")),
                                     bool(vf and vf > today)))
        return out

    def xml(self, global_id: str) -> tuple[bytes, Path]:
        path = self.cache / "xml" / f"{global_id}.xml"
        if path.exists() and path.stat().st_size > 0:
            return path.read_bytes(), path
        data = self._get(f"akt/{global_id}/xml", "application/octet-stream")
        if not data.lstrip().startswith(b"<?xml"):
            raise RuntimeError(f"{global_id}: vastus pole XML")
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".part")
        tmp.write_bytes(data)
        tmp.replace(path)
        return data, path
