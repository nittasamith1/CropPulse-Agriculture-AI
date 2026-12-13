"""
CropPulse – NLP Text Preprocessing for Farmer Query Intent Classification
Normalizes, tokenizes, filters non-informative stopwords (while preserving key
interrogatives and agricultural action cues), and lemmatizes/normalizes tokens.
Works reliably even offline when NLTK WordNet/stopwords corpora are absent.
"""

import re
from functools import lru_cache
from typing import List, Optional, Set

try:
    import nltk
    from nltk.tokenize import RegexpTokenizer
    _TOKENIZER = RegexpTokenizer(r"[a-z]+")
except ImportError:
    nltk = None
    _TOKENIZER = None

# 5 canonical CropPulse farmer intent categories
INTENT_LABELS: List[str] = [
    "disease_identification",
    "treatment_information",
    "disease_prevention",
    "irrigation_information",
    "general_agricultural_information",
]

INTENT_DISPLAY_NAMES = {
    "disease_identification": "Disease Identification",
    "treatment_information": "Treatment & Management",
    "disease_prevention": "Disease Prevention",
    "irrigation_information": "Irrigation & Watering",
    "general_agricultural_information": "General Agricultural Guidance",
}

# Preserve interrogative and intent-bearing words that standard stopword lists strip
PRESERVED_CUE_WORDS: Set[str] = {
    "what", "why", "how", "when", "where", "which",
    "should", "can", "could", "would", "do", "does",
    "before", "after", "between", "during", "without",
    "no", "not", "never", "too", "much", "many", "often",
    "prevent", "treat", "cure", "stop", "control", "manage",
    "water", "watering", "irrigate", "irrigation", "dry", "wet",
}

BASE_FILLER_STOPWORDS: Set[str] = {
    "a", "an", "the", "is", "are", "was", "were", "am", "be", "been", "being",
    "i", "me", "my", "we", "our", "you", "your", "he", "she", "it", "its", "they", "their",
    "this", "that", "these", "those", "there", "here",
    "and", "or", "but", "if", "so", "for", "of", "on", "in", "at", "to", "from", "by", "with", "about",
    "have", "has", "had", "got", "get", "getting",
    "please", "tell", "hey", "hi", "hello", "sir", "madam",
}

_WORD_RE = re.compile(r"[a-z]+")


@lru_cache(maxsize=1)
def _load_nltk_resources():
    """Optionally load WordNet lemmatizer and NLTK stopwords if locally cached."""
    lemmatizer = None
    nltk_stops: Set[str] = set()

    if nltk is not None:
        try:
            nltk.data.find("corpora/wordnet")
            from nltk.stem import WordNetLemmatizer
            lemmatizer = WordNetLemmatizer()
        except LookupError:
            lemmatizer = None

        try:
            nltk.data.find("corpora/stopwords")
            from nltk.corpus import stopwords
            nltk_stops = set(stopwords.words("english"))
        except LookupError:
            nltk_stops = set()

    effective_stops = (BASE_FILLER_STOPWORDS | nltk_stops) - PRESERVED_CUE_WORDS
    return lemmatizer, effective_stops


def _fallback_stem_token(token: str) -> str:
    """Lightweight deterministic singular/inflection normalization when WordNet is unavailable."""
    if token == "leaves":
        return "leaf"
    if len(token) <= 4:
        return token
    if token.endswith("ies") and len(token) > 5:
        return token[:-3] + "y"
    if token.endswith("ing") and len(token) > 6:
        stem = token[:-3]
        if stem in {"water", "prevent", "spread", "spray", "wilt", "rot", "treat", "plant"}:
            return stem
        return stem + "e" if stem.endswith(("cur", "prun", "irrigat")) else stem
    if token.endswith("ed") and len(token) > 5:
        stem = token[:-2]
        if stem in {"infect", "water", "spot", "cur", "treat", "spray", "prevent"}:
            return stem
    if token.endswith("es") and len(token) > 5 and token[-3] in {"s", "x", "z", "h"}:
        return token[:-2]
    if token.endswith("s") and not token.endswith("ss") and len(token) > 4:
        return token[:-1]
    return token


def normalize_query_tokens(text: Optional[str]) -> List[str]:
    """Lowercase, clean, tokenize, filter filler stopwords, and lemmatize tokens."""
    if not text or not isinstance(text, str):
        return []

    cleaned = text.lower().strip()
    cleaned = re.sub(r"['’]s\b", "", cleaned)
    cleaned = re.sub(r"n['’]t\b", " not", cleaned)
    raw_tokens = _TOKENIZER.tokenize(cleaned) if _TOKENIZER is not None else _WORD_RE.findall(cleaned)

    lemmatizer, stop_words = _load_nltk_resources()
    processed: List[str] = []
    for tok in raw_tokens:
        if len(tok) < 2 or tok in stop_words:
            continue
        if lemmatizer is not None:
            lemma = lemmatizer.lemmatize(tok, pos="v")
            if lemma == tok:
                lemma = lemmatizer.lemmatize(tok, pos="n")
        else:
            lemma = _fallback_stem_token(tok)
        processed.append(lemma)
    return processed


def preprocess_farmer_query(text: Optional[str]) -> str:
    """
    Deterministic top-level preprocessor compatible with Scikit-learn TfidfVectorizer
    serialization via joblib (no unpickleable lambdas or closures).
    """
    return " ".join(normalize_query_tokens(text))
