"""Elenca i modelli disponibili con la tua chiave Mistral (la chiave non viene stampata)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from quorum.insegnante import elenca_modelli, spesa_totale  # noqa: E402

filtro = sys.argv[1].lower() if len(sys.argv) > 1 else ""
for m in sorted(elenca_modelli()):
    if filtro in m.lower():
        print(m)
print(f"\nSpesa registrata finora: {spesa_totale():.4f} $")
