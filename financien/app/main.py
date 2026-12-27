"""Financiën – webapp die via Home Assistant Ingress draait."""
from __future__ import annotations

import logging
import os
import threading
from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path

from fastapi import FastAPI, File, Form, Request, UploadFile
from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from . import budget, categorize, charts, db, degiro, eb, ha, icons, loans, manual, sensors, startconfig, sync, tailnet

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("financien")

HERE = Path(__file__).parent
DEV = os.environ.get("FINANCE_DEV") == "1"
INGRESS_IP = "172.30.32.2"

_stop = threading.Event()


@asynccontextmanager
async def lifespan(_app):
    _startup()
    yield
    _stop.set()


app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)
app.mount("/static", StaticFiles(directory=HERE / "static"), name="static")
templates = Jinja2Templates(directory=HERE / "templates")
templates.env.filters["euro"] = budget.euro
templates.env.filters["euro0"] = lambda c: budget.euro(c, decimals=False)
templates.env.filters["euros"] = lambda c: budget.euro(c, sign=True)
templates.env.filters["nicedate"] = budget.nice_date
templates.env.filters["nicedatey"] = lambda d: budget.nice_date(d, year=True)
templates.env.filters["qty"] = lambda v: f"{(v or 0):g}".replace(".", ",")
templates.env.filters["plain"] = lambda c: "" if c is None else f"{c / 100:.2f}".replace(".", ",")
templates.env.globals["ROLE_LABELS"] = budget.ROLE_LABELS
templates.env.filters["catic"] = lambda name, grp=None: icons.cat_icon(name, grp)
templates.env.filters["tint"] = icons.tint
templates.env.filters["mon"] = lambda d: budget.MONTHS[int(str(d)[5:7]) - 1]
templates.env.filters["pct"] = lambda v: f"{v:.1f}".replace(".", ",").replace(",0", "") + "\u00a0%"
VERSION = next((ln.split(":", 1)[1].strip().strip('"') for ln in (HERE.parent / "config.yaml").read_text().splitlines()
                if ln.startswith("version:")), "dev") if (HERE.parent / "config.yaml").exists() else "dev"
templates.env.globals["VERSION"] = VERSION

def _startup() -> None:
    db.init()
    try:
        ha.install_callback_page((HERE / "templates" / "callback.html").read_text())
    except Exception:  # noqa: BLE001
        log.exception("Terugkeerpagina installeren mislukt")
    if not db.get_setting("eb_redirect_url"):
        url = sync.default_redirect_url()
        if url:
            db.set_setting("eb_redirect_url", url)
    try:
        categorize.clear_mismatches()
        categorize.apply_all()
        manual.refresh()
    except Exception:  # noqa: BLE001
        log.exception("Categorieën of handmatige rekeningen bijwerken mislukt")
    threading.Thread(target=sync.scheduler_loop, args=(_stop,), daemon=True).start()
    threading.Thread(target=tailnet.startup, daemon=True).start()
    try:
        sensors.publish()
    except Exception:  # noqa: BLE001
        log.exception("Sensoren publiceren mislukt")


@app.middleware("http")
async def only_ingress(request: Request, call_next):
    # Alleen Home Assistant Ingress (die al inlogt) of je eigen Tailscale-adres mag deze app bereiken.
    # Via Tailscale komt het verzoek van tailscaled op 127.0.0.1, met de aangemelde gebruiker erbij.
    client = request.client.host if request.client else ""
    if DEV or client == INGRESS_IP:
        return await call_next(request)
    if client == "127.0.0.1" and tailnet.allowed(request.headers.get("Tailscale-User-Login", "")):
        return await call_next(request)
    return PlainTextResponse("Alleen bereikbaar via Home Assistant of je eigen Tailscale-adres.", status_code=403)


def base_path(request: Request) -> str:
    return request.headers.get("X-Ingress-Path", "").rstrip("/")


def go(request: Request, path: str, msg: str | None = None) -> RedirectResponse:
    url = f"{base_path(request)}/{path.lstrip('/')}"
    if msg:
        from urllib.parse import quote

        url += ("&" if "?" in url else "?") + "msg=" + quote(msg)
    return RedirectResponse(url, status_code=303)


def render(request: Request, name: str, **ctx) -> HTMLResponse:
    ctx.update({
        "request": request,
        "base": base_path(request) + "/",
        "msg": request.query_params.get("msg"),
        "partner": db.get_setting("partner_name", "Partner"),
        "default_share": round(budget.default_share() * 100),
        "today": date.today(),
    })
    return templates.TemplateResponse(request, name, ctx)


def categories_grouped(amount_cents: int | None = None):
    """Categorieën per groep. Met een bedrag: alleen wat erbij past (geen kosten voor ontvangsten en omgekeerd)."""
    groups = [("variabel", "Variabele kosten"), ("vast", "Vaste kosten"), ("inkomen", "Inkomsten"),
              ("sparen", "Sparen"), ("beleggen", "Beleggen"), ("bijdrage", "Bijdrage"), ("transfer", "Overschrijvingen")]
    cats = db.q("SELECT * FROM categories ORDER BY sort, name")
    if amount_cents:
        cats = [c for c in cats if categorize.fits(c["grp"], amount_cents)]
    return [(label, [c for c in cats if c["grp"] == g]) for g, label in groups]


# --- Overzicht -------------------------------------------------------------------

@app.get("/", response_class=HTMLResponse)
def overview(request: Request, periode: str | None = None):
    p = budget.period_from_key(periode)
    cur = budget.period_for()
    spending = budget.spending_by_category(p)
    return render(
        request, "overview.html",
        p=p, is_current=p.start == cur.start,
        prev=budget.add_months(p.start, -1).isoformat(), next=budget.add_months(p.start, 1).isoformat(),
        gf=budget.guiltfree(p), budgets=budget.category_budgets(p), spending=spending,
        spending_total=sum(s["spent"] for s in spending),
        spending_max=max([s["spent"] for s in spending] or [1]),
        pots=budget.pots(), nw=budget.networth(), loans=budget.loan_status(),
        partner_balance=budget.partner_balance(), uncategorized=budget.uncategorized_count(),
        consent=sync.consent_info(), configured=eb.is_configured(),
        has_accounts=bool(budget.accounts()), plan=budget.plan(),
        checklist=budget.payday_checklist(cur) if p.start == cur.start else [],
        inbox=inbox_items(8), bills=budget.upcoming_bills(cur) if p.start == cur.start else [],
        balance=budget.balance_history(30) if p.start == cur.start else {"points": [], "has": False},
        projection=budget.balance_projection(cur) if p.start == cur.start else [],
    )


def inbox_items(limit: int) -> list:
    return db.q(
        """SELECT t.*, a.display_name AS account_name, a.role, NULL AS cat_name, NULL AS grp, 0 AS n_splits, NULL AS pot_name
           FROM transactions t JOIN accounts a ON a.id = t.account_id
           WHERE a.hidden = 0 AND """ + budget.to_review_sql() + """
           ORDER BY t.booking_date DESC, t.id DESC LIMIT ?""", (limit,))


@app.get("/plan", response_class=HTMLResponse)
def plan_page(request: Request):
    p = budget.period_for()
    pp = budget.pot_plan(p)
    for i, r in enumerate(pp["rows"]):
        r.update(charts.pot_color(i))
    arcs = charts.donut([r["balance"] for r in pp["rows"]])
    for r, a in zip(pp["rows"], arcs):
        r["arc"] = a
    return render(request, "plan.html", p=p, plan=budget.plan(), pp=pp, checklist=budget.payday_checklist(p),
                  budgets=budget.category_budgets(p), savings=budget.savings_balance(),
                  pots_total=sum(max(0, r["balance"]) for r in pp["rows"]))


@app.get("/vermogen", response_class=HTMLResponse)
def worth_page(request: Request):
    return render(request, "worth.html", nw=budget.networth(), loans=budget.loan_status(),
                  history=budget.networth_history(12), accounts=budget.accounts(),
                  invest=degiro.latest(), invest_history=degiro.history())


@app.post("/vermogen/kinderen")
def worth_allocate(request: Request, key: str = Form(...), product: str = Form(""), who: str = Form(""),
                   quantity: str = Form("")):
    try:
        degiro.allocate(key, product, who, degiro.parse_num(quantity) or 0)
    except ValueError as e:
        return go(request, "vermogen", str(e))
    return go(request, "vermogen", f"Toegekend aan {who.strip()}")


@app.post("/vermogen/kinderen/{alloc_id}/verwijder")
def worth_allocate_delete(request: Request, alloc_id: int):
    degiro.remove_allocation(alloc_id)
    return go(request, "vermogen", "Toekenning verwijderd")


@app.post("/vermogen/degiro")
async def worth_degiro(request: Request, file: UploadFile = File(...)):
    try:
        parsed = degiro.parse_portfolio(await file.read())
    except Exception as e:  # noqa: BLE001
        return go(request, "vermogen", f"Portefeuille inlezen mislukt: {e}")
    degiro.save_snapshot(parsed)
    try:
        sensors.publish()
    except Exception:  # noqa: BLE001
        log.exception("Sensoren publiceren mislukt")
    n = len(parsed["positions"])
    return go(request, "vermogen", f"Portefeuille ingeladen: {n} positie(s), samen " + budget.euro(parsed["total_cents"], decimals=False))


@app.post("/api/standaardverdeling")
def api_default_share(my_share: str = Form("50")):
    try:
        v = max(0, min(100, round(float(my_share.replace(",", ".")))))
    except ValueError:
        return JSONResponse({"ok": False}, status_code=400)
    db.set_setting("partner_my_share", v)
    return {"ok": True, "my_share": v}


@app.post("/api/transacties/{tx_id}/deel")
def api_share(tx_id: int, my_share: str = Form("100")):
    """Schuifregelaar per betaling: 100 = niet gedeeld, 0 = alles voor de partner."""
    t = db.q1("SELECT t.id, a.role FROM transactions t JOIN accounts a ON a.id = t.account_id WHERE t.id = ?", (tx_id,))
    if not t or t["role"] == "gezamenlijk":
        return JSONResponse({"ok": False}, status_code=404)
    try:
        v = max(0, min(100, round(float(my_share.replace(",", ".")))))
    except ValueError:
        return JSONResponse({"ok": False}, status_code=400)
    with db.tx() as c:
        c.execute("UPDATE transactions SET my_share = ? WHERE id = ?", (None if v >= 100 else v / 100, tx_id))
    bal = budget.partner_balance()
    return {"ok": True, "my_share": v, "balance": bal, "balance_text": budget.euro(abs(bal))}


# --- Transacties ----------------------------------------------------------------------

@app.get("/transacties", response_class=HTMLResponse)
def transactions(request: Request, filter: str = "", account: int | None = None, periode: str | None = None,
                 zoek: str = "", categorie: int | None = None):
    where, params = ["a.hidden = 0"], []
    p = budget.period_from_key(periode) if periode else None
    if p:
        where.append("t.booking_date >= ? AND t.booking_date < ?")
        params += [p.start.isoformat(), p.end.isoformat()]
    if filter == "nieuw":
        where.append(budget.to_review_sql())
    elif filter == "gedeeld":
        where.append("t.my_share IS NOT NULL")
    if account:
        where.append("t.account_id = ?")
        params.append(account)
    if categorie:
        where.append("(t.category_id = ? OR EXISTS (SELECT 1 FROM tx_splits s WHERE s.transaction_id = t.id AND s.category_id = ?))")
        params += [categorie, categorie]
    if zoek:
        where.append("(t.counterparty LIKE ? OR t.description LIKE ?)")
        params += [f"%{zoek}%", f"%{zoek}%"]
    rows = db.q(
        f"""SELECT t.*, a.display_name AS account_name, a.role, c.name AS cat_name, c.icon AS cat_icon, c.grp,
                   (SELECT COUNT(*) FROM tx_splits s WHERE s.transaction_id = t.id) AS n_splits,
                   po.name AS pot_name
            FROM transactions t JOIN accounts a ON a.id = t.account_id
            LEFT JOIN categories c ON c.id = t.category_id
            LEFT JOIN pots po ON po.id = t.pot_id
            WHERE {' AND '.join(where)}
            ORDER BY t.booking_date DESC, t.id DESC LIMIT 400""",
        params,
    )
    days: list[tuple[str, list]] = []
    for r in rows:
        if not days or days[-1][0] != r["booking_date"]:
            days.append((r["booking_date"], []))
        days[-1][1].append(r)
    cat = db.q1("SELECT * FROM categories WHERE id = ?", (categorie,)) if categorie else None
    return render(request, "transactions.html", days=days, filter=filter, account=account, accounts=budget.accounts(),
                  zoek=zoek, p=p, periode=periode, cat=cat, count=len(rows),
                  uncategorized=budget.uncategorized_count())


@app.get("/transacties/{tx_id}", response_class=HTMLResponse)
def transaction(request: Request, tx_id: int, terug: str = ""):
    t = db.q1(
        """SELECT t.*, a.display_name AS account_name, a.role, a.share AS acc_share, c.name AS cat_name, c.icon AS cat_icon
           FROM transactions t JOIN accounts a ON a.id = t.account_id
           LEFT JOIN categories c ON c.id = t.category_id WHERE t.id = ?""", (tx_id,))
    if not t:
        return go(request, "transacties", "Transactie niet gevonden")
    splits = db.q("""SELECT s.*, c.name AS cat_name, c.icon FROM tx_splits s LEFT JOIN categories c ON c.id = s.category_id
                     WHERE s.transaction_id = ? ORDER BY s.id""", (tx_id,))
    field, pattern = categorize.rule_suggestion(t)
    similar = db.q1(
        "SELECT COUNT(*) AS n FROM transactions WHERE id != ? AND counterparty = ? AND counterparty != ''",
        (tx_id, t["counterparty"]),
    )["n"]
    return render(request, "transaction.html", t=t, splits=splits, groups=categories_grouped(t["amount_cents"]),
                  pots=budget.pots(), rule_field=field, rule_pattern=pattern, similar=similar,
                  split_rest=t["amount_cents"] - sum(s["amount_cents"] for s in splits), terug=terug)


@app.post("/transacties/{tx_id}")
def transaction_save(request: Request, tx_id: int, category_id: str = Form(""), remember: str = Form(""),
                     rule_pattern: str = Form(""), rule_field: str = Form("tekst"), shared: str = Form(""),
                     my_share: str = Form("100"), pot_id: str = Form(""), note: str = Form(""), terug: str = Form("")):
    t = db.q1("SELECT * FROM transactions WHERE id = ?", (tx_id,))
    cid = int(category_id) if category_id else None
    if cid:
        cat = db.q1("SELECT name, grp FROM categories WHERE id = ?", (cid,))
        if cat and not categorize.fits(cat["grp"], t["amount_cents"]):
            soort = "een ontvangst" if t["amount_cents"] > 0 else "een uitgave"
            return go(request, f"transacties/{tx_id}", f"{cat['name']} past niet bij {soort}. Kies een andere categorie.")
    # Schuifregelaar: 100 = alleen ik (niet gedeeld). Het oude vinkje 'shared' blijft werken.
    try:
        share = max(0.0, min(1.0, float(my_share.replace(",", ".")) / 100))
    except ValueError:
        share = budget.default_share() if shared else 1.0
    if share >= 1.0:
        share = None
    pid = int(pot_id) if pot_id else None
    msg = "Opgeslagen"
    with db.tx() as c:
        c.execute(
            "UPDATE transactions SET category_id = ?, category_manual = ?, my_share = ?, pot_id = ?, note = ? WHERE id = ?",
            (cid, 1 if cid else 0, share, pid, note, tx_id),
        )
        # Potje: koppel een uitgave (of storting) aan een potje
        c.execute("DELETE FROM pot_moves WHERE transaction_id = ?", (tx_id,))
        if pid:
            c.execute("INSERT INTO pot_moves(pot_id, date, amount_cents, note, transaction_id) VALUES (?,?,?,?,?)",
                      (pid, t["booking_date"], t["amount_cents"], t["counterparty"] or t["description"][:60], tx_id))
        if remember and cid and rule_pattern.strip():
            sign = "uit" if t["amount_cents"] < 0 else "in"  # een regel geldt alleen in dezelfde richting
            c.execute("INSERT INTO rules(pattern, field, sign, category_id, priority) VALUES (?,?,?,?,10)",
                      (rule_pattern.strip(), rule_field, sign, cid))
    if remember and cid:
        n = categorize.apply_all(only_uncategorized=True)
        msg = f"Opgeslagen en regel aangemaakt ({n} andere transactie(s) meteen gecategoriseerd)"
    return go(request, terug or "transacties", msg)


@app.post("/transacties/{tx_id}/splits")
def split_add(request: Request, tx_id: int, amount: str = Form(...), category_id: str = Form(""), note: str = Form("")):
    t = db.q1("SELECT amount_cents FROM transactions WHERE id = ?", (tx_id,))
    cents = budget.parse_euro(amount)
    if not t or not cents:
        return go(request, f"transacties/{tx_id}", "Ongeldig bedrag")
    cents = -abs(cents) if t["amount_cents"] < 0 else abs(cents)
    if category_id:
        cat = db.q1("SELECT name, grp FROM categories WHERE id = ?", (int(category_id),))
        if cat and not categorize.fits(cat["grp"], t["amount_cents"]):
            return go(request, f"transacties/{tx_id}", f"{cat['name']} past niet bij deze betaling.")
    with db.tx() as c:
        c.execute("INSERT INTO tx_splits(transaction_id, amount_cents, category_id, note) VALUES (?,?,?,?)",
                  (tx_id, cents, int(category_id) if category_id else None, note))
    return go(request, f"transacties/{tx_id}?gesplitst=1", "Deel toegevoegd")


@app.post("/transacties/{tx_id}/splits/{split_id}/verwijder")
def split_delete(request: Request, tx_id: int, split_id: int):
    with db.tx() as c:
        c.execute("DELETE FROM tx_splits WHERE id = ? AND transaction_id = ?", (split_id, tx_id))
    return go(request, f"transacties/{tx_id}")


@app.post("/transacties/{tx_id}/afrekening")
def tx_as_settlement(request: Request, tx_id: int):
    t = db.q1("SELECT * FROM transactions WHERE id = ?", (tx_id,))
    cat = db.category_by_name("Afrekening partner")
    with db.tx() as c:
        c.execute("DELETE FROM settlements WHERE transaction_id = ?", (tx_id,))
        c.execute("INSERT INTO settlements(date, amount_cents, note, transaction_id) VALUES (?,?,?,?)",
                  (t["booking_date"], t["amount_cents"], t["counterparty"] or "Overschrijving", tx_id))
        c.execute("UPDATE transactions SET category_id = ?, category_manual = 1, my_share = NULL WHERE id = ?",
                  (cat["id"], tx_id))
    return go(request, "delen", "Geregistreerd als afrekening")


# --- Loondag ---------------------------------------------------------------------------

@app.get("/loondag", response_class=HTMLResponse)
def payday(request: Request):
    p = budget.period_for()
    return render(request, "payday.html", p=p, plan=budget.plan(), pp=budget.pot_plan(p),
                  checklist=budget.payday_checklist(p), gf=budget.guiltfree(p))


@app.post("/loondag/plan")
async def payday_plan(request: Request):
    form = await request.form()
    for k in ("salary", "bijdrage", "eigenvast", "kids", "doelen", "beleggen", "guiltfree"):
        if k in form:
            db.set_setting(f"plan_{k}_cents", budget.parse_euro(form[k]) or 0)
    return go(request, "loondag", "Loonverdeling opgeslagen")


@app.post("/loondag/verdeel")
async def payday_distribute(request: Request):
    form = await request.form()
    today = date.today().isoformat()
    n = 0
    with db.tx() as c:
        for k, v in form.items():
            if not k.startswith("pot_"):
                continue
            cents = budget.parse_euro(v)
            if cents:
                c.execute("INSERT INTO pot_moves(pot_id, date, amount_cents, note) VALUES (?,?,?,?)",
                          (int(k[4:]), today, cents, "Loondag"))
                n += 1
    return go(request, "loondag", f"{n} potje(s) aangevuld")


# --- Potjes -----------------------------------------------------------------------------

@app.get("/potjes", response_class=HTMLResponse)
def pots_page(request: Request, edit: int | None = None):
    pp = budget.pot_plan()
    pot = db.q1("SELECT * FROM pots WHERE id = ?", (edit,)) if edit else None
    moves = db.q("""SELECT m.*, p.name, p.icon FROM pot_moves m JOIN pots p ON p.id = m.pot_id
                    ORDER BY m.date DESC, m.id DESC LIMIT 40""")
    return render(request, "pots.html", pp=pp, pot=pot, edit=edit, moves=moves, savings=budget.savings_balance())


@app.post("/potjes")
def pot_save(request: Request, pot_id: str = Form(""), name: str = Form(...), icon: str = Form(""),
             target: str = Form(""), target_date: str = Form(""), monthly: str = Form(""),
             priority: int = Form(50), bucket: str = Form("doelen")):
    vals = (name.strip(), icon.strip(), budget.parse_euro(target), target_date or None,
            budget.parse_euro(monthly), priority, bucket)
    with db.tx() as c:
        if pot_id:
            c.execute("UPDATE pots SET name=?, icon=?, target_cents=?, target_date=?, monthly_cents=?, priority=?, bucket=? WHERE id=?",
                      (*vals, int(pot_id)))
        else:
            c.execute("INSERT INTO pots(name, icon, target_cents, target_date, monthly_cents, priority, bucket) VALUES (?,?,?,?,?,?,?)", vals)
    return go(request, "potjes", "Potje opgeslagen")


@app.post("/potjes/{pot_id}/beweging")
def pot_move(request: Request, pot_id: int, amount: str = Form(...), richting: str = Form("in"),
             note: str = Form(""), naar: str = Form("")):
    cents = abs(budget.parse_euro(amount) or 0)
    if not cents:
        return go(request, "potjes", "Ongeldig bedrag")
    today = date.today().isoformat()
    with db.tx() as c:
        if richting == "naar" and naar:
            c.execute("INSERT INTO pot_moves(pot_id, date, amount_cents, note) VALUES (?,?,?,?)", (pot_id, today, -cents, note or "Verplaatst"))
            c.execute("INSERT INTO pot_moves(pot_id, date, amount_cents, note) VALUES (?,?,?,?)", (int(naar), today, cents, note or "Verplaatst"))
        elif richting == "toewijzen":
            c.execute("INSERT INTO pot_moves(pot_id, date, amount_cents, note) VALUES (?,?,?,?)",
                      (pot_id, today, cents, "Toegewezen"))
        else:
            c.execute("INSERT INTO pot_moves(pot_id, date, amount_cents, note) VALUES (?,?,?,?)",
                      (pot_id, today, cents if richting == "in" else -cents, note))
    return go(request, "potjes", "Bijgewerkt")


@app.post("/potjes/{pot_id}/archiveer")
def pot_archive(request: Request, pot_id: int):
    with db.tx() as c:
        c.execute("UPDATE pots SET archived = 1 WHERE id = ?", (pot_id,))
    return go(request, "potjes", "Potje gearchiveerd")


@app.post("/potjes/beweging/{move_id}/verwijder")
def pot_move_delete(request: Request, move_id: int):
    with db.tx() as c:
        c.execute("DELETE FROM pot_moves WHERE id = ? AND transaction_id IS NULL", (move_id,))
    return go(request, "potjes")


# --- Delen met partner ----------------------------------------------------------------

@app.get("/delen", response_class=HTMLResponse)
def share_page(request: Request):
    cands = db.q(
        """SELECT t.*, c.icon, c.name AS cat_name, c.grp, a.role FROM transactions t JOIN accounts a ON a.id = t.account_id
           LEFT JOIN categories c ON c.id = t.category_id
           WHERE a.role IN ('persoonlijk','krediet') AND t.amount_cents < 0
             AND (c.grp IS NULL OR c.grp = 'variabel') AND t.booking_date >= date('now', '-45 day')
           ORDER BY t.booking_date DESC LIMIT 60"""
    )
    groups = categories_grouped()
    return render(request, "share.html", balance=budget.partner_balance(), items=budget.partner_items(),
                  candidates=cands, groups=groups)


@app.post("/delen/markeer")
async def share_mark(request: Request):
    form = await request.form()
    ids = [int(v) for k, v in form.multi_items() if k == "tx"]
    share = budget.default_share()
    with db.tx() as c:
        for i in ids:
            c.execute("UPDATE transactions SET my_share = ? WHERE id = ?", (share, i))
    return go(request, "delen", f"{len(ids)} betaling(en) gedeeld")


@app.post("/delen/partner")
def share_partner_add(request: Request, description: str = Form(...), amount: str = Form(...),
                      datum: str = Form(""), my_share: str = Form("50"), category_id: str = Form("")):
    cents = abs(budget.parse_euro(amount) or 0)
    if not cents:
        return go(request, "delen", "Ongeldig bedrag")
    try:
        share = max(0.0, min(1.0, float(my_share.replace(",", ".")) / 100))
    except ValueError:
        share = budget.default_share()
    with db.tx() as c:
        c.execute("INSERT INTO partner_expenses(date, description, amount_cents, my_share, category_id) VALUES (?,?,?,?,?)",
                  (datum or date.today().isoformat(), description, cents, share, int(category_id) if category_id else None))
    return go(request, "delen", "Toegevoegd")


@app.post("/delen/afrekenen")
def share_settle(request: Request, amount: str = Form(""), note: str = Form("")):
    bal = budget.partner_balance()
    cents = budget.parse_euro(amount) if amount else bal
    if not cents:
        return go(request, "delen", "Niets af te rekenen")
    # Positief = partner betaalt mij; we bewaren met hetzelfde teken als het saldo
    cents = abs(cents) if bal >= 0 else -abs(cents)
    with db.tx() as c:
        c.execute("INSERT INTO settlements(date, amount_cents, note) VALUES (?,?,?)",
                  (date.today().isoformat(), cents, note or "Afrekening"))
    return go(request, "delen", "Afrekening geregistreerd")


@app.post("/delen/{kind}/{item_id}/verwijder")
def share_delete(request: Request, kind: str, item_id: int):
    with db.tx() as c:
        if kind == "ik":
            c.execute("UPDATE transactions SET my_share = NULL WHERE id = ?", (item_id,))
        elif kind == "partner":
            c.execute("DELETE FROM partner_expenses WHERE id = ?", (item_id,))
        elif kind == "afrekening":
            c.execute("DELETE FROM settlements WHERE id = ?", (item_id,))
    return go(request, "delen")


# --- Bank --------------------------------------------------------------------------------

@app.post("/bank/koppel", response_class=HTMLResponse)
def bank_connect(request: Request):
    try:
        url = sync.start_connect()
    except Exception as e:  # noqa: BLE001
        log.exception("Koppeling starten mislukt")
        return go(request, "instellingen", f"Koppelen mislukt: {e}")
    return render(request, "connect.html", url=url)


@app.get("/bank/terug", response_class=HTMLResponse)
def bank_return_form(request: Request, code: str = "", state: str = ""):
    if code:
        return bank_return(request, code, state)
    return render(request, "connect.html", url=None)


@app.post("/bank/terug")
def bank_return_post(request: Request, plak: str = Form("")):
    code, state = sync.extract_code(plak)
    if not code:
        return go(request, "bank/terug", "Geen code gevonden in wat je plakte")
    return bank_return(request, code, state)


def bank_return(request: Request, code: str, state: str | None):
    try:
        n = sync.finish_connect(code, state or None)
    except Exception as e:  # noqa: BLE001
        log.exception("Koppeling afronden mislukt")
        return go(request, "instellingen", f"Koppelen mislukt: {e}")
    threading.Thread(target=sync.sync_all, daemon=True).start()
    return go(request, "instellingen", f"Gekoppeld: {n} rekening(en). Transacties worden nu opgehaald…")


@app.post("/bank/sync")
def bank_sync(request: Request):
    msg = sync.sync_all()
    return go(request, request.query_params.get("terug", ""), msg)


# --- Instellingen ---------------------------------------------------------------------

@app.get("/instellingen", response_class=HTMLResponse)
def settings_page(request: Request):
    s = {r["key"]: r["value"] for r in db.q("SELECT * FROM settings")}
    log_rows = db.q("SELECT * FROM sync_log ORDER BY id DESC LIMIT 5")
    return render(request, "settings.html", s=s, accounts=budget.accounts(), consent=sync.consent_info(),
                  configured=eb.is_configured(), key_present=eb.key_path().exists(), log_rows=log_rows,
                  loans=budget.loan_status(), default_redirect=sync.default_redirect_url(),
                  iban_suggestions=manual.iban_suggestions(), ts=tailnet.status(),
                  via_tailscale=bool(request.headers.get("Tailscale-User-Login")))


@app.post("/instellingen/tailscale")
def settings_tailscale(request: Request, hostname: str = Form("financien")):
    if not tailnet.available():
        return go(request, "instellingen", "Tailscale zit niet in deze versie van de add-on")
    s = tailnet.connect(hostname)
    if s["state"] == "Running":
        return go(request, "instellingen", "Verbonden met Tailscale")
    if s["auth_url"]:
        return go(request, "instellingen", "Open de aanmeldlink om de app toe te voegen aan je Tailscale-netwerk")
    return go(request, "instellingen", "Tailscale start op, vernieuw zo meteen")


@app.post("/instellingen/tailscale/vernieuw")
def settings_tailscale_refresh(request: Request):
    if tailnet.enabled() and not tailnet.daemon_running():
        tailnet.start_daemon()
    s = tailnet.ensure_serve()
    return go(request, "instellingen", "Klaar: je eigen adres werkt" if s.get("serve_ok") else "Bijgewerkt")


@app.post("/instellingen/tailscale/gebruikers")
def settings_tailscale_users(request: Request, users: str = Form("")):
    clean = ",".join(u.strip().lower() for u in users.replace(";", ",").split(",") if u.strip())
    if request.headers.get("Tailscale-User-Login") and clean and \
            request.headers["Tailscale-User-Login"].lower() not in clean.split(","):
        return go(request, "instellingen", "Je kan jezelf niet buitensluiten")
    db.set_setting("tailscale_users", clean)
    return go(request, "instellingen", "Opgeslagen")


@app.post("/instellingen/tailscale/uit")
def settings_tailscale_off(request: Request):
    if request.headers.get("Tailscale-User-Login"):
        return go(request, "instellingen", "Koppel los via Home Assistant, niet via het Tailscale-adres zelf")
    tailnet.disconnect()
    return go(request, "instellingen", "Tailscale losgekoppeld")


@app.get("/manifest.webmanifest")
def manifest():
    return JSONResponse({
        "name": "Financiën", "short_name": "Financiën", "lang": "nl-BE",
        "start_url": "./", "scope": "./", "display": "standalone",
        "background_color": "#faf7ef", "theme_color": "#faf7ef",
        "icons": [
            {"src": "static/icons/icon-192.png", "sizes": "192x192", "type": "image/png"},
            {"src": "static/icons/icon-512.png", "sizes": "512x512", "type": "image/png"},
            {"src": "static/icons/maskable-512.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable"},
        ],
    }, media_type="application/manifest+json")


@app.post("/instellingen/bank")
async def settings_bank(request: Request, app_id: str = Form(""), redirect_url: str = Form(""),
                        aspsp_name: str = Form(""), key: UploadFile | None = File(None)):
    if app_id.strip():
        db.set_setting("eb_app_id", app_id.strip())
    if redirect_url.strip():
        db.set_setting("eb_redirect_url", redirect_url.strip())
    if aspsp_name.strip():
        db.set_setting("eb_aspsp_name", aspsp_name.strip())
    if key is not None and key.filename:
        data = await key.read()
        if b"PRIVATE KEY" not in data:
            return go(request, "instellingen", "Dit lijkt geen geldige .pem-sleutel")
        kp = eb.key_path()
        kp.parent.mkdir(parents=True, exist_ok=True)
        kp.write_bytes(data)
        os.chmod(kp, 0o600)
    return go(request, "instellingen", "Bankinstellingen opgeslagen")


@app.post("/instellingen/bank/test")
def settings_bank_test(request: Request):
    try:
        info = eb.Client().application()
        name = info.get("name", "?")
        active = "actief" if info.get("active") else "niet actief"
        return go(request, "instellingen", f"Verbinding OK: app '{name}' ({active})")
    except Exception as e:  # noqa: BLE001
        return go(request, "instellingen", f"Test mislukt: {e}")


@app.get("/instellingen/banken", response_class=HTMLResponse)
def settings_banks(request: Request, zoek: str = ""):
    try:
        banks = eb.Client().aspsps(db.get_setting("eb_aspsp_country", "BE"))
    except Exception as e:  # noqa: BLE001
        return go(request, "instellingen", f"Banken ophalen mislukt: {e}")
    if zoek:
        banks = [b for b in banks if zoek.lower() in (b.get("name") or "").lower()]
    banks.sort(key=lambda b: (b.get("name") or "").lower())
    return render(request, "banks.html", banks=banks, zoek=zoek, current=db.get_setting("eb_aspsp_name"))


@app.post("/instellingen/rekening/{acc_id}")
def settings_account(request: Request, acc_id: int, display_name: str = Form(""), role: str = Form("persoonlijk"),
                     share: str = Form("100"), hidden: str = Form("")):
    try:
        sh = max(0.0, min(1.0, float(share.replace(",", ".")) / 100))
    except ValueError:
        sh = 1.0
    with db.tx() as c:
        c.execute("UPDATE accounts SET display_name = ?, role = ?, share = ?, hidden = ? WHERE id = ?",
                  (display_name.strip(), role, sh, 1 if hidden else 0, acc_id))
    categorize.apply_all(only_uncategorized=False)
    return go(request, "instellingen", "Rekening bijgewerkt")


@app.post("/instellingen/handmatig")
def settings_manual_add(request: Request, display_name: str = Form(""), iban: str = Form(""),
                        saldo: str = Form(""), role: str = Form("spaar")):
    cents = budget.parse_euro(saldo)
    if cents is None:
        return go(request, "instellingen", "Vul het huidige saldo in, bv. 1234,56")
    if role not in ("spaar", "kids", "overig"):
        role = "spaar"
    try:
        manual.create(display_name.strip() or "Spaarrekening", iban, cents, role)
    except ValueError as e:
        return go(request, "instellingen", str(e))
    try:
        sensors.publish()
    except Exception:  # noqa: BLE001
        log.exception("Sensoren publiceren mislukt")
    return go(request, "instellingen", "Rekening toegevoegd. Het saldo volgt nu je overschrijvingen.")


@app.post("/instellingen/handmatig/{acc_id}/saldo")
def settings_manual_balance(request: Request, acc_id: int, saldo: str = Form("")):
    cents = budget.parse_euro(saldo)
    if cents is None:
        return go(request, "instellingen", "Vul het saldo in, bv. 1234,56")
    manual.set_balance(acc_id, cents)
    return go(request, "instellingen", "Saldo bijgewerkt")


@app.post("/instellingen/algemeen")
def settings_general(request: Request, partner_name: str = Form(""), partner_iban: str = Form(""),
                     period_start_day: str = Form("1"), sync_hours: str = Form("7,19"),
                     partner_my_share: str = Form(""), review_from: str = Form("")):
    db.set_setting("partner_name", partner_name.strip() or "Partner")
    try:
        db.set_setting("review_from", date.fromisoformat(review_from).isoformat() if review_from.strip() else "")
    except ValueError:
        pass
    if partner_my_share.strip().isdigit():
        db.set_setting("partner_my_share", max(0, min(100, int(partner_my_share))))
    db.set_setting("partner_iban", categorize.norm_iban(partner_iban))
    try:
        db.set_setting("period_start_day", max(1, min(28, int(period_start_day))))
    except ValueError:
        pass
    hours = [h for h in sync_hours.replace(" ", "").split(",") if h.isdigit() and 0 <= int(h) <= 23][:4]
    db.set_setting("sync_hours", ",".join(hours) or "7,19")
    categorize.apply_all(only_uncategorized=False)
    return go(request, "instellingen", "Opgeslagen")


@app.post("/instellingen/lening")
async def settings_loan(request: Request, name: str = Form("Hypotheek"), share: str = Form("50"),
                        file: UploadFile = File(...)):
    data = await file.read()
    try:
        if file.filename.lower().endswith(".pdf"):
            ref, rows = loans.parse_pdf(data)
        else:
            ref, rows = None, loans.parse_csv(data)
        existing = db.q1("SELECT id FROM loans WHERE name = ?", (name,))
        loans.save_loan(name, float(share.replace(",", ".")) / 100, rows, ref, existing["id"] if existing else None)
    except Exception as e:  # noqa: BLE001
        return go(request, "instellingen", f"Inlezen mislukt: {e}")
    return go(request, "instellingen", f"Aflossingstabel ingelezen ({len(rows)} vervaldagen)")


@app.post("/instellingen/lening/{loan_id}/verwijder")
def settings_loan_delete(request: Request, loan_id: int):
    with db.tx() as c:
        c.execute("DELETE FROM loans WHERE id = ?", (loan_id,))
    return go(request, "instellingen", "Lening verwijderd")


@app.post("/instellingen/startbestand")
async def settings_startfile(request: Request, file: UploadFile = File(...)):
    try:
        done = startconfig.load(await file.read())
    except Exception as e:  # noqa: BLE001
        return go(request, "instellingen", f"Startbestand inlezen mislukt: {e}")
    return go(request, "instellingen", "Ingeladen: " + ", ".join(done))


@app.get("/instellingen/categorieen", response_class=HTMLResponse)
def settings_categories(request: Request):
    return render(request, "categories.html", groups=categories_grouped())


@app.post("/instellingen/categorieen")
async def settings_categories_save(request: Request):
    form = await request.form()
    with db.tx() as c:
        for k, v in form.items():
            if k.startswith("budget_"):
                c.execute("UPDATE categories SET budget_cents = ? WHERE id = ?", (budget.parse_euro(v), int(k[7:])))
        if form.get("new_name"):
            c.execute("INSERT OR IGNORE INTO categories(name, grp, icon, sort) VALUES (?,?,?,45)",
                      (form["new_name"].strip(), form.get("new_grp", "variabel"), form.get("new_icon", "").strip()))
    return go(request, "instellingen/categorieen", "Opgeslagen")


@app.get("/instellingen/regels", response_class=HTMLResponse)
def settings_rules(request: Request):
    rows = db.q("""SELECT r.*, c.name AS cat_name, c.icon FROM rules r JOIN categories c ON c.id = r.category_id
                   ORDER BY r.builtin, c.sort, r.pattern""")
    return render(request, "rules.html", rules=rows, groups=categories_grouped())


@app.post("/instellingen/regels")
def settings_rules_add(request: Request, pattern: str = Form(...), category_id: int = Form(...),
                       sign: str = Form("alle"), field: str = Form("tekst")):
    cat = db.q1("SELECT grp FROM categories WHERE id = ?", (category_id,))
    sign = categorize.sign_for(cat["grp"] if cat else None, sign)
    with db.tx() as c:
        c.execute("INSERT INTO rules(pattern, field, sign, category_id, priority) VALUES (?,?,?,?,10)",
                  (pattern.strip(), field, sign, category_id))
    n = categorize.apply_all(only_uncategorized=True)
    return go(request, "instellingen/regels", f"Regel toegevoegd ({n} transactie(s) gecategoriseerd)")


@app.post("/instellingen/regels/{rule_id}/verwijder")
def settings_rules_delete(request: Request, rule_id: int):
    with db.tx() as c:
        c.execute("DELETE FROM rules WHERE id = ?", (rule_id,))
    return go(request, "instellingen/regels", "Regel verwijderd")


@app.post("/instellingen/hercategoriseer")
def settings_recategorize(request: Request):
    n = categorize.apply_all(only_uncategorized=False)
    return go(request, "instellingen/regels", f"{n} transactie(s) opnieuw gecategoriseerd")
