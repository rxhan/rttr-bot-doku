#!/usr/bin/env bash
# Startet die Self-Play-Optimierung (Linux/macOS).
#
# Beispiel:
#   ./run_selfplay.sh /pfad/zu/ai_match_runner 40 25000 5
#   (Args: Runner [Gens] [MaxGF] [ReportEvery])
#
# Voraussetzung: MatchRunner ist im s25client-Baum gebaut (siehe README.md /
# TUNING_LOOP.md) und Python 3 ist verfuegbar.
set -euo pipefail

RUNNER="${1:?Pfad zum MatchRunner angeben}"
GENS="${2:-40}"
MAXGF="${3:-25000}"
REPORT_EVERY="${4:-5}"
HERE="$(cd "$(dirname "$0")" && pwd)"
REPORTS_DIR="reports"

[ -x "$RUNNER" ] || { echo "MatchRunner nicht gefunden/ausfuehrbar: $RUNNER" >&2; exit 1; }
mkdir -p "$REPORTS_DIR"

echo "Starte Optimierung: gens=$GENS, maxgf=$MAXGF, report-every=$REPORT_EVERY"
python3 "$HERE/optimize.py" --runner "$RUNNER" --gens "$GENS" --maxgf "$MAXGF" \
    --report-every "$REPORT_EVERY" --out best.aiparams --reports-dir "$REPORTS_DIR"

echo
echo "Fertig."
echo "  Beste Parameter : best.aiparams"
echo "  Berichte        : $REPORTS_DIR/report_genXXX.md"
echo "  Verlauf (CSV)   : $REPORTS_DIR/generations.csv"
echo
echo "Naechster Schritt: den juengsten Bericht an Claude geben -> Routinen anpassen."
