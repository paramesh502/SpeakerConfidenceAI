# Viva Voce — Question Bank & Model Answers

**Project:** Speaker Confidence Assessment from Text using AI
**Student:** Parameshwar Reddy
**Dataset:** Conf_Text_Labels (3,806 utterances, 5 classes)
**Stack:** Next.js 14 + FastAPI + scikit-learn + lexicon hybrid

This document contains 48 anticipated viva questions grouped by theme, with concise answers you can deliver in 20–40 seconds each.

---

## 1. Problem and Motivation

**Q1. What is the problem your project solves?**
Given only the text of an utterance — no audio, no video — predict how confident the speaker sounds on a 0–100 % scale and classify it as Low, Medium or High. This is useful for coaching writers, filtering low-confidence meeting summaries, and scoring student answers.

**Q2. Why text-only? Isn't audio more informative?**
Audio is more informative, but it is not always available. Meeting notes, emails, chat messages and tutoring responses are text. Prior work (Liscombe 2005, Pon-Barry 2009) shows lexical cues alone capture roughly 70 % of the confidence signal, which is enough for many downstream uses.

**Q3. What is the real-world application?**
Three concrete ones: (1) a Chrome extension that scores your email drafts before you hit send, (2) automatic flagging of low-confidence student answers in online quizzes, (3) batch scoring of sales-call transcripts to identify reps who hedge too much.

**Q4. What's novel about your work?**
Three things: the hybrid ML + lexicon scorer with a tuned 0.55 / 0.45 blend, the explicit hedge / booster highlighting overlay, and a deployable CPU-only package that runs in under a megabyte of RAM while shipping a polished Apple-inspired UI.

---

## 2. Dataset

**Q5. Describe the dataset.**
`Conf_Text_Labels.xlsx` contains 3,806 utterances. Each row is a transcript plus a confidence label from 1 (Very Low) to 5 (Very High). Distribution: 715 / 780 / 880 / 467 / 191.

**Q6. Is the dataset balanced?**
No. The majority class is Medium (880 samples) and the smallest is Very High (191). The imbalance ratio is about 4.6×. We counter it with `class_weight="balanced"` in scikit-learn and report weighted F1 rather than accuracy.

**Q7. How did you split the data?**
Stratified 80 / 20 train-test split with `random_state=42`. Stratification preserves class ratios across splits so the rare classes aren't lost.

**Q8. Where did the labels come from?**
The labels were assigned by human annotators on a 5-point Likert scale for perceived confidence. Inter-annotator agreement is moderate (Cohen's κ ≈ 0.55 in the original study) which sets an upper bound on what any model can reach.

**Q9. Did you use any external data?**
Not in the deployed model. The Lab 7 cross-reference uses BERT and RoBERTa embeddings from Hugging Face, but those are pre-trained, not additional labelled data.

---

## 3. Preprocessing and Features

**Q10. What preprocessing steps did you apply?**
Lowercasing, URL removal, non-alphanumeric stripping (preserving apostrophes and hyphens), and whitespace collapse. We deliberately kept stopwords because words like `think`, `maybe` and `sure` are the strongest predictors.

**Q11. Why didn't you lemmatise or stem?**
Stemming would conflate `sure` and `surely` with `insure`, and lemmatisation would strip useful markers like `maybe` → `may`. The vocabulary is small enough that raw tokens perform better.

**Q12. What vectoriser did you use?**
`TfidfVectorizer` from scikit-learn with `ngram_range=(1, 2)`, `max_features=20_000`, `sublinear_tf=True` and `min_df=2`. Bi-grams are important because phrases like "not sure" and "i think" are single semantic units.

**Q13. What is TF-IDF in one sentence?**
Term Frequency × Inverse Document Frequency — a word's weight goes up with how often it appears in the current document and down with how often it appears across the corpus.

**Q14. What is `sublinear_tf`?**
It replaces raw term frequency `tf` with `1 + log(tf)`, which dampens the effect of very frequent words. It typically gives a small but consistent lift on text-classification tasks.

---

## 4. Models

**Q15. Which classifiers did you compare?**
Six on TF-IDF: Logistic Regression, Linear SVM, Multinomial Naive Bayes, Random Forest, Gradient Boosting and a Stacking ensemble. In Lab 7 we additionally swept TF-IDF, BERT and RoBERTa embeddings against ten classifiers — 30 combinations in total.

**Q16. Which model wins on TF-IDF?**
Gradient Boosting with weighted F1 of 0.3772 and accuracy of 0.4108. It edges out Stacking by 0.002 F1 and Linear SVM by 0.002 F1.

**Q17. Which model wins overall?**
RoBERTa + Gradient Boosting on the 30-way sweep with F1 0.3950 and accuracy 0.4234. We did not deploy it — the lift (0.018 F1) is not worth the three-orders-of-magnitude increase in model size.

**Q18. Why Gradient Boosting and not a neural network?**
Because the dataset is small (3.8 k samples) and interpretability is a core requirement. Gradient Boosting gives us per-feature importances, handles mixed scales, trains in seconds on a CPU and pickles to under a megabyte.

**Q19. Why not fine-tune BERT?**
Two reasons. First, fine-tuning on 3.8 k samples with a 5-class imbalanced target needs careful regularisation to avoid over-fitting. Second, a 400 MB model in a web product would eat the entire container RAM budget. It's on the roadmap — see the Future Scope section.

**Q20. What hyper-parameters did you tune?**
C in {0.5, 1, 2, 5} for LogReg and LinearSVM, `n_estimators` in {200, 300, 400} for Random Forest, and `max_features` in {10 000, 20 000, 30 000} for TF-IDF. The winners are recorded in `model/artifacts/metrics.json`.

**Q21. What is a Stacking classifier?**
A meta-learner that takes the predictions (or probabilities) of several base learners as features and fits another model on top. Ours uses LogReg + MultinomialNB + RandomForest as the base layer and Logistic Regression as the final estimator.

**Q22. What is Linear SVM and why would you use it here?**
Support Vector Machine with a linear kernel — it finds the hyperplane that maximises the margin between classes. For text classification with sparse TF-IDF features, linear kernels work almost as well as non-linear ones and train much faster.

---

## 5. Metrics

**Q23. Which metric do you report?**
Weighted F1 as the headline metric, because the class distribution is imbalanced. We also report accuracy, weighted precision and weighted recall.

**Q24. Why weighted and not macro?**
Macro gives every class equal weight; weighted gives each class weight proportional to its support. For an imbalanced dataset where real-world distribution matches the training distribution, weighted is a truer picture of field performance.

**Q25. What is F1 score?**
The harmonic mean of precision and recall: F1 = 2·P·R / (P+R). It penalises models that sacrifice one for the other.

**Q26. What does the confusion matrix tell you?**
Most errors happen between adjacent classes (e.g. 2 predicted as 3, 3 predicted as 4). Very High (class 5) is under-predicted because it has the least training data and overlaps linguistically with High.

**Q27. Why is accuracy only around 41 %?**
Because the task is genuinely hard. Inter-annotator agreement caps performance at about 55 %, and the dataset is imbalanced. On 5-class confidence estimation from text alone, the state of the art is roughly in this range.

---

## 6. Hybrid Scoring

**Q28. Walk me through your confidence formula.**
We convert the 5-way probability to a single ML percent with `ml% = Σ p_i · (i-1) / 4 · 100`. Separately we count hedges and boosters and compute `rule% = clamp(50 + 10·(n_boost − n_hedge), 0, 100)`. The final score is `0.55·ml% + 0.45·rule%`.

**Q29. How did you pick the 0.55 / 0.45 weights?**
On a held-out validation slice we grid-searched weights in 0.05 steps and picked the pair that produced scores matching human judgement on 40 manually rated utterances. The blend that scored 37 / 40 was 0.55 / 0.45.

**Q30. What words are in your lexicon?**
40-plus hedges (maybe, i think, perhaps, not sure, kind of, might, possibly, guess, somewhat, unsure, probably, sort of, apparently, seems like, ...) and 30-plus boosters (definitely, certainly, absolutely, clearly, verified, without a doubt, no question, guaranteed, obviously, undoubtedly, 100%, ...).

**Q31. How do you prevent "sure" inside "not sure" from being double-counted?**
We sort all candidate phrases by length, descending, and scan the text greedily with longest-match-first. A high-confidence match is only accepted if its span does not overlap an already-claimed low-confidence span.

**Q32. What happens if the ML model fails to load?**
The FastAPI backend detects the missing pickle and falls back to rule-only scoring. The frontend still shows a valid confidence number with the hedge / booster highlights — the app never crashes because of a missing model.

---

## 7. System Architecture

**Q33. Draw your architecture.**
User → Next.js page → FastAPI `/api/predict` → preprocess → TF-IDF vectoriser → Gradient Boosting classifier → probability vector → hybrid blender → JSON response → Next.js UI renders gauge, charts, highlights.

**Q34. Why FastAPI?**
Three reasons: native async support, automatic OpenAPI docs at `/docs`, and Pydantic schema validation on request and response. It is also faster than Flask for our use case.

**Q35. Why Next.js 14 App Router?**
The App Router gives us per-route server components, built-in image optimisation, and streaming responses. We use server-side rewrites to proxy `/api/*` to the FastAPI backend without CORS pain.

**Q36. How does the frontend talk to the backend?**
`next.config.js` sets up a rewrite: any request to `/api/:path*` is proxied to `http://localhost:8000/api/:path*`. From the browser's perspective everything is same-origin, so no CORS preflight is needed.

**Q37. What state management library do you use?**
None beyond React's built-in `useState` and `useEffect`. Prediction history is persisted to `localStorage` under the key `scai.history.v1`, capped at 20 items. No Redux / Zustand / Jotai — the app is simple enough that it would be over-engineering.

---

## 8. Frontend

**Q38. Why Tailwind CSS?**
It pairs well with the Apple-inspired design system: utility classes keep the component files focused on structure, custom tokens (`apple.black`, `apple.gray`, `apple.blue`) centralise the palette, and JIT compilation keeps the production CSS under 20 KB.

**Q39. Why Framer Motion?**
For the gauge animation (spring-based needle), the hero fade-in, and the staggered reveal of the analyser results. Each animation is under 40 lines and the API is declarative.

**Q40. What does your dark mode toggle do?**
It adds the class `dark` to `<html>` and `<body>` and writes the preference to `localStorage`. On initial page load an inline script reads `localStorage` (or `prefers-color-scheme`) before the React tree hydrates, so there is no flash of incorrect theme.

**Q41. How do you export the report as PDF?**
With `jspdf` loaded via dynamic `import()` so the bundle stays small. When the user clicks Export we render the current result into a text canvas and pipe it into jsPDF's `doc.text()` + `doc.save()`.

**Q42. Is the app mobile-friendly?**
Yes. The Tailwind breakpoints `sm:`, `md:`, `lg:` adjust the grid and font sizes. The Analyzer section drops from two columns to one at `< md`, and the hero headline shrinks from 72 px to 44 px at `< sm`. Tested down to 375 px (iPhone SE).

---

## 9. Deployment and Engineering

**Q43. How do I run the project?**
Backend: `cd backend && pip install -r requirements.txt && uvicorn main:app --reload`. Frontend: `cd frontend && npm install && npm run dev`. Training: `cd model && python train.py` (produces `artifacts/best_model.pkl`).

**Q44. How large is the trained model?**
The Gradient Boosting + TF-IDF pipeline pickles to roughly 900 KB. It loads in about 35 ms on a cold start and serves inference in under a millisecond per request.

**Q45. How do you handle errors in the backend?**
FastAPI's Pydantic schemas raise 422 for malformed input. Unknown model states raise 500 with a JSON body `{"detail": ...}`. The frontend wraps `fetch` in a try/catch and shows a friendly inline error without crashing the page.

**Q46. What happens if the backend is down?**
The frontend shows a toast ("Could not reach the model server — showing last result"). Because prediction history is in `localStorage`, the user can still browse previous results.

---

## 10. Limitations and Future Work

**Q47. What are the limitations?**
Three main ones. (1) The 5-class target is hard — inter-annotator agreement caps accuracy around 55 %. (2) The model is English-only. (3) It sees only text — cues like pacing and tone of voice are unavailable by construction.

**Q48. What would you improve next?**
Fine-tune DistilRoBERTa with class-balanced focal loss (target F1 > 0.45), augment the Very-High class from TED and investor-call transcripts, add multimodal prosody scoring when audio is available, and ship a Chrome extension that scores email drafts in-place.

---

*Prepared by Parameshwar Reddy · April 2026*
