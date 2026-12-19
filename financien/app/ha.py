"""Kleine laag naar Home Assistant via de Supervisor-API."""
from __future__ import annotations

import logging
import os
from pathlib import Path

import httpx

log = logging.getLogger("financien.ha")

SUPERVISOR = "http://supervisor"
CALLBACK_REL = "www/finance/callback.html"  # = /local/finance/callback.html


def _token() -> str | None:
    return os.environ.get("SUPERVISOR_TOKEN")


def available() -> bool:
    return bool(_token())


def _get(path: str):
    tok = _token()
    if not tok:
        return None
    try:
        r = httpx.get(f"{SUPERVISOR}{path}", headers={"Authorization": f"Bearer {tok}"}, timeout=10)
        r.raise_for_status()
        return r.json()
    except Exception as e:  # noqa: BLE001
        log.warning("Supervisor GET %s mislukt: %s", path, e)
        return None


def _post(path: str, body: dict):
    tok = _token()
    if not tok:
        return None
    try:
        r = httpx.post(f"{SUPERVISOR}{path}", json=body, headers={"Authorization": f"Bearer {tok}"}, timeout=10)
        r.raise_for_status()
        return r.json() if r.content else {}
    except Exception as e:  # noqa: BLE001
        log.warning("Supervisor POST %s mislukt: %s", path, e)
        return None


def addon_slug() -> str | None:
    info = _get("/addons/self/info")
    if info and isinstance(info.get("data"), dict):
        return info["data"].get("slug")
    return None


def external_url() -> str | None:
    cfg = _get("/core/api/config")
    if cfg:
        return (cfg.get("external_url") or cfg.get("internal_url") or "").rstrip("/") or None
    return None


def config_dir() -> Path | None:
    for p in (Path("/homeassistant"), Path("/config")):
        if (p / "configuration.yaml").exists():
            return p
    return None


def notify(title: str, message: str, notification_id: str = "financien") -> None:
    _post(
        "/core/api/services/persistent_notification/create",
        {"title": title, "message": message, "notification_id": notification_id},
    )


def dismiss(notification_id: str) -> None:
    _post("/core/api/services/persistent_notification/dismiss", {"notification_id": notification_id})


def set_state(entity_id: str, state, attributes: dict) -> None:
    _post(f"/core/api/states/{entity_id}", {"state": state, "attributes": attributes})


def install_callback_page(template: str) -> Path | None:
    """Zet de terugkeerpagina voor de bankkoppeling in <config>/www/finance/."""
    cfg = config_dir()
    if not cfg:
        return None
    slug = addon_slug() or ""
    html = template.replace("__ADDON_SLUG__", slug)
    target = cfg / CALLBACK_REL
    target.parent.mkdir(parents=True, exist_ok=True)
    if not target.exists() or target.read_text() != html:
        target.write_text(html)
        log.info("Terugkeerpagina geïnstalleerd: %s", target)
    return target
