"""Berekeningen: periodes, guilt-free meter, budgetten, potjes, vermogen, partner, lening."""
from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date, timedelta

from . import db

CARD_STATEMENT = "Kredietkaart (te splitsen)"
OWN_ROLES = ("persoonlijk", "krediet")          # telt voor guilt-free
SPEND_ROLES = ("persoonlijk", "krediet", "gezamenlijk", "spaar", "partner")


# --- Opmaak -------------------------------------------------------------------

def euro(cents: int | float | None, sign: bool = False, decimals: bool = True) -> str:
    if cents is None:
        return "–"
    v = cents / 100
    s = f"{abs(v):,.2f}" if decimals else f"{abs(round(v)):,.0f}"
    s = s.replace(",", "X").replace(".", ",").replace("X", ".")
    prefix = "-" if v < 0 else ("+" if sign and v > 0 else "")
    return f"{prefix}€ {s}"


def parse_euro(text: str | None) -> int | None:
    """'1.234,56' / '1234.56' / '€ 12' -> cent."""
    if text is None:
        return None
    t = str(text).strip().replace("€", "").replace(" ", "").replace("\u00a0", "")
    if not t:
        return None
    if "," in t:
        t = t.replace(".", "").replace(",", ".")
    try:
        return round(float(t) * 100)
    except ValueError:
        return None


MONTHS = ["jan", "feb", "mrt", "apr", "mei", "jun", "jul", "aug", "sep", "okt", "nov", "dec"]
MONTHS_FULL = ["januari", "februari", "maart", "april", "mei", "juni", "juli", "augustus",
               "september", "oktober", "november", "december"]


def nice_date(d: str | date | None, year: bool = False) -> str:
    if not d:
        return ""
    if isinstance(d, str):
        d = date.fromisoformat(d[:10])
    s = f"{d.day} {MONTHS[d.month - 1]}"
    return f"{s} {d.year}" if year else s


# --- Periodes -----------------------------------------------------------------

def add_months(d: date, n: int) -> date:
    m = d.month - 1 + n
    y = d.year + m // 12
    m = m % 12 + 1
    day = min(d.day, [31, 29 if y % 4 == 0 and (y % 100 != 0 or y % 400 == 0) else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31][m - 1])
    return date(y, m, day)


@dataclass
class Period:
    start: date
    end: date  # exclusief

    @property
    def label(self) -> str:
        if self.start.day == 1:
            return f"{MONTHS_FULL[self.start.month - 1]} {self.start.year}"
        last = self.end - timedelta(days=1)
        return f"{nice_date(self.start)} – {nice_date(last)}"

    @property
    def last_day(self) -> date:
        return self.end - timedelta(days=1)

    @property
    def days(self) -> int:
        return (self.end - self.start).days

    def days_left(self, today: date | None = None) -> int:
        today = today or date.today()
        return max(0, (self.end - today).days)

    def key(self) -> str:
        return self.start.isoformat()


def period_for(today: date | None = None, offset: int = 0) -> Period:
    today = today or date.today()
    sd = max(1, min(28, db.get_int("period_start_day", 1)))
    start = date(today.year, today.month, sd)
    if today.day < sd:
        start = add_months(start, -1)
    start = add_months(start, offset)
    return Period(start, add_months(start, 1))


def period_from_key(key: str | None) -> Period:
    if not key:
        return period_for()
    try:
        return period_for(date.fromisoformat(key))
    except ValueError:
        return period_for()


# --- Lijnen (transacties, splitsingen, partneruitgaven) -------------------------

def lines(start: date, end: date) -> list[dict]:
    """Alle financiële lijnen in [start, end) met 'mijn' bedrag (rekening-aandeel × mijn deel)."""
    out = []
    rows = db.q(
        """SELECT t.id, t.booking_date, t.amount_cents, t.category_id, t.my_share, t.pot_id,
                  t.counterparty, t.description,
                  a.role, a.share AS acc_share, a.id AS account_id,
                  c.grp, c.name AS cat_name
           FROM transactions t
           JOIN accounts a ON a.id = t.account_id
           LEFT JOIN categories c ON c.id = t.category_id
           WHERE t.booking_date >= ? AND t.booking_date < ? AND a.hidden = 0""",
        (start.isoformat(), end.isoformat()),
    )
    split_rows = db.q(
        """SELECT s.*, c.grp, c.name AS cat_name FROM tx_splits s
           LEFT JOIN categories c ON c.id = s.category_id
           WHERE s.transaction_id IN (
               SELECT id FROM transactions WHERE booking_date >= ? AND booking_date < ?)""",
        (start.isoformat(), end.isoformat()),
    )
    splits: dict[int, list] = {}
    for s in split_rows:
        splits.setdefault(s["transaction_id"], []).append(s)
    for r in rows:
        factor = (r["acc_share"] if r["acc_share"] is not None else 1.0) * (
            r["my_share"] if r["my_share"] is not None else 1.0
        )
        parts = splits.get(r["id"])
        if parts:
            rest = r["amount_cents"] - sum(p["amount_cents"] for p in parts)
            items = [(p["amount_cents"], p["category_id"], p["grp"], p["cat_name"]) for p in parts]
            if rest:
                items.append((rest, r["category_id"], r["grp"], r["cat_name"]))
        else:
            items = [(r["amount_cents"], r["category_id"], r["grp"], r["cat_name"])]
        for amount, cid, grp, cname in items:
            out.append({
                "tx_id": r["id"], "date": r["booking_date"], "raw": amount,
                "amount": round(amount * factor), "category_id": cid,
                "grp": grp or "variabel", "cat_name": cname or "Niet gecategoriseerd",
                "role": r["role"], "pot_id": r["pot_id"], "account_id": r["account_id"],
                "shared": r["my_share"] is not None,
            })
    for p in db.q(
        """SELECT p.*, c.grp, c.name AS cat_name FROM partner_expenses p
           LEFT JOIN categories c ON c.id = p.category_id
           WHERE p.date >= ? AND p.date < ?""",
        (start.isoformat(), end.isoformat()),
    ):
        out.append({
            "tx_id": None, "date": p["date"], "raw": -p["amount_cents"],
            "amount": -round(p["amount_cents"] * p["my_share"]), "category_id": p["category_id"],
            "grp": p["grp"] or "variabel", "cat_name": p["cat_name"] or "Niet gecategoriseerd",
            "role": "partner", "pot_id": None, "account_id": None, "shared": True,
        })
    return out


def spending_by_category(p: Period) -> list[dict]:
    """Waar ging mijn geld naartoe (mijn deel, vaste + variabele kosten)."""
    cats = {c["id"]: c for c in db.q("SELECT * FROM categories")}
    totals: dict = {}
    for ln in lines(p.start, p.end):
        if ln["grp"] not in ("vast", "variabel") or ln["role"] not in SPEND_ROLES:
            continue
        totals[ln["category_id"]] = totals.get(ln["category_id"], 0) + ln["amount"]
    res = []
    for cid, total in totals.items():
        spent = -total
        if spent <= 0:
            continue
        c = cats.get(cid)
        res.append({
            "id": cid, "name": c["name"] if c else "Niet gecategoriseerd", "icon": c["icon"] if c else "❔",
            "grp": c["grp"] if c else "variabel", "spent": spent,
            "budget": c["budget_cents"] if c else None,
        })
    res.sort(key=lambda x: -x["spent"])
    return res


def default_share() -> float:
    """Mijn standaarddeel bij gedeelde betalingen (0..1), via de schuifregelaar in Instellingen."""
    try:
        return max(0.0, min(1.0, float(db.get_setting("partner_my_share") or 50) / 100))
    except ValueError:
        return 0.5


def guiltfree(p: Period, today: date | None = None) -> dict:
    """Vrij te besteden. Niet-gecategoriseerde betalingen en een nog niet gesplitste
    kredietkaartafrekening tellen niet mee, maar komen apart in 'pending'."""
    today = today or date.today()
    budget = db.get_int("plan_guiltfree_cents")
    spent = 0
    pending = 0
    for ln in lines(p.start, p.end):
        if ln["role"] not in (*OWN_ROLES, "partner") or ln["pot_id"]:
            continue
        if ln["category_id"] is None or ln["cat_name"] == CARD_STATEMENT:
            if ln["amount"] < 0:
                pending -= ln["amount"]
            continue
        if ln["grp"] == "variabel":
            spent -= ln["amount"]
    remaining = budget - spent
    elapsed = min(p.days, max(0, (today - p.start).days + 1)) if p.start <= today else 0
    expected = round(budget * elapsed / p.days) if p.days else 0
    days_left = p.days_left(today)
    return {
        "budget": budget, "spent": spent, "remaining": remaining,
        "pct": min(100, round(100 * spent / budget)) if budget > 0 else 0,
        "pace_pct": round(100 * elapsed / p.days) if p.days else 0,
        "ahead": spent - expected,  # >0: sneller dan gepland
        "per_day": round(remaining / days_left) if days_left > 0 and remaining > 0 else 0,
        "days_left": days_left,
        "pending": pending,
    }


def category_budgets(p: Period) -> list[dict]:
    spend = {s["id"]: s["spent"] for s in spending_by_category(p)}
    res = []
    for c in db.q("SELECT * FROM categories WHERE budget_cents IS NOT NULL AND budget_cents > 0 ORDER BY sort"):
        spent = spend.get(c["id"], 0)
        res.append({
            "id": c["id"], "name": c["name"], "icon": c["icon"], "budget": c["budget_cents"], "spent": spent,
            "pct": min(100, round(100 * spent / c["budget_cents"])), "over": spent > c["budget_cents"],
        })
    return res


def review_from() -> str:
    """Datum (jjjj-mm-dd) vanaf wanneer je betalingen zonder categorie nog wilt nakijken, of ''."""
    v = db.get_setting("review_from", "")
    try:
        return date.fromisoformat(v).isoformat() if v else ""
    except ValueError:
        return ""


def to_review_sql(alias: str = "t") -> str:
    """SQL-voorwaarde voor betalingen die nog nagekeken moeten worden."""
    sql = (f"{alias}.category_id IS NULL AND NOT EXISTS "
           f"(SELECT 1 FROM tx_splits s WHERE s.transaction_id = {alias}.id)")
    rf = review_from()
    if rf:
        sql += f" AND {alias}.booking_date >= '{rf}'"
    return sql


def uncategorized_count() -> int:
    return db.q1(
        f"""SELECT COUNT(*) AS n FROM transactions t JOIN accounts a ON a.id = t.account_id
            WHERE a.hidden = 0 AND {to_review_sql()}"""
    )["n"]


# --- Rekeningen & vermogen -------------------------------------------------------

ROLE_LABELS = {
    "persoonlijk": "Zichtrekening",
    "spaar": "Spaarrekening",
    "gezamenlijk": "Gezamenlijk",
    "kids": "Kids",
    "krediet": "Kredietkaart",
    "overig": "Overig",
}


def accounts() -> list[dict]:
    return [dict(r) for r in db.q("SELECT * FROM accounts WHERE hidden = 0 ORDER BY CASE role "
                                   "WHEN 'persoonlijk' THEN 1 WHEN 'spaar' THEN 2 WHEN 'gezamenlijk' THEN 3 "
                                   "WHEN 'krediet' THEN 4 WHEN 'kids' THEN 5 ELSE 6 END, id")]


def networth() -> dict:
    mine, kids, rows = 0, 0, []
    for a in accounts():
        bal = a["balance_cents"] or 0
        if a["role"] == "kids":
            kids += bal
            continue
        if a["role"] == "krediet":
            continue
        part = round(bal * (a["share"] if a["share"] is not None else 1))
        mine += part
        rows.append({**a, "my_part": part})
    from . import degiro

    info = degiro.latest()
    invest = info["mine"] if info else 0
    kids_invest = info["kids"] if info else 0
    return {"mine": mine + invest, "banks": mine, "invest": invest, "kids": kids + kids_invest,
            "kids_banks": kids, "kids_invest": kids_invest, "rows": rows}


def savings_balance() -> int:
    return sum(round((a["balance_cents"] or 0) * (a["share"] or 1)) for a in accounts() if a["role"] == "spaar")


# --- Potjes -----------------------------------------------------------------------

def months_until(target: str | None, p: Period | None = None) -> int | None:
    if not target:
        return None
    p = p or period_for()
    t = date.fromisoformat(target)
    n = (t.year - p.start.year) * 12 + (t.month - p.start.month)
    return max(1, n)


def pots(p: Period | None = None) -> list[dict]:
    p = p or period_for()
    res = []
    rows = db.q(
        """SELECT p.*, COALESCE((SELECT SUM(amount_cents) FROM pot_moves m WHERE m.pot_id = p.id), 0) AS balance,
                  COALESCE((SELECT SUM(amount_cents) FROM pot_moves m WHERE m.pot_id = p.id
                            AND m.amount_cents > 0 AND m.date >= ? AND m.date < ?
                            AND m.note NOT IN ('Startsaldo', 'Toegewezen')), 0) AS added_this_period
           FROM pots p WHERE archived = 0 ORDER BY priority, id""",
        (p.start.isoformat(), p.end.isoformat()),
    )
    for r in rows:
        d = dict(r)
        target = d["target_cents"]
        months = months_until(d["target_date"], p)
        remaining = max(0, (target or 0) - d["balance"]) if target else None
        if d["monthly_cents"]:
            need = d["monthly_cents"]
        elif target and months:
            # Wat al in deze periode is toegevoegd telt mee voor deze maand
            need = math.ceil((remaining + d["added_this_period"]) / months / 100) * 100
        else:
            need = 0
        d.update({
            "pct": min(100, round(100 * d["balance"] / target)) if target else None,
            "remaining": remaining, "months_left": months, "need": need,
            "done": bool(target) and d["balance"] >= target,
        })
        res.append(d)
    return res


def pot_plan(p: Period | None = None) -> dict:
    """Voorstel voor de verdeling op loondag, volgens prioriteit."""
    p = p or period_for()
    plist = pots(p)
    doelen_budget = db.get_int("plan_doelen_cents")
    left = doelen_budget
    rows = []
    for pt in plist:
        if pt["done"]:
            suggest = 0
        elif pt["bucket"] == "vast":
            suggest = pt["need"]
        else:
            suggest = max(0, min(pt["need"], left))
            left -= suggest
        todo = max(0, suggest - pt["added_this_period"])
        rows.append({**pt, "suggest": suggest, "todo": todo})
    need_doelen = sum(pt["need"] for pt in plist if pt["bucket"] == "doelen" and not pt["done"])
    return {
        "rows": rows, "doelen_budget": doelen_budget, "left": left,
        "shortfall": max(0, need_doelen - doelen_budget),
        "unassigned": savings_balance() - sum(pt["balance"] for pt in plist),
    }


# --- Loondag ----------------------------------------------------------------------

def plan() -> dict:
    keys = ["salary", "bijdrage", "eigenvast", "kids", "doelen", "beleggen", "guiltfree"]
    d = {k: db.get_int(f"plan_{k}_cents") for k in keys}
    d["reserve"] = sum(pt["need"] for pt in pots() if pt["bucket"] == "vast")
    d["allocated"] = d["bijdrage"] + d["eigenvast"] + d["reserve"] + d["kids"] + d["doelen"] + d["beleggen"] + d["guiltfree"]
    d["unallocated"] = d["salary"] - d["allocated"]
    return d


def payday_checklist(p: Period) -> list[dict]:
    pl = plan()
    sums: dict[str, int] = {}
    income = 0
    for ln in lines(p.start, p.end):
        if ln["role"] not in OWN_ROLES:
            continue
        if ln["grp"] == "inkomen":
            income += ln["amount"]
        sums[ln["cat_name"]] = sums.get(ln["cat_name"], 0) + ln["amount"]
    items = [
        ("💼", "Loon ontvangen", income, pl["salary"]),
        ("🏠", "Bijdrage gezamenlijke rekening", -sums.get("Bijdrage gezamenlijke rekening", 0), pl["bijdrage"]),
        ("🐷", "Naar spaarrekening (doelen + reserve)", -sums.get("Sparen", 0), pl["doelen"] + pl["reserve"]),
        ("👧", "Sparen kids", -sums.get("Sparen kids", 0), pl["kids"]),
        ("📈", "Beleggen", -sums.get("Beleggen", 0), pl["beleggen"]),
    ]
    out = []
    for icon, label, actual, expected in items:
        if expected <= 0 and actual <= 0:
            continue
        out.append({
            "icon": icon, "label": label, "actual": actual, "expected": expected,
            "done": expected > 0 and actual >= expected - 100,  # €1 marge
        })
    return out


# --- Partner (afrekening) --------------------------------------------------------------

def partner_balance() -> int:
    """>0: partner is mij geld verschuldigd; <0: ik ben partner geld verschuldigd."""
    owes = 0
    for t in db.q(
        """SELECT t.amount_cents, t.my_share FROM transactions t JOIN accounts a ON a.id = t.account_id
           WHERE t.my_share IS NOT NULL AND a.role != 'gezamenlijk'"""
    ):
        owes += -round(t["amount_cents"] * (1 - t["my_share"]))
    for e in db.q("SELECT amount_cents, my_share FROM partner_expenses"):
        owes -= round(e["amount_cents"] * e["my_share"])
    for s in db.q("SELECT amount_cents FROM settlements"):
        owes -= s["amount_cents"]
    return owes


def partner_items(limit: int = 200) -> list[dict]:
    items = []
    for t in db.q(
        """SELECT t.id, t.booking_date, t.amount_cents, t.my_share, t.counterparty, t.description, c.icon
           FROM transactions t JOIN accounts a ON a.id = t.account_id
           LEFT JOIN categories c ON c.id = t.category_id
           WHERE t.my_share IS NOT NULL AND a.role != 'gezamenlijk'"""
    ):
        items.append({
            "kind": "ik", "id": t["id"], "date": t["booking_date"], "total": -t["amount_cents"],
            "effect": -round(t["amount_cents"] * (1 - t["my_share"])), "my_share": t["my_share"],
            "label": t["counterparty"] or t["description"], "icon": t["icon"] or "🧾",
        })
    for e in db.q(
        """SELECT e.*, c.icon FROM partner_expenses e LEFT JOIN categories c ON c.id = e.category_id"""
    ):
        items.append({
            "kind": "partner", "id": e["id"], "date": e["date"], "total": e["amount_cents"],
            "effect": -round(e["amount_cents"] * e["my_share"]), "my_share": e["my_share"],
            "label": e["description"], "icon": e["icon"] or "🧾",
        })
    for s in db.q("SELECT * FROM settlements"):
        items.append({
            "kind": "afrekening", "id": s["id"], "date": s["date"], "total": abs(s["amount_cents"]),
            "effect": -s["amount_cents"], "my_share": None,
            "label": s["note"] or "Afrekening", "icon": "🤝",
        })
    items.sort(key=lambda x: (x["date"], x["kind"]), reverse=True)
    return items[:limit]


# --- Lening ------------------------------------------------------------------------

def loan_status(today: date | None = None) -> list[dict]:
    today = today or date.today()
    res = []
    for ln in db.q("SELECT * FROM loans ORDER BY id"):
        sched = db.q("SELECT * FROM loan_schedule WHERE loan_id = ? ORDER BY nr", (ln["id"],))
        if not sched:
            continue
        principal = ln["principal_cents"] or (sched[0]["balance_cents"] + sched[0]["capital_cents"])
        past = [s for s in sched if s["due_date"] <= today.isoformat()]
        balance = past[-1]["balance_cents"] if past else principal
        future = [s for s in sched if s["due_date"] > today.isoformat()]
        share = ln["share"] if ln["share"] is not None else 1
        interest_left = sum(s["interest_cents"] for s in future)
        interest_paid = sum(s["interest_cents"] for s in past)
        first = sched[0]
        rate = (first["interest_cents"] / principal * 12 * 100) if principal else None
        res.append({
            "id": ln["id"], "name": ln["name"], "share": share,
            "principal": principal, "balance": balance,
            "my_balance": round(balance * share), "my_principal": round(principal * share),
            "paid_pct": round(100 * (principal - balance) / principal, 1) if principal else 0,
            "end_date": sched[-1]["due_date"], "payments_left": len(future),
            "my_interest_left": round(interest_left * share), "my_interest_paid": round(interest_paid * share),
            "monthly": first["capital_cents"] + first["interest_cents"],
            "rate": round(rate, 2) if rate else None,
            "next": dict(future[0]) if future else None,
        })
    return res


# --- Grafieken en vooruitblik --------------------------------------------------------

def _balance_series(acc_ids: list[int], current: int, start: date, end: date, factor: dict | None = None) -> list[dict]:
    """Dagsaldo van [start, end] terugrekenend vanaf het huidige saldo (som van de rekeningen)."""
    if not acc_ids:
        return []
    marks = ",".join("?" * len(acc_ids))
    rows = db.q(f"SELECT account_id, booking_date, amount_cents FROM transactions WHERE account_id IN ({marks}) "
                f"AND booking_date > ?", (*acc_ids, start.isoformat()))
    after: dict[str, int] = {}
    for r in rows:
        f = (factor or {}).get(r["account_id"], 1)
        after[r["booking_date"]] = after.get(r["booking_date"], 0) + round(r["amount_cents"] * f)
    out = []
    d = end
    bal = current - sum(v for k, v in after.items() if k > end.isoformat())
    while d >= start:
        out.append({"date": d.isoformat(), "cents": bal})
        bal -= after.get(d.isoformat(), 0)
        d -= timedelta(days=1)
    return out[::-1]


def balance_history(days: int = 30, today: date | None = None) -> dict:
    """Saldo van je zichtrekening(en) de voorbije dagen."""
    today = today or date.today()
    accs = [a for a in accounts() if a["role"] == "persoonlijk"]
    current = sum(a["balance_cents"] or 0 for a in accs)
    pts = _balance_series([a["id"] for a in accs], current, today - timedelta(days=days), today)
    return {"points": pts, "current": current, "has": bool(accs)}


def upcoming_bills(p: Period | None = None, today: date | None = None) -> list[dict]:
    """Vaste kosten van je eigen rekeningen die vorige periode afgingen en deze periode nog niet."""
    today = today or date.today()
    p = p or period_for(today)
    prev = Period(add_months(p.start, -1), p.start)
    rows = db.q(
        """SELECT t.counterparty, t.booking_date, t.amount_cents, c.name AS cat_name, c.grp
           FROM transactions t JOIN accounts a ON a.id = t.account_id
           LEFT JOIN categories c ON c.id = t.category_id
           WHERE a.role IN ('persoonlijk','krediet') AND a.hidden = 0 AND t.amount_cents < 0
             AND c.grp = 'vast' AND t.booking_date >= ? AND t.booking_date < ? AND t.counterparty != ''""",
        (prev.start.isoformat(), p.end.isoformat()),
    )
    seen_now = {r["counterparty"] for r in rows if r["booking_date"] >= p.start.isoformat()}
    bills: dict[str, dict] = {}
    for r in rows:
        if r["booking_date"] >= p.start.isoformat() or r["counterparty"] in seen_now:
            continue
        d = date.fromisoformat(r["booking_date"])
        due = add_months(d, 1)
        if due < today:
            due = today
        if due >= p.end:
            continue
        b = bills.setdefault(r["counterparty"], {"who": r["counterparty"], "cat_name": r["cat_name"],
                                                  "grp": r["grp"], "due": due, "amount": 0})
        b["amount"] += -r["amount_cents"]
    res = sorted(bills.values(), key=lambda b: b["due"])
    for b in res:
        b["days"] = (b["due"] - today).days
        b["due"] = b["due"].isoformat()
    return res


def balance_projection(p: Period | None = None, today: date | None = None) -> list[dict]:
    """Verwacht saldo zichtrekening tot het einde van de periode: komende vaste kosten,
    nog niet gedane loondag-overschrijvingen en je resterende vrij budget, gespreid."""
    today = today or date.today()
    p = p or period_for(today)
    hist = balance_history(0, today)
    if not hist["has"]:
        return []
    bal = hist["current"]
    bills: dict[str, int] = {}
    for b in upcoming_bills(p, today):
        bills[b["due"]] = bills.get(b["due"], 0) + b["amount"]
    todo = sum(max(0, c["expected"] - c["actual"]) for c in payday_checklist(p) if c["label"] != "Loon ontvangen")
    gf = guiltfree(p, today)
    days = max(1, (p.end - today).days - 1)
    daily = max(0, gf["remaining"]) / days
    out = [{"date": today.isoformat(), "cents": bal}]
    d = today + timedelta(days=1)
    first = True
    while d < p.end:
        bal -= bills.get(d.isoformat(), 0) + daily + (todo if first else 0)
        first = False
        out.append({"date": d.isoformat(), "cents": round(bal)})
        d += timedelta(days=1)
    return out


def networth_history(months: int = 12, today: date | None = None) -> list[dict]:
    """Jouw deel van je bankrekeningen op de eerste van elke maand (zonder kids en kredietkaart)."""
    today = today or date.today()
    accs = [a for a in accounts() if a["role"] not in ("kids", "krediet")]
    factor = {a["id"]: (a["share"] if a["share"] is not None else 1) for a in accs}
    current = sum(round((a["balance_cents"] or 0) * factor[a["id"]]) for a in accs)
    first = db.q1("SELECT MIN(booking_date) AS d FROM transactions")["d"]
    start = add_months(date(today.year, today.month, 1), -months)
    if first:
        start = max(start, date.fromisoformat(first))
    daily = _balance_series([a["id"] for a in accs], current, start, today, factor)
    return [pt for pt in daily if pt["date"].endswith("-01")] + ([daily[-1]] if daily else [])
