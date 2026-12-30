-- =====================================================================
-- SAARTHI AI — Seed Data (Fictional Demonstration Records)
-- NOTE: All patient, crop, and animal records are synthetic demo data.
-- Default demo password for ALL seeded users: Saarthi@2026
-- =====================================================================

USE saarthi_ai;

-- Roles
INSERT IGNORE INTO roles (id, slug, name, description) VALUES
(1, 'admin', 'Administrator', 'System configuration, users, templates, knowledge bases, and audit logs'),
(2, 'worker', 'Nurse / Frontline Worker', 'Executes assigned checklist tasks, captures voice/image evidence, submits for review'),
(3, 'reviewer', 'Doctor / Authorised Reviewer', 'Reviews escalations, inspects original evidence, records clarifications'),
(4, 'healthcare', 'General Healthcare User', 'Accesses permitted healthcare documentation and appointment prep'),
(5, 'agriculture', 'Agriculture User', 'Accesses crop profiles, observations, and agricultural task workflows'),
(6, 'veterinary', 'Veterinary User', 'Accesses animal profiles, vaccination schedules, and veterinary workflows');

-- Domains
INSERT IGNORE INTO domains (id, slug, name, description, icon) VALUES
(1, 'nursing', 'Nursing', 'Primary EY workflow: medication documentation verification & shift handover observations', 'bi-heart-pulse'),
(2, 'healthcare', 'Healthcare', 'Multi-speciality health-record organization (general, lab, pharmacy, cardio, derma, ortho, nutrition)', 'bi-hospital'),
(3, 'agriculture', 'Agriculture', 'Crop monitoring, leaf image observations, and expert escalation workflows', 'bi-flower1'),
(4, 'veterinary', 'Veterinary', 'Animal health profiles, vaccination/deworming schedules, and vet documentation', 'bi-shield-plus'),
(5, 'general_field', 'Universal Field Task', 'Configurable organizer-issued field or service checklist task', 'bi-clipboard2-check');

-- Demo Users (password hash generated with PHP password_hash('Saarthi@2026', PASSWORD_BCRYPT))
-- Updated by bootstrap script if needed to guarantee valid bcrypt hash on PHP 8.2.
INSERT IGNORE INTO users (id, full_name, email, password_hash, employee_id, department) VALUES
(1, 'Ananya Rao (Admin)', 'admin@saarthi.demo', '$2y$10$92IXUNpkjO0rOQ5byMi.Ye4oKoEa3Ro9llC/.og/at2.uheWG/igi', 'EMP-001', 'Platform Governance'),
(2, 'Priya Nayak (RN)', 'nurse@saarthi.demo', '$2y$10$92IXUNpkjO0rOQ5byMi.Ye4oKoEa3Ro9llC/.og/at2.uheWG/igi', 'NUR-104', 'Ward 3B Nursing'),
(3, 'Dr. Vikram Mehta', 'doctor@saarthi.demo', '$2y$10$92IXUNpkjO0rOQ5byMi.Ye4oKoEa3Ro9llC/.og/at2.uheWG/igi', 'DOC-209', 'Internal Medicine'),
(4, 'Ramesh Swain', 'agri@saarthi.demo', '$2y$10$92IXUNpkjO0rOQ5byMi.Ye4oKoEa3Ro9llC/.og/at2.uheWG/igi', 'AGR-012', 'Field Extension'),
(5, 'Dr. Kavita Das (Vet)', 'vet@saarthi.demo', '$2y$10$92IXUNpkjO0rOQ5byMi.Ye4oKoEa3Ro9llC/.og/at2.uheWG/igi', 'VET-044', 'Livestock Care');

INSERT IGNORE INTO user_roles (user_id, role_id) VALUES
(1, 1), (2, 2), (3, 3), (4, 5), (5, 6);

-- Task Templates
INSERT IGNORE INTO task_templates (id, domain_id, code, name, description, version, source_label, escalation_policy) VALUES
(1, 1, 'NUR-MED-DOC-01', 'Medication Administration & Documentation Verification',
 'Guided checklist verifying prescription documentation, administration record consistency, and discharge continuation instructions. Does NOT make clinical prescribing decisions.',
 '1.0', 'Demo Template (Reconfigurable for EY Organizer Task Pack)',
 'Escalate immediately to authorised Doctor/Reviewer if course end date precedes planned discharge without written continuation instructions, if medication names conflict across records, or if dosages are unreadable.'),
(2, 5, 'GEN-FIELD-01', 'Universal Field Task Reality Check',
 'Organizer-configurable template for any frontline inspection, service, or compliance checklist task.',
 '1.0', 'EY Problem Statement 2 Universal Engine',
 'Escalate any structural, electrical, safety, or regulated conclusion to an authorised engineer or supervisor.'),
(3, 3, 'AGR-CROP-OBS-01', 'Crop Health Observation & Escalation',
 'Captures field leaf images, spoken farmer observations, and weather notes for agricultural officer review.',
 '1.0', 'Demo Agriculture Template',
 'Escalate suspected disease outbreaks or chemical treatment requests to an authorised agricultural expert.'),
(4, 4, 'VET-VACC-CHK-01', 'Animal Vaccination & Health Documentation Check',
 'Tracks animal reference ID, vaccination/deworming logs, and veterinary observations.',
 '1.0', 'Demo Veterinary Template',
 'Escalate clinical diagnosis and prescribing decisions to a licensed veterinarian.');

-- Checklist Items for Primary Nursing Template
INSERT IGNORE INTO task_checklists (id, template_id, step_order, item_code, title, description, required_evidence_type, is_mandatory) VALUES
(1, 1, 1, 'CHK-01', 'Confirm fictional patient reference & task ID', 'Verify patient reference matches across prescription and MAR documents.', 'document', 1),
(2, 1, 2, 'CHK-02', 'Upload prescription image or PDF', 'Clear, readable copy of the signed prescription or order sheet.', 'image_or_pdf', 1),
(3, 1, 3, 'CHK-03', 'Upload Medication Administration Record (MAR)', 'Documented administration dates, times, and recorded statuses.', 'document', 1),
(4, 1, 4, 'CHK-04', 'Record spoken shift/bedside observation', 'Voice note (English, Hindi, Odia, or code-mixed) describing observed status.', 'audio', 1),
(5, 1, 5, 'CHK-05', 'Verify course duration & discharge instruction', 'Check whether documented course end date aligns with planned discharge date.', 'document', 1),
(6, 1, 6, 'CHK-06', 'Run deterministic validation & conflict checks', 'Execute rule engine across all captured sources and inspect flagged issues.', 'system', 1),
(7, 1, 7, 'CHK-07', 'Escalate unresolved professional questions', 'Route missing continuation instructions or ambiguous orders to Doctor/Reviewer.', 'escalation', 1),
(8, 1, 8, 'CHK-08', 'Generate review-ready task quality dossier', 'Export structured PDF/HTML report with full evidence links and audit trail.', 'report', 1);

-- Required Fields for Nursing Template
INSERT IGNORE INTO task_required_fields (template_id, field_key, field_label, data_type, is_required, expected_source, help_text) VALUES
(1, 'patient_ref', 'Patient Reference', 'string', 1, 'Prescription / MAR', 'Fictional identifier e.g. PT-DEMO-104'),
(1, 'medication_name', 'Medication Name', 'string', 1, 'Prescription', 'As written in source document'),
(1, 'dosage', 'Prescribed Dosage', 'string', 1, 'Prescription', 'As written; do not infer'),
(1, 'route', 'Route', 'string', 1, 'Prescription', 'e.g. Oral, IV'),
(1, 'frequency', 'Frequency', 'string', 1, 'Prescription', 'e.g. Once daily, Twice daily'),
(1, 'prescription_date', 'Prescription Date', 'date', 1, 'Prescription', 'YYYY-MM-DD'),
(1, 'course_duration_days', 'Course Duration (Days)', 'number', 1, 'Prescription', 'Numeric days if stated'),
(1, 'course_end_date', 'Course End Date', 'date', 0, 'Prescription / Calculated', 'Computed from prescription date + duration'),
(1, 'discharge_date', 'Planned Discharge Date', 'date', 0, 'Nursing Note / Audio', 'YYYY-MM-DD if patient is planned for discharge'),
(1, 'continuation_instruction', 'Continuation / Discharge Instruction', 'string', 1, 'Prescription / Order Sheet', 'Required when discharge is after course end date'),
(1, 'last_administered_date', 'Last Administered Date', 'date', 1, 'MAR', 'Date recorded on MAR');

-- Deterministic Validation Rules for Nursing Template
INSERT IGNORE INTO validation_rules (template_id, rule_code, rule_name, rule_type, config_json, severity, description) VALUES
(1, 'RULE-REQ-FIELDS', 'All mandatory fields extracted', 'required_fields', '{"fields":["patient_ref","medication_name","dosage","route","frequency","prescription_date","last_administered_date"]}', 'critical', 'Verifies every mandatory field is present and not missing/unreadable.'),
(1, 'RULE-CONT-INSTR', 'Discharge continuation instruction check', 'course_vs_discharge', '{"start_field":"prescription_date","duration_field":"course_duration_days","end_field":"course_end_date","discharge_field":"discharge_date","instruction_field":"continuation_instruction"}', 'escalation', 'Flags for authorised doctor review if discharge occurs after course end date without documented continuation instructions.'),
(1, 'RULE-XDOC-PAT', 'Cross-document patient reference match', 'cross_doc_match', '{"field":"patient_ref"}', 'critical', 'Detects contradictory patient references across uploaded documents.'),
(1, 'RULE-XDOC-MED', 'Cross-document medication name match', 'cross_doc_match', '{"field":"medication_name"}', 'escalation', 'Detects conflicting medication names across prescription, MAR, and voice notes.'),
(1, 'RULE-DATE-ORDER', 'MAR administration date after prescription date', 'date_order', '{"earlier":"prescription_date","later":"last_administered_date"}', 'warning', 'Ensures administration date is not earlier than prescription date.'),
(1, 'RULE-EVID-PRES', 'Prescription & MAR evidence uploaded', 'evidence_presence', '{"min_count":2}', 'critical', 'Requires at least 2 supporting evidence items before ready-for-review status.');

-- Sample Demo Tasks (clearly marked is_demo_data=1)
INSERT IGNORE INTO tasks (id, task_ref, template_id, domain_id, title, subject_ref, assigned_to, created_by, status, current_step, notes, is_demo_data, stress_tag) VALUES
(1, 'TSK-2026-0001', 1, 1, 'Medication Discharge Verification — Ward 3B', 'PT-DEMO-104', 2, 2, 'Escalated', 7,
 'Fictional demo scenario: 7-day oral course ending Saturday; planned discharge Sunday with missing continuation instructions. Includes Hindi-English code-mixed voice note.', 1, 'Hindi-English code-mix + Missing continuation instruction'),
(2, 'TSK-2026-0002', 1, 1, 'Shift Handover Documentation Audit — Ward 2A', 'PT-DEMO-208', 2, 2, 'Conflict Detected', 6,
 'Fictional demo scenario: Prescription lists 500mg while MAR notes show a different medication name / date mismatch.', 1, 'Contradictory records + Blurred image check');

-- Initialize checklist progress for demo task 1
INSERT IGNORE INTO task_checklist_progress (task_id, checklist_item_id, status, worker_note) VALUES
(1, 1, 'verified', 'Matched PT-DEMO-104 across uploaded demo files'),
(1, 2, 'verified', 'Sample prescription document attached'),
(1, 3, 'verified', 'Sample MAR sheet attached'),
(1, 4, 'captured', 'Hindi-English code-mixed audio note awaiting confirmation'),
(1, 5, 'flagged', 'Course ends Saturday; Sunday discharge continuation instruction not found'),
(1, 6, 'flagged', 'Deterministic rule RULE-CONT-INSTR triggered escalation'),
(1, 7, 'pending', 'Escalation ESC-2026-0001 awaiting Dr. Vikram Mehta'),
(1, 8, 'pending', 'Ready to export after reviewer note');

-- Seed sample unresolved issues for demo task 1
INSERT IGNORE INTO unresolved_issues (issue_code, task_id, category, severity, affected_field, description, evidence_refs, suggested_action, status) VALUES
('ISS-2026-0001', 1, 'professional_clarification', 'critical', 'continuation_instruction',
 'Documented 7-day course ends Saturday (2026-12-26), but planned discharge is Sunday (2026-12-27) with no written continuation or stop instruction.',
 '["prescription_demo.txt","mar_demo.txt"]',
 'Escalate to authorised doctor/reviewer. AI must NOT recommend continuing or stopping medication.', 'escalated'),
('ISS-2026-0002', 1, 'uncertain_speech', 'medium', 'discharge_date',
 'Code-mixed Hindi-English voice note contains uncertain timing phrase under ward background noise. Worker confirmation required.',
 '["voice_note_hi_en.wav"]',
 'Review transcript segment and confirm exact planned discharge date.', 'open');

-- Seed sample escalation
INSERT IGNORE INTO escalations (escalation_code, task_id, raised_by, assigned_reviewer_id, reason, question_for_reviewer, supporting_evidence_ids, status) VALUES
('ESC-2026-0001', 1, 2, 3,
 'Missing post-course continuation / discharge instruction detected by deterministic rule RULE-CONT-INSTR.',
 'For PT-DEMO-104 (fictional demo): the documented 7-day course concludes before planned discharge on Sunday. Please confirm documented discharge instructions.',
 '[]', 'open');

-- Seed multi-domain records (Agriculture & Veterinary reminders vs predictions)
INSERT IGNORE INTO domain_records (domain_id, record_type, ref_code, title, data_json, due_date, created_by) VALUES
(3, 'crop_profile', 'CROP-OD-01', 'Kharif Paddy Plot A — Cuttack Demo', '{"crop":"Paddy (Rice)","area_acres":2.5,"stage":"Tillering","location":"Cuttack District (Demo)","last_observation":"Mild leaf yellowing noted near bund"}', NULL, 4),
(3, 'crop_profile', 'CROP-OD-02', 'Tomato Polyhouse B — Demo', '{"crop":"Tomato","area_acres":0.5,"stage":"Flowering","location":"Khordha (Demo)","last_observation":"No visible lesions"}', NULL, 4),
(4, 'animal_profile', 'VET-COW-01', 'Dairy Cow #104 (Fictional Demo)', '{"species":"Cattle","breed":"Jersey Cross","age_years":4,"vaccination":"FMD due","deworming":"Completed Nov 2026"}', '2027-01-12', 5),
(4, 'animal_profile', 'VET-GOAT-02', 'Goat Herd Batch B (Demo)', '{"species":"Goat","breed":"Black Bengal","count":12,"vaccination":"PPR booster scheduled"}', '2027-01-20', 5);

-- Seed sample workflow events
INSERT IGNORE INTO workflow_events (task_id, actor_id, actor_type, agent_name, event_type, from_status, to_status, summary) VALUES
(1, 2, 'user', NULL, 'task_created', NULL, 'Created', 'Created fictional nursing medication documentation task TSK-2026-0001'),
(1, NULL, 'agent', 'TaskPlanningAgent', 'checklist_loaded', 'Created', 'In Progress', 'Loaded 8-step checklist from template NUR-MED-DOC-01'),
(1, NULL, 'agent', 'ValidationAgent', 'validation_run', 'In Progress', 'Escalated', 'RULE-CONT-INSTR flagged missing continuation instruction prior to planned discharge');

-- Seed notifications
INSERT IGNORE INTO notifications (user_id, task_id, severity, title, message) VALUES
(3, 1, 'warning', 'Escalation Assigned: ESC-2026-0001', 'PT-DEMO-104 requires authorised clarification on discharge continuation instructions.'),
(2, 1, 'info', 'Voice Transcript Needs Confirmation', 'Hindi-English note on TSK-2026-0001 contains an uncertain segment under noise.');
