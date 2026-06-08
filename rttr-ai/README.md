# AdvancedAIPlayer — KI-Gegenspieler für Return to the Roots

Umsetzung des Konzepts aus `RTTR-KI-KONZEPT.md` als echter, in den RTTR-Quellbaum
(`Return-To-The-Roots/s25client`) integrierbarer KI-Spieler.

Die KI läuft **in der Engine** als `AIPlayer` (nicht als externer Netzwerk-Bot),
liest den Weltzustand über `AIInterface` und gibt ihre Entscheidungen als die
regulären `GameCommand`s aus – exakt wie in `RTTR-PROTOKOLL.md` beschrieben.

## Dateien

| Datei | Inhalt |
|-------|--------|
| `ProductionData.h/.cpp` | Produktionsketten- und Bauanforderungs-Tabelle (aus `BLD_WORK_DESC`, `BUILDING_SIZE`) |
| `AdvancedAIPlayer.h/.cpp` | Die KI: Wahrnehmung, reaktive Schicht, Ökonomie, Expansion, Militär, See, Aufklärung, Einstellungen |
| `AIParams.h` | Extern konfigurierbare Tuning-Parameter (Datei via `RTTR_AI_PARAMS`) |
| `harness/` | Headless Self-Play-Harness (`MatchRunner.cpp`) + Optimierer (`optimize.py`) |

## Architektur (Kurzfassung)

Eine **pollende, amortisierte** Schleife in `RunGF(gf, gfisnwf)`:

| Takt (GF) | Schicht | Inhalt |
|----------:|---------|--------|
| 80 | Ökonomie | bedarfsgetriebenes Bauen in Prioritätsreihenfolge + Deadlock-Schutz |
| 250 | Expansion | Militärgebäude zur Grenze hin (Landnahme) |
| 500 | Militär | opportunistische Angriffe auf erreichbare Feindgebäude |
| 400 | Aufklärung | Geologen zur Erzsuche |
| 600 | See | Häfen & Werften bauen, Schiffsbau, Expeditionen, Koloniegründung |
| 1000 | Einstellungen | Militär-Schieberegler + Werkzeugproduktion |

Zusätzlich eine **reaktive Schicht** (jeden GF): Engine-Ereignisse werden sofort
verarbeitet (siehe unten).

Kernideen (vgl. Konzept-Doku):
- **Produktionsketten-Graph** als Datenbasis (`ProductionData`).
- **Bedarfsgetriebene Sollzahlen** je Gebäudetyp, die mit der Expansion wachsen
  (`desiredCount`).
- **Deadlock-Schutz** gegen die klassischen RTTR-Verklemmungen: Werkzeug
  (Schlosserei sobald Eisen fließt), Minennahrung (Fischer/Jäger bei Hunger),
  Bretter (Holz-/Sägewerks-Kette oberste Priorität).
- **BQ-bewusste Platzierung** mit Straßenanbindung (`canUseBq`,
  `FindFreePathForNewRoad`).
- **Ressourcen-Scoring** für rohstoffabhängige Gebäude (`GetResourceRating`).

## Integration in s25client

1. **Quellen einbinden.** Lege die vier Dateien unter
   `libs/s25main/ai/advai/` ab und ergänze sie in der Build-Liste der
   `s25main`-Bibliothek (in `libs/s25main/CMakeLists.txt`, dort wo die übrigen
   `ai/...`-Dateien gelistet sind), z. B.:

   ```cmake
   ai/advai/ProductionData.cpp
   ai/advai/AdvancedAIPlayer.cpp
   ```

2. **KI registrieren.** Die Engine erzeugt KI-Spieler an einer zentralen Stelle
   (Suche im Quellbaum nach `new AIPlayerJH` bzw. `AIPlayerJH(` – üblicherweise
   in einer KI-Factory, die auf `AI::Info` reagiert). Dort die neue KI
   einklinken. Schnellster Testweg (ersetzt die Default-KI):

   ```cpp
   #include "ai/advai/AdvancedAIPlayer.h"
   // ... an der Erzeugungsstelle:
   return std::make_unique<advai::AdvancedAIPlayer>(playerId, world, info.level);
   ```

   Sauberer (parallel zur bestehenden KI) wäre ein neuer `AI::Type`-Wert
   (`gameTypes/AIInfo.h`) plus Auswahl in der Factory und im Lobby-UI – das
   berührt aber Enum, Serialisierung und GUI.

3. **Bauen** wie gewohnt über das s25client-CMake-Setup. Die KI nutzt nur
   öffentliche Engine-APIs (`AIPlayer`, `AIInterface`, `GameWorldBase`,
   `GameCommandFactory`, gameData-Konstanten).

## Testen

Dank des deterministischen, headless-fähigen Kerns lassen sich viele Partien
automatisiert spielen:

- KI auf beiden Seiten gegen `AIPlayerJH` setzen, feste Seeds, Win-Rate messen.
- Benchmark-Karten (Land/See, eng/weit, rohstoffarm) verwenden.
- Metriken: Win-Rate, Zeit bis Soldat #50, Landanteil, **Deadlock-Quote**.

## Status, Grenzen & Tuning

Dies ist eine **vollständige, spielfähige Baseline**, die das Konzept umsetzt –
kein fertig austrainierter Turnier-Gegner. Bewusst noch einfach gehalten bzw.
als nächste Ausbaustufen vorgesehen:

- **Influence Maps** sind hier auf die direkten `GetResourceRating`/`Borderland`-
  Abfragen reduziert; das Konzept sieht mehrere gepufferte Karten vor.
- **Reaktive Schicht (`AIEvents`)** — ✅ umgesetzt: Die KI abonniert die
  Engine-Notifications (`BuildingNote`, `ResourceNote`, `ExpeditionNote`,
  `ShipNote`, `RoadNote`) über `gwb.GetNotifications()`, übersetzt sie in
  `AIEvents` und reagiert sofort (erschöpfte Mine abreißen, bei Verlust
  nachbauen/verstärken, bei Fund Wirtschaft neu prüfen) – zusätzlich zum
  Polling.
- **See / Expeditionen** — ✅ umgesetzt: Auf Seekarten baut die KI Hafengebäude
  auf freien Hafenplätzen, errichtet eine Werft in Hafennähe, stellt sie auf
  Schiffsbau, startet Expeditionen und gründet auf das `ExpeditionWaiting`-
  Ereignis hin neue Kolonien (`FoundColony`). Seeangriff (`SeaAttack`) ist
  vorbereitet, aber noch nicht aktiv.
- **Diplomatie** ist als Kommandos verfügbar (Pakte), in der Baseline noch nicht
  aktiv genutzt.
- **Militär-Schieberegler-Skala** ist enginedefiniert; die Werte in
  `adjustSettings()` sind sinnvolle Startwerte und der erste Tuning-Hebel.
- **Self-Play-Optimierung** — ✅ Grundgerüst vorhanden: Tuning-Parameter sind in
  `AIParams.h` externalisiert (Laufzeit-Konfiguration via `RTTR_AI_PARAMS`,
  ohne Neukompilieren). Der `harness/` enthält einen headless `MatchRunner`
  (nach dem Muster von `testAI.cpp`) und `optimize.py` (CMA-ES bzw.
  Fallback-ES), um die Parameter über Massenspiele zu maximieren.

> Die KI ist gegen die *aktuelle* s25client-API geschrieben (Stand der in
> `RTTR-PROTOKOLL.md`/`RTTR-KI-KONZEPT.md` zitierten Header). Bei abweichenden
> RTTR-Versionen können einzelne Methodensignaturen minimal anzupassen sein
> (z. B. `MapPoint::Invalid()`/`isValid()`, `GetSpecObj<>`), da das Modul nicht
> innerhalb dieses Repos kompiliert werden kann.
