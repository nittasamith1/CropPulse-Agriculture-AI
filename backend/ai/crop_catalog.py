"""
CropPulse – Canonical Crop Registry & Alias Resolution
Aligned with the approved Dataset Research & Validation Strategy:
initial priority targets focus on high-impact Indian crops where verified
training and validation datasets are tracked (Paddy, Maize, Tomato, Chilli).
Additional crops are only activated once verified labeled field data exists.
"""

from typing import Dict, List, Optional, Sequence, Set


PRIORITY_4_CROPS: List[Dict[str, object]] = [
    {"name": "Paddy", "emoji": "🌾", "aliases": ("paddy", "rice", "oryza sativa")},
    {"name": "Maize", "emoji": "🌽", "aliases": ("maize", "corn", "corn (maize)")},
    {"name": "Tomato", "emoji": "🍅", "aliases": ("tomato",)},
    {"name": "Chilli", "emoji": "🌶️", "aliases": ("chilli", "chili", "mirchi", "chilli pepper")},
]

# Backward-compatible export name used across training & API modules
TARGET_20_CROPS = PRIORITY_4_CROPS
TARGET_CROP_NAMES: List[str] = [str(item["name"]) for item in PRIORITY_4_CROPS]

_ALIAS_TO_CANONICAL: Dict[str, str] = {}
for _item in PRIORITY_4_CROPS:
    _canonical = str(_item["name"])
    _ALIAS_TO_CANONICAL[_canonical.lower()] = _canonical
    for _alias in _item["aliases"]:  # type: ignore[attr-defined]
        _ALIAS_TO_CANONICAL[str(_alias).lower()] = _canonical


def normalize_target_crop(crop_name: Optional[str]) -> Optional[str]:
    """
    Resolve a user-selected crop name or dataset folder prefix into one of the
    priority CropPulse crops (Paddy, Maize, Tomato, Chilli). Returns None otherwise.
    """
    if not crop_name:
        return None
    cleaned = crop_name.strip().lower().replace("_", " ")
    if cleaned in _ALIAS_TO_CANONICAL:
        return _ALIAS_TO_CANONICAL[cleaned]
    no_parens = cleaned.split("(")[0].replace(",", "").strip()
    return _ALIAS_TO_CANONICAL.get(no_parens)


def extract_raw_crop_name(class_key: str) -> str:
    """Extract readable crop name from a 'Crop___Disease' or 'Crop/Disease' class key."""
    if "___" in class_key:
        raw_crop = class_key.split("___", 1)[0]
    elif "/" in class_key:
        raw_crop = class_key.split("/", 1)[0]
    else:
        raw_crop = class_key
    raw_crop = raw_crop.replace("_", " ").split("(")[0].replace(",", "").strip()
    return raw_crop.title()


def extract_crop_name(class_key: str) -> str:
    """
    Extract crop name from a model class key, mapping to canonical priority names
    (e.g. 'Corn_(maize)___Common_rust_' -> 'Maize') when applicable.
    """
    raw = extract_raw_crop_name(class_key)
    canonical = normalize_target_crop(raw)
    return canonical if canonical else raw


def get_trained_target_crops(class_keys: Sequence[str]) -> Set[str]:
    """Return the subset of priority crops present in the loaded checkpoint classes."""
    trained: Set[str] = set()
    for key in class_keys:
        canonical = normalize_target_crop(extract_raw_crop_name(key))
        if canonical:
            trained.add(canonical)
    return trained
