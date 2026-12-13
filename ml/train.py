import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional

import joblib
import pandas as pd
from sklearn.calibration import CalibratedClassifierCV
from sklearn.ensemble import RandomForestClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score
from sklearn.model_selection import StratifiedKFold, cross_val_score
from sklearn.preprocessing import LabelEncoder
from sklearn.svm import LinearSVC

from ml.dataset_loader import RAW_DIR, TEST_DIR, TRAIN_DIR, prepare_and_split_dataset
from ml.evaluate import evaluate_model
from ml.model_registry import (
    ARTIFACTS_DIR,
    CLASSIFIER_PATH,
    LABEL_ENCODER_PATH,
    REPORTS_DIR,
    VECTORIZER_PATH,
    save_model_metadata,
)
from ml.preprocess import clean_resume_text

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
logger = logging.getLogger(__name__)


def _train_and_compare(
    raw_file: Optional[Path],
    split_prefix: str,
    model_version: str,
    random_state: int,
    save_as_active_artifacts: bool,
    eval_output_name: str,
) -> Dict[str, Any]:
    """
    Train & compare LogisticRegression, LinearSVC, and RandomForest using:
    - Leakage-free splitting (near-duplicate removal + group/stratified split)
    - Stratified 5-fold CV on training data ONLY
    - Model selection on validation Macro-F1 (held-out test set untouched until final evaluation)
    """
    dataset_stats = prepare_and_split_dataset(
        file_path=raw_file,
        random_state=random_state,
        split_prefix=split_prefix,
    )

    prefix = f"{split_prefix}_" if split_prefix else ""
    train_df = pd.read_csv(TRAIN_DIR / f"{prefix}train.csv")
    val_df = pd.read_csv(TRAIN_DIR / f"{prefix}val.csv")
    test_path = TEST_DIR / f"{prefix}test.csv"

    X_train_text = train_df["resume_text"].astype(str).map(clean_resume_text)
    X_val_text = val_df["resume_text"].astype(str).map(clean_resume_text)

    label_encoder = LabelEncoder()
    y_train = label_encoder.fit_transform(train_df["category"].astype(str))
    y_val = label_encoder.transform(val_df["category"].astype(str))

    vectorizer = TfidfVectorizer(
        ngram_range=(1, 2),
        max_features=5000,
        sublinear_tf=True,
        stop_words="english",
    )
    X_train = vectorizer.fit_transform(X_train_text)
    X_val = vectorizer.transform(X_val_text)

    min_class_count = int(pd.Series(y_train).value_counts().min())
    cv_folds = max(2, min(5, min_class_count))
    cv = StratifiedKFold(n_splits=cv_folds, shuffle=True, random_state=random_state)

    candidates = {
        "LogisticRegression": LogisticRegression(max_iter=1000, C=2.0, random_state=random_state),
        "LinearSVC": CalibratedClassifierCV(LinearSVC(C=1.0, random_state=random_state), cv=min(3, cv_folds)),
        "RandomForest": RandomForestClassifier(n_estimators=200, random_state=random_state, n_jobs=-1),
    }

    comparison_table: Dict[str, Dict[str, float]] = {}
    best_name = ""
    best_model = None
    best_val_f1 = -1.0

    for name, clf in candidates.items():
        cv_scores = cross_val_score(clf, X_train, y_train, cv=cv, scoring="f1_macro")
        clf.fit(X_train, y_train)
        val_preds = clf.predict(X_val)
        val_f1 = float(f1_score(y_val, val_preds, average="macro", zero_division=0))
        val_acc = float(accuracy_score(y_val, val_preds))

        comparison_table[name] = {
            "cv_f1_macro_mean": round(float(cv_scores.mean()), 4),
            "cv_f1_macro_std": round(float(cv_scores.std()), 4),
            "val_f1_macro": round(val_f1, 4),
            "val_accuracy": round(val_acc, 4),
        }
        logger.info(
            "[%s] %s -> CV F1: %.4f (+/- %.4f), Val F1: %.4f",
            dataset_stats["source"],
            name,
            cv_scores.mean(),
            cv_scores.std(),
            val_f1,
        )
        if val_f1 > best_val_f1:
            best_val_f1 = val_f1
            best_name = name
            best_model = clf

    # Save artifacts (either active production artifacts or benchmark-specific temp artifacts)
    if save_as_active_artifacts:
        ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
        clf_path, vec_path, le_path = CLASSIFIER_PATH, VECTORIZER_PATH, LABEL_ENCODER_PATH
    else:
        bench_dir = ARTIFACTS_DIR / "benchmarks" / split_prefix
        bench_dir.mkdir(parents=True, exist_ok=True)
        clf_path = bench_dir / "classifier.joblib"
        vec_path = bench_dir / "vectorizer.joblib"
        le_path = bench_dir / "label_encoder.joblib"

    joblib.dump(best_model, clf_path)
    joblib.dump(vectorizer, vec_path)
    joblib.dump(label_encoder, le_path)

    metadata = {
        "model_version": model_version,
        "model_name": best_name,
        "vectorizer": "TfidfVectorizer(ngram_range=(1,2), max_features=5000, sublinear_tf=True)",
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "random_state": random_state,
        "dataset_source": dataset_stats["source"],
        "is_synthetic_demo": dataset_stats["is_synthetic_demo"],
        "split_strategy": dataset_stats["split_strategy"],
        "exact_duplicates_removed": dataset_stats["exact_duplicates_removed"],
        "near_duplicates_removed": dataset_stats["near_duplicates_removed"],
        "leakage_overlap_count": dataset_stats["leakage_overlap_count"],
        "train_samples": dataset_stats["train_records"],
        "val_samples": dataset_stats["val_records"],
        "test_samples": dataset_stats["test_records"],
        "num_classes": dataset_stats["num_classes"],
        "classes": list(label_encoder.classes_),
        "cv_folds": cv_folds,
        "model_comparison": comparison_table,
        "best_validation_f1_macro": round(best_val_f1, 4),
    }
    if save_as_active_artifacts:
        save_model_metadata(metadata)

    eval_report = evaluate_model(
        clf_path=clf_path,
        vec_path=vec_path,
        le_path=le_path,
        test_path=test_path,
        metadata=metadata,
        output_filename=eval_output_name,
        plot_prefix=prefix,
    )
    return {"metadata": metadata, "evaluation": eval_report}


def train_resume_classifier(
    model_version: str = "v1.1.0",
    random_state: int = 42,
) -> Dict[str, Any]:
    # 1. Train & evaluate active 10-class CSE Tech Classifier (synthetic demo dataset)
    synth_res = _train_and_compare(
        raw_file=RAW_DIR / "synthetic_resumes_demo.csv",
        split_prefix="",
        model_version=model_version,
        random_state=random_state,
        save_as_active_artifacts=True,
        eval_output_name="evaluation_report.json",
    )

    # 2. If Apache-2.0 real-world dataset exists, train & evaluate real-world benchmark separately
    real_res = None
    hf_path = RAW_DIR / "hf_resume_domains_apache2.csv"
    if hf_path.exists():
        real_res = _train_and_compare(
            raw_file=hf_path,
            split_prefix="real_world",
            model_version=f"{model_version}-rw",
            random_state=random_state,
            save_as_active_artifacts=False,
            eval_output_name="real_world_evaluation_report.json",
        )

    return {"synthetic_pipeline": synth_res, "real_world_benchmark": real_res}


if __name__ == "__main__":
    result = train_resume_classifier()
    print("=== SYNTHETIC 10-CLASS CSE MODEL ===")
    print(json.dumps(result["synthetic_pipeline"]["evaluation"], indent=2))
    if result.get("real_world_benchmark"):
        print("=== REAL-WORLD APACHE-2.0 BENCHMARK ===")
        print(json.dumps(result["real_world_benchmark"]["evaluation"], indent=2))
