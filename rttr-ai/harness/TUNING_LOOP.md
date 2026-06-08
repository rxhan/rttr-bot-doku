# Der Tuning-Loop: Parameter optimieren **und** Routinen verbessern

Zwei Hebel, kombiniert:

1. **Parameter** automatisch per Self-Play optimieren (Maschine, vollautomatisch).
2. **Routinen** (Code) gezielt anhand der Detailberichte verbessern (kollaborativ
   mit Claude).

```
        ┌─────────────────────────── deine Maschine ───────────────────────────┐
        │  build MatchRunner  →  optimize.py (CMA-ES)  →  reports/report_genXXX.md│
        └───────────────────────────────┬───────────────────────────────────────┘
                                         │  Bericht (Befunde + verantwortliche Routinen)
                                         ▼
                                ┌──────────────────┐
                                │   Claude liest    │  passt desiredCount(),
                                │   den Bericht  →  │  placeMilitary(), runScouting(),
                                │  Routinen-Patch   │  Gewichte … an
                                └─────────┬─────────┘
                                          │  neuer Code
                                          ▼
                              rebuild → nächste Optimierungsrunde
```

## Warum beides?

- Reines Parameter-Tuning findet das Optimum **innerhalb** der vorhandenen
  Logik. Strukturelle Schwächen (z. B. „baut nie eine zweite Holzkette",
  „expandiert in die falsche Richtung") lassen sich nur durch **Code-Änderung**
  beheben. Die Detailberichte zeigen genau auf die verantwortliche Routine.

## Rollenverteilung

| Schritt | Wer | Womit |
|--------|-----|-------|
| Matches spielen, Metriken sammeln | **Maschine** | `MatchRunner` (headless) |
| Parameter optimieren | **Maschine** | `optimize.py` (CMA-ES / ES) |
| Alle `--report-every` Gen. Bericht erzeugen | **Maschine** | `evaluate.py` |
| Bericht bewerten, Routinen anpassen | **Claude** | Code-Patch in `AdvancedAIPlayer.cpp` etc. |
| Neu bauen & weiterlaufen lassen | **Maschine** | CMake + erneuter `optimize.py`-Lauf |

> **Wichtig:** Die RTTR-Engine kann nur **bei dir** gebaut/ausgeführt werden.
> Claude kann die Engine hier nicht starten. Der Loop ist deshalb
> kollaborativ: Du lieferst die `report_genXXX.md` (und bei Bedarf die
> `generations.csv`), Claude liefert den nächsten Routinen-Patch.

## Ablauf konkret

1. **Einmalig:** `MatchRunner` im s25client-Baum bauen (siehe `README.md`).
2. **Optimieren starten:**
   ```bash
   ./run_selfplay.sh /pfad/zu/ai_match_runner 40 25000 5
   # bzw. PowerShell: .\run_selfplay.ps1 -Runner ...\ai_match_runner.exe -Gens 40 -ReportEvery 5
   ```
3. **Nach je 5 Generationen** entsteht `reports/report_genXXX.md` mit Befunden.
4. **Bericht an Claude geben** → Claude passt die markierten Routinen an und/oder
   schlägt geänderte Default-Parameter vor.
5. **Rebuild** und Schritt 2 fortsetzen (ggf. `best.aiparams` als Startpunkt).

## Diagnose → verantwortliche Routine (Spickzettel)

Diese Zuordnung steckt auch maschinenlesbar in `evaluate.py` (`RULES`).

| Symptom | Wahrscheinliche Ursache | Routine / Stellschraube |
|---------|-------------------------|-------------------------|
| Win-Rate < 45 % | Strategie-Schwerpunkt | `RunGF`/`desiredCount` Gewichtung |
| ≈ keine Wirtschaftsgebäude | Bauplatz/Anbindung scheitert | `buildBuilding`/`placeNear`/`placeAt` |
| Bretter-Engpass | Holzkette zu schwach/spät | `desiredCount(Woodcutter/Forester/Sawmill)` |
| keine Werkzeuge, Wirtschaft klemmt | Werkzeug-Deadlock | `desiredCount(Metalworks)` + `adjustSettings/ChangeTools` |
| kein Eisen/Kohle | Bergbau startet nicht | `runScouting` (Geologen) + Minen-Scoring |
| Nahrung 0 bei Minenbetrieb | Minennahrung fehlt | `desiredCount(Fishery/Hunter/Bakery)` |
| weniger Militärgebäude | zu wenig Expansion | `placeMilitary` + `milSpacing`/`expandInterval` |
| viele Soldaten, wenig Gebäude | Soldaten ungenutzt | `placeMilitary` + Besatzung `mil4..mil7` |
| weniger Soldaten | Rekrutierung schwach | Brauerei/Schmiede-Kette + `mil0` |
| wird besiegt | Verteidigung schwach | `adjustSettings` (Besatzung) + Grenz-`placeMilitary` |

## Empfohlene Kadenz

- **Früh:** kurze Partien (`--maxgf 12000`), `--report-every 3` → schnelle
  Iteration auf Wirtschafts-/Expansionsfehler.
- **Später:** lange Partien (`--maxgf 30000`), `--report-every 5` → militärische
  Entscheidungen und Endspiel.

## Echte Karten (für volles Wirtschafts-Tuning)

Die Standard-Testwelt (`CreateEmptyWorld`) ist flaches Bauland **ohne Bäume,
Erz, Stein und Wasser** – dieselbe Grundlage wie RTTRs eigene KI-Tests. Damit
werden **Expansion, Militär und Platzierung** fair verglichen (beide KIs unter
gleichen Bedingungen), aber die Produktionsketten laufen nur aus den Startwaren.

Für **vollständiges Wirtschafts-Tuning** den `MatchRunner` so erweitern, dass er
eine echte Karte lädt (RTTRs `MapLoader` + `Game`-Setup) oder der leeren Welt
programmatisch Ressourcen hinzufügt (Berge mit Erz, Bäume, Stein, Wasser –
analog zu `CreateEmptyWorld`, nur mit gesetzten `MapNode`-Ressourcen und
Terrains). Sobald das steht, mehrere Karten in den Lauf aufnehmen und die
Fitness über die Kartenmenge mitteln (verhindert Overfitting auf eine Karte).
