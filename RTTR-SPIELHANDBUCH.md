# Return to the Roots (RTTR) – Spielprinzip & Spieler-Handbuch

Ein vollständiger Überblick über das Spiel *Return to the Roots* – ein
freies, modernisiertes Remake von **Die Siedler II** – mit allen für einen
Spieler relevanten Informationen.

> **Quelle:** Alle konkreten Zahlen, Produktionsketten, Baukosten und
> Militärwerte stammen aus den Spieldaten des Repositories
> [`Return-To-The-Roots/s25client`](https://github.com/Return-To-The-Roots/s25client),
> insbesondere aus `libs/s25main/gameData/` (`BuildingConsts.{h,cpp}`,
> `MilitaryConsts.h`, `NationConsts.h`, `GoodConsts`, `JobConsts`) sowie den
> Enum-Definitionen unter `libs/s25main/gameTypes/`.

---

## 1. Worum geht es?

RTTR ist eine **Aufbau- und Echtzeit-Wirtschaftssimulation mit
Militärkomponente**. Du baust aus einem einzigen Hauptquartier heraus eine
Siedlung auf, errichtest ein dichtes Netz aus **Produktionsgebäuden**, verbindest
alles mit **Straßen**, und dehnst dein **Territorium** durch Militärgebäude aus,
bis du das Spielziel erreichst (meist die Gegner besiegst).

Das Herzstück ist die **Warenwirtschaft**: Fast jedes Gut wird aus anderen
Gütern in mehrstufigen **Produktionsketten** hergestellt. Wenn irgendwo
Nachschub fehlt, stockt die ganze Kette – gutes Logistik- und Wirtschafts­
management entscheidet das Spiel.

**Kernschleife:**

```
Territorium sichern (Militär)  →  Rohstoffe erschließen (Geologe, Minen)
        ↑                                        ↓
   Soldaten ausbilden  ←  Waffen & Gold  ←  Produktionsketten aufbauen
```

---

## 2. Spielziel & Siegbedingungen

Das Ziel wird beim Erstellen der Partie gewählt (`GameObjective`):

| Ziel | Bedeutung |
|------|-----------|
| **None** (Kein) | Freies Spiel ohne festes Siegziel – Sandbox/Endlosspiel. |
| **Conquer 3/4** | Wer **drei Viertel** der Landfläche kontrolliert, gewinnt. |
| **Total Domination** | Sieg erst, wenn **alle Gegner vollständig** ausgelöscht sind. |
| **Economy Mode** | Wirtschaftswettlauf: Es zählt, wer in einer Zeitspanne die meisten vorgegebenen Güter produziert. |
| **Tournament 1–5** | Turniermodus mit fester Zeitbegrenzung (unterschiedliche Längen). |

Eine **Niederlage** erleidest du, wenn dein gesamtes Territorium/deine Gebäude
verloren gehen, oder wenn du **aufgibst** (`Surrender`).

---

## 3. Das Grundprinzip: Träger, Flaggen & Straßen

Waren bewegen sich nicht „magisch", sondern werden von **Trägern** über ein
**Straßennetz** transportiert.

* **Flaggen** sind die Knotenpunkte des Wegenetzes. An jeder Flagge werden Waren
  von einem Träger zum nächsten weitergereicht und können sich stapeln.
* **Straßen** verbinden je zwei Flaggen. Jeder **Straßenabschnitt** wird von
  **genau einem Träger** bedient. Stark genutzte Wege brauchen mehr Durchsatz.
* **Esel (Pack-Esel):** Auf vielbefahrenen Straßen kannst du Esel einsetzen
  (gezüchtet in der Eselzucht), die mehr Waren gleichzeitig tragen.
* **Wegaufwertung (`UpgradeRoad`):** Normale Wege lassen sich zu Eselstraßen
  aufwerten.
* **Wasserwege:** Über Flüsse/Seen können Boot-Straßen (Fährträger) gelegt
  werden.

Jedes Gebäude besitzt **eine eigene Flagge** (meist an der rechten unteren Ecke),
über die es ans Netz angeschlossen wird. **Ohne Anbindung ans HQ funktioniert
kein Gebäude.**

---

## 4. Das Hauptquartier (HQ) & Spielstart

Das **Hauptquartier** ist dein Zentrum: großes Lager, Quelle der ersten
Arbeiter, Waren und Soldaten – und gleichzeitig ein Militärgebäude
(Radius 9 Knoten, eigene Reservebesatzung).

Die **Startausstattung** hängt von der Einstellung `StartWares` ab:

| `StartWares` | Bedeutung |
|--------------|-----------|
| **VLow** | Sehr wenig Startmaterial – harte Eröffnung. |
| **Low** | Wenig. |
| **Normal** | Standardausstattung. |
| **A Lot** | Viel Material und Personal zum schnellen Start. |

Im HQ (und in jedem Lagerhaus/Hafen) kannst du per **Inventareinstellungen**
festlegen, ob bestimmte Waren/Berufe **eingelagert**, **ausgelagert** oder
**gesperrt** werden (siehe [Abschnitt 8](#8-lager-verteilung--logistik)).

---

## 5. Bauen

### 5.1 Bauplätze & Bauqualität

Jeder Geländepunkt hat eine **Bauqualität**, die bestimmt, was dort errichtet
werden darf. Die Gebäude sind in Größenklassen eingeteilt (`BUILDING_SIZE`):

| Klasse | Beispiele | Benötigter Bauplatz |
|--------|-----------|---------------------|
| **Hut (Hütte)** | Holzfäller, Förster, Steinmetz, Fischer, Jäger, Brunnen, Baracke | kleinster Platz |
| **House (Haus)** | Sägewerk, Bäckerei, Schmiede, Eisenschmelze, Wachturm … | mittlerer Platz |
| **Castle (Burg/Groß)** | Bauernhof, Schweinezucht, Festung, Tempel, HQ … | großer Platz |
| **Mine** | Granit-, Kohle-, Eisen-, Goldmine | nur an **Bergen/Gebirge** |
| **Harbor (Hafen)** | Hafengebäude | nur an markierten **Hafenplätzen** an der Küste |

Größere Gebäude brauchen größere freie Plätze; Hindernisse, Hänge und fremdes
Territorium schränken die Bauqualität ein.

### 5.2 Baumaterial

Fast jedes Gebäude kostet **Bretter** (`Boards`) und **Steine** (`Stones`).
Den Bau führt ein **Bauhelfer** aus; ein **Planierer** ebnet zuvor das Gelände.

**Baukosten (Bretter / Steine)** – aus `BUILDING_COSTS`:

| Gebäude | Bretter | Steine | | Gebäude | Bretter | Steine |
|---------|:------:|:-----:|---|---------|:------:|:-----:|
| Baracke | 2 | 0 | | Köhlerei | 4 | 3 |
| Wachhaus | 2 | 3 | | Schweinezucht | 3 | 3 |
| Gerberhaus (Skinner) | 2 | 0 | | Lagerhaus | 4 | 3 |
| Wachturm | 3 | 5 | | Mühle | 2 | 2 |
| Weinberg | 4 | 4 | | Bäckerei | 2 | 2 |
| Weinkellerei | 2 | 3 | | Sägewerk | 2 | 2 |
| Tempel | 4 | 7 | | Münzprägerei | 2 | 2 |
| Gerberei | 2 | 2 | | Brunnen | 2 | 0 |
| Festung | 4 | 7 | | Werft | 2 | 3 |
| Granit-/Kohle-/Eisen-/Goldmine | 4 | 0 | | Bauernhof | 3 | 3 |
| Spähturm | 4 | 0 | | Eselzucht | 3 | 3 |
| Lederwerk | 2 | 2 | | Hafengebäude | 4 | 6 |
| Katapult | 4 | 2 | | Holzfäller/Fischer/Steinmetz/Förster/Jäger | 2 | 0 |
| Schlachthaus / Brauerei / Schmiede / Schlosserei / Eisenschmelze | 2 | 2 | | Hauptquartier | – | – |

> Minen kosten **keine Steine** (nur 4 Bretter), benötigen aber einen
> Gebirgs-Bauplatz.

### 5.3 Ablauf eines Baus

1. Du wählst Gebäudetyp und Bauplatz (`SetBuildingsite`).
2. Es entsteht eine **Baustelle**; Bretter und Steine werden angeliefert.
3. Bauhelfer/Planierer errichten das Gebäude.
4. Der passende **Facharbeiter** (und ggf. Werkzeug) zieht ein – erst dann
   produziert das Gebäude.

Gebäude lassen sich jederzeit **abreißen** (`DestroyBuilding`), Flaggen und
Straßen ebenso (`DestroyFlag`, `DestroyRoad`).

---

## 6. Die Wirtschaft: Produktionsketten

Jedes Produktionsgebäude hat einen **Arbeiter**, verbraucht **Eingangswaren**
und stellt eine **Ausgangsware** her. Die folgende Tabelle ist die zentrale
Referenz (aus `BLD_WORK_DESC`):

| Gebäude | Arbeiter | Eingang | → Ausgang |
|---------|----------|---------|-----------|
| **Förster** | Förster | – | pflanzt **Bäume** |
| **Holzfäller** | Holzfäller | (Bäume) | **Holz** |
| **Sägewerk** | Zimmermann | Holz | **Bretter** |
| **Steinmetz** | Steinmetz | (Felsen) | **Steine** |
| **Brunnen** | Hilfsarbeiter | – | **Wasser** |
| **Fischerei** | Fischer | (Fischgründe) | **Fisch** |
| **Jagdhütte** | Jäger | (Wild) | **Fleisch** |
| **Bauernhof** | Bauer | – | **Getreide** |
| **Mühle** | Müller | Getreide | **Mehl** |
| **Bäckerei** | Bäcker | Mehl + Wasser | **Brot** |
| **Schweinezucht** | Schweinezüchter | Getreide + Wasser | **Schinken** |
| **Schlachthaus** | Metzger | Schinken | **Fleisch** |
| **Brauerei** | Brauer | Getreide + Wasser | **Bier** |
| **Eselzucht** | Eselzüchter | Getreide + Wasser | **Pack-Esel** |
| **Granitmine** | Bergmann | Nahrung* | **Steine** |
| **Kohlemine** | Bergmann | Nahrung* | **Kohle** |
| **Eisenmine** | Bergmann | Nahrung* | **Eisenerz** |
| **Goldmine** | Bergmann | Nahrung* | **Gold** |
| **Köhlerei** | Köhler | Holz + Getreide | **Kohle** |
| **Eisenschmelze** | Eisengießer | Eisenerz + Kohle | **Eisen** |
| **Schlosserei (Metallwerk)** | Schlosser | Eisen + Bretter | **Werkzeuge** |
| **Schmiede (Waffenschmiede)** | Waffenschmied | Eisen + Kohle | **Schwert + Schild** |
| **Münzprägerei** | Münzer | Gold + Kohle | **Goldmünzen** |
| **Werft** | Schiffbauer | Bretter | **Boote / Schiffe** |
| **Gerberhaus (Skinner)** | Abdecker | (Schinken/Tiere) | **Häute** |
| **Gerberei** | Gerber | Häute + Bretter | **Leder** |
| **Lederwerk** | Lederarbeiter | Leder | **Rüstung** |
| **Weinberg** | Winzer | Holz + Wasser | **Trauben** |
| **Weinkellerei** | Kellermeister | Trauben | **Wein** |
| **Tempel** | Tempeldiener | Wein + Fleisch + Brot | **Segen**: Gold / Eisenerz / Kohle / Stein |

> \* **Nahrung für Minen:** Bergleute essen **Fisch, Fleisch oder Brot**
> (beliebig). Ohne Nahrung fördert eine Mine nichts.

### 6.1 Die wichtigsten Ketten im Überblick

**Holz & Bau:**
```
Förster → (Bäume) → Holzfäller → Holz → Sägewerk → Bretter
Steinmetz → Steine          (oder Granitmine → Steine)
```

**Nahrung (für Bergleute):**
```
Bauernhof → Getreide → Mühle → Mehl → Bäckerei (+Wasser) → Brot
Fischer → Fisch
Jäger → Fleisch
Bauernhof → Getreide → Schweinezucht (+Wasser) → Schinken → Schlachter → Fleisch
```

**Eisen & Werkzeuge/Waffen:**
```
Eisenmine → Eisenerz ┐
Kohlemine → Kohle    ┴→ Eisenschmelze → Eisen ┬→ Schlosserei (+Bretter) → Werkzeuge
                                              └→ Schmiede   (+Kohle)    → Schwert + Schild
```

**Gold & Soldaten-Beförderung:**
```
Goldmine → Gold ┐
Kohlemine → Kohle ┴→ Münzprägerei → Goldmünzen → Militärgebäude (Beförderung)
```

**Soldaten-Rekrutierung (im HQ/Lagerhaus):**
```
Bier + Schwert + Schild  →  1 neuer Soldat (Gefreiter)
```

**Rüstung (Leder-Kette):**
```
Skinner → Häute → Gerberei (+Bretter) → Leder → Lederwerk → Rüstung → Militärgebäude
```

**Wein & Tempel (Ersatz bei erschöpften Minen):**
```
Weinberg → Trauben → Weinkellerei → Wein ┐
Fleisch + Brot                           ┴→ Tempel → Gold / Eisenerz / Kohle / Stein
```

> **Werkzeuge** werden gebraucht, damit neue Facharbeiter ihren Beruf ausüben
> können (z. B. Axt für den Holzfäller, Spitzhacke für den Bergmann). Gehen die
> passenden Werkzeuge aus, stellt die **Schlosserei** Nachschub her – steuerbar
> über die Werkzeug-Einstellungen.

### 6.2 Wirtschaftsdiagramm (Gesamtübersicht)

Das folgende Diagramm zeigt alle Produktionsketten auf einen Blick.
**Durchgezogene Pfeile** = „wird verarbeitet zu" (Beschriftung = verarbeitendes
Gebäude), **gepunktete Pfeile** = Nahrung für die Minen.
Farben: 🟩 Rohstoff · 🟦 Zwischenprodukt · 🟥 Verbraucher/Ziel.

```mermaid
flowchart TD
  classDef raw  fill:#e7f5d8,stroke:#4f8a10,color:#1b3a09;
  classDef mid  fill:#dbeafe,stroke:#1e40af,color:#0b1f4d;
  classDef sink fill:#fde2e2,stroke:#b91c1c,color:#4c0a0a;

  %% ---------- Rohstoffe ----------
  Holz["Holz<br/>(Förster→Holzfäller)"]:::raw
  Steine["Steine<br/>(Steinmetz / Granitmine)"]:::raw
  Wasser["Wasser<br/>(Brunnen)"]:::raw
  Getreide["Getreide<br/>(Bauernhof)"]:::raw
  Fisch["Fisch<br/>(Fischer)"]:::raw
  Kohle["Kohle<br/>(Kohlemine / Köhlerei)"]:::raw
  Eisenerz["Eisenerz<br/>(Eisenmine)"]:::raw
  Gold["Gold<br/>(Goldmine / Tempel)"]:::raw

  %% ---------- Minen ----------
  Minen[/"Minen (Bergmann)"/]:::raw
  Fisch -. Nahrung .-> Minen
  Fleisch -. Nahrung .-> Minen
  Brot -. Nahrung .-> Minen
  Minen --> Steine
  Minen --> Kohle
  Minen --> Eisenerz
  Minen --> Gold

  %% ---------- Nahrungskette ----------
  Mehl([Mehl]):::mid
  Brot([Brot]):::mid
  Schinken([Schinken]):::mid
  Fleisch["Fleisch<br/>(Jäger / Schlachthaus)"]:::mid
  Getreide -->|Mühle| Mehl
  Mehl & Wasser -->|Bäckerei| Brot
  Getreide & Wasser -->|Schweinezucht| Schinken
  Schinken -->|Schlachthaus| Fleisch

  %% ---------- Holz/Bau ----------
  Bretter([Bretter]):::mid
  Holz -->|Sägewerk| Bretter
  Holz & Getreide -->|Köhlerei| Kohle

  %% ---------- Metall ----------
  Eisen([Eisen]):::mid
  Werkzeuge([Werkzeuge]):::mid
  Waffen([Schwert + Schild]):::mid
  Muenzen([Goldmünzen]):::mid
  Eisenerz & Kohle -->|Eisenschmelze| Eisen
  Eisen & Bretter -->|Schlosserei| Werkzeuge
  Eisen & Kohle -->|Schmiede| Waffen
  Gold & Kohle -->|Münzprägerei| Muenzen

  %% ---------- Bier / Esel / Schiffe ----------
  Bier([Bier]):::mid
  Esel([Pack-Esel]):::mid
  Schiffe([Boote / Schiffe]):::mid
  Getreide & Wasser -->|Brauerei| Bier
  Getreide & Wasser -->|Eselzucht| Esel
  Bretter -->|Werft| Schiffe

  %% ---------- Leder-Kette ----------
  Haeute([Häute]):::mid
  Leder([Leder]):::mid
  Ruestung([Rüstung]):::mid
  Schinken -->|Skinner| Haeute
  Haeute & Bretter -->|Gerberei| Leder
  Leder -->|Lederwerk| Ruestung

  %% ---------- Wein / Tempel ----------
  Trauben([Trauben]):::mid
  Wein([Wein]):::mid
  Holz & Wasser -->|Weinberg| Trauben
  Trauben -->|Weinkellerei| Wein
  Wein & Fleisch & Brot -->|Tempel| Gold

  %% ---------- Verbraucher / Ziele ----------
  Bau{{"Gebäudebau"}}:::sink
  Soldat{{"neuer Soldat"}}:::sink
  Militaer{{"Militärgebäude"}}:::sink
  Arbeiter{{"Facharbeiter einsetzbar"}}:::sink
  Transport{{"Straßennetz / Transport"}}:::sink
  Bretter --> Bau
  Steine --> Bau
  Bier & Waffen --> Soldat
  Muenzen -->|Beförderung| Militaer
  Ruestung --> Militaer
  Werkzeuge --> Arbeiter
  Esel --> Transport
```

> Liest sich am besten auf GitHub oder in einem Markdown-Viewer mit
> Mermaid-Unterstützung. Knoten mit `&` im Diagramm bündeln mehrere
> Eingangswaren, die dasselbe Gebäude benötigt.

---

## 7. Rohstoffe, Bergbau & Spezialisten

### 7.1 Geologe – Vorkommen finden

Bevor du eine Mine baust, musst du wissen, **wo** im Gebirge welcher Rohstoff
liegt. Dazu schickst du einen **Geologen** von einer Flagge aus los
(`CallSpecialist` mit Beruf *Geologe*). Er erkundet das Gebirge und setzt
**Schilder**:

* Schild mit Symbol → hier liegt **Kohle / Eisenerz / Gold / Granit** (Menge
  durch Schildgröße angedeutet).
* Leeres Schild → hier ist nichts.

### 7.2 Minen & Erschöpfung

Minen fördern nur, solange das Vorkommen reicht – die meisten Vorkommen sind
**endlich**. Ist eine Mine erschöpft, hört sie auf zu fördern. Gegenmaßnahmen:

* **Tempel-Segen** (Wein-Addon): liefert Gold/Eisenerz/Kohle/Stein auch ohne Mine.
* **Köhlerei:** ersetzt die Kohlemine vollständig (Holz + Getreide → Kohle).
* Diverse **Addons** machen Minen unerschöpflich oder verändern Vorkommen
  (siehe [Abschnitt 12](#12-spieleinstellungen-ggs--addons)).

### 7.3 Späher & Aufklärung

* **Späher** (`CallSpecialist`, Beruf *Späher*): erkundet unbekanntes Gelände
  in der Nähe (Sichtweite 3).
* **Spähturm:** dauerhaftes Aufklärungsgebäude mit großer Sicht (Reichweite 20).
* **Militärgebäude** und **Soldaten** geben ebenfalls Sicht (Militärgebäude
  +3 über die Grenzweite, Soldaten 2).

---

## 8. Lager, Verteilung & Logistik

Über mehrere Regler steuerst du, **wohin** Waren fließen und **was** wo gelagert
wird. Diese Feinsteuerung ist im Spätspiel entscheidend.

### 8.1 Warenverteilung (`ChangeDistribution`)

Manche Waren werden von **mehreren** Gebäudetypen nachgefragt (z. B. Kohle von
Eisenschmelze, Schmiede und Münzprägerei). Mit der Verteilung legst du in
Prozent fest, **welcher Abnehmer wie viel** von einer knappen Ware bekommt.

### 8.2 Baureihenfolge (`ChangeBuildOrder`)

Bestimmt, in welcher **Priorität** Baustellen mit knappem Baumaterial beliefert
werden – entweder nach einer Standardordnung oder einer **eigenen Reihenfolge**.

### 8.3 Transportprioritäten (`ChangeTransport`)

Legt fest, welche **Warengruppen** an den Flaggen **bevorzugt** weitertransportiert
werden, wenn an einer Flagge mehrere Waren auf einen Träger warten (z. B. Bretter
vor Bier).

### 8.4 Werkzeug-Einstellung (`ChangeTools`)

Du gibst vor, **welche Werkzeuge** die Schlosserei in welcher Menge herstellen
soll (Bestellmengen pro Werkzeugtyp).

### 8.5 Lagerhäuser & Inventareinstellungen

**Lagerhäuser** (und Häfen) verkürzen Transportwege und puffern Waren. Für jedes
Lager (inkl. HQ) kannst du je Ware/Beruf einen **Inventarmodus** setzen
(`InventorySetting`):

| Modus | Wirkung |
|-------|---------|
| **Stop (Einlagern)** | Ware wird hier gehalten / normale Lagerung. |
| **Send (Auslagern)** | Ware wird aktiv aus diesem Lager **herausgeschickt**. |
| **Collect (Einsammeln)** | Ware wird zu diesem Lager **hingezogen**. |

> `Collect` schließt die anderen Flags aus; sinnvolle Kombination ist nur
> `Stop`+`Send`. (Intern ein Bitfeld, siehe Protokoll-Doku.)

### 8.6 HQ-Reserve (`ChangeReserve`)

Im HQ legst du je Soldatenrang fest, **wie viele Soldaten als Wachreserve**
zurückgehalten werden (verlassen das HQ nicht für die Besetzung anderer
Gebäude).

---

## 9. Militär & Territorium

### 9.1 Territorium ausdehnen

Dein **Land** wächst, indem du **Militärgebäude** an der Grenze baust und mit
Soldaten besetzt. Jedes besetzte Militärgebäude beansprucht einen kreisförmigen
**Landradius**. Nur auf **eigenem Land** kannst du bauen und Rohstoffe abbauen –
deshalb ist militärische Expansion zugleich **wirtschaftliche Expansion**.

### 9.2 Die vier Militärgebäude

Werte aus `MilitaryConsts.h` (für alle Völker identisch):

| Gebäude | Größe | Besatzung | Goldplätze | Landradius |
|---------|-------|:---------:|:----------:|:----------:|
| **Baracke** | Hütte | 2 | 1 | 8 |
| **Wachhaus** | Hütte | 3 | 2 | 9 |
| **Wachturm** | Haus | 6 | 4 | 10 |
| **Festung** | Burg | 9 | 6 | 11 |

(Das **HQ** wirkt wie ein Militärgebäude mit Radius 9.)

### 9.3 Soldaten: Ränge & Stärke

Es gibt **5 Ränge** (schwächster zuerst), mit steigenden Trefferpunkten
(`HITPOINTS`):

| Rang | Trefferpunkte |
|------|:-------------:|
| **Gefreiter** (Private) | 3 |
| **Obergefreiter** (Private First Class) | 4 |
| **Unteroffizier** (Sergeant) | 5 |
| **Offizier** (Officer) | 6 |
| **General** | 7 |

* **Rekrutierung:** Aus **1 Bier + 1 Schwert + 1 Schild** entsteht im HQ/Lager
  ein neuer **Gefreiter**.
* **Beförderung:** **Goldmünzen** in Militärgebäuden bilden die Soldaten weiter
  (über Zeit steigt der Rang). Mit der Gold-Taste lässt sich die Münzzufuhr je
  Gebäude **stoppen** (`SetCoinsAllowed`) – z. B. um Gold zu sparen.
* **Genesung:** Verwundete Soldaten heilen in Militärgebäuden langsam wieder auf.
* **Rüstung (Armor-Addon):** Im Lederwerk gefertigte Rüstung lässt einen
  Soldaten **einen zusätzlichen Treffer** überstehen (auch gegen Katapulte) –
  geht aber bei Treffer verloren.

### 9.4 Angriff & Verteidigung

* **Angriff (`Attack`):** Du wählst ein **feindliches Militärgebäude** in
  Reichweite und schickst eine Anzahl Soldaten (**stark oder schwach**). Sie
  laufen zum Ziel und kämpfen 1‑gegen‑1 vor dem Gebäude.
  * Volle Angriffsstärke bis ~21 Knoten Distanz; größere Distanzen reduzieren die
    Zahl möglicher Angreifer; max. Laufweg ~40 Knoten.
* **Eroberung:** Sind alle Verteidiger besiegt, **besetzen** deine Soldaten das
  Gebäude – das umliegende Land wird deins.
* **Verteidigung:** Angegriffene Gebäude schicken Verteidiger heraus; wie
  aggressiv verteidigt wird, steuern die Militäreinstellungen.
* **Katapult:** Beschießt automatisch nahe **feindliche Militärgebäude** mit
  Steinen (Fernkampf) – wirksames Belagerungsgerät.

### 9.5 Militäreinstellungen (`ChangeMilitary`)

Acht Schieberegler steuern dein Militärverhalten (`MilitarySettings`, Index 0–7):

| # | Regler | Bedeutung |
|--:|--------|-----------|
| 0 | **Rekrutierungsrate** | Anteil der Bevölkerung, der zu Soldaten wird. |
| 1 | **Verteidigerstärke** | Wie hochrangig Verteidiger eingesetzt werden. |
| 2 | **Aktive Verteidiger** | Wahrscheinlichkeit, dass ein Soldat dem Angreifer entgegengeht. |
| 3 | **Angriffsstärke** | Anteil verfügbarer Soldaten, der für Angriffe genutzt wird. |
| 4 | **Besatzung Inland** | Truppenstärke tief im eigenen Gebiet. |
| 5 | **Besatzung Mittelland** | Truppenstärke in mittlerer Grenzlage. |
| 6 | **Besatzung Hafenplätze** | Truppenstärke an Hafenpositionen. |
| 7 | **Besatzung Grenze** | Truppenstärke an der vordersten Front. |

> Tendenz: Gebäude **tief im Inland** brauchen kaum Besatzung (Soldaten werden
> frei für die Front), **Grenzgebäude** sollten voll besetzt sein. Über
> **Truppenlimit** (`SetTroopLimit`) lässt sich die Sollstärke je Gebäude und
> Rang zusätzlich feinjustieren.

---

## 10. See, Schifffahrt & Expeditionen

Auf Karten mit Wasser kommt eine ganze Seemechanik hinzu.

* **Hafengebäude:** nur an speziellen **Hafenplätzen** baubar. Lädt Schiffe,
  lagert Waren und ist Ausgangspunkt für Expeditionen.
* **Werft:** baut **Boote** (für Wasserwege/Fährträger) und große **Schiffe**.
  Mit `SetShipyardMode` schaltest du zwischen Boots- und Schiffsbau um.
* **Schiffstransport:** Schiffe transportieren Waren und Siedler zwischen Häfen
  über offenes Wasser.
* **Expedition (`StartStopExpedition`):** Im Hafen wird ein Schiff mit
  Baumaterial und einem Siedlertrupp beladen. Es sticht in See; an einem neuen
  Küstenplatz gründest du per `ExpeditionCommand` (*FoundColony*) ein **neues
  Hauptquartier** – so erschließt du **andere Inseln/Kontinente**. Per
  Richtungsbefehl (`North`, `SouthEast`, …) steuerst du das Expeditionsschiff
  weiter, oder brichst ab (*CancelExpedition*).
* **Erkundungsexpedition (`StartStopExplorationExpedition`):** Schiff mit großer
  Sicht (Reichweite 12) zum Aufdecken der Seekarte.
* **Seeangriff (`SeaAttack`):** Soldaten werden per Schiff zu einem feindlichen
  Küsten-Militärgebäude gebracht und greifen an (Hafen-Reichweite ~15 Knoten).
* **Handel (`Trade`):** Über Land (oder See, je nach Karte) lassen sich **Waren
  oder Siedler** an **verbündete** Spieler schicken.

---

## 11. Diplomatie: Teams & Bündnisse

* **Teams:** Spieler können festen Teams (1–4) oder Zufallsteams zugeordnet
  werden. Mit **gesperrten Teams** (`lockedTeams`) sind Bündnisse fix.
* **Teamsicht (`teamView`):** Verbündete teilen ihre Sicht.
* **Pakte (`SuggestPact` / `AcceptPact` / `CancelPact`):**

  | Pakttyp | Wirkung |
  |---------|---------|
  | **Bündnisvertrag** (Treaty of Alliance) | Volle Allianz: gemeinsames Vorgehen, Handel, geteilte Sicht. |
  | **Nichtangriffspakt** (Non-Aggression) | Beide verpflichten sich, einander nicht anzugreifen. |

  Pakte haben eine **Dauer** (oder sind unbefristet, `0xFFFFFFFF`) und können
  vorzeitig **gekündigt** werden.
* **Verbündete benachrichtigen (`NotifyAlliesOfLocation`):** markiert
  Verbündeten einen Ort auf der Karte (z. B. „hier angreifen / verteidigen").

---

## 12. Die Völker (Nations)

Es gibt **fünf** Völker (`Nation`):

| Volk | Eigenheit |
|------|-----------|
| **Afrikaner** (Africans) | – |
| **Japaner** (Japanese) | – |
| **Römer** (Romans) | – |
| **Wikinger** (Vikings) | – |
| **Babylonier** (Babylonians) | neu in RTTR (nutzt teils römische Figuren) |

> **Wichtig:** Die Völker unterscheiden sich vor allem **grafisch** (Aussehen
> der Gebäude und Siedler). Die spielrelevanten Kennzahlen – Besatzung, Gold,
> Trefferpunkte, Produktionsketten – sind in den Spieldaten **für alle Völker
> identisch** (`NUM_TROOPS`, `NUM_GOLDS`, `HITPOINTS` sind je Volk gleich). Die
> Wahl des Volkes ist also überwiegend eine optische Entscheidung.

---

## 13. Spieleinstellungen (GGS) & Addons

Vor Spielbeginn (und teils während der Lobby) legt der Host die **globalen
Spieleinstellungen** fest (`GlobalGameSettings`):

| Einstellung | Optionen |
|-------------|----------|
| **Spielgeschwindigkeit** | Sehr langsam · Langsam · Normal · Schnell · Sehr schnell |
| **Spielziel** | Kein · 3/4-Land · Totale Vorherrschaft · Wirtschaftsmodus · Turnier 1–5 |
| **Startwaren** | Sehr wenig · Wenig · Normal · Viel |
| **Aufklärung** | Aus · Klassisch · Nebel des Krieges · Aufgedeckter Nebel |
| **Teams gesperrt** | ja / nein |
| **Teamsicht** | ja / nein |
| **Zufällige Startposition** | ja / nein |

Dazu kommen zahlreiche **Addons**, die Regeln verändern, z. B.:

* **Wein-Addon** – schaltet die Wein-/Tempel-Kette frei.
* **Leder-Addon** – schaltet die Rüstungs-Kette (Skinner → Leder → Rüstung) frei.
* **Unerschöpfliche Minen / Fisch / Granit** – Vorkommen versiegen nicht.
* **Goldvorkommen ändern**, **Köhler**, **Friedensmodus (Peaceful)**,
  **Seeangriff erlauben**, **Schiffsgeschwindigkeit**, **maximaler Rang**,
  **Katapult-Limit**, **manuelle Wegverbreiterung**, u. v. m.

> Addons werden als Liste von `id → status` übertragen; jeder Addon-Status ist
> standardmäßig „aus" und kann auf einen Optionswert gesetzt werden.

---

## 14. Schnelleinstieg – eine bewährte Eröffnung

1. **Holz sichern:** Förster + 1–2 Holzfäller + Sägewerk → Bretternachschub.
2. **Steine:** Steinmetz an Felsen (oder Granitmine).
3. **Expandieren:** erste Baracken/Wachhäuser Richtung Rohstoffe bauen.
4. **Nahrung:** Bauernhof → Mühle → Bäckerei (+Brunnen) **oder** Fischer/Jäger.
5. **Bergbau:** Geologe ins Gebirge, dann Kohle- und Eisenmine + Nahrungszufuhr.
6. **Eisenkette:** Eisenschmelze → Schlosserei (Werkzeuge) & Schmiede (Waffen).
7. **Militär hochziehen:** Brauerei für Bier → Rekruten; Goldmine + Münzprägerei
   für Beförderungen.
8. **Front vs. Inland trimmen:** Militäreinstellungen so setzen, dass
   Inland­gebäude Soldaten für die Front freigeben.

---

## 15. Cheats (nur Einzelspieler)

Cheats funktionieren **ausschließlich im Einzelspielermodus**. Zuerst den
**Cheat-Modus** aktivieren, indem du das Wort **`winter`** tippst. Danach u. a.:

| Eingabe | Wirkung |
|---------|---------|
| `winter` (tippen) | Cheat-Modus an/aus |
| Chat: `apocalypsis` | **Armageddon** – zerstört **alles** auf der Karte |
| Chat: `impulse9` | alle Gebäude sofort baubar |
| Chat: `spies` | Produktivitäts-Overlay der Gegner anzeigen |
| `F7` | ganze Karte aufdecken |
| `Alt+F7` | Bodenschätze (Erze/Fisch/Wasser) aufdecken |
| `F6` | KI übernimmt mit dir gemeinsam die Steuerung |
| `Strg+Shift+F1…F8` | Gebäude eines bestimmten Spielers zerstören |
| `Strg+Shift+F9` | alle KI-Gebäude zerstören |

---

## Anhang: Begriffe auf einen Blick

| Deutsch | Engl. (Code) | Bedeutung |
|---------|--------------|-----------|
| Hauptquartier | Headquarters / HQ | Zentrale, Lager, Soldatenquelle |
| Träger | Carrier | transportiert Waren über Straßen |
| Flagge | Flag | Wegeknoten, Warenstapel |
| Bauqualität | BuildingQuality | bestimmt, was wo gebaut werden darf |
| Bretter / Steine | Boards / Stones | Baumaterial |
| Bergmann | Miner | arbeitet in Minen, braucht Nahrung |
| Geologe | Geologist | findet Erzvorkommen |
| Späher | Scout | erkundet Gelände |
| Goldmünzen | Coins | befördern Soldaten |
| Rang | Rank | Gefreiter … General (5 Stufen) |
| Pakt | Pact | Bündnis- oder Nichtangriffsvertrag |
| Expedition | Expedition | Schiffsreise zur Koloniegründung |
