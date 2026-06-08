# AdvancedAI – Iterations-Befunde (Self-Play vs. AIPlayerJH)

Stand: reproduzierbare Selbstspiel-Bewertung gegen die Bestands-KI (AIPlayerJH),
4 Karten / 6 Partien je Saat, Stärke = `mil*3 + econ + soldiers*0.3`,
`parity = stärke(AdvancedAI) − stärke(bester Gegner)`. Ziel: parity ≥ 0.

## 🔑 Wichtigster Befund: Bewertung war nicht reproduzierbar

Die Bestands-KI `AIPlayerJH` zieht ihre Zufallszahlen aus
`AI::getRandomGenerator()` (`libs/s25main/ai/random.cpp`) – ein prozess­lokaler
`static std::minstd_rand`, **mit `std::random_device` gesät**, also bei *jedem
Programmstart anders*. Folge: derselbe, unveränderte Build lieferte über 6 Läufe
parity-Werte von **−11,6 bis −20,3** (Streuung ~±3). Praktisch jede frühere
„Verbesserung/Verschlechterung" um wenige Punkte war reines Rauschen.

**Fix:** Saat über Umgebungsvariable `RTTR_AI_SEED` erzwingbar gemacht
(Produktion bleibt zufällig). Damit sind Messungen bitgenau reproduzierbar
(z. B. Saat 12345 → konstant −9,87). Robuste Bewertung = Mittel über mehrere
feste Saaten → `eval.sh` (Default 5 Saaten = 30 Partien).

> Nebeneffekt-Erkenntnis: Die *eigene* AdvancedAI ist deterministisch (keine
> adressabhängige Iteration) – sie würde im Mehrspieler-Lockstep **nicht**
> desynchronisieren. Die Nichtreproduzierbarkeit kam allein vom Gegner-JH.

## Robuster Referenzwert

`MEAN_PARITY = −11,76` über 5 Saaten (11/22/33/44/55), GF-Horizont 12000.
Das ist ein stabiles lokales Optimum der aktuellen Architektur.

## Reproduzierbar getestet und VERWORFEN (alle ≤ Baseline)

| Änderung | parity (5 Saaten) | vs. −11,76 |
|---|---|---|
| Baseline | **−11,76** | – |
| placeAt: K nächste Flaggen statt nur die nächste | −17,1 | schlechter |
| placeAt: K Flaggen, aber Straßenlänge ≤ 6 gedeckelt | −17,8 | schlechter |
| Militär: erst Baracken (kleiner Footprint) | −15,8 | schlechter |
| Fahnen alle 2 Felder entlang neuer Straßen | −16,1 | schlechter |
| EINE Zwischenfahne nur auf langen Straßen (≥5) | −13,6 | schlechter |
| Höhere Wirtschafts-Grundwerte (Förster/Säge/Farm) | −15,0 | schlechter |
| Vorgeschobenes 2. Lagerhaus als Netz-Knoten (mil≥5) | −11,76 | wirkungslos |
| Militär-Scoring: nah/inkrementell statt Frontier-fern | −14,1 | schlechter |
| Platzierungs-Versuche 15 → 40 | −12,1 | minimal schlechter |

**Gemeinsamer Nenner:** Jeder Hebel „mehr bauen / mehr Fahnen / mehr Straßen"
verschlechtert das Ergebnis. Bindende Ressource ist **nicht** der Bauwille,
sondern der **Güterdurchsatz durch ein begrenztes Wegenetz** (Träger­anzahl).
Belegt durch im Lager liegende, ungenutzte Bretter/Steine (bis 31/63) bei
gleichzeitig stockendem Bau.

## Ursachenanalyse der verbleibenden Lücke

1. **Platzierungs-Engpass (terrainabhängig).** Trace (Bergschlumpf):
   `road=OK` nur bei Anschluss­distanz 2, `road=FAIL` ab Distanz 3–4. Das Netz
   wächst nur in 2er-Sprüngen. Auf engem/gebirgigem Gelände gibt es zu wenige
   solcher Plätze → Frühstillstand (econ 3, mil 0–1, Material staut sich).
2. **Dichte-Lücke.** Selbst bei gleichem Militärstand (z. B. dreamland mil 6:6)
   baut JH ~50 % mehr Wirtschaft pro Territorium.
3. **Wachstum kompoundiert gegen uns.** Parität über die Zeit (Saat 11):
   GF 12000 → −12, GF 20000 → **−25**, GF 30000 → **−37**. JHs Vorsprung
   schneeballt (mehr Land → mehr Produktion → mehr Militär → mehr Land).
   Die Lücke ist also **kein Früh-Tempo-Artefakt, sondern ein Wachstumsraten-
   Defizit**.

## ✅ Durchbruch: Wegenetz-Planer umgesetzt (−11,76 → −7,15)

Der vermutete Architektur-Hebel hat sich bestätigt. Umgesetzt wurde die
JH-artige Anbindungs-Logik (`planConnection`, portiert aus
`AIConstruction::ConnectFlagToRoadSytem`):

- Statt „an die **nächste** Flagge (Luftlinie) anstöpseln" wird unter allen
  eigenen Fahnen im Umkreis die mit **minimalen Kosten** gewählt:
  `kosten = 2·Neubaulänge + Restweg_zum_Lager + 10·max_nicht_fahnbare_Folge`.
- Routen mit > 2 aufeinanderfolgenden nicht-fahnbaren Feldern werden verworfen
  (sonst nicht mit Fahnen unterteilbar → schlechter Güterfluss).
- Die Kandidatfahne muss selbst ans Lager angebunden sein (`FindPathOnRoads`).
- Anschließend `setFlagsAlongRoad` (Zwischenfahnen ~Abstand 2).

**Wirkung (reproduzierbar, Mittel über Saaten):**

| Schritt | parity |
|---|---|
| Baseline (naive nächste Flagge) | −11,76 |
| + JH-artige Anbindungswahl (`planConnection`) | **−8,66** |
| + Zwischenfahnen entlang guter Straßen | −8,39 |
| + vorgeschobene Lagerhäuser (ab mil≥4 als Netz-Knoten) | −8,42* |
| + `expandInterval` 180→120 (häufiger expandieren) | −7,48 |
| + `milSpacing` 5→4 | **−7,31** |
| **8-Saaten-Mittel des Endstands** | **−7,15** |

\* bei 12k GF neutral, bei 30k GF deutlich besser (−26,6 → −23,3).

**Warum Fahnen jetzt helfen (vorher schädlich):** Sie werden nur noch auf
*fahnbaren, kurzen, zielgerichteten* Straßen gesetzt, die Teil eines Baums zum
Lager sind – nicht mehr wahllos (das hatte die Träger erschöpft).

**Effekt auf das Kompoundieren** (Saat 11, parity über GF):
Baseline 12k −12 / 20k −25 / 30k −37  →  jetzt 12k −8 / 20k −12 / 30k −26.
Die Wachstumsrate ist also messbar näher an JH, der Vorsprung wächst langsamer.

Das frühere „im Lager stauende Material" ist verschwunden: Bretter/Steine
fließen jetzt (Lagerbestand 1–8 statt 21–31), die Wirtschaft läuft.

## Verbleibende Lücke (~7) und nächste Schritte

1. **Kampfkarten (z. B. TueranTuer, „Tür an Tür").** Auf engen Karten platzieren
   wir Militärgebäude inzwischen erfolgreich (Trace: `road=OK`), **verlieren sie
   aber im Kampf** (Endstand mil 0, Soldaten 50→9). Das ist kein Bau-, sondern
   ein **Gefechtsproblem**: bessere Verteidigung/Front-Verstärkung,
   Soldaten-Nachschub (Eisen/Waffen-Kette läuft bei uns kaum: iron≈0).
2. **~2 Militärgebäude Rückstand** auf den übrigen Karten – weiter an
   Expansionsrate/Besatzung feilen.
3. **Soldatenproduktion** (Bergbau → Schmelze → Schwert/Schild + Bier): bei uns
   unvollständig, daher kein nachhaltiger Truppennachschub für Expansion/Kampf.

Heuristisches Tuning der Wirtschaft ist ausgereizt; die nächsten echten Hebel
sind **Gefechts-KI** (Front halten/verstärken) und die **Waffen-/Soldaten-Kette**.

## Gefechts-KI untersucht (reproduzierbar) – Ergebnis: Metrik belohnt Aggression

Auf Wunsch „Front halten" gezielt geprüft. Ausgangspunkt: −7,31.

| Änderung | parity | Befund |
|---|---|---|
| **Naiver Angriff** (50 % der Soldaten auf jedes sichtbare Ziel) | **−7,31** | bestes |
| Stärke-bewusster Angriff (nur wenn stärker, JH-Logik portiert) | −9,58 | schlechter |
| Angriff komplett aus | −8,67 | schlechter |
| Größere Frontgebäude (Festung/Wachturm bevorzugt) | −11,70 | deutlich schlechter |

**Erkenntnis:** Die parity-Metrik ist *relativ* (`uns − Gegner`). Aggressive
Abnutzung schwächt auch den Gegner und ist daher netto positiv – selbst wenn wir
Soldaten verlieren. Konservatives Verteidigen lässt den Gegner ungestört wachsen
(schlechter). Größere Gebäude kosten Bauplatz/Zeit und damit **Gebäudezahl**
(jedes Militärgebäude zählt in der Metrik gleich `×3`, egal wie groß) → weniger
Punkte.

**Folge:** „Front halten" im Sinne *defensiver* Maßnahmen verbessert *diese*
Metrik nicht. Der verbleibende Verlust auf engen Kampfkarten (TueranTuer, mil 0)
bräuchte **kartenadaptives Verhalten** (auf engen Karten verteidigen, auf
offenen angreifen) – das ist mehr als ein Parameter und schlägt im Mittel
negativ aus, weil es den Aggressionsvorteil der offenen Karten opfert.

## Wegenetzplanung korrigiert (Vorrang-Auftrag)

Gemeldete Bugs: (a) Fahnen ohne angeschlossene Wege, (b) Häuser ohne
Wegenetz-Anschluss, (c) unsinnig verbundene Wege. Ursachen gefunden:

1. **Test-Harness führte Befehle in falscher Reihenfolge aus** (erst *fetch*,
   dann *think*, dann *execute*) → die KI plante Straßen gegen einen veralteten
   Welt-Zustand, der ihre eigenen frischen Gebäude/Fahnen noch nicht enthielt.
   Behoben: Welt fortschreiben → KI denkt → Befehle am Netzwerk-Frame SOFORT
   ausführen.
2. **Straße + Fahnen wurden im selben Tick wie das Gebäude geplant** – und bis
   zu 5 Gebäude/Tick, von denen keines die anderen „sah" → überlappende Wege,
   Geisterfahnen bei fehlgeschlagenem Straßenbau.

**Lösung: aufgeschobene Anbindung (`runConnect`, nach JHs ConnectJob-Prinzip).**
Gebäude werden zuerst gesetzt; die Straße wird ERST gebaut, wenn die Fahne real
in der Welt existiert und gegen den AKTUELLEN Zustand geplant werden kann.
Fahnen werden nur entlang einer tatsächlich gebauten Straße gesetzt; dauerhaft
nicht anbindbare Bauten werden aufgeräumt.

**Verifikation:** Neue Test-Diagnose `ORPHANS` zählt Gebäude/Baustellen ohne
jegliche Straße an der Fahne. Ergebnis nach dem Fix: **0 Waisen** auf allen
Karten und über 100k GF (vorher traten genau die gemeldeten Symptome auf).

**Nebenwirkungen:**
- Großkarte (ALASKA, 100k GF): Wirtschaft besser angebunden, parity
  ~−126 → **~−99** (Bretter fließen, keine staufreien Materialberge mehr).
- Kleine Karten-Suite leicht schlechter (−7 → ~−11), **konzentriert auf die
  Nahkampfkarte TueranTuer**: dort kostet die etwas spätere Anbindung die
  Besetzung der Frontgebäude (Kampf-Thema, bewusst zurückgestellt).

## Wirtschafts-Engpässe auf Großkarten (ALASKA 100k)

JH erreicht mil 21–30 / econ 95–115, wir mil 7–8 / econ 44–60. Diagnose:
1. **Expansionsrate** ist der Hauptengpass: unsere Militär-Expansion stockt
   (mil ~7–8), JH wächst weiter → Territorium → Wirtschaft kompoundiert für JH.
2. **Eisen/Werkzeug-Kette läuft nicht** (iron≈0) → keine neuen Werkzeuge →
   wenige Bauarbeiter → langsamer Hausbau (17 Baustellen gleichzeitig „in
   Arbeit", aber langsam fertig). JH baut Eisen ab (iron 6–7).
3. **Wirtschaft clustert am HQ**, JH verteilt sie übers Gebiet (Fahnen überall →
   leichtere Anbindung weiterer Militärgebäude an der Front).

## Wege-Optimierung: mathematische Sicht (MST / nächster Netzpunkt)

Frage: unnötig lange Wege – gibt es eine allgemeine mathematische Lösung?

**Ursache gefunden** in der Kostenfunktion `2*Länge + Restweg_zum_Lager + …`:
Der `Restweg_zum_Lager`-Term zog Anschlüsse zu *lagernahen, aber weit
entfernten* Fahnen → lange neue Straßen. (JH kommt damit klar, weil sein Netz
dicht ist; unser dünneres Netz ließ den Term dominieren.)

**Lösung 1 – MST-Sicht:** Ist man erst *irgendwo* am Netz, routet das
vorhandene Wegenetz selbst zum Lager. Also primär die **neue Straßenlänge**
minimieren:
```
kosten = 10*neue_Länge + Restweg_zum_Lager/4 + 10*nicht_fahnbare_Folge
```
(Restweg nur noch schwacher Tiebreaker.)

**Lösung 2 – Steiner-Punkte:** Der nächste Netzpunkt ist oft kein Knoten
(Fahne), sondern eine Kante (Straße). Daher kann jetzt auch *mitten auf einer
eigenen Straße* eine **Kreuzungsfahne** gesetzt und dort angeschlossen werden
(`planConnection` liefert `junction`-Ziel, `runConnect` setzt die Fahne zuerst).
Hinweis: wirkt nur in fahnenarmen Bereichen – durch die dichten Zwischenfahnen
(`setFlagsAlongRoad`, ~Abstand 2) ist der nächste Netzpunkt meist schon eine
Fahne, daher aktuell selten aktiv (aber korrekt als Verallgemeinerung).

**Verifikation (neue Diagnose `ROADLEN`, Straßenfelder je Gebäude, 100k GF):**

| Karte | wir | JH |
|---|---|---|
| ALASKA | **4,5** | 5,3 |
| TueranTuer | **3,5** | 7,0 |
| Bergschlumpf | 6,3 | 5,4 |
| DoppeltBedroht | 10,6 | 7,6 |
| dreamland | **5,1** | 8,8 |

→ Nach der Umgewichtung ist unser Netz auf 3 von 5 Karten **effizienter als
JH**. Der Ausreißer DoppeltBedroht (10,6) ist **kein Längen-, sondern ein
Gebäudezahl-Problem** (nur 14 Gebäude vs. JH 24 → Wege-Overhead auf wenige
Gebäude verteilt) – das ist die bekannte Expansions-/Wirtschaftsstockung.
ALASKA-parity dadurch zusätzlich ~−99 → **~−90…−95**.

## Platzierungs-Bugs behoben (gemeldet)

1. **Förster ohne Holzfäller → Wald-Verstopfung.** Ursache: Förster war der
   proaktive Treiber (`2+mil/2`), Holzfäller folgte. Fix: **Holzfäller ist jetzt
   der Treiber**, Förster bleibt `min(2+mil/2, #Holzfäller)` → nie mehr Förster
   als Holzfäller, gepflanzte Bäume werden gefällt.
2. **Steinmetz (Quarry) ohne Steine.** Ursache: in `scorePlacement` waren nur
   *Minen* an ein echtes Vorkommen gebunden. Fix: ortsgebundene Rohstoffe
   (Steine UND Fisch) brauchen jetzt `rating>0`, sonst wird der Platz verworfen.
3. **Bauernhöfe zu nah an Förstern / zu wenig Platz.** Neuer Eignungs-Check
   `placementAllowed`: Höfe nur mit Abstand ≥6 zu Förstern, ≥4 zu anderen Höfen
   und ≥60 % offener (bebaubarer) Fläche im Umkreis 2; Förster zudem nicht direkt
   an Höfe.

**Wirkung:** Standard-Suite **−11,3 → ~−9,2**; ALASKA 100k ~−100 (Bugs behoben,
Wirtschaft sauberer). Engere Hof-Abstände waren dabei besser als lose (Höfe mit
echtem Feld-Platz arbeiten effizienter).

## Richtungs-Bias der Expansion behoben (gemeldet: „nur links/oben")

**Diagnose (mit neuer `MILSECTORS`-Diagnose, 8 Sektoren um HQ, adv vs. JH):**
- Unsere Militärgebäude lagen nur in W/NW (Ost/Süd = 0). **JH verteilt über alle
  8 Sektoren** → es war unser Bug, kein Engine-Artefakt.
- Ursache: Die Gebäudefahne liegt immer im **Südosten** des Gebäudes. An der
  Ost-/Südkante des Territoriums fällt die Fahne nach AUSSEN → Bauplatz ungültig
  (BQ=Nichts) → dort entstehen gar keine Kandidaten. Nur die NW-Kante ist
  baubar; greedy-Frontier verstärkt das (Compounding).

**Fix:** Akzeptanz und Score getrennt. Ein Platz gilt jetzt als „Front", wenn
fremdes Land in **Militärradius-Nähe (4 Schritte)** liegt – also auch ein paar
Felder INNERHALB der Grenze (dort ist die SO-Fahne gültig). Der Militärradius
schiebt die Grenze trotzdem nach außen. Der Score nutzt weiter die enge
2-Schritt-Front (kein Über-Compounding), plus milder Sektor-Ausgleich.

**Wirkung (ALASKA 100k, seed11, Seite 0):**
| | vorher | nachher |
|---|---|---|
| Sektoren mit Militär | W/NW (2 von 8) | **alle 8** |
| Territorium | 2003 | **2680** (+34 %) |
| besetzte Militärgeb. | 16 | **27** (JH: 19) |
| Qualität gesamt | 270 | 289 |
| Waisen (Wege) | 0 | 0 |

Expansion ist damit konkurrenzfähig (Territorium/Militär nahe JH). Der
verbleibende Rückstand ist jetzt eindeutig die **Wirtschafts-Produktivität**
(prod 37 vs. JH 87, selfSuff 5 vs. 7 – fehlende Eisen-/Werkzeugkette).

## Kritischer Fix: Steinbrüche wurden gar nicht mehr gebaut (Riesen-Hebel)

Der zuvor eingebaute Quarry-„Vorkommen nötig"-Gate prüfte
`GetResourceRating(pt, Stones)` – das ist aber nur dann >0, wenn EXAKT auf dem
Bauplatz ein Granitblock liegt. Ein Steinbruch wird aber NEBEN den Steinen
gebaut (auf Granit kann man nicht bauen) → der Gate verwarf JEDEN Steinbruch-
Platz → **null Steinbrüche → kein Steinnachschub**. Da JEDES Gebäude Bretter
UND Steine braucht, würgte das die gesamte Bautätigkeit ab.

**Fix:** Für Oberflächen-Rohstoffe (Steine, Fisch) jetzt `CalcResourceValue(pt)`
(Umkreis-Summe im Ressourcenradius) statt des Werts am Bauplatz. Minen nutzen
weiter den Wert am Platz (Erz wird senkrecht abgebaut). Steinbrüche entstehen
nun korrekt in Steinnähe.

**Wirkung (Durchbruch):**
| | vorher | nachher |
|---|---|---|
| Standard-Suite (5 Saaten) | ~−27 | **~−6,9** |
| ALASKA 100k (3 Saaten) | ~−260 | **~−105** |
| ALASKA Produktivität (S0) | 37 | **64** (JH 83) |
| Selbstversorgung (S0) | 5/7 | **7/7** |
| Gebäude (S0) | 82 | **133** |
| Waisen (Wege) | 0 | 0 |

Steine waren ein versteckter Flaschenhals der GESAMTEN Wirtschaft. Lehre: bei
Oberflächen-Rohstoffen den UMKREIS prüfen, nicht den Bauplatz selbst.

## Periodische Wegenetz-Optimierung (Querverbindungen + Stau-Erkennung)

Auf Wunsch: regelmäßige Prüfung, ob das Netz optimiert werden kann und ob Staus
auftreten. Bisher wuchs das Netz als **Baum zum Lager** – Waren zwischen zwei
Zweigen mussten den langen Umweg über die Wurzel nehmen.

**Neu: `runRoadOptimize()`** (Takt `roadOptInterval`, Default 700 GF):
- **Stau-Erkennung:** sortiert alle eigenen Fahnen nach wartenden Waren
  (`noFlag::GetNumWares()`, max 8) – die vollsten zuerst entlasten.
- **Querverbindungen/Abkürzungen** (analog JHs `BuildAlternativeRoad`): baut von
  einer Fahne eine direkte Straße zu einer nahen, angebundenen Fahne, wenn der
  bestehende On-Road-Umweg ≥ 4× so lang ist wie die neue Straße (Route muss
  fahnbar sein, ≤2 nicht-fahnbare Felder). Max. 3 pro Lauf (keine Träger-Flut).

**Messung:** parity-neutral (Suite ~−7, ALASKA ~−104; Waisen 0) – greift in den
Testpartien spürbar (32 Abkürzungen/Partie), aber Transport ist dort nicht der
Engpass (Produktivität ist es). Der Mechanismus wirkt, wo Stau real auftritt
(dichte Wirtschaft, sehr lange Partien) und verbessert den Warenaustausch
zwischen Zweigen.

## Bauernhof-Platz: echte Feldfläche + Feldschutz

Gemeldet: um Bauernhöfe wird zu wenig Platz gelassen -> sie bleiben unproduktiv.

**Fixes:**
1. **Feldmengen-Bewertung:** Bauernhof-Plätze werden über `CalcResourceValue(pt,
   Plantspace)` (Umkreis-Summe der freien/​fruchtbaren Felder im Arbeitsradius)
   bewertet, plus Mindestschwelle (kein Hof ohne genug Feld). Vorher zählte nur
   der Wert am Bauplatz selbst (≈0) -> Höfe landeten in zu engen Lagen.
2. **Feldschutz:** Kein anderes Gebäude wird in den Arbeitsradius (2) eines Hofs
   gesetzt -> die Felder bleiben frei. Höfe halten Abstand zu Förstern (6) und
   anderen Höfen (5, sonst überlappen die Felder).

**Wirkung:** Standard-Suite **~−6,9 → ~−4,75**; ALASKA (80k GF) Produktivität
67–76, Selbstversorgung **7/7**. Bauernhöfe sind deutlich produktiver.

## ⚠️ Vorbestehender Absturz bei sehr hohem GF (separat, NICHT von der KI)

Bei Messungen mit **100k GF** auf ALASKA tritt auf MANCHEN Saaten ein Segfault
WÄHREND der Simulation auf (ab ca. 90k GF). Wichtig: **der unveränderte
Baseline-Stand stürzt ebenfalls ab** (z. B. Saat 44/66) – es ist also ein
**vorbestehender, layout-/saat­abhängiger Fehler bei sehr langen Partien**, nicht
durch die KI-Änderungen verursacht (Platzierungs-Änderungen verschieben nur,
welche Saaten betroffen sind). Unter ~90k GF (und in der Standard-Suite ~12k)
tritt er nicht auf.
- Auswertung großer Karten daher bei **≤ 80k GF** (stabil auf allen Saaten).
- Der Absturz sollte separat untersucht werden (Debug-Build/Sanitizer nötig;
  vermutlich eine Engine- oder Kommando-Kante bei sehr großen Netzen/Partien).

## Nutzlose Fahnen werden aufgeräumt

Gemeldet: es werden weiterhin Fahnen ohne Nutzen gesetzt. Messung (neue
Diagnose `orphanFlags`): ~2 reine Waisenflaggen je Seite (ALASKA) – entstehen,
wenn ein `BuildRoad` bei Ausführung scheitert (z.B. Konflikt mehrerer gleichzeitig
beauftragter Straßen), die zugehörige `SetFlag` aber gesetzt wurde.

**Fix:** `runRoadOptimize()` räumt zu Beginn jedes Laufs **reine Waisenflaggen**
ab – eigene Fahnen OHNE jede Straße UND ohne Gebäude (NW). Da Straßen binnen
weniger NWF gebaut werden, ist eine solche Fahne zum (seltenen) Optimierungslauf
eine echte Waise und wird per `DestroyFlag` entfernt. Gebäude-/Kreuzungs-/
Zwischenfahnen sind geschützt (haben Gebäude bzw. Straße).

**Wirkung:** `orphanFlags` **2 → 0** (ALASKA, alle Saaten); Suite praktisch 0
(nur vereinzelt eine ganz am Partie-Ende erzeugte, die der nächste Lauf fängt).
Parität neutral. Generaler Mechanismus: fängt Waisenflaggen aus JEDER Quelle.

## Produktionsketten-Verhältnisse + räumliche Nähe

Gemeldet: Gebäudezahlen der Ketten passen nicht zusammen (z.B. 10 Schmieden bei
2 Eisenschmelzen, Förster/Holzfäller nicht im Verhältnis).

**Ursache:** Nachgelagerte Gebäude skalierten mit `mil` (Territorium) statt mit
ihrem ZULIEFERER. Bei mil≈24 ergab das Armory `1+mil/4≈7` + Metalworks
`1+mil/8≈4` = ~11 Eisenbarren-Verbraucher, aber nur ~2 Schmelzen.

**Fix – alle Ketten an die Vorstufe gekoppelt:**
- Holz: Förster : Holzfäller : Säge = **1 : 1 : ½** (Wald nachhaltig).
- Getreide: Mühle = ½·Höfe, **Bäcker = Mühlen**, Brauerei aus Getreide.
- Metall: **Schlosserei ≈ Schmiede ≈ ½·Schmelzen** (statt mit `mil`!) → ~1
  Eisenbarren-Verbraucher je Schmelze, beide Linien (Werkzeug+Waffen) vertreten.
  Behebt das 10:2-Missverhältnis.
- Mint = f(Goldmine).

**Räumliche Nähe (`supplierTypes` + `buildBuilding`):** nachgelagerte Gebäude
werden bevorzugt NAHE ihrer Vorstufe platziert (Säge an Holzfäller, Schmelze an
Erz-/Kohlemine, Schlosserei/Schmiede an Schmelze, Mühle an Farm, Bäcker an
Mühle …) → kurze Wege der direkt aufeinanderfolgenden Linien. A/B: leicht besser
als ohne.

**Wirkung:** Ketten jetzt im Verhältnis; ALASKA-Qualität 352→**~392**; Suite
~−7 (im Rausch-Bereich der Baseline). Hinweis: die `prod`-Kennzahl (Σ
Produktivität) belohnt tendenziell ÜBERbau – die *korrekte* Balance ist real
effizienter (weniger verschwendete Bauarbeiter/Material/Plätze), auch wenn die
reine Summe das nicht voll abbildet.

## Ketten-Feinkalibrierung an Engine-Arbeitszeiten (JOB_CONSTS)

Aus `gameData/JobConsts.cpp` (work_length+wait je Arbeiter-Zyklus):
| Arbeiter | Zyklus (GF) |
|---|---|
| Förster (Pflanzer) | ~370 |
| Holzfäller | ~937 |
| Zimmermann (Säge) | ~575 |
| Eisenschmelzer | ~1110 |
| Schmied (Waffen) | ~1110 |
| Schlosser (Werkzeug) | ~1250 |
| Müller | ~565 |
| Bäcker | ~564 |

**Kalibrierte Verhältnisse:**
- **Förster : Holzfäller = 2 : 3.** Reiner Zyklus sagt 1:2,5 (Förster schneller),
  in der PRAXIS aber langsamer (Pflanzplatz/Baumwachstum/Wege) – gemessen ist 2:3
  optimal (ALASKA-Produktivität 72, Leerlauf 6–7). 1:1 überbaut Förster, 1:2
  hungert Holzfäller aus (prod 56).
- **Säge : Holzfäller = 1 : 2** (Zimmermann ~575 schneller, aber Holz wird
  geliefert; Holzfäller hat Laufzeit).
- **Mühle = Bäcker** (Zyklen ~565 ≈ 564, 1:1).
- **Schmelze : (Schlosserei+Schmiede) = 1 : 1** (~1110 ≈ 1110/1250) → je ½·Schmelzen.
- **Kohleminen > Eisenminen** (Kohle wird von Schmelze UND Schmiede UND Mint
  verbraucht): Kohle 3, Eisen 2.
- **Brauerei = 1+mil/5** (Bierbedarf ∝ Soldaten; Getreide-Angebot Höfe=1+mil/3
  skaliert ebenfalls mit mil → konsistent).

**Ergebnis:** Ketten im Verhältnis UND produktiv: ALASKA prod **72–73**,
Leerlauf **6–7** (vorher 10–17), Selbstversorgung **7/7**. Lehre: reine
Zyklus-Zeiten sind nur Obergrenze – Geh-/Wachstums-/Platzeffekte erfordern für
Sammler (Förster) mehr als die Theorie.

## Minen blieben bei 2 hängen – Aufklärungs-Deckel behoben

Gemeldet: es werden nur ~2 Kohle-/2 Eisenminen gebaut, obwohl mehr möglich wäre.

**Hauptursache:** In `runScouting` stand `needOre = (#Kohle + #Eisen) < 2`. Sobald
2 Minen standen, wurden **keine Geologen mehr losgeschickt** → kein weiteres Erz
gefunden → nie mehr als ~2 Minen, egal wie viel Nahrung/Bergfelder da waren.

**Fixes:**
1. **Aufklärung weiter, solange mehr Minen gewünscht** als vorhanden:
   `needOre = #Minen < desiredCount(Kohle)+desiredCount(Eisen)+desiredCount(Gold)`.
2. **Minen-Mengen skalieren mit dem Bedarf** (Territorium): Kohle `2+mil/4`,
   Eisen `min(2+mil/4, #Kohle)` (Eisenerz ist ohne Kohle nutzlos und Kohle
   versorgt auch die Schmiede → Eisen ≤ Kohle), Gold `1+mil/12`. Begrenzt durch
   gefundene Vorkommen (Platzierung) und Nahrung (→ Bergarbeiter).
3. **Schmelze = min(Eisen, Kohle)** (Mind. 1) statt `=Eisen` → keine
   kohle­verhungerten Überschuss-Schmelzen, wenn mehr Eisen als Kohle vorliegt.

**Wirkung (ALASKA 80k):** Minen **2/2 → ~6 Kohle / ~6 Eisen / 2 Gold**, Qualität
352–358, Leerlauf 4–11, Selbstversorgung 7/7. (Erste Variante – Minen direkt an
die NAHRUNG gekoppelt – führte zu 10 Eisen/6 Kohle, also kohle­verhungerten
Schmelzen und Leerlauf-Explosion; daher Bedarf-Kopplung + Eisen≤Kohle.)

## Gold-Kette: Soldaten mit Münzen befördern

Gemeldet: Gold wird nicht zur Beförderung von Rekruten genutzt. Gewünschte
Strategie: nahe der Münzprägerei einen Wachturm/Burg als dediziertes
Beförderungs-Gebäude; Gold dort aktivieren; Generäle automatisch auslagern.

**Engine-Mechanik:** `SetCoinsAllowed(bool)` (Goldzufuhr, Default AN) und
`SetTroopLimit(pos, rang, anzahl)` (Standard-GameCommand, KEIN Addon nötig).
Beförderung passiert automatisch bei Münzen + beförderbaren Soldaten. Vorher tat
die AdvancedAI mit Münzen GAR NICHTS.

**Umsetzung (`manageMilitaryGold` + `ensureUpgradeBuilding`, im settingsInterval):**
- Beförderungs-Gebäude = INLAND (`Far`), angebundener Wachturm/Burg, möglichst nah
  an der Münzprägerei.
- Dort **Gold AN**; `SetTroopLimit`: Rang 0 (Rekruten)=max, Mittelränge je 1,
  **Generäle (max. Rang)=0** → Generäle werden ausgelagert (wandern an die Front),
  frische Rekruten rücken nach und werden mit Gold befördert.
- An allen anderen Gebäuden Gold AUS → Münzen konzentrieren sich am Upgrade-Bau.
- Kein Inland-Turm vorhanden: `ensureUpgradeBuilding` baut einen nahe Mint/HQ
  (Cooldown gegen Doppelbau).
- **Sicherheits-Gates:** nur aktiv, wenn die Mint wirklich Münzen liefert; Generäle
  nur an sicheren Inland-Bauten auslagern (sonst würde ein Grenzgebäude geschwächt).

**Wirkung (ALASKA 80k):** Wo die Mint prägt (mintProd=100), wächst die Armee
deutlich: seed22 369→436, seed33 320→346 (Gold wird verbraucht statt zu stauen).
Suite ~neutral. Diagnose `MINES{…,mint,mintProd}`.

**Offen (separat):** Auf manchen Seeds steht die Mint trotz höchster Kohle-
Priorität (Default Coal→Mint=10) auf 0 % – Kohleknappheit/Anbindung. Eigenes
`ChangeDistribution` ist NICHT nötig (verschlechterte alles).

## Inland-Soldaten an die Front verschieben

Gemeldet: Soldaten tief im Inland werden dort nicht gebraucht – sie gehören an
die Front.

**Engine-Mechanik (wichtig!):**
- `CalcRequiredNumTroops = (maxTruppen-1)·Schieberegler/SCALE + 1` – der **Regler
  deckelt die GESAMTzahl** je Gebäude (nach Frontnähe), `SetTroopLimit` nur **pro
  Rang**. Niedriger Inland-Regler → weniger Soldaten im Inland → Engine schiebt sie
  fortlaufend an die Grenze.
- `SetTroopLimit` wirkt für die KI **immer** (kein Addon nötig; `SetTroopLimit::
  Execute` prüft kein Addon – das Military-Control-Addon betrifft nur die Spieler-UI).

**Lehren aus Messreihen (ALASKA 80k):**
- **Per-Gebäude leeren (SetTroopLimit) ist gefährlich:** ~1000-GF-Takt → ein gerade
  zur Front werdendes Inland-Gebäude bleibt geleert und wird erobert (occMil 19→15,
  Armee/Land-Verlust). Der **Schieberegler ist sicher** (Engine bewertet Frontnähe
  jeden Tick neu, füllt sofort nach).
- **Inland-Regler:** 6→4 verschiebt Soldaten an die Front, Metriken stabil. Zu tief
  (2) ließ die Armee einbrechen (zu viele freie Soldaten → Angriffsverluste); 8
  (voll) verlor Inland-Gebäude. **4/6/voll/voll** (Inland/Mittel/Hafen/Grenze) ist
  der robuste Kompromiss.
- Bestätigt die Nutzer-Einsicht: bei **individueller** Steuerung müssen die Regler
  hoch stehen, sonst hungert der Regler das Beförderungs-Gebäude aus. Wir steuern
  Inland aber bewusst über den **Regler** (sicher) und nur das stabile
  Beförderungs-Gebäude per `SetTroopLimit` (Generäle auslagern).

**Ergebnis:** Fortleitung überzähliger Inland-Soldaten an die Grenze; Front voll,
Ausbildung läuft weiter (Beförderungs-Gebäude behält genug Rekruten). ALASKA total
~366, Armee stark, occMil stabil.

## Automatische Self-Play-Optimierung (Durchbruch)

Statt weiter von Hand zu tunen: ein Black-Box-Optimierer (`harness/
optimize_selfplay.py`, reines Python, keine Pakete) treibt den reproduzierbaren
`Test_aiselfplay` und maximiert die mittlere `avg_parity`.

- **(μ/μ_I, λ)-Evolutionsstrategie** mit selbst-adaptiver Schrittweite im normierten
  Parameterraum; Auswertung = Self-Play je Saat **parallel über 16 Kerne** (~4 s/Lauf).
- Optimiert die in `AIParams.h` exponierten Knöpfe (Planertakte, milSpacing,
  Angriffsparameter, Platzierungsgewichte, mil0..3). Champion wird über **8 Saaten**
  gegengeprüft (Rauschfilter), bester Satz → `best.aiparams`.
- **Wichtiger Bugfix:** `RTTR_AI_PARAMS` muss ABSOLUT sein (Subprozess-cwd =
  build), sonst stilles Fallback auf Defaults (alle Kandidaten = Baseline).

**Ergebnis (40 Generationen, ~30 min):**
- Optimierungs-Saaten: parity **−6,77 → −0,41** (+6,4).
- **Ungesehene Saaten** (Overfit-Test): Mittel **−7,96 → −0,37**.
- Neue Defaults (eingebacken, ohne Param-Datei): **Mittel +0,27** über 10 Saaten –
  viele Karten jetzt **positiv** (Gleichstand/leicht vor JH im Kampf-Suite).

**Gefundene Strategie** (eingebacken in `AIParams.h`): Wirtschaft schneller takten
(econInterval 80→40), aggressiver expandieren (120→80), dichteres Militär
(milSpacing 4→3), max. Angriffsstärke (mil3 5→8) aber **kleinere Angriffswellen**
(attackFractionPct 50→30), Ressourcen-Platzierung stärker gewichten (10→20).

**Offen:** Optimiert wurde die (kurze) Kampf-Suite. ALASKA (lange Wirtschaft) blieb
gemischt (seed11 351→378, seed33 371→344) – ein separater Lauf mit Wirtschafts-
Karten/langem GF könnte die Langspiel-Defaults getrennt tunen.

## Zweiter Lauf: Kampf + Wirtschaft gemeinsam (Zielkonflikt entdeckt)

Der erste (reine Kampf-)Lauf brachte Kampf-parity ~0, **verschlechterte aber die
lange Wirtschaft drastisch**: ALASKA@40k parity ≈ **−64** (aggressive Auslegung
opfert Wirtschaft). Daher: Optimierer um **mehr Knöpfe** (mil4..7 Besatzung,
expandPerTick) und ein **gemischtes Ziel** (Kampf-Suite + ALASKA-Wirtschaft)
erweitert.

**Ergebnis (balancierter Satz, jetzt Default):**
| Szenario | vor Optimierung | reiner Kampf | **balanciert (Default)** |
|---|---|---|---|
| Kampf-Suite (Mittel) | ~−7 | **−0,4** | −3,5 |
| ALASKA 40k (Mittel) | — | −64,6 | **−22,6** |

Der balancierte Satz gibt ~3 Kampf-parity ab und gewinnt ~42 Wirtschafts-parity
(40k, über mehrere Saaten konsistent, auch ungesehene) – klar der bessere
Allrounder. ALASKA@80k ist sehr verrauscht (±70), nicht entscheidend.

**Profile** (in `harness/`, via `RTTR_AI_PARAMS` wählbar):
- `profile_balanced.aiparams` = aktueller Default (eingebacken in AIParams.h).
- `profile_rush.aiparams` = rein kampf-optimiert (Kampf ~0, Wirtschaft schwach).

**Gefundene Strategie (balanciert):** weniger hektisch (econInterval 40→93),
lockereres Militär (milSpacing 3→5), **höhere Angriffsschwelle** (5→8) und kleine
Angriffswellen (33 %), volle Expansionsrate (expandPerTick 4), Inland klein
(mil4=5)/Front voll (mil7=8).

## Abgetrennte Gebäude wieder anbinden

Gemeldet: eroberte Gebäude bzw. Gebäude, die durch Gebietsverlust vom Wegenetz
getrennt wurden, werden nicht wieder verbunden.

**Umsetzung:** `reconnectOrphanedBuildings()` (im Wegenetz-Takt): scannt eigene
Gebäude; ist die Gebäudefahne nicht mehr ans Lager angebunden (`isFlagConnected`
== false), wird sie zur Wieder-Anbindung eingereiht (`enqueueConnect`; die Straße
baut `runConnect`). Neu: `PendingConnect.allowDestroy` – bei Wieder-Anbindung
`false`, damit ein vorübergehend unerreichbares (bestehendes/erobertes) Gebäude
NICHT abgerissen wird (nur Geisterbauten aus fehlgeschlagener Platzierung). Der
nächste Lauf versucht es erneut, wenn sich das Territorium ändert.

**Wichtige Eingrenzung (per Self-Play gemessen):** Militärgebäude nur im sicheren
INLAND (`Far`) anbinden. Ein abgetrenntes FRONT-Militärgebäude (frisch erobert)
anzubinden lockt Soldaten in eine exponierte Vorwärtsposition → Überdehnung/
Verluste (Kampf-Suite −1,9 → −4,5!). Mit der Eingrenzung (Wirtschaft + nur Inland-
Militär) ist die Kampf-Suite wieder neutral (−2,2, im Rauschen); ALASKA unverändert
(die Self-Play-Szenarien erzeugen solche Trennungen kaum – der Fix wirkt v.a. in
ECHTEN Partien mit Eroberung/Gebietsverlust).

## Erschöpfte Fischgründe merken

Gemeldet: Fische regenerieren sich nicht – die KI soll sich leergefischte Stellen
merken und dort/nahebei keine neuen Fischerhütten mehr bauen.

**Engine:** `nofFisher` zehrt Fisch ab (außer Addon `INEXHAUSTIBLE_FISH`); ist das
Wasser im Arbeitsradius (7) leer, feuert die Hütte `NoMoreResourcesReachable`.

**Umsetzung:**
- `handleEvent(NoMoreResourcesReachable)`: ist das erschöpfte Gebäude eine
  `Fishery`, wird seine Position in `depletedFishSpots_` gemerkt (bevor abgerissen).
- `placementAllowed(Fishery)`: kein Neubau im Fischer-Arbeitsradius (7) eines
  gemerkten leergefischten Orts. Bei aktivem `INEXHAUSTIBLE_FISH` entfällt die Sperre.

**Lehre:** Eine generelle Fischerei-ABSTANDSregel (keine zwei Hütten < 7 Felder)
habe ich verworfen – sie baute auf fischreichen Küsten zu wenige Hütten →
Nahrungsmangel → Kampf-Suite −1,8 → −7,8! Nur die Erschöpfungs-Erinnerung ist
neutral (Suite unverändert −1,8) und löst genau den gemeldeten Fall. (Wo zu wenig
Fisch ist, sperrt ohnehin `scorePlacement` über die CalcResourceValue-Schwelle.)

## Werkzeugproduktion: bedarfsgesteuert (mit Addon) – und ein klarer Messbefund

Gewünscht: Werkzeug aktiv/bedarfsgerecht steuern; mit dem Addon `TOOL_ORDERING`
direkt bestellen und bei 0 die Produktion abschalten (mehr Eisen für die Schmiede).

**Engine:** Der Schlosser fertigt BESTELLTE Werkzeuge zuerst (Addon), sonst nach
PRIORITÄT; alle Prioritäten 0 + keine Bestellung -> Schlosser steht -> kein
Eisenverbrauch. `aii.ChangeTools(settings, order_delta)` setzt beides.

**Umsetzung (`adjustToolProduction`):**
- **Mit Addon TOOL_ORDERING:** bedarfsgerechte DIREKT-BESTELLUNG – nur der
  Fehlbedarf eines kleinen Puffers (4) der 7 essenziellen Werkzeuge wird bestellt,
  Produktions-Slider 0. Ist nichts offen -> Schlosserei steht -> Eisen frei.
- **Ohne Addon:** bewährte STETIGE Produktion der 7 essenziellen Werkzeuge (Prio 1).

**Wichtiger Messbefund (warum NICHT generell drosseln):** Das Drosseln/Stoppen der
Werkzeugproduktion zum Eisensparen hat in AUSFÜHRLICHEN Tests die Wirtschaft
KONSISTENT verschlechtert (ALASKA40k −26 -> −37…−46), egal in welcher Variante
(JH-artiger Bedarf über `inventory[Job]` – zählt beschäftigte Arbeiter NICHT, daher
unbrauchbar; Lager-Puffer 3/4/8/12; 7 vs alle 12 Werkzeuge). Ursache: weniger
Werkzeug -> langsamere Arbeiterstellung -> Wirtschaftseinbruch; der Eisen-Vorteil
für die Schmiede wiegt das im Self-Play nicht auf. Auch: alle 12 Werkzeugtypen zu
fertigen verzettelt den EINEN Schlosser (Axt/Säge kommen langsamer).
**Deshalb:** Default (ohne Addon) = robuste Dauerproduktion (kein Regress, Suite
−1,8 unverändert, ALASKA40k identisch −26,3); das Spar-/Bestellverhalten ist
bewusst NUR mit aktivem Addon aktiv (Opt-in, genau das vom Nutzer beschriebene
Szenario).

## Geologen nur zu UNERFORSCHTEN Bergwerksfeldern

Gemeldet: Geologen machen nur auf Bergwerksfeldern Sinn und werden unsinnig oft
losgeschickt.

**Engine:** Der Geologe setzt auf jedem vermessenen Feld ein SCHILD (`noSign`) und
meidet beschilderte Felder selbst. Die alte `runScouting` schickte aber trotzdem
bei JEDEM Takt bis zu 4 Geologen los, sobald irgendein Mine-BQ-Berg in Reichweite
war – auch zu längst vermessenen Bergen (Geologe lief dann nur herum).

**Fix:** Nur losschicken, wenn ein UNERFORSCHTES Bergwerksfeld in Reichweite ist =
Mine-BQ-Feld OHNE Schild (`!GetSpecObj<noSign>`). Sind alle Berge vermessen, hört
es von selbst auf.

**Wichtig (Messbefund):** Eine zusätzliche Bremse (Cooldown/weniger Geologen) hat
die frühe Erzsuche verzögert -> spät Minen -> kein Eisen/Waffen -> Kampf-Suite
−1,8 → −8,9! Schnelle frühe Erzsuche ist essenziell. Daher KEINE künstliche Bremse;
nur die Schild-Prüfung. Ergebnis: Suite −1,9 und ALASKA40k −27 (beide unverändert),
aber keine sinnlosen Geologen mehr auf bereits vermessene Berge.

## Eselzucht + Eselstraßen (Wege-Aufwertung)

Gewünscht: an eine Eselzucht denken; bei aktivem Addon stark frequentierte,
langsame Wege manuell zu Eselstraßen aufwerten. In der Regel 1 Eselzucht, bei viel
Fläche 2.

**Umsetzung:**
- **Eselzucht (`DonkeyBreeder`)** in Bauliste/`desiredCount`/`supplierTypes` (an
  Getreide-Höfe). Menge: **1**, bei großem Reich (mil≥16) **2**.
- **Wege-Aufwertung** in `runRoadOptimize` (nur mit Addon `MANUAL_ROAD_ENLARGEMENT`
  UND vorhandener Eselzucht): verstopfte NORMALE Wegabschnitte (viele wartende
  Waren, `GetNumWaresForRoad≥4`, `RoadType::Normal`) -> `aii.UpgradeRoad` zu
  Eselstraßen. Genau die langsamen, hoch frequentierten Wege.

**Wichtiger Messbefund / Gating:** Eine Eselzucht VERBRAUCHT Getreide. Baut man sie
generell, nimmt sie der Nahrung (Brot/Bier -> Soldaten) das Getreide weg ->
Self-Play KLAR schlechter (ALASKA40k −27 → −53; Suite −1,9 → −3,5). Deshalb:
- Mit Addon `MANUAL_ROAD_ENLARGEMENT` (Spieler WILL die Esel-Strategie): Eselzucht
  bauen (1/2) + Wege aufwerten.
- Ohne Addon: nur bei echtem Getreide-ÜBERSCHUSS (`stock(Grain)≥25`) – tritt in den
  engen Self-Play-Karten nicht ein, daher **kein Regress** (Suite/ALASKA40k
  unverändert). In getreidereichen Realpartien baut sie sich dennoch.
Verifiziert: mit Addon werden 1–2 Eselzuchten gebaut, die Wege-Aufwertung läuft
sauber (kein Absturz).

## Werkzeug (Optimierer)

`harness/optimize_selfplay.py` (reines Python, parallel über alle Kerne) treibt
`Test_aiselfplay` und maximiert `avg_parity` per (μ/μ_I,λ)-ES. Szenarien
(Kampf/Wirtschaft) und Gewichte sind per CLI steuerbar; jederzeit
weiter-/nachoptimierbar (mehr Generationen, mehr Saaten, andere Karten).

## Aktueller Endstand

**Kampf-Suite ~−3,5 UND ALASKA40k ~−22,6** (balancierter, eingebackener Default) –
von Ausgangsstand ~−7 Kampf / −64 Wirtschaft. Reproduzierbar und automatisch
weiter optimierbar.
Verbessert gegenüber dem Ausgangs-Optimum −11,76 um ~4 Punkte (~38 % der Lücke).
Spiel-Binary (`s25client`) baut sauber; Änderungen sind integriert.

## Werkzeuge (in C:\RTTR)

- `eval.sh [saaten…]` – baut + mittelt parity über feste Saaten (robust).
- `iterate.sh` – Einzellauf (feste Saat 12345), zeigt RESULT/SUMMARY.
- Self-Play-Test gibt zusätzlich `boards/stones/allSites` und `MILDBG` aus.
- `RTTR_AI_DEBUG=1` → gated Traces `[placeNear]/[placeAt]/[placeMil]`.
- `RTTR_AI_SEED`, `RTTR_MATCH_MAPS`, `RTTR_MATCH_MAXGF` steuern Lauf/Reichweite.
