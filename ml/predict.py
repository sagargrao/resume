import logging
from typing import Any, Dict, List, Optional

import joblib
import numpy as np

from ml.model_registry import (
    CLASSIFIER_PATH,
    LABEL_ENCODER_PATH,
    VECTORIZER_PATH,
    artifacts_exist,
    load_model_metadata,
)
from ml.preprocess import clean_resume_text

logger = logging.getLogger(__name__)


class ResumeClassifierService:
    """Loads trained TF-IDF + Classifier artifacts once and serves predictions."""

    def __init__(self) -> None:
        self.classifier = None
        self.vectorizer = None
        self.label_encoder = None
        self.metadata: Optional[Dict[str, Any]] = None
        self.load_error: Optional[str] = None

    def load(self) -> bool:
        if not artifacts_exist():
            self.load_error = "Trained model artifacts not found. Run 'python -m ml.train' first."
            logger.warning(self.load_error)
            return False
        try:
            self.classifier = joblib.load(CLASSIFIER_PATH)
            self.vectorizer = joblib.load(VECTORIZER_PATH)
            self.label_encoder = joblib.load(LABEL_ENCODER_PATH)
            self.metadata = load_model_metadata()
            self.load_error = None
            logger.info(
                "Loaded trained resume classifier (%s, version=%s)",
                self.metadata.get("model_name") if self.metadata else "unknown",
                self.metadata.get("model_version") if self.metadata else "unknown",
            )
            return True
        except Exception as exc:
            self.load_error = f"Failed to load model artifacts: {exc}"
            logger.error(self.load_error)
            return False

    @property
    def is_ready(self) -> bool:
        return self.classifier is not None and self.vectorizer is not None and self.label_encoder is not None

    def predict(self, resume_text: str, top_k: int = 3) -> Dict[str, Any]:
        if not self.is_ready:
            raise RuntimeError(self.load_error or "Model artifacts are not loaded.")

        cleaned = clean_resume_text(resume_text)
        if len(cleaned) < 15:
            raise ValueError("Resume text is too short for classification.")

        features = self.vectorizer.transform([cleaned])
        pred_idx = int(self.classifier.predict(features)[0])
        predicted_category = str(self.label_encoder.inverse_transform([pred_idx])[0])

        top_predictions: List[Dict[str, Any]] = []
        if hasattr(self.classifier, "predict_proba"):
            probs = self.classifier.predict_proba(features)[0]
            sorted_indices = np.argsort(probs)[::-1][:top_k]
            for idx in sorted_indices:
                top_predictions.append({
                    "category": str(self.label_encoder.inverse_transform([int(idx)])[0]),
                    "score": round(float(probs[idx]), 4),
                })
        else:
            top_predictions.append({"category": predicted_category, "score": None})

        return {
            "predicted_category": predicted_category,
            "top_predictions": top_predictions,
            "model_version": self.metadata.get("model_version") if self.metadata else "unknown",
            "model_type": self.metadata.get("model_name") if self.metadata else "unknown",
        }


_classifier_service: Optional[ResumeClassifierService] = None


def get_classifier_service() -> ResumeClassifierService:
    global _classifier_service
    if _classifier_service is None:
        _classifier_service = ResumeClassifierService()
    return _classifier_service
