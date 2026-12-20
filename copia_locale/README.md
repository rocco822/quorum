# Copia locale dei dati

L'endpoint della Camera è sospeso, con riapertura annunciata entro il 25 gennaio 2027. Per eseguire le query senza, si
caricano gli stessi dati in un Virtuoso locale, il motore che usa anche la Camera. Il perché delle scelte è in D35
(`docs/DECISIONI.md`).

```
brew install virtuoso
python copia_locale/scarica_dump.py              # dump RDF da dati.camera.it (~105 MB) in data/dump/
python copia_locale/prepara.py CARTELLA_VOTI     # file da caricare, in data/virtuoso/carico/
python copia_locale/virtuoso.py avvia            # http://127.0.0.1:8890/sparql, solo da questo computer
python copia_locale/virtuoso.py carica           # 48 milioni di triple, ~1 minuto, una volta sola
python copia_locale/verifica.py                  # query gold: 911 su 1.023 uguali all'endpoint
python copia_locale/virtuoso.py ferma
```

Dopo il caricamento `data/virtuoso/carico/` si può cancellare; a regime la copia occupa circa 1,5 GB.

- **`CARTELLA_VOTI`** contiene `votazioni.csv` e `voti_deputati.csv`, scaricati dall'endpoint prima della
  sospensione (progetto votazioniGraph). Nei dump i voti individuali non ci sono, e i due file non sono nella repo.
- **`data/adesioni_xix.csv`** è l'appartenenza dei deputati ai gruppi, che nei dump è citata ma non descritta.
  L'ha ricostruita `adesioni.py`; è già in git.
- **I dump cambiano nel tempo:** quelli di oggi possono dare una copia un po' diversa da quella dei risultati.
