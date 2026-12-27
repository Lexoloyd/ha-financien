"""SQLite-opslag. Alle bedragen in eurocent (int)."""
from __future__ import annotations

import os
import sqlite3
import threading
from contextlib import contextmanager
from pathlib import Path

DATA_DIR = Path(os.environ.get("FINANCE_DATA", "/data"))
DB_PATH = DATA_DIR / "financien.db"

_lock = threading.RLock()

SCHEMA = """
CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT
);

CREATE TABLE IF NOT EXISTS bank_sessions (
    session_id TEXT PRIMARY KEY,
    aspsp_name TEXT,
    aspsp_country TEXT,
    valid_until TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    active INTEGER DEFAULT 1
);

CREATE TABLE IF NOT EXISTS pending_auth (
    state TEXT PRIMARY KEY,
    aspsp_name TEXT,
    aspsp_country TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);

-- role: persoonlijk | spaar | gezamenlijk | kids | krediet | overig
CREATE TABLE IF NOT EXISTS accounts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    uid TEXT UNIQUE,
    session_id TEXT,
    iban TEXT,
    bank_name TEXT,
    name TEXT,
    display_name TEXT,
    role TEXT DEFAULT 'persoonlijk',
    share REAL DEFAULT 1.0,
    currency TEXT DEFAULT 'EUR',
    balance_cents INTEGER,
    balance_date TEXT,
    last_sync TEXT,
    last_error TEXT,
    hidden INTEGER DEFAULT 0
);

-- grp: inkomen | vast | bijdrage | variabel | sparen | beleggen | transfer
CREATE TABLE IF NOT EXISTS categories (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT UNIQUE NOT NULL,
    grp TEXT NOT NULL,
    icon TEXT DEFAULT '',
    budget_cents INTEGER,
    sort INTEGER DEFAULT 100
);

-- field: tekst | iban ; sign: in | uit | alle
CREATE TABLE IF NOT EXISTS rules (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    pattern TEXT NOT NULL,
    field TEXT DEFAULT 'tekst',
    sign TEXT DEFAULT 'alle',
    category_id INTEGER NOT NULL REFERENCES categories(id) ON DELETE CASCADE,
    priority INTEGER DEFAULT 10,
    builtin INTEGER DEFAULT 0
);

CREATE TABLE IF NOT EXISTS transactions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    account_id INTEGER NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
    ext_id TEXT NOT NULL,
    booking_date TEXT NOT NULL,
    amount_cents INTEGER NOT NULL,
    counterparty TEXT DEFAULT '',
    counterparty_iban TEXT DEFAULT '',
    description TEXT DEFAULT '',
    category_id INTEGER REFERENCES categories(id) ON DELETE SET NULL,
    category_manual INTEGER DEFAULT 0,
    my_share REAL,              -- NULL = volledig van mij; 0.5 = gedeeld met partner
    pot_id INTEGER REFERENCES pots(id) ON DELETE SET NULL,
    note TEXT DEFAULT '',
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(account_id, ext_id)
);
CREATE INDEX IF NOT EXISTS idx_tx_date ON transactions(booking_date);

CREATE TABLE IF NOT EXISTS tx_splits (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    transaction_id INTEGER NOT NULL REFERENCES transactions(id) ON DELETE CASCADE,
    amount_cents INTEGER NOT NULL,
    category_id INTEGER REFERENCES categories(id) ON DELETE SET NULL,
    note TEXT DEFAULT ''
);

-- bucket: doelen | vast  (waaruit het potje maandelijks gevoed wordt)
CREATE TABLE IF NOT EXISTS pots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    icon TEXT DEFAULT '',
    target_cents INTEGER,
    target_date TEXT,
    monthly_cents INTEGER,
    priority INTEGER DEFAULT 50,
    bucket TEXT DEFAULT 'doelen',
    archived INTEGER DEFAULT 0
);

CREATE TABLE IF NOT EXISTS pot_moves (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    pot_id INTEGER NOT NULL REFERENCES pots(id) ON DELETE CASCADE,
    date TEXT NOT NULL,
    amount_cents INTEGER NOT NULL,
    note TEXT DEFAULT '',
    transaction_id INTEGER REFERENCES transactions(id) ON DELETE CASCADE
);

-- Uitgaven die de partner betaalde (manueel ingevoerd)
CREATE TABLE IF NOT EXISTS partner_expenses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL,
    description TEXT NOT NULL,
    amount_cents INTEGER NOT NULL,
    my_share REAL DEFAULT 0.5,
    category_id INTEGER REFERENCES categories(id) ON DELETE SET NULL
);

-- amount > 0: partner betaalde mij terug; amount < 0: ik betaalde partner terug
CREATE TABLE IF NOT EXISTS settlements (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL,
    amount_cents INTEGER NOT NULL,
    note TEXT DEFAULT '',
    transaction_id INTEGER REFERENCES transactions(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS loans (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    reference TEXT,
    principal_cents INTEGER,
    share REAL DEFAULT 0.5
);

CREATE TABLE IF NOT EXISTS loan_schedule (
    loan_id INTEGER NOT NULL REFERENCES loans(id) ON DELETE CASCADE,
    nr INTEGER NOT NULL,
    due_date TEXT NOT NULL,
    balance_cents INTEGER NOT NULL,
    capital_cents INTEGER NOT NULL,
    interest_cents INTEGER NOT NULL,
    PRIMARY KEY (loan_id, nr)
);

CREATE TABLE IF NOT EXISTS sync_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    at TEXT DEFAULT CURRENT_TIMESTAMP,
    ok INTEGER,
    message TEXT
);
"""

# (naam, groep, icoon, sortering)
DEFAULT_CATEGORIES = [
    ("Loon", "inkomen", "💼", 1),
    ("Groeipakket", "inkomen", "👶", 2),
    ("Belastingteruggave", "inkomen", "🏛️", 3),
    ("Overige inkomsten", "inkomen", "➕", 4),
    ("Terugbetalingen", "inkomen", "", 5),
    ("Bijdrage gezamenlijke rekening", "bijdrage", "🏠", 10),
    ("Hypotheek", "vast", "🏡", 11),
    ("Nutsvoorzieningen", "vast", "💡", 12),
    ("Internet & GSM", "vast", "📶", 13),
    ("Abonnementen", "vast", "🔁", 14),
    ("Verzekeringen", "vast", "🛡️", 15),
    ("Ziekenfonds", "vast", "⚕️", 16),
    ("Belastingen", "vast", "🏛️", 17),
    ("Kinderopvang", "vast", "🧸", 18),
    ("Rekeningkosten", "vast", "🏦", 19),
    ("Auto", "vast", "🚗", 20),
    ("Boodschappen", "variabel", "🛒", 30),
    ("Restaurant & takeaway", "variabel", "🍕", 31),
    ("Vrije tijd & uitstappen", "variabel", "🎟️", 32),
    ("Kleding", "variabel", "👕", 33),
    ("Shopping", "variabel", "🛍️", 34),
    ("Huis & tuin", "variabel", "🔨", 35),
    ("Gezondheid", "variabel", "💊", 36),
    ("Brandstof & vervoer", "variabel", "⛽", 37),
    ("Kids", "variabel", "🧒", 38),
    ("Cadeaus", "variabel", "🎁", 39),
    ("Reizen", "variabel", "✈️", 40),
    ("Kredietkaart (te splitsen)", "variabel", "💳", 41),
    ("Diversen", "variabel", "📦", 42),
    ("Sparen", "sparen", "🐷", 50),
    ("Sparen kids", "sparen", "👧", 51),
    ("Beleggen", "beleggen", "📈", 52),
    ("Interne overschrijving", "transfer", "🔄", 60),
    ("Afrekening partner", "transfer", "🤝", 61),
]

MUTUALITEITEN = ("CHRISTELIJKE MUTUALITEIT", "HELAN", "SOLIDARIS", "PARTENA ZIEKENFONDS",
                 "LIBERALE MUTUALITEIT", "ZORGKAS", "VLAAMSE SOCIALE BESCHERMING")

# (patroon, categorie, teken) – algemene Belgische handelaars, niets persoonlijks
DEFAULT_RULES = [
    *[(p, "Boodschappen", "uit") for p in (
        "COLRUYT", "DELHAIZE", "ALDI", "LIDL", "CARREFOUR", "OKAY ", "SPAR ",
        "ALBERT HEIJN", "JUMBO", "INTERMARCHE", "BIOPLANET", "CRU ", "CO&GO",
        "PROXY ", "CRF MKT", "BAKKERIJ", "SLAGERIJ")],
    *[(p, "Restaurant & takeaway", "uit") for p in (
        "TAKEAWAY", "UBER EATS", "UBER *EATS", "UBER * EATS", "DELIVEROO", "PIZZA HUT", "DOMINO",
        "MCDONALD", "BURGER KING", "QUICK ", "EXKI", "STARBUCKS", "FRITUUR")],
    *[(p, "Nutsvoorzieningen", "uit") for p in (
        "FARYS", "DE WATERGROEP", "PIDPA", "WATER-LINK", "ENGIE", "LUMINUS",
        "ECOPOWER", "BOLT ENERGIE", "FLUVIUS")],
    *[(p, "Internet & GSM", "uit") for p in (
        "TELENET", "PROXIMUS", "ORANGE BELGIUM", "MOBILE VIKINGS", "SCARLET", "DIGI ")],
    *[(p, "Abonnementen", "uit") for p in (
        "SPOTIFY", "NETFLIX", "DISNEY PLUS", "DISNEYPLUS", "APPLE.COM", "YOUTUBE",
        "STREAMZ", "HBO MAX", "AMAZON PRIME", "CHATGPT", "ANTHROPIC", "ICLOUD")],
    *[(p, "Verzekeringen", "uit") for p in (
        "ETHIAS", "AXA ", "AG INSURANCE", "BALOISE", "DVV ", "KBC VERZEKERING",
        "P&V", "ALLIANZ", "VIVIUM", "FEDERALE VERZEKERING")],
    *[(p, "Ziekenfonds", "uit") for p in MUTUALITEITEN],
    *[(p, "Terugbetalingen", "in") for p in MUTUALITEITEN],
    *[(p, "Terugbetalingen", "in") for p in ("REFUND", "TERUGBETALING", "REMBOURSEMENT", "MOLLIE",
                                              "ONLINE PAYMENTS STICHTING", "STICHTING ONLINE PAYMENTS", "PPRO PAYMENT")],
    *[(p, "Loon", "in") for p in ("VACANCES ANNUELLES", "JAARLIJKSE VAKANTIE", "VAKANTIEGELD")],
    *[(p, "Belastingen", "uit") for p in ("FOD FINANCIEN", "SPF FINANCES", "VLABEL", "VERKEERSBELASTING")],
    *[(p, "Belastingteruggave", "in") for p in ("FOD FINANCIEN", "SPF FINANCES")],
    *[(p, "Brandstof & vervoer", "uit") for p in (
        "SHELL", "Q8 ", "ESSO", "TOTALENERGIES", "EASYPARK", "DATS 24", "DATS24", "LUKOIL", "TEXACO", "GABRIELS",
        "NMBS", "SNCB", "DE LIJN", "STIB", "4411", "PARKING", "INTERPARKING", "CARWASH")],
    *[(p, "Huis & tuin", "uit") for p in ("IKEA", "BRICO", "GAMMA", "HUBO", "PRAXIS", "AVEVE", "ACTION ")],
    *[(p, "Kleding", "uit") for p in ("ZEEMAN", "H&M", "ZALANDO", "ZARA", "TORFS", "PRIMARK", "C&A", "JBC", "DECATHLON", "VINTED")],
    *[(p, "Shopping", "uit") for p in ("BOL.COM", "AMAZON", "COOLBLUE", "HEMA ", "MEDIAMARKT", "VANDEN BORRE", "KREFEL", "ALIEXPRESS", "TEMU")],
    *[(p, "Gezondheid", "uit") for p in ("APOTHEEK", "APOTHEKEN", "PHARMACIE", "FARMACIE", "TANDARTS", "HUISARTS",
                                               "KRUIDVAT", "MEDI-MARKET", "BENU ")],
    *[(p, "Vrije tijd & uitstappen", "uit") for p in ("KINEPOLIS", "WEEZEVENT", "KLIMZAAL", "BOULDER")],
    *[(p, "Kids", "uit") for p in ("DREAMLAND", "DREAMBABY", "PLOPSA", "SPEELZ", "BOEKENVOORDEEL", "OKIDOKI")],
    *[(p, "Beleggen", "alle") for p in ("DEGIRO", "FLATEX")],
    *[(p, "Kredietkaart (te splitsen)", "uit") for p in ("KREDIETKAART", "CREDIT CARD", "CARTE DE CREDIT", "MASTERCARD AFREKENING", "AFREKENING KAART")],
    *[(p, "Rekeningkosten", "uit") for p in ("BEHEERSKOSTEN", "KOSTEN REKENING", "BIJDRAGE PAKKET", "MAANDBIJDRAGE")],
    *[(p, "Hypotheek", "uit") for p in ("WOONKREDIET", "HYPOTHECAIR")],
    *[(p, "Loon", "in") for p in ("LOON", "SALARIS", "WEDDE", "RVA ", "R.V.A.", "ONEM", "AANMOEDIGINGSPREMIE", "VLAAMSE OVERHEID")],
    *[(p, "Groeipakket", "in") for p in ("GROEIPAKKET", "FONS", "INFINO", "KIDSLIFE", "MYFAMILY", "PARENTIA")],
]

DEFAULT_SETTINGS = {
    "partner_name": "Partner",
    "partner_iban": "",
    "partner_my_share": "50",
    "review_from": "",
    "period_start_day": "1",
    "plan_salary_cents": "0",
    "plan_bijdrage_cents": "0",
    "plan_eigenvast_cents": "0",
    "plan_kids_cents": "0",
    "plan_doelen_cents": "0",
    "plan_beleggen_cents": "0",
    "plan_guiltfree_cents": "0",
    "eb_app_id": "",
    "eb_redirect_url": "",
    "eb_aspsp_name": "BNP Paribas Fortis",
    "eb_aspsp_country": "BE",
    "sync_hours": "7,19",
}


def connect() -> sqlite3.Connection:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, check_same_thread=False, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    return conn


_conn: sqlite3.Connection | None = None


def get_conn() -> sqlite3.Connection:
    global _conn
    with _lock:
        if _conn is None:
            _conn = connect()
        return _conn


def reset_connection() -> None:
    """Voor tests: sluit de gedeelde verbinding."""
    global _conn
    with _lock:
        if _conn is not None:
            _conn.close()
        _conn = None


@contextmanager
def tx():
    conn = get_conn()
    with _lock:
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise


def q(sql: str, params=()) -> list[sqlite3.Row]:
    with _lock:
        return get_conn().execute(sql, params).fetchall()


def q1(sql: str, params=()):
    with _lock:
        return get_conn().execute(sql, params).fetchone()


MIGRATIONS = {
    # tabel: [(kolom, definitie)]
    "accounts": [("manual", "INTEGER DEFAULT 0"), ("anchor_cents", "INTEGER"), ("anchor_date", "TEXT")],
}


def init() -> None:
    with tx() as c:
        c.executescript(SCHEMA)
        for table, cols in MIGRATIONS.items():
            have = {r[1] for r in c.execute(f"PRAGMA table_info({table})")}
            for name, definition in cols:
                if name not in have:
                    c.execute(f"ALTER TABLE {table} ADD COLUMN {name} {definition}")
        for k, v in DEFAULT_SETTINGS.items():
            c.execute("INSERT OR IGNORE INTO settings(key, value) VALUES (?, ?)", (k, v))
        if c.execute("SELECT COUNT(*) FROM categories").fetchone()[0] == 0:
            for name, grp, icon, sort in DEFAULT_CATEGORIES:
                c.execute(
                    "INSERT INTO categories(name, grp, icon, sort) VALUES (?,?,?,?)",
                    (name, grp, icon, sort),
                )
            cat_ids = {r["name"]: r["id"] for r in c.execute("SELECT id, name FROM categories")}
            for pattern, cat, sign in DEFAULT_RULES:
                c.execute(
                    "INSERT INTO rules(pattern, field, sign, category_id, priority, builtin) VALUES (?,?,?,?,?,1)",
                    (pattern.strip() if not pattern.endswith(" ") else pattern, "tekst", sign, cat_ids[cat], 1),
                )
        _upgrade_defaults(c)
    from . import degiro

    degiro.init()


def _upgrade_defaults(c) -> None:
    """Nieuwe standaardcategorieën en -regels ook in bestaande databanken."""
    have = {r["name"] for r in c.execute("SELECT name FROM categories")}
    new = set()
    for name, grp, icon, sort in DEFAULT_CATEGORIES:
        if name not in have:
            c.execute("INSERT INTO categories(name, grp, icon, sort) VALUES (?,?,?,?)", (name, grp, icon, sort))
            new.add(name)
    cat_ids = {r["name"]: r["id"] for r in c.execute("SELECT id, name FROM categories")}
    # Ingebouwde regels krijgen het teken dat bij hun categorie hoort
    c.execute("""UPDATE rules SET sign = 'uit' WHERE sign = 'alle'
                 AND category_id IN (SELECT id FROM categories WHERE grp IN ('vast', 'variabel'))""")
    c.execute("""UPDATE rules SET sign = 'in' WHERE sign = 'alle'
                 AND category_id IN (SELECT id FROM categories WHERE grp = 'inkomen')""")
    # Regels voor een categorie die er net bij kwam (een verwijderde regel komt niet terug)
    for pattern, cat, sign in DEFAULT_RULES:
        p = pattern.strip() if not pattern.endswith(" ") else pattern
        if cat in new:
            c.execute("INSERT INTO rules(pattern, field, sign, category_id, priority, builtin) VALUES (?,?,?,?,1,1)",
                      (p, "tekst", sign, cat_ids[cat]))


def get_setting(key: str, default: str = "") -> str:
    row = q1("SELECT value FROM settings WHERE key = ?", (key,))
    return row["value"] if row and row["value"] is not None else default


def get_int(key: str, default: int = 0) -> int:
    try:
        return int(get_setting(key, str(default)) or default)
    except ValueError:
        return default


def set_setting(key: str, value) -> None:
    with tx() as c:
        c.execute(
            "INSERT INTO settings(key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (key, str(value)),
        )


def category_by_name(name: str):
    return q1("SELECT * FROM categories WHERE name = ?", (name,))
