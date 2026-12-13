import json
from pathlib import Path
from typing import Any, Dict, Optional

ML_DIR = Path(__file__).resolve().parent
ARTIFACTS_DIR = ML_DIR / "artifacts"
REPORTS_DIR = ML_DIR / "reports"

CLASSIFIER_PATH = ARTIFACTS_DIR / "classifier.joblib"
VECTORIZER_PATH = ARTIFACTS_DIR / "vectorizer.joblib"
LABEL_ENCODER_PATH = ARTIFACTS_DIR / "label_encoder.joblib"
METADATA_PATH = ARTIFACTS_DIR / "model_metadata.json"
EVALUATION_REPORT_PATH = REPORTS_DIR / "evaluation_report.json"
REAL_WORLD_EVALUATION_REPORT_PATH = REPORTS_DIR / "real_world_evaluation_report.json"


def save_model_metadata(metadata: Dict[str, Any]) -> Path:
    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    with open(METADATA_PATH, "w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2)
    return METADATA_PATH


def load_model_metadata() -> Optional[Dict[str, Any]]:
    if not METADATA_PATH.exists():
        return None
    with open(METADATA_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def load_evaluation_report() -> Optional[Dict[str, Any]]:
    if not EVALUATION_REPORT_PATH.exists():
        return None
    with open(EVALUATION_REPORT_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def load_real_world_evaluation_report() -> Optional[Dict[str, Any]]:
    if not REAL_WORLD_EVALUATION_REPORT_PATH.exists():
        return None
    with open(REAL_WORLD_EVALUATION_REPORT_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def artifacts_exist() -> bool:
    return (
        CLASSIFIER_PATH.exists()
        and VECTORIZER_PATH.exists()
        and LABEL_ENCODER_PATH.exists()
        and METADATA_PATH.exists()
    )
