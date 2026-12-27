"""DEGIRO-portefeuille inladen uit de export "Portefeuille → Exporteren → CSV".

Elke upload wordt een momentopname (datum, totaal, posities). Zo ontstaat na een paar uploads
een verloop. De inleg volgt uit je bankoverschrijvingen met categorie Beleggen.
"""
from __future__ import annotations

import csv
import io
from datetime import date

from . import db

SCHEMA = """
CREATE TABLE IF NOT EXISTS invest_snapshots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT UNIQUE NOT NULL,
    total_cents INTEGER NOT NULL,
    cash_cents INTEGER DEFAULT 0,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS invest_positions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    snapshot_id INTEGER NOT NULL REFERENCES invest_snapshots(id) ON DELETE CASCADE,
    product TEXT NOT NULL,
    isin TEXT DEFAULT '',
    quantity REAL,
    price REAL,
    currency TEXT DEFAULT 'EUR',
    value_cents INTEGER NOT NULL
);
"""


def init() -> None:
    with db.tx() as c:
        c.executescript(SCHEMA)


def parse_num(s: str | None) -> float | None:
    """'1.234,56' / '1234.56' / '1,234.56' / '-12' -> float."""
    if s is None:
        return None
    t = str(s).strip().replace("\u00a0", "").replace(" ", "").replace("€", "")
    if not t:
        return None
    if "," in t and "." in t:
        if t.rfind(",") > t.rfind("."):
            t = t.replace(".", "").replace(",", ".")
        else:
            t = t.replace(",", "")
    elif "," in t:
        t = t.replace(",", ".")
    try:
        return float(t)
    except ValueError:
        return None


def _find(header: list[str], *keys: str) -> int | None:
    for i, h in enumerate(header):
        h = h.lower()
        if any(k in h for k in keys):
            return i
    return None


def parse_portfolio(data: bytes | str) -> dict:
    """Geeft {'positions': [...], 'cash_cents': int, 'total_cents': int}."""
    text = data.decode("utf-8-sig", errors="replace") if isinstance(data, bytes) else data
    sample = text[:2000]
    delim = ";" if sample.count(";") > sample.count(",") else ","
    rows = [r for r in csv.reader(io.StringIO(text), delimiter=delim) if any(c.strip() for c in r)]
    hi = next((i for i, r in enumerate(rows) if r and r[0].strip().lower() == "product"), None)
    if hi is None:
        raise ValueError("Dit lijkt geen portefeuille-export van DEGIRO (geen kolom Product).")
    header = rows[hi]
    i_isin = _find(header, "isin", "symbo")
    i_qty = _find(header, "aantal", "amount", "quantit", "anzahl")
    i_price = _find(header, "slotkoers", "closing", "clôture", "cloture", "schlusskurs")
    i_cur = _find(header, "lokale waarde", "local value", "valeur locale", "lokaler wert")
    i_eur = _find(header, "in eur", "en eur")
    positions, cash = [], 0
    for r in rows[hi + 1:]:
        if not r or not r[0].strip():
            continue
        product = r[0].strip()
        eur = parse_num(r[i_eur]) if i_eur is not None and i_eur < len(r) else None
        if eur is None:
            nums = [parse_num(x) for x in r[1:]]
            nums = [n for n in nums if n is not None]
            eur = nums[-1] if nums else None
        if eur is None:
            continue
        cents = round(eur * 100)
        isin = r[i_isin].strip() if i_isin is not None and i_isin < len(r) else ""
        if not isin and "CASH" in product.upper():
            cash += cents
            continue
        positions.append({
            "product": product,
            "isin": isin,
            "quantity": parse_num(r[i_qty]) if i_qty is not None and i_qty < len(r) else None,
            "price": parse_num(r[i_price]) if i_price is not None and i_price < len(r) else None,
            "currency": (r[i_cur].strip() if i_cur is not None and i_cur < len(r) else "") or "EUR",
            "value_cents": cents,
        })
    if not positions and not cash:
        raise ValueError("Geen posities gevonden in het bestand.")
    return {"positions": positions, "cash_cents": cash,
            "total_cents": cash + sum(p["value_cents"] for p in positions)}


def save_snapshot(parsed: dict, on: date | None = None) -> int:
    on = on or date.today()
    with db.tx() as c:
        c.execute("DELETE FROM invest_snapshots WHERE date = ?", (on.isoformat(),))
        sid = c.execute("INSERT INTO invest_snapshots(date, total_cents, cash_cents) VALUES (?,?,?)",
                        (on.isoformat(), parsed["total_cents"], parsed["cash_cents"])).lastrowid
        c.executemany(
            """INSERT INTO invest_positions(snapshot_id, product, isin, quantity, price, currency, value_cents)
               VALUES (?,?,?,?,?,?,?)""",
            [(sid, p["product"], p["isin"], p["quantity"], p["price"], p["currency"], p["value_cents"])
             for p in parsed["positions"]])
    return sid


def deposits_cents() -> int:
    """Netto ingelegd volgens je bankrekeningen: overschrijvingen met categorie Beleggen."""
    row = db.q1(
        """SELECT COALESCE(SUM(-t.amount_cents * COALESCE(a.share, 1)), 0) AS n
           FROM transactions t JOIN accounts a ON a.id = t.account_id
           JOIN categories c ON c.id = t.category_id
           WHERE c.grp = 'beleggen' AND a.role IN ('persoonlijk', 'gezamenlijk', 'spaar')""")
    return round(row["n"] or 0)


def latest() -> dict | None:
    snap = db.q1("SELECT * FROM invest_snapshots ORDER BY date DESC LIMIT 1")
    if not snap:
        return None
    positions = db.q("SELECT * FROM invest_positions WHERE snapshot_id = ? ORDER BY value_cents DESC", (snap["id"],))
    total = snap["total_cents"] or 0
    prev = db.q1("SELECT * FROM invest_snapshots WHERE date < ? ORDER BY date DESC LIMIT 1", (snap["date"],))
    deposits = deposits_cents()
    return {
        "date": snap["date"],
        "total": total,
        "cash": snap["cash_cents"] or 0,
        "positions": [{**dict(p), "pct": (100 * p["value_cents"] / total) if total else 0} for p in positions],
        "deposits": deposits,
        "gain": total - deposits if deposits > 0 else None,
        "prev": dict(prev) if prev else None,
        "since": (db.q1("SELECT MIN(booking_date) AS d FROM transactions")["d"] or snap["date"]),
    }


def history() -> list[dict]:
    return [{"date": r["date"], "cents": r["total_cents"]}
            for r in db.q("SELECT date, total_cents FROM invest_snapshots ORDER BY date")]


def total_cents() -> int:
    snap = db.q1("SELECT total_cents FROM invest_snapshots ORDER BY date DESC LIMIT 1")
    return snap["total_cents"] if snap else 0
