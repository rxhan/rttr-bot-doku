#!/bin/bash
# Robuste Bewertung: baut den Self-Play-Test, laeuft ihn ueber MEHRERE feste
# KI-Saaten (reproduzierbar) und mittelt die avg_parity. So wird das Rauschen
# der (zufaelligen) Gegner-KI herausgemittelt.
#   Aufruf:  bash eval.sh [seed1 seed2 ...]   (Default: 5 Saaten)
export MSYSTEM=UCRT64
source /etc/profile
cd /c/RTTR/s25client || exit 1
cmake --build build -j --target Test_aiselfplay > /c/RTTR/testbuild.log 2>&1
if [ $? -ne 0 ]; then echo "BUILD FAILED"; grep -m5 ' error:' /c/RTTR/testbuild.log; exit 1; fi
cd build

SEEDS=("$@")
if [ ${#SEEDS[@]} -eq 0 ]; then SEEDS=(11 22 33 44 55); fi

vals=()
for s in "${SEEDS[@]}"; do
    v=$(RTTR_AI_SEED=$s timeout 3000 ./Test_aiselfplay.exe --log_level=test_suite 2>/dev/null \
        | grep "^SUMMARY" | sed -E 's/.*avg_parity":([-0-9.]+).*/\1/')
    echo "seed=$s parity=$v"
    vals+=("$v")
done
printf '%s\n' "${vals[@]}" | awk '{s+=$1; n++} END{if(n>0) printf "MEAN_PARITY=%.3f  (over %d seeds)\n", s/n, n}'
