"""Il server Virtuoso con la copia locale dei dati: stesso motore dell'endpoint della Camera.

    python copia_locale/virtuoso.py avvia     # http://127.0.0.1:8890/sparql, solo da questo computer
    python copia_locale/virtuoso.py carica    # una volta sola, dopo prepara.py e "avvia"
    python copia_locale/virtuoso.py stato
    python copia_locale/virtuoso.py ferma

Serve `brew install virtuoso`.
"""
import os
import subprocess
import sys
import time

from prepara import CARICO

CASA = os.path.dirname(CARICO)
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
        sys.exit("già caricato (o caricato in parte): per rifare, ferma e cancella data/virtuoso/virtuoso*")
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


def ferma():
    print(isql("shutdown;") or "spento")


if __name__ == "__main__":
    azioni = {"avvia": avvia, "carica": carica, "stato": stato, "ferma": ferma}
    if len(sys.argv) != 2 or sys.argv[1] not in azioni:
        sys.exit(__doc__)
    azioni[sys.argv[1]]()
