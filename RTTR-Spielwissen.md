# RTTR (Return to the Roots / Siedler II) — Spiel- & Berechnungswissen

Referenzdokument für den Siedlungs-Rechner. **Alle „Quellwert"-Angaben stammen direkt aus dem
Quellcode von [`Return-To-The-Roots/s25client`](https://github.com/Return-To-The-Roots/s25client)**
(Branch `master`). Modellannahmen des Rechners sind als **[ANNAHME]** markiert.

> Hinweis für LLMs: Einheiten sind durchgängig **GF** (GameFrames). Zeit entsteht erst durch die
> Spieltempo-Umrechnung (siehe §1). Verwechsle nicht *Baumstamm* (`Wood`) mit *Bretter* (`Boards`).

---

## 1. Spieltempo & Zeit (Quelle: `gameData/GameConsts.h`)

`SPEED_GF_LENGTHS` = Dauer **eines GameFrames** in Millisekunden je Stufe:

| Stufe | ms/GF | GF pro Sekunde |
|---|---|---|
| Sehr langsam (VerySlow) | 80 | 12,5 |
| Langsam (Slow) | 60 | 16,67 |
| **Normal** (Referenz) | **50** | **20** |
| Schnell (Fast) | 40 | 25 |
| Sehr schnell (VeryFast) | 30 | 33,33 |

**Umrechnung:** `Sekunden = GF × ms_pro_GF / 1000`. Beispiel Normal: `1000 GF = 50 s`.

Alle nachfolgenden Dauer-Werte sind in GF und damit tempo-unabhängig.

---

## 2. Waren (`GoodType`, Quelle: `gameTypes/GoodTypes.h`)

Relevante Waren (deutscher Name): Baumstamm (`Wood`), Bretter (`Boards`), Steine (`Stones`),
Wasser (`Water`), Getreide (`Grain`), Mehl (`Flour`), Brot (`Bread`), Fisch (`Fish`),
Fleisch (`Meat`), Schwein (`Ham`), Bier (`Beer`), Trauben (`Grapes`), Wein (`Wine`),
Kohle (`Coal`), Eisenerz (`IronOre`), Eisen (`Iron`), Gold (`Gold`), Münzen (`Coins`),
Schwert (`Sword`), Schild (`ShieldRomans`…), Felle (`Skins`), Leder (`Leather`), Rüstung (`Armor`),
Boot (`Boat`). Werkzeuge: Hammer, Axt (`Axe`), Säge (`Saw`), Spitzhacke (`PickAxe`),
Schaufel (`Shovel`), Schmelztiegel (`Crucible`), Angel (`RodAndLine`), Sense (`Scythe`),
Hackbeil (`Cleaver`), Nudelholz (`Rollingpin`), Bogen (`Bow`), Zange (`Tongs`).

---

## 3. Gebäude — Kosten, Größe, Produktion

Quelle: `gameData/BuildingConsts.h` (`BUILDING_COSTS`, `BUILDING_SIZE`, **`BLD_WORK_DESC`**).
Kosten = (Bretter, Steine). Größenklassen: **Hut**=klein, **House**=mittel, **Castle**=groß,
**Mine**=Bergwerk, **Harbor**=Hafen.

`useOneWareEach=true` (Standard): verbraucht **1 von JEDER** Eingangsware pro Produktionszyklus.
`useOneWareEach=false` (nur Minen): verbraucht **1 Nahrung** (wahlweise Fisch/Fleisch/Brot).

| Gebäude | Größe | Bretter | Steine | Beruf | Eingang(→ pro Zyklus) | Ausgang |
|---|---|---|---|---|---|---|
| Hauptquartier | Castle | 0 | 0 | — | — | (nicht baubar) |
| Holzfällerhütte | klein | 2 | 0 | Holzfäller | — | Baumstamm |
| Försterei | klein | 2 | 0 | Förster | — | pflanzt Bäume |
| Sägewerk | mittel | 2 | 2 | Säger | Baumstamm | Bretter |
| Steinbruch | klein | 2 | 0 | Steinmetz | — (Felsen) | Steine |
| Brunnen | klein | 2 | 0 | Gehilfe | — | Wasser |
| Bauernhof | groß | 3 | 3 | Bauer | — (Feld) | Getreide |
| Mühle | mittel | 2 | 2 | Müller | Getreide | Mehl |
| Bäckerei | mittel | 2 | 2 | Bäcker | Mehl + Wasser | Brot |
| Schweinefarm | groß | 3 | 3 | Schweinezüchter | Getreide + Wasser | Schwein (`Ham`) |
| Metzgerei | mittel | 2 | 2 | Metzger | Schwein | Fleisch |
| Jägerhütte | klein | 2 | 0 | Jäger | — (Wild) | Fleisch |
| Fischerhütte | klein | 2 | 0 | Fischer | — (Wasser) | Fisch |
| Brauerei | mittel | 2 | 2 | Brauer | Getreide + Wasser | Bier |
| Granitmine | Bergwerk | 4 | 0 | Bergmann | 1 Nahrung | Steine |
| Kohlemine | Bergwerk | 4 | 0 | Bergmann | 1 Nahrung | Kohle |
| Eisenmine | Bergwerk | 4 | 0 | Bergmann | 1 Nahrung | Eisenerz |
| Goldmine | Bergwerk | 4 | 0 | Bergmann | 1 Nahrung | Gold |
| Eisenschmelze | mittel | 2 | 2 | Eisenschmelzer | Eisenerz + Kohle | Eisen |
| Köhlerei (Addon) | groß | 4 | 3 | Köhler | Baumstamm + Getreide | Kohle |
| Waffenschmiede | mittel | 2 | 2 | Schmied | Eisen + Kohle | Schwert **+ Schild** (abwechselnd) |
| Schlosserei | mittel | 2 | 2 | Schlosser | Eisen + Bretter | Werkzeuge (alle Typen, zyklisch) |
| Münzprägerei | mittel | 2 | 2 | Münzpräger | Gold + Kohle | Münzen |
| Weingut (Addon) | groß | 4 | 4 | Winzer | Baumstamm + Wasser | Trauben |
| Kellerei (Addon) | mittel | 2 | 3 | Kellermeister | Trauben | Wein |
| Tempel (Addon) | groß | 4 | 7 | Tempeldiener | Wein + Fleisch + Brot | **siehe §7** |
| Abdeckerei (Addon) | klein | 2 | 0 | Abdecker | Schwein | Felle |
| Gerberei (Addon) | mittel | 2 | 2 | Gerber | Felle + Bretter | Leder |
| Rüstungswerkstatt (Addon) | mittel | 2 | 2 | Rüstungsmacher | Leder | Rüstung |
| Eselzucht | groß | 3 | 3 | Eselzüchter | Getreide + Wasser | Esel (Träger) |
| Werft | mittel | 2 | 3 | Schiffsbauer | Bretter | Boot |
| Lagerhaus | mittel | 4 | 3 | — | — | (Lager) |
| Hafen | groß | 4 | 6 | — | — | (Lager am Wasser) |
| Baracke | klein | 2 | 0 | Soldat | Münzen | Militär (siehe §6) |
| Wachhaus | klein | 2 | 3 | Soldat | Münzen | Militär |
| Wachturm | mittel | 3 | 5 | Soldat | Münzen | Militär |
| Festung | groß | 4 | 7 | Soldat | Münzen | Militär |
| Spähturm | klein | 4 | 0 | Späher | — | Sicht (siehe §6) |
| Katapult | mittel | 4 | 2 | Gehilfe | Steine (Munition) | beschießt Militärgeb. (§6) |

> Jeder Verbraucher produziert **1 Ausgang pro Zyklus** und verbraucht dabei **1 von jeder**
> Eingangsware (Minen: 1 Nahrung). Daraus folgen alle 1:1-Verhältnisse.

---

## 4. Berufe — Arbeitszeiten & Werkzeuge (`gameData/JobConsts.cpp`)

`work_length` = Dauer der Arbeit, `wait1_length` = Wartezeit im/am Gebäude.
**Werkzeug** = nötig, um den Beruf aus einem Gehilfen zu rekrutieren (`Nothing` = kein Werkzeug nötig).

| Beruf | work | wait1 | Werkzeug | Typ |
|---|---|---|---|---|
| Gehilfe (Helper) | 385 | 190 | — | Brunnen/Träger |
| Holzfäller | 148 | 789 | Axt | Sammler (Feld) |
| Fischer | 129 | 825 | Angel | Sammler |
| Förster | 66 | 304 | Schaufel | Sammler |
| Säger (Carpenter) | 479 | 96 | Säge | Werkstatt |
| Steinmetz | 129 | 825 | Spitzhacke | Sammler |
| Jäger | 0 | 300 | Bogen | Sammler (Wild) |
| Bauer | 117 | 106 | Sense | **Feldbau** |
| Müller | 470 | 95 | — | Werkstatt |
| Bäcker | 470 | 94 | Nudelholz | Werkstatt |
| Metzger (Butcher) | 478 | 80 | Hackbeil | Werkstatt |
| Bergmann (Miner) | 583 | 558 | Spitzhacke | im Gebäude |
| Brauer | 530 | 93 | — | Werkstatt |
| Schweinezüchter | 390 | 160 | — | Werkstatt |
| Eselzüchter | 370 | 278 | — | Werkstatt |
| Eisenschmelzer | 950 | 160 | Schmelztiegel | Werkstatt |
| Münzpräger | 1050 | 170 | Schmelztiegel | Werkstatt |
| Schlosser (Metalworker) | 850 | 400 | Zange | Werkstatt |
| Schmied (Armorer) | 940 | 170 | Hammer | Werkstatt |
| Bauarbeiter (Builder) | 0 | 0 | Hammer | Bau |
| Planierer (Planer) | 130 | 0 | Schaufel | Bau |
| Geologe | 0 | 0 | Hammer | Erkundung |
| Schiffsbauer | 1250 | 100 | Hammer | Werkstatt |
| Späher (Scout) | 0 | 0 | Bogen | Spähturm |
| Köhler (CharBurner) | 117 | 106 | Schaufel | **Meiler** |
| Winzer (Winegrower) | 117 | 106 | Schaufel | **Feldbau** |
| Kellermeister (Vintner) | 470 | 95 | — | Werkstatt |
| Tempeldiener | 470 | 95 | Schmelztiegel | Werkstatt |
| Abdecker (Skinner) | 470 | 95 | Hackbeil | Werkstatt |
| Gerber (Tanner) | 470 | 95 | Säge | Werkstatt |
| Rüstungsmacher (LeatherWorker) | 470 | 95 | Zange | Werkstatt |

---

## 5. Produktions-Berechnung (Kern des Rechners)

### 5.1 Produktionszyklus je Ware (GF)

```
Werkstatt-Arbeiter:        cycle = work_length + wait1_length
Sammler (laufen aufs Feld): cycle = work_length + wait1_length + Laufweg
Bergmann:                  cycle = work_length + wait1_length      (arbeitet im Gebäude, kein Laufweg)
Feldbau (Bauer/Winzer):    cycle = Wachstumszeit / FIELDS_NORMAL   (Engpass ist das Feld, nicht der Arbeiter)
Köhler:                    cycle = Schwelzeit / FIELDS_NORMAL
```

**Laufweg der Sammler [ANNAHME: normales Gelände, mittlere Entfernung]:**
`Laufweg = 2 × Ø-Distanz × 20 GF/Feld` mit `Ø-Distanz = round(Arbeitsradius / 2)`.
Laufgeschwindigkeit **20 GF/Feld** ist Quellwert (`StartMoving(dir,20)`, `figures/noFigure.cpp`).
Arbeitsradien (Quelle `figures/nofFarmhand.cpp::GetWorkRadius`, Default ohne Addons):
Holzfäller 6, Förster 6, Steinmetz 8, Fischer 7, Bauer/Winzer 2, Köhler 3. Jäger: Wild streift
umher → **[ANNAHME] Ø-Distanz 7**.

**Feldwachstum (Quellwerte):**
- Getreidefeld / Weinfeld: 3 Stufen × (`GROWING_WAITING_LENGTH 1100` + `GROWING_LENGTH 16`) = **3348 GF** bis erntereif (`nodeObjs/noGrainfield.cpp`, `noGrapefield.cpp`).
- Köhler-Meiler: `SMOLDERING_LENGTH` = **3000 GF** (`nodeObjs/noCharburnerPile.cpp`).
- `FIELDS_NORMAL = 3` ist **[ANNAHME]**: ein Hof hält auf normalem Gelände ~3 Felder/Meiler
  gleichzeitig am Wachsen. Daraus: Bauer-Zyklus ≈ 3348/3 = **1116 GF** ≈ 2× Mühle (565) →
  **2 Bauernhöfe je Mühle** (deckt sich mit der Spielerfahrung).
- Bauer/Winzer machen real getrennte **Pflanz- und Erntefahrten** (`harvest`-Flag in
  `figures/nofFarmer.cpp` / `nofWinegrower.cpp`); das ist im Wachstums-Engpass bereits enthalten.

**Baumwachstum (Förster→Holzfäller, räumlich):** 3×(`WAIT_LENGTH 835` + `GROWING_LENGTH 15`) =
**2550 GF** bis fällbar (`nodeObjs/noTree.h`). Bäume sind keine Lagerware; **[ANNAHME] ~0,5 Förster
je Holzfäller**.

### 5.2 Abgeleitete Größen

```
Produktionszeit (s) = cycle × ms_pro_GF / 1000
Durchsatz (Stück/min) = 60 / Produktionszeit(s) = 1200 / (cycle bei Normal)   ; allg. 60000/(cycle×ms_pro_GF)
```

### 5.3 Empfohlenes Gebäude-Verhältnis (Produktionsketten)

Ein Verbraucher (Zyklus `Tc`) braucht je Eingangsware 1 Stück/Zyklus = Rate `1/Tc`.
Ein Produzent (Zyklus `Tp`) liefert `1/Tp`. Also:

```
Produzenten je Verbraucher = Tp / Tc
```

Beispiel: Mühle `Tc=565`, Bauernhof `Tp=1116` → `1116/565 ≈ 1,98` → **2 Bauernhöfe je Mühle**.
Mehrfach genutzte Vorprodukte summieren ihren Bedarf; Wasser ⇒ Brunnen; Minennahrung ⇒ Fisch
(einfachste Quelle). Transportwege zwischen Gebäuden sind **nicht** modelliert.

### 5.4 Produktions-Bilanz (Planer, über Zeitfenster T GF)

```
Für jedes Gebäude (Menge q, Zyklus cyc):  Rate = q / cyc   [Stück/GF]
Produktion[g] += Rate (für Ausgang g)
Verbrauch[g]  += Rate (für jeden Eingang g; Minen: Sammel-Nahrungsbedarf)
Saldo[g] über T = (Produktion[g] − Verbrauch[g]) × T
```

- **Endprodukt**: Produktion>0 und kein interner Verbrauch.
- **Überschuss/Engpass**: Produktion>0 und Verbrauch>0 → Saldo.
- **Fehlendes Vorprodukt**: Verbrauch>0 ohne Produzent in der Auswahl.
- **Minennahrung**: Gesamtbedarf der Minen wird gegen den Netto-Überschuss an Fisch/Fleisch/Brot
  verrechnet (anteilig nach Verfügbarkeit); Rest = „ungedeckt".
- **Militär/Spähturm/Katapult** sind aus der Bilanz ausgenommen (kein kontinuierlicher Fluss).

---

## 6. Militär (`gameData/MilitaryConsts.h`)

Reihenfolge der 4 Militärgebäude: **Baracke, Wachhaus, Wachturm, Festung**.

| Wert (Quelle) | Baracke | Wachhaus | Wachturm | Festung |
|---|---|---|---|---|
| Soldatenplätze `NUM_TROOPS` | 2 | 3 | 6 | 9 |
| Münz-Plätze `NUM_GOLDS` | 1 | 2 | 4 | 6 |
| Wirkradius `MILITARY_RADIUS` | 8 | 9 | 10 | 11 |

- **Sichtweite** = `Wirkradius + VISUALRANGE_MILITARY(3) + 1` = Radius+4 → 12 / 13 / 14 / 15 Felder
  (`RecalcVisibilitiesAroundPoint`, `buildings/nobMilitary.cpp`).
- **Max. Angriffsweite** = `BASE_ATTACKING_DISTANCE(21) + (Soldatenplätze − 1) × EXTENDED_ATTACKING_DISTANCE(1)`
  → 22 / 23 / 26 / 29 Felder. Voraussetzung: Ziel ist sichtbar **und** begehbarer Weg
  ≤ `MAX_ATTACKING_RUN_DISTANCE(40)`.
- **Ränge** (`NUM_SOLDIER_RANKS=5`): Gefreiter→Obergefreiter→Feldwebel→Offizier→General.
  Trefferpunkte `HITPOINTS = {3,4,5,6,7}`. **1 Münze = 1 Rangaufstieg** ⇒ vom Gefreiten bis General
  = **4 Münzen je Soldat**.
- **Spähturm**: Sichtweite `VISUALRANGE_LOOKOUTTOWER` = **20** Felder.
- **Katapult**: beschießt feindliche Militärgebäude in **`distance < 14`** → max. 13 Felder
  (`figures/nofCatapultMan.cpp`).

### 6.1 Soldaten- & Münzbedarf

- **Rekrutierung 1 Soldat (Gefreiter)** = `1 Schwert + 1 Schild + 1 Bier + 1 Gehilfe`
  (`buildings/nobBaseWarehouse.cpp`, `max_recruits = min(Sword, Shield, Beer, Helper)`).
- **Beförderung**: Münzen je Gebäude = Soldaten × Ziel-Rang (0–4).
- Waffen: Waffenschmiede verbraucht `1 Eisen + 1 Kohle` je Schwert/Schild.
  Münzen: Münzprägerei `1 Gold + 1 Kohle` je Münze.

---

## 7. Tempel — Sonderproduktion (`figures/nofTempleServant.cpp`)

Eingang je Zyklus: **Wein + Fleisch + Brot** (alle drei). Ausgang je nach `productionMode`:

- **fest eingestellt** → Eisenerz **oder** Kohle **oder** Stein (genau eine Ware)
- **Zufallsmodus** → je 25 % **Gold / Eisenerz / Kohle / Stein**

Für die Bilanz: fester Modus = volle Rate auf die gewählte Ware; Zufall = ¼ Rate je Ware
(Erwartungswert). Zyklus = 470+95 = 565 GF.

---

## 8. Bau-Mechanik (`figures/nofBuilder.cpp`, `buildings/noBuildingSite.cpp`)

- Jede **Ware (Brett ODER Stein) = 8 Bauschritte** (`building_steps_available = 8`).
  → `Bauschritte = (Bretter + Steine) × 8`.
- Je Bauschritt ≈ **40 GF** (Bau-Event) **+ ~17 GF** (Free-Walk) = **~57 GF** [≈ aus Quelle].
- **Reine Bauzeit (1 Bauarbeiter, ohne Wege)** = `Bauschritte × 57 GF`.
- **Planieren**: nur **House (mittel), Castle (groß), Harbor** brauchen vorher einen **Planierer**
  (`noBuildingSite.cpp`); **Hütte (klein) und Bergwerk nicht**. Planierer-`work_length` = 130 GF/Feld.

### 8.1 Geschätzte parallele Bauzeit (Modell des Rechners)

Mit `B` = Bauarbeiter, `P` = Planierer (aus Start-Güter, §9), `N` = Gebäude,
`planerN` = Anzahl mittlerer/großer Gebäude, `material` = Bretter+Steine gesamt:

```
effB         = min(B, N)
Ø-Distanz(N) = 4 + √N                          [ANNAHME: Siedlung breitet sich aus]
Weg/Gebäude  = round(2 × Ø-Distanz × 20 GF)
Bauarbeiter-Phase = (Σ Bauschritte×57 + N × Weg/Gebäude) / effB
Planier-Vorlauf   = PLANER_GF + Weg/Gebäude    (mit PLANER_GF ≈ 6 Felder × 130 = 780 GF [ANNAHME])
Planier-Phase     = planerN × (PLANER_GF + Weg/Gebäude) / min(P, planerN)
Lager-Ausgabe     = material × 25 GF           (siehe §9: 1 Gut je ~25 GF aus 1 Lager)
Geschätzte Bauzeit = max( Bauarbeiter-Phase + Planier-Vorlauf , Planier-Phase , Lager-Ausgabe )
"gleichzeitig gebaut" = effB
```

---

## 9. Nachschub & Anfangsausstattung (`buildings/nobBaseWarehouse.cpp`, `nobHQ.cpp`)

### 9.1 Raten neuer Einheiten (Quellwerte)

- **Gehilfen-Produktion** im Lager/HQ: `PRODUCE_HELPERS_GF(150) + RANDOM(20)` → **1 Gehilfe je 150–170 GF**.
- **Facharbeiter** entstehen **sofort** aus `1 Gehilfe + 1 Werkzeug` (`TryRecruitJob`, ohne Timer).
  Berufe ohne Werkzeug (Müller, Bäcker, Brauer, Schweine-/Eselzüchter, Kellermeister) brauchen nur
  einen Gehilfen. Engpass ist daher die Gehilfen-Rate bzw. das passende Werkzeug.
- **Soldaten-Rekrutierung**: `RECRUITE_GF(200) + RANDOM(200)` → **1 Soldat je 200–400 GF**.
- **Lager-Ausgabe**: ein Lager gibt über **eine** Tür nur **1 Gut/Figur je `LEAVE_INTERVAL(20) + RANDOM(10)` ≈ 25 GF** aus.
  Damit ist die Materialzufuhr zu Baustellen begrenzt.

### 9.2 Werkzeug→Facharbeiter-Deckung (Planer-Logik)

Bedarf je Beruf wird gedeckt durch: **1.** vorhandene Start-Facharbeiter, **2.** Start-Werkzeuge
(berufsübergreifend geteilter Vorrat, je Werkzeug), **3.** Rest muss in der Schlosserei produziert werden.

### 9.3 Start-Inventar je Stufe (Quellwerte `nobHQ.cpp::getStartInventory`)

Stufen: **Sehr wenig (VLow) · Wenig (Low) · Normal · Viel (ALot)**. Mengen verdoppeln sich je Stufe.

**Baumaterial & Waren:**

| Ware | VLow | Low | Normal | ALot |
|---|---|---|---|---|
| Bretter | 11 | 22 | 44 | 88 |
| Steine | 17 | 34 | 68 | 136 |
| Baumstamm | 6 | 12 | 24 | 48 |
| Brot | 2 | 4 | 8 | 16 |
| Fisch | 1 | 2 | 4 | 8 |
| Fleisch | 0 | 3 | 6 | 12 |
| Bier | 0 | 0 | 6 | 12 |
| Eisenerz | 4 | 8 | 16 | 32 |
| Kohle | 4 | 8 | 16 | 32 |
| Schwert | 0 | 0 | 6 | 12 |
| Boot | 0 | 6 | 12 | 24 |

**Werkzeuge:** Hammer 4/8/16/32 · Axt 1/3/6/12 · Säge 0/1/2/4 · Spitzhacke 0/1/2/4 ·
Schaufel 1/2/4/8 · Schmelztiegel 1/2/4/8 · Angel 1/3/6/12 · Sense 2/4/8/16 ·
Hackbeil 0/1/2/4 · Nudelholz 1/1/2/4 · Bogen 0/1/2/4 · Zange 1/0/0/0.

**Personal (Auswahl):** Bauarbeiter 2/5/10/20 · Planierer 1/3/6/12 · Gehilfen 13/26/52/104 ·
Holzfäller 2/4/8/16 · Förster·Säger·Steinmetz je 1/2/4/8 · Jäger 1/1/2/4 · Bergmann 2/5/10/20 ·
Schlosser 0/1/2/4 · Schmied 1/2/4/8 · Späher 1/1/2/4 · Geologe 2/3/6/12 · Esel 2/4/8/16 ·
Soldat (Gefreiter) 13/26/46/92.
*(Bauer, Müller, Bäcker, Metzger, Brauer, Schmelzer, Münzpräger, Schiffsbauer u. a. = 0 in allen Stufen.)*

---

## 10. Worked Examples

1. **2 Bauernhöfe je Mühle**: Bauer-Zyklus 3348/3=1116 GF, Müller 565 GF → 1116/565≈1,98.
2. **Bretter pro Minute (Sägewerk, Normal)**: Zyklus 479+96=575 GF = 28,75 s → 60/28,75 ≈ **2,09 Bretter/min**.
3. **Festung-Bauzeit (1 Bauarbeiter, Normal)**: (4+7)×8=88 Bauschritte ×57=5016 GF ×0,05 = **~251 s**.
4. **Tempel General-Armee**: 1 Festung (9 Soldaten) bis General = 9×4 = **36 Münzen**, dazu 9 Schwerter
   + 9 Schilde + 9 Bier zur Rekrutierung.
5. **Eisenkette**: Eisenschmelze (Zyklus 1110) braucht Eisenerz + Kohle; je 1 Eisenmine/Kohlemine
   (Zyklus 1141) → ≈ 1141/1110 ≈ 1,03 → je **1 Mine** plus Nahrungsversorgung.

---

## 11. Quellenverzeichnis (Dateien im s25client)

| Datei | Inhalt |
|---|---|
| `gameData/GameConsts.h` | Spieltempo (`SPEED_GF_LENGTHS`) |
| `gameData/BuildingConsts.h` | `BUILDING_COSTS`, `BUILDING_SIZE`, `BLD_WORK_DESC` |
| `gameTypes/BuildingTypes.h` | `BldWorkDescription` (`useOneWareEach` etc.) |
| `gameData/JobConsts.cpp` | `work_length`, `wait1_length`, Werkzeug je Beruf |
| `gameTypes/GoodTypes.h`, `JobTypes.h` | Waren- und Berufs-Enums, Soldatenränge |
| `figures/noFigure.cpp` | Laufgeschwindigkeit 20 GF/Feld |
| `figures/nofFarmhand.cpp` | Arbeitsradien der Sammler |
| `figures/nofFarmer.cpp`, `nofWinegrower.cpp` | Pflanz-/Ernte-Logik |
| `figures/nofBuilder.cpp`, `buildings/noBuildingSite.cpp` | Bauschritte, Planier-Bedarf |
| `figures/nofPlaner.cpp` | Planierer (work_length 130) |
| `figures/nofTempleServant.cpp` | Tempel-Produktionsmodi |
| `figures/nofCatapultMan.cpp` | Katapult-Reichweite (<14) |
| `nodeObjs/noTree.h`, `noGrainfield.cpp`, `noGrapefield.cpp`, `noCharburnerPile.cpp` | Wachstums-/Schwelzeiten |
| `gameData/MilitaryConsts.h` | Truppen, Münzen, Radius, HP, Sicht-/Angriffsdistanzen |
| `buildings/nobBaseWarehouse.cpp` | Rekrutierung, Gehilfen, Lager-Ausgabe |
| `buildings/nobHQ.cpp` | Anfangsausstattung je Stufe |
| `buildings/nobMilitary.cpp` | Sicht-/Angriffsberechnung |
