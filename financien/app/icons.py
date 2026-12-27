"""Lijnicoontjes voor categorieën (geen emoji in de interface)."""
from __future__ import annotations

# Trefwoord in de categorienaam -> icoon uit templates/_icons.html
_BY_NAME = [
    ("boodschap", "cart"), ("restaurant", "food"), ("takeaway", "food"), ("eten", "food"),
    ("kleding", "shirt"), ("auto", "car"), ("brandstof", "car"), ("vervoer", "car"),
    ("abonnement", "sub"), ("hypotheek", "home"), ("huis", "home"), ("wonen", "home"),
    ("nuts", "bolt"), ("internet", "phone"), ("gsm", "phone"), ("verzeker", "shield"),
    ("ziekenfonds", "heart"), ("gezond", "heart"), ("belasting", "receipt"), ("kinderopvang", "kid"),
    ("kids", "kid"), ("rekeningkost", "card"), ("vrije tijd", "sun"), ("uitstap", "sun"),
    ("shopping", "tag"), ("cadeau", "gift"), ("reis", "plane"), ("kredietkaart", "card"),
    ("terugbetal", "cash"), ("loon", "cash"), ("groeipakket", "kid"), ("teruggave", "receipt"), ("inkomst", "cash"),
    ("bijdrage", "users"), ("partner", "users"), ("sparen", "pig"), ("beleggen", "trend"),
    ("overschrijving", "swap"),
]
_BY_GROUP = {"inkomen": "cash", "sparen": "pig", "beleggen": "trend", "transfer": "swap",
             "bijdrage": "users", "vast": "receipt"}

# Pastel per groep voor het rondje achter het icoon (tokens --p-*)
_TINT_BY_ICON = {
    "cart": "--p-thu", "food": "--p-tue", "shirt": "--p-sun", "car": "--p-fri", "sub": "--p-sat",
    "home": "--p-wed", "bolt": "--p-wed", "phone": "--p-sat", "shield": "--p-fri", "heart": "--p-mon",
    "receipt": "--p-wed", "kid": "--p-sun", "card": "--p-fri", "sun": "--p-tue", "tag": "--p-sun",
    "gift": "--p-mon", "plane": "--p-fri", "cash": "--p-thu", "users": "--p-sat", "pig": "--p-mon",
    "trend": "--p-thu", "swap": "--p-fri",
}


def cat_icon(name: str | None, grp: str | None = None) -> str:
    n = (name or "").lower()
    for key, icon in _BY_NAME:
        if key in n:
            return icon
    return _BY_GROUP.get(grp or "", "tag")


def tint(icon: str) -> str:
    return _TINT_BY_ICON.get(icon, "--p-wed")
