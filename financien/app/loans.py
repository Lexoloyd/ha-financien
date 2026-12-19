"""Aflossingstabel inlezen (BNP Paribas Fortis 'Woonkrediet - aflossingstabel' PDF of CSV)."""
from __future__ import annotations

import csv
import io
import re

from . import db

ROW = re.compile(
    r"^\s*(\d{1,3})\s+(\d{2})/(\d{2})/(\d{4})\s+([\d.]+,\d{2})\s+([\d.]+,\d{2})\s+([\d.]+,\d{2})\s+([\d.]+,\d{2})\s*$"
)
REF = re.compile(r"VOORSCHOT\s*:\s*([\d\-]+)")


def _cents(s: str) -> int:
    return round(float(s.replace(".", "").replace(",", ".")) * 100)


def parse_text(text: str) -> tuple[str | None, list[dict]]:
    text = text.replace("\xa0", " ")
    ref = REF.search(text)
    rows = []
    for line in text.splitlines():
        m = ROW.match(line)
        if not m:
            continue
        nr, d, mth, y, bal, cap, rent, _tot = m.groups()
        rows.append({
            "nr": int(nr), "due_date": f"{y}-{mth}-{d}",
            "balance_cents": _cents(bal), "capital_cents": _cents(cap), "interest_cents": _cents(rent),
        })
    # Dubbels (pagina-overgangen) verwijderen
    seen, uniq = set(), []
    for r in rows:
        if r["nr"] not in seen:
            seen.add(r["nr"])
            uniq.append(r)
    return (ref.group(1) if ref else None), uniq


def parse_pdf(data: bytes) -> tuple[str | None, list[dict]]:
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(data))
    text = "\n".join((p.extract_text() or "") for p in reader.pages)
    return parse_text(text)


def parse_csv(data: bytes) -> list[dict]:
    """CSV met kolommen nr;datum;saldo;kapitaal;rente (datum dd/mm/jjjj of jjjj-mm-dd)."""
    text = data.decode("utf-8-sig", errors="replace")
    dialect = csv.Sniffer().sniff(text[:2000], delimiters=";,\t")
    rows = []
    for rec in csv.reader(io.StringIO(text), dialect):
        if len(rec) < 5 or not rec[0].strip().isdigit():
            continue
        d = rec[1].strip()
        if "/" in d:
            dd, mm, yy = d.split("/")
            d = f"{yy}-{mm}-{dd}"
        rows.append({
            "nr": int(rec[0]), "due_date": d, "balance_cents": _cents(rec[2]),
            "capital_cents": _cents(rec[3]), "interest_cents": _cents(rec[4]),
        })
    return rows


def save_loan(name: str, share: float, rows: list[dict], reference: str | None = None, loan_id: int | None = None) -> int:
    if not rows:
        raise ValueError("Geen aflossingen gevonden in het bestand.")
    rows = sorted(rows, key=lambda r: r["nr"])
    principal = rows[0]["balance_cents"] + rows[0]["capital_cents"]
    with db.tx() as c:
        if loan_id:
            c.execute("UPDATE loans SET name=?, reference=?, principal_cents=?, share=? WHERE id=?",
                      (name, reference, principal, share, loan_id))
            c.execute("DELETE FROM loan_schedule WHERE loan_id = ?", (loan_id,))
        else:
            cur = c.execute("INSERT INTO loans(name, reference, principal_cents, share) VALUES (?,?,?,?)",
                            (name, reference, principal, share))
            loan_id = cur.lastrowid
        c.executemany(
            "INSERT INTO loan_schedule(loan_id, nr, due_date, balance_cents, capital_cents, interest_cents) VALUES (?,?,?,?,?,?)",
            [(loan_id, r["nr"], r["due_date"], r["balance_cents"], r["capital_cents"], r["interest_cents"]) for r in rows],
        )
    return loan_id
