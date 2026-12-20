"""Ricostruisce le adesioni dei deputati ai gruppi (XIX), che nei dump sono citate ma non descritte.

Fonti, in ordine: i cambi di gruppo con date esatte già in cache (dall'endpoint, query del
template T26); per gli altri il gruppo con cui hanno votato (voti_deputati.csv di votazioniGraph).
Inizio = insediamento del gruppo o inizio del mandato; fine = fine del mandato, se è finito.
I cambi successivi all'ultima query in cache hanno come data il primo voto col nuovo gruppo.

    python copia_locale/adesioni.py CARTELLA_VOTI     # scrive data/adesioni_xix.csv e stampa i controlli

Il risultato è già in git: serve rilanciarlo solo con voti più recenti. Richiede cache/sparql/ (fuori da git).
"""
import collections
import csv
import glob
import json
import os
import re
import sys
import zipfile

RADICE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
USCITA = os.path.join(RADICE, "data", "adesioni_xix.csv")
SENZA_VOTI = {("LORENZO", "FONTANA"): "LEGA"}   # presidente della Camera: non vota mai


def dump(nome):
    """{soggetto: {proprietà: [valori]}} con i nomi abbreviati all'ultima parte dell'IRI."""
    out = collections.defaultdict(lambda: collections.defaultdict(list))
    with zipfile.ZipFile(os.path.join(RADICE, "data", "dump", nome + ".rdf.zip")) as z, z.open(z.namelist()[0]) as f:
        for riga in f:
            p = riga.decode("utf-8", "replace").rstrip().rstrip(".").split(None, 2)
            if len(p) == 3:
                s, pr = (x.strip("<>").split("/")[-1] for x in p[:2])
                out[s][pr].append(re.sub(r"\^\^<.*$", "", p[2].strip()).strip('"<>').split("/")[-1])
    return out


def cambi_in_cache():
    ultima = ("", [])
    for p in glob.glob(os.path.join(RADICE, "cache", "sparql", "*", "*.json")):
        with open(p, encoding="utf-8") as f:
            d = json.load(f)
        if d["colonne"] == ["nome", "cognome", "gruppo", "dal", "al"]:
            m = re.search(r'STR\(\?i\) <= "(\d{8})"', d["query"])
            if m and m[1] > ultima[0]:
                ultima = (m[1], d["righe"])
    out = collections.defaultdict(list)
    for nome, cognome, gruppo, dal, al in ultima[1]:
        out[nome, cognome].append([gruppo, dal, al])
    return ultima[0], out


def gruppi_dai_voti(percorso):
    """{deputato: [[sigla, prima data, ultima data], ...]} in ordine di data."""
    giorni = collections.defaultdict(dict)
    with open(percorso, encoding="utf-8", newline="") as f:
        r = csv.reader(f)
        next(r)
        for _, data, dep, _, sigla in r:
            giorni[dep][data.replace("-", "")] = sigla
    out = {}
    for dep, g in giorni.items():
        tratti = []
        for data in sorted(g):
            if not g[data].strip("-"):
                continue
            s = "MISTO" if g[data].startswith("M-") else g[data]
            if tratti and tratti[-1][0] == s:
                tratti[-1][2] = data
            else:
                tratti.append([s, data, data])
        out[dep] = tratti
    return out


def main():
    dep, gruppi, mandati = dump("deputato-19"), dump("gruppoParlamentare-19"), dump("mandatoCamera-19")
    sigla_gruppo = {g["alternative"][0]: k for k, g in gruppi.items()}
    inizio_gruppo = {g["alternative"][0]: g["startDate"][0] for g in gruppi.values()}
    fino_al, cambi = cambi_in_cache()
    voti = gruppi_dai_voti(os.path.join(sys.argv[1], "voti_deputati.csv"))
    # sigle dei voti -> sigle dei gruppi: si imparano da chi ha cambiato gruppo, poi per nome uguale
    traduci = {s: s for s in sigla_gruppo} | {"APERRE": "AZ-PER-RE", "IVICRE": "IV-CR", "AIV-RE": "AZ-PER-RE",
                                              "NM-M-C": "NM(N-C-U-I)M-CP", "NM-M": "NM(N-C-U-I)M-CP"}
    ignote = collections.Counter(s for t in voti.values() for s, _, _ in t if s not in traduci)
    righe, note = [], collections.Counter()
    for d, p in dep.items():
        nome = (p["firstName"][0], p["surname"][0])
        m = mandati[p["rif_mandatoCamera"][0]]
        inizio_m, fine_m = m["startDate"][0], (m.get("endDate") or [""])[0]
        tratti = []
        for s, a, b in voti.get(d, []):
            s = traduci.get(s, s)
            if tratti and tratti[-1][0] == s:
                tratti[-1][2] = b
            else:
                tratti.append([s, a, b])
        if nome in cambi:
            ad = [list(x) for x in cambi[nome]]
            note["da cache"] += 1
        elif tratti:
            s = tratti[0][0]
            ad = [[s, max(inizio_gruppo[s], inizio_m), ""]]
            note["un solo gruppo"] += 1
        elif nome in SENZA_VOTI:
            s = SENZA_VOTI[nome]
            ad = [[s, max(inizio_gruppo[s], inizio_m), ""]]
            note["gruppo indicato a mano"] += 1
        else:
            note["senza voti"] += 1
            print("senza voti:", nome, p["aderisce"], m["startDate"], fine_m)
            continue
        for s, a, _ in tratti:      # cambi successivi all'ultima query in cache
            if a > fino_al and s != ad[-1][0]:
                ad[-1][2] = a
                ad.append([s, a, ""])
                note["cambi recenti (data dal voto)"] += 1
                print("cambio recente:", nome, ad[-2:])
        if fine_m and not ad[-1][2]:
            ad[-1][2] = fine_m
        if nome not in cambi and len({s for s, _, _ in tratti if _ }) > 1 and len(ad) == 1:
            note["ATTENZIONE: i voti mostrano un cambio non in cache"] += 1
            print("da controllare:", nome, tratti)
        if len(ad) != len(p["aderisce"]):
            note["numero di adesioni diverso dal dump"] += 1
            print("numero diverso:", nome, "ricostruite", len(ad), "nel dump", len(p["aderisce"]), ad, "| voti:", tratti)
        righe += [[d, sigla_gruppo[s], s, a, b] for s, a, b in ad]
    with open(USCITA, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["deputato", "gruppo", "sigla", "inizio", "fine"])
        w.writerows(righe)
    conta = collections.Counter(r[2] for r in righe)
    print(dict(note), "| sigle ignote:", dict(ignote), "| cache fino al", fino_al)
    print("gruppo: ricostruite / nel dump", {s: (conta[s], len(gruppi[g]["siComponeDi"])) for s, g in sigla_gruppo.items()}, "totale", len(righe))


if __name__ == "__main__":
    main()
