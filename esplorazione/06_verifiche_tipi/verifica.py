"""Verifica dei percorsi nei dati per i tipi di domanda marcati 🔍 in docs/TIPI_DOMANDA.md.

Per ogni controllo esegue poche query leggere sulla XIX legislatura, con una pausa
tra l'una e l'altra (il firewall del sito non ama le raffiche), e scrive un report
in risultati/REPORT.md con le query usate e cosa restituiscono.

Uso (dalla radice della repo):
    python esplorazione/06_verifiche_tipi/verifica.py
    python esplorazione/06_verifiche_tipi/verifica.py --solo V05
"""
import argparse
import os
import sys
import time

QUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(os.path.dirname(QUI)))
from quorum.sparql import esegui, ErroreSparql, Troncato, stampa_tabella, B, D, G, R, X  # noqa: E402

L = "<http://dati.camera.it/ocd/legislatura.rdf/repubblica_19>"
PAUSA = 2.0


def proprieta_di(classe, filtro=f"ocd:rif_leg {L}", n=40):
    """Due passi (Virtuoso non ottimizza la sottoquery): campione di istanze, poi le loro proprietà."""
    return [
        f"SELECT DISTINCT ?s WHERE {{ ?s a ocd:{classe} ; {filtro} }} LIMIT {n}",
        "PROPRIETA",
    ]


CONTROLLI = [
    dict(id="V01", tipi="T34", titolo="Sedute: esistono per la XIX e hanno una data?",
         passi=proprieta_di("seduta") + [
             f"SELECT (COUNT(DISTINCT ?s) AS ?sedute_2025) WHERE {{ ?s a ocd:seduta ; ocd:rif_leg {L} ; dc:date ?d . FILTER(STRSTARTS(STR(?d), \"2025\")) }}"]),
    dict(id="V02", tipi="T42", titolo="Stato dell'iter degli atti",
         passi=proprieta_di("statoIter") + [
             f"SELECT (STR(?stato) AS ?stato) (COUNT(DISTINCT ?a) AS ?atti) WHERE {{ ?a a ocd:atto ; ocd:rif_leg {L} ; ocd:rif_statoIter ?si . ?si dc:title ?stato }} GROUP BY ?stato ORDER BY DESC(?atti) LIMIT 15"]),
    dict(id="V03", tipi="T43", titolo="Relatori degli atti (i relatori non hanno rif_leg: si parte dall'atto)",
         passi=[f"SELECT ?p (COUNT(DISTINCT ?r) AS ?n) (SAMPLE(?o) AS ?esempio) WHERE {{ {{ SELECT DISTINCT ?r WHERE {{ ?a a ocd:atto ; ocd:rif_leg {L} ; ocd:rif_relatore ?r }} LIMIT 30 }} ?r ?p ?o }} GROUP BY ?p"]),
    dict(id="V04", tipi="T44", titolo="Assegnazione degli atti alle commissioni",
         passi=proprieta_di("assegnazione")),
    dict(id="V05", tipi="T22 T49 T50 T74", titolo="Firmatari: a cosa puntano primo_firmatario e altro_firmatario nella XIX?",
         passi=[
             f"SELECT ?punta_a (COUNT(DISTINCT ?a) AS ?atti) WHERE {{ ?a a ocd:atto ; ocd:rif_leg {L} ; ocd:primo_firmatario ?f . BIND(STRBEFORE(STRAFTER(STR(?f), \"ocd/\"), \".rdf\") AS ?punta_a) }} GROUP BY ?punta_a",
             f"SELECT ?punta_a (COUNT(DISTINCT ?a) AS ?atti) WHERE {{ ?a a ocd:atto ; ocd:rif_leg {L} ; ocd:altro_firmatario ?f . BIND(STRBEFORE(STRAFTER(STR(?f), \"ocd/\"), \".rdf\") AS ?punta_a) }} GROUP BY ?punta_a",
             f"SELECT (STR(?c) AS ?cognome) (COUNT(DISTINCT ?a) AS ?proposte) WHERE {{ ?a a ocd:atto ; ocd:rif_leg {L} ; ocd:primo_firmatario ?d . ?d foaf:surname ?c }} GROUP BY ?c ORDER BY DESC(?proposte) LIMIT 5"]),
    dict(id="V06", tipi="T52 T69", titolo="Iniziativa degli atti (governo / parlamentare)",
         passi=[f"SELECT (STR(?i) AS ?iniziativa) (COUNT(DISTINCT ?a) AS ?atti) WHERE {{ ?a a ocd:atto ; ocd:rif_leg {L} ; ocd:iniziativa ?i }} GROUP BY ?i"]),
    dict(id="V07", tipi="T54", titolo="Leggi (ocd:legge) collegate alla XIX",
         passi=proprieta_di("legge")),
    dict(id="V08", tipi="T55 T56 T75", titolo="Membri del governo: collegati ai deputati?",
         passi=proprieta_di("membroGoverno")),
    dict(id="V09", tipi="T57 T73", titolo="Interrogazioni (ocd:aic): chi le presenta?",
         passi=proprieta_di("aic")),
    dict(id="V10", tipi="T66", titolo="Emendamenti: il firmatario è nella descrizione?",
         passi=[f"SELECT DISTINCT (STR(?desc) AS ?descrizione) WHERE {{ ?v a ocd:votazione ; dc:date \"20250312\" ; dc:type \"Emendamento\" ; dc:description ?desc }} LIMIT 10"]),
    dict(id="V11", tipi="T67", titolo="Interventi di un deputato nella XIX, con la data",
         passi=[f"SELECT (STR(?data) AS ?data) (STR(?t) AS ?discussione) WHERE {{ ?dep a ocd:deputato ; ocd:rif_leg {L} ; foaf:surname ?c . FILTER(LCASE(STR(?c)) = \"schlein\") ?in ocd:rif_deputato ?dep . ?dis ocd:rif_intervento ?in ; dc:date ?data ; dc:title ?t }} ORDER BY DESC(?data) LIMIT 5"]),
]


def esegui_controllo(c, report):
    print(f"\n{B}{'═' * 78}\n{c['id']} ({c['tipi']}) — {c['titolo']}{X}")
    report.append(f"\n## {c['id']} — {c['titolo']}\nTipi: {c['tipi']}\n")
    soggetti = []
    for q in c["passi"]:
        if q == "PROPRIETA":
            if not soggetti:
                print(f"   {R}nessuna istanza nella XIX{X}")
                report.append("**Nessuna istanza nella XIX.**\n")
                continue
            vals = " ".join(f"<{s}>" for s in soggetti)
            q = f"SELECT ?p (COUNT(DISTINCT ?s) AS ?n) (SAMPLE(?o) AS ?esempio) WHERE {{ VALUES ?s {{ {vals} }} ?s ?p ?o }} GROUP BY ?p ORDER BY DESC(?n)"
            mostra = "(proprietà di un campione delle istanze precedenti)"
        else:
            mostra = q
        t0 = time.time()
        try:
            col, righe = esegui(q, timeout=90)
        except (ErroreSparql, Troncato) as e:
            print(f"   {R}ERRORE: {str(e)[:200]}{X}")
            report.append(f"```sparql\n{mostra}\n```\n**Errore:** `{str(e)[:200]}`\n")
            time.sleep(PAUSA)
            continue
        print(f"   {G}✓ {len(righe)} righe in {time.time() - t0:.1f}s{X}")
        stampa_tabella(col, righe, max_righe=12)
        if q.startswith("SELECT DISTINCT ?s WHERE"):
            soggetti = [r[0] for r in righe]
            report.append(f"Campione: {len(righe)} istanze.\n")
        else:
            report.append(f"```sparql\n{mostra}\n```\n\n| " + " | ".join(col) + " |\n|" + "---|" * len(col) + "\n")
            for r in righe[:15]:
                report.append("| " + " | ".join(v.replace("|", "/").replace("\n", " ")[:80] for v in r) + " |\n")
        time.sleep(PAUSA)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--solo", help="esegue solo questo controllo (es. V05)")
    a = ap.parse_args()
    scelti = [c for c in CONTROLLI if not a.solo or c["id"] == a.solo]
    report = ["# Verifica dei percorsi per i tipi 🔍\n",
              f"Eseguita il {time.strftime('%Y-%m-%d %H:%M')}. Legislatura XIX.\n"]
    for c in scelti:
        esegui_controllo(c, report)
    os.makedirs(os.path.join(QUI, "risultati"), exist_ok=True)
    nome = f"REPORT_{a.solo}.md" if a.solo else "REPORT.md"
    with open(os.path.join(QUI, "risultati", nome), "w", encoding="utf-8") as f:
        f.writelines(report)
    print(f"\n{B}Report in esplorazione/06_verifiche_tipi/risultati/{nome}{X}")


if __name__ == "__main__":
    main()
