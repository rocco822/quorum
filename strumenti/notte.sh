#!/usr/bin/env bash
# Porta avanti la pipeline da sola mentre dormi: dataset, poi training.
#
#   caffeinate -i bash strumenti/notte.sh
#
# 0. avvia la sorveglianza (strumenti/sorveglia.sh) in background
# 1. aspetta che finiscano `genera_dataset.py base` e `riformula` già in esecuzione
# 2. rilancia `base` (completa eventuali template rimasti a metà, es. dopo un blocco del firewall)
# 3. toglie le 70 domande vecchie di T16 (con copia di sicurezza) e le rigenera
# 4. riformula tutto quello che manca (API: ~1-2 €, limite di sicurezza 12 €)
# 5. costruisce i file per mlx-lm e i test
# 6. training LoRA dell'8B (configs/lora_8b.yaml: ~1 epoca, 3.250 passi, ~9,5 ore) → adapters/lora_8b
# Le baseline NON sono qui: si lanciano a mano quando si decide.
#
# Se un passo fallisce, si ferma lì: gli altri passi non partono su dati sbagliati.
# Log: logs/notte-<data>.log (tail -f logs/notte-*.log) e logs/sorveglianza.log
set -uo pipefail
export PYTHONUNBUFFERED=1   # output subito nel log
cd "$(dirname "$0")/.."
PY=.venv/bin/python
LOG="logs/notte-$(date +%Y%m%d-%H%M).log"
mkdir -p logs

bash strumenti/sorveglia.sh "$LOG" &
SORVEGLIA=$!
trap 'kill $SORVEGLIA 2>/dev/null' EXIT

passo() {  # passo "descrizione" comando...
  local nome="$1"; shift
  echo -e "\n===== $(date '+%H:%M:%S')  $nome =====" | tee -a "$LOG"
  if ! "$@" 2>&1 | sed -u 's/\x1b\[[0-9;]*m//g' | tee -a "$LOG"; then
    echo "===== $(date '+%H:%M:%S')  FALLITO: $nome — mi fermo qui =====" | tee -a "$LOG"
    exit 1
  fi
}

echo "Log: $LOG   (sorveglianza: logs/sorveglianza.log)"
echo "===== $(date '+%H:%M:%S')  attendo la fine di genera_dataset.py (base e riformula) =====" | tee -a "$LOG"
while pgrep -f "genera_dataset.py (base|riformula)" > /dev/null; do sleep 60; done

passo "completo la fase base (riprende se qualcosa è rimasto a metà)" $PY scripts/genera_dataset.py base
passo "tolgo le domande vecchie di T16" $PY strumenti/rimuovi_template.py T16 --davvero
passo "rigenero T16" $PY scripts/genera_dataset.py base --template T16
passo "riformulo tutto quello che manca" $PY scripts/genera_dataset.py riformula
passo "secondo giro per i blocchi falliti" $PY scripts/genera_dataset.py riformula
passo "stato finale del dataset" $PY scripts/genera_dataset.py stato
passo "costruisco train, valid e test" $PY scripts/costruisci_dataset.py
passo "training LoRA 8B (1 epoca, 3.250 passi)" $PY scripts/addestra.py --config configs/lora_8b.yaml

echo -e "\n===== $(date '+%H:%M:%S')  TUTTO FATTO =====" | tee -a "$LOG"
