"""Grafici del progetto, in docs/grafici/ (PNG, per il README). Disegna solo ciò per cui ci sono i dati.

    python strumenti/grafici.py

1. loss.png                 train loss e val loss durante il training (dai log)
2. curva_apprendimento.png  accuratezza in esecuzione sulla validazione per checkpoint (eval/lora_8b_ck*_valid)
3. livelli.png, levels.png  accuratezza sui tre livelli di test: LoRA e baseline (in italiano e in inglese),
                            sulle stesse domande delle tabelle di strumenti/risultati.py
"""
import glob
import json
import os
import re
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

RADICE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import risultati  # noqa: E402

USCITA = os.path.join(RADICE, "docs", "grafici")

# palette di riferimento (validata per daltonismo): ordine fisso delle serie
BLU, ARANCIO = "#257de0", "#f47230"
INK, INK2, GRIGLIA, ASSE = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
plt.rcParams.update({
    "font.size": 10, "axes.edgecolor": ASSE, "axes.labelcolor": INK2, "xtick.color": INK2,
    "ytick.color": INK2, "axes.titlecolor": INK, "axes.titlesize": 12, "axes.titleweight": "bold",
    "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.color": GRIGLIA,
    "grid.linewidth": 0.8, "legend.frameon": False, "legend.labelcolor": INK2, "figure.dpi": 150,
})


def leggi_loss():
    """Righe della tabella di mlx-lm nei log: '  250    val 0.054  95.17s' e '  250    0.052 ▼  66  187.1k'."""
    # il log salvato in eval/lora_8b/ è versionato; quelli in logs/ no (*.log è in .gitignore)
    salvato = os.path.join(RADICE, "eval", "lora_8b", "training_log.txt")
    log = [salvato] if os.path.exists(salvato) else sorted(
        glob.glob(os.path.join(RADICE, "logs", "notte-*.log")) + glob.glob(os.path.join(RADICE, "logs", "training.log")),
        key=os.path.getmtime)
    train, val = {}, {}
    for p in log:
        testo = open(p, encoding="utf-8", errors="replace").read().replace("\r", "\n")
        if "training LoRA" not in testo and not p.endswith(("training.log", "training_log.txt")):
            continue
        testo = testo.split("training LoRA")[-1]
        for m in re.finditer(r"^ +(\d+) +val ([0-9.]+)", testo, re.M):
            val[int(m.group(1))] = float(m.group(2))
        for m in re.finditer(r"^ +(\d+) +([0-9.]+) [▲▼]", testo, re.M):
            train[int(m.group(1))] = float(m.group(2))
    return sorted(train.items()), sorted(val.items())


def grafico_loss():
    train, val = leggi_loss()
    if not val:
        return None
    fig, ax = plt.subplots(figsize=(8, 4.2))
    ax.plot(*zip(*train), color=BLU, linewidth=1.2, alpha=0.55, label="train (batch di 4, ogni 10 passi)")
    ax.plot(*zip(*val), color=ARANCIO, linewidth=2, marker="o", markersize=5,
            markeredgecolor="white", markeredgewidth=1.5, label="validazione (651 esempi)")
    ax.set_yscale("log")
    ax.set_yticks([0.03, 0.05, 0.1, 0.2, 0.5, 1, 1.5], ["0,03", "0,05", "0,1", "0,2", "0,5", "1", "1,5"])
    ax.minorticks_off()
    ax.set_xlabel("passo di training (4 esempi a passo)")
    ax.set_ylabel("loss (scala logaritmica)")
    ax.set_title("Ministral 3 8B + LoRA: loss durante il training", loc="left")
    ultimo = val[-1]
    ax.annotate(f"{ultimo[1]:.3f}".replace(".", ","), ultimo, textcoords="offset points", xytext=(6, 6), color=INK, fontsize=9)
    ax.annotate(f"{val[0][1]:.2f}".replace(".", ","), val[0], textcoords="offset points", xytext=(6, -2), color=INK, fontsize=9)
    ax.legend(loc="upper right")
    return salva(fig, "loss.png")


def riepiloghi():
    out = {}
    for p in glob.glob(os.path.join(RADICE, "eval", "*", "riepilogo.json")):
        r = json.load(open(p, encoding="utf-8"))
        out[r["nome"]] = r
    return out


def grafico_curva(rie):
    punti = sorted((r["checkpoint"], r["risultati"]["valid_esecuzione"]) for r in rie.values()
                   if r.get("checkpoint") and "valid_esecuzione" in r["risultati"])
    if len(punti) < 2:
        return None
    passi = [p for p, _ in punti]
    fig, ax = plt.subplots(figsize=(8, 4.2))
    # una sola serie: l'F1 qui coincide quasi con l'accuratezza e la coprirebbe (il titolo nomina la serie)
    ax.plot(passi, [v["esatte"] * 100 for _, v in punti], color=BLU, linewidth=2, marker="o", markersize=6,
            markeredgecolor="white", markeredgewidth=1.5)
    for p, v in punti:
        ax.annotate(f"{v['esatte']:.0%}", (p, v["esatte"] * 100), textcoords="offset points",
                    xytext=(0, -15) if p == passi[-1] else (6, -12), ha="center" if p == passi[-1] else "left",
                    color=INK, fontsize=9)
    ax.set_ylim(0, 104)
    ax.set_yticks(range(0, 101, 20))
    ax.set_xlabel("checkpoint (passo di training; 1 epoca ≈ 3.070 passi)")
    ax.set_ylabel("% risultato identico al gold")
    ax.set_title(f"Accuratezza in esecuzione sulla validazione ({punti[0][1]['n']} domande)", loc="left")
    return salva(fig, "curva_apprendimento.png")


def grafico_livelli(lingua):
    t = {"it": dict(file="livelli.png", titolo="Il LoRA risponde sui tipi di domanda che ha visto, non su quelli nuovi",
                    x="% di domande con lo stesso risultato della query gold", lora="8B + LoRA", base="8B senza fine-tuning, 3 esempi",
                    livelli=["tipi di domanda\nmai visti", "deputati e\nprovvedimenti mai visti", "domande nuove\nsu tipi noti"]),
         "en": dict(file="levels.png", titolo="LoRA answers the question types it has seen, not new ones",
                    x="% of questions with the same result as the gold query", lora="8B + LoRA", base="8B without fine-tuning, 3-shot",
                    livelli=["unseen\nquestion types", "unseen deputies\nand bills", "new questions of\nknown types"])}[lingua]
    fig, ax = plt.subplots(figsize=(8, 3.9))
    quante = []
    for nome, etichetta, colore, sposta in ((risultati.LORA, t["lora"], BLU, -0.17), (risultati.BASE, t["base"], ARANCIO, 0.17)):
        righe = [risultati.affidabili(nome, l) for l in risultati.LIVELLI]
        quante = [len(r) for r in righe]
        valori = [100 * sum(x["esatto"] for x in r) / len(r) for r in righe]
        ys = [i + sposta for i in range(len(valori))]
        ax.barh(ys, valori, height=0.3, color=colore, label=etichetta)
        for y, v in zip(ys, valori):
            ax.annotate(f"{v:.0f}%", (v, y), textcoords="offset points", xytext=(5, 0), va="center", color=INK, fontsize=10)
    ax.set_yticks(range(len(quante)), [f"{e}\n(n = {n})" for e, n in zip(t["livelli"], quante)])
    ax.invert_yaxis()
    ax.set_xlim(0, 108)
    ax.set_xticks(range(0, 101, 20))
    ax.set_xlabel(t["x"])
    ax.tick_params(axis="y", length=0)
    ax.grid(axis="y", visible=False)
    ax.set_axisbelow(True)
    fig.suptitle(t["titolo"], x=0.01, ha="left", fontsize=12, fontweight="bold", color=INK)
    fig.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0, 0.94), ncol=2)
    return salva(fig, t["file"], (0, 0, 1, 0.91))


def salva(fig, nome, spazio=(0, 0, 1, 1)):
    os.makedirs(USCITA, exist_ok=True)
    p = os.path.join(USCITA, nome)
    fig.tight_layout(rect=spazio)
    fig.savefig(p, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return p


if __name__ == "__main__":
    rie = riepiloghi()
    for f in (grafico_loss, lambda: grafico_curva(rie), lambda: grafico_livelli("it"), lambda: grafico_livelli("en")):
        p = f()
        if p:
            print("scritto", os.path.relpath(p, RADICE))
    print("(i grafici senza dati ancora vengono saltati)")
