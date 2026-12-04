"""Template di domanda: caricamento da YAML e riempimento dei segnaposto.

Un template (file templates/Txx.yaml) contiene:
  id, livello, titolo, solo_test, vuoto_ammesso
  segnaposto: {nome: {tipo: periodo|gruppo|deputato, ...parametri del generatore}}
  domande: forme di base della domanda, con [[nome.campo]]
  sparql: la query gold, con [[nome.campo]]
Il segnaposto [[oggi.data]] / [[oggi.testo]] è sempre disponibile: è la data del prompt (D8).
"""
import os
import re

import yaml

from quorum.segnaposto import GENERATORI, data_riferimento_casuale, oggi_valori

RADICE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CARTELLA = os.path.join(RADICE, "templates")
SEGNAPOSTO = re.compile(r"\[\[(\w+)\.(\w+)\]\]")
OBBLIGATORI = {"id", "livello", "titolo", "domande", "sparql"}


def carica(id_template):
    p = os.path.join(CARTELLA, f"{id_template}.yaml")
    t = yaml.safe_load(open(p, encoding="utf-8"))
    mancanti = OBBLIGATORI - set(t)
    if mancanti:
        raise ValueError(f"{id_template}: mancano i campi {mancanti}")
    t.setdefault("segnaposto", {})
    t.setdefault("solo_test", False)
    t.setdefault("vuoto_ammesso", False)
    t.setdefault("timeout", 45)  # secondi; alcune query pesanti ne dichiarano di più
    return t


def tutti():
    return sorted(f[:-5] for f in os.listdir(CARTELLA) if f.endswith(".yaml"))


def _sostituisci(testo, valori, dove):
    def sost(m):
        nome, campo = m.group(1), m.group(2)
        if nome not in valori or campo not in valori[nome]:
            raise KeyError(f"{dove}: segnaposto [[{nome}.{campo}]] senza valore")
        return str(valori[nome][campo])
    return SEGNAPOSTO.sub(sost, testo)


def istanzia(t, rng, oggi=None):
    """Riempie il template con valori casuali. Restituisce un esempio (dict)."""
    oggi = oggi or data_riferimento_casuale(rng)
    valori = {"oggi": oggi_valori(oggi)}
    for nome, spec in t["segnaposto"].items():
        spec = dict(spec)
        tipo = spec.pop("tipo")
        valori[nome] = GENERATORI[tipo](rng, oggi, **spec)
    domanda = _sostituisci(rng.choice(t["domande"]), valori, t["id"])
    sparql = _sostituisci(t["sparql"], valori, t["id"])
    sparql = re.sub(r"\n[ \t]*\n", "\n", sparql).strip()  # righe vuote (es. filtro assente)
    domanda = domanda[0].upper() + domanda[1:]
    return dict(template=t["id"], oggi=oggi.isoformat(), domanda=domanda, sparql=sparql,
                valori={k: {c: v for c, v in d.items() if c != "alias"} for k, d in valori.items()})
