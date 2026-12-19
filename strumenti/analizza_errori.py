"""Analisi degli errori di una valutazione (eval/<nome>/predizioni_locale.jsonl, o predizioni.jsonl se non c'è).

    python strumenti/analizza_errori.py lora_8b_ck3250_valid
    python strumenti/analizza_errori.py lora_8b_test --esempi 3      # 3 esempi per tipo di errore
    python strumenti/analizza_errori.py lora_8b_test --template T22  # tutti gli errori di un template

Mostra: accuratezza per livello e per template (i peggiori prima), errori per tipo
(query che non gira / risultato vuoto / risultato diverso), con domanda, gold e query generata.
"""
import argparse
import json
import os
import sys
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from quorum.prompt import compatta  # noqa: E402
from quorum.sparql import B, D, G, R, X, Y  # noqa: E402

RADICE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def tipo_errore(r):
    if r["esatto"]:
        return None
    if r["errore"]:
        return "non gira" if r["errore"] != "NON_RISPONDIBILE" else "NON_RISPONDIBILE"
    if r["n_pred"] == 0:
        return "risultato vuoto"
    return "risultato diverso" if r["f1"] == 0 else "risultato parziale"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("nome")
    ap.add_argument("--esempi", type=int, default=2)
    ap.add_argument("--template")
    a = ap.parse_args()
    p = os.path.join(RADICE, "eval", a.nome, "predizioni_locale.jsonl")
    if not os.path.exists(p):
        p = p.replace("_locale", "")
    righe = [json.loads(l) for l in open(p, encoding="utf-8")]
    if a.template:
        righe = [r for r in righe if r["template"] == a.template]

    print(f"{B}{a.nome}: {sum(r['esatto'] for r in righe)}/{len(righe)} esatte{X}\n")
    per_liv = defaultdict(list)
    for r in righe:
        per_liv[r["livello"]].append(r)
    for liv, rr in sorted(per_liv.items()):
        print(f"  {liv:20} {sum(x['esatto'] for x in rr):4}/{len(rr):<4} {sum(x['esatto'] for x in rr) / len(rr):6.1%}")

    per_t = defaultdict(list)
    for r in righe:
        per_t[r["template"]].append(r)
    peggiori = sorted(per_t.items(), key=lambda kv: sum(x["esatto"] for x in kv[1]) / len(kv[1]))
    print(f"\n{B}Template con errori{X} (i peggiori prima)")
    for t, rr in peggiori:
        ok = sum(x["esatto"] for x in rr)
        if ok < len(rr):
            colore = R if ok / len(rr) < 0.5 else Y
            print(f"  {colore}{t:5} {ok:3}/{len(rr):<3}{X} {D}{rr[0]['livello']}{X}")

    per_tipo = defaultdict(list)
    for r in righe:
        if (k := tipo_errore(r)):
            per_tipo[k].append(r)
    print(f"\n{B}Errori per tipo{X}: " + ", ".join(f"{k} {len(v)}" for k, v in per_tipo.items()))
    for k, rr in per_tipo.items():
        print(f"\n{B}══ {k} ({len(rr)}) ══{X}")
        for r in rr[:a.esempi if not a.template else None]:
            print(f"\n{Y}{r['template']}{X} {D}oggi {r['oggi']}, gold {r['n_gold']} righe, generata "
                  f"{r['n_pred']} righe, F1 {r['f1']:.2f}{X}\n{B}D:{X} {r['domanda']}")
            if r["errore"]:
                print(f"{R}errore: {r['errore'][:200]}{X}")
            print(f"{G}GOLD{X}\n{compatta(r['gold'])}\n{R}GENERATA{X}\n{r['pred']}")


if __name__ == "__main__":
    main()
