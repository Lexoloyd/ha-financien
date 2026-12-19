"""Client voor de Enable Banking API (alleen lezen)."""
from __future__ import annotations

import secrets
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
import jwt

from . import db

API = "https://api.enablebanking.com"


class EBError(Exception):
    pass


def key_path() -> Path:
    return db.DATA_DIR / "enablebanking.pem"


def is_configured() -> bool:
    return bool(db.get_setting("eb_app_id")) and key_path().exists()


def _token() -> str:
    app_id = db.get_setting("eb_app_id").strip()
    if not app_id or not key_path().exists():
        raise EBError("Enable Banking is nog niet ingesteld (Application ID of sleutel ontbreekt).")
    iat = int(time.time())
    payload = {"iss": "enablebanking.com", "aud": "api.enablebanking.com", "iat": iat, "exp": iat + 3600}
    return jwt.encode(payload, key_path().read_bytes(), algorithm="RS256", headers={"kid": app_id})


class Client:
    def __init__(self, transport: httpx.BaseTransport | None = None):
        self._transport = transport

    def _req(self, method: str, path: str, **kw):
        headers = {"Authorization": f"Bearer {_token()}"}
        with httpx.Client(base_url=API, timeout=60, transport=self._transport) as c:
            r = c.request(method, path, headers=headers, **kw)
        if r.status_code >= 400:
            try:
                detail = r.json()
                msg = detail.get("message") or detail.get("detail") or r.text
            except Exception:
                msg = r.text
            raise EBError(f"Enable Banking {method} {path}: {r.status_code} {msg}")
        return r.json() if r.content else {}

    # --- Applicatie / banken -------------------------------------------------
    def application(self):
        return self._req("GET", "/application")

    def aspsps(self, country: str):
        return self._req("GET", "/aspsps", params={"country": country}).get("aspsps", [])

    def aspsp(self, name: str, country: str) -> dict | None:
        for a in self.aspsps(country):
            if a.get("name", "").lower() == name.lower():
                return a
        return None

    # --- Toestemming ---------------------------------------------------------
    def start_auth(self, aspsp_name: str, country: str, redirect_url: str, days: int | None = None) -> tuple[str, str]:
        """Start de bankkoppeling. Geeft (url, state)."""
        max_days = 180
        try:
            info = self.aspsp(aspsp_name, country)
            if info and info.get("maximum_consent_validity"):
                max_days = max(1, int(info["maximum_consent_validity"]) // 86400)
        except EBError:
            pass
        days = min(days or max_days, max_days)
        valid_until = (datetime.now(timezone.utc) + timedelta(days=days)).replace(microsecond=0)
        state = secrets.token_urlsafe(24)
        body = {
            "access": {"valid_until": valid_until.isoformat()},
            "aspsp": {"name": aspsp_name, "country": country},
            "state": state,
            "redirect_url": redirect_url,
            "psu_type": "personal",
        }
        res = self._req("POST", "/auth", json=body)
        return res["url"], state

    def create_session(self, code: str) -> dict:
        return self._req("POST", "/sessions", json={"code": code})

    def get_session(self, session_id: str) -> dict:
        return self._req("GET", f"/sessions/{session_id}")

    def delete_session(self, session_id: str) -> None:
        self._req("DELETE", f"/sessions/{session_id}")

    # --- Gegevens ------------------------------------------------------------
    def balances(self, account_uid: str) -> list[dict]:
        return self._req("GET", f"/accounts/{account_uid}/balances").get("balances", [])

    def transactions(self, account_uid: str, date_from: str) -> list[dict]:
        out: list[dict] = []
        params = {"date_from": date_from}
        for _ in range(50):
            res = self._req("GET", f"/accounts/{account_uid}/transactions", params=params)
            out.extend(res.get("transactions", []) or [])
            ck = res.get("continuation_key")
            if not ck:
                break
            params = {"date_from": date_from, "continuation_key": ck}
        return out


# --- Hulpfuncties om API-antwoorden te lezen ----------------------------------

BALANCE_PREFERENCE = ["ITAV", "CLAV", "XPCD", "ITBD", "CLBD", "OTHR"]


def pick_balance(balances: list[dict]) -> tuple[int | None, str | None]:
    if not balances:
        return None, None
    by_type = {b.get("balance_type"): b for b in balances}
    chosen = next((by_type[t] for t in BALANCE_PREFERENCE if t in by_type), balances[0])
    amt = chosen.get("balance_amount") or {}
    try:
        cents = round(float(amt.get("amount")) * 100)
    except (TypeError, ValueError):
        return None, None
    return cents, chosen.get("reference_date") or chosen.get("last_change_date_time")


def parse_transaction(t: dict) -> dict | None:
    status = (t.get("status") or "BOOK").upper()
    if status not in ("BOOK", "BOOKED"):
        return None
    amt = t.get("transaction_amount") or {}
    try:
        cents = round(abs(float(amt.get("amount"))) * 100)
    except (TypeError, ValueError):
        return None
    indicator = (t.get("credit_debit_indicator") or "").upper()
    raw_amount = str(amt.get("amount", ""))
    if indicator == "DBIT" or (not indicator and raw_amount.startswith("-")):
        cents = -cents
    if cents < 0:
        party, party_acc = t.get("creditor") or {}, t.get("creditor_account") or {}
    else:
        party, party_acc = t.get("debtor") or {}, t.get("debtor_account") or {}
    remittance = t.get("remittance_information") or []
    if isinstance(remittance, str):
        remittance = [remittance]
    desc_parts = [r for r in remittance if r]
    btc = (t.get("bank_transaction_code") or {}).get("description")
    if not desc_parts and btc:
        desc_parts.append(btc)
    if t.get("note"):
        desc_parts.append(t["note"])
    date = t.get("booking_date") or t.get("value_date") or t.get("transaction_date")
    if not date:
        return None
    ext = t.get("entry_reference") or t.get("transaction_id")
    if not ext:
        import hashlib

        ext = "h:" + hashlib.sha1(
            f"{date}|{cents}|{party.get('name','')}|{' '.join(desc_parts)}|{t.get('reference_number','')}".encode()
        ).hexdigest()[:20]
    return {
        "ext_id": str(ext),
        "booking_date": date[:10],
        "amount_cents": cents,
        "counterparty": (party.get("name") or "").strip(),
        "counterparty_iban": (party_acc.get("iban") or "").replace(" ", ""),
        "description": " ".join(desc_parts).strip(),
    }


def parse_session_accounts(session: dict) -> list[dict]:
    """POST /sessions geeft een lijst van rekeningobjecten (of uids)."""
    accs = []
    for a in session.get("accounts", []) or []:
        if isinstance(a, str):
            accs.append({"uid": a})
            continue
        acc_id = a.get("account_id") or {}
        accs.append(
            {
                "uid": a.get("uid"),
                "iban": (acc_id.get("iban") or "").replace(" ", ""),
                "name": a.get("name") or a.get("product") or a.get("details") or "",
                "currency": a.get("currency") or "EUR",
                "cash_account_type": a.get("cash_account_type") or "",
                "product": a.get("product") or "",
            }
        )
    return accs


def guess_role(acc: dict) -> str:
    t = (acc.get("cash_account_type") or "").upper()
    text = f"{acc.get('name','')} {acc.get('product','')}".upper()
    if t == "SVGS" or "SPAAR" in text or "EPARGNE" in text or "SAVINGS" in text:
        return "spaar"
    if t == "CARD" or "KREDIET" in text or "CREDIT" in text:
        return "krediet"
    return "persoonlijk"
