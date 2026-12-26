"""Enkele sensoren naar Home Assistant sturen (voor dashboards en automaties)."""
from __future__ import annotations

from . import budget, ha, sync


def publish() -> None:
    if not ha.available():
        return
    p = budget.period_for()
    gf = budget.guiltfree(p)
    nw = budget.networth()
    eur = {"unit_of_measurement": "EUR", "device_class": "monetary", "icon": "mdi:cash"}
    ha.set_state("sensor.financien_guilt_free_over", round(gf["remaining"] / 100, 2), {
        **eur, "friendly_name": "Guilt-free nog over", "icon": "mdi:emoticon-happy-outline",
        "budget": round(gf["budget"] / 100, 2), "uitgegeven": round(gf["spent"] / 100, 2),
        "dagen_over": gf["days_left"], "per_dag": round(gf["per_day"] / 100, 2),
        "nog_te_bekijken": round(gf["pending"] / 100, 2),
    })
    ha.set_state("sensor.financien_vermogen", round(nw["mine"] / 100, 2), {
        **eur, "friendly_name": "Vermogen (bank)", "icon": "mdi:bank", "state_class": "total",
    })
    ha.set_state("sensor.financien_partner_saldo", round(budget.partner_balance() / 100, 2), {
        **eur, "friendly_name": "Afrekening partner", "icon": "mdi:account-cash",
    })
    ha.set_state("sensor.financien_te_categoriseren", budget.uncategorized_count(), {
        "friendly_name": "Te categoriseren transacties", "icon": "mdi:tag-off-outline",
    })
    info = sync.consent_info()
    if info:
        ha.set_state("sensor.financien_bankkoppeling_dagen", info["days_left"], {
            "friendly_name": "Bankkoppeling geldig (dagen)", "icon": "mdi:bank-transfer",
            "unit_of_measurement": "d", "geldig_tot": info["valid_until"],
        })
    for b in budget.category_budgets(p):
        slug = "".join(ch if ch.isalnum() else "_" for ch in b["name"].lower()).strip("_")
        ha.set_state(f"sensor.financien_budget_{slug}", round((b["budget"] - b["spent"]) / 100, 2), {
            **eur, "friendly_name": f"Budget {b['name']} over", "budget": round(b["budget"] / 100, 2),
            "uitgegeven": round(b["spent"] / 100, 2),
        })
