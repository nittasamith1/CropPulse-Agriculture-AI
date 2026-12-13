"""
CropPulse – General Crop Care & Cultural Precaution Guidance
Provides safe, non-chemical baseline precautions for leaf scan results.
Detailed, evidence-grounded guidance is supplied by the RAG + Gemini Assistant (Phase 6).
"""

from typing import Dict, Any
from backend.ai.crop_catalog import extract_crop_name

_HEALTHY_CARE = {
    "treatments": [
        "No disease treatment is needed based on this scan.",
        "Continue routine scouting of upper and lower leaf surfaces.",
    ],
    "prevention": [
        "Water at the soil root zone rather than overhead to keep foliage dry.",
        "Maintain adequate plant spacing and airflow.",
        "Practice seasonal crop rotation and clean field sanitation.",
    ],
    "pesticides": [],
    "organic": [],
}

_GENERAL_DISEASE_PRECAUTIONS = {
    "treatments": [
        "Inspect nearby plants to check whether spots or lesions are spreading.",
        "Carefully remove severely damaged lower leaves if appropriate and dispose of debris away from the field.",
        "Ask the CropPulse AI Assistant or consult a local agricultural extension officer for verified management options.",
    ],
    "prevention": [
        "Avoid overhead irrigation and working among plants while foliage is wet.",
        "Improve air circulation through proper spacing and pruning.",
        "Sanitize pruning tools between plants and apply clean mulch to reduce soil splash.",
    ],
    "pesticides": [],
    "organic": [],
}


def get_disease_recommendations(disease_class_key: str, is_healthy: bool = False) -> Dict[str, Any]:
    """Return safe, non-prescriptive cultural precautions for a leaf scan."""
    if is_healthy:
        return dict(_HEALTHY_CARE)
    return dict(_GENERAL_DISEASE_PRECAUTIONS)


def get_crop_from_class(disease_class_key: str) -> str:
    """Extract clean crop name from model class key."""
    return extract_crop_name(disease_class_key) or "Crop"
