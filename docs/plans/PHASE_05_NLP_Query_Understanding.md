# Phase 5 — NLP (Farmer Query Understanding / Intent Classifier)

**Goal:** Build a lightweight, transparent, and fast NLP pipeline to classify farmer questions into the five core intent categories so the assistant and backend can route queries appropriately.

---

## 1. Objectives
1. Curate and label a clean dataset of farmer queries spanning all **5 intent categories**.
2. Implement standard NLP text preprocessing and tokenization using **NLTK** and **Scikit-learn**.
3. Vectorize text using **TF-IDF** (unigrams + bigrams) and train a **Logistic Regression** classifier.
4. Evaluate classification performance rigorously and integrate it as a fast backend inference component.

---

## 2. Intent Categories

| Intent Label | Description | Example Farmer Query |
| :--- | :--- | :--- |
| `disease_identification` | Identifying symptoms, spots, wilting, or leaf damage | *"Why are my tomato leaves turning yellow?"* |
| `treatment_information` | Asking how to cure or manage an identified disease | *"How can I treat this disease?"* |
| `disease_prevention` | Asking how to avoid infection or protect healthy crops | *"How can I prevent crop infection?"* |
| `irrigation_information` | Watering schedules, frequency, and moisture guidance | *"How often should I water my crop?"* |
| `general_agricultural_information` | Broad farming, soil, planting, or general crop questions | *"What is happening to my plant?"* / *"When should I sow maize?"* |

---

## 3. Detailed Tasks
1. **Dataset Curation (`datasets/nlp/farmer_queries.csv`):**
   - Collect/author a well-balanced, non-trivial dataset (e.g., 500–1,000+ diverse, realistic farmer queries with varied phrasing, typos/colloquial English, and crop names).
   - Perform stratified train/test split (80/20) ensuring no duplicate queries leak across splits.
2. **Text Preprocessing (`ai_models/nlp_intent/preprocess.py`):**
   - Lowercasing, punctuation/special-character normalization, tokenization (NLTK), stopword handling (carefully preserving interrogative/action cues like *how*, *prevent*, *treat*, *water*), and lemmatization.
3. **TF-IDF + Logistic Regression Pipeline (`ai_models/nlp_intent/train_intent.py`):**
   - Build a unified `Pipeline([("tfidf", TfidfVectorizer(ngram_range=(1, 2))), ("clf", LogisticRegression(...))])`.
   - Tune regularization (`C`) and n-gram parameters via cross-validation.
   - Add a confidence threshold / fallback rule for out-of-scope or ambiguous queries.
4. **Evaluation (`ai_models/nlp_intent/evaluate_intent.py`):**
   - Report **Accuracy**, **Per-class Precision, Recall, F1-score**, **Confusion Matrix**, and top indicative n-grams per intent.
   - Export `ai_models/saved_models/intent_classifier.pkl` and `intent_metrics.json`.
5. **Backend Wrapper (`backend/ai/nlp/`):**
   - Implement `IntentClassifierService` returning `intent`, `confidence`, and `all_scores` in sub-10ms latency.

---

## 4. Deliverable & Exit Criteria
- Curated `datasets/nlp/farmer_queries.csv` and trained `intent_classifier.pkl`.
- Evaluation report + confusion matrix proving reliable intent routing across all 5 categories.
- Unit tests validating edge cases (empty string, mixed-intent queries, phrasing variations).
