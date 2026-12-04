"""Fase 1 — Tour guidato dei dati della Camera (XIX legislatura).

Esegue una serie di query SPARQL commentate, dalla più semplice alla più
complessa, e mostra a terminale cosa restituiscono. Ogni passo spiega
un concetto del database che il modello dovrà imparare.

I risultati di ogni passo vengono salvati in data/fase1/NN_nome.csv
e le query in data/fase1/NN_nome.rq, così puoi rileggerle e modificarle.

Uso:
    .venv/bin/python scripts/fase1_tour_xix.py            # tutti i passi
    .venv/bin/python scripts/fase1_tour_xix.py --passo 3  # solo un passo
"""
import argparse
import csv
import os
import sys
import textwrap
import time

sys.path.insert(0, os.path.dirname(__file__))
from sparql_client import esegui, ErroreSparql, Troncato, PREFISSI  # noqa: E402

RADICE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(RADICE, "data", "fase1")
LEG = "<http://dati.camera.it/ocd/legislatura.rdf/repubblica_19>"

# colori ANSI per il terminale
B, D, G, Y, R, X = "\033[1m", "\033[2m", "\033[32m", "\033[33m", "\033[31m", "\033[0m"

PASSI = [
    dict(
        nome="conta_votazioni",
        titolo="Quante votazioni elettroniche ci sono nella XIX legislatura?",
        spiega="""Ogni votazione d'Aula è una risorsa di tipo ocd:votazione.
        ocd:rif_leg la collega alla legislatura. È la query più semplice possibile:
        filtro per tipo + legislatura e conto.
        Nota COUNT(DISTINCT ?v) e non COUNT(?v): alcune triple sono caricate
        in due grafi dell'endpoint, e senza DISTINCT verrebbero contate due volte.
        È l'insidia più subdola del database: la ritroverai in tutto il tour.""",
        query=f"""SELECT (COUNT(DISTINCT ?v) AS ?n_votazioni) WHERE {{
  ?v a ocd:votazione ; ocd:rif_leg {LEG} .
}}""",
    ),
    dict(
        nome="una_votazione",
        titolo="Com'è fatta una votazione? (l'ultima votazione finale approvata)",
        spiega="""Prendiamo una votazione e guardiamo le sue proprietà.
        INSIDIA: dc:date è una STRINGA "AAAAMMGG", non una data vera.
        Per ordinare va bene (l'ordine alfabetico coincide con quello cronologico),
        ma per filtrare per anno serve STRSTARTS(?data, "2025").
        INSIDIA: anche favorevoli/contrari sono stringhe: per confrontarle
        serve xsd:integer(?favorevoli).""",
        query=f"""SELECT * WHERE {{
  {{ SELECT DISTINCT ?data ?titolo ?descrizione ?favorevoli ?contrari ?astenuti ?v WHERE {{
      ?v a ocd:votazione ; ocd:rif_leg {LEG} ;
         ocd:votazioneFinale 1 ; ocd:approvato 1 ;
         dc:date ?data ; dc:title ?titolo ; dc:description ?descrizione ;
         ocd:favorevoli ?favorevoli ; ocd:contrari ?contrari ; ocd:astenuti ?astenuti .
  }} }}
}} ORDER BY DESC(?data) LIMIT 5""",
    ),
    dict(
        nome="tipi_votazione",
        titolo="Che tipi di votazione esistono? (dc:type)",
        spiega="""Le domande degli utenti diranno "emendamenti", "voto finale",
        "fiducia"... Il modello deve sapere quali valori esistono davvero
        nel campo dc:type, altrimenti scrive filtri che non trovano nulla.""",
        query=f"""SELECT ?tipo (COUNT(DISTINCT ?v) AS ?n) WHERE {{
  ?v a ocd:votazione ; ocd:rif_leg {LEG} ; dc:type ?tipo .
}} GROUP BY ?tipo ORDER BY DESC(?n)""",
    ),
    dict(
        nome="gruppi_xix",
        titolo="Quali gruppi parlamentari ci sono nella XIX?",
        spiega="""I gruppi sono ocd:gruppoParlamentare. dcterms:alternative è la sigla
        (FDI, PD-IDP, M5S...): è ciò che gli utenti scrivono, mentre il nome
        completo in rdfs:label contiene anche le date. Il modello dovrà
        mappare "Fratelli d'Italia" → la sigla o il nome giusto.""",
        query=f"""PREFIX dcterms: <http://purl.org/dc/terms/>
SELECT * WHERE {{
  {{ SELECT DISTINCT ?sigla ?nome ?inizio ?fine ?g WHERE {{
      ?g a ocd:gruppoParlamentare ; ocd:rif_leg {LEG} ; rdfs:label ?nome .
      OPTIONAL {{ ?g dcterms:alternative ?sigla }}
      OPTIONAL {{ ?g ocd:startDate ?inizio }}
      OPTIONAL {{ ?g ocd:endDate ?fine }}
  }} }}
}} ORDER BY ?sigla""",
    ),
    dict(
        nome="voti_una_votazione",
        titolo="Come si legge il voto dei singoli deputati? (ocd:voto)",
        spiega="""Ogni voto individuale è una risorsa ocd:voto che collega
        deputato (ocd:rif_deputato) e votazione (ocd:rif_votazione), con il
        tipo di voto in dc:type e la sigla del gruppo in ocd:siglaGruppo.
        Qui contiamo i voti per gruppo e tipo nell'ultima votazione finale:
        è la base di domande come "come ha votato il PD sulla legge X?".""",
        query=f"""SELECT ?gruppo ?voto (COUNT(DISTINCT ?x) AS ?n) WHERE {{
  {{ SELECT ?v WHERE {{
       ?v a ocd:votazione ; ocd:rif_leg {LEG} ; ocd:votazioneFinale 1 ; dc:date ?d .
     }} ORDER BY DESC(?d) LIMIT 1 }}
  ?x ocd:rif_votazione ?v ; dc:type ?voto .
  OPTIONAL {{ ?x ocd:siglaGruppo ?gruppo }}
}} GROUP BY ?gruppo ?voto ORDER BY ?gruppo ?voto""",
    ),
    dict(
        nome="nomi_maiuscoli",
        titolo="INSIDIA: i nomi sono in MAIUSCOLO",
        spiega="""foaf:surname contiene "SCHLEIN", non "Schlein". Un filtro
        ?cognome = "Schlein" non trova nulla. Serve un confronto che ignori
        maiuscole/minuscole: LCASE(?cognome) = "schlein" (o UCASE).""",
        query=f"""SELECT DISTINCT ?nome ?cognome ?genere ?d WHERE {{
  ?d a ocd:deputato ; ocd:rif_leg {LEG} ;
     foaf:firstName ?nome ; foaf:surname ?cognome .
  OPTIONAL {{ ?d foaf:gender ?genere }}
  FILTER(LCASE(STR(?cognome)) IN ("schlein", "meloni", "conte"))
}}""",
    ),
    dict(
        nome="stessa_persona_piu_legislature",
        titolo="INSIDIA: la stessa persona ha un URI diverso per ogni legislatura",
        spiega="""Il deputato è identificato come d<ID-persona>_<legislatura>,
        es. .../deputato.rdf/d107435_19. Lo stesso politico nella XVIII ha un
        altro URI. Per domande "di carriera" bisogna togliere il filtro sulla
        legislatura e raggruppare per persona (stesso numero nell'URI).
        INSIDIA BONUS: molte triple sono caricate in più grafi, quindi le righe
        escono DOPPIE. E su questo server (Virtuoso) "SELECT DISTINCT ... ORDER BY"
        a volte NON toglie i doppioni: la forma affidabile è fare DISTINCT in una
        sottoquery e ordinare fuori, come qui sotto. Conseguenza per la
        valutazione: confronteremo i risultati come INSIEMI, non riga per riga.""",
        query="""SELECT * WHERE {
  { SELECT DISTINCT ?legislatura ?nome ?cognome ?d WHERE {
      ?d a ocd:deputato ; foaf:surname ?cognome ; foaf:firstName ?nome ;
         ocd:rif_leg ?legislatura .
      FILTER(LCASE(STR(?cognome)) = "meloni" && LCASE(STR(?nome)) = "giorgia")
  } }
} ORDER BY ?legislatura""",
    ),
    dict(
        nome="adesione_gruppi",
        titolo="INSIDIA: l'appartenenza ai gruppi passa da nodi anonimi",
        spiega="""Un deputato non punta direttamente al gruppo: ocd:aderisce
        porta a un nodo anonimo (blank node) che contiene il gruppo e le date
        di adesione. Serve per chi ha CAMBIATO gruppo durante la legislatura.
        Sono le query più difficili per il modello: due salti invece di uno.""",
        query=f"""SELECT * WHERE {{
  {{ SELECT DISTINCT ?cognome ?nome ?gruppo ?da ?a WHERE {{
      ?d a ocd:deputato ; ocd:rif_leg {LEG} ;
         foaf:surname ?cognome ; foaf:firstName ?nome ;
         ocd:aderisce ?ad .
      ?ad ocd:rif_gruppoParlamentare ?g .
      ?g rdfs:label ?gruppo .
      OPTIONAL {{ ?ad ocd:startDate ?da }}
      OPTIONAL {{ ?ad ocd:endDate ?a }}
  }} }}
}} ORDER BY ?cognome ?da LIMIT 40""",
    ),
]


def stampa_tabella(colonne, righe, max_righe=15, larghezza=38):
    if not righe:
        print(f"   {Y}(nessun risultato){X}")
        return
    def corto(s):
        s = s.replace("\n", " ").strip()
        s = s.replace("http://dati.camera.it/ocd/", "ocd:")
        return s if len(s) <= larghezza else s[: larghezza - 1] + "…"
    larg = [max(len(c), *(len(corto(r[i])) for r in righe[:max_righe])) for i, c in enumerate(colonne)]
    print("   " + B + " │ ".join(c.ljust(w) for c, w in zip(colonne, larg)) + X)
    print("   " + "─┼─".join("─" * w for w in larg))
    for r in righe[:max_righe]:
        print("   " + " │ ".join(corto(v).ljust(w) for v, w in zip(r, larg)))
    if len(righe) > max_righe:
        print(f"   {D}… altre {len(righe) - max_righe} righe nel CSV{X}")


def esegui_passo(i, p):
    print(f"\n{B}{'═' * 78}\nPasso {i}/{len(PASSI)} — {p['titolo']}{X}")
    print(D + textwrap.indent(textwrap.dedent(p["spiega"]).strip(), "   ") + X)
    print(f"\n{Y}   Query SPARQL:{X}")
    print(textwrap.indent(p["query"], "   "))
    base = os.path.join(OUT, f"{i:02d}_{p['nome']}")
    with open(base + ".rq", "w", encoding="utf-8") as f:
        f.write(PREFISSI + p["query"] + "\n")
    t0 = time.time()
    print(f"\n   {D}eseguo...{X}", end="", flush=True)
    try:
        col, righe = esegui(p["query"], timeout=120)
    except (ErroreSparql, Troncato) as e:
        print(f"\r   {R}ERRORE: {str(e)[:300]}{X}")
        return False
    print(f"\r   {G}✓ {len(righe)} righe in {time.time() - t0:.1f}s{X}\n")
    stampa_tabella(col, righe)
    with open(base + ".csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(col)
        w.writerows(righe)
    return True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--passo", type=int, help="esegue solo questo passo (1-%d)" % len(PASSI))
    args = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)
    scelti = [(args.passo, PASSI[args.passo - 1])] if args.passo else list(enumerate(PASSI, 1))
    ok = sum(esegui_passo(i, p) for i, p in scelti)
    print(f"\n{B}Fatto: {ok}/{len(scelti)} passi riusciti.{X} Query e risultati in data/fase1/")


if __name__ == "__main__":
    main()
