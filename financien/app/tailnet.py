"""Eigen adres op je Tailscale-netwerk, zodat je de app als icoon op je gsm kan zetten.

De add-on draait een eigen Tailscale-toestel (userspace, geen extra rechten nodig) en zet met
`tailscale serve` https://<naam>.<tailnet>.ts.net door naar deze app. Tailscale voegt bij elk
verzoek toe wie het is (Tailscale-User-Login); de app laat alleen die verzoeken binnen.
Logboeken worden niet naar Tailscale gestuurd (--no-logs-no-support).
"""
from __future__ import annotations

import json
import logging
import os
import shutil
import subprocess
import time
from pathlib import Path

from . import db

log = logging.getLogger("financien.tailnet")

PORT = 8099
SOCK = "/tmp/financien-tailscaled.sock"
_daemon: subprocess.Popen | None = None
_up: subprocess.Popen | None = None


def state_dir() -> Path:
    d = Path(os.environ.get("FINANCE_DATA", "/data")) / "tailscale"
    d.mkdir(parents=True, exist_ok=True)
    return d


def binaries() -> tuple[str | None, str | None]:
    return shutil.which("tailscale"), shutil.which("tailscaled")


def available() -> bool:
    return all(binaries())


def enabled() -> bool:
    return db.get_setting("tailscale_enabled", "0") == "1"


def _cli(*args: str, timeout: float = 15) -> subprocess.CompletedProcess:
    cli, _ = binaries()
    return subprocess.run([cli, f"--socket={SOCK}", *args], capture_output=True, text=True, timeout=timeout)


def daemon_running() -> bool:
    return _daemon is not None and _daemon.poll() is None


def start_daemon() -> bool:
    global _daemon
    if not available():
        return False
    if daemon_running():
        return True
    _, daemon = binaries()
    logf = open(state_dir() / "tailscaled.log", "w")  # noqa: SIM115 - blijft open zolang het proces leeft
    _daemon = subprocess.Popen(
        [daemon, "--tun=userspace-networking", f"--statedir={state_dir()}", f"--socket={SOCK}",
         "--no-logs-no-support", "--port=0"],
        stdout=logf, stderr=subprocess.STDOUT)
    for _ in range(50):
        if Path(SOCK).exists():
            try:
                if _cli("status", "--json", timeout=3).returncode in (0, 1):
                    return True
            except subprocess.TimeoutExpired:
                pass
        time.sleep(0.2)
    log.warning("tailscaled start niet")
    return False


def status() -> dict:
    """Vereenvoudigde status voor de instellingenpagina."""
    out = {"available": available(), "enabled": enabled(), "state": "Uit", "auth_url": "", "url": "",
           "serve_url": db.get_setting("tailscale_serve_url", ""), "users": db.get_setting("tailscale_users", ""),
           "last_user": db.get_setting("tailscale_last_user", ""),
           "hostname": db.get_setting("tailscale_hostname", "financien")}
    if not out["available"] or not daemon_running():
        return out
    try:
        r = _cli("status", "--json", timeout=5)
        d = json.loads(r.stdout or "{}")
    except Exception:  # noqa: BLE001
        return out
    out["state"] = d.get("BackendState") or "?"
    out["auth_url"] = d.get("AuthURL") or ""
    dns = ((d.get("Self") or {}).get("DNSName") or "").rstrip(".")
    if dns and out["state"] == "Running":
        out["url"] = f"https://{dns}/"
    return out


def connect(hostname: str = "financien") -> dict:
    """Start Tailscale en vraag een aanmeldlink aan (of maak meteen verbinding als de app al gekend is)."""
    global _up
    hostname = "".join(ch for ch in hostname.lower() if ch.isalnum() or ch == "-").strip("-") or "financien"
    db.set_setting("tailscale_hostname", hostname)
    db.set_setting("tailscale_enabled", "1")
    if not start_daemon():
        return status()
    if _up is None or _up.poll() is not None:
        cli, _ = binaries()
        _up = subprocess.Popen([cli, f"--socket={SOCK}", "up", f"--hostname={hostname}", "--accept-dns=false",
                                "--accept-routes=false", "--reset"],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(40):
        s = status()
        if s["auth_url"] or s["state"] == "Running":
            break
        time.sleep(0.25)
    return ensure_serve()


def ensure_serve() -> dict:
    """Zet https://<naam>.ts.net door naar de app, zodra het toestel aangemeld is."""
    s = status()
    if s["state"] != "Running":
        return s
    try:
        r = _cli("serve", "--bg", "--yes", f"http://127.0.0.1:{PORT}", timeout=20)
    except subprocess.TimeoutExpired as e:
        r = subprocess.CompletedProcess(e.cmd, 1, (e.stdout or b"").decode() if isinstance(e.stdout, bytes) else (e.stdout or ""), "")
    text = (r.stdout or "") + (r.stderr or "")
    enable = next((w for w in text.split() if w.startswith("https://login.tailscale.com/")), "")
    db.set_setting("tailscale_serve_url", enable)
    if r.returncode != 0 and not enable:
        log.warning("tailscale serve: %s", text.strip()[:300])
    s["serve_url"] = enable
    s["serve_ok"] = r.returncode == 0 and not enable
    return s


def disconnect() -> None:
    global _daemon
    db.set_setting("tailscale_enabled", "0")
    db.set_setting("tailscale_serve_url", "")
    if daemon_running():
        for args in (("serve", "reset"), ("logout",)):
            try:
                _cli(*args, timeout=15)
            except Exception:  # noqa: BLE001
                pass
        _daemon.terminate()
        try:
            _daemon.wait(5)
        except subprocess.TimeoutExpired:
            _daemon.kill()
    _daemon = None


def startup() -> None:
    """Bij het opstarten van de add-on: Tailscale weer starten als het aan stond."""
    if enabled() and start_daemon():
        for _ in range(60):
            if status()["state"] in ("Running", "NeedsLogin"):
                break
            time.sleep(0.5)
        ensure_serve()


# --- Toegang -------------------------------------------------------------------------

_seen: str | None = None


def allowed(login: str) -> bool:
    """Is deze Tailscale-gebruiker toegelaten? Leeg = iedereen op jouw tailnet."""
    global _seen
    if not login or not enabled():
        return False
    users = [u.strip().lower() for u in db.get_setting("tailscale_users", "").split(",") if u.strip()]
    ok = not users or login.lower() in users
    if ok and login != _seen:
        _seen = login
        db.set_setting("tailscale_last_user", login)
    return ok
