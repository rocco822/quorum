"""Training LoRA: è `mlx_lm.lora`, ma con il tokenizer di Ministral caricato correttamente.

    python scripts/addestra.py --config configs/lora_8b.yaml
    python scripts/addestra.py --config configs/lora_8b.yaml --iters 30 --adapter-path adapters/prova

Accetta tutte le opzioni di mlx_lm.lora. Unica differenza: carica il tokenizer con
fix_mistral_regex=True, come fa la valutazione (scripts/valuta_modello.py). Senza,
training e valutazione vedrebbero tokenizzazioni diverse dello stesso testo.
Nel percorso del modello si può usare ~ (mlx-lm da solo non lo espande).
"""
import functools
import os

import mlx_lm.lora as lora

_load = lora.load


@functools.wraps(_load)
def _load_corretto(modello, *args, tokenizer_config=None, **kwargs):
    tokenizer_config = dict(tokenizer_config or {}, fix_mistral_regex=True)
    return _load(os.path.expanduser(modello), *args, tokenizer_config=tokenizer_config, **kwargs)


lora.load = _load_corretto

if __name__ == "__main__":
    lora.main()
