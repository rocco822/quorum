# Esplorazione

Materiale delle prime fasi: serve a capire i dati e a verificare che la catena
funzioni. Non fa parte della pipeline finale, ma resta come documentazione.

| cartella | cosa contiene | comando |
|---|---|---|
| `01_schema/` | catalogo delle proprietà di 21 classi OCD (`risultati/SCHEMA.md`) | `python esplorazione/01_schema/esplora_schema.py` |
| `02_tour_xix/` | tour guidato in 8 passi dei dati della XIX legislatura, con le insidie | `python esplorazione/02_tour_xix/tour_xix.py` |
| `03_prova_lora/` | smoke test del LoRA su Ministral 3 3B con 20 coppie gold | `python esplorazione/03_prova_lora/prova_lora.py` |
| `04_verifiche_domande/` | query per verificare i dati dietro le domande proposte (titoli di studio, incarichi, interventi) | `python strumenti/sparql.py esplorazione/04_verifiche_domande/<file>.rq` |
| `05_date_veloci/` | come filtrare per data senza andare in timeout (partire dall'entità più selettiva) | `python strumenti/sparql.py esplorazione/05_date_veloci/<file>.rq` |
| `06_verifiche_tipi/` | verifica sui dati di ogni tipo di domanda proposto, con i report | `python esplorazione/06_verifiche_tipi/verifica.py` |
| `07_dettagli_template/` | query di supporto alla scrittura dei template (iter, organi, cariche, ministri) | `python strumenti/sparql.py esplorazione/07_dettagli_template/<file>.rq` |
| `08_scelta_insegnanti/` | Small 4 vs Large 4 vs GLM 5.3 sulle riformulazioni: metriche automatiche e valutazione alla cieca (D31) | `python esplorazione/08_scelta_insegnanti/prova_insegnanti.py metriche` |

I comandi vanno lanciati dalla radice della repo, con l'ambiente attivo
(`source .venv/bin/activate`).

## Cosa abbiamo imparato

**Dati (dati.camera.it, Virtuoso)**
- Le votazioni sono solo della Camera; il Senato è su un altro endpoint.
- Date e numeri sono stringhe: `STRSTARTS(STR(?d), "2025")`, `xsd:integer(?n)`.
- Nomi in MAIUSCOLO: `LCASE(STR(?cognome)) = "schlein"`.
- Un deputato ha un URI diverso per ogni legislatura (`d302103_19`, `d302103_18`...).
- L'appartenenza ai gruppi passa da nodi anonimi (`ocd:aderisce`).
- Le componenti del gruppo Misto hanno sigle `M-...`.
- Molte triple sono caricate due volte. Regola per le query gold:
  - contare: `COUNT(DISTINCT ?x)`
  - restituire testi: `SELECT DISTINCT (STR(?x) AS ?y)` — DISTINCT da solo non basta
  - ordinare: DISTINCT in una sottoquery, `ORDER BY` fuori
- Le query globali (su tutte le classi) vanno in timeout: limitare sempre alla legislatura.

**Training (Ministral 3 3B, bf16, MLX)**
- 24,7 M parametri addestrabili su 3,43 G (0,72%) con rank 16 su tutti gli strati lineari.
- `scale` in MLX è α/r: con `scale=10` (α=160) la loss esplode; con `scale=32/r` scende liscia.
- Picco di memoria ~13 GB; ~180 token/s in training.
- Il tokenizer va caricato con `fix_mistral_regex=True`.

**Insegnanti (riformulazioni)**
- Small 4 sbaglia il 4% delle riformulazioni: soprattutto "lo scorso anno" → "2023", un fatto inventato.
- Large 4 e GLM 5.3: zero errori di senso, stesso voto alla cieca; GLM costa un quarto ed è 8 volte più veloce.
- Il voto alla cieca e il controllo automatico vedono errori diversi: servono entrambi.
- Con 16 esempi il modello impara la *forma* delle query ma non i *contenuti*
  (sigle dei gruppi, formati delle date, valori di `dc:type`): servono al dataset vero.
