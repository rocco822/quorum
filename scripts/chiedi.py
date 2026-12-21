"""Demo: una domanda in italiano diventa una query SPARQL, che viene eseguita.

    python scripts/chiedi.py "Quanti deputati ha Fratelli d'Italia?"
    python scripts/chiedi.py                    # ciclo di domande: il modello si carica una volta sola
    python scripts/chiedi.py --oggi 2024-06-30 "Quanti deputati ha il PD?"

Servono il modello base, i pesi dell'adapter e, per i risultati, la copia locale dei dati
(python copia_locale/virtuoso.py avvia). Se Virtuoso è spento si vede comunque la query.
"""
import argparse
import datetime as dt
import os
import readline  # noqa: F401  (frecce e cronologia nel ciclo di domande)
import sys
import time

RADICE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RADICE)
from quorum import sparql  # noqa: E402
from quorum.locale import EsecutoreVirtuoso  # noqa: E402
from quorum.prompt import messaggi  # noqa: E402
from quorum.sparql import B, D, R, X, Y  # noqa: E402
from quorum.valuta import pulisci  # noqa: E402

MODELLO = os.path.expanduser("~/local/modelli/Ministral-3-8B-Instruct-2512-bf16")
ADAPTER = os.path.join(RADICE, "adapters", "lora_8b")
RIGHE = 30   # righe da mostrare
SPENTO = {
    "locale": "Virtuoso è spento, la query non è stata eseguita. Per avviarlo:\n"
              "   python copia_locale/virtuoso.py avvia      (la prima volta: copia_locale/README.md)",
    "endpoint": "dati.camera.it non risponde, la query non è stata eseguita. L'endpoint è sospeso fino a circa\n"
                "il 25 gennaio 2027: per usare la copia locale, python copia_locale/virtuoso.py avvia e --motore locale",
}


def esegui(query, motore):
    """(colonne, righe, errore)"""
    if motore == "endpoint":
        try:
            return *sparql.esegui(query, timeout=60, tentativi=1), None
        except (sparql.ErroreSparql, sparql.Troncato) as e:
            return [], [], SPENTO[motore] if str(e).startswith("fallita") else str(e) or "risposta incompleta"
    virtuoso = EsecutoreVirtuoso()
    if not virtuoso.acceso():
        return [], [], SPENTO[motore]
    righe, errore = virtuoso.esegui(query)
    return virtuoso.colonne, righe, errore


def rispondi(domanda, genera, motore):
    t0 = time.time()
    query = pulisci(genera(domanda))
    print(f"\n{query}\n{D}(generata in {time.time() - t0:.1f} s){X}\n")
    if query.upper().startswith("NON_RISPONDIBILE"):
        return print(f"{Y}Secondo il modello i dati della Camera non permettono di rispondere.{X}")
    colonne, righe, errore = esegui(query, motore)
    if errore in SPENTO.values():
        print(f"{Y}{errore}{X}")
    elif errore:
        print(f"{R}La query generata dà errore:{X} {errore.splitlines()[0]}")
    else:
        sparql.stampa_tabella(colonne, righe[:RIGHE], max_righe=RIGHE, larghezza=60)
        if len(righe) > RIGHE:
            print(f"   {D}… altre {len(righe) - RIGHE} righe{X}")


def main():
    ap = argparse.ArgumentParser(description="Traduce una domanda in SPARQL, la esegue e mostra il risultato.")
    ap.add_argument("domanda", nargs="?", help="senza, si entra in un ciclo di domande")
    ap.add_argument("--oggi", type=dt.date.fromisoformat, default=dt.date.today(), metavar="AAAA-MM-GG",
                    help="la data di \"oggi\" per il modello (predefinita: quella vera)")
    ap.add_argument("--motore", choices=("locale", "endpoint"), default="locale",
                    help="dove eseguire la query: Virtuoso locale (predefinito) o dati.camera.it")
    a = ap.parse_args()
    if not os.path.isdir(MODELLO):
        sys.exit(f"manca il modello base in {MODELLO}: strumenti/scarica_modello.sh")
    if not os.path.exists(os.path.join(ADAPTER, "adapters.safetensors")):
        sys.exit("mancano i pesi dell'adapter. Per scaricarli:\n   hf download roccopan/quorum-ministral-3-8b-lora "
                 "adapters.safetensors --local-dir adapters/lora_8b")

    print(f"{Y}Attenzione: il modello è affidabile solo sui 65 tipi di domanda visti in training.{X}")
    from mlx_lm import generate, load  # import qui: lento
    model, tok = load(MODELLO, adapter_path=ADAPTER, tokenizer_config={"fix_mistral_regex": True})

    def genera(domanda):
        prompt = tok.apply_chat_template(messaggi(domanda, a.oggi.isoformat()), add_generation_prompt=True)
        return generate(model, tok, prompt=prompt, max_tokens=800)

    if a.domanda:
        return rispondi(a.domanda, genera, a.motore)
    print(f"{B}Scrivi una domanda{X} (invio a vuoto per uscire)")
    try:
        while domanda := input("\n> ").strip():
            rispondi(domanda, genera, a.motore)
    except (EOFError, KeyboardInterrupt):
        print()


if __name__ == "__main__":
    main()
