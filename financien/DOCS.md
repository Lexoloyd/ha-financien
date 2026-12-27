# Financiën

## Eerste configuratie

### 1. Enable Banking

1. Maak een (gratis) account op enablebanking.com en registreer een applicatie (*Production*).
2. Als **Allowed redirect URL** gebruik je:
   `https://<jouw-ha-adres>/local/finance/callback.html`
   (bv. je Tailscale-adres `https://homeassistant.xxxx.ts.net`). De add-on zet die pagina zelf klaar.
3. Koppel je eigen rekeningen in het Enable Banking-portaal om de applicatie te activeren.
4. Bewaar het gedownloade `.pem`-bestand en de **Application ID**.

> Werkt `https://<jouw-ha-adres>/local/finance/callback.html` niet (404)? Dan bestond de map `www`
> nog niet toen Home Assistant startte. Herstart Home Assistant één keer.

### 2. In de app

1. Open **Financiën** in de zijbalk → **Meer**.
2. Vul bij *Enable Banking-instellingen* de Application ID in, kies het `.pem`-bestand en sla op.
3. **Test verbinding**, daarna **Bank koppelen**. Log in bij je bank en kies alle rekeningen.
4. Terug in de app: stel per rekening de **soort** in:
   - gezamenlijke rekening → *Gezamenlijk*, mijn deel 50%
   - spaarrekening van de kinderen → *Kids* (telt apart)
5. Optioneel: laad een **startbestand** (.json) in met je loonverdeling, potjes, budgetten en lening.

### 3. Elke maand

Open **Potjes → Loondag**: de app vinkt af wat al overgeschreven is en stelt voor hoeveel er naar elk potje gaat.

## Hoe telt alles?

| Soort categorie | Guilt-free | "Waar ging mijn geld naartoe" |
|---|---|---|
| Variabel (boodschappen, restaurant, …) | ✅ (alleen eigen rekening/kredietkaart) | ✅ |
| Vast (hypotheek, nutsvoorzieningen, …) | – | ✅ |
| Bijdrage gezamenlijke rekening | – | – (de uitgaven op de gezamenlijke rekening tellen voor jouw deel) |
| Sparen / beleggen / overschrijvingen | – | – |

- **Gedeeld met partner**: alleen jouw deel telt; het andere deel komt in de afrekening.
- **Betaald uit potje**: telt niet voor guilt-free en gaat van het potje af.
- **Splitsen**: verdeel één transactie (bv. de afrekening van je kredietkaart) over meerdere categorieën.

## Home Assistant

Sensoren (bijgewerkt na elke synchronisatie):

- `sensor.financien_guilt_free_over`
- `sensor.financien_vermogen`
- `sensor.financien_partner_saldo`
- `sensor.financien_te_categoriseren`
- `sensor.financien_bankkoppeling_dagen`
- `sensor.financien_budget_<categorie>`

Je krijgt een melding in HA wanneer de bankkoppeling binnen 14 dagen verloopt of de synchronisatie faalt.

## Privacy

- Alles staat in `/data` van de add-on (mee in je HA-backups). De `.pem`-sleutel ook.
- Enkel Enable Banking en je bank zien je bankgegevens. Er wordt niets anders naar buiten gestuurd.
- De app weigert elk verkeer dat niet via Home Assistant Ingress komt.

## App op je gsm (eigen Tailscale-adres)

In Instellingen, App op je gsm, geef je Financiën een eigen toestel op je Tailscale-netwerk
(bv. `https://financien.jouw-tailnet.ts.net`). Daarna zet je het adres op je beginscherm: het opent
schermvullend als een app.

- Je meldt het toestel één keer aan via de link die de app toont. Er is geen sleutel in de configuratie nodig.
- Alleen verzoeken via Tailscale serve met een aangemelde Tailscale-gebruiker komen binnen. Optioneel
  beperk je dat tot bepaalde accounts.
- Tailscale draait in userspace in de add-on en stuurt geen logboeken naar Tailscale (`--no-logs-no-support`).
- Zet bij Tailscale de sleutelvervaldatum van dit toestel uit, anders moet je na 180 dagen opnieuw aanmelden.
