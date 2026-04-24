"""
Generate the research-quality figures used throughout the paper, PPT and
README from the experimental results recorded in Lab 7 (30 Embedding ×
Classifier combinations on the Conf_Text_Labels dataset).

Run:
    python research/generate_plots.py

Outputs:
    research/figures/model_comparison.png
    research/figures/best_per_embedding.png
    research/figures/confusion_matrix_best.png
    research/figures/class_distribution.png
    research/figures/f1_heatmap.png
"""

from pathlib import Path

import matplotlib
matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
FIG = HERE / "figures"
FIG.mkdir(parents=True, exist_ok=True)

LABEL_NAMES = {1: "Very Low", 2: "Low", 3: "Medium", 4: "High", 5: "Very High"}
BLUE = "#0071e3"
DARK = "#1d1d1f"
GRAY = "#86868b"

# ------------------------------------------------------------
# 1. Load the model-comparison table produced in Lab 7
# ------------------------------------------------------------
results = pd.read_csv(ROOT / "model" / "artifacts" / "lab7_all_combinations.csv")
preds   = pd.read_csv(ROOT / "model" / "artifacts" / "lab7_predictions.csv")

# ------------------------------------------------------------
# 2. Class distribution of the dataset
# ------------------------------------------------------------
try:
    ds = pd.read_excel(ROOT / "dataset" / "Conf_Text_Labels.xlsx")
    ds = ds[["Text", "Conf Label"]].dropna()
    ds["Conf Label"] = pd.to_numeric(ds["Conf Label"], errors="coerce")
    ds = ds.dropna(subset=["Conf Label"])
    ds["label"] = ds["Conf Label"].astype(int)

    counts = ds["label"].value_counts().sort_index()
    fig, ax = plt.subplots(figsize=(6.2, 3.6))
    bars = ax.bar([LABEL_NAMES[i] for i in counts.index], counts.values,
                  color=[BLUE, "#4ea1f5", "#8fc3f6", "#bcd9f2", GRAY])
    for b, v in zip(bars, counts.values):
        ax.text(b.get_x() + b.get_width()/2, v + 8, str(v),
                ha="center", va="bottom", fontsize=10, color=DARK)
    ax.set_title("Class distribution – Conf_Text_Labels", color=DARK, fontsize=13)
    ax.set_ylabel("sample count")
    ax.spines[["top","right"]].set_visible(False)
    plt.tight_layout()
    plt.savefig(FIG / "class_distribution.png", dpi=160)
    plt.close()
    print("✓ class_distribution.png")
except Exception as e:
    print("! class_distribution skipped –", e)

# ------------------------------------------------------------
# 3. Model comparison (all 30 combinations, F1 Score)
# ------------------------------------------------------------
results_sorted = results.sort_values("F1 Score", ascending=True)
labels = [f"{e} · {c}" for e, c in zip(results_sorted["Embedding"],
                                       results_sorted["Classifier"])]
fig, ax = plt.subplots(figsize=(7, 9))
colors = ["#c8d4e3" if e == "TF-IDF" else "#6fbfff" if e == "BERT" else BLUE
          for e in results_sorted["Embedding"]]
ax.barh(labels, results_sorted["F1 Score"], color=colors)
ax.set_xlabel("Weighted F1 Score (test set)")
ax.set_title("All 30 Embedding × Classifier combinations", color=DARK)
ax.set_xlim(0, 0.45)
ax.spines[["top", "right"]].set_visible(False)
for spine in ax.spines.values():
    spine.set_color(GRAY)
plt.tight_layout()
plt.savefig(FIG / "model_comparison.png", dpi=160)
plt.close()
print("✓ model_comparison.png")

# ------------------------------------------------------------
# 4. Best classifier per embedding family
# ------------------------------------------------------------
best = (results.sort_values("F1 Score", ascending=False)
                .groupby("Embedding").head(1)
                .sort_values("F1 Score", ascending=False))
fig, ax = plt.subplots(figsize=(6.2, 3.6))
x = np.arange(len(best))
width = 0.2
for i, metric in enumerate(["Test Accuracy", "Precision", "Recall", "F1 Score"]):
    ax.bar(x + i*width, best[metric], width,
           label=metric,
           color=[BLUE, "#5ca9f0", "#9cc5ee", GRAY][i])
ax.set_xticks(x + 1.5*width)
ax.set_xticklabels([f"{e}\n{c}" for e, c in zip(best["Embedding"],
                                                 best["Classifier"])],
                   rotation=0, fontsize=9)
ax.set_ylim(0, 0.5)
ax.set_title("Best classifier per embedding family", color=DARK)
ax.legend(frameon=False, ncol=4, fontsize=9, loc="upper center",
          bbox_to_anchor=(0.5, -0.1))
ax.spines[["top","right"]].set_visible(False)
plt.tight_layout()
plt.savefig(FIG / "best_per_embedding.png", dpi=160, bbox_inches="tight")
plt.close()
print("✓ best_per_embedding.png")

# ------------------------------------------------------------
# 5. Embedding × Classifier F1 heatmap
# ------------------------------------------------------------
heat = results.pivot(index="Classifier", columns="Embedding", values="F1 Score")
fig, ax = plt.subplots(figsize=(6, 5.5))
im = ax.imshow(heat.values, cmap="Blues", aspect="auto", vmin=0.25, vmax=0.42)
ax.set_xticks(range(len(heat.columns))); ax.set_xticklabels(heat.columns)
ax.set_yticks(range(len(heat.index)));  ax.set_yticklabels(heat.index)
for i in range(heat.shape[0]):
    for j in range(heat.shape[1]):
        v = heat.values[i, j]
        ax.text(j, i, f"{v:.2f}", ha="center", va="center",
                color="white" if v > 0.37 else DARK, fontsize=9)
fig.colorbar(im, ax=ax, shrink=0.8, label="F1 score")
ax.set_title("F1 score — Embedding × Classifier", color=DARK)
plt.tight_layout()
plt.savefig(FIG / "f1_heatmap.png", dpi=160)
plt.close()
print("✓ f1_heatmap.png")

# ------------------------------------------------------------
# 6. Confusion matrix of the best combination
# ------------------------------------------------------------
best_row = results.sort_values("F1 Score", ascending=False).iloc[0]
best_col = f"{best_row['Embedding']}_{best_row['Classifier']}"
true_col = "True Label"

if best_col in preds.columns and true_col in preds.columns:
    classes = sorted(set(preds[true_col]) | set(preds[best_col]))
    cm = np.zeros((len(classes), len(classes)), dtype=int)
    idx = {c: i for i, c in enumerate(classes)}
    for t, p in zip(preds[true_col], preds[best_col]):
        cm[idx[t], idx[p]] += 1

    fig, ax = plt.subplots(figsize=(5.5, 4.6))
    im = ax.imshow(cm, cmap="Blues")
    ax.set_xticks(range(len(classes)));  ax.set_yticks(range(len(classes)))
    ax.set_xticklabels([LABEL_NAMES.get(c+1, c) for c in classes])
    ax.set_yticklabels([LABEL_NAMES.get(c+1, c) for c in classes])
    for i in range(len(classes)):
        for j in range(len(classes)):
            ax.text(j, i, cm[i, j], ha="center", va="center",
                    color="white" if cm[i, j] > cm.max()/2 else DARK)
    ax.set_xlabel("Predicted"); ax.set_ylabel("True")
    ax.set_title(f"Confusion matrix – {best_row['Embedding']} + "
                 f"{best_row['Classifier']}", color=DARK)
    plt.tight_layout()
    plt.savefig(FIG / "confusion_matrix_best.png", dpi=160)
    plt.close()
    print("✓ confusion_matrix_best.png")

print("\nAll figures saved to", FIG)
