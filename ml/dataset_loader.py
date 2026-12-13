import json
import logging
from pathlib import Path
from typing import Dict, List, Optional

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from sklearn.model_selection import GroupShuffleSplit, StratifiedShuffleSplit

from ml.preprocess import clean_resume_text

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATASETS_DIR = PROJECT_ROOT / "datasets"
RAW_DIR = DATASETS_DIR / "raw"
PROCESSED_DIR = DATASETS_DIR / "processed"
TRAIN_DIR = DATASETS_DIR / "train"
TEST_DIR = DATASETS_DIR / "test"

VALID_CATEGORIES = [
    "Software Engineer",
    "Data Scientist",
    "Web Developer",
    "Backend Developer",
    "Frontend Developer",
    "Java Developer",
    "Python Developer",
    "DevOps Engineer",
    "Cybersecurity Analyst",
    "Machine Learning Engineer",
]


def remove_near_duplicates(df: pd.DataFrame, similarity_threshold: float = 0.92) -> tuple[pd.DataFrame, int]:
    """
    Detect and remove near-duplicate resumes using TF-IDF cosine similarity
    within each category so identical/near-identical templates cannot leak across splits.
    """
    if len(df) <= 1:
        return df, 0

    keep_indices: List[int] = []
    removed = 0

    for _, group in df.groupby("category", sort=False):
        idxs = list(group.index)
        if len(idxs) == 1:
            keep_indices.extend(idxs)
            continue

        texts = group["resume_text"].tolist()
        vec = TfidfVectorizer(ngram_range=(1, 2), max_features=3000)
        mat = vec.fit_transform(texts)
        sim_matrix = cosine_similarity(mat)

        kept_local: List[int] = []
        for i in range(len(idxs)):
            is_dup = False
            for j in kept_local:
                if sim_matrix[i, j] >= similarity_threshold:
                    is_dup = True
                    break
            if is_dup:
                removed += 1
            else:
                kept_local.append(i)
                keep_indices.append(idxs[i])

    cleaned_df = df.loc[sorted(keep_indices)].reset_index(drop=True)
    return cleaned_df, removed


def load_raw_dataset(file_path: Optional[Path] = None) -> pd.DataFrame:
    """Load CSV or JSON resume dataset from datasets/raw/."""
    if file_path is None:
        file_path = RAW_DIR / "synthetic_resumes_demo.csv"

    if not file_path.exists():
        raise FileNotFoundError(f"Dataset file not found: {file_path}")

    if file_path.suffix.lower() == ".csv":
        df = pd.read_csv(file_path)
    elif file_path.suffix.lower() == ".json":
        df = pd.read_json(file_path)
    else:
        raise ValueError(f"Unsupported dataset format: {file_path.suffix}")

    required_cols = {"resume_text", "category"}
    if not required_cols.issubset(set(df.columns)):
        raise ValueError(f"Dataset must contain columns {required_cols}. Found: {set(df.columns)}")

    if "dataset_source" not in df.columns:
        df["dataset_source"] = file_path.name

    return df


def prepare_and_split_dataset(
    file_path: Optional[Path] = None,
    test_size: float = 0.2,
    val_size: float = 0.15,
    random_state: int = 42,
    near_dup_threshold: float = 0.92,
    split_prefix: str = "",
) -> Dict[str, object]:
    """
    Clean, deduplicate (exact + near-duplicate), validate labels, and split into
    leakage-free train / val / held-out test sets (using GroupShuffleSplit if source_group is present,
    otherwise StratifiedShuffleSplit).
    """
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    TRAIN_DIR.mkdir(parents=True, exist_ok=True)
    TEST_DIR.mkdir(parents=True, exist_ok=True)

    raw_df = load_raw_dataset(file_path)
    initial_count = len(raw_df)

    df = raw_df.dropna(subset=["resume_text", "category"]).copy()
    df["resume_text"] = df["resume_text"].astype(str).map(clean_resume_text)
    df["category"] = df["category"].astype(str).str.strip()
    df = df[df["resume_text"].str.len() >= 20]

    # Remove exact duplicates
    before_exact = len(df)
    df = df.drop_duplicates(subset=["resume_text"]).reset_index(drop=True)
    exact_dups_removed = before_exact - len(df)

    # Remove near-duplicates
    df, near_dups_removed = remove_near_duplicates(df, similarity_threshold=near_dup_threshold)

    # Drop classes with < 3 samples after deduplication so stratified/group splits remain valid
    counts = df["category"].value_counts()
    valid_cats = counts[counts >= 3].index
    df = df[df["category"].isin(valid_cats)].reset_index(drop=True)

    prefix = f"{split_prefix}_" if split_prefix else ""
    processed_path = PROCESSED_DIR / f"{prefix}cleaned_resumes.csv"
    df.to_csv(processed_path, index=False)

    use_group_split = "source_group" in df.columns and df["source_group"].nunique() >= 5
    if use_group_split:
        gss_test = GroupShuffleSplit(n_splits=1, test_size=test_size, random_state=random_state)
        train_val_idx, test_idx = next(gss_test.split(df, df["category"], groups=df["source_group"]))
        train_val_df = df.iloc[train_val_idx].reset_index(drop=True)
        test_df = df.iloc[test_idx].reset_index(drop=True)

        rel_val = val_size / (1.0 - test_size)
        gss_val = GroupShuffleSplit(n_splits=1, test_size=rel_val, random_state=random_state)
        tr_idx, val_idx = next(gss_val.split(train_val_df, train_val_df["category"], groups=train_val_df["source_group"]))
        train_df = train_val_df.iloc[tr_idx].reset_index(drop=True)
        val_df = train_val_df.iloc[val_idx].reset_index(drop=True)
        split_strategy = "GroupShuffleSplit (source_group)"
    else:
        sss_test = StratifiedShuffleSplit(n_splits=1, test_size=test_size, random_state=random_state)
        train_val_idx, test_idx = next(sss_test.split(df, df["category"]))
        train_val_df = df.iloc[train_val_idx].reset_index(drop=True)
        test_df = df.iloc[test_idx].reset_index(drop=True)

        rel_val = val_size / (1.0 - test_size)
        sss_val = StratifiedShuffleSplit(n_splits=1, test_size=rel_val, random_state=random_state)
        tr_idx, val_idx = next(sss_val.split(train_val_df, train_val_df["category"]))
        train_df = train_val_df.iloc[tr_idx].reset_index(drop=True)
        val_df = train_val_df.iloc[val_idx].reset_index(drop=True)
        split_strategy = "StratifiedShuffleSplit"

    # Leakage verification: zero exact overlap between train/val and test
    train_texts = set(train_df["resume_text"])
    val_texts = set(val_df["resume_text"])
    test_texts = set(test_df["resume_text"])
    leakage_count = len(train_texts & test_texts) + len(val_texts & test_texts)

    train_df.to_csv(TRAIN_DIR / f"{prefix}train.csv", index=False)
    val_df.to_csv(TRAIN_DIR / f"{prefix}val.csv", index=False)
    test_df.to_csv(TEST_DIR / f"{prefix}test.csv", index=False)

    source_name = str(df["dataset_source"].iloc[0]) if len(df) else "unknown"
    stats = {
        "source": source_name,
        "is_synthetic_demo": source_name == "synthetic_demo",
        "split_strategy": split_strategy,
        "initial_records": int(initial_count),
        "cleaned_records": int(len(df)),
        "exact_duplicates_removed": int(exact_dups_removed),
        "near_duplicates_removed": int(near_dups_removed),
        "leakage_overlap_count": int(leakage_count),
        "train_records": int(len(train_df)),
        "val_records": int(len(val_df)),
        "test_records": int(len(test_df)),
        "num_classes": int(df["category"].nunique()),
        "class_distribution": {k: int(v) for k, v in df["category"].value_counts().to_dict().items()},
        "random_state": random_state,
    }

    with open(PROCESSED_DIR / f"{prefix}dataset_stats.json", "w", encoding="utf-8") as f:
        json.dump(stats, f, indent=2)

    return stats


if __name__ == "__main__":
    summary = prepare_and_split_dataset()
    print(json.dumps(summary, indent=2))
