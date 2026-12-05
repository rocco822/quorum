"""Generatori di valori per i segnaposto dei template.

Ogni generatore restituisce un dizionario con:
- "testo": come il valore appare nella DOMANDA (in italiano, con varianti)
- gli altri campi: cosa serve alla QUERY gold (prefissi di data, sigle, filtri...)

I valori veri (gruppi, deputati) arrivano dal database tramite la cache, una volta sola.
Tutto è guidato da un random.Random, così con lo stesso seed si ottengono gli stessi esempi.
"""
import datetime as dt
import html
import os
import re

import yaml

from quorum.cache import esegui_con_cache

RADICE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LEG = "<http://dati.camera.it/ocd/legislatura.rdf/repubblica_19>"
INIZIO_LEG = dt.date(2022, 10, 13)

MESI = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio",
        "agosto", "settembre", "ottobre", "novembre", "dicembre"]


# ─────────────────────────── data di riferimento (D8) ───────────────────────────

def data_riferimento_casuale(rng, fine=None):
    """Una "data di oggi" casuale dentro la legislatura (almeno 3 mesi dopo l'inizio)."""
    fine = fine or dt.date.today()
    inizio = INIZIO_LEG + dt.timedelta(days=90)
    return inizio + dt.timedelta(days=rng.randrange((fine - inizio).days + 1))


# ─────────────────────────────────── periodo ───────────────────────────────────

def _mese_precedente(d):
    primo = d.replace(day=1)
    return (primo - dt.timedelta(days=1)).replace(day=1)


def _fine_mese(anno, mese):
    return (dt.date(anno, mese, 28) + dt.timedelta(days=4)).replace(day=1) - dt.timedelta(days=1)


def periodo(rng, oggi, forme=("anno", "mese", "relativo", "legislatura")):
    """Un periodo di tempo. Campi: testo, prefisso, forma, filtro.

    `filtro` è la riga FILTER da mettere nella query gold, sulla variabile ?d (data AAAAMMGG).
    Se il periodo arriva oltre "oggi" (es. "quest'anno"), il filtro taglia anche a oggi:
    nel mondo della domanda le votazioni successive non esistono ancora (D8).
    """
    forma = rng.choice(list(forme))
    if forma == "anno":
        anno = rng.randint(INIZIO_LEG.year, oggi.year)
        testo = rng.choice([f"nel {anno}", f"durante il {anno}", f"nel corso del {anno}"])
        prefisso, fine = f"{anno}", dt.date(anno, 12, 31)
    elif forma == "mese":
        mesi = (oggi.year - INIZIO_LEG.year) * 12 + oggi.month - INIZIO_LEG.month
        d = INIZIO_LEG.replace(day=1)
        for _ in range(rng.randint(0, mesi)):
            d = (d + dt.timedelta(days=32)).replace(day=1)
        nome = MESI[d.month - 1]
        a = "ad" if nome[0] == "a" else "a"  # "ad aprile", "ad agosto"
        testo = rng.choice([f"{a} {nome} {d.year}", f"nel mese di {nome} {d.year}", f"{a} {nome} del {d.year}"])
        prefisso, fine = f"{d.year}{d.month:02d}", _fine_mese(d.year, d.month)
    elif forma == "relativo_mese":
        prec = _mese_precedente(oggi)
        opzioni = [(rng.choice(["questo mese", "nel mese corrente"]), f"{oggi.year}{oggi.month:02d}",
                    _fine_mese(oggi.year, oggi.month))]
        if prec >= INIZIO_LEG.replace(day=1):
            opzioni.append((rng.choice(["il mese scorso", "nel mese passato"]),
                            f"{prec.year}{prec.month:02d}", _fine_mese(prec.year, prec.month)))
        testo, prefisso, fine = rng.choice(opzioni)
    elif forma == "relativo":
        opzioni = [
            (rng.choice(["quest'anno", "nel corso di quest'anno", "nell'anno in corso"]),
             f"{oggi.year}", dt.date(oggi.year, 12, 31)),
            (rng.choice(["questo mese", "nel mese corrente", "in questo mese"]),
             f"{oggi.year}{oggi.month:02d}", _fine_mese(oggi.year, oggi.month)),
        ]
        prec = _mese_precedente(oggi)
        if prec >= INIZIO_LEG.replace(day=1):
            opzioni.append((rng.choice(["il mese scorso", "nel mese passato"]),
                            f"{prec.year}{prec.month:02d}", _fine_mese(prec.year, prec.month)))
        if oggi.year - 1 >= INIZIO_LEG.year:
            opzioni.append((rng.choice(["l'anno scorso", "lo scorso anno", "nell'anno precedente"]),
                            f"{oggi.year - 1}", dt.date(oggi.year - 1, 12, 31)))
        testo, prefisso, fine = rng.choice(opzioni)
    else:
        forma = "legislatura"
        testo = rng.choice(["in questa legislatura", "dall'inizio della legislatura",
                            "nella XIX legislatura", "in tutta la legislatura"])
        prefisso, fine = "", dt.date(9999, 12, 31)
    condizioni = []
    if prefisso:
        condizioni.append(f'STRSTARTS(STR(?d), "{prefisso}")')
    if fine > oggi:
        condizioni.append(f'STR(?d) <= "{oggi:%Y%m%d}"')
    filtro = f"FILTER({' && '.join(condizioni)})" if condizioni else ""
    # stessa condizione su altre variabili, per le query con sottoquery (?d0) o altre date (?da)
    return dict(forma=forma, testo=testo, prefisso=prefisso, filtro=filtro,
                filtro_d0=filtro.replace("?d)", "?d0)"), filtro_da=filtro.replace("?d)", "?da)"))


# ─────────────────────────────────── gruppo ───────────────────────────────────

_GRUPPI = None


def _carica_gruppi():
    global _GRUPPI
    if _GRUPPI is None:
        q = f"""SELECT ?sigla ?g (MIN(STR(?i)) AS ?inizio) (MAX(STR(?f)) AS ?fine) WHERE {{
  ?g a ocd:gruppoParlamentare ; ocd:rif_leg {LEG} ; <http://purl.org/dc/terms/alternative> ?s ;
     ocd:startDate ?i .
  OPTIONAL {{ ?g ocd:endDate ?f }}
  BIND(STR(?s) AS ?sigla)
}} GROUP BY ?sigla ?g"""
        _, righe, _ = esegui_con_cache(q)
        alias = yaml.safe_load(open(os.path.join(RADICE, "configs", "alias_gruppi.yaml"), encoding="utf-8"))
        mancanti = {r[0] for r in righe} - set(alias)
        if mancanti:
            raise ValueError(f"gruppi senza alias in configs/alias_gruppi.yaml: {mancanti}")
        _GRUPPI = [dict(sigla=s, uri=g, alias=alias[s], inizio=i, fine=f) for s, g, i, f in righe]
    return _GRUPPI


# articolo → preposizioni articolate (di, a, in, su, da)
_PREPOSIZIONI = {
    "il ": ("del ", "al ", "nel ", "sul ", "dal "),
    "lo ": ("dello ", "allo ", "nello ", "sullo ", "dallo "),
    "la ": ("della ", "alla ", "nella ", "sulla ", "dalla "),
    "l'": ("dell'", "all'", "nell'", "sull'", "dall'"),
    "i ": ("dei ", "ai ", "nei ", "sui ", "dai "),
    "gli ": ("degli ", "agli ", "negli ", "sugli ", "dagli "),
    "le ": ("delle ", "alle ", "nelle ", "sulle ", "dalle "),
}


def forme_con_preposizioni(nome):
    """'il PD' -> {testo: 'il PD', di: 'del PD', a: 'al PD', ...}; 'FdI' -> {di: 'di FdI', ...}."""
    for art, (di, a, in_, su, da) in _PREPOSIZIONI.items():
        if nome.startswith(art):
            resto = nome[len(art):]
            return dict(testo=nome, di=di + resto, a=a + resto, in_=in_ + resto, su=su + resto, da=da + resto)
    return dict(testo=nome, di="di " + nome, a="a " + nome, in_="in " + nome, su="su " + nome, da="da " + nome)


def gruppo(rng, oggi=None):
    """Un gruppo della XIX. Campi: testo, di, a, in_, su, da (forme del nome d'uso), sigla, uri."""
    o = f"{oggi:%Y%m%d}" if oggi else "99999999"
    esistenti = [g for g in _carica_gruppi() if g["inizio"] <= o and (not g["fine"] or g["fine"] > o)]
    g = rng.choice(esistenti)  # solo gruppi che esistono a "oggi" (es. IV-CR dal 20/11/2023)
    forme = forme_con_preposizioni(rng.choice(g["alias"]))
    # "del gruppo del PD", "del gruppo di FdI", "del gruppo Misto" (se l'alias è già "il gruppo ...")
    forme["del_gruppo"] = "del" + forme["testo"][2:] if forme["testo"].startswith("il gruppo") else "del gruppo " + forme["di"]
    forme["il_gruppo"] = "il" + forme["del_gruppo"][3:]  # "il gruppo del PD", "il gruppo Misto"
    return dict(**forme, sigla=g["sigla"], uri=g["uri"])


# ─────────────────────────────────── deputato ───────────────────────────────────

_DEPUTATI = None


def _titolo(s):
    """'DALLA CHIESA' -> 'Dalla Chiesa', "L'ABBATE" -> "L'Abbate"."""
    return " ".join(p[:2] + p[2:].lower() if p[1:2] == "'" else p.capitalize() for p in s.lower().split())


def _carica_deputati():
    global _DEPUTATI
    if _DEPUTATI is None:
        q = f"""SELECT DISTINCT (STR(?n) AS ?nome) (STR(?c) AS ?cognome) ?d WHERE {{
  ?d a ocd:deputato ; ocd:rif_leg {LEG} ; foaf:firstName ?n ; foaf:surname ?c .
}}"""
        _, righe, _ = esegui_con_cache(q)
        quanti = {}
        for _, c, _ in righe:
            quanti[c.lower()] = quanti.get(c.lower(), 0) + 1
        _DEPUTATI = [dict(nome=n, cognome=c, uri=d, cognome_unico=quanti[c.lower()] == 1) for n, c, d in righe]
    return _DEPUTATI


def deputato(rng, oggi=None, solo_nome_completo=False, senza_apostrofo=False):
    """Un deputato della XIX. Campi: testo, filtro (condizione SPARQL su ?nome e ?cognome), uri.

    Se nella domanda c'è solo il cognome, il filtro usa solo il cognome (e lo scegliamo solo
    se il cognome è unico nella legislatura): il modello non deve indovinare il nome.
    Convenzione: nella query gold le variabili si chiamano ?nome e ?cognome.
    """
    pool = _carica_deputati()
    if senza_apostrofo:  # nelle descrizioni gli apostrofi sono codificati due volte (F22)
        pool = [d for d in pool if "'" not in d["nome"] + d["cognome"]]
    dep = rng.choice(pool)
    nome, cognome = _titolo(dep["nome"]), _titolo(dep["cognome"])
    c, n = dep["cognome"].lower().replace('"', '\\"'), dep["nome"].lower().replace('"', '\\"')
    filtro_completo = f'LCASE(STR(?cognome)) = "{c}" && LCASE(STR(?nome)) = "{n}"'
    filtro_cognome = f'LCASE(STR(?cognome)) = "{c}"'
    forme = [(f"{nome} {cognome}", filtro_completo), (f"l'onorevole {nome} {cognome}", filtro_completo)]
    if dep["cognome_unico"] and not solo_nome_completo:  # su più legislature il cognome non basta
        forme += [(cognome, filtro_cognome), (f"l'onorevole {cognome}", filtro_cognome)]
    testo, filtro = rng.choice(forme)
    # "GIANASSI FEDERICO": come compare il firmatario nelle descrizioni degli emendamenti (F23)
    firma = f'{dep["cognome"]} {dep["nome"]}'.upper()
    # forme con preposizioni: "dell'onorevole Rossi", "di Mario Rossi" (come per i gruppi)
    return dict(**forme_con_preposizioni(testo), filtro=filtro, uri=dep["uri"], nome=nome, cognome=cognome, firma=firma)


def oggi_valori(oggi):
    """Il segnaposto speciale [[oggi.*]]: la data di riferimento del prompt."""
    return dict(data=f"{oggi:%Y%m%d}", testo=f"{oggi.day} {MESI[oggi.month - 1]} {oggi.year}")


# ─────────────────────────────────── genere ───────────────────────────────────

def genere(rng, oggi=None):
    """Donne o uomini. Campi: valore (per foaf:gender), quanti (accordo), nome (con varianti).

    Idea di Rocco (T08): un segnaposto invece di due template separati.
    """
    if rng.random() < 0.5:
        return dict(valore="female", quanti="Quante",
                    nome=rng.choice(["deputate", "donne deputate", "deputate donne", "donne"]))
    return dict(valore="male", quanti="Quanti",
                nome=rng.choice(["deputati uomini", "uomini deputati", "uomini"]))


# ─────────────────────────────── tipo di votazione ───────────────────────────────

# dc:type delle votazioni (esplorazione/02_tour_xix, passo 3) → come lo dice una persona
TIPI_VOTAZIONE = {
    "Emendamento": [("Quanti", "emendamenti")],
    "Ordine del Giorno": [("Quanti", "ordini del giorno")],
    "Articolo": [("Quanti", "articoli")],
    "Mozione": [("Quante", "mozioni")],
    "Risoluzione": [("Quante", "risoluzioni")],
    "Finale atto Camera": [("Quanti", "voti finali"), ("Quante", "votazioni finali sui provvedimenti")],
}


def tipo_votazione(rng, oggi=None):
    """Campi: valore (dc:type), testo (plurale: 'emendamenti'...), quanti ('Quanti'/'Quante')."""
    valore = rng.choice(list(TIPI_VOTAZIONE))
    quanti, testo = rng.choice(TIPI_VOTAZIONE[valore])
    return dict(valore=valore, testo=testo, quanti=quanti)


def caratteristica_votazione(rng, oggi=None):
    """Votazioni segrete / di fiducia / respinte. Campi: testo, condizione (tripla SPARQL su ?v)."""
    opzioni = [
        (["votazioni segrete", "votazioni a scrutinio segreto"], "?v ocd:votazioneSegreta 1 ."),
        (["votazioni di fiducia", "votazioni con la fiducia posta dal governo"], "?v ocd:richiestaFiducia 1 ."),
        (["votazioni respinte", "votazioni in cui la proposta è stata bocciata"], "?v ocd:approvato 0 ."),
        (["votazioni approvate"], "?v ocd:approvato 1 ."),
    ]
    testi, condizione = rng.choice(opzioni)
    return dict(testo=rng.choice(testi), condizione=condizione)


# ─────────────────────────────── giorno di seduta ───────────────────────────────

_GIORNI = None


def giorno_seduta(rng, oggi):
    """Un giorno in cui l'Aula ha votato, entro oggi. Campi: testo, data (AAAAMMGG)."""
    global _GIORNI
    if _GIORNI is None:
        q = f"""SELECT DISTINCT (STR(?d) AS ?data) WHERE {{
  ?v a ocd:votazione ; ocd:rif_leg {LEG} ; dc:date ?d .
}}"""
        _, righe, _ = esegui_con_cache(q)
        _GIORNI = sorted(r[0] for r in righe)
    candidati = [g for g in _GIORNI if g <= f"{oggi:%Y%m%d}"]
    g = rng.choice(candidati)
    d = dt.date(int(g[:4]), int(g[4:6]), int(g[6:]))
    testo = rng.choice([f"il {d.day} {MESI[d.month - 1]} {d.year}", f"nella seduta del {d.day} {MESI[d.month - 1]} {d.year}",
                        f"il {d.day}/{d.month}/{d.year}"])
    return dict(testo=testo, data=g)


# ─────────────────────────────────── regione ───────────────────────────────────

# circoscrizioni della XIX (dc:coverage dell'elezione) → regione e come si dice "in ..."
REGIONI = {
    "ABRUZZO": "in Abruzzo", "BASILICATA": "in Basilicata", "CALABRIA": "in Calabria",
    "CAMPANIA": "in Campania", "EMILIA-ROMAGNA": "in Emilia-Romagna", "FRIULI-VENEZIA GIULIA": "in Friuli-Venezia Giulia",
    "LAZIO": "nel Lazio", "LIGURIA": "in Liguria", "LOMBARDIA": "in Lombardia", "MARCHE": "nelle Marche",
    "MOLISE": "in Molise", "PIEMONTE": "in Piemonte", "PUGLIA": "in Puglia", "SARDEGNA": "in Sardegna",
    "SICILIA": "in Sicilia", "TOSCANA": "in Toscana", "TRENTINO-ALTO ADIGE": "in Trentino-Alto Adige",
    "UMBRIA": "in Umbria", "VALLE D'AOSTA": "in Valle d'Aosta", "VENETO": "in Veneto",
}


def regione(rng, oggi=None):
    """Una regione. Campi: testo ('in Lombardia', 'nel Lazio'), prefisso (inizio di dc:coverage)."""
    r = rng.choice(list(REGIONI))
    return dict(testo=REGIONI[r], prefisso=r, nome=r.title())


# ─────────────────────────────── ruolo nel gruppo ───────────────────────────────

def ruolo_gruppo(rng, oggi=None):
    """Presidente o tesoriere del gruppo. Campi: valore (ocd:ruolo), testo."""
    if rng.random() < 0.6:
        return dict(valore="PRESIDENTE", valore_minuscolo="presidente", testo=rng.choice(["il presidente", "il capogruppo"]))
    return dict(valore="TESORIERE", valore_minuscolo="tesoriere", testo="il tesoriere")


# ─────────────────────────────────── provvedimento ───────────────────────────────────
# Ricerca "ingenua" per parola chiave nel titolo (D12, D20): scegliamo una parola che
# compare nel titolo di UN SOLO atto della XIX, così la query gold trova esattamente quello.

_ATTI = None
_PAROLE_VUOTE = set("""disposizioni conversione decreto decreti legge leggi modifiche modifica materia
nonché nonche delega deleghe governo articolo articoli recante recanti urgenti urgente misure ratifica
esecuzione accordo accordi codice norme norma introduzione istituzione interventi intervento relativo
relativa relativi relative attuazione sostegno settore disciplina dell della delle degli nella nelle
favore contrasto materie testo unico generale nazionale nazionali disposizione legislativo legislativa
repubblica italiana italiano ministro ministero presidente consiglio europea europeo unione decorrenza
nonché semplificazione riordino concernente concernenti previsione bilancio finanziario finanziaria
sensi comma commi lettera numero ottobre novembre dicembre gennaio febbraio marzo aprile maggio giugno
luglio agosto settembre fatto firmato protocollo convenzione governi parte altra""".split())
_ACCENTI = {"à": "agrave", "è": "egrave", "é": "eacute", "ì": "igrave", "ò": "ograve", "ù": "ugrave"}


def _pulisci_titolo(t):
    t = html.unescape(html.unescape(t))
    return t.replace("\u201c", '"').replace("\u201d", '"').strip(' "')


def _regex_parola(parola):
    """'sanità' → 'sanit(à|&agrave;)' (D20): copre la lettera accentata scritta in HTML."""
    return "".join(f"({c}|&{_ACCENTI[c]};)" if c in _ACCENTI else c for c in parola)


def _carica_atti():
    global _ATTI
    if _ATTI is None:
        q_tutti = f"""SELECT DISTINCT ?a (STR(?t) AS ?titolo) (STR(?d) AS ?data) WHERE {{
  ?a a ocd:atto ; ocd:rif_leg {LEG} ; dc:title ?t ; dc:date ?d .
}}"""
        _, tutti, _ = esegui_con_cache(q_tutti)
        q_voto = f"""SELECT ?a (MAX(STR(?d)) AS ?data_voto) WHERE {{
  ?v a ocd:votazione ; ocd:rif_leg {LEG} ; ocd:votazioneFinale 1 ; ocd:rif_attoCamera ?a ; dc:date ?d .
}} GROUP BY ?a"""
        _, con_voto, _ = esegui_con_cache(q_voto)
        voto = dict(con_voto)
        titoli = {}
        for a, t, d in tutti:
            titoli.setdefault(a, (_pulisci_titolo(t), d))
        tutti_minuscoli = [t.lower() for t, _ in titoli.values()]
        _ATTI = []
        for a, (t, d) in titoli.items():
            parole = {w for w in re.findall(r"[a-zàèéìòù]{7,}", t.lower()) if w not in _PAROLE_VUOTE}
            uniche = sorted(w for w in parole if sum(w in x for x in tutti_minuscoli) == 1)
            if uniche:
                _ATTI.append(dict(uri=a, titolo=t, data=d, data_voto=voto.get(a), parole=uniche,
                                  decreto=t.lower().startswith("conversione in legge")))
    return _ATTI


def provvedimento(rng, oggi, con_voto_finale=False):
    """Un atto della XIX identificato da una parola chiave unica nel titolo.

    Campi: testo ('il decreto «flussi»'), regex (per REGEX sul titolo), parola, titolo, uri.
    Con con_voto_finale=True sceglie solo atti con un voto finale avvenuto entro oggi.
    """
    o = f"{oggi:%Y%m%d}"
    candidati = [a for a in _carica_atti() if a["data"] <= o and (not con_voto_finale or (a["data_voto"] and a["data_voto"] <= o))]
    a = rng.choice(candidati)
    parola = rng.choice(a["parole"])
    if a["decreto"]:
        nomi = ["il decreto", "il decreto-legge", "il dl"]
    else:
        nomi = ["il provvedimento", "la proposta di legge", "il testo", "l'atto"]
    testo = f"{rng.choice(nomi)} «{parola}»"
    return dict(**forme_con_preposizioni(testo), regex=_regex_parola(parola), parola=parola,
                titolo=a["titolo"], uri=a["uri"])


# ─────────────────────────────── classifiche ───────────────────────────────

def top_n(rng, oggi=None):
    """Quanti elementi in una classifica. Campi: n, testo_f ('le 5'), testo_m ('i 5')."""
    n = rng.choice([3, 5, 10])
    return dict(n=n, testo_f=f"le {n}", testo_m=f"i {n}")


def criterio_votazione(rng, oggi=None):
    """Per le classifiche di votazioni (T11). Campi: testo, espressione (su ?favorevoli ?contrari ?astenuti), ordine."""
    opzioni = [
        ("con più voti contrari", "?contrari", "DESC"),
        ("con più astenuti", "?astenuti", "DESC"),
        ("con il margine più stretto tra favorevoli e contrari", "ABS(?favorevoli - ?contrari)", "ASC"),
        ("con più voti favorevoli", "?favorevoli", "DESC"),
    ]
    testo, espressione, ordine = rng.choice(opzioni)
    return dict(testo=testo, espressione=espressione, ordine=ordine)


def estremo(rng, oggi=None):
    """Massimo o minimo. Campi: testo ('più'/'meno'), funzione (MAX/MIN)."""
    if rng.random() < 0.5:
        return dict(testo="più", funzione="MAX")
    return dict(testo="meno", funzione="MIN")


# ─────────────────────────────── titolo di studio / professione ───────────────────────────────
# REGEX su dc:description (testo libero, F11). "Ingegnere" = laurea in ingegneria (D13).
TITOLI_STUDIO = [
    ("laureati in giurisprudenza", "giurisprudenza"), ("laureati in economia", "economia"),
    ("laureati in scienze politiche", "scienze politiche"), ("laureati in medicina", "medicina"),
    ("laureati in lettere", "lettere"), ("laureati in filosofia", "filosofia"),
    ("ingegneri", "ingegner"), ("avvocati", "avvocat"), ("medici", "medic"),
    ("giornalisti", "giornalist"), ("imprenditori", "imprenditor"),
    ("insegnanti o professori", "insegnant|docent|professor"), ("commercialisti", "commercialist"),
    ("architetti", "architett"), ("notai", "notai"),
]


def titolo_studio(rng, oggi=None):
    """Campi: testo ('ingegneri', 'laureati in economia'), regex (su LCASE della descrizione)."""
    testo, regex = rng.choice(TITOLI_STUDIO)
    return dict(testo=testo, regex=regex)


# ─────────────────────────────── elezioni ───────────────────────────────

def sistema_elettorale(rng, oggi=None):
    """Campi: valore (ocd:tipoElezione), testo."""
    if rng.random() < 0.5:
        return dict(valore="maggioritario", testo=rng.choice(["col maggioritario", "nei collegi uninominali"]))
    return dict(valore="proporzionale", testo=rng.choice(["col proporzionale", "nei collegi plurinominali"]))


# ─────────────────────────────── commissioni ───────────────────────────────
# Le 14 commissioni permanenti: (nome d'uso, pezzo dell'etichetta ufficiale dopo "COMMISSIONE (")
COMMISSIONI = [
    ("Affari costituzionali", "AFFARI COSTITUZIONALI", "I"), ("Giustizia", "GIUSTIZIA", "II"),
    ("Esteri", "AFFARI ESTERI", "III"), ("Difesa", "DIFESA", "IV"), ("Bilancio", "BILANCIO", "V"),
    ("Finanze", "FINANZE", "VI"), ("Cultura", "CULTURA", "VII"), ("Ambiente", "AMBIENTE", "VIII"),
    ("Trasporti", "TRASPORTI", "IX"), ("Attività produttive", "ATTIVITA'", "X"),
    ("Lavoro", "LAVORO", "XI"), ("Affari sociali", "AFFARI SOCIALI", "XII"),
    ("Agricoltura", "AGRICOLTURA", "XIII"), ("Politiche dell'Unione europea", "POLITICHE DELL'UNIONE", "XIV"),
]


def commissione(rng, oggi=None):
    """Campi: testo ('la commissione Bilancio'), di, etichetta (pezzo per CONTAINS sull'rdfs:label)."""
    nome, etichetta, numero = rng.choice(COMMISSIONI)
    testo = rng.choice([f"la commissione {nome}", f"la {numero} Commissione", f"la commissione {nome} della Camera"])
    return dict(**forme_con_preposizioni(testo), etichetta=f"COMMISSIONE ({etichetta}")


def carica_commissione(rng, oggi=None):
    """Campi: valore (ocd:carica), testo (al plurale se sono più persone), chi, ruolo."""
    valore, testo, chi, ruolo = rng.choice([("PRESIDENTE", "il presidente", "Chi è", "presidente"),
                                            ("VICEPRESIDENTE", "i vicepresidenti", "Chi sono", "vicepresidente"),
                                            ("SEGRETARIO", "i segretari", "Chi sono", "segretario")])
    # chi: verbo accordato ("Chi è il presidente", "Chi sono i segretari"); ruolo: senza articolo
    return dict(valore=valore, testo=testo, chi=chi, ruolo=ruolo)


# ─────────────────────────────── atti ───────────────────────────────
NATURE = [
    ("Quante", "proposte di legge di iniziativa parlamentare", "proposta_legge_ordinaria"),
    ("Quanti", "disegni di legge del governo", "disegno_legge_ordinario"),
    ("Quante", "proposte di legge costituzionale", "proposta_legge_costituzionale"),
    ("Quanti", "disegni di legge costituzionale", "disegno_legge_costituzionale"),
]


def natura_atto(rng, oggi=None):
    """Campi: quanti, testo, uri (ocd:rif_natura)."""
    quanti, testo, codice = rng.choice(NATURE)
    return dict(quanti=quanti, testo=testo, uri=f"<http://dati.camera.it/ocd/natura.rdf/{codice}>")


# ─────────────────────────────── governo ───────────────────────────────
_MINISTERI = None


def _carica_ministeri():
    global _MINISTERI
    if _MINISTERI is None:
        q = f"""SELECT DISTINCT (STR(?l) AS ?carica) (STR(?i) AS ?inizio) (STR(?f) AS ?fine) WHERE {{
  ?mg a ocd:membroGoverno ; ocd:rif_leg {LEG} ; rdfs:label ?l ; ocd:startDate ?i .
  OPTIONAL {{ ?mg ocd:endDate ?f }}
  FILTER(STRSTARTS(STR(?l), "Ministr"))
}}"""
        _, righe, _ = esegui_con_cache(q)
        _MINISTERI = []
        for l, i, f in righe:
            nome = l.split(" (")[0]                       # "Ministro della Giustizia"
            chiave = re.sub(r"^Ministr[oa] ", "", nome)  # "della Giustizia"
            if chiave.startswith("senza portafoglio"):
                continue
            _MINISTERI.append(dict(chiave=chiave, inizio=i, fine=f))
    return _MINISTERI


def ministero(rng, oggi):
    """Un ministero con un ministro in carica a oggi. Campi: testo ('il ministro della Giustizia'), chiave."""
    o = f"{oggi:%Y%m%d}"
    candidati = [m for m in _carica_ministeri() if m["inizio"] <= o and (not m["fine"] or m["fine"] > o)]
    m = rng.choice(candidati)
    testo = rng.choice([f"il ministro {m['chiave']}", f"la ministra o il ministro {m['chiave']}"])
    return dict(testo=testo, chiave=m["chiave"].lower())


# ─────────────────────────────── cognomi ───────────────────────────────

def cognome(rng, oggi=None):
    """Un cognome presente tra i deputati della XIX (preferendo quelli con omonimi). Campi: testo, valore."""
    deputati = _carica_deputati()
    omonimi = [d for d in deputati if not d["cognome_unico"]]
    d = rng.choice(omonimi if omonimi and rng.random() < 0.6 else deputati)
    return dict(testo=_titolo(d["cognome"]), valore=d["cognome"].lower().replace('"', '\\"'))


def tipo_voto(rng, oggi=None):
    """Favorevole / contrario / astenuto. Campi: valore (dc:type del voto), testo."""
    valore, testo = rng.choice([("Favorevole", rng.choice(["a favore", "favorevole"])),
                                ("Contrario", rng.choice(["contro", "contrario"])),
                                ("Astensione", rng.choice(["astenendosi", "con l'astensione"]))])
    return dict(valore=valore, testo=testo)


def data_passata(rng, oggi):
    """Un giorno qualsiasi tra l'inizio della legislatura e oggi. Campi: testo, data (AAAAMMGG)."""
    d = INIZIO_LEG + dt.timedelta(days=rng.randrange((oggi - INIZIO_LEG).days + 1))
    testo = rng.choice([f"il {d.day} {MESI[d.month - 1]} {d.year}", f"al {d.day} {MESI[d.month - 1]} {d.year}"])
    return dict(testo=testo, data=f"{d:%Y%m%d}")


# Liste del proporzionale (ocd:lista) → sigla del gruppo "naturale" (F17). La lista
# Azione-Italia Viva è esclusa: si è divisa in due gruppi, non c'è un gruppo naturale.
LISTE = {
    "FRATELLI D'ITALIA": ("FDI", ["Fratelli d'Italia", "FdI"]),
    "PARTITO DEMOCRATICO": ("PD-IDP", ["il PD", "il Partito Democratico"]),
    "MOVIMENTO 5 STELLE": ("M5S", ["il Movimento 5 Stelle", "il M5S"]),
    "LEGA PER SALVINI PREMIER": ("LEGA", ["la Lega"]),
    "FORZA ITALIA": ("FI-PPE", ["Forza Italia"]),
    "ALLEANZA VERDI E SINISTRA": ("AVS", ["Alleanza Verdi e Sinistra", "AVS"]),
}


def lista_elettorale(rng, oggi=None):
    """Campi: testo (con articolo), con ('con il PD'), prefisso (inizio di ocd:lista), sigla attesa."""
    prefisso = rng.choice(list(LISTE))
    sigla, nomi = LISTE[prefisso]
    nome = rng.choice(nomi)
    forme = forme_con_preposizioni(nome)
    con = {"il ": "con il ", "la ": "con la "}.get(nome[:3], "con ") + (nome[3:] if nome[:3] in ("il ", "la ") else nome)
    return dict(**forme, con=con, prefisso=prefisso, sigla=sigla)


def legislatura_passata(rng, oggi=None):
    """Una legislatura repubblicana precedente (dalla X alla XVIII). Campi: testo, numero, uri."""
    romani = {10: "X", 11: "XI", 12: "XII", 13: "XIII", 14: "XIV", 15: "XV", 16: "XVI", 17: "XVII", 18: "XVIII"}
    n = rng.choice(list(romani))
    testo = rng.choice([f"nella {romani[n]} legislatura", f"nella legislatura {romani[n]}"])
    return dict(testo=testo, numero=n, uri=f"<http://dati.camera.it/ocd/legislatura.rdf/repubblica_{n}>")


GENERATORI = {
    "data_passata": data_passata, "lista_elettorale": lista_elettorale,
    "legislatura_passata": legislatura_passata,
    "tipo_voto": tipo_voto,
    "periodo": periodo, "gruppo": gruppo, "deputato": deputato, "genere": genere,
    "tipo_votazione": tipo_votazione, "caratteristica_votazione": caratteristica_votazione,
    "giorno_seduta": giorno_seduta, "regione": regione, "ruolo_gruppo": ruolo_gruppo,
    "provvedimento": provvedimento, "top_n": top_n, "criterio_votazione": criterio_votazione,
    "estremo": estremo, "titolo_studio": titolo_studio, "sistema_elettorale": sistema_elettorale,
    "commissione": commissione, "carica_commissione": carica_commissione, "natura_atto": natura_atto,
    "ministero": ministero, "cognome": cognome,
}
