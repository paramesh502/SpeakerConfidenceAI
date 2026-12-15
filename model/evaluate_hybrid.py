"""
Does blending the ML score with the hedge/booster lexicon help?

Uses the same speaker-grouped folds as train.py. For every utterance it computes
an out-of-fold ML score (the deployed pipeline trained without that speaker),
the lexicon score, and blends of the two, exactly as backend/scorer.py does:

    final = w_ml * ml_score + (1 - w_ml) * rule_score     (the app uses w_ml = 0.55)

Each variant is compared with the human 1–5 labels by
    * Spearman rank correlation (does a higher score mean a more confident label?)
    * accuracy / macro-F1 of the app's 3 levels (Low < 0.40 <= Medium < 0.70 <= High)
      against labels grouped as Low = {1, 2}, Medium = {3}, High = {4, 5}

Run after train.py:  python model/evaluate_hybrid.py
Writes model/artifacts/hybrid_eval.json.
"""

from __future__ import annotations

import json
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import accuracy_score, f1_score
from sklearn.model_selection import StratifiedGroupKFold

warnings.filterwarnings("ignore")

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "backend"))

import scorer  # noqa: E402
from train import ART_DIR, DATA_PATH, N_FOLDS, SEED, build_pipelines, load_dataset  # noqa: E402

LABEL_WEIGHT = {1: 0.00, 2: 0.25, 3: 0.50, 4: 0.75, 5: 1.00}  # same mapping as scorer.py
ML_WEIGHTS = [0.0, 0.25, 0.45, 0.55, 0.65, 0.75, 1.0]


def to_level(score: float) -> str:
    return "Low" if score < 0.40 else ("Medium" if score < 0.70 else "High")


def label_level(label: int) -> str:
    return "Low" if label <= 2 else ("Medium" if label == 3 else "High")


def main() -> None:
    meta = json.loads((ART_DIR / "label_meta.json").read_text())
    model_name = meta["best_model"]
    df, _ = load_dataset(DATA_PATH)
    X, y, groups = df["clean"].values, df["label"].values, df["speaker"].values

    ml = np.zeros(len(df))
    folds = StratifiedGroupKFold(n_splits=N_FOLDS, shuffle=True, random_state=SEED)
    for tr, te in folds.split(X, y, groups):
        pipe = build_pipelines()[model_name]
        pipe.fit(X[tr], y[tr])
        probs = pipe.predict_proba(X[te])
        weights = np.array([LABEL_WEIGHT[int(c)] for c in pipe.classes_])
        ml[te] = probs @ weights

    # The lexicon runs on the raw text, as in the app.
    rule = np.array([scorer._rule_score(scorer.format_markers(t)) for t in df["Text"]])
    truth_level = [label_level(int(v)) for v in y]

    rows = {}
    for w in ML_WEIGHTS:
        final = np.clip(w * ml + (1 - w) * rule, 0, 1)
        levels = [to_level(s) for s in final]
        name = {0.0: "lexicon only", 1.0: "ML only"}.get(w, f"{w:.2f} ML + {1 - w:.2f} lexicon")
        rows[name] = {
            "ml_weight": w,
            "spearman": float(pd.Series(final).corr(pd.Series(y), method="spearman")),
            "level_accuracy": float(accuracy_score(truth_level, levels)),
            "level_macro_f1": float(f1_score(truth_level, levels, average="macro")),
        }
        print(f"{name:28s} spearman={rows[name]['spearman']:.3f}  "
              f"level_acc={rows[name]['level_accuracy']:.3f}  "
              f"level_macroF1={rows[name]['level_macro_f1']:.3f}")

    majority = pd.Series(truth_level).value_counts(normalize=True)
    out = {
        "model": model_name,
        "protocol": f"out-of-fold ML scores, {N_FOLDS}-fold StratifiedGroupKFold by speaker",
        "level_majority_baseline_accuracy": float(majority.iloc[0]),
        "lexicon_coverage": float(np.mean(rule != 0.5)),
        "variants": rows,
    }
    (ART_DIR / "hybrid_eval.json").write_text(json.dumps(out, indent=2))
    print(f"majority 3-level baseline accuracy = {out['level_majority_baseline_accuracy']:.3f}; "
          f"lexicon fires on {out['lexicon_coverage']:.1%} of utterances")


if __name__ == "__main__":
    main()
