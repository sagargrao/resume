-- AI Resume Analyzer Agent - MySQL Schema
-- Engine: MySQL 8.0+

CREATE DATABASE IF NOT EXISTS resume_analyzer
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE resume_analyzer;

CREATE TABLE IF NOT EXISTS users (
  id INT AUTO_INCREMENT PRIMARY KEY,
  name VARCHAR(120) NOT NULL,
  email VARCHAR(255) NOT NULL UNIQUE,
  password_hash VARCHAR(255) NOT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  INDEX ix_users_email (email)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS resumes (
  id INT AUTO_INCREMENT PRIMARY KEY,
  user_id INT NULL,
  original_filename VARCHAR(255) NOT NULL,
  file_path VARCHAR(512) NOT NULL,
  file_size_bytes INT NOT NULL DEFAULT 0,
  page_count INT NOT NULL DEFAULT 0,
  extraction_method VARCHAR(40) NOT NULL DEFAULT 'pymupdf',
  extracted_text LONGTEXT NOT NULL,
  uploaded_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  INDEX ix_resumes_user_id (user_id),
  INDEX ix_resumes_uploaded_at (uploaded_at),
  CONSTRAINT fk_resumes_user
    FOREIGN KEY (user_id) REFERENCES users(id)
    ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS analyses (
  id INT AUTO_INCREMENT PRIMARY KEY,
  resume_id INT NOT NULL,
  target_role VARCHAR(120) NOT NULL,
  job_description LONGTEXT NULL,
  overall_score DOUBLE NULL,
  job_match_score DOUBLE NULL,
  analysis_status VARCHAR(32) NOT NULL DEFAULT 'pending',
  current_stage VARCHAR(64) NOT NULL DEFAULT 'queued',
  stage_message VARCHAR(255) NULL,
  error_message TEXT NULL,
  is_saved TINYINT(1) NOT NULL DEFAULT 0,
  report_json JSON NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  completed_at DATETIME NULL,
  INDEX ix_analyses_resume_id (resume_id),
  INDEX ix_analyses_target_role (target_role),
  INDEX ix_analyses_status (analysis_status),
  INDEX ix_analyses_is_saved (is_saved),
  INDEX ix_analyses_created_at (created_at),
  INDEX ix_analyses_status_created (analysis_status, created_at),
  CONSTRAINT fk_analyses_resume
    FOREIGN KEY (resume_id) REFERENCES resumes(id)
    ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS skills (
  id INT AUTO_INCREMENT PRIMARY KEY,
  analysis_id INT NOT NULL,
  skill_name VARCHAR(120) NOT NULL,
  skill_category VARCHAR(80) NOT NULL,
  skill_status VARCHAR(40) NOT NULL,
  INDEX ix_skills_analysis_id (analysis_id),
  INDEX ix_skills_name (skill_name),
  INDEX ix_skills_category (skill_category),
  INDEX ix_skills_status (skill_status),
  CONSTRAINT fk_skills_analysis
    FOREIGN KEY (analysis_id) REFERENCES analyses(id)
    ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS recommendations (
  id INT AUTO_INCREMENT PRIMARY KEY,
  analysis_id INT NOT NULL,
  recommendation TEXT NOT NULL,
  priority VARCHAR(20) NOT NULL DEFAULT 'medium',
  category VARCHAR(80) NOT NULL,
  INDEX ix_recommendations_analysis_id (analysis_id),
  INDEX ix_recommendations_priority (priority),
  INDEX ix_recommendations_category (category),
  CONSTRAINT fk_recommendations_analysis
    FOREIGN KEY (analysis_id) REFERENCES analyses(id)
    ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
