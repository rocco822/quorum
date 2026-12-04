"""Verifica se reasoning_effort spegne il ragionamento (e quanto costa una risposta)."""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))  # radice della repo
from quorum.insegnante import REGISTRO, chiedi, spesa_totale  # noqa: E402

msg = [{"role": "user", "content": 'Riformula in 2 modi: "Quanti deputati ha Fratelli d\'Italia?". '
        'Rispondi in JSON: {"riformulazioni": [...]}'}]
for modello in sys.argv[1:]:
    for eff in (None, "none", "low"):
        try:
            r = chiedi(modello, msg, json_mode=True, temperatura=0.7, scopo="prova_ragionamento",
                       tentativi=1, max_token=400, ragionamento=eff)
            ult = json.loads(open(REGISTRO).readlines()[-1])
            print(f"{modello:22} effort={str(eff):5} out={ult['output']:4} tok  {r[:90]!r}")
        except Exception as e:
            print(f"{modello:22} effort={str(eff):5} ERRORE {str(e)[:120]}")
print(f"Spesa registrata: {spesa_totale():.5f} €")
