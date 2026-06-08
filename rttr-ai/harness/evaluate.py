#!/usr/bin/env python3
"""Detail-Auswertung von Match-Ergebnissen + Diagnose der verantwortlichen Routinen.

Liest eine JSONL-Datei (eine Match-Zeile je Partie, vom MatchRunner) und erzeugt
einen Markdown-Bericht: aggregierte Kennzahlen (AdvancedAI vs. AIPlayerJH),
Win-Rate und – der eigentliche Hebel – eine Liste von *Befunden*, die jeweils auf
die verantwortliche Routine/Datei/Parameter zeigen. So lässt sich gezielt Code
anpassen statt nur Parameter zu drehen.

Standalone:  python evaluate.py matches.jsonl > report.md
Als Modul:   from evaluate import build_report
"""
import json
import sys
from statistics import mean

# Symptom -> verantwortliche Routine (für die Code-Anpassung)
# Felder: id, test(agg)->bool, severity, titel, routine, datei, hinweis
RULES = [
    dict(id="weak_overall", sev="hoch",
         test=lambda a: a["winrate"] < 0.45,
         titel="Insgesamt unterlegen (Win-Rate < 45%)",
         routine="Strategie/Utility (Schicht 2) + Gewichtung",
         datei="AdvancedAIPlayer.cpp: RunGF/desiredCount",
         hinweis="Schwerpunkt prüfen: zu wenig Expansion oder zu langsame Wirtschaft."),
    dict(id="econ_stall", sev="hoch",
         test=lambda a: a["adv"]["econ"] < 3,
         titel="Wirtschaft kommt nicht in Gang (≈ keine Produktionsgebäude)",
         routine="desiredCount() / buildBuilding() / placeNear()",
         datei="AdvancedAIPlayer.cpp",
         hinweis="Bauplatzsuche/Straßenanbindung scheitert oder Holzkette zu spät. "
                 "Prioritäten und placeAt()-Anbindung prüfen."),
    dict(id="boards_low", sev="mittel",
         test=lambda a: a["adv"]["boards"] <= 1 and a["adv"]["econ"] < 6,
         titel="Bretter-Engpass (Holzkette zu schwach)",
         routine="desiredCount(Woodcutter/Forester/Sawmill)",
         datei="AdvancedAIPlayer.cpp",
         hinweis="Sollzahlen der Holzkette erhöhen oder früher priorisieren."),
    dict(id="tool_deadlock", sev="hoch",
         test=lambda a: a["adv"]["tools"] == 0 and a["adv"]["econ"] < 8,
         titel="Werkzeug-Deadlock (keine Hämmer, Wirtschaft klemmt)",
         routine="desiredCount(Metalworks) + adjustSettings()/ChangeTools",
         datei="AdvancedAIPlayer.cpp",
         hinweis="Schlosserei früher bauen; ChangeTools-Verteilung auf Grundwerkzeuge."),
    dict(id="no_mining", sev="mittel",
         test=lambda a: a["adv"]["iron"] == 0 and a["adv"]["coal"] == 0 and a["adv"]["econ"] >= 4,
         titel="Bergbau startet nicht (kein Eisen/Kohle)",
         routine="runScouting() (Geologen) + Minen-Platzierung",
         datei="AdvancedAIPlayer.cpp",
         hinweis="Geologen häufiger/gezielter schicken; Minen-Scoring prüfen. "
                 "Auf ressourcenloser Testwelt erwartbar – echte Karte nutzen."),
    dict(id="food_starve", sev="mittel",
         test=lambda a: a["adv"]["food"] == 0 and (a["adv"]["iron"] > 0 or a["adv"]["coal"] > 0),
         titel="Minennahrung fehlt (Bergleute hungern)",
         routine="desiredCount(Fishery/Hunter/Bakery) – Deadlock-Schutz",
         datei="AdvancedAIPlayer.cpp",
         hinweis="Nahrungs-Sollzahlen bei Minenbetrieb stärker anheben."),
    dict(id="under_expand", sev="hoch",
         test=lambda a: a["adv"]["mil"] + 0.5 < a["opp"]["mil"],
         titel="Zu wenig Expansion (weniger Militärgebäude als Gegner)",
         routine="runExpansion()/placeMilitary() + Param milSpacing/expandInterval",
         datei="AdvancedAIPlayer.cpp / AIParams.h",
         hinweis="Häufiger/aggressiver expandieren; milSpacing senken, expandInterval kürzen."),
    dict(id="idle_soldiers", sev="mittel",
         test=lambda a: a["adv"]["soldiers"] > 8 and a["adv"]["mil"] <= a["opp"]["mil"],
         titel="Soldaten ungenutzt (viele im Lager, wenig Gebäude besetzt)",
         routine="placeMilitary() + adjustSettings() (Besatzung/Inland)",
         datei="AdvancedAIPlayer.cpp / AIParams.h (mil4..mil7)",
         hinweis="Mehr Militärgebäude bauen; Inland-Besatzung senken, Grenze erhöhen."),
    dict(id="weak_army", sev="mittel",
         test=lambda a: a["adv"]["soldiers"] + 2 < a["opp"]["soldiers"],
         titel="Schwache Armee (weniger Soldaten als Gegner)",
         routine="Rekrutierungskette (Brauerei/Schmiede) + mil0 (Rekrutrate)",
         datei="AdvancedAIPlayer.cpp / AIParams.h",
         hinweis="Bier+Schwert+Schild-Kette priorisieren; mil0 erhöhen."),
    dict(id="defeated", sev="hoch",
         test=lambda a: a["adv"]["defeated_rate"] > 0.3,
         titel="Wird (zu oft) besiegt",
         routine="Verteidigung: adjustSettings() (Besatzung) + placeMilitary() an Grenze",
         datei="AdvancedAIPlayer.cpp / AIParams.h (mil1/mil2/mil7)",
         hinweis="Grenzbesatzung & Verteidigerstärke erhöhen; Front dichter besetzen."),
]


def _avg(matches, who, key):
    return mean(m[who][key] for m in matches) if matches else 0.0


def aggregate(matches):
    n = len(matches)
    wins = sum(1 for m in matches if m["opp"]["defeated"] and not m["adv"]["defeated"])
    losses = sum(1 for m in matches if m["adv"]["defeated"] and not m["opp"]["defeated"])
    keys = ["mil", "econ", "stores", "soldiers", "boards", "stones", "wood",
            "iron", "coal", "tools", "food"]
    agg = {
        "n": n,
        "winrate": wins / n if n else 0.0,
        "lossrate": losses / n if n else 0.0,
        "avg_endgf": mean(m["endgf"] for m in matches) if matches else 0,
        "adv": {k: _avg(matches, "adv", k) for k in keys},
        "opp": {k: _avg(matches, "opp", k) for k in keys},
    }
    agg["adv"]["defeated_rate"] = _avg(matches, "adv", "defeated")
    agg["opp"]["defeated_rate"] = _avg(matches, "opp", "defeated")
    return agg


def diagnose(agg):
    return [r for r in RULES if r["test"](agg)]


def build_report(matches, title="Self-Play-Auswertung"):
    agg = aggregate(matches)
    L = []
    L.append(f"# {title}\n")
    L.append(f"- Partien: **{agg['n']}**  |  Win-Rate: **{agg['winrate']*100:.0f}%**  "
             f"|  Niederlagen: {agg['lossrate']*100:.0f}%  |  Ø Dauer: {agg['avg_endgf']:.0f} GF\n")
    L.append("## Kennzahlen (Ø AdvancedAI vs. AIPlayerJH)\n")
    L.append("| Kennzahl | AdvancedAI | AIPlayerJH |")
    L.append("|----------|-----------:|-----------:|")
    for k, label in [("mil", "Militärgebäude"), ("econ", "Wirtschaftsgebäude"),
                     ("stores", "Lager"), ("soldiers", "Soldaten"),
                     ("boards", "Bretter"), ("stones", "Steine"), ("wood", "Holz"),
                     ("iron", "Eisen"), ("coal", "Kohle"), ("tools", "Werkzeuge(Hammer)"),
                     ("food", "Nahrung")]:
        L.append(f"| {label} | {agg['adv'][k]:.1f} | {agg['opp'][k]:.1f} |")
    L.append("")

    findings = diagnose(agg)
    L.append("## Befunde & verantwortliche Routinen\n")
    if not findings:
        L.append("_Keine auffälligen Schwächen erkannt – Parameter-Feintuning fortsetzen._\n")
    else:
        L.append("| Schwere | Befund | Routine / Datei | Hinweis |")
        L.append("|---------|--------|-----------------|---------|")
        for f in findings:
            L.append(f"| {f['sev']} | {f['titel']} | `{f['routine']}` ({f['datei']}) | {f['hinweis']} |")
        L.append("")
        top = sorted(findings, key=lambda f: 0 if f["sev"] == "hoch" else 1)[0]
        L.append(f"**Empfohlene nächste Code-Anpassung:** {top['titel']} → "
                 f"`{top['routine']}` in {top['datei']}.\n")
    return "\n".join(L)


def main():
    if len(sys.argv) < 2:
        sys.exit("Aufruf: python evaluate.py matches.jsonl [Titel]")
    matches = []
    with open(sys.argv[1], encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line.startswith("{"):
                matches.append(json.loads(line))
    title = sys.argv[2] if len(sys.argv) > 2 else "Self-Play-Auswertung"
    print(build_report(matches, title))


if __name__ == "__main__":
    main()
