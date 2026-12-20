"""Tabelle dei risultati finali (LoRA e baseline sui test), dai file in eval/.

    python strumenti/risultati.py              # riscrive le tabelle nei documenti
    python strumenti/risultati.py --controlla  # non scrive: errore se un documento non è aggiornato

Ogni tabella sta tra <!-- tabella:NOME --> e <!-- fine --> in README.md, README.it.md e docs/RISULTATI.md:
così i numeri nei documenti sono sempre quelli dei file. Salvo dove indicato si contano solo le domande
"affidabili": gold verificata sull'endpoint e con un risultato non vuoto.
"""
import collections
import functools
import json
import os
import re
import sys

RADICE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RADICE)
from quorum.prompt import compatta  # noqa: E402

LORA, BASE = "lora_8b_test", "baseline_8b_3shot"
LIVELLI = ["test_template", "test_valori", "test_formulazione"]
DOCUMENTI = ["README.md", "README.it.md", "docs/RISULTATI.md"]


@functools.cache
def predizioni(nome):
    with open(os.path.join(RADICE, "eval", nome, "predizioni_locale.jsonl"), encoding="utf-8") as f:
        return [json.loads(r) for r in f]


def affidabili(nome, livello):
    return [r for r in predizioni(nome) if r["livello"] == livello and r["verificata"] and not r["gold_vuota"]]


def quota(righe, virgola=","):
    ok = sum(r["esatto"] for r in righe)
    return f"{100 * ok / len(righe):.1f}%".replace(".", virgola) + f" ({ok}/{len(righe)})"


def tabella(intestazione, righe):
    return "\n".join("| " + " | ".join(str(c) for c in r) + " |" for r in (intestazione, ["---"] * len(intestazione), *righe))


def livelli(nomi, intestazione, virgola=","):
    return tabella(intestazione, [(n, f"**{quota(affidabili(LORA, l), virgola)}**", quota(affidabili(BASE, l), virgola))
                                  for l, n in zip(LIVELLI, nomi)])


def conteggi():
    righe = []
    for l in LIVELLI:
        tutte = [[r for r in predizioni(n) if r["livello"] == l] for n in (LORA, BASE)]
        vuote = [[r for r in t if r["verificata"] and r["gold_vuota"]] for t in tutte]
        righe.append((f"`{l}`", *map(quota, tutte), *map(quota, vuote), sum(not r["verificata"] for r in tutte[0])))
    return tabella(("test", "tutte: LoRA", "tutte: baseline", "gold vuota: LoRA", "gold vuota: baseline", "gold non verificata"), righe)


def scheletro(query):
    """La query senza valori né nomi di variabili: due query con lo stesso scheletro hanno la stessa struttura."""
    q = re.sub(r"repubblica_\d+", "L", re.sub(r'"(?:[^"\\]|\\.)*"', '""', query))
    nomi = {}
    q = re.sub(r"\?\w+", lambda m: nomi.setdefault(m[0], f"?{len(nomi)}"), q)
    return re.sub(r"\s+", "", re.sub(r"\b\d+\b", "0", q))


@functools.cache
def training():
    """Scheletri delle query di training (con il loro template) e proprietà OCD note."""
    strutture, note = collections.defaultdict(collections.Counter), set()
    with open(os.path.join(RADICE, "data", "dataset", "base.jsonl"), encoding="utf-8") as f:
        for e in map(json.loads, f):
            note |= set(re.findall(r"\bocd:(\w+)", e["sparql"]))
            if e["divisione"] == "train":
                strutture[scheletro(compatta(e["sparql"]))][e["template"]] += 1
    schema = os.path.join(RADICE, "esplorazione", "01_schema", "risultati")
    for nome in os.listdir(schema):
        if nome.startswith("proprieta_"):
            note.add(nome[len("proprieta_"):-len(".csv")])
            with open(os.path.join(schema, nome), encoding="utf-8") as f:
                note |= set(re.findall(r"(?:ocd/|ocd:)(\w+)", f.read()))
    return strutture, note


def titolo(template):
    with open(os.path.join(RADICE, "templates", template + ".yaml"), encoding="utf-8") as f:
        return re.search(r"^titolo: (.*)$", f.read(), re.M)[1].strip("'\"")


def mai_visti():
    strutture, note = training()
    per = collections.defaultdict(list)
    for r in affidabili(LORA, "test_template"):
        per[r["template"]].append(r)
    righe, tot = [], collections.Counter()
    for t, rr in sorted(per.items()):
        sbagliate = [r for r in rr if not r["esatto"]]
        copie = collections.Counter(strutture[scheletro(r["pred"])].most_common(1)[0][0] for r in sbagliate if scheletro(r["pred"]) in strutture)
        inventate = sum(bool(set(re.findall(r"\bocd:(\w+)", r["pred"])) - note) for r in sbagliate)
        errori = sum(bool(r["errore"]) for r in sbagliate)
        tot.update(giuste=len(rr) - len(sbagliate), domande=len(rr), sbagliate=len(sbagliate), copie=sum(copie.values()), inventate=inventate, errori=errori)
        righe.append((t, titolo(t), f"{len(rr) - len(sbagliate)}/{len(rr)}",
                      ", ".join(f"{n} da {k}" for k, n in copie.most_common()) or "–", inventate or "–", errori or "–"))
    righe.append(("", "**totale**", f"**{tot['giuste']}/{tot['domande']}**", f"**{tot['copie']}**", f"**{tot['inventate']}**", f"**{tot['errori']}**"))
    return tabella(("tipo", "domanda", "giuste", "struttura copiata da un tipo di training", "proprietà inesistenti", "non eseguibili"), righe)


def sbagliate_note():
    return tabella(("tipo", "domanda", "cosa è andato storto"),
                   [(r["template"], r["domanda"], "query non eseguibile" if r["errore"] else "nessun risultato" if not r["n_pred"] else "risultato diverso")
                    for l in LIVELLI[1:] for r in affidabili(LORA, l) if not r["esatto"]])


TABELLE = {
    "livelli": lambda: livelli(("tipi di domanda mai visti", "deputati e provvedimenti mai visti", "domande nuove su tipi noti"),
                               ("cosa cambia rispetto al training", "8B + LoRA", "8B senza fine-tuning, 3 esempi")),
    "levels": lambda: livelli(("unseen question types", "unseen deputies and bills", "new questions of known types"),
                              ("what differs from training", "8B + LoRA", "8B without fine-tuning, 3-shot"), "."),
    "conteggi": conteggi, "mai_visti": mai_visti, "sbagliate_note": sbagliate_note,
}


def main():
    vecchi = []
    for doc in DOCUMENTI:
        p = os.path.join(RADICE, doc)
        with open(p, encoding="utf-8") as f:
            testo = f.read()
        nuovo = re.sub(r"(<!-- tabella:(\w+) -->\n).*?(<!-- fine -->)", lambda m: f"{m[1]}{TABELLE[m[2]]()}\n{m[3]}", testo, flags=re.S)
        if nuovo != testo:
            vecchi.append(doc)
            if "--controlla" not in sys.argv:
                with open(p, "w", encoding="utf-8") as f:
                    f.write(nuovo)
    print("tabelle " + ("già aggiornate" if not vecchi else ("NON aggiornate in " if "--controlla" in sys.argv else "riscritte in ") + ", ".join(vecchi)))
    sys.exit(bool(vecchi) and "--controlla" in sys.argv)


if __name__ == "__main__":
    main()
