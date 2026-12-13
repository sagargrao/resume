-- Safe additive migration: adds ML model tracking & result tables without modifying existing tables.
USE resume_analyzer;

CREATE TABLE IF NOT EXISTS model_versions (
  id INT AUTO_INCREMENT PRIMARY KEY,
  version VARCHAR(64) NOT NULL UNIQUE,
  model_name VARCHAR(120) NOT NULL,
  vectorizer_info VARCHAR(255) NOT NULL,
  embedding_model VARCHAR(160) NOT NULL,
  dataset_source VARCHAR(160) NOT NULL,
  is_synthetic_demo TINYINT(1) NOT NULL DEFAULT 1,
  is_active TINYINT(1) NOT NULL DEFAULT 1,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  INDEX ix_model_versions_version (version),
  INDEX ix_model_versions_active (is_active)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS model_training_runs (
  id INT AUTO_INCREMENT PRIMARY KEY,
  model_version_id INT NOT NULL,
  train_samples INT NOT NULL,
  val_samples INT NOT NULL,
  test_samples INT NOT NULL,
  num_classes INT NOT NULL,
  random_state INT NOT NULL DEFAULT 42,
  best_val_f1 DOUBLE NULL,
  trained_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  INDEX ix_training_runs_version (model_version_id),
  CONSTRAINT fk_training_runs_version
    FOREIGN KEY (model_version_id) REFERENCES model_versions(id)
    ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS model_evaluation_metrics (
  id INT AUTO_INCREMENT PRIMARY KEY,
  model_version_id INT NOT NULL,
  accuracy DOUBLE NOT NULL,
  precision_macro DOUBLE NOT NULL,
  recall_macro DOUBLE NOT NULL,
  f1_macro DOUBLE NOT NULL,
  matching_precision_at_1 DOUBLE NULL,
  confusion_matrix_json JSON NULL,
  per_class_report_json JSON NULL,
  evaluated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  INDEX ix_eval_metrics_version (model_version_id),
  CONSTRAINT fk_eval_metrics_version
    FOREIGN KEY (model_version_id) REFERENCES model_versions(id)
    ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS resume_analysis_results (
  id INT AUTO_INCREMENT PRIMARY KEY,
  analysis_id INT NOT NULL,
  model_version VARCHAR(64) NOT NULL,
  predicted_category VARCHAR(120) NOT NULL,
  top_predictions_json JSON NULL,
  semantic_similarity_score DOUBLE NOT NULL DEFAULT 0,
  skill_coverage_percentage DOUBLE NOT NULL DEFAULT 0,
  combined_match_score DOUBLE NOT NULL DEFAULT 0,
  matching_backend VARCHAR(80) NOT NULL,
  analysis_engine VARCHAR(80) NOT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  INDEX ix_ml_results_analysis (analysis_id),
  INDEX ix_ml_results_category (predicted_category),
  CONSTRAINT fk_ml_results_analysis
    FOREIGN KEY (analysis_id) REFERENCES analyses(id)
    ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
