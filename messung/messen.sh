#!/bin/bash
# messen.sh bauen COMMIT            baut "basis" (COMMIT + basis.patch) und "neu" (zusätzlich neu.patch)
# messen.sh spielen NAME "SAATEN" "KARTEN" STARTWAREN PARALLEL
# messen.sh auswerten NAME          vergleicht basis mit neu
# Alles liegt unter $HOME/mess-rr2w1v
set -eu
kit=$(cd "$(dirname "$0")" && pwd)
root=$HOME/mess-rr2w1v
mkdir -p "$root"
case "$1" in
bauen)
    cd "$root"
    [ -d src ] || git clone -q --recursive https://github.com/rxhan/s25client.git src
    cd src
    git fetch -q origin "$2" && git checkout -q -f "$2" && git submodule update -q --init --recursive
    for v in basis neu; do
        git checkout -q -f -- libs
        git apply "$kit/basis.patch"
        [ $v = basis ] || git apply "$kit/neu.patch"
        cmake -S . -B build -G Ninja -DCMAKE_BUILD_TYPE=Release -DRTTR_ENABLE_WERROR=OFF -DRTTR_BUILD_UPDATER=OFF > "$root/cmake.log" 2>&1
        nice cmake --build build --target ai-battle > "$root/build-$v.log" 2>&1
        cp build/bin/ai-battle "build/bin/ab-$v"
        echo "gebaut: $v"
    done
    mkdir -p build/share/s25rttr "$root/karten"
    [ -e build/share/s25rttr/RTTR ] || ln -s "$root/src/data/RTTR" build/share/s25rttr/RTTR
    tar xzf "$kit/karten-see.tar.gz" -C "$root/karten"
    ;;
spielen)
    name=$2 waren=$5
    mkdir -p "$root/erg/$name/basis" "$root/erg/$name/neu"
    cd "$root/src/build"
    for s in $3; do for t in $4; do for k in abstimmung kontrolle; do for p in 1 2; do for v in basis neu; do
        ais="--ai advai --ai aijh"; [ $p = 2 ] && ais="--ai aijh --ai advai"
        n="$root/erg/$name/$v/$k-$t-p$p-s$s"
        [ -s "$n.json" ] || echo "nice bin/ab-$v -q -m $root/karten/$k/$t.swd $ais --sea_attack --start_wares $waren --random_init $s --random_ai_init $s --maxGF 288000 --result $n.json > $n.log 2>&1"
    done; done; done; done; done | xargs -P "$6" -d '\n' -I{} sh -c "{}"
    ;;
auswerten)
    python3 - "$root/erg/$2" <<'P'
import glob, json, os, sys
def load(d):
    r = {}
    for f in glob.glob(d + "/*.json"):
        g = json.load(open(f)); me = 0 if "-p1-" in f else 1
        w = "offen" if g["winner"] < 0 else ("sieg" if g["winner"] == me else "niederlage")
        r[os.path.basename(f)[:-5]] = (w, g["end_gf"] // 1200)
    return r
a, b = load(sys.argv[1] + "/basis"), load(sys.argv[1] + "/neu")
both = sorted(set(a) & set(b)); maps = {}
for k in both:
    maps.setdefault("-".join(k.split("-")[:3]), []).append(k)
    print(k, a[k][0], a[k][1], b[k][0], b[k][1])
for m, ks in list(maps.items()) + [("gesamt", both)]:
    c = lambda r, w: sum(r[k][0] == w for k in ks); t = lambda r: sum(r[k][1] for k in ks) / len(ks)
    print(f"SUMME {m}: n={len(ks)} siege {c(a,'sieg')} -> {c(b,'sieg')}, niederlagen {c(a,'niederlage')} -> {c(b,'niederlage')}, minuten {t(a):.0f} -> {t(b):.0f}")
P
    ;;
esac
