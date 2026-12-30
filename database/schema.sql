-- =====================================================================
-- SAARTHI AI — Unified Multimodal Intelligence Platform
-- Database Schema (MySQL 8.0+ / MariaDB 10.4+)
-- EY Techathon 7.0 — Problem Statement 2: AI for Every Worker
-- =====================================================================

CREATE DATABASE IF NOT EXISTS saarthi_ai
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE saarthi_ai;

-- ---------------------------------------------------------------------
-- 1. Identity & Access Control
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS roles (
  id INT AUTO_INCREMENT PRIMARY KEY,
  slug VARCHAR(50) NOT NULL UNIQUE,
  name VARCHAR(100) NOT NULL,
  description VARCHAR(255) DEFAULT NULL,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS users (
  id INT AUTO_INCREMENT PRIMARY KEY,
  full_name VARCHAR(120) NOT NULL,
  email VARCHAR(160) NOT NULL UNIQUE,
  password_hash VARCHAR(255) NOT NULL,
  employee_id VARCHAR(50) DEFAULT NULL,
  department VARCHAR(100) DEFAULT NULL,
  is_active TINYINT(1) NOT NULL DEFAULT 1,
  last_login_at DATETIME DEFAULT NULL,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS user_roles (
  user_id INT NOT NULL,
  role_id INT NOT NULL,
  assigned_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (user_id, role_id),
  FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
  FOREIGN KEY (role_id) REFERENCES roles(id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS user_sessions (
  id INT AUTO_INCREMENT PRIMARY KEY,
  user_id INT NOT NULL,
  token_hash VARCHAR(128) NOT NULL UNIQUE,
  expires_at DATETIME NOT NULL,
  ip_address VARCHAR(64) DEFAULT NULL,
  user_agent VARCHAR(255) DEFAULT NULL,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
  INDEX idx_session_token (token_hash),
  INDEX idx_session_expires (expires_at)
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------
-- 2. Domain & Universal Task Template Configuration
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS domains (
  id INT AUTO_INCREMENT PRIMARY KEY,
  slug VARCHAR(50) NOT NULL UNIQUE,
  name VARCHAR(100) NOT NULL,
  description TEXT,
  icon VARCHAR(60) DEFAULT 'bi-grid',
  is_active TINYINT(1) NOT NULL DEFAULT 1,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS task_templates (
  id INT AUTO_INCREMENT PRIMARY KEY,
  domain_id INT NOT NULL,
  code VARCHAR(60) NOT NULL UNIQUE,
  name VARCHAR(180) NOT NULL,
  description TEXT,
  version VARCHAR(20) NOT NULL DEFAULT '1.0',
  source_label VARCHAR(120) DEFAULT 'Demo / Configurable Template',
  escalation_policy TEXT,
  report_structure JSON DEFAULT NULL,
  is_active TINYINT(1) NOT NULL DEFAULT 1,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (domain_id) REFERENCES domains(id) ON DELETE RESTRICT
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS task_checklists (
  id INT AUTO_INCREMENT PRIMARY KEY,
  template_id INT NOT NULL,
  step_order INT NOT NULL,
  item_code VARCHAR(40) NOT NULL,
  title VARCHAR(200) NOT NULL,
  description TEXT,
  required_evidence_type VARCHAR(80) DEFAULT 'document',
  is_mandatory TINYINT(1) NOT NULL DEFAULT 1,
  FOREIGN KEY (template_id) REFERENCES task_templates(id) ON DELETE CASCADE,
  UNIQUE KEY uq_template_item (template_id, item_code)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS task_required_fields (
  id INT AUTO_INCREMENT PRIMARY KEY,
  template_id INT NOT NULL,
  field_key VARCHAR(80) NOT NULL,
  field_label VARCHAR(150) NOT NULL,
  data_type VARCHAR(40) NOT NULL DEFAULT 'string',
  is_required TINYINT(1) NOT NULL DEFAULT 1,
  expected_source VARCHAR(100) DEFAULT NULL,
  help_text VARCHAR(255) DEFAULT NULL,
  FOREIGN KEY (template_id) REFERENCES task_templates(id) ON DELETE CASCADE,
  UNIQUE KEY uq_template_field (template_id, field_key)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS validation_rules (
  id INT AUTO_INCREMENT PRIMARY KEY,
  template_id INT NOT NULL,
  rule_code VARCHAR(60) NOT NULL,
  rule_name VARCHAR(160) NOT NULL,
  rule_type VARCHAR(60) NOT NULL,
  config_json JSON NOT NULL,
  severity ENUM('info','warning','critical','escalation') NOT NULL DEFAULT 'warning',
  description TEXT,
  is_active TINYINT(1) NOT NULL DEFAULT 1,
  FOREIGN KEY (template_id) REFERENCES task_templates(id) ON DELETE CASCADE,
  UNIQUE KEY uq_template_rule (template_id, rule_code)
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------
-- 3. Task Execution & Workflow State
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS tasks (
  id INT AUTO_INCREMENT PRIMARY KEY,
  task_ref VARCHAR(60) NOT NULL UNIQUE,
  template_id INT NOT NULL,
  domain_id INT NOT NULL,
  title VARCHAR(200) NOT NULL,
  subject_ref VARCHAR(100) DEFAULT NULL,
  assigned_to INT DEFAULT NULL,
  created_by INT NOT NULL,
  status ENUM(
    'Draft','Created','In Progress','Awaiting Evidence','Processing',
    'Awaiting Confirmation','Validation Failed','Conflict Detected',
    'Ready for Review','Escalated','Under Review','Returned for Correction',
    'Completed','Closed'
  ) NOT NULL DEFAULT 'Created',
  current_step INT NOT NULL DEFAULT 1,
  notes TEXT,
  is_demo_data TINYINT(1) NOT NULL DEFAULT 0,
  stress_tag VARCHAR(120) DEFAULT NULL,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  submitted_at DATETIME DEFAULT NULL,
  FOREIGN KEY (template_id) REFERENCES task_templates(id),
  FOREIGN KEY (domain_id) REFERENCES domains(id),
  FOREIGN KEY (assigned_to) REFERENCES users(id) ON DELETE SET NULL,
  FOREIGN KEY (created_by) REFERENCES users(id),
  INDEX idx_task_status (status),
  INDEX idx_task_domain (domain_id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS task_checklist_progress (
  id INT AUTO_INCREMENT PRIMARY KEY,
  task_id INT NOT NULL,
  checklist_item_id INT NOT NULL,
  status ENUM('pending','captured','verified','missing','flagged','not_applicable') NOT NULL DEFAULT 'pending',
  evidence_id INT DEFAULT NULL,
  worker_note TEXT,
  updated_by INT DEFAULT NULL,
  updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  UNIQUE KEY uq_task_checklist (task_id, checklist_item_id),
  FOREIGN KEY (task_id) REFERENCES tasks(id) ON DELETE CASCADE,
  FOREIGN KEY (checklist_item_id) REFERENCES task_checklists(id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS workflow_events (
  id INT AUTO_INCREMENT PRIMARY KEY,
  task_id INT NOT NULL,
  actor_id INT DEFAULT NULL,
  actor_type ENUM('user','agent','system') NOT NULL DEFAULT 'system',
  agent_name VARCHAR(80) DEFAULT NULL,
  event_type VARCHAR(80) NOT NULL,
  from_status VARCHAR(50) DEFAULT NULL,
  to_status VARCHAR(50) DEFAULT NULL,
  summary TEXT NOT NULL,
  payload_json JSON DEFAULT NULL,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (task_id) REFERENCES tasks(id) ON DELETE CASCADE,
  INDEX idx_wf_task (task_id)
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------
-- 4. Evidence Repository & Provenance
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS evidence_files (
  id INT AUTO_INCREMENT PRIMARY KEY,
  evidence_code VARCHAR(60) NOT NULL UNIQUE,
  task_id INT NOT NULL,
  domain_id INT NOT NULL,
  uploaded_by INT NOT NULL,
  original_filename VARCHAR(255) NOT NULL,
  stored_filename VARCHAR(255) NOT NULL,
  storage_path VARCHAR(500) NOT NULL,
  mime_type VARCHAR(120) NOT NULL,
  file_size_bytes BIGINT NOT NULL DEFAULT 0,
  evidence_type ENUM('image','pdf','document','audio','text','form') NOT NULL,
  source_label VARCHAR(160) DEFAULT NULL,
  processing_status ENUM('uploaded','processing','processed','quality_warning','failed') NOT NULL DEFAULT 'uploaded',
  verification_status ENUM('unverified','awaiting_confirmation','confirmed','rejected','uncertain') NOT NULL DEFAULT 'unverified',
  quality_score DECIMAL(5,2) DEFAULT NULL,
  quality_summary JSON DEFAULT NULL,
  raw_text LONGTEXT DEFAULT NULL,
  sha256_hash VARCHAR(64) DEFAULT NULL,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (task_id) REFERENCES tasks(id) ON DELETE CASCADE,
  FOREIGN KEY (domain_id) REFERENCES domains(id),
  FOREIGN KEY (uploaded_by) REFERENCES users(id),
  INDEX idx_ev_task (task_id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS extracted_fields (
  id INT AUTO_INCREMENT PRIMARY KEY,
  task_id INT NOT NULL,
  evidence_id INT DEFAULT NULL,
  field_key VARCHAR(80) NOT NULL,
  field_label VARCHAR(150) NOT NULL,
  extracted_value TEXT,
  data_type VARCHAR(40) DEFAULT 'string',
  source_type VARCHAR(50) DEFAULT NULL,
  source_location VARCHAR(160) DEFAULT NULL,
  extraction_method VARCHAR(80) DEFAULT NULL,
  confidence_score DECIMAL(5,2) DEFAULT NULL,
  confidence_label ENUM('High','Medium','Low','Unavailable','Awaiting confirmation') NOT NULL DEFAULT 'Unavailable',
  verification_status ENUM('extracted','confirmed','edited','missing','unreadable','conflicting') NOT NULL DEFAULT 'extracted',
  confirmed_by INT DEFAULT NULL,
  confirmed_at DATETIME DEFAULT NULL,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  FOREIGN KEY (task_id) REFERENCES tasks(id) ON DELETE CASCADE,
  FOREIGN KEY (evidence_id) REFERENCES evidence_files(id) ON DELETE SET NULL,
  INDEX idx_ext_task (task_id),
  INDEX idx_ext_key (task_id, field_key)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS field_evidence_links (
  id INT AUTO_INCREMENT PRIMARY KEY,
  extracted_field_id INT NOT NULL,
  evidence_id INT NOT NULL,
  excerpt TEXT,
  page_or_segment VARCHAR(80) DEFAULT NULL,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (extracted_field_id) REFERENCES extracted_fields(id) ON DELETE CASCADE,
  FOREIGN KEY (evidence_id) REFERENCES evidence_files(id) ON DELETE CASCADE
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------
-- 5. Validation, Contradictions & Unresolved Issues
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS validation_runs (
  id INT AUTO_INCREMENT PRIMARY KEY,
  task_id INT NOT NULL,
  triggered_by INT DEFAULT NULL,
  passed_count INT NOT NULL DEFAULT 0,
  failed_count INT NOT NULL DEFAULT 0,
  missing_count INT NOT NULL DEFAULT 0,
  conflict_count INT NOT NULL DEFAULT 0,
  review_count INT NOT NULL DEFAULT 0,
  duration_ms INT DEFAULT NULL,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (task_id) REFERENCES tasks(id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS validation_results (
  id INT AUTO_INCREMENT PRIMARY KEY,
  run_id INT NOT NULL,
  task_id INT NOT NULL,
  rule_code VARCHAR(60) NOT NULL,
  rule_name VARCHAR(160) NOT NULL,
  result ENUM('Passed','Failed','Missing','Unreadable','Conflicting','Not Applicable','Requires Human Review') NOT NULL,
  evidence_refs JSON DEFAULT NULL,
  explanation TEXT NOT NULL,
  unresolved_detail TEXT DEFAULT NULL,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (run_id) REFERENCES validation_runs(id) ON DELETE CASCADE,
  FOREIGN KEY (task_id) REFERENCES tasks(id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS unresolved_issues (
  id INT AUTO_INCREMENT PRIMARY KEY,
  issue_code VARCHAR(60) NOT NULL UNIQUE,
  task_id INT NOT NULL,
  category ENUM(
    'missing_evidence','unreadable_evidence','blurred_image','conflicting_records',
    'incomplete_checklist','uncertain_speech','validation_failure','professional_clarification'
  ) NOT NULL,
  severity ENUM('low','medium','high','critical') NOT NULL DEFAULT 'medium',
  affected_field VARCHAR(120) DEFAULT NULL,
  description TEXT NOT NULL,
  evidence_refs JSON DEFAULT NULL,
  suggested_action TEXT,
  status ENUM('open','in_progress','escalated','resolved') NOT NULL DEFAULT 'open',
  resolution_note TEXT DEFAULT NULL,
  resolved_by INT DEFAULT NULL,
  resolved_at DATETIME DEFAULT NULL,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (task_id) REFERENCES tasks(id) ON DELETE CASCADE
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------
-- 6. Escalations & Human Review
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS escalations (
  id INT AUTO_INCREMENT PRIMARY KEY,
  escalation_code VARCHAR(60) NOT NULL UNIQUE,
  task_id INT NOT NULL,
  issue_id INT DEFAULT NULL,
  raised_by INT NOT NULL,
  assigned_reviewer_id INT DEFAULT NULL,
  reason TEXT NOT NULL,
  question_for_reviewer TEXT NOT NULL,
  supporting_evidence_ids JSON DEFAULT NULL,
  status ENUM('open','under_review','clarified','returned_for_correction','closed') NOT NULL DEFAULT 'open',
  reviewer_comment TEXT DEFAULT NULL,
  reviewed_at DATETIME DEFAULT NULL,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (task_id) REFERENCES tasks(id) ON DELETE CASCADE,
  FOREIGN KEY (issue_id) REFERENCES unresolved_issues(id) ON DELETE SET NULL,
  FOREIGN KEY (raised_by) REFERENCES users(id),
  FOREIGN KEY (assigned_reviewer_id) REFERENCES users(id) ON DELETE SET NULL
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------
-- 7. RAG Knowledge Base
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS knowledge_documents (
  id INT AUTO_INCREMENT PRIMARY KEY,
  domain_id INT NOT NULL,
  title VARCHAR(200) NOT NULL,
  filename VARCHAR(255) NOT NULL,
  storage_path VARCHAR(500) NOT NULL,
  doc_status ENUM('pending','indexed','approved','archived','failed') NOT NULL DEFAULT 'pending',
  is_approved TINYINT(1) NOT NULL DEFAULT 0,
  chunk_count INT NOT NULL DEFAULT 0,
  uploaded_by INT NOT NULL,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (domain_id) REFERENCES domains(id),
  FOREIGN KEY (uploaded_by) REFERENCES users(id)
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------
-- 8. Predictive Intelligence
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS prediction_records (
  id INT AUTO_INCREMENT PRIMARY KEY,
  domain_id INT NOT NULL,
  task_id INT DEFAULT NULL,
  category VARCHAR(100) NOT NULL,
  record_kind ENUM('confirmed_fact','scheduled_reminder','rule_warning','ml_prediction','human_reviewed') NOT NULL DEFAULT 'ml_prediction',
  model_name VARCHAR(120) NOT NULL,
  model_version VARCHAR(40) DEFAULT '1.0',
  prediction_output VARCHAR(255) NOT NULL,
  uncertainty_note TEXT,
  time_horizon VARCHAR(80) DEFAULT NULL,
  inputs_json JSON DEFAULT NULL,
  explanation_json JSON DEFAULT NULL,
  recommended_followup TEXT,
  verification_status ENUM('unverified','acknowledged','dismissed') NOT NULL DEFAULT 'unverified',
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (domain_id) REFERENCES domains(id),
  FOREIGN KEY (task_id) REFERENCES tasks(id) ON DELETE SET NULL
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------
-- 9. Reports, Notifications & Audit Trail
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS generated_reports (
  id INT AUTO_INCREMENT PRIMARY KEY,
  report_code VARCHAR(60) NOT NULL UNIQUE,
  task_id INT NOT NULL,
  generated_by INT NOT NULL,
  final_status VARCHAR(60) NOT NULL,
  format ENUM('pdf','html','json') NOT NULL DEFAULT 'pdf',
  storage_path VARCHAR(500) DEFAULT NULL,
  snapshot_json JSON DEFAULT NULL,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (task_id) REFERENCES tasks(id) ON DELETE CASCADE,
  FOREIGN KEY (generated_by) REFERENCES users(id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS notifications (
  id INT AUTO_INCREMENT PRIMARY KEY,
  user_id INT NOT NULL,
  task_id INT DEFAULT NULL,
  severity ENUM('info','warning','error','success') NOT NULL DEFAULT 'info',
  title VARCHAR(160) NOT NULL,
  message TEXT NOT NULL,
  is_read TINYINT(1) NOT NULL DEFAULT 0,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
  FOREIGN KEY (task_id) REFERENCES tasks(id) ON DELETE SET NULL
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS audit_logs (
  id BIGINT AUTO_INCREMENT PRIMARY KEY,
  user_id INT DEFAULT NULL,
  action VARCHAR(100) NOT NULL,
  entity_type VARCHAR(60) DEFAULT NULL,
  entity_id VARCHAR(60) DEFAULT NULL,
  ip_address VARCHAR(64) DEFAULT NULL,
  details_json JSON DEFAULT NULL,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  INDEX idx_audit_action (action),
  INDEX idx_audit_created (created_at)
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------
-- 10. Multi-Domain Operational Profiles (Agriculture / Veterinary / Healthcare)
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS domain_records (
  id INT AUTO_INCREMENT PRIMARY KEY,
  domain_id INT NOT NULL,
  record_type VARCHAR(80) NOT NULL,
  ref_code VARCHAR(80) NOT NULL,
  title VARCHAR(200) NOT NULL,
  data_json JSON NOT NULL,
  due_date DATE DEFAULT NULL,
  created_by INT NOT NULL,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (domain_id) REFERENCES domains(id),
  FOREIGN KEY (created_by) REFERENCES users(id)
) ENGINE=InnoDB;
