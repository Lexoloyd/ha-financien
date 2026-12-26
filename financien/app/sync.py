"""Bankkoppeling afronden, rekeningen en transacties ophalen, planning."""
from __future__ import annotations

import logging
import threading
import time
from datetime import date, datetime, timedelta, timezone

from . import categorize, db, eb, ha

log = logging.getLogger("financien.sync")
_sync_lock = threading.Lock()


def default_redirect_url() -> str:
    base = ha.external_url()
    return f"{base}/local/finance/callback.html" if base else ""


def redirect_url() -> str:
    return db.get_setting("eb_redirect_url") or default_redirect_url()


def start_connect(client: eb.Client | None = None) -> str:
    client = client or eb.Client()
    name = db.get_setting("eb_aspsp_name", "BNP Paribas Fortis")
    country = db.get_setting("eb_aspsp_country", "BE")
    url = redirect_url()
    if not url:
        raise eb.EBError("Geen terugkeer-URL ingesteld. Vul ze in bij Instellingen → Bank.")
    auth_url, state = client.start_auth(name, country, url)
    with db.tx() as c:
        c.execute("DELETE FROM pending_auth WHERE created_at < datetime('now', '-1 day')")
        c.execute(
            "INSERT INTO pending_auth(state, aspsp_name, aspsp_country) VALUES (?,?,?)", (state, name, country)
        )
    return auth_url


def extract_code(text: str) -> tuple[str | None, str | None]:
    """Aanvaardt een volledige terugkeer-URL of enkel de code."""
    from urllib.parse import parse_qs, urlparse

    text = (text or "").strip()
    if not text:
        return None, None
    if "code=" in text:
        qs = parse_qs(urlparse(text).query or text.split("?", 1)[-1])
        code = (qs.get("code") or [None])[0]
        state = (qs.get("state") or [None])[0]
        return code, state
    return text, None


def finish_connect(code: str, state: str | None, client: eb.Client | None = None) -> int:
    """Wissel de code in voor een sessie en registreer de rekeningen. Geeft het aantal rekeningen."""
    client = client or eb.Client()
    if state:
        pending = db.q1("SELECT * FROM pending_auth WHERE state = ?", (state,))
        if not pending:
            raise eb.EBError("Onbekende of verlopen koppelpoging. Start de koppeling opnieuw.")
    session = client.create_session(code)
    sid = session["session_id"]
    access = session.get("access") or {}
    aspsp = session.get("aspsp") or {}
    accounts = eb.parse_session_accounts(session)
    with db.tx() as c:
        if state:
            c.execute("DELETE FROM pending_auth WHERE state = ?", (state,))
        c.execute(
            "INSERT OR REPLACE INTO bank_sessions(session_id, aspsp_name, aspsp_country, valid_until, active) VALUES (?,?,?,?,1)",
            (sid, aspsp.get("name"), aspsp.get("country"), access.get("valid_until")),
        )
        for a in accounts:
            existing = None
            if a.get("iban"):
                existing = c.execute("SELECT id FROM accounts WHERE iban = ?", (a["iban"],)).fetchone()
            if not existing:
                existing = c.execute("SELECT id FROM accounts WHERE uid = ?", (a["uid"],)).fetchone()
            if existing:
                # Nieuwe toestemming: zelfde rekening, nieuwe uid
                c.execute(
                    "UPDATE accounts SET uid = ?, session_id = ?, last_error = NULL WHERE id = ?",
                    (a["uid"], sid, existing["id"]),
                )
            else:
                role = eb.guess_role(a)
                c.execute(
                    """INSERT INTO accounts(uid, session_id, iban, bank_name, name, display_name, role, share, currency)
                       VALUES (?,?,?,?,?,?,?,?,?)""",
                    (a["uid"], sid, a.get("iban"), aspsp.get("name"), a.get("name"),
                     a.get("name") or a.get("iban"), role, 1.0, a.get("currency", "EUR")),
                )
        # Oudere sessies van dezelfde bank zijn vervangen
        c.execute(
            "UPDATE bank_sessions SET active = 0 WHERE session_id != ? AND aspsp_name = ?",
            (sid, aspsp.get("name")),
        )
    ha.dismiss("financien_consent")
    return len(accounts)


def _log(ok: bool, msg: str) -> None:
    with db.tx() as c:
        c.execute("INSERT INTO sync_log(ok, message) VALUES (?, ?)", (1 if ok else 0, msg[:500]))
        c.execute("DELETE FROM sync_log WHERE id NOT IN (SELECT id FROM sync_log ORDER BY id DESC LIMIT 200)")


def store_transactions(account_id: int, items: list[dict]) -> int:
    new = 0
    with db.tx() as c:
        for raw in items:
            t = eb.parse_transaction(raw)
            if not t:
                continue
            cur = c.execute(
                """INSERT OR IGNORE INTO transactions(account_id, ext_id, booking_date, amount_cents,
                   counterparty, counterparty_iban, description) VALUES (?,?,?,?,?,?,?)""",
                (account_id, t["ext_id"], t["booking_date"], t["amount_cents"],
                 t["counterparty"], t["counterparty_iban"], t["description"]),
            )
            new += cur.rowcount
    return new


def sync_all(client: eb.Client | None = None) -> str:
    if not eb.is_configured():
        return "Enable Banking is nog niet ingesteld."
    if not _sync_lock.acquire(blocking=False):
        return "Er loopt al een synchronisatie."
    try:
        client = client or eb.Client()
        accounts = db.q(
            """SELECT a.* FROM accounts a JOIN bank_sessions s ON s.session_id = a.session_id
               WHERE s.active = 1 AND a.hidden = 0"""
        )
        total_new, errors = 0, []
        for a in accounts:
            try:
                bal, bal_date = eb.pick_balance(client.balances(a["uid"]))
                last = db.q1("SELECT MAX(booking_date) AS d FROM transactions WHERE account_id = ?", (a["id"],))["d"]
                if last:
                    date_from = (date.fromisoformat(last) - timedelta(days=10)).isoformat()
                else:
                    date_from = (date.today() - timedelta(days=730)).isoformat()
                try:
                    items = client.transactions(a["uid"], date_from)
                except eb.EBError:
                    if last:
                        raise
                    # Sommige banken geven buiten het toestemmingsmoment maar 90 dagen historiek
                    items = client.transactions(a["uid"], (date.today() - timedelta(days=89)).isoformat())
                total_new += store_transactions(a["id"], items)
                with db.tx() as c:
                    c.execute(
                        "UPDATE accounts SET balance_cents = COALESCE(?, balance_cents), balance_date = ?, last_sync = ?, last_error = NULL WHERE id = ?",
                        (bal, bal_date or date.today().isoformat(), datetime.now().isoformat(timespec="seconds"), a["id"]),
                    )
            except Exception as e:  # noqa: BLE001
                log.exception("Sync van rekening %s mislukt", a["id"])
                errors.append(f"{a['display_name']}: {e}")
                with db.tx() as c:
                    c.execute("UPDATE accounts SET last_error = ? WHERE id = ?", (str(e)[:300], a["id"]))
        categorize.apply_all()
        try:
            from . import manual

            manual.refresh()
        except Exception:  # noqa: BLE001
            log.exception("Handmatige rekeningen bijwerken mislukt")
        check_payday()
        msg = f"{len(accounts)} rekening(en) bijgewerkt, {total_new} nieuwe transactie(s)."
        if errors:
            msg += " Fouten: " + "; ".join(errors)
            ha.notify("Financiën: synchronisatie mislukt", "\n".join(errors), "financien_sync")
        else:
            ha.dismiss("financien_sync")
        _log(not errors, msg)
        db.set_setting("last_sync", datetime.now().isoformat(timespec="seconds"))
        check_consent()
        try:
            from . import sensors

            sensors.publish()
        except Exception:  # noqa: BLE001
            log.exception("Sensoren publiceren mislukt")
        return msg
    finally:
        _sync_lock.release()


def consent_info() -> dict | None:
    row = db.q1("SELECT * FROM bank_sessions WHERE active = 1 ORDER BY valid_until DESC LIMIT 1")
    if not row or not row["valid_until"]:
        return None
    try:
        vu = datetime.fromisoformat(row["valid_until"].replace("Z", "+00:00"))
    except ValueError:
        return None
    days = (vu - datetime.now(timezone.utc)).days
    return {"valid_until": vu.date().isoformat(), "days_left": days, "bank": row["aspsp_name"]}


def check_consent() -> None:
    info = consent_info()
    if info and info["days_left"] <= 14:
        ha.notify(
            "Financiën: bankkoppeling vernieuwen",
            f"Je toestemming bij {info['bank']} verloopt op {info['valid_until']} "
            f"(nog {max(info['days_left'], 0)} dagen). Open Financiën → Instellingen → Bank om te vernieuwen.",
            "financien_consent",
        )


def check_payday() -> bool:
    """Meld één keer per periode dat het loon binnen is (>= 80% van het geplande loon)."""
    from . import budget

    p = budget.period_for()
    planned = db.get_int("plan_salary_cents")
    if planned <= 0 or db.get_setting("payday_notified") == p.key():
        return False
    income = sum(ln["amount"] for ln in budget.lines(p.start, p.end)
                 if ln["grp"] == "inkomen" and ln["role"] in budget.OWN_ROLES)
    if income < planned * 0.8:
        return False
    db.set_setting("payday_notified", p.key())
    ha.notify(
        "💼 Je loon is binnen",
        f"Er kwam {budget.euro(income)} binnen. Open Financiën → Potjes → Loondag om te verdelen.",
        "financien_loondag",
    )
    return True


def scheduler_loop(stop: threading.Event) -> None:
    """Synchroniseer op de ingestelde uren (standaard 7u en 19u). PSD2 laat max. 4x/dag toe."""
    done: set[str] = set()
    while not stop.wait(60):
        try:
            hours = {int(h) for h in db.get_setting("sync_hours", "7,19").split(",") if h.strip().isdigit()}
            now = datetime.now()
            key = f"{now.date()}-{now.hour}"
            if now.hour in hours and key not in done:
                done.add(key)
                log.info("Geplande synchronisatie: %s", sync_all())
            if len(done) > 50:
                done = {k for k in done if k.startswith(str(now.date()))}
        except Exception:  # noqa: BLE001
            log.exception("Fout in planner")
            time.sleep(60)
