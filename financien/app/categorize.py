"""Automatisch categoriseren op basis van regels en eigen rekeningen."""
from __future__ import annotations

import re

from . import db


def norm_iban(iban: str | None) -> str:
    return re.sub(r"\s+", "", (iban or "")).upper()


def _haystack(tx) -> str:
    return f" {(tx['counterparty'] or '')} {(tx['description'] or '')} ".upper()


def _own_accounts() -> dict[str, dict]:
    return {
        norm_iban(r["iban"]): dict(r)
        for r in db.q("SELECT id, iban, role FROM accounts WHERE iban IS NOT NULL AND iban != ''")
    }


COST_GROUPS = ("vast", "variabel")
REFUND_CATEGORY = "Terugbetalingen"
INCOME_GROUPS = ("inkomen",)


def fits(grp: str | None, amount_cents: int) -> bool:
    """Kosten alleen voor uitgaven, inkomsten alleen voor ontvangsten. Sparen, beleggen en
    overschrijvingen kunnen beide kanten op."""
    if grp is None or not amount_cents:
        return True
    if amount_cents < 0:
        return grp not in INCOME_GROUPS
    return grp not in COST_GROUPS


def sign_for(grp: str | None, fallback: str = "alle") -> str:
    if grp in COST_GROUPS:
        return "uit"
    if grp in INCOME_GROUPS:
        return "in"
    return fallback


def _cat_id(name: str) -> int | None:
    row = db.category_by_name(name)
    return row["id"] if row else None


def internal_category(tx, own: dict[str, dict], account_role: str) -> int | None:
    """Overschrijvingen tussen eigen rekeningen of met de partner."""
    cp = norm_iban(tx["counterparty_iban"])
    if not cp:
        return None
    partner_iban = norm_iban(db.get_setting("partner_iban"))
    if cp in own:
        other = own[cp]["role"]
        if account_role in ("persoonlijk", "krediet"):
            if other == "gezamenlijk":
                return _cat_id("Bijdrage gezamenlijke rekening")
            if other == "spaar":
                return _cat_id("Sparen")
            if other == "kids":
                return _cat_id("Sparen kids")
        return _cat_id("Interne overschrijving")
    if partner_iban and cp == partner_iban:
        if account_role == "gezamenlijk":
            return _cat_id("Interne overschrijving")
        return _cat_id("Afrekening partner")
    return None


def match_rule(tx, rules=None) -> int | None:
    if rules is None:
        rules = load_rules()
    hay = _haystack(tx)
    cp_iban = norm_iban(tx["counterparty_iban"])
    amount = tx["amount_cents"]
    refund = False
    for r in rules:
        if r["field"] == "iban":
            hit = bool(cp_iban) and cp_iban == norm_iban(r["pattern"])
        else:
            pat = r["pattern"].upper()
            hit = bool(pat) and pat in hay
        if not hit:
            continue
        # Geld terug van een winkel waar je normaal betaalt: een terugbetaling
        if amount > 0 and r["grp"] in COST_GROUPS:
            refund = True
            continue
        if r["sign"] == "in" and amount < 0:
            continue
        if r["sign"] == "uit" and amount > 0:
            continue
        if not fits(r["grp"], amount):
            continue
        return r["category_id"]
    return _cat_id(REFUND_CATEGORY) if refund else None


def load_rules():
    # Eigen regels (hogere prioriteit) eerst, daarna de ingebouwde. IBAN-regels voor tekstregels.
    return db.q(
        """SELECT r.*, c.grp FROM rules r JOIN categories c ON c.id = r.category_id
           ORDER BY r.priority DESC, CASE r.field WHEN 'iban' THEN 0 ELSE 1 END, r.id DESC"""
    )


def clear_mismatches() -> int:
    """Haal kost-categorieën van ontvangsten en inkomsten-categorieën van uitgaven weg (ook manuele)."""
    with db.tx() as c:
        n = c.execute(
            f"""UPDATE transactions SET category_id = NULL, category_manual = 0
                WHERE category_id IN (SELECT id FROM categories WHERE grp IN ({','.join('?' * len(COST_GROUPS))}))
                  AND amount_cents > 0""", COST_GROUPS).rowcount
        n += c.execute(
            f"""UPDATE transactions SET category_id = NULL, category_manual = 0
                WHERE category_id IN (SELECT id FROM categories WHERE grp IN ({','.join('?' * len(INCOME_GROUPS))}))
                  AND amount_cents < 0""", INCOME_GROUPS).rowcount
        c.execute(
            f"""UPDATE tx_splits SET category_id = NULL WHERE id IN (
                  SELECT s.id FROM tx_splits s JOIN transactions t ON t.id = s.transaction_id
                  JOIN categories c ON c.id = s.category_id
                  WHERE (t.amount_cents > 0 AND c.grp IN ({','.join('?' * len(COST_GROUPS))}))
                     OR (t.amount_cents < 0 AND c.grp IN ({','.join('?' * len(INCOME_GROUPS))})))""",
            (*COST_GROUPS, *INCOME_GROUPS))
    return n


def categorize_tx(tx, account_role: str, own=None, rules=None) -> int | None:
    if own is None:
        own = _own_accounts()
    cid = internal_category(tx, own, account_role)
    if cid:
        return cid
    return match_rule(tx, rules)


def apply_all(only_uncategorized: bool = True) -> int:
    """Categoriseer transacties die niet manueel ingesteld zijn. Geeft het aantal wijzigingen."""
    own = _own_accounts()
    rules = load_rules()
    where = "t.category_manual = 0"
    if only_uncategorized:
        where += " AND t.category_id IS NULL"
    rows = db.q(
        f"SELECT t.*, a.role AS account_role FROM transactions t JOIN accounts a ON a.id = t.account_id WHERE {where}"
    )
    changed = 0
    with db.tx() as c:
        for t in rows:
            cid = categorize_tx(t, t["account_role"], own, rules)
            if cid != t["category_id"]:
                c.execute("UPDATE transactions SET category_id = ? WHERE id = ?", (cid, t["id"]))
                changed += 1
    return changed


def rule_suggestion(tx) -> tuple[str, str]:
    """Voorstel voor een nieuwe regel op basis van een transactie: (veld, patroon)."""
    name = (tx["counterparty"] or "").strip()
    if name:
        # Verwijder kaartnummers/datums/referenties aan het einde
        name = re.sub(r"\s+\d[\d/\-:. ]*$", "", name).strip()
        return "tekst", name.upper()[:40]
    if tx["counterparty_iban"]:
        return "iban", norm_iban(tx["counterparty_iban"])
    words = re.findall(r"[A-Za-z][A-Za-z&'.]{2,}", tx["description"] or "")
    return "tekst", " ".join(words[:2]).upper()
