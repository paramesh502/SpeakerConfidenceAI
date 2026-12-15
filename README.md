# Speaker Confidence AI

[![CI](https://github.com/paramesh502/SpeakerConfidenceAI/actions/workflows/ci.yml/badge.svg)](https://github.com/paramesh502/SpeakerConfidenceAI/actions/workflows/ci.yml)

A web app that estimates how confident a speaker sounds from a transcript of
what they said. A TF-IDF text classifier is blended with a hedge/booster
lexicon, and the app highlights the words behind the score. Next.js frontend,
FastAPI backend. End-semester project for 22AIE213 Machine Learning.

## What it does

Paste an English utterance and the app returns:

- a **0–100 confidence score** and a **Low / Medium / High** level
- **per-word highlights**: hedges ("maybe", "I think") in red, boosters
  ("definitely", "I'm certain") in green
- charts of the per-class probabilities and the ML vs. lexicon breakdown
- a short generated explanation, a local history of recent predictions,
  PDF export and dark mode

## How the score is computed

```
text ─┬─▶ clean → TF-IDF (1–2 grams) → Logistic Regression → P(level 1..5) → ML score  ─┐
      └─▶ hedge / booster lexicon (phrase matching) ──────────────────────▶ rule score ─┴▶ 0.55·ML + 0.45·rule
```

- **ML score**: the expected label under the classifier's probabilities, mapped
  to 0–1 (Very Low = 0 … Very High = 1).
- **Rule score**: logistic squash of (boosters − hedges) / √words. It is 0.5
  when no marker is present.
- **Level**: Low < 0.40 ≤ Medium < 0.70 ≤ High.

Without `best_model.pkl` the backend falls back to the rule score alone.

## Dataset

`dataset/Conf_Text_Labels.xlsx`: transcribed spoken answers from students,
each labelled 1 (Very Low) to 5 (Very High) for confidence. `model/train.py` cleans it:

| Step | Rows |
|---|---:|
| Rows in the spreadsheet | 3,806 |
| With text and a label | 2,987 |
| Texts that appear with conflicting labels (removed) | −192 |
| Exact duplicate texts (kept once) | −38 |
| **Used for training and evaluation** | **2,757** (115 speakers) |

Class balance after cleaning: Very Low 524 · Low 752 · Medium 859 · High 455 · Very High 167.

## Evaluation

The app is meant for **new** speakers, so evaluation uses 5-fold cross-validation
**grouped by speaker** (`StratifiedGroupKFold`, seed 42). No speaker's sentences
appear in both training and test folds. Scores are mean ± std over folds.
Models are ranked by macro-F1, because accuracy hides the small classes.

| Model (TF-IDF features) | Accuracy | Macro-F1 | Weighted-F1 |
|---|---:|---:|---:|
| Majority-class baseline | 0.312 ± 0.008 | 0.095 ± 0.002 | 0.148 |
| **Logistic Regression** (deployed) | 0.317 ± 0.018 | **0.284 ± 0.019** | 0.310 |
| Linear SVM | 0.321 ± 0.021 | 0.284 ± 0.021 | 0.316 |
| Random Forest | 0.326 ± 0.028 | 0.267 ± 0.026 | 0.307 |
| Gradient Boosting | 0.311 ± 0.019 | 0.238 ± 0.031 | 0.284 |
| Stacking (LR + SVC + RF + NB → LR) | 0.357 ± 0.015 | 0.235 ± 0.012 | 0.297 |
| Multinomial Naive Bayes | 0.319 ± 0.017 | 0.180 ± 0.020 | 0.246 |

Full numbers are in `model/artifacts/metrics.json` and `model_comparison.csv`.
The out-of-fold confusion matrix is in `confusion_matrix.png`.

**What this means:** predicting confidence from words alone is hard. The best
model triples the baseline's macro-F1, so it learns real signal, especially
for *Very Low*. But its accuracy on unseen speakers is barely above always
guessing the most common class. Tone, pauses and pace aren't in the text.

### Does the lexicon blend help?

`model/evaluate_hybrid.py` scores every utterance with out-of-fold ML
predictions and compares blends with the human labels
(`model/artifacts/hybrid_eval.json`):

| Score used | Spearman vs. label | 3-level accuracy | 3-level macro-F1 |
|---|---:|---:|---:|
| Lexicon only | −0.078 | 0.328 | 0.207 |
| 0.55 ML + 0.45 lexicon (**what the app uses**) | 0.220 | 0.344 | 0.221 |
| ML only | **0.271** | **0.411** | **0.312** |

On this dataset the lexicon does **not** help: it fires on only 22% of
utterances, and its direction slightly disagrees with the labels. Every
increase in the ML weight improves all three measures. The 3-level thresholds
are also miscalibrated: no variant beats predicting the most common level
(46.3%). The app keeps the blend for its word-level explanations. Switching
the score to ML-only and recalibrating the thresholds is the obvious next step.

### Earlier experiments (Lab 7)

`model/artifacts/lab7_all_combinations.csv` records a coursework sweep of
3 embeddings (TF-IDF, BERT, RoBERTa) × 10 classifiers on a random 80/20 split.
The best rows were RoBERTa + Gradient Boosting (accuracy 0.423, weighted-F1
0.395) and BERT + Gradient Boosting (0.415 / 0.385). That split doesn't hold
speakers out, and train accuracy reached 0.90 against 0.42 on test, so those
numbers aren't comparable with the table above and are likely optimistic.

### Example outputs (current model)

| Sentence | Score | Level |
|---|---:|---|
| "Our research clearly shows the result; we verified every step with the data." | 55.8% | Medium |
| "The model takes text as input and returns a percentage." | 48.0% | Medium |
| "I think this might work, but I am not entirely sure." | 31.3% | Low |
| "Maybe we could try it, perhaps it helps, I kind of guess it works." | 33.8% | Low |

The course paper (`research/`) also reports human agreement with the score
direction on 37 of 40 hand-picked sentences. Those sentences and ratings aren't
in this repository, so that result can't be reproduced here. The paper's
numbers come from the earlier random-split setup.

## Project structure

```
backend/     FastAPI app: main.py (routes), scorer.py (hybrid score), lexicon.py, tests/
frontend/    Next.js 15 + React 19 + Tailwind + Framer Motion + Recharts
model/       train.py (cleaning, grouped CV, final fit), evaluate_hybrid.py, artifacts/
dataset/     Conf_Text_Labels.xlsx
research/    course paper and viva notes (.docx/.md), notebook, Lab 7 figures
```

## Run it

Requires Python 3.12+ and Node.js 20+.

```bash
# backend
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --reload            # http://localhost:8000/docs

# frontend (another terminal)
cd frontend
npm install
npm run dev                          # http://localhost:3000
```

The frontend proxies `/api/*` to `http://localhost:8000`. Set
`NEXT_PUBLIC_BACKEND_URL` in `frontend/.env.local` (see `.env.example`) to change that.

### Retrain and re-evaluate

```bash
pip install -r model/requirements.txt
python model/train.py            # ~1 min: grouped CV of 6 models, refits the best, writes artifacts/
python model/evaluate_hybrid.py  # writes artifacts/hybrid_eval.json
```

`best_model.pkl` is a scikit-learn pickle, so the requirements pin
scikit-learn to the 1.10 series that wrote it. Only load pickles you trust.

## API

`POST /api/predict` with `{"text": "I definitely know how to solve this problem."}`:

```json
{
  "score_percent": 51.53,
  "level": "Medium",
  "ml_score": 0.4151,
  "rule_score": 0.6378,
  "best_model": "Logistic Regression",
  "probabilities": {"1": 0.2539, "2": 0.2529, "3": 0.1555, "4": 0.2543, "5": 0.0834},
  "markers": {"low": [], "high": [{"word": "definitely", "start": 2, "end": 12}]},
  "stats": {"word_count": 8, "low_count": 0, "high_count": 1},
  "explanation": "Overall the speaker sounds **medium** in confidence. …"
}
```

Text must be 1–10,000 characters and not blank (HTTP 422 otherwise).
`GET /api/info` returns the model name and `metrics.json`; `GET /api/lexicon`
returns the hedge and booster lists.

## Tests

```bash
cd backend && pip install -r requirements-dev.txt && pytest
```

Covers: training and serving clean text identically, lexicon direction
(including "not sure" counting as a hedge), score range and ordering, input
validation, and the API. CI runs these plus a frontend type-check and build.

## Author

Parameshwar Reddy B: 22AIE213 Machine Learning course project, Amrita School
of Engineering, Bengaluru (2026).
