# Headless Self-Play-Harness

Automatisiertes Tuning des `AdvancedAIPlayer` durch Massen-Partien gegen die
eingebaute KI (`AIPlayerJH`) – nutzt den deterministischen, headless-fähigen
Kern von RTTR (vgl. `RTTR-KI-KONZEPT.md`, Abschnitt 10).

## Bestandteile

| Datei | Zweck |
|-------|-------|
| `MatchRunner.cpp` | Spielt headless eine 1v1-Partie `AdvancedAI` vs. `AIPlayerJH`, gibt **detaillierte** Metriken als JSON aus (Militär, Wirtschaft, Soldaten, Warenbestände …). Lauf-Schleife gespiegelt von `tests/s25Main/integration/testAI.cpp`. |
| `optimize.py` | Schreibt Parameter, startet Matches (beide Seiten), berechnet Fitness, optimiert mit CMA-ES (oder Fallback-ES). Loggt nach `reports/` und erzeugt alle `--report-every` Generationen einen Detailbericht. |
| `evaluate.py` | Aggregiert Match-Ergebnisse zu einem Markdown-Bericht mit **Befunden → verantwortlichen Routinen** (für gezielte Code-Anpassung). |
| `run_selfplay.ps1` / `.sh` | Bequemer Start des gesamten Laufs (Windows / Linux/macOS). |
| `params.example.txt` | Beispiel einer `RTTR_AI_PARAMS`-Datei. |
| `TUNING_LOOP.md` | **Der geschlossene Loop**: Parameter optimieren **und** Routinen verbessern, inkl. Rollenverteilung und Diagnose→Routine-Spickzettel. |

> **Lies zuerst `TUNING_LOOP.md`** – es beschreibt den Gesamtprozess und wie
> Parameter-Optimierung (Maschine) und Routinen-Anpassung (mit Claude)
> ineinandergreifen.

## Funktionsprinzip

```
optimize.py                         MatchRunner (headless)
  ├─ Parametervektor θ  ──schreibt──▶ RTTR_AI_PARAMS-Datei
  ├─ Match Seite 0  ─────startet────▶ AdvancedAI(θ) vs AIPlayerJH  ──JSON──┐
  ├─ Match Seite 1  ─────startet────▶ AIPlayerJH vs AdvancedAI(θ)  ──JSON──┤
  └─ Fitness(θ) = Σ (Sieg±1 + 0.02·Militärdiff)  ◀───────────────────────┘
        ▲
        └── CMA-ES / (μ+λ)-ES maximiert Fitness über viele Generationen
```

Die KI liest ihre Tuning-Parameter zur Laufzeit aus der Datei in
`RTTR_AI_PARAMS` (siehe `AIParams.h`) – **kein Neukompilieren** pro Kandidat.

## Build des MatchRunner

Der Runner wird **innerhalb des s25client-Baums** gebaut, da er gegen `s25Main`
und die Test-Fixtures (`worldFixtures/…`, `factories/AIFactory`) linkt.

1. `AdvancedAIPlayer`-Modul wie in `../README.md` beschrieben unter
   `libs/s25main/ai/advai/` einbinden.
2. Ein kleines ausführbares Ziel ergänzen (z. B. in `tests/CMakeLists.txt` oder
   einem eigenen `tools/`-Target), das `MatchRunner.cpp` baut und gegen
   `s25Main` + das Test-Fixture-Target (dasselbe, das `testAI` nutzt) linkt:

   ```cmake
   add_executable(ai_match_runner harness/MatchRunner.cpp)
   target_link_libraries(ai_match_runner PRIVATE s25Main testHelpers)
   # testHelpers = das Target, das worldFixtures/ bereitstellt (siehe tests/)
   ```

   Die genauen Target-Namen (`testHelpers`/`s25Main`) bitte aus dem
   `tests/`-CMake der jeweiligen RTTR-Version übernehmen.

> Hinweis: `MatchRunner.cpp` ist gegen die aktuelle Fixture-API geschrieben
> (`WorldFixture<CreateEmptyWorld, 2, 40, 40>`, Member `world`/`em`). Bei
> abweichender RTTR-Version ggf. Template-Argumente/Member anpassen.

## Optimierung starten

```bash
# optional (empfohlen): pip install cma
python optimize.py --runner /pfad/zu/ai_match_runner --gens 30 --maxgf 20000
```

Ergebnis: `best.aiparams`. Diese Datei dann im echten Spiel via
`RTTR_AI_PARAMS=best.aiparams` setzen.

## Fitness & Metriken

Pro Seite liefert der Runner:
`adv_defeated`, `opp_defeated`, `adv_mil`, `opp_mil` (Militärgebäudezahl).

`optimize.py` wertet beide Seiten aus:
```
Sieg  -> +1     Niederlage -> -1     sonst 0
+ 0.02 · (eigene − gegnerische Militärgebäude)
```
Beide Seiten zu spielen entfernt den First-Player-Vorteil.

## Empfehlungen für aussagekräftiges Tuning

- **Mehrere Karten/Größen** statt nur leerer Welt: `MatchRunner` so erweitern,
  dass er eine echte Karte lädt bzw. `CreateEmptyWorld` durch verschiedene
  Welt-Generatoren/Seeds ersetzt – dann pro Kandidat über die Kartenmenge mitteln
  (verhindert Overfitting auf eine Karte).
- **Längere Partien** (`--maxgf`) für militärische Entscheidungen; kürzere für
  reines Wirtschafts-Tuning (schneller).
- **Determinismus nutzen**: gleiche Parameter ⇒ identische Partie ⇒ rauschfreie
  Fitness und reproduzierbare Regressionstests.
- Nach dem Tuning die `best.aiparams`-Werte als neue Defaults in `AIParams.h`
  übernehmen.
