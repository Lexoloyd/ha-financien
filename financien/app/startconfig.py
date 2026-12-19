"""Eenmalig een persoonlijk startbestand (JSON) inladen: plan, potjes, budgetten, regels, lening.

Formaat (alle bedragen in euro):
{
  "settings": {"partner_name": "...", "period_start_day": 25},
  "plan": {"salary": 0, "bijdrage": 0, "eigenvast": 0, "kids": 0, "doelen": 0, "beleggen": 0, "guiltfree": 0},
  "pots": [{"name": "...", "icon": "✈️", "target": 1000, "target_date": "2027-04-01", "priority": 1,
            "bucket": "doelen", "monthly": null, "start_balance": 0}],
  "budgets": {"Boodschappen": 250},
  "categories": [{"name": "...", "grp": "vast", "icon": "🧸"}],
  "rules": [{"pattern": "...", "category": "...", "sign": "uit"}],
  "loans": [{"name": "...", "share": 0.5, "reference": "...", "schedule": [[nr, "jjjj-mm-dd", saldo, kapitaal, rente], ...]}]
}
"""
from __future__ import annotations

import json
from datetime import date

from . import db, loans


def _c(v) -> int | None:
    return None if v is None else round(float(v) * 100)


def load(data: bytes | str) -> list[str]:
    cfg = json.loads(data)
    done = []
    for k, v in (cfg.get("settings") or {}).items():
        db.set_setting(k, v)
    if cfg.get("settings"):
        done.append("instellingen")
    for k, v in (cfg.get("plan") or {}).items():
        db.set_setting(f"plan_{k}_cents", _c(v) or 0)
    if cfg.get("plan"):
        done.append("loonverdeling")
    for cat in cfg.get("categories") or []:
        with db.tx() as c:
            c.execute(
                "INSERT INTO categories(name, grp, icon, sort) VALUES (?,?,?,?) "
                "ON CONFLICT(name) DO UPDATE SET grp = excluded.grp, icon = excluded.icon",
                (cat["name"], cat.get("grp", "variabel"), cat.get("icon", ""), cat.get("sort", 45)),
            )
    for name, amount in (cfg.get("budgets") or {}).items():
        with db.tx() as c:
            c.execute("UPDATE categories SET budget_cents = ? WHERE name = ?", (_c(amount), name))
    if cfg.get("budgets"):
        done.append(f"{len(cfg['budgets'])} budgetten")
    n_rules = 0
    for r in cfg.get("rules") or []:
        cat = db.category_by_name(r["category"])
        if not cat:
            continue
        with db.tx() as c:
            exists = c.execute("SELECT 1 FROM rules WHERE pattern = ? AND category_id = ?",
                               (r["pattern"], cat["id"])).fetchone()
            if not exists:
                c.execute("INSERT INTO rules(pattern, field, sign, category_id, priority) VALUES (?,?,?,?,10)",
                          (r["pattern"], r.get("field", "tekst"), r.get("sign", "alle"), cat["id"]))
                n_rules += 1
    if n_rules:
        done.append(f"{n_rules} regels")
    for p in cfg.get("pots") or []:
        with db.tx() as c:
            row = c.execute("SELECT id FROM pots WHERE name = ? AND archived = 0", (p["name"],)).fetchone()
            vals = (p.get("icon", ""), _c(p.get("target")), p.get("target_date"), _c(p.get("monthly")),
                    p.get("priority", 50), p.get("bucket", "doelen"))
            if row:
                c.execute("UPDATE pots SET icon=?, target_cents=?, target_date=?, monthly_cents=?, priority=?, bucket=? WHERE id=?",
                          (*vals, row["id"]))
            else:
                cur = c.execute("INSERT INTO pots(icon, target_cents, target_date, monthly_cents, priority, bucket, name) VALUES (?,?,?,?,?,?,?)",
                                (*vals, p["name"]))
                if p.get("start_balance"):
                    c.execute("INSERT INTO pot_moves(pot_id, date, amount_cents, note) VALUES (?,?,?,?)",
                              (cur.lastrowid, date.today().isoformat(), _c(p["start_balance"]), "Startsaldo"))
    if cfg.get("pots"):
        done.append(f"{len(cfg['pots'])} potjes")
    for ln in cfg.get("loans") or []:
        rows = [{"nr": r[0], "due_date": r[1], "balance_cents": _c(r[2]), "capital_cents": _c(r[3]),
                 "interest_cents": _c(r[4])} for r in ln["schedule"]]
        existing = db.q1("SELECT id FROM loans WHERE name = ?", (ln["name"],))
        loans.save_loan(ln["name"], ln.get("share", 1.0), rows, ln.get("reference"),
                        existing["id"] if existing else None)
        done.append(f"lening '{ln['name']}'")
    from . import categorize

    categorize.apply_all()
    return done
