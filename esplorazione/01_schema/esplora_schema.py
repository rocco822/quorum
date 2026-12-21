"""Fase 1: esplora lo schema (ontologia OCD) dell'endpoint SPARQL della Camera.

Per ogni classe rilevante prende un campione di istanze e conta quali
proprietà hanno, con un valore di esempio. Scrive un report in
risultati/SCHEMA.md e i CSV grezzi in risultati/.

Uso:  python esplorazione/01_schema/esplora_schema.py
"""
import csv
import os
import sys

QUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(os.path.dirname(QUI)))  # radice della repo
from quorum.sparql import esegui, ErroreSparql, Troncato  # noqa: E402

OUT = os.path.join(QUI, "risultati")
os.makedirs(OUT, exist_ok=True)

CLASSI = [
    "votazione", "voto", "deputato", "persona", "mandatoCamera", "gruppoParlamentare",
    "adesioneGruppo", "organo", "membroOrgano", "atto", "statoIter", "seduta",
    "legislatura", "legge", "intervento", "dibattito", "discussione",
    "aic", "membroGoverno", "incarico", "elezione",
]
CAMPIONE = 300


def scrivi_csv(nome, colonne, righe):
    with open(os.path.join(OUT, nome), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(colonne)
        w.writerows(righe)


def main():
    report = ["# Schema dati.camera.it (campione)\n",
              f"Campione di {CAMPIONE} istanze per classe, tra le più recenti se possibile.\n"]

    # 1) le query sull'elenco globale delle classi vanno in timeout:
    #    si prova direttamente ogni classe della lista (se non esiste, il campione è vuoto)
    presenti = set(CLASSI)

    # 2) proprietà per classe
    for cl in CLASSI:
        if cl not in presenti:
            report.append(f"\n## ocd:{cl}\n_classe non presente_\n")
            continue
        q = f"""SELECT ?p (COUNT(*) AS ?n) (SAMPLE(?o) AS ?esempio) WHERE {{
          {{ SELECT ?s WHERE {{ ?s a ocd:{cl} }} LIMIT {CAMPIONE} }}
          ?s ?p ?o }} GROUP BY ?p ORDER BY DESC(?n)"""
        try:
            col, righe = esegui(q, timeout=180)
        except (ErroreSparql, Troncato) as e:
            report.append(f"\n## ocd:{cl}\n_errore: {str(e)[:200]}_\n")
            print(f"[{cl}] errore: {e}", flush=True)
            continue
        if not righe:
            report.append(f"\n## ocd:{cl}\n_nessuna istanza_\n")
            print(f"[{cl}] nessuna istanza", flush=True)
            continue
        scrivi_csv(f"proprieta_{cl}.csv", col, righe)
        report.append(f"\n## ocd:{cl}\n\n| proprietà | n (su {CAMPIONE}) | esempio |\n|---|---|---|\n")
        for p, n, es in righe:
            es = es.replace("|", "\\|").replace("\n", " ")[:90]
            report.append(f"| `{p}` | {n} | {es} |\n")
        print(f"[{cl}] {len(righe)} proprietà", flush=True)

    with open(os.path.join(OUT, "SCHEMA.md"), "w", encoding="utf-8") as f:
        f.writelines(report)
    print("Report scritto in", os.path.join(OUT, "SCHEMA.md"))


if __name__ == "__main__":
    main()
