"""Scrive in data/virtuoso/carico/ i file N-Triples da caricare in Virtuoso (meno di un minuto).

    python copia_locale/prepara.py CARTELLA_VOTI

Fonti: i dump di scarica_dump.py; votazioni.csv e voti_deputati.csv in CARTELLA_VOTI; data/adesioni_xix.csv.
Dai dump mancano i voti individuali, 176 votazioni di novembre 2024 e la descrizione delle adesioni ai gruppi:
i primi due vengono dai CSV, le adesioni da adesioni.py. I loro IRI sono costruiti da noi. Resta fuori il
motivo di chi non ha votato (dc:description). I nodi anonimi dei dump, che non sono descritti da nessuna
parte, diventano <nodeID://...> come li stampa Virtuoso.
"""
import csv
import glob
import gzip
import os
import re
import shutil
import sys
import time
import zipfile

RADICE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DUMP = os.path.join(RADICE, "data", "dump")
CARICO = os.path.join(RADICE, "data", "virtuoso", "carico")
OCD = "http://dati.camera.it/ocd/"
DC = "http://purl.org/dc/elements/1.1/"
RDF = "http://www.w3.org/1999/02/22-rdf-syntax-ns#"
INTERO = "http://www.w3.org/2001/XMLSchema#integer"

# escape validi in N-Triples; una barra rovesciata isolata è un errore della fonte
ESCAPE = re.compile(rb'\\(?:[tbnrf"\'\\]|u[0-9A-Fa-f]{4}|U[0-9A-Fa-f]{8})|\\')
IRI = rb'<(?:[^<>"{}|^`\\\x00-\x20]|\\u[0-9A-Fa-f]{4})*>'
RIGA = re.compile(rb'(?:' + IRI + rb'|_:\S+)\s+' + IRI + rb'\s+(?:' + IRI
                  + rb'|_:\S+|"(?:[^"\\]|\\.)*"(?:\^\^' + IRI + rb'|@[A-Za-z0-9-]+)?)\s*\.\s*$')
ADESIONE = re.compile(rb'<http://dati\.camera\.it/ocd/(?:aderisce|siComponeDi)>\s+_:')
ANONIMO = re.compile(rb'(^|>\s+)_:(b\d+)(\s)')


def righe_pulite(f, conti):
    """Corregge gli escape sbagliati e salta le righe che non sono triple, contandole."""
    blocco = []
    for riga in f:
        if b"\\" in riga:
            nuova = ESCAPE.sub(lambda m: m[0] if len(m[0]) > 1 else b"\\\\", riga)
            if nuova != riga:
                conti["corrette"] += 1
                riga = nuova
        if not riga.strip():
            continue
        if b"_:b" in riga:
            if ADESIONE.search(riga):
                conti["adesioni"] = conti.get("adesioni", 0) + 1   # sostituite da adesioni_xix.csv
                continue
            riga = ANONIMO.sub(rb"\1<nodeID://\2>\3", riga)
        if not RIGA.match(riga):
            conti["saltate"] += 1
            conti["esempio"] = conti.get("esempio") or riga[:150]
            continue
        blocco.append(riga)
        if len(blocco) == 5000:
            yield b"".join(blocco)
            blocco = []
    yield b"".join(blocco)


def triple_voti(percorso):
    righe, n = [], 0
    with open(percorso, encoding="utf-8", newline="") as f:
        for votazione, _data, dep, voto, gruppo in righe_voti(f):
            s = f"<{OCD}voto.rdf/{votazione}_{dep}>"
            righe.append(
                f"{s} <{RDF}type> <{OCD}voto> .\n"
                f"{s} <{OCD}rif_votazione> <{OCD}votazione.rdf/{votazione}> .\n"
                f"{s} <{OCD}rif_deputato> <{OCD}deputato.rdf/{dep}> .\n"
                f'{s} <{DC}type> "{voto}" .\n'
                f'{s} <{OCD}siglaGruppo> "{gruppo}" .\n')
            n += 1
            if len(righe) == 5000:
                yield "".join(righe).encode("utf-8")
                righe = []
    yield "".join(righe).encode("utf-8")
    print(f"voti letti: {n:,}", flush=True)


def righe_voti(f):
    r = csv.reader(f)
    attese = ["votazione_id", "data", "deputato_id", "voto", "gruppo"]
    if next(r) != attese:
        sys.exit(f"colonne inattese nel CSV, servono {attese}")
    return r


def testo(v):
    for a, b in (("\\", "\\\\"), ('"', '\\"'), ("\n", "\\n"), ("\r", "\\r"), ("\t", "\\t")):
        v = v.replace(a, b)
    return f'"{v}"'


def triple_votazioni(cartella, presenti):
    """Le votazioni del CSV che mancano nel dump, con le stesse proprietà e gli stessi tipi."""
    interi = ("presenti", "votanti", "astenuti", "favorevoli", "contrari", "maggioranza",
              "approvato", "votazioneFinale", "votazioneSegreta", "richiestaFiducia")
    n = 0
    with open(os.path.join(cartella, "votazioni.csv"), encoding="utf-8", newline="") as f:
        for v in csv.DictReader(f):
            if v["uri"] in presenti:
                continue
            n += 1
            t = [(RDF + "type", f"<{OCD}votazione>"), (DC + "date", testo(v["data"].replace("-", "")))]
            t += [(DC + k, testo(v[k])) for k in ("title", "description", "type", "identifier", "relation") if v[k]]
            t += [("http://www.w3.org/2000/01/rdf-schema#label", testo(v["label"]))]
            t += [(OCD + k, f'"{v[k]}"^^<{INTERO}>') for k in interi if v[k]]
            t += [(OCD + k, f"<{v[k]}>") for k in ("rif_attoCamera", "rif_aic", "rif_seduta", "rif_assemblea", "rif_leg", "presiedutaDa")
                  if v[k].startswith("http")]
            yield "".join(f"<{v['uri']}> <{p}> {o} .\n" for p, o in t).encode("utf-8")
    print(f"votazioni aggiunte dal CSV: {n}", flush=True)


def triple_adesioni():
    with open(os.path.join(RADICE, "data", "adesioni_xix.csv"), encoding="utf-8", newline="") as f:
        for i, a in enumerate(csv.DictReader(f)):
            s, d, g = (f"<{OCD}{x}>" for x in (f"adesione.rdf/{a['deputato']}_{i}", f"deputato.rdf/{a['deputato']}", f"gruppoParlamentare.rdf/{a['gruppo']}"))
            righe = [f"{d} <{OCD}aderisce> {s}", f"{g} <{OCD}siComponeDi> {s}", f"{s} <{OCD}rif_gruppoParlamentare> {g}",
                     f"{s} <{OCD}startDate> {testo(a['inizio'])}"]
            if a["fine"]:
                righe.append(f"{s} <{OCD}endDate> {testo(a['fine'])}")
            yield "".join(r + " .\n" for r in righe).encode("utf-8")


def apri(nome):   # mtime=0: dagli stessi dati esce un file identico byte per byte
    return gzip.GzipFile(os.path.join(CARICO, nome + ".nt.gz"), "wb", 1, mtime=0)


def scrivi(nome, blocchi):
    with apri(nome) as g:
        for b in blocchi:
            g.write(b)


def main():
    if len(sys.argv) != 2 or not os.path.isdir(sys.argv[1]):
        sys.exit(__doc__)
    cartella, t0 = sys.argv[1], time.time()
    shutil.rmtree(CARICO, ignore_errors=True)
    os.makedirs(CARICO)
    for p in sorted(glob.glob(os.path.join(DUMP, "*.zip"))):
        with zipfile.ZipFile(p) as z:
            for nome in z.namelist():
                with z.open(nome) as f:
                    # votazione-19-2022/2023 sono tabelle riassuntive, già comprese in votazione-19
                    if f.peek(8)[:8] != b"<rdf:RDF":
                        conti = {"corrette": 0, "saltate": 0}
                        scrivi(os.path.splitext(os.path.basename(nome))[0], righe_pulite(f, conti))
                        if conti["corrette"] or conti["saltate"]:
                            print(f"{nome}: {conti}", flush=True)
    with gzip.open(os.path.join(CARICO, "votazione-19.nt.gz"), "rt", encoding="utf-8") as f:
        presenti = {r.split(">", 1)[0][1:] for r in f}
    scrivi("votazioni_mancanti", triple_votazioni(cartella, presenti))
    scrivi("adesioni", triple_adesioni())
    file = [apri(f"voti_{i}") for i in range(8)]
    for i, b in enumerate(triple_voti(os.path.join(cartella, "voti_deputati.csv"))):
        file[i // 50 % 8].write(b)
    for f in file:
        f.close()
    print(f"file pronti in {time.time() - t0:.0f} s", flush=True)


if __name__ == "__main__":
    main()
