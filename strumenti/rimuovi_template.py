"""Toglie dal dataset tutti gli esempi di alcuni template, per rigenerarli dopo una correzione.

    python strumenti/rimuovi_template.py T16          # mostra cosa toglierebbe
    python strumenti/rimuovi_template.py T16 --davvero

Riscrive base.jsonl, scarti.jsonl e riformulazioni.jsonl senza quegli esempi (una copia
di sicurezza va in data/dataset/backup/). NON usarlo mentre genera_dataset.py è in esecuzione.
Poi: python scripts/genera_dataset.py base --template T16   (e di nuovo `riformula`).
"""
import json
import os
import shutil
import subprocess
import sys
import time

CARTELLA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "dataset")


def leggi(nome):
    p = os.path.join(CARTELLA, nome)
    return [json.loads(r) for r in open(p, encoding="utf-8")] if os.path.exists(p) else []


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    davvero = "--davvero" in sys.argv
    if not args:
        sys.exit(__doc__)
    if subprocess.run(["pgrep", "-f", "genera_dataset.py"], capture_output=True).stdout.strip():
        sys.exit("genera_dataset.py è in esecuzione: aspetta che finisca (o fermalo) e riprova.")
    togli = set(args)
    base, scarti, rif = leggi("base.jsonl"), leggi("scarti.jsonl"), leggi("riformulazioni.jsonl")
    id_tolti = {e["id"] for e in base if e["template"] in togli}
    nuovi = {
        "base.jsonl": [e for e in base if e["template"] not in togli],
        "scarti.jsonl": [e for e in scarti if e["template"] not in togli],
        "riformulazioni.jsonl": [r for r in rif if r["id"] not in id_tolti],
    }
    print(f"base: -{len(base) - len(nuovi['base.jsonl'])}  scarti: -{len(scarti) - len(nuovi['scarti.jsonl'])}  "
          f"riformulazioni: -{len(rif) - len(nuovi['riformulazioni.jsonl'])}")
    if not davvero:
        print("Prova a secco: aggiungi --davvero per applicare.")
        return
    backup = os.path.join(CARTELLA, "backup", time.strftime("%Y%m%d-%H%M%S"))
    os.makedirs(backup)
    for nome, righe in nuovi.items():
        p = os.path.join(CARTELLA, nome)
        if os.path.exists(p):
            shutil.copy(p, backup)
        with open(p, "w", encoding="utf-8") as f:
            for r in righe:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"Fatto. Copia di sicurezza in {backup}")


if __name__ == "__main__":
    main()
