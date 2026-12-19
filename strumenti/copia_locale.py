"""Copia locale dei dati della Camera (XIX) in Oxigraph, per quando l'endpoint non è disponibile.

  python strumenti/scarica_dump.py                        # 1. gli zip in data/dump/
  python strumenti/adesioni.py CARTELLA_CAMERA            # 2. data/adesioni_xix.csv
  python strumenti/copia_locale.py CARTELLA_CAMERA        # 3. ricostruisce data/copia_locale/ (~4 minuti)

CARTELLA_CAMERA è quella di votazioniGraph con votazioni.csv e voti_deputati.csv. Cosa non viene dai dump:
- i voti individuali, dal CSV (manca dc:description, cioè il motivo di chi non ha votato);
- le votazioni assenti dal dump (176, novembre 2024), dal CSV;
- le adesioni ai gruppi, ricostruite da strumenti/adesioni.py.
Gli IRI di voti e adesioni sono costruiti da noi. I nodi anonimi dei dump, che non sono descritti da
nessuna parte, diventano <nodeID://...> come li stampa Virtuoso.
"""
import csv
import glob
import io
import os
import re
import shutil
import sys
import time
import zipfile

from pyoxigraph import Literal, NamedNode, Quad, RdfFormat, Store

RADICE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DUMP = os.path.join(RADICE, "data", "dump")
COPIA = os.path.join(RADICE, "data", "copia_locale")
OCD = "http://dati.camera.it/ocd/"
RDF = "http://www.w3.org/1999/02/22-rdf-syntax-ns#"


class Flusso(io.RawIOBase):
    """Presenta un generatore di blocchi di byte come file leggibile (niente file intermedi)."""

    def __init__(self, blocchi):
        self.blocchi, self.resto = iter(blocchi), b""

    def readable(self):
        return True

    def read(self, n=-1):
        while not self.resto:
            try:
                self.resto = next(self.blocchi)
            except StopIteration:
                return b""
        if n is None or n < 0:
            n = len(self.resto)
        out, self.resto = self.resto[:n], self.resto[n:]
        return out

    def readinto(self, b):
        d = self.read(len(b))
        b[:len(d)] = d
        return len(d)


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
        for votazione, _data, dep, voto, gruppo in list_senza_intestazione(f):
            s = f"<{OCD}voto.rdf/{votazione}_{dep}>"
            righe.append(
                f"{s} <http://www.w3.org/1999/02/22-rdf-syntax-ns#type> <{OCD}voto> .\n"
                f"{s} <{OCD}rif_votazione> <{OCD}votazione.rdf/{votazione}> .\n"
                f"{s} <{OCD}rif_deputato> <{OCD}deputato.rdf/{dep}> .\n"
                f'{s} <http://purl.org/dc/elements/1.1/type> "{voto}" .\n'
                f'{s} <{OCD}siglaGruppo> "{gruppo}" .\n')
            n += 1
            if len(righe) == 5000:
                yield "".join(righe).encode("utf-8")
                righe = []
    yield "".join(righe).encode("utf-8")
    print(f"voti letti: {n:,}", flush=True)


def list_senza_intestazione(f):
    r = csv.reader(f)
    attese = ["votazione_id", "data", "deputato_id", "voto", "gruppo"]
    if next(r) != attese:
        sys.exit(f"colonne inattese nel CSV, servono {attese}")
    return r


def triple_votazioni(cartella, presenti):
    """Le votazioni del CSV che mancano nel dump, con le stesse proprietà e gli stessi tipi."""
    dc, interi = "http://purl.org/dc/elements/1.1/", ("presenti", "votanti", "astenuti", "favorevoli", "contrari", "maggioranza",
                                                      "approvato", "votazioneFinale", "votazioneSegreta", "richiestaFiducia")
    n = 0
    with open(os.path.join(cartella, "votazioni.csv"), encoding="utf-8", newline="") as f:
        for v in csv.DictReader(f):
            if v["uri"] in presenti:
                continue
            s, n = NamedNode(v["uri"]), n + 1
            t = [(RDF + "type", NamedNode(OCD + "votazione")), (dc + "date", Literal(v["data"].replace("-", "")))]
            t += [(dc + k, Literal(v[k])) for k in ("title", "description", "type", "identifier", "relation") if v[k]]
            t += [("http://www.w3.org/2000/01/rdf-schema#label", Literal(v["label"]))]
            t += [(OCD + k, Literal(v[k], datatype=NamedNode("http://www.w3.org/2001/XMLSchema#integer"))) for k in interi if v[k]]
            t += [(OCD + k, NamedNode(v[k])) for k in ("rif_attoCamera", "rif_aic", "rif_seduta", "rif_assemblea", "rif_leg", "presiedutaDa")
                  if v[k].startswith("http")]
            yield from (Quad(s, NamedNode(p), o) for p, o in t)
    print(f"votazioni aggiunte dal CSV: {n}", flush=True)


def triple_adesioni():
    with open(os.path.join(RADICE, "data", "adesioni_xix.csv"), encoding="utf-8", newline="") as f:
        for i, a in enumerate(csv.DictReader(f)):
            s, d, g = (NamedNode(OCD + x) for x in (f"adesione.rdf/{a['deputato']}_{i}", f"deputato.rdf/{a['deputato']}", f"gruppoParlamentare.rdf/{a['gruppo']}"))
            yield Quad(d, NamedNode(OCD + "aderisce"), s)
            yield Quad(g, NamedNode(OCD + "siComponeDi"), s)
            yield Quad(s, NamedNode(OCD + "rif_gruppoParlamentare"), g)
            yield Quad(s, NamedNode(OCD + "startDate"), Literal(a["inizio"]))
            if a["fine"]:
                yield Quad(s, NamedNode(OCD + "endDate"), Literal(a["fine"]))


def carica_dump(store, t0):
    for p in sorted(glob.glob(os.path.join(DUMP, "*.zip"))):
        with zipfile.ZipFile(p) as z:
            for nome in z.namelist():
                with z.open(nome) as f:
                    if f.peek(8)[:8] == b"<rdf:RDF":
                        # votazione-19-2022/2023: tabelle riassuntive, già comprese in votazione-19
                        print(f"{nome}: non è un dump di triple, saltato", flush=True)
                        continue
                    conti = {"corrette": 0, "saltate": 0}
                    store.bulk_load(Flusso(righe_pulite(f, conti)), RdfFormat.N_TRIPLES, lenient=True)
                    print(f"{nome}: ok {conti} ({time.time() - t0:.0f} s)", flush=True)


def main():
    if len(sys.argv) != 2 or not os.path.isdir(sys.argv[1]):
        sys.exit(__doc__)
    cartella, nuova, t0 = sys.argv[1], COPIA + ".nuova", time.time()
    shutil.rmtree(nuova, ignore_errors=True)
    store = Store(nuova)
    carica_dump(store, t0)
    tipo, votazione = NamedNode(RDF + "type"), NamedNode(OCD + "votazione")
    presenti = {q.subject.value for q in store.quads_for_pattern(None, tipo, votazione)}
    store.extend(list(triple_votazioni(cartella, presenti)))
    store.extend(list(triple_adesioni()))
    store.bulk_load(Flusso(triple_voti(os.path.join(cartella, "voti_deputati.csv"))), RdfFormat.N_TRIPLES)
    store.optimize()
    store.flush()
    print(f"triple nella copia: {len(store):,} in {time.time() - t0:.0f} s", flush=True)
    del store
    shutil.rmtree(COPIA, ignore_errors=True)   # si sostituisce solo a caricamento riuscito
    os.rename(nuova, COPIA)


if __name__ == "__main__":
    main()
