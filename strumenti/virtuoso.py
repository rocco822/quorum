"""Copia locale dei dati della Camera in Virtuoso, lo stesso motore dell'endpoint pubblico.

  python strumenti/virtuoso.py prepara CARTELLA_CAMERA   # scrive i file da caricare (.nt.gz)
  python strumenti/virtuoso.py avvia                     # http://127.0.0.1:8890/sparql
  python strumenti/virtuoso.py carica                    # una volta sola, dopo "prepara" e "avvia"
  python strumenti/virtuoso.py ferma
  python strumenti/virtuoso.py stato

Serve `brew install virtuoso`. Prima vanno fatti scarica_dump.py e adesioni.py: i dati e i loro
limiti sono quelli descritti in copia_locale.py. Il server ascolta solo su 127.0.0.1.
Chi ha già i file .nt.gz (elenco in data/impronte.sha256) li mette in data/virtuoso/carico/ e salta "prepara".
"""
import glob
import gzip
import os
import shutil
import subprocess
import sys
import time
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import copia_locale as cl  # noqa: E402

CASA = os.path.join(cl.RADICE, "data", "virtuoso")
CARICO = os.path.join(CASA, "carico")
GRAFO = "http://dati.camera.it/ocd/"
PROCESSI = 2     # caricatori in parallelo
BREW = "/opt/homebrew/opt/virtuoso"
INI = f"""[Database]
DatabaseFile = {CASA}/virtuoso.db
ErrorLogFile = {CASA}/virtuoso.log
LockFile = {CASA}/virtuoso.lck
TransactionFile = {CASA}/virtuoso.trx
xa_persistent_file = {CASA}/virtuoso.pxa
ErrorLogLevel = 7
FileExtend = 200
MaxCheckpointRemap = 85000

[TempDatabase]
DatabaseFile = {CASA}/virtuoso-temp.db
TransactionFile = {CASA}/virtuoso-temp.trx
MaxCheckpointRemap = 2000

[Parameters]
ServerPort = 127.0.0.1:1111
DisableUnixSocket = 1
MaxClientConnections = 10
CheckpointInterval = 60
CaseMode = 2
DirsAllowed = {CARICO}
NumberOfBuffers = 340000
MaxDirtyBuffers = 250000
MaxQueryMem = 2G
ThreadsPerQuery = 4
AsyncQueueMaxThreads = 8
DefaultIsolation = 2

[HTTPServer]
ServerPort = 127.0.0.1:8890
ServerRoot = {BREW}/var/lib/virtuoso/vsp
MaxClientConnections = 10
EnabledDavVSP = 0
HTTPProxyEnabled = 0
Charset = UTF-8

[SPARQL]
ResultSetMaxRows = 10000
MaxQueryExecutionTime = 120
"""


def isql(comando, tempo=None):
    r = subprocess.run([f"{BREW}/bin/isql", "127.0.0.1:1111", "dba", "dba", "VERBOSE=OFF", "PROMPT=OFF", "ERRORS=STDOUT", f"EXEC={comando}"],
                       capture_output=True, text=True, timeout=tempo)
    return (r.stdout + r.stderr).strip()


def acceso():
    try:
        return isql("select 'quorum_ok';", tempo=10).split()[-1:] == ["quorum_ok"]
    except subprocess.TimeoutExpired:
        return False


def prepara(cartella):
    shutil.rmtree(CARICO, ignore_errors=True)
    os.makedirs(CARICO)
    t0 = time.time()

    def apri(nome):   # mtime=0: a parità di dati il file è identico byte per byte (data/impronte.sha256)
        return gzip.GzipFile(os.path.join(CARICO, nome + ".nt.gz"), "wb", 1, mtime=0)

    def scrivi(nome, blocchi):
        with apri(nome) as g:
            for b in blocchi:
                g.write(b)

    for p in sorted(glob.glob(os.path.join(cl.DUMP, "*.zip"))):
        with zipfile.ZipFile(p) as z:
            for nome in z.namelist():
                with z.open(nome) as f:
                    if f.peek(8)[:8] != b"<rdf:RDF":
                        scrivi(os.path.splitext(os.path.basename(nome))[0], cl.righe_pulite(f, {"corrette": 0, "saltate": 0}))
    print(f"dump pronti ({time.time() - t0:.0f} s)", flush=True)
    presenti = set()
    with gzip.open(os.path.join(CARICO, "votazione-19.nt.gz"), "rt", encoding="utf-8") as f:
        presenti = {r.split(">", 1)[0][1:] for r in f}
    nt = lambda quads: (f"{q.subject} {q.predicate} {q.object} .\n".encode("utf-8") for q in quads)  # noqa: E731
    scrivi("votazioni_mancanti", nt(cl.triple_votazioni(cartella, presenti)))
    scrivi("adesioni", nt(cl.triple_adesioni()))
    file = [apri(f"voti_{i}") for i in range(8)]
    for i, b in enumerate(cl.triple_voti(os.path.join(cartella, "voti_deputati.csv"))):
        file[i // 50 % 8].write(b)
    for f in file:
        f.close()
    print(f"file pronti in {time.time() - t0:.0f} s", flush=True)


def avvia():
    if acceso():
        return print("già acceso")
    os.makedirs(CARICO, exist_ok=True)
    with open(os.path.join(CASA, "virtuoso.ini"), "w") as f:
        f.write(INI)
    subprocess.run([f"{BREW}/bin/virtuoso-t", "+configfile", os.path.join(CASA, "virtuoso.ini"), "+wait"], cwd=CASA, check=True)
    print("acceso" if acceso() else f"non risponde: vedi {CASA}/virtuoso.log")


def carica():
    t0 = time.time()
    if isql("select count(*) from DB.DBA.load_list;").split()[-1:] != ["0"]:
        sys.exit("già caricato (o caricato in parte): per rifare, ferma e cancella data/virtuoso/virtuoso.*")
    print(isql(f"ld_dir('{CARICO}', '*.nt.gz', '{GRAFO}');"))
    for p in [subprocess.Popen([f"{BREW}/bin/isql", "127.0.0.1:1111", "dba", "dba", "EXEC=rdf_loader_run();"], stdout=subprocess.DEVNULL)
              for _ in range(PROCESSI)]:
        p.wait()
    isql("checkpoint;")
    print(f"caricato in {time.time() - t0:.0f} s")
    stato()


def stato():
    if not acceso():
        return print("spento")
    print("file per stato (2 = fatto):", isql("select ll_state, count(*) from DB.DBA.load_list group by ll_state;"))
    print("errori:", isql("select ll_file, ll_error from DB.DBA.load_list where ll_error is not null;") or "nessuno")
    print("triple:", isql(f"sparql select count(*) from <{GRAFO}> where {{?s ?p ?o}};"))


if __name__ == "__main__":
    az = sys.argv[1] if len(sys.argv) > 1 else ""
    if az == "prepara" and len(sys.argv) == 3:
        prepara(sys.argv[2])
    elif az == "ferma":
        print(isql("shutdown;") or "spento")
    elif az in ("avvia", "carica", "stato"):
        {"avvia": avvia, "carica": carica, "stato": stato}[az]()
    else:
        sys.exit(__doc__)
