# Financiën – Home Assistant add-on

Eenvoudige persoonlijke financiën-app die als add-on in Home Assistant draait:

- **Automatische bankimport** via [Enable Banking](https://enablebanking.com) (PSD2, alleen lezen)
- **Guilt-free meter**: hoeveel kan je deze maand nog zonder schuldgevoel uitgeven
- **Loondag**: verdeel je loon over vaste kosten, potjes, beleggen en guilt-free spending
- **Potjes** (virtuele spaardoelen) bovenop je spaarrekening, met voorstel per maand en prioriteiten
- **Waar gaat mijn geld naartoe**: uitgaven per categorie, met budgetten
- **Automatisch categoriseren** met regels die leren van je correcties
- **Afrekening met je partner** (à la Splitwise) en gedeelde rekening voor jouw aandeel
- **Hypotheek** als voortgangsbalk (aflossingstabel inlezen als PDF)
- Sensoren en meldingen in Home Assistant

Alle gegevens blijven op je eigen Home Assistant (SQLite in de add-on-map, mee in HA-backups).
De app is alleen bereikbaar via Home Assistant Ingress (dus achter je HA-login).

## Installeren

1. Home Assistant → **Instellingen → Add-ons → Add-on store** → menu (⋮) → **Repositories**
2. Voeg de URL van deze repository toe.
3. Installeer **Financiën**, zet *Toon in zijbalk* aan en start de add-on.

Zie [financien/DOCS.md](financien/DOCS.md) voor de eerste configuratie.

## Ontwikkelen

```bash
cd financien
pip install -r requirements.txt pytest
FINANCE_DATA=./dev-data FINANCE_DEV=1 uvicorn app.main:app --reload --port 8099
pytest ../tests
```
