"""Grafici del progetto, in docs/grafici/ (PNG, per il README). Disegna solo ciò per cui ci sono i dati.

    python strumenti/grafici.py

1. loss.png                 train loss e val loss durante il training (dai log)
2. curva_apprendimento.png  accuratezza in esecuzione sulla validazione per checkpoint (eval/lora_8b_ck*_valid)
3. livelli.png              accuratezza per livello di test: baseline vs LoRA (eval/*/riepilogo.json)
"""
import glob
import json
import os
import re

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

RADICE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
USCITA = os.path.join(RADICE, "docs", "grafici")

# palette di riferimento (validata per daltonismo): ordine fisso delle serie
BLU, ARANCIO, ACQUA = "#257de0", "#f47230", "#00b894"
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
    ax.plot(passi, [v["esatte"] * 100 for _, v in punti], color=BLU, linewidth=2, marker="o", markersize=6,
            markeredgecolor="white", markeredgewidth=1.5, label="risultato identico al gold")
    ax.plot(passi, [v["f1"] * 100 for _, v in punti], color=ARANCIO, linewidth=2, marker="o", markersize=6,
            markeredgecolor="white", markeredgewidth=1.5, label="F1 medio sulle righe")
    for p, v in punti:
        ax.annotate(f"{v['esatte']:.0%}", (p, v["esatte"] * 100), textcoords="offset points", xytext=(0, -15),
                    ha="center", color=INK, fontsize=9)
    ax.set_ylim(0, 100)
    ax.set_xlabel("checkpoint (passo di training; 1 epoca ≈ 3.070 passi)")
    ax.set_ylabel("% delle domande")
    ax.set_title(f"Accuratezza in esecuzione sulla validazione ({punti[0][1]['n']} domande)", loc="left")
    ax.legend(loc="lower right")
    return salva(fig, "curva_apprendimento.png")


def grafico_livelli(rie):
    livelli = ["test_template", "test_valori", "test_formulazione"]
    etichette = {"test_template": "template\nmai visti", "test_valori": "valori\nmai visti",
                 "test_formulazione": "formulazioni\nnuove"}
    candidati = [("baseline_8b_0shot", "8B senza fine-tuning (0-shot)", ACQUA),
                 ("baseline_8b_3shot", "8B senza fine-tuning (3-shot)", ARANCIO)]
    candidati += [(n, "8B + LoRA" + (f" (passo {r['checkpoint']})" if r.get("checkpoint") else ""), BLU)
                  for n, r in sorted(rie.items()) if n.startswith("lora_8b") and "test_template" in r["risultati"]][:1]
    serie = [(lab, col, rie[n]["risultati"]) for n, lab, col in candidati if n in rie
             and any(l in rie[n]["risultati"] for l in livelli)]
    if not serie:
        return None
    fig, ax = plt.subplots(figsize=(8, 4.2))
    larghezza = 0.8 / len(serie)
    for i, (lab, col, ris) in enumerate(serie):
        xs = [j + (i - (len(serie) - 1) / 2) * larghezza for j in range(len(livelli))]
        ys = [ris[l]["esatte"] * 100 if l in ris else 0 for l in livelli]
        barre = ax.bar(xs, ys, width=larghezza - 0.03, color=col, label=lab, edgecolor="white", linewidth=1)
        for b, y in zip(barre, ys):
            ax.annotate(f"{y:.0f}%", (b.get_x() + b.get_width() / 2, y), textcoords="offset points",
                        xytext=(0, 3), ha="center", color=INK, fontsize=9)
    ax.set_xticks(range(len(livelli)), [etichette[l] for l in livelli])
    ax.set_ylim(0, 105)
    ax.set_ylabel("% risultato identico al gold")
    ax.set_title("Accuratezza in esecuzione sui tre livelli di test", loc="left")
    ax.grid(axis="x", visible=False)
    ax.legend(loc="upper left", bbox_to_anchor=(0, -0.2), ncol=len(serie))
    return salva(fig, "livelli.png")


def salva(fig, nome):
    os.makedirs(USCITA, exist_ok=True)
    p = os.path.join(USCITA, nome)
    fig.tight_layout()
    fig.savefig(p, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return p


if __name__ == "__main__":
    rie = riepiloghi()
    for f in (grafico_loss, lambda: grafico_curva(rie), lambda: grafico_livelli(rie)):
        p = f()
        if p:
            print("scritto", os.path.relpath(p, RADICE))
    print("(i grafici senza dati ancora vengono saltati)")
