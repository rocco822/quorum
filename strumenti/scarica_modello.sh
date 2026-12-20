#!/bin/bash
# Scarica un modello da Hugging Face con aria2 (16 connessioni per file).
# Uso: strumenti/scarica_modello.sh                                  # il modello del progetto, revisione fissata
#      strumenti/scarica_modello.sh REPO [cartella_destinazione]      # un altro (REVISIONE=... per fissarla)
# Riprende da dove si era fermato se lo rilanci.
set -euo pipefail
export PATH=/opt/homebrew/bin:$PATH

if [ $# -eq 0 ]; then   # i pesi usati in training e valutazione (sha256 in data/impronte.sha256)
  set -- mlx-community/Ministral-3-8B-Instruct-2512-bf16
  REVISIONE="${REVISIONE:-0ea321ff23699f708e7e6228b575090422e77a0a}"
fi
REPO="$1"
REVISIONE="${REVISIONE:-main}"
NOME="${REPO#*/}"
DEST="${2:-$HOME/local/modelli/$NOME}"
mkdir -p "$DEST"

LISTA="$DEST/.aria2_lista.txt"
curl -sf "https://huggingface.co/api/models/$REPO/revision/$REVISIONE" \
  | python3 -c 'import json,sys; [print(s["rfilename"]) for s in json.load(sys.stdin)["siblings"] if s["rfilename"] not in ("README.md", ".gitattributes")]' \
  | while read -r f; do
      echo "https://huggingface.co/$REPO/resolve/$REVISIONE/$f"
      echo "  out=$f"
    done > "$LISTA"

echo "Scarico $(grep -c '^https' "$LISTA") file in $DEST"
aria2c --input-file="$LISTA" --dir="$DEST" \
  --max-connection-per-server=16 --split=16 --min-split-size=20M \
  --max-concurrent-downloads=4 --continue=true \
  --file-allocation=none --auto-file-renaming=false --allow-overwrite=false \
  --retry-wait=5 --max-tries=20 \
  --summary-interval=10 --console-log-level=warn
echo "FINITO: $DEST"
