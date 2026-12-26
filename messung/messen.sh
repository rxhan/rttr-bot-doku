#!/bin/bash
# messen.sh bauen COMMIT "FASSUNGEN"   baut je Fassung COMMIT + FASSUNG.patch, "master" ohne Patch
# messen.sh spielen NAME "FASSUNGEN" "SAATEN" "KARTEN" STARTWAREN PARALLEL
# messen.sh echt NAME "FASSUNGEN" "SAATEN" PARALLEL ["KARTEN"]   spielt die genannten mitgelieferten Karten auf beiden
#                                      Plätzen, sonst die 16 Seekarten
# messen.sh auswerten NAME A B         vergleicht zwei Fassungen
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
    for v in $3; do
        git checkout -q -f -- libs tests
        git clean -fdq -- libs tests # neue Dateien der vorigen Fassung
        [ $v = master ] || git apply "$kit/$v.patch"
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
    name=$2 waren=$6
    for v in $3; do mkdir -p "$root/erg/$name/$v"; done
    cd "$root/src/build"
    for s in $4; do for t in $5; do for k in abstimmung kontrolle; do for p in 1 2; do for v in $3; do
        ais="--ai advai --ai aijh"; [ $p = 2 ] && ais="--ai aijh --ai advai"
        n="$root/erg/$name/$v/$k-$t-p$p-s$s"
        [ -s "$n.json" ] || echo "nice bin/ab-$v -q -m $root/karten/$k/$t.swd $ais --sea_attack --start_wares $waren --random_init $s --random_ai_init $s --maxGF 288000 --result $n.json > $n.log 2>&1"
    done; done; done; done; done | xargs -P "$7" -d '\n' -I{} sh -c "{}"
    ;;
echt)
    name=$2
    mkdir -p "$root/karten/echt"
    maps=${6:-DatAsync FalkLand Insulaner LANDUNG2 Landung Mapception MudPuddles4 Rtribes TrockeneMitte Watawais anywayz coofde dv016rmp islandbyisland midorfeed tupai}
    for m in $maps; do
        f=$(find "$root/src/data/RTTR/MAPS" -name "$m.swd" -o -name "$m.wld" | head -1)
        cp "$f" "$root/karten/echt/$m.swd"
    done
    for v in $3; do mkdir -p "$root/erg/$name/$v"; done
    cd "$root/src/build"
    for s in $4; do for m in $maps; do f=$root/karten/echt/$m.swd; for p in 1 2; do for v in $3; do
        ais="--ai advai --ai aijh"; [ $p = 2 ] && ais="--ai aijh --ai advai"
        n="$root/erg/$name/$v/real-$(basename "$f" .swd)-p$p-s$s"
        [ -s "$n.json" ] || echo "nice bin/ab-$v -q -m $f $ais --sea_attack --start_wares normal --random_init $s --random_ai_init $s --maxGF 288000 --result $n.json > $n.log 2>&1"
    done; done; done; done | xargs -P "$5" -d '\n' -I{} sh -c "{}"
    ;;
auswerten)
    python3 - "$root/erg/$2" "$3" "$4" <<'P'
import glob, json, os, sys
def load(d):
    r = {}
    for f in glob.glob(d + "/*.json"):
        g = json.load(open(f)); me = 0 if "-p1-" in f else 1
        w = "offen" if g["winner"] < 0 else ("sieg" if g["winner"] == me else "niederlage")
        r[os.path.basename(f)[:-5]] = (w, g["end_gf"] // 1200)
    return r
a, b = load(sys.argv[1] + "/" + sys.argv[2]), load(sys.argv[1] + "/" + sys.argv[3])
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
