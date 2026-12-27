# Changelog

## 0.5.0

- App op je gsm: Financiën krijgt op vraag een eigen adres op je Tailscale-netwerk en kan als icoon op je beginscherm (schermvullend, zonder Home Assistant eerst te openen).
- Eigen app-icoon en webapp-manifest.
- Toegang via dat adres alleen voor aangemelde Tailscale-gebruikers, optioneel beperkt tot bepaalde accounts.
- Het add-on-image is groter (ongeveer 80 MB) door de Tailscale-programma's.

## 0.4.1

- Stuks van een ETF toekennen aan een kind (Vermogen, bij elke positie). De toekenning hangt aan het ISIN en blijft gelden bij een nieuwe upload.
- "Voor de kinderen" toont per kind de toegekende beleggingen; ze tellen niet mee in jouw vermogen.

## 0.4.0

- DEGIRO: laad je portefeuille in op Vermogen (export Portefeuille, CSV). Elke upload is een momentopname: waarde, posities, inleg en winst, en na een paar uploads een verloop.
- Je vermogen telt je beleggingen mee, met de verdeling rekeningen en beleggingen.
- Instelling "Nakijken vanaf": betalingen zonder categorie van vóór die datum tellen niet meer mee bij "Nog te bekijken".
- Kleine statistieken op gsm breken niet meer midden in een bedrag af.

## 0.3.3

- Geld dat terugkomt van een winkel waar je normaal betaalt (bv. een retour bij Action of JBC), wordt automatisch een Terugbetaling.
- Ingebouwde regels voor terugbetalingen via betaaldiensten (Mollie, refunds) en voor vakantiegeld.

## 0.3.2

- Inkomsten en kosten blijven gescheiden: een ontvangst kan geen kostcategorie krijgen en een uitgave geen inkomstencategorie. Sparen, beleggen en overschrijvingen kunnen beide.
- Bestaande betalingen met een categorie die niet past, worden weer "nog te bekijken".
- Nieuwe categorie Terugbetalingen (inkomsten). Terugbetalingen van het ziekenfonds komen daar, de bijdrage blijft bij Ziekenfonds.
- De Bewaar-knop op de detailpagina schuift mee, je hoeft niet meer naar beneden te scrollen.
- De detailpagina toont alleen categorieën die bij de betaling passen.

## 0.3.1

- Rekening zonder bankkoppeling (Instellingen, onderaan): voor een spaarrekening die je bank niet deelt. Je vult één keer het saldo in, daarna volgt het uit je overschrijvingen van en naar die rekening.
- Saldo corrigeren voor zo'n rekening, bijvoorbeeld na de jaarlijkse rente.
- Overschrijvingen naar die rekening tellen meteen als Sparen.

## 0.3.0

- Nieuwe interface met kaarten: Vandaag, Transacties, Plan, Partner en Vermogen.
- Schuifregelaar onder elke uitgave: sleep om meteen te delen met je partner. Wordt direct bewaard, zonder detailpagina.
- Vandaag: saldoverloop met verwachting tot het einde van de periode, aankomende vaste kosten, check "Past een aankoop?".
- Plan: loonverdeling, overschrijvingen, cirkeldiagram van je potjes en budget per categorie.
- Vermogen: verloop van je vermogen, rekeningen, hypotheek en het geld van de kinderen apart.
- Lettertypes zitten nu in de add-on zelf; er gaan geen verzoeken meer naar Google.
- Geen emoji meer als icoon; categorieën krijgen een eigen icoon.

## 0.2.1

- Guilt-free telt niet-ingedeelde betalingen en een nog niet gesplitste kredietkaartafrekening niet meer mee. Ze staan apart als "nog te bekijken".
- Schuifregelaar voor de verdeling met je partner (50/50, 60/40, ...), per betaling en als standaard in Instellingen.
- Meer ingebouwde regels voor Belgische winkels; terugbetalingen van het ziekenfonds worden herkend.

## 0.2.0

- Melding in Home Assistant zodra je loon binnen is.
- Overzicht van de banken die Enable Banking aanbiedt (Meer → Beschikbare banken).
- Sneller splitsen: na elk deel spring je terug naar het bedragveld, met wat nog te verdelen is.

## 0.1.0

- Eerste versie: bankimport via Enable Banking, guilt-free meter, loondag, potjes, budgetten,
  automatisch categoriseren, afrekening met partner, splitsen, hypotheek, HA-sensoren en meldingen.
