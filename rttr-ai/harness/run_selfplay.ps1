# Startet die Self-Play-Optimierung (Windows / PowerShell).
#
# Beispiel:
#   .\run_selfplay.ps1 -Runner C:\rttr\build\ai_match_runner.exe -Gens 40 -ReportEvery 5
#
# Voraussetzung: MatchRunner ist im s25client-Baum gebaut (siehe README.md /
# TUNING_LOOP.md) und Python 3 ist verfügbar.
param(
    [Parameter(Mandatory = $true)][string]$Runner,
    [int]$Gens = 40,
    [int]$MaxGF = 25000,
    [int]$ReportEvery = 5,
    [string]$Out = "best.aiparams",
    [string]$ReportsDir = "reports"
)
$ErrorActionPreference = "Stop"
$here = Split-Path -Parent $MyInvocation.MyCommand.Path

if (-not (Test-Path $Runner)) { throw "MatchRunner nicht gefunden: $Runner" }
New-Item -ItemType Directory -Force -Path $ReportsDir | Out-Null

Write-Host "Starte Optimierung: gens=$Gens, maxgf=$MaxGF, report-every=$ReportEvery"
python "$here\optimize.py" --runner $Runner --gens $Gens --maxgf $MaxGF `
    --report-every $ReportEvery --out $Out --reports-dir $ReportsDir

Write-Host ""
Write-Host "Fertig."
Write-Host "  Beste Parameter : $Out"
Write-Host "  Berichte        : $ReportsDir\report_genXXX.md"
Write-Host "  Verlauf (CSV)   : $ReportsDir\generations.csv"
Write-Host ""
Write-Host "Naechster Schritt: den juengsten Bericht an Claude geben -> Routinen anpassen."
