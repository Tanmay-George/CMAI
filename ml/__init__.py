"""CampusMind AI — Standalone Machine Learning Package.

Provides energy forecasting and contextual anomaly detection with clean
Python/dict contracts and zero dependency on FastAPI or React.
"""

from .detector import ContextualAnomalyDetector
from .predictor import CampusEnergyPredictor

__all__ = ["CampusEnergyPredictor", "ContextualAnomalyDetector"]
