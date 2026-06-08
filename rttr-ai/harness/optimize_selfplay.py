#!/usr/bin/env python3
"""Automatische Self-Play-Parameteroptimierung des AdvancedAIPlayer.

Treibt den REPRODUZIERBAREN Headless-Self-Play (Test_aiselfplay) und maximiert
die mittlere `avg_parity` (= Qualität(AdvancedAI) - Qualität(bester Gegner)) über
mehrere Saaten und Karten. Reines Python, keine externen Pakete.

Funktionsweise:
  - Genotyp im normierten Raum [0,1]^n; (mu/mu_I, lambda)-Evolutionsstrategie mit
    selbst-adaptiver Schrittweite (klassische ES, robust gegen Rauschen).
  - Eine Auswertung = Test_aiselfplay je Saat (parallel über alle CPU-Kerne),
    Fitness = Mittel der avg_parity über die Saaten.
  - Bester Satz wird laufend nach --out geschrieben (RTTR_AI_PARAMS-Format),
    Verlauf nach reports/selfplay_opt.csv, Zustand nach state.json (resumebar).

Aufruf (aus MSYS-UCRT64-Shell, damit DLL-Pfad stimmt):
  python optimize_selfplay.py --gens 40 --seeds 11 22 33 44 --jobs 16
"""
import argparse
import json
import math
import os
import random
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

# ---------------------------------------------------------------------------
# Zu optimierende Parameter: (Name, min, max). Alle ganzzahlig. Nur Knöpfe, die
# AIParams.h tatsächlich verwendet (mil4..7 sind aktuell im Code fest = Inland-
# Auslagerung und daher hier bewusst NICHT enthalten).
# ---------------------------------------------------------------------------
PARAM_SPEC = [
    ("econInterval", 40, 160),
    ("expandInterval", 70, 360),
    ("militaryInterval", 200, 900),
    ("scoutInterval", 200, 700),
    ("settingsInterval", 600, 1600),
    ("roadOptInterval", 400, 1200),
    ("expandPerTick", 1, 4),    # Militärbauten je Expansions-Takt
    ("milSpacing", 3, 8),
    ("attackMinSoldiers", 3, 12),
    ("attackFractionPct", 25, 80),
    ("placeResourceWeight", 4, 20),
    ("placeDistanceBase", 100, 400),
    ("mil0", 4, 10),  # Rekrutierung
    ("mil1", 2, 5),   # Verteidigerstärke
    ("mil2", 2, 5),   # aktive Verteidiger
    ("mil3", 3, 8),   # Angriffsstärke
    ("mil4", 2, 6),   # Besatzung Inland (klein halten = Auslagerung an Front)
    ("mil5", 3, 8),   # Besatzung Mitteldistanz
    ("mil6", 4, 8),   # Besatzung Hafen
    ("mil7", 6, 8),   # Besatzung Grenze/Front (stark halten)
]
N = len(PARAM_SPEC)

# Defaults aus AIParams.h (= aktueller, kampf-optimierter Stand) als Startpunkt.
DEFAULTS = {
    "econInterval": 40, "expandInterval": 80, "militaryInterval": 496,
    "scoutInterval": 584, "settingsInterval": 1437, "roadOptInterval": 615,
    "expandPerTick": 3, "milSpacing": 3, "attackMinSoldiers": 5, "attackFractionPct": 30,
    "placeResourceWeight": 20, "placeDistanceBase": 234,
    "mil0": 8, "mil1": 4, "mil2": 5, "mil3": 8,
    "mil4": 4, "mil5": 6, "mil6": 8, "mil7": 8,
}

SUMMARY_RE = re.compile(r'avg_parity"\s*:\s*([-0-9.]+)')


def denorm(x):
    """Normierten Vektor [0,1]^n -> ganzzahliges Parameter-Dict."""
    out = {}
    for i, (name, lo, hi) in enumerate(PARAM_SPEC):
        v = lo + max(0.0, min(1.0, x[i])) * (hi - lo)
        out[name] = int(round(v))
    return out


def norm_of_defaults():
    x = []
    for name, lo, hi in PARAM_SPEC:
        x.append((DEFAULTS[name] - lo) / (hi - lo) if hi > lo else 0.0)
    return x


def write_params(params, path):
    with open(path, "w") as f:
        for k, v in params.items():
            f.write(f"{k}={v}\n")


def run_one(binary, build_dir, params_path, seed, maps, maxgf, timeout):
    """Eine Test_aiselfplay-Partie-Suite je Saat -> avg_parity (float) oder None."""
    env = dict(os.environ)
    # UCRT64-DLLs (libsamplerate etc.) sicher auffindbar machen.
    ucrt = r"C:\msys64\ucrt64\bin"
    if ucrt.lower() not in env.get("PATH", "").lower():
        env["PATH"] = ucrt + os.pathsep + env.get("PATH", "")
    env["RTTR_AI_PARAMS"] = params_path
    env["RTTR_AI_SEED"] = str(seed)
    if maps:
        env["RTTR_MATCH_MAPS"] = maps
    if maxgf:
        env["RTTR_MATCH_MAXGF"] = str(maxgf)
    try:
        p = subprocess.run([binary, "--log_level=test_suite"], cwd=build_dir,
                           env=env, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return None
    m = None
    for line in p.stdout.splitlines():
        if line.startswith("SUMMARY"):
            mm = SUMMARY_RE.search(line)
            if mm:
                m = float(mm.group(1))
    return m


class Evaluator:
    def __init__(self, args):
        self.args = args
        # ABSOLUT! Der Subprozess läuft mit cwd=build_dir; ein relativer
        # RTTR_AI_PARAMS-Pfad würde dort nicht gefunden -> stilles Fallback auf
        # die Defaults (alle Kandidaten = Baseline).
        self.tmpdir = os.path.abspath(os.path.join(args.reports_dir, "cand"))
        os.makedirs(self.tmpdir, exist_ok=True)
        self.cache = {}  # key -> fitness (gleiche Parameter nicht doppelt rechnen)
        self.nruns = 0

    def fitness(self, x, scenarios, pool, tag):
        """scenarios: Liste von dicts {maps, maxgf, seeds, weight}.
        Fitness = gewichtetes Mittel der Szenario-Mittel (parity)."""
        params = denorm(x)
        skey = tuple((sc["maps"], sc["maxgf"], tuple(sc["seeds"]), sc["weight"]) for sc in scenarios)
        key = (tuple(sorted(params.items())), skey)
        if key in self.cache:
            return self.cache[key], params
        ppath = os.path.join(self.tmpdir, f"{tag}.aiparams")
        write_params(params, ppath)
        # Alle (Szenario, Saat)-Läufe gemeinsam einplanen (max. Parallelität).
        jobs = []
        for si, sc in enumerate(scenarios):
            for s in sc["seeds"]:
                fut = pool.submit(run_one, self.args.binary, self.args.build_dir, ppath,
                                  s, sc["maps"], sc["maxgf"], self.args.timeout)
                jobs.append((si, fut))
        per_sc = [[] for _ in scenarios]
        for si, fut in jobs:
            v = fut.result()
            self.nruns += 1
            if v is not None:
                per_sc[si].append(v)
        num, den = 0.0, 0.0
        for sc, vals in zip(scenarios, per_sc):
            if vals:
                num += sc["weight"] * (sum(vals) / len(vals))
                den += sc["weight"]
        fit = num / den if den > 0 else -1e9
        self.cache[key] = fit
        return fit, params


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--binary", default="C:/RTTR/s25client/build/Test_aiselfplay.exe")
    ap.add_argument("--build-dir", default="C:/RTTR/s25client/build")
    ap.add_argument("--gens", type=int, default=30)
    ap.add_argument("--mu", type=int, default=4)
    ap.add_argument("--lam", type=int, default=12)
    ap.add_argument("--seeds", type=int, nargs="+", default=[11, 22, 33, 44])
    ap.add_argument("--val-seeds", type=int, nargs="+", default=[55, 66, 77, 88])
    ap.add_argument("--maps", default="")        # leer = Standard-Suite des Tests (Kampf)
    ap.add_argument("--maxgf", type=int, default=0)  # 0 = Default des Tests
    ap.add_argument("--combat-weight", type=float, default=1.0)
    # Wirtschafts-Szenario (langes Spiel). Gewicht 0 -> reines Kampf-Tuning.
    ap.add_argument("--econ-maps", default="data/RTTR/MAPS/OTHER/ALASKA.SWD")
    ap.add_argument("--econ-maxgf", type=int, default=40000)
    ap.add_argument("--econ-seeds", type=int, nargs="+", default=[11, 33])
    ap.add_argument("--econ-val-seeds", type=int, nargs="+", default=[22, 44])
    ap.add_argument("--econ-weight", type=float, default=1.0)
    ap.add_argument("--jobs", type=int, default=os.cpu_count() or 8)
    ap.add_argument("--timeout", type=int, default=120)
    ap.add_argument("--sigma0", type=float, default=0.22)
    ap.add_argument("--out", default="best.aiparams")
    ap.add_argument("--reports-dir", default="reports")
    ap.add_argument("--seed", type=int, default=1)  # RNG des Optimierers
    args = ap.parse_args()

    random.seed(args.seed)
    os.makedirs(args.reports_dir, exist_ok=True)
    csv_path = os.path.join(args.reports_dir, "selfplay_opt.csv")
    state_path = os.path.join(args.reports_dir, "state.json")
    ev = Evaluator(args)
    tau = 1.0 / math.sqrt(2 * N)

    # Szenarien: Kampf (kurze Standard-Suite) + Wirtschaft (lange Karte). Bei der
    # Suche je weniger Saaten (schnell), beim Champion-Check mehr (Rauschfilter).
    def scen(combat_seeds, econ_seeds):
        s = [dict(maps=args.maps, maxgf=args.maxgf, seeds=list(combat_seeds), weight=args.combat_weight)]
        if args.econ_weight > 0 and econ_seeds:
            s.append(dict(maps=args.econ_maps, maxgf=args.econ_maxgf, seeds=list(econ_seeds), weight=args.econ_weight))
        return s
    search_sc = scen(args.seeds, args.econ_seeds)
    val_sc = scen(list(args.seeds) + list(args.val_seeds), list(args.econ_seeds) + list(args.econ_val_seeds))

    pool = ThreadPoolExecutor(max_workers=args.jobs)

    # --- Baseline (Defaults) als Referenz und Startpunkt ---
    x0 = norm_of_defaults()
    base_fit, _ = ev.fitness(x0, search_sc, pool, "baseline")
    print(f"Baseline (Defaults) fitness={base_fit:.3f} "
          f"(Kampf-Saaten {args.seeds}, Econ {args.econ_maps.split('/')[-1]}@{args.econ_maxgf} {args.econ_seeds})", flush=True)

    # Eltern initialisieren: Default + leichtes Rauschen.
    parents = []
    for _ in range(args.mu):
        x = [min(1.0, max(0.0, x0[i] + random.gauss(0, 0.08))) for i in range(N)]
        parents.append((x, args.sigma0))
    parents[0] = (x0[:], args.sigma0)  # ein Elter exakt = Default

    best_x, best_fit = x0[:], base_fit
    write_params(denorm(best_x), args.out)

    with open(csv_path, "w") as cf:
        cf.write("gen,best_fit,gen_best,gen_mean,sigma,nruns,secs\n")

    t_start = time.time()
    for gen in range(1, args.gens + 1):
        # Globale Zwischenrekombination (Schwerpunkt der Eltern).
        xm = [sum(p[0][i] for p in parents) / len(parents) for i in range(N)]
        sm = sum(p[1] for p in parents) / len(parents)

        offspring = []
        for k in range(args.lam):
            sig = sm * math.exp(tau * random.gauss(0, 1))
            sig = max(0.02, min(0.5, sig))
            x = [min(1.0, max(0.0, xm[i] + sig * random.gauss(0, 1))) for i in range(N)]
            offspring.append((x, sig))

        scored = []
        for k, (x, sig) in enumerate(offspring):
            fit, _ = ev.fitness(x, search_sc, pool, f"g{gen}_c{k}")
            scored.append((fit, x, sig))
        scored.sort(key=lambda t: t[0], reverse=True)
        parents = [(x, sig) for (_, x, sig) in scored[:args.mu]]

        gen_best = scored[0][0]
        gen_mean = sum(s[0] for s in scored) / len(scored)
        cur_sigma = sum(p[1] for p in parents) / len(parents)

        # Neuen Champion robust prüfen (Re-Eval mit Such- + Val-Saaten gegen Rauschen).
        if gen_best > best_fit:
            cand_x = scored[0][1]
            reval, _ = ev.fitness(cand_x, val_sc, pool, f"g{gen}_champ")
            base_re, _ = ev.fitness(best_x, val_sc, pool, "champ_prev")
            if reval > base_re:
                best_x, best_fit = cand_x[:], reval
                write_params(denorm(best_x), args.out)
                print(f"  >> neuer Bester: fitness={best_fit:.3f} (Kampf+Econ, breite Saaten) -> {args.out}", flush=True)

        secs = time.time() - t_start
        print(f"gen {gen:3d}/{args.gens}  gen_best={gen_best:+.3f}  gen_mean={gen_mean:+.3f}  "
              f"best={best_fit:+.3f}  sigma={cur_sigma:.3f}  runs={ev.nruns}  {secs:.0f}s", flush=True)
        with open(csv_path, "a") as cf:
            cf.write(f"{gen},{best_fit:.4f},{gen_best:.4f},{gen_mean:.4f},{cur_sigma:.4f},{ev.nruns},{secs:.0f}\n")
        with open(state_path, "w") as sf:
            json.dump({"gen": gen, "best_fit": best_fit, "best_params": denorm(best_x),
                       "baseline": base_fit}, sf, indent=2)

    pool.shutdown()
    print("\n==== FERTIG ====")
    print(f"Baseline parity = {base_fit:+.3f}")
    print(f"Bester   parity = {best_fit:+.3f}   (Verbesserung {best_fit - base_fit:+.3f})")
    print(f"Beste Parameter -> {args.out}")
    print(json.dumps(denorm(best_x), indent=2))


if __name__ == "__main__":
    main()
