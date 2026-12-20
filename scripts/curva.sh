#!/usr/bin/env bash
# Curva di apprendimento: accuratezza in esecuzione dei checkpoint sulla VALIDAZIONE (173 domande).
# Serve a scegliere il checkpoint senza guardare il test.
#
#   caffeinate -i bash scripts/curva.sh                  # checkpoint di default
#   caffeinate -i bash scripts/curva.sh 500 3250         # solo questi
#
# Aspetta la fine del training (mai due 8B in memoria insieme). ~35 min a checkpoint.
# Ogni valutazione è riprendibile: se lo interrompi, rilancialo e riparte da dove era.
set -uo pipefail
cd "$(dirname "$0")/.."
PASSI=("$@")
[ $# -eq 0 ] && PASSI=(3250 250 500 1000 2000)
while pgrep -f "addestra.py" > /dev/null; do echo "$(date '+%H:%M') training ancora in corso, aspetto…"; sleep 120; done
for p in "${PASSI[@]}"; do
  echo -e "\n===== $(date '+%H:%M')  checkpoint $p ====="
  .venv/bin/python scripts/valuta_modello.py --nome "lora_8b_ck${p}_valid" \
      --adapter adapters/lora_8b --checkpoint "$p" --livelli valid_esecuzione || exit 1
done
.venv/bin/python scripts/grafici.py   # docs/grafici/curva_apprendimento.png
