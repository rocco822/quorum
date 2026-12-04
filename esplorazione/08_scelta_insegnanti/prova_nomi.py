"""Prova quali nomi di modello accetta l'API (chiamata minuscola, max 8 token; costo trascurabile)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))  # radice della repo
from quorum.insegnante import chiedi, spesa_totale  # noqa: E402

for nome in sys.argv[1:]:
    try:
        r = chiedi(nome, [{"role": "user", "content": "Rispondi solo: ok"}], json_mode=False,
                   temperatura=0, scopo="prova_nome", tentativi=1, max_token=8)
        print(f"OK   {nome}: {r!r}")
    except Exception as e:
        print(f"NO   {nome}: {str(e)[:150]}")
print(f"Spesa registrata: {spesa_totale():.5f} €")
