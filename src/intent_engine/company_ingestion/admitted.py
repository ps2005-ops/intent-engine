"""Controlled entity admission: what a resolved identity may teach the product.

A company found by open-world discovery (`discover.py`) and CHOSEN by a
customer is a candidate for the persistent registry -- so that the next
customer who types the name finds it in the type-ahead instead of waiting for
four public sources again. That is the legitimate way the registry grows:
from verified resolutions, never from hand-extending a prospect list.

ADMISSION STATES
----------------
* VERIFIED     -- two or more independent sources agree on a key one of them
                  stated (a website its own homepage names, a CIK, a Wikidata
                  item that carries that website), AND the identity is
                  anchored by the company's own site or a regulator. Served by
                  the type-ahead.
* PROVISIONAL  -- one source, but an anchoring one (the homepage names the
                  company; or a CIK alone). Kept with provenance for audit and
                  for later corroboration; NOT served as a verified fact.
* REFUSED      -- nothing anchors it (a domain that answered 403). Recorded
                  as a refusal, never as an entity.
* CONFLICTING  -- a new resolution states a key that contradicts an existing
                  entry (same website, another CIK; same CIK, another
                  website). Both are withdrawn from the type-ahead until a
                  person resolves it.

Every change is an appended event (who/when/why/evidence); the current state
is a fold over the log, so nothing is overwritten and every entry can be
audited back to the sources that admitted it.

Storage follows research memory: `ADMITTED_ENTITIES_PATH`, else
`$ACQUISITION_MEMORY_DIR/admitted_entities.jsonl`; with neither set,
admission is OFF and says so (`NOT_PERSISTED`), never silently pretends.
"""
from __future__ import annotations

import dataclasses
import datetime as _dt
import json
import os
import pathlib
import threading
from typing import Dict, List, Optional, Tuple

CONTRACT = "admitted_entity.v1"
VERIFIED, PROVISIONAL, REFUSED, CONFLICTING = (
    "VERIFIED", "PROVISIONAL", "REFUSED", "CONFLICTING")
NOT_PERSISTED = "NOT_PERSISTED"
#: an identity is re-checked after this long; past it, it is not served
REVALIDATE_AFTER_DAYS = 180

_LOCK = threading.Lock()


def store_path() -> Optional[pathlib.Path]:
    explicit = os.environ.get("ADMITTED_ENTITIES_PATH", "").strip()
    if explicit:
        return pathlib.Path(explicit)
    root = os.environ.get("ACQUISITION_MEMORY_DIR", "").strip()
    return pathlib.Path(root) / "admitted_entities.jsonl" if root else None


def assess(c) -> Tuple[str, List[str]]:
    """The admission state this candidate's evidence supports, and why."""
    reasons = []
    anchored = bool(getattr(c, "domain_verified", False) or c.cik)
    if c.domain_verified:
        reasons.append(f"its own homepage names it ({c.domain})")
    if c.cik:
        reasons.append(f"SEC CIK {c.cik}")
    if c.wikidata:
        reasons.append(f"Wikidata {c.wikidata}")
    if getattr(c, "joined_by", ""):
        reasons.append(c.joined_by)
    sources = set(c.sources)
    if not anchored:
        return REFUSED, reasons + ["nothing anchors the identity"]
    if len(sources) >= 2:
        return VERIFIED, reasons
    return PROVISIONAL, reasons + ["one source only"]


def _keys(row: dict) -> Dict[str, str]:
    return {k: row[k] for k in ("domain", "cik", "wikidata") if row.get(k)}


def _read(path: pathlib.Path) -> List[dict]:
    try:
        return [json.loads(line) for line in
                path.read_text().splitlines() if line.strip()]
    except FileNotFoundError:
        return []


def entries(path: Optional[pathlib.Path] = None) -> Dict[str, dict]:
    """Current state per entity, folded from the event log."""
    path = path or store_path()
    if path is None:
        return {}
    state: Dict[str, dict] = {}
    for ev in _read(path):
        eid = ev.get("entity_key")
        if not eid:
            continue
        cur = state.setdefault(eid, {})
        if ev.get("event") == "CONFLICT":
            cur["state"] = CONFLICTING
            cur.setdefault("conflicts", []).append(ev.get("detail"))
            continue
        merged = dict(cur)
        merged.update({k: v for k, v in ev.items()
                       if k not in ("event",) and v not in (None, "", [])})
        # a later, weaker event never downgrades a verified identity
        if cur.get("state") == VERIFIED and ev.get("state") == PROVISIONAL:
            merged["state"] = VERIFIED
        if cur.get("state") == CONFLICTING:
            merged["state"] = CONFLICTING
        state[eid] = merged
    return state


def _append(path: pathlib.Path, event: dict):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(event, sort_keys=True) + "\n")


def admit(c, *, typed: str, run_id: str = "", now: Optional[str] = None,
          path: Optional[pathlib.Path] = None) -> dict:
    """Record what a chosen candidate's evidence supports. Never raises."""
    path = path or store_path()
    state, reasons = assess(c)
    if path is None:
        return {"state": NOT_PERSISTED, "assessed": state,
                "reasons": reasons}
    now = now or _dt.datetime.now(_dt.timezone.utc).isoformat(
        timespec="seconds")
    row = {"contract": CONTRACT, "event": "RESOLVED", "state": state,
           "typed": typed, "name": c.name, "legal_name": c.legal_name or c.name,
           "domain": c.domain, "cik": c.cik, "wikidata": c.wikidata,
           "country": c.country, "status": c.status,
           "status_detail": c.status_detail, "ticker": c.ticker,
           "former_names": list(c.former_names),
           "sources": sorted(set(c.sources)), "evidence": list(c.evidence),
           "reasons": reasons, "at": now, "run_id": run_id,
           "revalidate_after": (_dt.datetime.fromisoformat(now) +
                                _dt.timedelta(days=REVALIDATE_AFTER_DAYS)
                                ).isoformat(timespec="seconds")}
    if state == REFUSED:
        row["entity_key"] = f"refused:{c.domain or c.name}"
        with _LOCK:
            _append(path, row)
        return {"state": REFUSED, "reasons": reasons}
    with _LOCK:
        current = entries(path)
        mine = _keys(row)
        home, conflict = None, None
        for eid, ent in current.items():
            theirs = _keys(ent)
            shared = [k for k in mine if theirs.get(k) == mine[k]]
            if not shared:
                continue
            clash = [k for k in mine if k in theirs and theirs[k] != mine[k]]
            if clash:
                conflict = (eid, clash)
                break
            home = eid
            break
        if conflict:
            eid, clash = conflict
            detail = {"keys": clash, "existing": _keys(current[eid]),
                      "new": mine, "typed": typed, "at": now}
            _append(path, {"contract": CONTRACT, "event": "CONFLICT",
                           "entity_key": eid, "detail": detail, "at": now})
            row["entity_key"] = f"conflict:{'|'.join(f'{k}={v}' for k, v in mine.items())}"
            _append(path, row)
            _append(path, {"contract": CONTRACT, "event": "CONFLICT",
                           "entity_key": row["entity_key"], "detail": detail,
                           "at": now})
            return {"state": CONFLICTING, "reasons": reasons,
                    "conflict": detail}
        row["entity_key"] = home or next(
            f"{k}:{v}" for k, v in (("cik", c.cik), ("domain", c.domain),
                                    ("wikidata", c.wikidata)) if v)
        _append(path, row)
    return {"state": entries(path)[row["entity_key"]]["state"],
            "entity_key": row["entity_key"], "reasons": reasons}


def servable(now: Optional[str] = None,
             path: Optional[pathlib.Path] = None) -> List[dict]:
    """VERIFIED entities inside their revalidation window -- the only ones the
    type-ahead may offer as known companies."""
    now = now or _dt.datetime.now(_dt.timezone.utc).isoformat(
        timespec="seconds")
    return [e for e in entries(path).values()
            if e.get("state") == VERIFIED
            and str(e.get("revalidate_after") or "") > now]


def suggestions(typed: str, path: Optional[pathlib.Path] = None):
    """Type-ahead rows for admitted companies matching `typed`."""
    from intent_engine.company_ingestion import suggest as SG
    out = []
    for e in servable(path=path):
        names = [e.get("name"), e.get("legal_name")] + list(
            e.get("former_names") or [])
        ranks = [SG._match(typed, n) for n in names if n]
        ranks = [r for r in ranks if r is not None]
        if not ranks:
            continue
        out.append(SG.Suggestion(
            legal_name=e.get("legal_name") or e.get("name"),
            common_name=e.get("name") or "", ticker=e.get("ticker") or "",
            country=e.get("country") or "", domain=e.get("domain") or "",
            cik=e.get("cik") or "", source=SG.ADMITTED, match=min(ranks),
            status=e.get("status_detail") or "",
            status_state=e.get("status") or ""))
    return out
