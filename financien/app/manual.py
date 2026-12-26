"""Rekeningen zonder bankkoppeling (bv. een spaarrekening die de bank niet via PSD2 deelt).

Je geeft één keer het saldo op. Daarna volgt het saldo uit de overschrijvingen van en naar die
rekening die op je gekoppelde rekeningen staan: elke overschrijving wordt gespiegeld als transactie
op de handmatige rekening. Het opgegeven saldo geldt tot en met de dag waarop je het invulde;
overschrijvingen met een latere boekdatum komen erbij. Rente of andere bewegingen die alleen op de
spaarrekening zelf gebeuren, zie je niet: die zet je recht met "Saldo corrigeren".
"""
from __future__ import annotations

import secrets
from datetime import date

from . import categorize, db

MIRROR_PREFIX = "spiegel-"


def _iban(s: str | None) -> str:
    return categorize.norm_iban(s or "")


def manual_accounts():
    return db.q("SELECT * FROM accounts WHERE manual = 1 AND iban IS NOT NULL AND iban != ''")


def create(name: str, iban: str, balance_cents: int, role: str = "spaar", on: date | None = None) -> int:
    iban = _iban(iban)
    if not iban:
        raise ValueError("Vul het rekeningnummer in.")
    if db.q1("SELECT id FROM accounts WHERE REPLACE(UPPER(iban), ' ', '') = ?", (iban,)):
        raise ValueError("Die rekening bestaat al.")
    on = on or date.today()
    with db.tx() as c:
        cur = c.execute(
            """INSERT INTO accounts(uid, iban, name, display_name, role, share, balance_cents, balance_date,
                                    manual, anchor_cents, anchor_date)
               VALUES (?,?,?,?,?,1.0,?,?,1,?,?)""",
            (f"manueel-{secrets.token_hex(6)}", iban, name, name, role, balance_cents, on.isoformat(),
             balance_cents, on.isoformat()),
        )
        acc_id = cur.lastrowid
    # Overschrijvingen naar deze rekening krijgen nu de juiste categorie (bv. Sparen)
    with db.tx() as c:
        c.execute(
            """UPDATE transactions SET category_id = NULL
               WHERE category_manual = 0 AND REPLACE(UPPER(counterparty_iban), ' ', '') = ?""",
            (iban,),
        )
    categorize.apply_all()
    refresh()
    return acc_id


def set_balance(acc_id: int, balance_cents: int, on: date | None = None) -> None:
    on = on or date.today()
    with db.tx() as c:
        c.execute("UPDATE accounts SET anchor_cents = ?, anchor_date = ? WHERE id = ? AND manual = 1",
                  (balance_cents, on.isoformat(), acc_id))
    refresh()


def refresh() -> int:
    """Spiegel nieuwe overschrijvingen en reken de saldi opnieuw uit. Geeft het aantal nieuwe spiegelingen."""
    accounts = manual_accounts()
    if not accounts:
        return 0
    internal = db.category_by_name("Interne overschrijving")
    internal_id = internal["id"] if internal else None
    added = 0
    with db.tx() as c:
        for m in accounts:
            iban = _iban(m["iban"])
            rows = c.execute(
                """SELECT t.*, a.display_name AS acc_name, a.iban AS acc_iban FROM transactions t
                   JOIN accounts a ON a.id = t.account_id
                   WHERE a.id != ? AND COALESCE(a.manual, 0) = 0
                     AND REPLACE(UPPER(t.counterparty_iban), ' ', '') = ?""",
                (m["id"], iban),
            ).fetchall()
            for t in rows:
                cur = c.execute(
                    """INSERT OR IGNORE INTO transactions(account_id, ext_id, booking_date, amount_cents, counterparty,
                                                          counterparty_iban, description, category_id)
                       VALUES (?,?,?,?,?,?,?,?)""",
                    (m["id"], f"{MIRROR_PREFIX}{t['id']}", t["booking_date"], -t["amount_cents"],
                     t["acc_name"] or "Eigen rekening", t["acc_iban"] or "", t["description"] or "", internal_id),
                )
                added += cur.rowcount
            # Spiegelingen waarvan de originele transactie niet meer bestaat, verdwijnen ook
            c.execute(
                f"""DELETE FROM transactions WHERE account_id = ? AND ext_id LIKE '{MIRROR_PREFIX}%'
                    AND CAST(SUBSTR(ext_id, {len(MIRROR_PREFIX) + 1}) AS INTEGER) NOT IN (SELECT id FROM transactions)""",
                (m["id"],),
            )
            after = c.execute(
                "SELECT COALESCE(SUM(amount_cents), 0) FROM transactions WHERE account_id = ? AND booking_date > ?",
                (m["id"], m["anchor_date"] or "9999-12-31"),
            ).fetchone()[0]
            c.execute("UPDATE accounts SET balance_cents = ?, balance_date = ? WHERE id = ?",
                      ((m["anchor_cents"] or 0) + after, date.today().isoformat(), m["id"]))
    return added


def iban_suggestions(limit: int = 5) -> list[dict]:
    """Rekeningnummers waar je vaak geld naartoe stuurt en die niet van een gekoppelde rekening zijn."""
    own = {_iban(r["iban"]) for r in db.q("SELECT iban FROM accounts WHERE iban IS NOT NULL")}
    partner = _iban(db.get_setting("partner_iban"))
    rows = db.q(
        """SELECT REPLACE(UPPER(t.counterparty_iban), ' ', '') AS iban, COUNT(*) AS n,
                  MAX(t.counterparty) AS name, MAX(t.booking_date) AS last
           FROM transactions t JOIN accounts a ON a.id = t.account_id
           WHERE a.role = 'persoonlijk' AND COALESCE(a.manual, 0) = 0
             AND t.counterparty_iban IS NOT NULL AND t.counterparty_iban != ''
           GROUP BY 1 HAVING n >= 2 ORDER BY n DESC LIMIT 40"""
    )
    out = [dict(r) for r in rows if r["iban"] not in own and r["iban"] != partner]
    return out[:limit]
