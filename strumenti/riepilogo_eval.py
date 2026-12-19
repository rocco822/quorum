"""Tabella di tutte le valutazioni fatte (eval/*/riepilogo.json e riepilogo_locale.json).

"verificate": domande con la gold uguale all'endpoint e un risultato non vuoto (solo copia locale).

    python strumenti/riepilogo_eval.py
"""
import glob
import json
import os

RADICE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
righe = []
for p in sorted(glob.glob(os.path.join(RADICE, "eval", "*", "riepilogo*.json"))):
    r = json.load(open(p, encoding="utf-8"))
    for liv, v in r["risultati"].items():
        if liv != "totale" or len(r["risultati"]) > 2:
            righe.append((r["nome"], r.get("motore", "endpoint"), r.get("checkpoint") or "", liv, v))
print(f"{'valutazione':22} {'motore':8} {'ckpt':>5} {'livello':18} {'n':>5} {'esatte':>8} {'F1':>6} {'eseguibili':>10} {'verificate':>16}")
for nome, motore, ck, liv, v in righe:
    ver = v.get("verificate_non_vuote")
    print(f"{nome:22} {motore:8} {str(ck):>5} {liv:18} {v['n']:5} {v['esatte']:8.1%} {v['f1']:6.2f} {v['eseguibili']:10.1%}"
          + (f" {ver['esatte']:8.1%} su {ver['n']:4}" if ver else ""))
