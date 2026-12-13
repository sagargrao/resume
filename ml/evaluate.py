import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional

import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
)

from ml.dataset_loader import RAW_DIR, TEST_DIR
from ml.matching import get_semantic_matcher
from ml.model_registry import (
    CLASSIFIER_PATH,
    LABEL_ENCODER_PATH,
    REPORTS_DIR,
    VECTORIZER_PATH,
    load_model_metadata,
)
from ml.preprocess import clean_resume_text

logger = logging.getLogger(__name__)


def _save_confusion_matrix_plot(cm: np.ndarray, labels: List[str], out_path: Path, title_suffix: str = "") -> None:
    fig, ax = plt.subplots(figsize=(10, 8))
    im = ax.imshow(cm, interpolation="nearest", cmap=plt.cm.Blues)
    ax.figure.colorbar(im, ax=ax)
    ax.set(
        xticks=np.arange(len(labels)),
        yticks=np.arange(len(labels)),
        xticklabels=labels,
        yticklabels=labels,
        ylabel="True Category",
        xlabel="Predicted Category",
        title=f"Confusion Matrix (Held-Out Test Set){title_suffix}",
    )
    plt.setp(ax.get_xticklabels(), rotation=45, ha="right", rotation_mode="anchor", fontsize=8)
    plt.setp(ax.get_yticklabels(), fontsize=8)

    thresh = cm.max() / 2.0 if cm.size else 0
    for i in range(cm.shape[0]):
        for j in range(cm.shape[1]):
            ax.text(
                j, i, format(cm[i, j], "d"),
                ha="center", va="center",
                color="white" if cm[i, j] > thresh else "black",
                fontsize=8,
            )
    fig.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)


def _save_per_class_f1_plot(report_dict: Dict[str, Any], labels: List[str], out_path: Path) -> None:
    f1_scores = [report_dict[lbl]["f1-score"] for lbl in labels if lbl in report_dict]
    valid_labels = [lbl for lbl in labels if lbl in report_dict]

    fig, ax = plt.subplots(figsize=(10, 5))
    y_pos = np.arange(len(valid_labels))
    ax.barh(y_pos, f1_scores, color="#6366F1")
    ax.set_yticks(y_pos)
    ax.set_yticklabels(valid_labels, fontsize=9)
    ax.set_xlim(0, 1.05)
    ax.set_xlabel("F1-Score")
    ax.set_title("Per-Class F1-Score on Held-Out Test Set")
    for idx, val in enumerate(f1_scores):
        ax.text(val + 0.015, idx, f"{val:.2f}", va="center", fontsize=8)
    fig.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)


def evaluate_semantic_matcher(pairs_file: Optional[Path] = None, max_pairs: int = 200) -> Dict[str, Any]:
    """Evaluate pretrained SentenceTransformer matching on labelled resume-JD pairs."""
    if pairs_file is None:
        hf_pairs = RAW_DIR / "hf_jd_matching_pairs_apache2.csv"
        pairs_file = hf_pairs if hf_pairs.exists() else (RAW_DIR / "jd_matching_pairs_demo.csv")

    if not pairs_file.exists():
        return {"evaluated": False, "reason": "No labelled JD matching pairs file found."}

    df = pd.read_csv(pairs_file).head(max_pairs)
    matcher = get_semantic_matcher()
    matcher.load()

    pos_scores = []
    neg_scores = []
    precision_at_1_hits = 0
    total_queries = 0

    for jd, group in df.groupby("job_description"):
        labels_in_group = set(group["label"].astype(int).tolist())
        scored = []
        for _, row in group.iterrows():
            sim = matcher.compute_similarity(str(row["resume_text"]), str(jd))
            lbl = int(row["label"])
            scored.append((sim, lbl))
            if lbl == 1:
                pos_scores.append(sim)
            else:
                neg_scores.append(sim)
        if 1 in labels_in_group and 0 in labels_in_group:
            scored.sort(key=lambda x: x[0], reverse=True)
            total_queries += 1
            if scored[0][1] == 1:
                precision_at_1_hits += 1

    return {
        "evaluated": True,
        "matching_backend": matcher.backend_mode,
        "embedding_model": matcher.model_name if matcher.is_loaded else "tfidf_fallback",
        "pairs_source": pairs_file.name,
        "is_synthetic_pairs": "synthetic" in pairs_file.name or "demo" in pairs_file.name,
        "total_pairs_evaluated": int(len(df)),
        "ranking_queries_with_both_labels": total_queries,
        "precision_at_1": round(precision_at_1_hits / total_queries, 4) if total_queries else None,
        "mean_positive_similarity": round(float(np.mean(pos_scores)), 2) if pos_scores else 0.0,
        "mean_negative_similarity": round(float(np.mean(neg_scores)), 2) if neg_scores else 0.0,
        "similarity_separation_gap": round(
            (float(np.mean(pos_scores)) - float(np.mean(neg_scores))) if (pos_scores and neg_scores) else 0.0, 2
        ),
    }


def evaluate_model(
    clf_path: Path = CLASSIFIER_PATH,
    vec_path: Path = VECTORIZER_PATH,
    le_path: Path = LABEL_ENCODER_PATH,
    test_path: Path = TEST_DIR / "test.csv",
    metadata: Optional[Dict[str, Any]] = None,
    output_filename: str = "evaluation_report.json",
    plot_prefix: str = "",
) -> Dict[str, Any]:
    """Evaluate saved classifier artifacts on held-out test data."""
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    if not test_path.exists():
        raise FileNotFoundError(f"Test dataset not found at {test_path}.")

    clf = joblib.load(clf_path)
    vec = joblib.load(vec_path)
    le = joblib.load(le_path)
    metadata = metadata or load_model_metadata() or {}

    test_df = pd.read_csv(test_path)
    X_test = vec.transform(test_df["resume_text"].astype(str).map(clean_resume_text))
    y_true = le.transform(test_df["category"].astype(str))
    y_pred = clf.predict(X_test)

    labels = list(le.classes_)
    acc = float(accuracy_score(y_true, y_pred))
    prec = float(precision_score(y_true, y_pred, average="macro", zero_division=0))
    rec = float(recall_score(y_true, y_pred, average="macro", zero_division=0))
    f1 = float(f1_score(y_true, y_pred, average="macro", zero_division=0))
    cm = confusion_matrix(y_true, y_pred)
    cls_report = classification_report(y_true, y_pred, target_names=labels, output_dict=True, zero_division=0)

    cm_path = REPORTS_DIR / f"{plot_prefix}confusion_matrix.png"
    f1_path = REPORTS_DIR / f"{plot_prefix}per_class_f1.png"
    suffix = " (Real-World Apache-2.0)" if "real_world" in plot_prefix else " (Synthetic Demo)"
    _save_confusion_matrix_plot(cm, labels, cm_path, title_suffix=suffix)
    _save_per_class_f1_plot(cls_report, labels, f1_path)

    matching_eval = evaluate_semantic_matcher()

    report = {
        "model_version": metadata.get("model_version", "unknown"),
        "model_name": metadata.get("model_name", "unknown"),
        "trained_at": metadata.get("trained_at"),
        "dataset_source": metadata.get("dataset_source", "unknown"),
        "is_synthetic_demo": metadata.get("is_synthetic_demo", True),
        "split_strategy": metadata.get("split_strategy"),
        "leakage_overlap_count": metadata.get("leakage_overlap_count", 0),
        "near_duplicates_removed": metadata.get("near_duplicates_removed", 0),
        "train_samples": metadata.get("train_samples", 0),
        "val_samples": metadata.get("val_samples", 0),
        "test_samples": int(len(test_df)),
        "model_comparison": metadata.get("model_comparison", {}),
        "accuracy": round(acc, 4),
        "precision_macro": round(prec, 4),
        "recall_macro": round(rec, 4),
        "f1_macro": round(f1, 4),
        "confusion_matrix": cm.tolist(),
        "labels": labels,
        "per_class_report": {
            lbl: {
                "precision": round(float(cls_report[lbl]["precision"]), 4),
                "recall": round(float(cls_report[lbl]["recall"]), 4),
                "f1_score": round(float(cls_report[lbl]["f1-score"]), 4),
                "support": int(cls_report[lbl]["support"]),
            }
            for lbl in labels
            if lbl in cls_report
        },
        "semantic_matching_evaluation": matching_eval,
        "plots": {
            "confusion_matrix": str(cm_path),
            "per_class_f1": str(f1_path),
        },
    }

    out_path = REPORTS_DIR / output_filename
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)

    return report


if __name__ == "__main__":
    res = evaluate_model()
    print(json.dumps(res, indent=2))
