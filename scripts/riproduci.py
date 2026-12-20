"""Rifà l'esperimento e lo confronta con i risultati in git.

    python scripts/riproduci.py numeri              # secondi: tabelle e grafici dai risultati in git
    python scripts/riproduci.py valutazione         # ~2 min: riesegue gold e query generate su Virtuoso locale
    python scripts/riproduci.py generazione -n 2    # minuti: rigenera 2 query per livello e per modello
    python scripts/riproduci.py generazione         # ~10 ore: le rigenera tutte

Non tocca i risultati in git: lavora in eval/_riprova_*/ e stampa le differenze. Cosa serve per ogni passo è
nel README. Il training si rifà con scripts/addestra.py (~10 ore); non è detto che dia pesi identici.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys

RADICE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROVE = {"lora_8b_test": ["--adapter", "adapters/lora_8b"], "baseline_8b_3shot": ["--shot", "3"]}


def py(*argomenti, **opzioni):
    return subprocess.Popen([sys.executable, *argomenti], cwd=RADICE, **opzioni)


def leggi(nome, file="predizioni_locale.jsonl"):
    with open(os.path.join(RADICE, "eval", nome, file), encoding="utf-8") as f:
        return {(x["livello"], x["id"]): x for x in map(json.loads, f)}


def prepara(nome, prova, con_query):
    """Cartella di lavoro vuota, con le query già generate se servono."""
    dest = os.path.join(RADICE, "eval", prova)
    shutil.rmtree(dest, ignore_errors=True)
    os.makedirs(dest)
    if con_query:
        with open(os.path.join(dest, "generate.jsonl"), "w", encoding="utf-8") as f:
            for (liv, i), x in leggi(nome).items():
                f.write(json.dumps(dict(livello=liv, id=i, grezzo=x["grezzo"], secondi_generazione=x["secondi_generazione"]),
                                   ensure_ascii=False) + "\n")


def confronta(nome, prova, campi, file="predizioni_locale.jsonl"):
    """Vero se, sulle domande rifatte, i campi sono gli stessi di quelli in git."""
    prima, ora = leggi(nome), leggi(prova, file)
    diversi = [(k, c) for k, x in ora.items() for c in campi if x[c] != prima[k][c]]
    print(f"{nome}: {len(ora)} domande rifatte, " + (f"{len({k for k, _ in diversi})} diverse" if diversi else "tutte identiche"))
    for k, c in diversi[:10]:
        print("  ", *k, c)
    return not diversi


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("passo", choices=("numeri", "valutazione", "generazione"))
    ap.add_argument("-n", type=int, help="generazione: al massimo n domande per livello")
    a = ap.parse_args()
    if a.passo == "numeri":
        sys.exit(py("scripts/risultati.py").wait() or py("scripts/grafici.py").wait())

    if py("scripts/costruisci_dataset.py", stdout=subprocess.DEVNULL).wait():
        sys.exit("costruisci_dataset.py non è riuscito")
    prove = {nome: f"_riprova_{a.passo}_{nome}" for nome in PROVE}   # una cartella per passo
    if a.passo == "valutazione":
        py("copia_locale/virtuoso.py", "avvia").wait()
        processi = []
        for nome, opzioni in PROVE.items():
            prepara(nome, prove[nome], con_query=True)
            log = open(os.path.join(RADICE, "eval", prove[nome], "log.txt"), "w")
            processi.append(py("scripts/valuta_modello.py", "--nome", prove[nome], *opzioni, stdout=log, stderr=log))
        if any([p.wait() for p in processi]):
            sys.exit("valutazione non riuscita: vedi eval/_riprova_*/log.txt")
        uguali = [confronta(n, prove[n], ("esatto", "f1", "n_gold", "n_pred", "verificata", "gold_vuota")) for n in PROVE]
    else:
        for nome, opzioni in PROVE.items():   # uno alla volta: due 8B insieme non stanno in memoria
            prepara(nome, prove[nome], con_query=False)
            if py("scripts/valuta_modello.py", "--nome", prove[nome], "--solo-genera", *opzioni,
                  *(["-n", str(a.n)] if a.n else [])).wait():
                sys.exit("generazione non riuscita")
        uguali = [confronta(n, prove[n], ("grezzo",), "generate.jsonl") for n in PROVE]
    sys.exit(not all(uguali))


if __name__ == "__main__":
    main()
