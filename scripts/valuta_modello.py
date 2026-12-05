"""Valuta un modello sui test: genera la query, la esegue, confronta con la query gold.

    python scripts/valuta_modello.py --nome baseline_8b_0shot
    python scripts/valuta_modello.py --nome baseline_8b_3shot --shot 3
    python scripts/valuta_modello.py --nome lora_8b --adapter adapters/8b      # dopo il training
    python scripts/valuta_modello.py --nome prova -n 10 --livelli test_valori  # prova veloce
    python scripts/valuta_modello.py --nome ck500_valid --adapter adapters/lora_8b --checkpoint 500 --livelli valid_esecuzione

Risultati in eval/<nome>/: predizioni.jsonl (riprendibile) e riepilogo.json.
"""
import argparse
import json
import os
import random
import shutil
import sys
import time
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from quorum.prompt import compatta, messaggi  # noqa: E402
from quorum.sparql import B, D, G, R, X, Y  # noqa: E402
from quorum.valuta import confronta, esegui_sicuro, pulisci  # noqa: E402

RADICE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODELLI = os.path.expanduser("~/local/modelli")
LIVELLI = ["test_template", "test_valori", "test_formulazione"]
TUTTI = LIVELLI + ["valid_esecuzione"]   # la validazione serve a scegliere il checkpoint, non è nel default


def esempi_fewshot(k, seed=0):
    """k esempi di training da template diversi (mai dai test)."""
    if not k:
        return []
    base = [json.loads(r) for r in open(os.path.join(RADICE, "data", "dataset", "base.jsonl"), encoding="utf-8")]
    rng = random.Random(seed)
    per_t = defaultdict(list)
    for e in base:
        if e["divisione"] == "train":
            per_t[e["template"]].append(e)
    return [(e["domanda"], compatta(e["sparql"])) for e in (rng.choice(per_t[t]) for t in rng.sample(sorted(per_t), k))]


def cartella_checkpoint(adapter, passo):
    """mlx-lm vuole una cartella con adapter_config.json + adapters.safetensors: la prepariamo
    con un collegamento al checkpoint NNNNNNN_adapters.safetensors (niente copie da 180 MB)."""
    if not adapter:
        sys.exit("--checkpoint richiede --adapter (es. adapters/lora_8b)")
    sorgente = os.path.abspath(os.path.join(adapter, f"{passo:07d}_adapters.safetensors"))
    if not os.path.exists(sorgente):
        sys.exit(f"checkpoint non trovato: {sorgente}")
    dest = os.path.join(RADICE, "eval", "_checkpoint", f"{os.path.basename(os.path.normpath(adapter))}_{passo}")
    os.makedirs(dest, exist_ok=True)
    link = os.path.join(dest, "adapters.safetensors")
    if not os.path.islink(link):
        os.symlink(sorgente, link)
    shutil.copy(os.path.join(adapter, "adapter_config.json"), dest)
    return dest


def riepilogo(righe):
    out = {}
    for liv in TUTTI + ["totale"]:
        r = [x for x in righe if liv == "totale" or x["livello"] == liv]
        if r:
            out[liv] = dict(n=len(r), esatte=sum(x["esatto"] for x in r) / len(r),
                            f1=sum(x["f1"] for x in r) / len(r),
                            eseguibili=sum(x["errore"] is None for x in r) / len(r))
    return out


def stampa(rie):
    print(f"\n{'livello':18} {'n':>5} {'esatte':>8} {'F1 medio':>9} {'eseguibili':>11}")
    for liv, v in rie.items():
        print(f"{liv:18} {v['n']:5} {v['esatte']:8.1%} {v['f1']:9.2f} {v['eseguibili']:11.1%}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--nome", required=True, help="nome della valutazione (cartella in eval/)")
    ap.add_argument("--modello", default=os.path.join(MODELLI, "Ministral-3-8B-Instruct-2512-bf16"))
    ap.add_argument("--adapter", help="cartella dell'adapter LoRA")
    ap.add_argument("--shot", type=int, default=0, help="esempi few-shot nel prompt")
    ap.add_argument("--livelli", nargs="+", default=LIVELLI, choices=TUTTI)
    ap.add_argument("--checkpoint", type=int, help="usa il checkpoint salvato a questo passo (es. 500)")
    ap.add_argument("-n", type=int, help="al massimo n domande per livello (prove veloci)")
    ap.add_argument("--max-token", type=int, default=800)  # la query gold più lunga è ~630 token
    a = ap.parse_args()

    if a.checkpoint:
        a.adapter = cartella_checkpoint(a.adapter, a.checkpoint)
    cartella = os.path.join(RADICE, "eval", a.nome)
    os.makedirs(cartella, exist_ok=True)
    p_pred = os.path.join(cartella, "predizioni.jsonl")
    fatte = [json.loads(r) for r in open(p_pred, encoding="utf-8")] if os.path.exists(p_pred) else []
    gia = {(x["livello"], x["id"]) for x in fatte}

    domande = []
    for liv in a.livelli:
        righe = [json.loads(r) for r in open(os.path.join(RADICE, "data", "test", f"{liv}.jsonl"), encoding="utf-8")]
        domande += [dict(x, livello=liv) for x in righe[:a.n]]
    da_fare = [x for x in domande if (x["livello"], x["id"]) not in gia]
    print(f"{B}{a.nome}{X}: {len(domande)} domande, {len(da_fare)} da fare"
          + (f"  ({D}adapter {a.adapter}{X})" if a.adapter else "") + (f"  ({a.shot}-shot)" if a.shot else ""))
    if not da_fare:
        stampa(riepilogo(fatte))
        return

    from mlx_lm import generate, load  # import qui: lento, e serve solo se c'è da generare
    model, tok = load(a.modello, adapter_path=a.adapter, tokenizer_config={"fix_mistral_regex": True})
    esempi = esempi_fewshot(a.shot)
    t_inizio = time.time()
    with open(p_pred, "a", encoding="utf-8") as f:
        for i, x in enumerate(da_fare, 1):
            t0 = time.time()
            prompt = tok.apply_chat_template(messaggi(x["domanda"], x["oggi"], esempi=esempi), add_generation_prompt=True)
            grezzo = generate(model, tok, prompt=prompt, max_tokens=a.max_token, verbose=False)
            query = pulisci(grezzo)
            t_gen = time.time() - t0
            righe_gold, err_gold = esegui_sicuro(x["sparql"])
            if err_gold:
                print(f"{Y}  gold non eseguibile per {x['id']}: {err_gold}{X}")
                continue
            righe_pred, errore = esegui_sicuro(query)
            esatto, f1 = (False, 0.0) if errore else confronta(righe_gold, righe_pred)
            rec = dict(livello=x["livello"], id=x["id"], template=x["template"], domanda=x["domanda"],
                       oggi=x["oggi"], gold=x["sparql"], pred=query, grezzo=grezzo, errore=errore,
                       esatto=esatto, f1=f1, n_gold=len(righe_gold), n_pred=None if errore else len(righe_pred),
                       secondi_generazione=round(t_gen, 1))
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            f.flush()
            fatte.append(rec)
            esito = f"{G}✓{X}" if esatto else (f"{R}✗ errore{X}" if errore else f"{Y}✗ F1 {f1:.2f}{X}")
            eta = (time.time() - t_inizio) / i * (len(da_fare) - i) / 60
            print(f"[{i:4}/{len(da_fare)}] {x['livello'].replace('test_', ''):16} {x['template']:4} {esito}  "
                  f"{D}{t_gen:4.1f} s, ~{eta:.0f} min alla fine{X}  {x['domanda'][:60]}", flush=True)
    rie = riepilogo(fatte)
    json.dump(dict(nome=a.nome, modello=a.modello, adapter=a.adapter, checkpoint=a.checkpoint, shot=a.shot,
                   risultati=rie),
              open(os.path.join(cartella, "riepilogo.json"), "w"), indent=2, ensure_ascii=False)
    stampa(rie)


if __name__ == "__main__":
    main()
