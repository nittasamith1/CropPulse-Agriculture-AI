"""
CropPulse – ML Disease Risk Preprocessing Pipeline
Shared feature engineering and scikit-learn preprocessing for training and inference.
"""

from typing import List
import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

CORE_INPUT_COLUMNS: List[str] = ["temperature", "humidity", "rainfall", "month"]
SENSOR_MINMAX_COLUMNS: List[str] = ["temp_min", "temp_max", "hum_min", "hum_max"]

SUPPORTED_RISK_CROPS: List[str] = ["Grapevine", "Grape"]

RISK_THRESHOLDS = {
    "low_max": 0.30,
    "medium_max": 0.65,
}


class CyclicMonthFeatureEngineer(BaseEstimator, TransformerMixin):
    """
    Derive cyclic seasonal features (month_sin, month_cos) from calendar month (1-12)
    and optional diurnal spread features if sensor min/max columns are included.
    """

    def __init__(self, include_minmax: bool = False):
        self.include_minmax = include_minmax

    def fit(self, X: pd.DataFrame, y=None):
        return self

    def transform(self, X: pd.DataFrame) -> pd.DataFrame:
        df = X.copy()
        month_vals = pd.to_numeric(df["month"], errors="coerce").fillna(6.0).clip(1, 12)
        df["month_sin"] = np.sin(2.0 * np.pi * month_vals / 12.0)
        df["month_cos"] = np.cos(2.0 * np.pi * month_vals / 12.0)

        cols = ["temperature", "humidity", "rainfall", "month_sin", "month_cos"]
        if self.include_minmax:
            for c in SENSOR_MINMAX_COLUMNS:
                if c not in df.columns:
                    df[c] = df["temperature"] if "temp" in c else df["humidity"]
            df["temp_range"] = df["temp_max"] - df["temp_min"]
            df["hum_range"] = df["hum_max"] - df["hum_min"]
            cols.extend(SENSOR_MINMAX_COLUMNS + ["temp_range", "hum_range"])

        return df[cols]


def build_preprocessor(include_minmax: bool = False) -> Pipeline:
    """Build leak-free preprocessing pipeline returning scaled numpy arrays."""
    num_cols = ["temperature", "humidity", "rainfall", "month_sin", "month_cos"]
    if include_minmax:
        num_cols = num_cols + SENSOR_MINMAX_COLUMNS + ["temp_range", "hum_range"]

    numeric_transformer = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler()),
        ]
    )

    col_transformer = ColumnTransformer(
        transformers=[("num", numeric_transformer, num_cols)],
        remainder="drop",
    )

    return Pipeline(
        steps=[
            ("feature_engineer", CyclicMonthFeatureEngineer(include_minmax=include_minmax)),
            ("column_transformer", col_transformer),
        ]
    )


def probability_to_risk_tier(prob_disease: float) -> str:
    """Map calibrated probability of disease occurrence to Low / Medium / High tier."""
    if prob_disease >= RISK_THRESHOLDS["medium_max"]:
        return "High"
    if prob_disease >= RISK_THRESHOLDS["low_max"]:
        return "Medium"
    return "Low"
