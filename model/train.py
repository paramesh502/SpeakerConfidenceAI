"""
============================================================
  train.py  —  Speaker Confidence Assessment from Text
============================================================

Trains, evaluates and persists several classical ML pipelines
(TF-IDF + Logistic Regression / Random Forest / Gradient Boosting /
Linear SVM / Stacking) on the Conf_Text_Labels dataset.

Evaluation protocol
    * Rows without text or label are dropped; duplicate texts are kept once,
      and texts that appear with conflicting labels are removed.
    * 5-fold cross-validation grouped by speaker (the ``Std`` column), so no
      speaker's sentences appear in both training and test folds. This
      estimates performance on *new* speakers, which is what the app faces.
    * Each model is reported as mean ± std over folds, next to a majority-class
      baseline. Models are ranked by macro-F1, since the classes are imbalanced.
    * The selected pipeline is refit on all cleaned data and saved.

Outputs (written next to this script):
    artifacts/best_model.pkl        – sklearn Pipeline (vectorizer + clf)
    artifacts/label_meta.json       – label list + human readable names
    artifacts/metrics.json          – per-model metrics + best selection
    artifacts/confusion_matrix.png  – best-model confusion matrix
    artifacts/model_comparison.png  – F1-score bar chart
    artifacts/class_distribution.png

Labels:
    1 – Very Low, 2 – Low, 3 – Medium, 4 – High, 5 – Very High
"""

from __future__ import annotations

import json
import os
import pickle
import re
import warnings
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from sklearn.ensemble import (
    GradientBoostingClassifier,
    RandomForestClassifier,
    StackingClassifier,
)
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
)
from sklearn.dummy import DummyClassifier
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.naive_bayes import MultinomialNB
from sklearn.pipeline import Pipeline
from sklearn.svm import LinearSVC

warnings.filterwarnings("ignore")

# ------------------------------------------------------------
# Paths
# ------------------------------------------------------------
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
DATA_PATH = ROOT / "dataset" / "Conf_Text_Labels.xlsx"
ART_DIR = HERE / "artifacts"
ART_DIR.mkdir(parents=True, exist_ok=True)

N_FOLDS = 5
SEED = 42

LABEL_NAMES = {
    1: "Very Low",
    2: "Low",
    3: "Medium",
    4: "High",
    5: "Very High",
}


# ------------------------------------------------------------
# Helpers
# ------------------------------------------------------------
def clean_text(t: str) -> str:
    """Light normalisation — lowercase, strip URLs, keep apostrophes."""
    t = str(t).lower()
    t = re.sub(r"http\S+", " ", t)
    t = re.sub(r"[^a-zA-Z\s']", " ", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t


def load_dataset(path: Path) -> tuple[pd.DataFrame, dict]:
    """Load, clean and de-duplicate. Returns the frame and row-count stats."""
    raw = pd.read_excel(path)
    stats = {"raw_rows": int(len(raw))}
    df = raw[["Std", "Text", "Conf Label"]].dropna().copy()
    df["Conf Label"] = pd.to_numeric(df["Conf Label"], errors="coerce")
    df = df.dropna(subset=["Conf Label"])
    df["label"] = df["Conf Label"].astype(int)
    df["speaker"] = df["Std"].astype(str)
    df["clean"] = df["Text"].astype(str).apply(clean_text)
    df = df[df["clean"].str.len() > 1]
    stats["labelled_rows"] = int(len(df))

    # A text with two different labels can't be learned; drop it entirely.
    n_labels = df.groupby("clean")["label"].transform("nunique")
    stats["conflicting_label_rows_dropped"] = int((n_labels > 1).sum())
    df = df[n_labels == 1]
    # Identical texts would otherwise leak between folds; keep the first.
    before = len(df)
    df = df.drop_duplicates(subset="clean", keep="first")
    stats["duplicate_rows_dropped"] = int(before - len(df))
    stats["final_rows"] = int(len(df))
    stats["speakers"] = int(df["speaker"].nunique())
    return df[["Text", "clean", "label", "speaker"]].reset_index(drop=True), stats


def build_pipelines() -> dict[str, Pipeline]:
    """All pipelines share the same TF-IDF so comparison is apples-to-apples."""
    def tfidf() -> TfidfVectorizer:
        return TfidfVectorizer(
            ngram_range=(1, 2),
            min_df=2,
            max_df=0.95,
            stop_words="english",
            sublinear_tf=True,
        )

    base = [
        ("logreg", LogisticRegression(max_iter=1000, C=1.0, class_weight="balanced")),
        ("svc", LinearSVC(C=0.5, class_weight="balanced")),
        ("rf", RandomForestClassifier(n_estimators=300, random_state=42, class_weight="balanced")),
        ("nb", MultinomialNB()),
    ]

    return {
        "Logistic Regression": Pipeline([
            ("tfidf", tfidf()),
            ("clf", LogisticRegression(max_iter=1000, C=1.0, class_weight="balanced")),
        ]),
        "Linear SVM": Pipeline([
            ("tfidf", tfidf()),
            ("clf", LinearSVC(C=0.5, class_weight="balanced")),
        ]),
        "Multinomial NB": Pipeline([
            ("tfidf", tfidf()),
            ("clf", MultinomialNB()),
        ]),
        "Random Forest": Pipeline([
            ("tfidf", tfidf()),
            ("clf", RandomForestClassifier(n_estimators=300, random_state=42,
                                            class_weight="balanced")),
        ]),
        "Gradient Boosting": Pipeline([
            ("tfidf", tfidf()),
            ("clf", GradientBoostingClassifier(n_estimators=200, random_state=42)),
        ]),
        "Stacking (LR+SVC+RF+NB → LR)": Pipeline([
            ("tfidf", tfidf()),
            ("clf", StackingClassifier(
                estimators=base,
                final_estimator=LogisticRegression(max_iter=1000),
                cv=5,
                n_jobs=-1,
                passthrough=False,
            )),
        ]),
    }


METRICS = ("accuracy", "macro_f1", "weighted_f1", "weighted_precision", "weighted_recall")


def fold_metrics(y_true, y_pred) -> dict[str, float]:
    return {
        "accuracy": float(accuracy_score(y_true, y_pred)),
        "macro_f1": float(f1_score(y_true, y_pred, average="macro", zero_division=0)),
        "weighted_f1": float(f1_score(y_true, y_pred, average="weighted", zero_division=0)),
        "weighted_precision": float(
            precision_score(y_true, y_pred, average="weighted", zero_division=0)),
        "weighted_recall": float(
            recall_score(y_true, y_pred, average="weighted", zero_division=0)),
    }


def cross_validate(make_model, X, y, groups, folds) -> tuple[dict, np.ndarray]:
    """Speaker-grouped CV. Returns mean/std per metric and out-of-fold predictions."""
    per_fold = {m: [] for m in METRICS}
    oof = np.empty_like(y)
    for tr, te in folds:
        model = make_model()
        model.fit(X[tr], y[tr])
        pred = model.predict(X[te])
        oof[te] = pred
        for m, v in fold_metrics(y[te], pred).items():
            per_fold[m].append(v)
    summary = {}
    for m, vals in per_fold.items():
        summary[f"{m}_mean"] = float(np.mean(vals))
        summary[f"{m}_std"] = float(np.std(vals))
    return summary, oof


# ------------------------------------------------------------
# Main
# ------------------------------------------------------------
def main():
    print("[1/5] Loading dataset …")
    df, data_stats = load_dataset(DATA_PATH)
    print("       " + "  ".join(f"{k}={v}" for k, v in data_stats.items()))

    X = df["clean"].values
    y = df["label"].values
    groups = df["speaker"].values
    folds = list(StratifiedGroupKFold(n_splits=N_FOLDS, shuffle=True, random_state=SEED)
                 .split(X, y, groups))
    print(f"[2/5] {N_FOLDS}-fold CV grouped by speaker "
          f"({data_stats['speakers']} speakers)")

    # -- class distribution plot ----------------------------------------
    plt.figure(figsize=(6, 3.5))
    counts = pd.Series(y).value_counts().sort_index()
    sns.barplot(x=[LABEL_NAMES[i] for i in counts.index],
                y=counts.values, color="#4a90d9")
    plt.title("Class distribution (after cleaning)")
    plt.ylabel("count")
    plt.tight_layout()
    plt.savefig(ART_DIR / "class_distribution.png", dpi=150)
    plt.close()

    print("[3/5] Cross-validating models …")
    builders = {"Majority-class baseline": lambda: DummyClassifier(strategy="most_frequent")}
    builders.update({name: (lambda name=name: build_pipelines()[name])
                     for name in build_pipelines()})
    results: dict[str, dict] = {}
    oof_preds: dict[str, np.ndarray] = {}
    for name, make in builders.items():
        print(f"  • {name:32s} ", end="", flush=True)
        results[name], oof_preds[name] = cross_validate(make, X, y, groups, folds)
        r = results[name]
        print(f"acc={r['accuracy_mean']:.3f}±{r['accuracy_std']:.3f}  "
              f"macroF1={r['macro_f1_mean']:.3f}±{r['macro_f1_std']:.3f}")

    # -- pick best by macro-F1 (baseline excluded) ------------------------
    candidates = [n for n in results if n != "Majority-class baseline"]
    best_name = max(candidates, key=lambda k: results[k]["macro_f1_mean"])
    print(f"[4/5] Best model: {best_name}  "
          f"(macro-F1={results[best_name]['macro_f1_mean']:.4f}); refitting on all data")
    best_pipe = build_pipelines()[best_name]
    best_pipe.fit(X, y)

    # -- save best pipeline -------------------------------------------------
    with open(ART_DIR / "best_model.pkl", "wb") as fh:
        pickle.dump(best_pipe, fh)

    # -- save label meta -------------------------------------------------
    with open(ART_DIR / "label_meta.json", "w") as fh:
        json.dump({
            "labels": [1, 2, 3, 4, 5],
            "names": LABEL_NAMES,
            "best_model": best_name,
        }, fh, indent=2)

    # -- save metrics -----------------------------------------------------
    with open(ART_DIR / "metrics.json", "w") as fh:
        json.dump({
            "protocol": (f"{N_FOLDS}-fold StratifiedGroupKFold grouped by speaker, "
                         f"seed {SEED}; mean and std over folds; ranked by macro-F1"),
            "data": data_stats,
            "best_model": best_name,
            "results": results,
            "classification_report_out_of_fold": classification_report(
                y, oof_preds[best_name], zero_division=0, output_dict=True),
        }, fh, indent=2)

    # -- confusion matrix (out-of-fold predictions) -------------------------
    cm = confusion_matrix(y, oof_preds[best_name], labels=[1, 2, 3, 4, 5])
    plt.figure(figsize=(5.5, 4.5))
    sns.heatmap(cm, annot=True, fmt="d", cmap="Blues",
                xticklabels=[LABEL_NAMES[i] for i in [1, 2, 3, 4, 5]],
                yticklabels=[LABEL_NAMES[i] for i in [1, 2, 3, 4, 5]])
    plt.xlabel("Predicted")
    plt.ylabel("True")
    plt.title(f"Out-of-fold confusion matrix — {best_name}")
    plt.tight_layout()
    plt.savefig(ART_DIR / "confusion_matrix.png", dpi=150)
    plt.close()

    # -- model comparison table + chart -------------------------------------
    comp_df = pd.DataFrame({
        name: {m: r[f"{m}_mean"] for m in METRICS} | {
            f"{m}_std": r[f"{m}_std"] for m in ("accuracy", "macro_f1")}
        for name, r in results.items()
    }).T.sort_values("macro_f1", ascending=False)
    comp_df.to_csv(ART_DIR / "model_comparison.csv", float_format="%.4f")
    ax = comp_df[["accuracy", "macro_f1", "weighted_f1"]].plot(
        kind="bar", figsize=(9, 4.5), rot=20, color=["#0071e3", "#6e6e73", "#86868b"])
    ax.set_ylim(0, 1)
    ax.set_title(f"Model comparison ({N_FOLDS}-fold CV grouped by speaker, mean)")
    ax.set_ylabel("score")
    ax.grid(axis="y", linestyle=":", alpha=0.5)
    plt.tight_layout()
    plt.savefig(ART_DIR / "model_comparison.png", dpi=150)
    plt.close()

    print("[5/5] Saved artifacts to", ART_DIR)
    for p in sorted(ART_DIR.iterdir()):
        print("      -", p.name)


if __name__ == "__main__":
    main()
