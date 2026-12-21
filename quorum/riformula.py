"""Riformulazione delle domande con un modello insegnante, e controlli automatici.

- riformula_blocco: manda N domande in una sola chiamata e riceve K riformulazioni ciascuna.
- ancore: le informazioni che una riformulazione DEVE conservare (cognome, gruppo, anno...).
- conserva / varieta: metriche automatiche (euristiche, non sostituiscono la lettura umana).
"""
import json
import os
import re
import unicodedata

import yaml

from quorum.insegnante import chiedi
from quorum.template import carica

RADICE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

PROMPT_SISTEMA = """Aiuti a costruire un dataset di domande in italiano rivolte a un sistema che interroga i dati aperti della Camera dei deputati (XIX legislatura).
Ti do delle domande. Per ognuna scrivi {k} riformulazioni, come le scriverebbero persone diverse: un cittadino curioso, un giornalista, uno studente, qualcuno che scrive di fretta.

Regole:
1. Il significato deve restare IDENTICO: stessa cosa chiesta (un numero, un elenco, una classifica, un sì/no), stessi vincoli, stesso periodo di tempo.
2. Conserva esattamente nomi e cognomi, numeri, anni, mesi e le parole tra «» (puoi togliere le virgolette « », non la parola).
3. Un gruppo parlamentare puoi chiamarlo con un altro nome comune (es. "il PD" / "i dem" / "il Partito Democratico"), ma deve restare lo stesso gruppo.
4. Le espressioni di tempo relative restano relative e con lo stesso verso: "l'anno scorso" non diventa "quest'anno" né un anno preciso.
5. Non aggiungere informazioni, non togliere vincoli, non rispondere alla domanda.
6. Le {k} riformulazioni devono essere diverse tra loro: cambia struttura della frase, ordine, lessico e registro. Almeno una sia scritta di fretta (minuscolo, poca punteggiatura, stile ricerca).

Rispondi SOLO in JSON: {{"risultati": [{{"id": <id>, "riformulazioni": ["...", ...]}}, ...]}}"""


def riformula_blocco(modello, domande, k=5, temperatura=0.8, ragionamento=None, scopo="riformula"):
    """domande: lista di (id, testo). Restituisce {id: [riformulazioni]} e il testo grezzo."""
    utente = "\n".join(f"{i}. {d}" for i, d in domande)
    msg = [{"role": "system", "content": PROMPT_SISTEMA.format(k=k)},
           {"role": "user", "content": utente}]
    grezzo = chiedi(modello, msg, json_mode=True, temperatura=temperatura, scopo=scopo,
                    max_token=600 * len(domande) + 2000, ragionamento=ragionamento)
    try:
        dati = json.loads(grezzo)
        ris = {int(r["id"]): [str(x) for x in r["riformulazioni"]] for r in dati["risultati"]}
    except (ValueError, KeyError, TypeError):
        return {}, grezzo
    ids = [i for i, _ in domande]
    if not set(ris) & set(ids) and len(ris) == len(ids):
        # il modello ha rinumerato le domande (1, 2, 3…) invece di usare gli id ricevuti:
        # le risposte sono nello stesso ordine delle domande, quindi si riassegnano per posizione
        ris = {i: r for i, (_, r) in zip(ids, sorted(ris.items()))}
    return ris, grezzo


# ───────────────────────────── controlli automatici ─────────────────────────────

def norm(s):
    s = unicodedata.normalize("NFKD", s.lower().replace("’", "'"))
    return "".join(c for c in s if not unicodedata.combining(c))


_ARTICOLI = ("il ", "lo ", "la ", "l'", "i ", "gli ", "le ")
_ALIAS = None


def _nuclei_gruppo(sigla):
    global _ALIAS
    if _ALIAS is None:
        _ALIAS = yaml.safe_load(open(os.path.join(RADICE, "configs", "alias_gruppi.yaml"), encoding="utf-8"))
    nuclei = {norm(sigla)}
    for a in _ALIAS[sigla]:
        a = norm(a)
        for art in _ARTICOLI:
            if a.startswith(art):
                a = a[len(art):]
        for pre in ("gruppo di ", "gruppo del ", "gruppo della ", "gruppo ", "deputati "):
            if a.startswith(pre):
                a = a[len(pre):]
        nuclei.add(a)
    return nuclei


MESI = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto",
        "settembre", "ottobre", "novembre", "dicembre"]
_NUMERI = ["zero", "uno", "due", "tre", "quattro", "cinque", "sei", "sette", "otto", "nove", "dieci",
           "undici", "dodici", "tredici", "quattordici", "quindici", "sedici", "diciassette", "diciotto",
           "diciannove", "venti"]
_GENERICHE = {"commissione", "camera", "deputati", "deputato", "deputata", "gruppo", "legge", "leggi",
              "della", "delle", "dello", "degli", "nella", "nelle", "alla", "alle", "dalla", "sulla",
              "affari", "votazioni", "votazione", "voto", "voti", "laureati", "laureate", "laurea", "ministero", "ministro"}
_VERSI = [("passato", ("scors", "passat", "preceden", "ultim")), ("presente", ("quest", "in corso", "corrente", "attual"))]


def ancore(esempio):
    """Lista di (descrizione, alternative): la riformulazione deve contenere almeno un'alternativa."""
    t = carica(esempio["template"])
    q = norm(esempio["domanda"])
    out = []
    for nome, spec in t["segnaposto"].items():
        v, tipo = esempio["valori"][nome], spec["tipo"]
        if tipo == "gruppo":
            out.append((f"gruppo {v['sigla']}", sorted(_nuclei_gruppo(v["sigla"]))))
        elif tipo in ("deputato", "cognome"):
            c = v.get("cognome") or v["testo"]
            out.append((f"cognome {c}", [norm(c)]))
        elif tipo == "provvedimento":
            out.append((f"parola «{v['parola']}»", [norm(v["parola"])]))
        elif tipo in ("periodo", "data_passata"):
            testo = norm(v.get("testo", ""))
            for m in MESI:
                if m in testo:
                    out.append((f"mese {m}", [m]))
            if "legislatura" in testo:
                out.append(("legislatura", ["legislatura"]))
            for verso, radici in _VERSI:
                if any(r in testo for r in radici):
                    out.append((f"tempo {verso}", list(radici)))
        elif tipo == "legislatura_passata":
            pass  # coperta dai numeri romani qui sotto
        else:  # commissione, regione, titolo di studio, ministero...: le parole specifiche del valore
            for w in re.findall(r"\w+", norm(str(v.get("testo", "")))):
                if len(w) >= 4 and w not in _GENERICHE:
                    out.append((f"{tipo} «{w}»", [w]))
    for g, m, a in re.findall(r"(\d{1,2})/(\d{1,2})/(\d{4})", q):  # 14/12/2022 = 14 dicembre 2022
        out.append((f"data {g}/{m}/{a}", [f"{g}/{m}/{a}", f"{g} {MESI[int(m) - 1]} {a}", f"{g}-{m}-{a}"]))
    q_senza_date = re.sub(r"\d{1,2}/\d{1,2}/\d{4}", " ", q)
    for num in sorted(set(re.findall(r"\d+", q_senza_date))):  # anni, top N, numeri in genere
        alt = [num] + ([_NUMERI[int(num)]] if int(num) < len(_NUMERI) else [])  # "10" o "dieci"
        out.append((f"numero {num}", alt))
    for a, b in re.findall(r"\b([xvi]{1,6}) legislatura|legislatura ([xvi]{1,6})\b", q):  # XVII legislatura
        rom = a or b
        out.append((f"legislatura {rom.upper()}", [rom]))
    # tieni solo le ancore che la domanda originale stessa soddisfa (il segnaposto è davvero nel testo)
    return [(d, alt) for d, alt in out if any(_trova(a, q) for a in alt)]


def _trova(alternativa, testo):
    """Cerca a inizio parola ("scors" trova "scorso"); le sigle corte anche a fine parola ("iv" non è in "attivi")."""
    fine = r"\b" if len(alternativa) <= 3 or alternativa.isdigit() else ""
    return re.search(r"(?<!\w)" + re.escape(alternativa) + fine, testo) is not None


def conserva(riformulazione, anc):
    """Restituisce l'elenco delle ancore perse (vuoto = tutto conservato)."""
    r = norm(riformulazione)
    return [d for d, alt in anc if not any(_trova(a, r) for a in alt)]


def _parole(s):
    return re.findall(r"\w+", norm(s))


def varieta(originale, riformulazioni):
    """distinct-2 tra le riformulazioni e distanza media dall'originale (1 - Jaccard sulle parole)."""
    bigrammi = [tuple(p[i:i + 2]) for r in riformulazioni for p in [_parole(r)] for i in range(len(p) - 1)]
    d2 = len(set(bigrammi)) / max(1, len(bigrammi))
    o = set(_parole(originale))
    dist = [1 - len(o & set(_parole(r))) / max(1, len(o | set(_parole(r)))) for r in riformulazioni]
    doppioni = len(riformulazioni) - len({norm(r).strip(" ?.") for r in riformulazioni})
    return dict(distinct2=d2, distanza=sum(dist) / max(1, len(dist)), doppioni=doppioni)
