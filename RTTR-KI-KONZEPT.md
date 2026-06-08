# Konzept: Eine wirklich starke Spieler-KI für Return to the Roots

Architektur- und Umsetzungskonzept für einen leistungsfähigen KI-Spieler,
abgebildet auf die **tatsächlich vorhandenen** Engine-Hooks von RTTR.

> **Quelle der API-Bezüge:** `libs/s25main/ai/` aus
> [`Return-To-The-Roots/s25client`](https://github.com/Return-To-The-Roots/s25client)
> (`AIPlayer.h`, `AIInterface.h`, `AIEvents.h`, `aijh/*`) sowie die Spieldaten
> aus `gameData/` und die `GameCommand`-Definitionen. Begleitend:
> `RTTR-PROTOKOLL.md` (Lockstep/Befehle) und `RTTR-SPIELHANDBUCH.md`
> (Spielmechanik/Produktionsketten).

---

## 1. Rahmenbedingungen (die das Design bestimmen)

1. **Deterministische Lockstep-Engine.** Jeder Client rechnet dieselbe
   Simulation. Eine KI als *externer* Netzwerk-Bot müsste pro Network-Frame eine
   bit-genaue `AsyncChecksum` liefern – unmöglich ohne volle Simulation. ⇒
   **Die KI läuft als `AIPlayer` innerhalb der Engine.**
2. **Perfektes Vorwärtsmodell.** Die KI kann die echte `GameWorld` lesen und das
   Spiel headless tausendfach durchspielen ⇒ **Suche und Lernen sind
   praktikabel** (untypisch für RTS).
3. **Handlungsschnittstelle = `GameCommand`s.** `AIInterface` ist eine
   `GameCommandFactory`; alle Aktionen sind die in `RTTR-PROTOKOLL.md`
   dokumentierten Befehle.
4. **Takt = `RunGF`.** Die einzige „Herzschlag"-Methode ist
   `AIPlayer::RunGF(unsigned gf, bool gfisnwf)` – einmal pro Game-Frame.

---

## 2. Andocken an die Engine

```cpp
class AIPlayer {
  virtual void RunGF(unsigned gf, bool gfisnwf) = 0;   // Herzschlag (jeden GF)
  std::vector<gc::GameCommandPtr> FetchGameCommands(); // Engine holt Befehle ab
  AIInterface aii;        // Lesen (Welt) + Schreiben (Befehle)
  const GamePlayer& player; const GameWorldBase& gwb; const GlobalGameSettings& ggs;
};
```

* **Lesen:** `AIInterface` liefert alles Nötige, u. a.
  `GetSubsurfaceResource` / `GetSurfaceResource` / `GetResourceRating`
  (Vorkommen), `GetBuildingQuality` (Bauplatz), `IsBorder` / `IsOwnTerritory`
  (Land), `IsVisible` (FOW), `FindFreePathForNewRoad` / `FindPathOnRoads`
  (Wege), `GetBuildings` / `GetMilitaryBuildings` / `GetStorehouses` /
  `GetInventory` (eigener Bestand), `GetHarbors` / `GetShips` /
  `IsExplorationDirectionPossible` (See), `IsPlayerAttackable`,
  `CanBuildBuildingtype` / `CanBuildCatapult` (Addon-/Regelabhängig!).
* **Schreiben:** dieselbe Schnittstelle erzeugt Befehle, z. B. `CallSpecialist`,
  `DestroyBuilding`, `StartStopExpedition`, `FoundColony`, `SetShipYardMode`,
  `SetCoinsAllowed` – plus alle generischen `GameCommandFactory`-Befehle
  (`SetBuildingSite`, `BuildRoad`, `Attack`, `ChangeDistribution`, …).
* **Reaktiv:** `AIEvents` meldet Ereignisse (siehe §4).

> **Wichtig:** `RunGF` läuft synchron in der Simulationsschleife. Schwere
> Berechnungen (Influence-Maps, Suche) **dürfen nicht jeden GF** voll laufen –
> sie werden **amortisiert** (zeitlich verteilt / nur alle N Frames / inkrementell).

---

## 3. Gesamtarchitektur

```mermaid
flowchart TD
  classDef perc fill:#e7f5d8,stroke:#4f8a10,color:#1b3a09;
  classDef think fill:#dbeafe,stroke:#1e40af,color:#0b1f4d;
  classDef act fill:#fde2e2,stroke:#b91c1c,color:#4c0a0a;

  GF[["RunGF(gf, gfisnwf) – jeder Game-Frame"]]
  subgraph Wahrnehmung [Wahrnehmung & Weltmodell]
    AII["AIInterface (Welt lesen)"]:::perc
    IM["Influence-/Ressourcenkarten<br/>(erweitert AIResourceMap)"]:::perc
    EV["AIEventManager<br/>(Ereignis-Queue)"]:::perc
  end
  subgraph Denken [Entscheidung]
    REACT["Reaktive Schicht<br/>(Event-Handler)"]:::think
    STRAT["Strategie (Utility-AI)<br/>Phase & Schwerpunkt"]:::think
    ECON["Ökonomie-Planer<br/>(Ketten + Regelkreis)"]:::think
    EXP["Expansions-/Bauplatz-Planer<br/>(PositionSearch/AIConstruction)"]:::think
    TAC["Taktik (Kampf-Vorwärtssim.)"]:::think
  end
  subgraph Handeln [Ausführung]
    EXEC["Befehle via AIInterface<br/>→ GameCommands"]:::act
  end

  GF --> AII --> IM
  GF --> EV --> REACT
  IM --> STRAT
  STRAT --> ECON & EXP & TAC
  REACT --> ECON & EXP & TAC
  ECON & EXP & TAC --> EXEC
  EXEC -->|FetchGameCommands| GF
```

**Zwei Schleifen, unterschiedlicher Takt:**

| Schleife | Takt | Aufgabe |
|----------|------|---------|
| **Reaktiv** | sofort bei Event | Angriff abwehren, Engpass beheben, Straße neu legen |
| **Deliberativ** | amortisiert (alle N GF) | Strategie neu bewerten, Wirtschaft/Expansion planen |

---

## 4. Schicht 1 – Wahrnehmung & Weltmodell

### 4.1 Direkte Abfragen
Alles Unmittelbare kommt aus `AIInterface` (s. §2). Kein eigener Zustand nötig –
die Engine ist die „Source of Truth".

### 4.2 Influence Maps (Kernbaustein für räumliches Denken)
Verallgemeinere die vorhandene `AIResourceMap` zu mehreren Karten, jeweils ein
Skalarfeld über die Map, **inkrementell** aktualisiert:

| Karte | Berechnung (Bausteine) | Verwendung |
|-------|------------------------|------------|
| **Ressourcenwert** je Typ (Holz/Stein/Erz/Fisch/Bauland) | `GetResourceRating`, `CalcResourceValue`, `GetSubsurfaceResource` | Wo Minen/Rohstoffgebäude hin? |
| **Bauplatz-Eignung** | `GetBuildingQuality` + Wegeanbindung | Bauplatz-Scoring |
| **Eigene Präsenz / Land** | `IsOwnTerritory`, `IsBorder`, Distanz zu eigenen Militärgebäuden | Lücken/Front erkennen |
| **Bedrohung** | sichtbare Feindgebäude/-soldaten (`IsVisible`, gegnerische `GetPlayerBuildings`) | Verteidigung, Angriffsziel |
| **Logistik-Dichte** | Flaggen/Straßen pro Fläche | Esel-Aufwertung, Lagerhaus-Platz |

> Implementierungsdetail: Influence Maps als **gepufferte** Felder; pro `RunGF`
> nur einen Streifen/Ausschnitt neu berechnen (Budget pro Frame), getriggert
> durch `BorderChanged`, `ResourceFound`, `NoMoreResourcesReachable`.

### 4.3 Ereignisse (`AIEvents`)
Der `AIEventManager` liefert typisierte Ereignisse; sie sind der **Auslöser der
reaktiven Schicht**:

| Event | Sinnvolle Reaktion |
|-------|--------------------|
| `BuildingFinished` | Folgegebäude/Anschluss planen |
| `BuildingLost` / `BuildingConquered` / `BuildingDestroyed` | Verteidigung/Rückeroberung, Kette reparieren |
| `BorderChanged` / `LostLand` | Influence-Maps neu, Expansion/Defensive überdenken |
| `NoMoreResourcesReachable` / `ResourceUsed` | Mine ersetzen (Köhler/Tempel), umsiedeln |
| `ResourceFound` | Mine/Gebäude an Fundstelle einplanen |
| `ExpeditionWaiting` | `FoundColony` oder Weiterfahren |
| `RoadConstructionFailed` | alternativen Weg suchen (`FindFreePathForNewRoad`) |
| `ShipBuilt` / `NewColonyFounded` | See-Logistik/zweite Basis aufbauen |

---

## 5. Schicht 2 – Strategie (Utility-AI)

Eine kleine Menge **Makro-Optionen** wird je Planungszyklus mit einem
**Nutzwert** bewertet; die höchste gewinnt (bzw. setzt Budgets für die operativen
Planer). Optionen z. B.:

```
expandieren | wirtschaft_vertiefen | armee_aufbauen | angreifen
| verteidigen | see_expandieren | konsolidieren
```

**Nutzwert = gewichtete Summe** normalisierter Features, u. a.:
eigene Militärstärke vs. Gegner, Landanteil & -trend, Ressourcenengpässe,
Bedrohungsniveau, Baumaterial-Vorrat, Spielziel (`ggs.objective`) und Phase.

> Utility-AI ist hier ideal: stark, **erklärbar** und – entscheidend –
> **parametrisierbar** für die spätere Self-Play-Optimierung (§10). Alternativen:
> Behavior Tree (wartbar) oder GOAP/HTN (für mehrstufige Pläne wie
> „Seeangriff vorbereiten").

Über `ggs` muss die Strategie **regelbewusst** sein: Siegbedingung, FOW,
gesperrte Teams, und Addons (z. B. Friedensmodus ⇒ kein Militärfokus;
unerschöpfliche Minen ⇒ kein Tempel nötig).

---

## 6. Schicht 3a – Ökonomie-Planer

### 6.1 Produktionsketten-Graph
Der exakte Graph steht in `BLD_WORK_DESC` (siehe `RTTR-SPIELHANDBUCH.md` §6).
Die KI hält ihn als Datenstruktur **Ware → (Gebäude, Inputs)**.

### 6.2 Bedarfsgetriebene Planung (Rückwärtsverkettung)
```
Ziel (z. B. "mehr Soldaten") 
  ⇒ braucht Bier + Schwert + Schild
    ⇒ Schwert/Schild: Schmiede ⇐ Eisen + Kohle
      ⇒ Eisen: Eisenschmelze ⇐ Eisenerz + Kohle ⇒ Minen + Nahrung …
fehlende/zu schwache Stufe  ⇒  Bauauftrag an den Bauplatz-Planer (§7)
```

### 6.3 Ratio-Regelkreis (statt fester Zahlen)
Pro Ware **Produktions- vs. Verbrauchsrate** schätzen (aus `GetInventory`-Trend
und Gebäudeanzahl `GetBuildings`). Ein Regler skaliert die Gebäudezahl je Stufe,
bis die Kette im Gleichgewicht ist. Das macht die KI **adaptiv** statt
build-order-starr.

### 6.4 Deadlock-Wächter (RTTR-spezifisch, kritisch!)
Aktiv überwachen und auflösen:

| Verklemmung | Erkennung | Gegenmaßnahme |
|-------------|-----------|---------------|
| **Werkzeug-Deadlock** | Beruf fehlt **und** zugehöriges Werkzeug = 0 | Schlosserei priorisieren, `ChangeTools` setzen |
| **Minennahrung** | Mine ohne Fisch/Fleisch/Brot | Nahrungskette/Verteilung anpassen |
| **Kohle-Konkurrenz** (Schmelze/Schmiede/Münze) | Kohlemangel + ≥2 Abnehmer | `ChangeDistribution` gewichten, Köhler bauen |
| **Bau blockiert** | Bretter/Steine = 0, Baustellen offen | Säge/Steinmetz hochfahren, `ChangeBuildOrder` |

### 6.5 Steuerhebel dynamisch nutzen
Eine starke KI setzt **nicht** nur Standardwerte, sondern regelt situativ:
`ChangeDistribution`, `ChangeTransport`, `ChangeTools`, `ChangeMilitary`,
`ChangeReserve`, `SetInventorySetting`, `SetCoinsAllowed`,
`SetTempleProductionMode`.

---

## 7. Schicht 3b – Expansion & Bauplatzwahl

Das **schwierigste** Teilproblem (Platz ist eng). Vorgehen pro Bauwunsch:

```
1. Kandidatenfelder sammeln (Nähe zur nachfragenden Kette / Front / Ressource)
2. Filter: GetBuildingQuality(pt) >= benötigte Größe?  (Hütte/Haus/Burg/Mine/Hafen)
            CanBuildBuildingtype(bt)?  IsOwnTerritory(pt)?
3. Score(pt) = w1*Ressourcennähe + w2*Bauplatzgüte + w3*Wegeanbindung
             + w4*Schutz/Frontabstand − w5*Verbau wertvoller Nachbar-BQ
   (Nachbar-BQ-Verlust via CalcBQSumDifference)
4. besten Platz wählen → SetBuildingSite; Weg via FindFreePathForNewRoad → BuildRoad
```

* **Militärische Expansion = wirtschaftliche Expansion:** Grenzgebäude öffnen
  Land für Minen/Bauplätze. Influence-Maps „Land" + „Ressourcen" gemeinsam
  bewerten.
* **Wegenetz** klein halten (kurze Wege = weniger Träger), Knoten an stark
  belasteten Strecken zu **Eselstraßen** aufwerten.
* Vorhandene Bausteine: `PositionSearch`, `AIConstruction` als Ausgangspunkt,
  Bewertung durch obige Score-Funktion ersetzen/erweitern.

---

## 8. Schicht 3c – Militär & Taktik

### 8.1 Kampfbewertung mit echten Werten
Aus `MilitaryConsts.h`/`HITPOINTS`: Ränge 0–4 mit 3/4/5/6/7 Trefferpunkten,
Goldmünzen-Beförderung, Rüstung (+1 Treffer), Besatzung/Gold je Gebäudetyp
(2/3/6/9 bzw. 1/2/4/6), Angriffsreichweite (~21 voll, max. ~40 Laufweg),
Seeangriff ≤ 15. Daraus ein **Kampfmodell** für „gewinne ich diesen Angriff?".

### 8.2 Zwei Wege je nach Budget
* **Schnellschätzung:** Lanchester-artige Formel über Soldatenzahl × Trefferpunkte
  (+Rang/Rüstung/Verteidigerbonus). Für *jede* Zielprüfung.
* **Vorwärtssimulation / leichtes MCTS:** Da ein exaktes Modell vorliegt, das
  *konkrete* Gefecht kurz durchsimulieren – nur für **kandidatenstarke** Angriffe
  (teuer, daher selektiv).

### 8.3 Entscheidungen
Zielwahl (schwächstes/wichtigstes erreichbares Feindgebäude,
`IsPlayerAttackable`), **Kräftekonzentration**, Angriffstiming (volle Stärke nur
nah), Verteidigungsallokation über `ChangeMilitary`/`ChangeReserve`/
`SetTroopLimit`, Katapult gegen Belagerung.

---

## 9. Schicht 4 – Ausführung
Reine Übersetzung der Entscheidungen in `GameCommand`s über `AIInterface`.
Die Engine ruft `FetchGameCommands()` ab und speist sie in die normale
Lockstep-Befehlskette (`NMS_GAMECOMMANDS`) ein. **Kein Netzwerk-/Checksummen­
problem**, weil in-sim.

---

## 10. Der Qualitätssprung: Self-Play-Optimierung

Der deterministische, headless-fähige Kern ist das stärkste Werkzeug.

1. **Parameter-Vektor θ** definieren: alle Utility-Gewichte (§5), Score-Gewichte
   (§7), Ziel-Ratios (§6.3), Schwellen, Angriffsparameter.
2. **Headless-Massenturniere:** Kandidat-θ gegen Baseline (`AIPlayerJH`) und
   gegen frühere θ auf einem **festen Karten-Satz**, viele Seeds.
3. **Black-Box-Optimierung:** **CMA-ES** oder Evolutionärer Algorithmus über θ
   (Fitness = Win-Rate/ELO). Robust, gradientfrei, parallelisierbar.
4. **Imitation aus Replays:** RTTR-Replays nutzen, um z. B. Bauplatz-Scoring
   oder Eröffnungs-Policy vorzutrainieren.
5. **(Forschung) Offline-RL/MCTS** für Teil-Policies – möglich dank exaktem
   Simulator, aber teuer; nicht der erste Schritt.

> Determinismus = exakte Reproduzierbarkeit: gleicher Seed ⇒ gleiche Partie ⇒
> stabile Fitness-Messung und KI-Regressionstests.

---

## 11. Evaluation

* **Primär:** Win-Rate/ELO vs. `AIPlayerJH` und vs. ältere eigene Versionen.
* **Benchmark-Kartensatz:** Land/See, eng/weit, ressourcenarm/-reich, 1v1 & FFA.
* **Sekundärmetriken:** Zeit bis Soldat #50, Landanteil über Zeit,
  **Deadlock-Quote**, durchschnittliche Wegelänge, Leerlauf der Gebäude.
* **Regression:** feste Seeds, Verhaltens-Snapshots; CI-Lauf headless.

---

## 12. Roadmap

| Phase | Ergebnis | Schwerpunkt-Technik |
|------:|----------|---------------------|
| **1** | deadlock-freie Wirtschaft ~ `AIPlayerJH` | Ketten-Graph, Bedarfsverkettung, Deadlock-Wächter |
| **2** | bessere Platzierung/Expansion | Influence-Maps + Bauplatz-Scoring |
| **3** | starke Strategie | Utility-AI + dynamische Regler |
| **4** | taktische Überlegenheit | Kampfmodell + selektive Vorwärtssim. |
| **5** | Spitzenstärke | Self-Play-Parameteroptimierung (CMA-ES) |
| **6** | Vollbild | See/Expedition/Diplomatie, Addon-Awareness |

---

## 13. RTTR-spezifische Fallen (einplanen!)

* **Addons ändern Regeln** → immer `ggs` lesen (`CanBuildBuildingtype`,
  Wein-/Leder-Ketten, unerschöpfliche Minen, Friedensmodus, Katapult-Limit).
* **Minenerschöpfung** (`NoMoreResourcesReachable`) → Köhler/Tempel-Umstieg.
* **Wegedurchsatz** → rechtzeitig Esel/`UpgradeRoad`, sonst Logistikstau.
* **Fog of War** → aktives Scouting (Späher/Spähturm) als eigene Routine.
* **`RunGF`-Budget** → schwere Berechnungen amortisieren, nie alles pro Frame.
* **Platzmangel** → BQ-Verlust für Nachbarn mitbewerten (`CalcBQSumDifference`).

---

## Anhang A — Komponenten-Mapping

| Konzept-Schicht | Vorhandene Klasse / Methode | Status |
|-----------------|-----------------------------|--------|
| Basis/Hook | `AIPlayer::RunGF`, `FetchGameCommands` | nutzen |
| Welt lesen | `AIInterface` (alle Getter) | nutzen |
| Befehle | `AIInterface` (als `GameCommandFactory`) | nutzen |
| Ereignisse | `AIEventManager`, `AIEvent::EventType` | nutzen |
| Influence Maps | `AIResourceMap` (+ `AIMap`) | erweitern |
| Ökonomie-Planung | `BuildingPlanner`, `Jobs` | erweitern/ersetzen |
| Platzierung/Wege | `PositionSearch`, `AIConstruction` | erweitern |
| Referenz-Gegner | `aijh::AIPlayerJH`, `DummyAI` | Baseline |

## Anhang B — Datengrundlagen im Code

| Datei | Liefert |
|-------|---------|
| `gameData/BuildingConsts.{h,cpp}` (`BLD_WORK_DESC`, `BUILDING_COSTS`, `BUILDING_SIZE`) | Produktionsketten, Baukosten, Bauqualität |
| `gameData/MilitaryConsts.h` (`HITPOINTS`, `NUM_TROOPS`, `NUM_GOLDS`, Reichweiten) | Kampfmodell |
| `gameTypes/SettingsTypes.h` | Regler-Container (Distribution/Transport/Militär/Werkzeug) |
| `GameCommands.h` | vollständiger Aktionsraum der KI |
| `GlobalGameSettings` | Siegbedingung, FOW, Teams, Addons |
