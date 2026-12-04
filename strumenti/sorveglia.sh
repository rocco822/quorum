#!/usr/bin/env bash
# Sorveglianza: ogni 5 minuti scrive una riga di stato in logs/sorveglianza.log.
# Se qualcosa non va scrive una riga "ALLARME" e manda una notifica sul Mac.
# Parte da sola con notte.sh; si può lanciare anche a mano:  bash strumenti/sorveglia.sh [log di notte.sh]
#
# Allarmi:
#  - memoria libera < 15% o swap cresciuto di oltre 2 GB (rischio "insufficient memory")
#  - spazio libero su disco < 20 GB
#  - nessun progresso da 30 minuti (né dataset, né log, né checkpoint) mentre un processo lavora
#  - nessun processo della pipeline attivo, ma notte.sh non ha scritto "TUTTO FATTO"
#  - una riga FALLITO / Error / Traceback nel log di notte.sh
cd "$(dirname "$0")/.."
NOTTE_LOG="${1:-$(ls -t logs/notte-*.log 2>/dev/null | head -1)}"
OUT=logs/sorveglianza.log
GRUPPO_PROGRESSO=(data/dataset/base.jsonl data/dataset/riformulazioni.jsonl adapters/lora_8b "$NOTTE_LOG")
ultimo_allarme=""
SWAP_INIZIALE=$(sysctl -n vm.swapusage | sed -E 's/.*used = ([0-9.]+)M.*/\1/' | cut -d. -f1)

allarme() {
  echo "$(date '+%d/%m %H:%M')  ALLARME: $1" >> "$OUT"
  if [ "$1" != "$ultimo_allarme" ]; then   # una notifica sola per lo stesso problema
    osascript -e "display notification \"$1\" with title \"quorum\" sound name \"Basso\"" 2>/dev/null
    ultimo_allarme="$1"
  fi
}

while true; do
  ora=$(date '+%d/%m %H:%M')
  processi=""
  for p in "genera_dataset.py base" "genera_dataset.py riformula" addestra.py valuta_modello.py costruisci_dataset.py rimuovi_template.py; do
    pgrep -f "$p" > /dev/null && processi+="$p, "
  done
  processi=${processi%, }
  n_base=$(wc -l < data/dataset/base.jsonl 2>/dev/null | tr -d ' ')
  n_rif=$(wc -l < data/dataset/riformulazioni.jsonl 2>/dev/null | tr -d ' ')
  swap_mb=$(sysctl -n vm.swapusage | sed -E 's/.*used = ([0-9.]+)M.*/\1/' | cut -d. -f1)
  libero=$(memory_pressure 2>/dev/null | awk -F': ' '/free percentage/ {print $2}')
  disco_gb=$(df -g . | awk 'NR==2 {print $4}')
  training=""
  if [ -n "$NOTTE_LOG" ] && [ -f "$NOTTE_LOG" ]; then
    # ultima riga della tabella di mlx-lm: "  iter   train_loss  tok/s  tokens"
    training=$(tail -c 20000 "$NOTTE_LOG" | tr '\r' '\n' | grep -E '^ +[0-9]+ +(val )?[0-9.]+' | tail -1 | tr -s ' ')
    [ -n "$training" ] && training="| training:$training"
  fi
  echo "$ora  processi: ${processi:-nessuno} | base $n_base, riformulate $n_rif | swap ${swap_mb} MB, memoria libera $libero, disco ${disco_gb} GB $training" >> "$OUT"

  libero_n=${libero%\%}
  [ "${libero_n:-100}" -lt 15 ] && allarme "memoria libera solo al $libero: rischio insufficient memory"
  [ $(( ${swap_mb:-0} - SWAP_INIZIALE )) -gt 2048 ] && allarme "lo swap è cresciuto di $(( ${swap_mb:-0} - SWAP_INIZIALE )) MB: memoria al limite"
  [ "${disco_gb:-999}" -lt 20 ] && allarme "solo ${disco_gb} GB liberi su disco"
  if [ -n "$NOTTE_LOG" ] && [ -f "$NOTTE_LOG" ] && grep -qE "FALLITO|Traceback|RuntimeError" "$NOTTE_LOG"; then
    allarme "errore nel log di notte.sh: $(grep -E 'FALLITO|RuntimeError' "$NOTTE_LOG" | tail -1 | cut -c1-120)"
  fi
  if [ -n "$processi" ]; then
    recente=$(find "${GRUPPO_PROGRESSO[@]}" -mmin -30 2>/dev/null | head -1)
    [ -z "$recente" ] && allarme "nessun progresso da 30 minuti (processi: $processi)"
  elif [ -n "$NOTTE_LOG" ] && ! grep -q "TUTTO FATTO" "$NOTTE_LOG" 2>/dev/null && ! pgrep -f "strumenti/notte.sh" > /dev/null; then
    allarme "nessun processo attivo e notte.sh non è finito"
  fi
  sleep 300
done
