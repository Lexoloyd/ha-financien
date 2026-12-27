import json
import os
import sys
from datetime import date, timedelta
from pathlib import Path

import httpx
import pytest

ROOT = Path(__file__).resolve().parents[1] / "financien"
sys.path.insert(0, str(ROOT))
os.environ["FINANCE_DEV"] = "1"

from app import budget, categorize, db, eb, loans, startconfig, sync  # noqa: E402


@pytest.fixture(autouse=True)
def fresh_db(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DATA_DIR", tmp_path)
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "t.db")
    db.reset_connection()
    db.init()
    yield
    db.reset_connection()


def add_account(role="persoonlijk", share=1.0, iban="BE01", name="Zicht", balance=0):
    with db.tx() as c:
        cur = c.execute(
            "INSERT INTO accounts(uid, iban, name, display_name, role, share, balance_cents) VALUES (?,?,?,?,?,?,?)",
            (f"uid-{iban}", iban, name, name, role, share, balance),
        )
        return cur.lastrowid


def add_tx(acc, amount, cp="", desc="", d=None, iban=""):
    d = d or date.today().isoformat()
    with db.tx() as c:
        cur = c.execute(
            "INSERT INTO transactions(account_id, ext_id, booking_date, amount_cents, counterparty, counterparty_iban, description) VALUES (?,?,?,?,?,?,?)",
            (acc, f"{acc}-{amount}-{cp}-{desc}-{d}", d, amount, cp, iban, desc),
        )
        return cur.lastrowid


def cat(name):
    return db.category_by_name(name)["id"]


# --- Enable Banking parsing ---------------------------------------------------

def test_parse_transaction_debit_and_credit():
    t = eb.parse_transaction({
        "entry_reference": "A1", "status": "BOOK", "booking_date": "2026-12-01",
        "transaction_amount": {"currency": "EUR", "amount": "12.34"}, "credit_debit_indicator": "DBIT",
        "creditor": {"name": "COLRUYT GENT"}, "creditor_account": {"iban": "BE11 2222"},
        "remittance_information": ["Betaling Bancontact"],
    })
    assert t["amount_cents"] == -1234 and t["counterparty"] == "COLRUYT GENT" and t["counterparty_iban"] == "BE112222"
    t = eb.parse_transaction({
        "status": "BOOK", "booking_date": "2026-12-02", "transaction_amount": {"amount": "2000.00"},
        "credit_debit_indicator": "CRDT", "debtor": {"name": "WERKGEVER NV"}, "remittance_information": ["LOON NOV"],
    })
    assert t["amount_cents"] == 200000 and t["ext_id"].startswith("h:")
    assert eb.parse_transaction({"status": "PDNG", "booking_date": "2026-12-02", "transaction_amount": {"amount": "1"}}) is None


def test_pick_balance_prefers_available():
    cents, _ = eb.pick_balance([
        {"balance_type": "CLBD", "balance_amount": {"amount": "10.00"}},
        {"balance_type": "ITAV", "balance_amount": {"amount": "12.50"}},
    ])
    assert cents == 1250


# --- Categoriseren ------------------------------------------------------------

def test_rules_and_internal_transfers():
    me = add_account("persoonlijk", iban="BE01")
    add_account("gezamenlijk", 0.5, iban="BE02", name="Gezamenlijk")
    add_account("spaar", iban="BE03", name="Spaar")
    db.set_setting("partner_iban", "BE99")
    t1 = add_tx(me, -2500, "COLRUYT LAAGSTE PRIJZEN")
    t2 = add_tx(me, -150000, "Mezelf", iban="BE02")
    t3 = add_tx(me, -30000, "Mezelf", iban="BE03")
    t4 = add_tx(me, 5000, "Partner", iban="BE99")
    t5 = add_tx(me, 250000, "WERKGEVER", "LOON DECEMBER")
    t6 = add_tx(me, -999, "SPOTIFY P1234")
    categorize.apply_all()
    got = {r["id"]: r["category_id"] for r in db.q("SELECT id, category_id FROM transactions")}
    assert got[t1] == cat("Boodschappen")
    assert got[t2] == cat("Bijdrage gezamenlijke rekening")
    assert got[t3] == cat("Sparen")
    assert got[t4] == cat("Afrekening partner")
    assert got[t5] == cat("Loon")
    assert got[t6] == cat("Abonnementen")


def test_user_rule_beats_builtin():
    me = add_account()
    t = add_tx(me, -5000, "IKEA GENT")
    with db.tx() as c:
        c.execute("INSERT INTO rules(pattern, category_id, priority) VALUES ('IKEA', ?, 10)", (cat("Kids"),))
    categorize.apply_all()
    assert db.q1("SELECT category_id FROM transactions WHERE id = ?", (t,))[0] == cat("Kids")


# --- Budget ------------------------------------------------------------------

def test_guiltfree_counts_only_my_variable_spending():
    db.set_setting("plan_guiltfree_cents", 10000)
    me = add_account("persoonlijk", iban="BE01")
    joint = add_account("gezamenlijk", 0.5, iban="BE02", name="Gezamenlijk")
    add_tx(me, -2000, "PIZZA HUT")                 # variabel, telt
    shared = add_tx(me, -4000, "IKEA")             # gedeeld 50% -> telt 20
    add_tx(me, -999, "NETFLIX")                    # vast, telt niet
    add_tx(joint, -10000, "COLRUYT")              # gezamenlijk, telt niet voor guilt-free
    trip = add_tx(me, -50000, "RYANAIR")           # uit potje, telt niet
    with db.tx() as c:
        c.execute("UPDATE transactions SET my_share = 0.5 WHERE id = ?", (shared,))
        c.execute("INSERT INTO pots(name) VALUES ('Reis')")
        c.execute("UPDATE transactions SET pot_id = 1 WHERE id = ?", (trip,))
    categorize.apply_all()
    p = budget.period_for()
    gf = budget.guiltfree(p)
    assert gf["spent"] == 2000 + 2000 + 0  # RYANAIR is niet gecategoriseerd maar uit potje
    assert gf["remaining"] == 6000
    spend = {s["name"]: s["spent"] for s in budget.spending_by_category(p)}
    assert spend["Boodschappen"] == 5000      # helft van de gezamenlijke rekening
    assert spend["Abonnementen"] == 999


def test_guiltfree_keeps_unknown_and_card_statement_apart():
    db.set_setting("plan_guiltfree_cents", 10000)
    me = add_account("persoonlijk", iban="BE01")
    add_tx(me, -2000, "PIZZA HUT")                       # variabel, telt
    add_tx(me, -3000, "ONBEKENDE WINKEL")                # niet ingedeeld, apart
    add_tx(me, -40000, "AFREKENING KAART MASTERCARD")    # kredietkaart te splitsen, apart
    categorize.apply_all()
    gf = budget.guiltfree(budget.period_for())
    assert gf["spent"] == 2000
    assert gf["pending"] == 3000 + 40000
    assert gf["remaining"] == 8000


def test_upcoming_bills_and_balance_history():
    from datetime import timedelta
    today = date.today()
    p = budget.period_for(today)
    me = add_account("persoonlijk", iban="BE01", balance=100000)
    prev_day = budget.add_months(p.start, -1) + timedelta(days=min(3, (p.end - p.start).days - 1))
    with db.tx() as c:
        c.execute("INSERT INTO transactions(account_id, booking_date, amount_cents, counterparty, description, category_id, ext_id) "
                  "VALUES (?,?,?,?,?,?,?)", (me, prev_day.isoformat(), -4500, "TELECOMBEDRIJF", "abonnement", cat("Internet & GSM"), "x1"))
    bills = budget.upcoming_bills(p, today)
    due = budget.add_months(prev_day, 1)
    if due < p.end and due >= today:
        assert bills and bills[0]["who"] == "TELECOMBEDRIJF" and bills[0]["amount"] == 4500
    hist = budget.balance_history(10, today)
    assert hist["has"] and hist["points"][-1]["cents"] == 100000 and len(hist["points"]) == 11


def test_donut_paths():
    from app import charts
    arcs = charts.donut([300, 0, 100])
    assert arcs[0].startswith("M") and arcs[1] == "" and arcs[2].endswith("Z")


def test_default_share_from_setting():
    db.set_setting("partner_my_share", 60)
    assert budget.default_share() == 0.6
    me = add_account()
    t = add_tx(me, -10000, "RESTAURANT")
    with db.tx() as c:
        c.execute("UPDATE transactions SET my_share = ? WHERE id = ?", (budget.default_share(), t))
    assert budget.partner_balance() == 4000   # partner betaalt 40% terug
    db.set_setting("partner_my_share", "onzin")
    assert budget.default_share() == 0.5


def test_partner_balance_and_settlement():
    me = add_account()
    t = add_tx(me, -6000, "RESTAURANT")
    with db.tx() as c:
        c.execute("UPDATE transactions SET my_share = 0.5 WHERE id = ?", (t,))
        c.execute("INSERT INTO partner_expenses(date, description, amount_cents, my_share) VALUES (?,?,?,?)",
                  (date.today().isoformat(), "Ikea", 2000, 0.5))
    assert budget.partner_balance() == 3000 - 1000
    with db.tx() as c:
        c.execute("INSERT INTO settlements(date, amount_cents) VALUES (?, ?)", (date.today().isoformat(), 2000))
    assert budget.partner_balance() == 0


def test_splits_override_category():
    me = add_account()
    t = add_tx(me, -10000, "AFREKENING KREDIETKAART")
    categorize.apply_all()
    with db.tx() as c:
        c.execute("INSERT INTO tx_splits(transaction_id, amount_cents, category_id) VALUES (?,?,?)",
                  (t, -3000, cat("Restaurant & takeaway")))
    spend = {s["name"]: s["spent"] for s in budget.spending_by_category(budget.period_for())}
    assert spend["Restaurant & takeaway"] == 3000
    assert spend["Kredietkaart (te splitsen)"] == 7000


def test_period_start_day():
    db.set_setting("period_start_day", 25)
    p = budget.period_for(date(2026, 12, 19))
    assert p.start == date(2026, 11, 25) and p.end == date(2026, 12, 25)
    p = budget.period_for(date(2026, 12, 26))
    assert p.start == date(2026, 12, 25)


def test_pot_plan_priority_and_shortfall():
    add_account("spaar", iban="BE03", balance=200000)
    db.set_setting("plan_doelen_cents", 30000)
    today = date.today()
    soon = budget.add_months(today, 3).isoformat()
    with db.tx() as c:
        c.execute("INSERT INTO pots(name, target_cents, target_date, priority) VALUES ('Reis', 100000, ?, 1)", (soon,))
        c.execute("INSERT INTO pots(name, target_cents, target_date, priority) VALUES ('Badkamer', 500000, ?, 2)",
                  (budget.add_months(today, 60).isoformat(),))
        c.execute("INSERT INTO pots(name, monthly_cents, bucket, priority) VALUES ('Jaarlijks', 15000, 'vast', 3)")
    pp = budget.pot_plan()
    rows = {r["name"]: r for r in pp["rows"]}
    assert rows["Reis"]["need"] == 33400            # 1000 / 3 maanden, afgerond naar boven
    assert rows["Reis"]["suggest"] == 30000          # begrensd door het doelenbudget
    assert rows["Badkamer"]["suggest"] == 0          # lagere prioriteit, budget op
    assert pp["shortfall"] > 0
    assert rows["Jaarlijks"]["suggest"] == 15000
    assert pp["unassigned"] == 200000
    assert budget.plan()["reserve"] == 15000


# --- Lening ------------------------------------------------------------------

SAMPLE = """WOONKREDIET - AFLOSSINGSTABEL
NR. VAN HET VOORSCHOT\xa0:\xa0000-0000000-00
001 01/12/2019 99.000,00 1.000,00 100,00 1.100,00
002 01/01/2020 98.000,00 1.000,00 99,00 1.099,00
003 01/01/2099 0,00 98.000,00 1,00 98.001,00
"""


def test_loan_parse_and_status():
    ref, rows = loans.parse_text(SAMPLE)
    assert ref == "000-0000000-00" and len(rows) == 3
    lid = loans.save_loan("Hypotheek", 0.5, rows, ref)
    st = budget.loan_status(date(2025, 1, 1))[0]
    assert st["id"] == lid and st["principal"] == 10000000 and st["balance"] == 9800000
    assert st["my_balance"] == 4900000 and st["paid_pct"] == 2.0 and st["payments_left"] == 1


# --- Startbestand ------------------------------------------------------------

def test_startconfig():
    cfg = {
        "settings": {"partner_name": "Sam", "period_start_day": 25},
        "plan": {"salary": 2000, "guiltfree": 100.5},
        "pots": [{"name": "Reis", "target": 1000, "target_date": "2030-01-01", "priority": 1, "start_balance": 250}],
        "budgets": {"Boodschappen": 250},
        "rules": [{"pattern": "KINDEROPVANG X", "category": "Kinderopvang", "sign": "uit"}],
        "loans": [{"name": "Hypotheek", "share": 0.5, "schedule": [[1, "2019-12-01", 990, 10, 1], [2, "2020-01-01", 980, 10, 1]]}],
    }
    done = startconfig.load(json.dumps(cfg))
    assert db.get_setting("partner_name") == "Sam"
    assert db.get_int("plan_guiltfree_cents") == 10050
    assert budget.pots()[0]["balance"] == 25000
    assert db.category_by_name("Boodschappen")["budget_cents"] == 25000
    assert budget.loan_status()[0]["principal"] == 100000
    assert any("lening" in d for d in done)
    startconfig.load(json.dumps(cfg))  # twee keer inladen maakt geen dubbels
    assert len(budget.pots()) == 1 and len(db.q("SELECT * FROM loans")) == 1


# --- Enable Banking flow met nep-API --------------------------------------------

@pytest.fixture
def eb_key(tmp_path):
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import rsa

    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    pem = key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption())
    (tmp_path / "enablebanking.pem").write_bytes(pem)
    db.set_setting("eb_app_id", "app-123")
    db.set_setting("eb_redirect_url", "https://ha.example.ts.net/local/finance/callback.html")
    return key


def fake_api():
    calls = []

    def handler(request: httpx.Request):
        import jwt as pyjwt

        hdr = pyjwt.get_unverified_header(request.headers["Authorization"].split()[1])
        assert hdr["kid"] == "app-123" and hdr["alg"] == "RS256"
        calls.append((request.method, request.url.path))
        path = request.url.path
        if path == "/aspsps":
            return httpx.Response(200, json={"aspsps": [{"name": "BNP Paribas Fortis", "country": "BE", "maximum_consent_validity": 15552000}]})
        if path == "/auth":
            body = json.loads(request.content)
            assert body["redirect_url"].endswith("/callback.html") and body["aspsp"]["name"] == "BNP Paribas Fortis"
            return httpx.Response(200, json={"url": "https://bank.example/login", "authorization_id": "x"})
        if path == "/sessions":
            return httpx.Response(200, json={
                "session_id": "sess-1",
                "access": {"valid_until": "2027-06-17T00:00:00+00:00"},
                "aspsp": {"name": "BNP Paribas Fortis", "country": "BE"},
                "accounts": [
                    {"uid": "u1", "account_id": {"iban": "BE01"}, "name": "Zichtrekening", "cash_account_type": "CACC"},
                    {"uid": "u2", "account_id": {"iban": "BE03"}, "name": "Spaarrekening", "cash_account_type": "SVGS"},
                ],
            })
        if path.endswith("/balances"):
            return httpx.Response(200, json={"balances": [{"balance_type": "CLBD", "balance_amount": {"amount": "1000.00", "currency": "EUR"}}]})
        if path.endswith("/transactions"):
            if "continuation_key" not in request.url.params:
                return httpx.Response(200, json={"transactions": [
                    {"entry_reference": "e1", "booking_date": date.today().isoformat(), "status": "BOOK",
                     "transaction_amount": {"amount": "25.00"}, "credit_debit_indicator": "DBIT",
                     "creditor": {"name": "DELHAIZE"}}], "continuation_key": "k2"})
            return httpx.Response(200, json={"transactions": [
                {"entry_reference": "e2", "booking_date": date.today().isoformat(), "status": "BOOK",
                 "transaction_amount": {"amount": "300.00"}, "credit_debit_indicator": "DBIT",
                 "creditor": {"name": "Ik"}, "creditor_account": {"iban": "BE03"}}]})
        return httpx.Response(404, json={"message": "nope"})

    return httpx.MockTransport(handler), calls


def test_full_bank_flow(eb_key):
    transport, calls = fake_api()
    client = eb.Client(transport=transport)
    url = sync.start_connect(client)
    assert url == "https://bank.example/login"
    state = db.q1("SELECT state FROM pending_auth")["state"]
    code, st = sync.extract_code(f"https://ha.example.ts.net/local/finance/callback.html?state={state}&code=abc")
    assert code == "abc" and st == state
    assert sync.finish_connect(code, st, client) == 2
    roles = {r["iban"]: r["role"] for r in db.q("SELECT iban, role FROM accounts")}
    assert roles == {"BE01": "persoonlijk", "BE03": "spaar"}
    msg = sync.sync_all(client)
    assert "nieuwe transactie" in msg
    txs = db.q("SELECT t.*, c.name AS cat FROM transactions t LEFT JOIN categories c ON c.id = t.category_id WHERE account_id = 1 ORDER BY amount_cents")
    assert [(t["amount_cents"], t["cat"]) for t in txs] == [(-30000, "Sparen"), (-2500, "Boodschappen")]
    # Tweede sync: geen dubbels
    sync.sync_all(client)
    assert db.q1("SELECT COUNT(*) FROM transactions WHERE account_id = 1")[0] == 2
    assert sync.consent_info()["valid_until"] == "2027-06-17"
    # Onbekende state wordt geweigerd
    with pytest.raises(eb.EBError):
        sync.finish_connect("abc", "verkeerd", client)


# --- Webpagina's ------------------------------------------------------------------

def test_pages_render(eb_key):
    from fastapi.testclient import TestClient

    from app import main

    me = add_account("persoonlijk", iban="BE01", balance=123456)
    add_account("gezamenlijk", 0.5, iban="BE02", name="Gezamenlijk", balance=50000)
    add_account("kids", iban="BE04", name="Kids", balance=99900)
    add_tx(me, -2500, "COLRUYT")
    add_tx(me, -1234, "ONBEKEND")
    startconfig.load(json.dumps({"plan": {"salary": 2500, "guiltfree": 150, "doelen": 300},
                                 "pots": [{"name": "Reis", "target": 1000, "target_date": "2027-04-01"}],
                                 "budgets": {"Boodschappen": 250}}))
    with TestClient(main.app) as client:
        h = {"X-Ingress-Path": "/api/hassio_ingress/abc"}
        for path in ["/", "/transacties", "/transacties?filter=nieuw", "/transacties/1", "/loondag", "/potjes",
                     "/potjes?edit=1", "/delen", "/plan", "/vermogen", "/instellingen", "/instellingen/categorieen", "/instellingen/regels",
                     "/bank/terug"]:
            r = client.get(path, headers=h)
            assert r.status_code == 200, (path, r.text[:500])
            assert '<base href="/api/hassio_ingress/abc/">' in r.text
        r = client.post("/transacties/2", data={"category_id": str(cat("Kids")), "remember": "1",
                                                "rule_pattern": "ONBEKEND", "rule_field": "tekst",
                                                "shared": "1", "my_share": "50"}, headers=h, follow_redirects=False)
        assert r.status_code == 303 and r.headers["location"].startswith("/api/hassio_ingress/abc/transacties")
        assert budget.partner_balance() == 617
        r = client.post("/loondag/verdeel", data={"pot_1": "250,00"}, headers=h, follow_redirects=False)
        assert r.status_code == 303 and budget.pots()[0]["balance"] == 25000
        r = client.post("/delen/partner", data={"description": "Ikea", "amount": "20", "my_share": "50"}, headers=h, follow_redirects=False)
        assert budget.partner_balance() == 617 - 1000
        r = client.get("/", headers=h)
        assert "ben je Partner schuldig" in r.text
        # Schuifregelaar per betaling: 60 % voor mij, 100 = niet gedeeld
        r = client.post("/api/transacties/1/deel", data={"my_share": "60"}, headers=h)
        assert r.status_code == 200 and r.json()["ok"] and r.json()["my_share"] == 60
        assert db.q1("SELECT my_share FROM transactions WHERE id = 1")["my_share"] == 0.6
        r = client.post("/api/transacties/1/deel", data={"my_share": "100"}, headers=h)
        assert db.q1("SELECT my_share FROM transactions WHERE id = 1")["my_share"] is None
        r = client.post("/api/standaardverdeling", data={"my_share": "70"}, headers=h)
        assert r.json()["ok"] and budget.default_share() == 0.7
        r = client.get("/transacties", headers=h)
        assert 'data-share-tx="1"' in r.text


def test_payday_notification_once_per_period(monkeypatch):
    from app import ha

    sent = []
    monkeypatch.setattr(ha, "notify", lambda title, msg, nid="": sent.append((title, nid)))
    db.set_setting("plan_salary_cents", 250000)
    me = add_account()
    add_tx(me, 100000, "WERKGEVER", "LOON")          # deelbetaling: nog geen melding
    categorize.apply_all()
    assert sync.check_payday() is False and not sent
    add_tx(me, 150000, "RVA", "UITKERING")
    categorize.apply_all()
    assert sync.check_payday() is True and sent[0][1] == "financien_loondag"
    assert sync.check_payday() is False and len(sent) == 1


def test_banks_page(eb_key, monkeypatch):
    from fastapi.testclient import TestClient

    from app import main

    monkeypatch.setattr(eb.Client, "aspsps", lambda self, country: [
        {"name": "BNP Paribas Fortis", "psu_types": ["personal"], "maximum_consent_validity": 15552000},
        {"name": "Andere Bank", "psu_types": ["personal", "business"]},
    ])
    with TestClient(main.app) as client:
        r = client.get("/instellingen/banken?zoek=bnp")
        assert r.status_code == 200 and "BNP Paribas Fortis" in r.text and "Andere Bank" not in r.text
        assert "180 dagen" in r.text


def test_manual_savings_account_follows_transfers():
    from datetime import timedelta

    from app import manual

    today = date.today()
    yesterday = (today - timedelta(days=1)).isoformat()
    me = add_account("persoonlijk", iban="BE01")
    add_tx(me, -10000, "MIJN SPAARREKENING", "naar spaar", d=yesterday, iban="BE99 0000 0000 0099")
    add_tx(me, -2500, "COLRUYT")
    sid = manual.create("Spaarrekening", "BE99000000000099", 174949)
    acc = db.q1("SELECT * FROM accounts WHERE id = ?", (sid,))
    # De overschrijving van gisteren zit al in het opgegeven saldo
    assert acc["balance_cents"] == 174949 and acc["role"] == "spaar" and acc["manual"] == 1
    mirrored = db.q("SELECT * FROM transactions WHERE account_id = ?", (sid,))
    assert len(mirrored) == 1 and mirrored[0]["amount_cents"] == 10000
    # De originele overschrijving telt nu als sparen
    assert db.q1("SELECT c.name FROM transactions t JOIN categories c ON c.id = t.category_id "
                 "WHERE t.amount_cents = -10000")["name"] == "Sparen"
    # Morgen: nieuwe overschrijving erbij, afhaling eraf
    tomorrow = (today + timedelta(days=1)).isoformat()
    add_tx(me, -5000, "MIJN SPAARREKENING", "naar spaar", d=tomorrow, iban="BE99000000000099")
    add_tx(me, 2000, "MIJN SPAARREKENING", "terug", d=tomorrow, iban="BE99000000000099")
    assert manual.refresh() == 2
    assert manual.refresh() == 0
    assert db.q1("SELECT balance_cents FROM accounts WHERE id = ?", (sid,))["balance_cents"] == 174949 + 5000 - 2000
    manual.set_balance(sid, 180000)
    assert db.q1("SELECT balance_cents FROM accounts WHERE id = ?", (sid,))["balance_cents"] == 180000 + 3000
    assert budget.savings_balance() == 183000
    with pytest.raises(ValueError):
        manual.create("Dubbel", "BE99 0000 0000 0099", 0)


def test_income_and_costs_stay_apart():
    me = add_account("persoonlijk", iban="BE01")
    refund = add_tx(me, 4500, "LIBERALE MUTUALITEIT", "terugbetaling")
    fee = add_tx(me, -1250, "LIBERALE MUTUALITEIT", "bijdrage")
    shop_refund = add_tx(me, 1999, "BOL.COM", "terugbetaling")
    categorize.apply_all()
    name = lambda i: (db.q1("SELECT c.name FROM transactions t LEFT JOIN categories c ON c.id = t.category_id WHERE t.id = ?", (i,)) or {})["name"]
    assert name(refund) == "Terugbetalingen" and name(fee) == "Ziekenfonds"
    assert name(shop_refund) == "Terugbetalingen"  # geld terug van een winkel, geen Shopping
    # Een oude, verkeerde indeling wordt weggehaald
    with db.tx() as c:
        c.execute("UPDATE transactions SET category_id = ?, category_manual = 1 WHERE id = ?", (cat("Shopping"), shop_refund))
        c.execute("UPDATE transactions SET category_id = ?, category_manual = 1 WHERE id = ?", (cat("Loon"), fee))
    assert categorize.clear_mismatches() == 2
    assert name(shop_refund) is None and name(fee) is None
    assert categorize.fits("variabel", -100) and not categorize.fits("variabel", 100)
    assert categorize.fits("sparen", 100) and categorize.fits("sparen", -100) and not categorize.fits("inkomen", -100)


def test_detail_page_rejects_wrong_category(eb_key):
    from fastapi.testclient import TestClient

    from app import main

    me = add_account("persoonlijk", iban="BE01")
    tid = add_tx(me, 2500, "IEMAND", "terug")
    with TestClient(main.app) as client:
        r = client.get(f"/transacties/{tid}")
        assert "Terugbetalingen" in r.text and ">Boodschappen<" not in r.text and "save-bar" in r.text
        r = client.post(f"/transacties/{tid}", data={"category_id": str(cat("Boodschappen"))}, follow_redirects=False)
        assert "past%20niet" in r.headers["location"]
        assert db.q1("SELECT category_id FROM transactions WHERE id = ?", (tid,))["category_id"] is None


def test_money_back_from_a_shop_is_a_refund():
    me = add_account("persoonlijk", iban="BE01")
    back = add_tx(me, 3790, "ACTION 2023", "terugbetaling")
    paid = add_tx(me, -3790, "ACTION 2023", "aankoop")
    other = add_tx(me, 500, "STICHTING MOLLIE PAYMENTS", "")
    categorize.apply_all()
    name = lambda i: db.q1("SELECT c.name FROM transactions t JOIN categories c ON c.id = t.category_id WHERE t.id = ?", (i,))["name"]
    assert name(back) == "Terugbetalingen" and name(paid) == "Huis & tuin" and name(other) == "Terugbetalingen"


DEGIRO_NL = '''Product,Symbool/ISIN,Aantal,Slotkoers,Lokale waarde,,Waarde in EUR
CASH & CASH FUND & FTX CASH (EUR),,,,EUR,"12,34","12,34"
VANGUARD FTSE ALL-WORLD UCITS ETF USD DIS,IE00B3RBWM25,10,"112,50",EUR,"1125,00","1125,00"
ISHARES CORE MSCI EM IMI UCITS ETF USD ACC,IE00BKM4GZ66,"4","32,10",EUR,"128,40","128,40"
'''


def test_degiro_portfolio_import_and_networth():
    from app import degiro

    parsed = degiro.parse_portfolio(DEGIRO_NL.encode())
    assert parsed["cash_cents"] == 1234 and len(parsed["positions"]) == 2
    assert parsed["total_cents"] == 1234 + 112500 + 12840
    assert parsed["positions"][0]["quantity"] == 10 and parsed["positions"][0]["price"] == 112.5
    me = add_account("persoonlijk", iban="BE01", balance=100000)
    add_tx(me, -100000, "DEGIRO", "storting")
    categorize.apply_all()
    degiro.save_snapshot(parsed, date(2026, 12, 1))
    degiro.save_snapshot(parsed, date(2026, 12, 1))       # zelfde dag vervangt
    info = degiro.latest()
    assert info["total"] == 126574 and info["deposits"] == 100000 and info["gain"] == 26574
    assert len(degiro.history()) == 1
    nw = budget.networth()
    assert nw["invest"] == 126574 and nw["mine"] == 100000 + 126574
    en = degiro.parse_portfolio(b"Product,Symbol/ISIN,Amount,Closing,Local value,,Value in EUR\nETF X,IE000,2,10.5,EUR,21.00,21.00\n")
    assert en["total_cents"] == 2100
    with pytest.raises(ValueError):
        degiro.parse_portfolio(b"iets,anders\n1,2\n")


def test_review_from_hides_old_uncategorized():
    me = add_account("persoonlijk", iban="BE01")
    add_tx(me, -1000, "OUDE WINKEL", d="2025-03-01")
    add_tx(me, -1000, "NIEUWE WINKEL")
    assert budget.uncategorized_count() == 2
    db.set_setting("review_from", "2025-10-20")
    assert budget.uncategorized_count() == 1


def test_degiro_shares_for_the_kids():
    from app import degiro

    add_account("kids", iban="BE04", name="Spaarrekening kind", balance=50000)
    degiro.save_snapshot(degiro.parse_portfolio(DEGIRO_NL.encode()), date(2026, 12, 1))
    degiro.allocate("IE00B3RBWM25", "VANGUARD", "Kind A", 4)          # 4 van 10 stuks = 450 euro
    with pytest.raises(ValueError):
        degiro.allocate("IE00B3RBWM25", "VANGUARD", "Kind B", 7)      # samen meer dan 10
    degiro.allocate("ie00b3rbwm25", "VANGUARD", "Kind B", 6)
    info = degiro.latest()
    assert info["kids"] == 112500 and info["mine"] == 126574 - 112500
    assert [w["who"] for w in info["kids_by_who"]] == ["Kind A", "Kind B"]
    nw = budget.networth()
    assert nw["invest"] == 126574 - 112500 and nw["kids"] == 50000 + 112500
    # Een nieuwe upload houdt de toekenning
    degiro.save_snapshot(degiro.parse_portfolio(DEGIRO_NL.encode()), date(2026, 12, 20))
    assert degiro.latest()["kids"] == 112500
    degiro.remove_allocation(info["kids_by_who"][0]["items"][0]["id"])
    assert degiro.latest()["kids"] == 67500


def test_tailscale_access_and_manifest(monkeypatch):
    from fastapi.testclient import TestClient

    from app import main

    monkeypatch.setattr(main, "DEV", False)

    def from_ip(ip):
        async def wrapped(scope, receive, send):
            if scope["type"] == "http":
                scope = {**scope, "client": (ip, 50000)}
            await main.app(scope, receive, send)
        return TestClient(wrapped)

    with TestClient(main.app), from_ip("127.0.0.1") as local, from_ip("172.30.32.2") as ingress, \
            from_ip("192.168.1.20") as lan:
        assert ingress.get("/").status_code == 200
        assert lan.get("/").status_code == 403
        login = {"Tailscale-User-Login": "jij@voorbeeld.be"}
        assert local.get("/").status_code == 403                    # geen Tailscale-gebruiker
        assert local.get("/", headers=login).status_code == 403     # Tailscale staat uit
        db.set_setting("tailscale_enabled", "1")
        assert local.get("/", headers=login).status_code == 200
        assert db.get_setting("tailscale_last_user") == "jij@voorbeeld.be"
        db.set_setting("tailscale_users", "iemand@anders.be")
        assert local.get("/", headers=login).status_code == 403
        r = ingress.get("/manifest.webmanifest")
        assert r.json()["display"] == "standalone" and len(r.json()["icons"]) == 3
        assert ingress.get("/static/icons/icon-192.png").status_code == 200
        # Via Tailscale kan je jezelf niet buitensluiten of het adres uitzetten
        db.set_setting("tailscale_users", "")
        r = local.post("/instellingen/tailscale/gebruikers", data={"users": "iemand@anders.be"}, headers=login,
                       follow_redirects=False)
        assert db.get_setting("tailscale_users") == ""
        local.post("/instellingen/tailscale/uit", headers=login, follow_redirects=False)
        assert db.get_setting("tailscale_enabled") == "1"
        assert ">App op je gsm<" in ingress.get("/instellingen").text
