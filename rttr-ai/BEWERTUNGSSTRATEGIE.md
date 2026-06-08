# Bewertungsstrategie: Ausbau-Qualität (Self-Play)

Ersetzt die frühere, einseitige Kennzahl `mil*3 + econ + soldiers*0.3` (zählte
nur Gebäude) durch eine **mehrdimensionale Bewertung der Ausbau-QUALITÄT**.
Berechnet je Spieler in `computeQuality()` (tests/.../AISelfPlay.cpp), Ausgabe
als `QUALITY {…}`-Zeile; `parity = Qualität(AdvancedAI) − Qualität(bester Gegner)`.

## Warum die alte Kennzahl unzureichend war
Sie zählte nur *vorhandene* Gebäude. Sie übersah:
- ob Gebäude überhaupt **produzieren** (Auslastung),
- ob **Produktionsketten vollständig** sind (Selbstversorgung),
- **Territorium**, **Wege-Effizienz**, **Lager-Stau**,
- **Soldaten-Ränge/Gold** (echte Militärstärke), **Bau-Kapazität**.

## Die Dimensionen (alle in `QUALITY` einzeln ausgewiesen)

| Dimension | Quelle | Bedeutung |
|---|---|---|
| **prod** – produktive Wirtschaft | Σ `GetProductivity()/100` je Wirtschaftsgebäude | Kern. Erfasst **implizit Ketten-Balance**: ein Sägewerk ohne Holznachschub hat ~0 % → zählt 0. |
| **idle** – Leerlauf | besetzte Gebäude mit <10 % | blockierte Eingänge / verstopfte Ausgänge = schlechter Ausbau (Strafe). |
| **selfSuff** – Selbstversorgung (0–7) | arbeitende Ausgangsstufen: Bretter, Steine, Nahrung, Werkzeug, Waffen, Bier, Münzen | produziert die Wirtschaft WIRKLICH alle kritischen Güter? |
| **territory** | eigene Karten-Knoten | kontrolliertes Land (Potenzial, gering gewichtet). |
| **occMil** | Militärgebäude mit Truppen | tatsächlich **gehaltene** Front (nicht leere Hüllen). |
| **army** | Σ `GetSoldiersStrength()` + rang­gew. Lager-Soldaten | echte, rang­starke Armee. |
| **coins/gold** | Inventar | Beförderungskapazität (stärkere Soldaten). |
| **builders** | Inventar `Job::Builder` | Bau-Kapazität für weiteren Ausbau. |
| **roadLen/bld** | Fahnen-Segmente / Gebäude | Wege-Effizienz (Strafe über 4 Felder/Gebäude). |
| **congest** | Güter mit Bestand > 200 | Lager-Stau / Überproduktion (Verschwendung). |
| **defeated** | – | besiegt = −1000. |

## Gewichtung (`Quality::total()`, tunebar)
```
total = 3.0*prod  − 1.0*idle  + 8.0*selfSuff  + 0.02*territory
      + 2.0*occMil + 0.15*army + 0.4*(coins+gold) + 0.5*builders
      − Wege-Strafe(>4/Gebäude) − 2.0*congest − (defeated?1000:0)
```
Schwerpunkt bewusst auf **produktiver Wirtschaft + Selbstversorgung** (die
eigentliche Ausbau-Qualität), Territorium nur schwach (rohes Land ≠ Qualität).

## Was die neue Bewertung sofort aufdeckt (ALASKA 100k, wir vs. JH)
- **prod 29 vs 87** – JHs Gebäude produzieren ~3× so viel (Auslastung!), nicht
  nur „mehr Gebäude". DER eigentliche Rückstand.
- **selfSuff 5 vs 7** – uns fehlen 2 Ketten (Eisen→Werkzeug/Waffen; iron≈0).
- **territory 1948 vs 4324**, **occMil 17 vs 29** – Expansions-Rückstand.
→ Konkrete, priorisierbare Baustellen statt einer einzigen Zahl. Auf manchen
Karten (z. B. dreamland) führen wir nach Qualität bereits (120,8 vs 98,8).

## Nutzung
- `bash eval.sh [saaten…]` – mittelt `avg_parity` (jetzt qualitätsbasiert).
- Einzellauf: `QUALITY`-Zeilen zeigen die volle Dimensions-Aufschlüsselung.
- Stellgrößen: `RTTR_AI_SEED`, `RTTR_MATCH_MAPS`, `RTTR_MATCH_MAXGF`.
- Weiterhin ausgegeben: `RESULT` (Rohzahlen), `ORPHANS` (Wege-Korrektheit),
  `ROADLEN` (Wege-Effizienz), `MILDBG` (Besatzung).
