"""Scarica da dati.camera.it i dump RDF della XIX legislatura (più le anagrafiche comuni).

Legge le pagine dei dataset, ne ricava i link /ocd/dump/*.rdf.zip e salva gli zip in
data/dump/. I file già presenti non si riscaricano. Una richiesta alla volta, con pausa.
"""
import os
import re
import subprocess
import sys
import time

BASE = "https://dati.camera.it"
DEST = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "dump")
# 5198-5205: natura atti, persone, luoghi, governi e membri di governo; 5208-5234: XIX legislatura
PAGINE = [5198, 5199, 5202, 5203, 5204, 5205, *range(5208, 5235)]
MAX_BYTE = 300_000_000


def curl(url, *opzioni, tempo=30):
    r = subprocess.run(["curl", "-sSfL", "-m", str(tempo), "--retry", "2", "-A", "Mozilla/5.0 (compatible; research-client)",
                        "--proto", "=https", *opzioni, url], capture_output=True)
    time.sleep(0.5)
    return r.returncode, r.stdout, r.stderr.decode("utf-8", "replace").strip()


def main():
    os.makedirs(DEST, exist_ok=True)
    falliti = []
    for n in PAGINE:
        cod, corpo, err = curl(f"{BASE}/dataset/{n}")
        link = sorted(set(re.findall(r'href="(?:https://dati\.camera\.it)?(/ocd/dump/[\w./-]+\.rdf\.zip)"', corpo.decode("utf-8", "replace"))))
        if cod or not link:
            falliti.append(n)
            print(f"{n}: nessun link ({err or 'pagina senza dump'})", flush=True)
            continue
        for u in link:
            p = os.path.join(DEST, os.path.basename(u))
            if os.path.exists(p):
                continue
            cod, _, err = curl(BASE + u, "--max-filesize", str(MAX_BYTE), "-o", p + ".tmp", tempo=600)
            if cod:
                falliti.append(n)
                print(f"{n}: {os.path.basename(u)} FALLITO {err}", flush=True)
                continue
            os.replace(p + ".tmp", p)
            print(f"{n}: {os.path.basename(u)} {os.path.getsize(p):,} byte", flush=True)
    print("pagine da riprovare:", falliti or "nessuna")
    sys.exit(bool(falliti))


if __name__ == "__main__":
    main()
