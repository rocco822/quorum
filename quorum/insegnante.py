"""Client per i modelli "insegnanti" sull'API di Mistral, con registro delle spese e limite.

Ogni chiamata registra token e costo stimato in data/spese.jsonl. Se la spesa totale
supera il limite (default 11 $, sotto i 12,75 € di credito) le chiamate successive falliscono.
La chiave API si legge da .env (MISTRAL_API_KEY) e non viene mai stampata.
"""
import json
import os
import time
import urllib.error
import urllib.request

import yaml
from dotenv import dotenv_values

RADICE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
URL = "https://api.mistral.ai/v1"
REGISTRO = os.path.join(RADICE, "data", "spese.jsonl")
PREZZI = os.path.join(RADICE, "data", "prezzi.yaml")
LIMITE_DOLLARI = float(os.environ.get("QUORUM_LIMITE_SPESA", "11"))


class LimiteSpesaSuperato(Exception):
    pass


def _chiave():
    k = dotenv_values(os.path.join(RADICE, ".env")).get("MISTRAL_API_KEY")
    if not k:
        raise RuntimeError("MISTRAL_API_KEY mancante nel file .env")
    return k


def _richiesta(metodo, percorso, corpo=None, timeout=300):
    dati = json.dumps(corpo).encode() if corpo is not None else None
    req = urllib.request.Request(URL + percorso, data=dati, method=metodo, headers={
        "Authorization": f"Bearer {_chiave()}", "Content-Type": "application/json",
        "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def elenca_modelli():
    return [m["id"] for m in _richiesta("GET", "/models")["data"]]


def spesa_totale():
    if not os.path.exists(REGISTRO):
        return 0.0
    with open(REGISTRO, encoding="utf-8") as f:
        return sum(json.loads(r)["costo"] for r in f if r.strip())


def _prezzo(modello):
    prezzi = yaml.safe_load(open(PREZZI, encoding="utf-8"))
    for prefisso, p in prezzi.items():
        if modello.startswith(prefisso):
            return p["input"], p["output"]
    raise ValueError(f"prezzo sconosciuto per {modello}: aggiungilo in data/prezzi.yaml")


def chiedi(modello, messaggi, json_mode=True, temperatura=0.8, scopo="", tentativi=4, max_token=None, ragionamento=None):
    """Una chiamata di chat. Restituisce il testo della risposta. Registra la spesa."""
    if spesa_totale() >= LIMITE_DOLLARI:
        raise LimiteSpesaSuperato(f"spesa {spesa_totale():.2f} $ ≥ limite {LIMITE_DOLLARI} $")
    p_in, p_out = _prezzo(modello)
    corpo = {"model": modello, "messages": messaggi, "temperature": temperatura}
    if max_token:
        corpo["max_tokens"] = max_token
    if ragionamento is not None:
        corpo["reasoning_effort"] = ragionamento
    if json_mode:
        corpo["response_format"] = {"type": "json_object"}
    for i in range(tentativi):
        try:
            r = _richiesta("POST", "/chat/completions", corpo)
            break
        except urllib.error.HTTPError as e:
            # 429 = troppe richieste; 5xx e 52x (Cloudflare) = problemi temporanei del server
            if e.code in (429, 500, 502, 503, 504, 520, 521, 522, 523, 524, 529) and i < tentativi - 1:
                print(f"  (HTTP {e.code}, riprovo tra {5 * 2 ** i} s)")
                time.sleep(5 * 2 ** i)
                continue
            raise RuntimeError(f"HTTP {e.code}: {e.read()[:300].decode('utf-8', 'replace')}")
        except (urllib.error.URLError, TimeoutError) as e:  # rete o timeout
            if i < tentativi - 1:
                print(f"  (errore di rete: {e}, riprovo tra {5 * 2 ** i} s)")
                time.sleep(5 * 2 ** i)
                continue
            raise RuntimeError(f"rete: {e}")
    u = r.get("usage", {})
    costo = (u.get("prompt_tokens", 0) * p_in + u.get("completion_tokens", 0) * p_out) / 1e6
    os.makedirs(os.path.dirname(REGISTRO), exist_ok=True)
    with open(REGISTRO, "a", encoding="utf-8") as f:
        f.write(json.dumps({"quando": time.strftime("%Y-%m-%d %H:%M:%S"), "modello": modello, "scopo": scopo,
                            "input": u.get("prompt_tokens", 0), "output": u.get("completion_tokens", 0),
                            "costo": round(costo, 6)}) + "\n")
    return testo_risposta(r["choices"][0]["message"]["content"])


def testo_risposta(contenuto):
    """I modelli che ragionano restituiscono una lista di blocchi: teniamo solo il testo finale."""
    if isinstance(contenuto, str):
        return contenuto
    return "".join(b.get("text", "") for b in contenuto if b.get("type") == "text")
